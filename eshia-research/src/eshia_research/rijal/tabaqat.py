"""Phase C of the Tamyiz Engine: the tabaqat (generation) lattice.

Every narrator sits in a generation layer counted from the Prophet (0). A
chain is a strictly descending walk: the node nearer the compiler is one
generation later than the node it narrates from. Boroujerdi built the asanid
of al-Kafi by hand on exactly this principle; here it is automated as interval
constraint propagation.

Anchors:
* the 14 Ma'sumin at fixed layers (Prophet 0 ... al-Askari 10, al-Mahdi 11);
* Imam-companionship statements already parsed into
  `rijal_statements` (statement_type='tabaqah_membership', 4,117 rows) — a
  companion of an Imam at layer G is placed at layer G+1.

Propagation: for every *confident* resolved edge student->teacher (adjacent
resolved person mentions in a chain), gen(student) = gen(teacher) + 1. Intervals
are relaxed to a fixpoint; a contradiction widens to a `conflict` record rather
than crashing, so bad edges are surfaced, not hidden.

Output: one `person_generations` row per constrained person. Persons with no
anchor and no confident edge get no row — unknown generation stays unknown.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
import re

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from eshia_research.corpus import CANONICAL_FOUR_BOOK_SOURCE_IDS
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    Hadith,
    MentionResolution,
    Person,
    PersonEntryLink,
    PersonGeneration,
    PersonRelation,
    RijalEntry,
    RijalStatement,
)
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.rijal.identity_links import same_person_clusters
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION

TABAQAT_VERSION = "tabaqat_c1"
GEN_MIN = 0
GEN_MAX = 15  # al-Kulayni (d. 329) sits around 11-12; headroom above.
MAX_ITERATIONS = 30

# Generation methods whose interval is anchor-derived and trustworthy enough to
# fix ANOTHER node's expected layer during disambiguation. A propagated-only
# point is advisory noise (the 2026-07-11 unanchored-hub lesson) — letting it
# anchor is exactly what dragged «أبو عبد الله» onto al-Husayn instead of
# al-Sadiq. Candidates may still carry a propagated generation; the ANCHOR
# that sets the expected layer may not.
RELIABLE_GEN_METHODS = frozenset({"imam_fixed", "ashab_anchor", "anchor_and_propagated"})

ProgressCallback = Callable[[str, int, int], None]


def _n(text: str) -> str:
    return normalise_arabic_persian(text)


# Fixed Imam layers, keyed by the Ma'sum person canonical_name_norm created in
# Phase A (person_builder.MASUMIN).
MASUM_GENERATIONS: dict[str, int] = {
    _n("النبي محمد صلى الله عليه وآله"): 0,
    _n("فاطمة الزهراء عليها السلام"): 1,
    _n("علي بن أبي طالب أمير المؤمنين عليه السلام"): 1,
    _n("الحسن بن علي المجتبى عليه السلام"): 2,
    _n("الحسين بن علي سيد الشهداء عليه السلام"): 2,
    _n("علي بن الحسين زين العابدين عليه السلام"): 3,
    _n("محمد بن علي الباقر عليه السلام"): 4,
    _n("جعفر بن محمد الصادق عليه السلام"): 5,
    _n("موسى بن جعفر الكاظم عليه السلام"): 6,
    _n("علي بن موسى الرضا عليه السلام"): 7,
    _n("محمد بن علي الجواد عليه السلام"): 8,
    _n("علي بن محمد الهادي عليه السلام"): 9,
    _n("الحسن بن علي العسكري عليه السلام"): 10,
    _n("الحجة المهدي عجل الله فرجه"): 11,
}

_IMAM_KEYWORDS: list[tuple[str, int]] = [
    (_n(k), gen)
    for k, gen in (
        ("رسول الله", 0),
        ("النبي", 0),
        ("العسكري", 10),
        ("أبي محمد", 10),
        ("الهادي", 9),
        ("أبي الحسن الثالث", 9),
        ("الجواد", 8),
        ("أبي جعفر الثاني", 8),
        ("الرضا", 7),
        ("أبي الحسن الرضا", 7),
        ("الكاظم", 6),
        ("موسى بن جعفر", 6),
        ("أبي إبراهيم", 6),
        ("أبي الحسن الأول", 6),
        ("الصادق", 5),
        ("جعفر بن محمد", 5),
        ("أبي عبد الله", 5),
        ("الباقر", 4),
        ("محمد بن علي", 4),
        ("أبي جعفر", 4),
        ("السجاد", 3),
        ("زين العابدين", 3),
        ("علي بن الحسين", 3),
        ("الحسين", 2),
        ("الحسن", 2),
        ("أمير المؤمنين", 1),
        ("علي بن أبي طالب", 1),
        ("علي", 1),
    )
]

# Word-bounded Imam patterns in strict specificity order so honorifics like
# `صلى الله عليه وآله` NEVER substring-match `علي`, and `أبي الحسن` without a
# specific qualifier returns None rather than falling through to `الحسن` (layer 2).
_IMAM_PATTERNS: tuple[tuple[re.Pattern[str], int], ...] = tuple(
    (re.compile(_n(pat)), gen)
    for pat, gen in (
        (r"\b(?:رسول\s+الله|النبي|الرسول)\b", 0),
        (r"\b(?:العسكري|ابي\s+محمد\s+العسكري|ابو\s+محمد\s+العسكري)\b", 10),
        (r"\b(?:الهادي|ابي\s+الحسن\s+الثالث|ابو\s+الحسن\s+الثالث|علي\s+بن\s+محمد\s+الهادي)\b", 9),
        (r"\b(?:الجواد|ابي\s+جعفر\s+الثاني|ابو\s+جعفر\s+الثاني|محمد\s+بن\s+علي\s+الجواد)\b", 8),
        (r"\b(?:الرضا|ابي\s+الحسن\s+الرضا|ابو\s+الحسن\s+الرضا|ابي\s+الحسن\s+الثاني|علي\s+بن\s+موسي)\b", 7),
        (r"\b(?:الكاظم|موسي\s+بن\s+جعفر|ابي\s+ابراهيم|ابو\s+ابراهيم|ابي\s+الحسن\s+الاول|العبد\s+الصالح)\b", 6),
        (r"\b(?:الصادق|جعفر\s+بن\s+محمد|ابي\s+عبد\s+الله|ابو\s+عبد\s+الله)\b", 5),
        (r"\b(?:الباقر|محمد\s+بن\s+علي\s+الباقر|ابي\s+جعفر|ابو\s+جعفر)\b", 4),
        (r"\b(?:السجاد|زين\s+العابدين|علي\s+بن\s+الحسين)\b", 3),
        (r"\b(?:الحسين\s+بن\s+علي|ابي\s+عبد\s+الله\s+الحسين|الحسين)\b", 2),
        (r"\b(?:الحسن\s+بن\s+علي|الحسن)\b", 2),
        (r"\b(?:امير\s+المؤمنين|امير\s+المومنين|علي\s+بن\s+ابي\s+طالب|علي)\b", 1),
    )
)
_HONORIFIC_STRIP_FOR_IMAM_RE = re.compile(
    _n(
        r"\b(?:صلي\s+الله\s+عليه\s+و\s*اله(?:\s+و\s*سلم)?|صلوات\s+الله\s+عليه(?:م|ما)?|"
        r"عليهما\s+السلام|عليهم\s+السلام|عليها\s+السلام|عليه\s+السلام)\b"
    )
)
_COMPANION_QUOTE_RE = re.compile(
    _n(
        r"(?:من\s+(?:الطبقة\s+\S+\s+من\s+)?اصحاب|في\s+اصحاب|صحب|ادرك)\s+"
        r"([^\n.،؛:]{3,65})"
    )
)
_EARLY_DEATH_YEAR_RE = re.compile(_n(r"\b(?:مات|توفي|قتل|استشهد)\s+سنة\s*\(?\s*([0-9]{2,3})\s*\)?"))


# «أبي الحسن» is a kunya shared by al-Kazim (6), al-Rida (7) and al-Hadi (9).
_ABU_AL_HASAN = _n("ابي الحسن")
_ABU_AL_HASAN_DISAMBIGUATORS = tuple(
    _n(k) for k in ("العسكري", "ابي محمد", "الهادي", "الرضا", "الكاظم", "الاول", "الثاني", "الثالث")
)


def imam_generation_from_raw(imam_raw: str | None) -> int | None:
    if not imam_raw:
        return None
    norm = _HONORIFIC_STRIP_FOR_IMAM_RE.sub(" ", _n(imam_raw))
    norm = " ".join(norm.split())
    if not norm:
        return None
    if _ABU_AL_HASAN in norm and not any(k in norm for k in _ABU_AL_HASAN_DISAMBIGUATORS):
        return None
    for rx, generation in _IMAM_PATTERNS:
        if rx.search(norm):
            return generation
    return None


_SUBJECT_ENTRY_LINK_TYPES = (
    "is_subject",
    "external_exact_subject",
    "external_created_subject",
    "external_full_form_subject",
    "external_name_variant_subject",
    "external_source_number_subject",
    "namazi_subject",
)
_OTHER_PERSON_COMPANION_GUARD_RE = re.compile(
    _n(
        r"(?:علي\s+ان|لان|فان|وانما|غير\s+ان|بخلاف|وليس\s+ب|وليس\s+هو|المذكور\s+في\s+اصحاب)"
        r"|غير\s+الذي\s+هو\s+(?:من|في)\s+اصحاب"
        r"|لا\s+يعرف\s+غير\s+الذي\s+هو"
    )
)
_EXPLICIT_NASAB_IN_QUOTE_RE = re.compile(r"([\u0621-\u064a]{2,}\s+" + _n("بن") + r"\s+[\u0621-\u064a]{2,})")


def imam_generations_from_statement(
    meta: dict | None,
    quote_raw: str | None,
    *,
    subject_names_norm: set[str] | None = None,
) -> list[int]:
    """Extract anchored Imam layer(s) from structured `imam_raw` OR explicit companionship wording in `quote_raw`."""
    found: list[int] = []
    if isinstance(meta, dict) and meta.get("imam_raw"):
        g = imam_generation_from_raw(str(meta["imam_raw"]))
        if g is not None:
            found.append(g)
    if not found and quote_raw:
        q_norm = _n(quote_raw)
        for m in _COMPANION_QUOTE_RE.finditer(q_norm):
            prefix_q = q_norm[: m.start()]
            # Guard against subordinate/contrastive clauses describing a different person
            # (e.g. stmt 5944 about Jundab inside 'Abd Allah b. al-Mughira's entry).
            if _OTHER_PERSON_COMPANION_GUARD_RE.search(prefix_q[-160:]):
                continue
            if subject_names_norm:
                nasabs = [nb.strip() for nb in _EXPLICIT_NASAB_IN_QUOTE_RE.findall(prefix_q)]
                if nasabs and not any(
                    any(nb in sn or sn in nb for sn in subject_names_norm if sn)
                    for nb in nasabs
                ):
                    continue
            g = imam_generation_from_raw(m.group(1))
            if g is not None and g not in found:
                found.append(g)
    return found


def reconcile_external_companion_identities(db: Session, *, commit: bool = True) -> int:
    """Link `external_rijal` entries (e.g. Kashshi #86 `جابر بن عبد الله الأنصاري` 15940)
    to their unique Mu'jam counterpart (`2016`) when the full external name + nisba
    is attested verbatim inside the Mu'jam entry's opening alias or Kashshi citation."""
    ext_persons = db.execute(
        select(Person.id, Person.canonical_name_norm, Person.canonical_name_ar)
        .where(Person.origin == "external_rijal", Person.kind == "individual")
    ).all()
    existing_same = {
        (int(a), int(b))
        for a, b in db.execute(
            select(PersonRelation.person_id, PersonRelation.related_person_id).where(
                PersonRelation.relation_kind == "same_person_as",
                PersonRelation.related_person_id.isnot(None),
            )
        )
    }
    added = 0
    for ext_pid, ext_norm, ext_ar in ext_persons:
        toks = ext_norm.split()
        # Require at least `ism + بن + father + nisba` (4+ tokens, last token `ال...`)
        if len(toks) < 4 or toks[1] != _n("بن") or not toks[-1].startswith(_n("ال")):
            continue
        base_norm = " ".join(toks[:-1])
        nisba_tok = toks[-1]
        ism_tok = toks[0]
        # Candidate Mu'jam persons with exact `base_norm` (e.g. `جابر بن عبد الله`)
        cands = db.execute(
            select(Person.id, RijalEntry.text_normalised)
            .join(RijalEntry, RijalEntry.id == Person.primary_entry_id)
            .where(
                Person.origin == "mujam_entry",
                Person.kind == "individual",
                Person.canonical_name_norm == base_norm,
            )
        ).all()
        matching_mujam_pids: list[int] = []
        for m_pid, e_txt in cands:
            et = e_txt or ""
            # Require either full `جابر بن عبد الله الأنصاري` OR opening alias `جابر الأنصاري`
            if ext_norm in et or f"{ism_tok} {nisba_tok}" in et[:260]:
                matching_mujam_pids.append(int(m_pid))
        if len(matching_mujam_pids) == 1:
            target_pid = matching_mujam_pids[0]
            if (int(ext_pid), target_pid) not in existing_same and (target_pid, int(ext_pid)) not in existing_same:
                db.add(
                    PersonRelation(
                        person_id=int(ext_pid),
                        related_person_id=target_pid,
                        relation_kind="same_person_as",
                        related_name_norm=ext_norm,
                        source_note=f"external_mujam_nisba_reconciler_v5: Matched {ext_ar} to unique Mu'jam entry {target_pid} attesting {nisba_tok}.",
                        confidence=95,
                    )
                )
                existing_same.add((int(ext_pid), target_pid))
                added += 1
    if commit and added:
        db.commit()
    return added


class Interval:
    __slots__ = ("lo", "hi")

    def __init__(self, lo: int, hi: int):
        self.lo = lo
        self.hi = hi

    def tighten(self, lo: int, hi: int) -> bool:
        """Intersect with [lo, hi]; return True if it changed. Never inverts —
        a would-be-empty intersection is refused (the caller flags conflict)."""
        new_lo = max(self.lo, lo)
        new_hi = min(self.hi, hi)
        if new_lo > new_hi:
            return False
        if new_lo == self.lo and new_hi == self.hi:
            return False
        self.lo, self.hi = new_lo, new_hi
        return True

    def would_conflict(self, lo: int, hi: int) -> bool:
        return max(self.lo, lo) > min(self.hi, hi)


def build_tabaqat(
    db: Session,
    *,
    source_book_ids=None,
    book_ids=None,
    on_progress: ProgressCallback | None = None,
    commit: bool = True,
) -> dict[str, int]:
    def progress(phase: str, done: int, total: int) -> None:
        if on_progress is not None:
            on_progress(phase, done, total)

    db.execute(delete(PersonGeneration))
    db.flush()

    intervals: dict[int, Interval] = {}
    method: dict[int, str] = {}
    evidence: dict[int, list[str]] = defaultdict(list)
    anchored: set[int] = set()

    # 1. Fixed Imam layers.
    person_rows = db.execute(
        select(Person.id, Person.canonical_name_norm, Person.canonical_name_ar, Person.kind)
    ).all()
    name_to_pid: dict[str, int] = {}
    for pid, name_norm, name_ar, kind in person_rows:
        name_to_pid.setdefault(name_norm, pid)
        gen = MASUM_GENERATIONS.get(name_norm)
        if gen is not None:
            intervals[pid] = Interval(gen, gen)
            method[pid] = "imam_fixed"
            anchored.add(pid)
            evidence[pid].append(f"Fixed Imam layer {gen}.")

    # 2. Imam-companionship & early death-year anchors. A companion of an Imam at
    #    layer G narrates from him, so sits at layer G+1 (soft width +/-1).
    imam_layers_by_person: dict[int, list[int]] = defaultdict(list)
    stmt_rows = db.execute(
        select(
            RijalStatement.entry_id,
            RijalStatement.metadata_json,
            RijalStatement.quote_raw,
        ).where(RijalStatement.statement_type == "tabaqah_membership")
    ).all()
    pid_to_name_norm: dict[int, str] = {
        int(pid): str(name_norm or "") for pid, name_norm, _, _ in person_rows
    }
    entry_to_pids: dict[int, set[int]] = defaultdict(set)
    for pid, entry_id in db.execute(
        select(Person.id, Person.primary_entry_id).where(Person.primary_entry_id.isnot(None))
    ):
        entry_to_pids[int(entry_id)].add(int(pid))
    for pid, entry_id in db.execute(
        select(PersonEntryLink.person_id, PersonEntryLink.entry_id).where(
            PersonEntryLink.link_type.in_(_SUBJECT_ENTRY_LINK_TYPES)
        )
    ):
        entry_to_pids[int(entry_id)].add(int(pid))

    for entry_id, meta, quote_raw in stmt_rows:
        pids = entry_to_pids.get(int(entry_id))
        if not pids:
            continue
        for pid in pids:
            if pid in anchored and method.get(pid) == "imam_fixed":
                continue
            subj_norms = {pid_to_name_norm.get(pid, "")} - {""}
            gens = imam_generations_from_statement(
                meta if isinstance(meta, dict) else None,
                quote_raw,
                subject_names_norm=subj_norms or None,
            )
            if gens:
                imam_layers_by_person[pid].extend(gens)

    # Supplement unanchored entries that record an explicit 1st-century death year
    # (e.g. `مات بالمدينة سنة (78)` for Jabir b. 'Abd Allah).
    early_death_rows = db.execute(
        select(RijalEntry.id, RijalEntry.text_normalised).where(
            RijalEntry.text_normalised.like(f"%{_n('سنة')}%")
        )
    ).all()
    for entry_id, text_norm in early_death_rows:
        pids = entry_to_pids.get(int(entry_id))
        if not pids or not text_norm:
            continue
        m_yr = _EARLY_DEATH_YEAR_RE.search(text_norm[:1200])
        if not m_yr:
            continue
        yr = int(m_yr.group(1))
        if yr < 1 or yr > 110:
            continue
        inferred_imam_layers = [0] if yr <= 65 else [1, 2]
        for pid in pids:
            if (pid in anchored and method.get(pid) == "imam_fixed") or pid in imam_layers_by_person:
                continue
            imam_layers_by_person[pid].extend(inferred_imam_layers)
            evidence[pid].append(f"Early death year {yr} AH.")

    # Propagate biographical anchors across same_person_as identity clusters so
    # external_rijal and mujam_entry records for the same person share anchors.
    clusters = same_person_clusters(db)
    seen_clusters: set[frozenset[int]] = set()
    for members in clusters.values():
        key = frozenset(int(m) for m in members)
        if len(key) < 2 or key in seen_clusters:
            continue
        seen_clusters.add(key)
        merged_layers: list[int] = []
        for m_pid in sorted(key):
            if method.get(m_pid) == "imam_fixed":
                continue
            merged_layers.extend(imam_layers_by_person.get(m_pid, ()))
        if merged_layers:
            dedup_layers = sorted(set(merged_layers))
            for m_pid in sorted(key):
                if method.get(m_pid) == "imam_fixed":
                    continue
                if not imam_layers_by_person.get(m_pid):
                    evidence[m_pid].append("Inherited anchor via same_person_as identity link.")
                imam_layers_by_person[m_pid] = list(dedup_layers)

    for pid, layers in imam_layers_by_person.items():
        lo = min(layers) + 1 - 1
        hi = max(layers) + 1 + 1
        intervals[pid] = Interval(max(GEN_MIN, lo), min(GEN_MAX, hi))
        method[pid] = "ashab_anchor"
        anchored.add(pid)
        imams = ", ".join(str(g) for g in sorted(set(layers)))
        evidence[pid].append(f"Companion of Imam layer(s) {{{imams}}} -> generation ~{min(layers)+1}.")

    stats_anchors = len(anchored)

    # 3. Confident edges from resolved adjacent person mentions.
    selected_book_ids = _select_book_ids(db, source_book_ids, book_ids)
    edges: set[tuple[int, int]] = set()  # (student_pid, teacher_pid)
    edge_evidence: dict[tuple[int, int], int] = defaultdict(int)
    if selected_book_ids:
        resolved_by_node = _resolved_person_by_node(db, selected_book_ids)
        chain_positions = _chain_position_persons(db, selected_book_ids, resolved_by_node)
        for positions in chain_positions:
            # positions: sorted list of (position, person_id)
            for (p1, s), (p2, t) in zip(positions, positions[1:]):
                if p2 == p1 + 1 and s != t:
                    edges.add((s, t))
                    edge_evidence[(s, t)] += 1

    # Give every edge endpoint a starting interval if unconstrained.
    for s, t in edges:
        intervals.setdefault(s, Interval(GEN_MIN, GEN_MAX))
        intervals.setdefault(t, Interval(GEN_MIN, GEN_MAX))

    # 4. Relaxation to a fixpoint.
    conflicts: set[int] = set()
    for iteration in range(MAX_ITERATIONS):
        changed = False
        for s, t in edges:
            si, ti = intervals[s], intervals[t]
            # gen(student) = gen(teacher) + 1
            if si.would_conflict(ti.lo + 1, ti.hi + 1):
                # Only flag a real contradiction when the edge is corroborated
                # (seen in >= 2 chains); a lone edge is likely a misresolution
                # on one side, not a generation conflict for both persons.
                if edge_evidence[(s, t)] >= 2:
                    # Fixed Imam layers and explicit classical companionship
                    # anchors are ground truth — a late mursal edge (`X عن جابر`
                    # skipping intermediaries) must not demote a Companion to
                    # `conflict`. Only demote unanchored endpoints.
                    if method.get(s) not in ("imam_fixed", "ashab_anchor"):
                        conflicts.add(s)
                    if method.get(t) not in ("imam_fixed", "ashab_anchor"):
                        conflicts.add(t)
                continue
            if si.tighten(ti.lo + 1, ti.hi + 1):
                changed = True
            if ti.tighten(si.lo - 1, si.hi - 1):
                changed = True
        progress("relax", iteration + 1, MAX_ITERATIONS)
        if not changed:
            break

    # 5. Persist. Only persons with an anchor or a confident edge get a row.
    edge_persons = {p for edge in edges for p in edge}
    rows: list[dict] = []
    propagated = 0
    for pid, iv in intervals.items():
        is_anchor = pid in anchored
        has_edge = pid in edge_persons
        if not is_anchor and not has_edge:
            continue
        if pid in conflicts:
            m = "conflict"
        elif is_anchor and has_edge:
            m = "anchor_and_propagated"
        elif is_anchor:
            m = method.get(pid, "ashab_anchor")
        else:
            m = "propagated"
            propagated += 1
        point = iv.lo if iv.lo == iv.hi else (iv.lo if is_anchor else (iv.lo + iv.hi) // 2)
        summ = " ".join(evidence.get(pid, [])) or (
            f"Propagated from {edge_evidence and ''}transmission edges to [{iv.lo}, {iv.hi}]."
        )
        rows.append({
            "person_id": pid,
            "gen_lo": iv.lo,
            "gen_hi": iv.hi,
            "gen_point": point,
            "method": m,
            "evidence_summary": summ[:1000],
            "evidence_json": {"lo": iv.lo, "hi": iv.hi, "anchor": is_anchor, "edges": has_edge},
            "resolver_version": TABAQAT_VERSION,
        })

    db.bulk_insert_mappings(PersonGeneration, rows)
    if commit:
        db.commit()

    return {
        "persons_constrained": len(rows),
        "imam_fixed": sum(1 for r in rows if r["method"] == "imam_fixed"),
        "ashab_anchors": stats_anchors - sum(1 for r in rows if r["method"] == "imam_fixed"),
        "propagated_only": propagated,
        "conflicts": len(conflicts),
        "edges": len(edges),
        "tight_points": sum(1 for r in rows if r["gen_lo"] == r["gen_hi"]),
    }


def refine_with_tabaqat(
    db: Session,
    *,
    source_book_ids=None,
    book_ids=None,
    tolerance: int = 1,
    on_progress: ProgressCallback | None = None,
    commit: bool = True,
) -> dict[str, int]:
    """Disambiguate ambiguous mentions using generation constraints.

    For an ambiguous imam or narrator node whose candidates all have a known
    generation, the nearest resolved neighbour with a known generation fixes
    the expected layer (each chain step is one layer): gen(node) =
    gen(neighbour) - (node_pos - neighbour_pos). If exactly one candidate lands
    within `tolerance` of that expected layer, the node is upgraded to
    ``resolved`` with a tabaqa dalil; its previous ambiguous rows are replaced.

    This is the mechanism that turns «أبو جعفر ع» into al-Baqir (layer 4) vs
    al-Jawad (layer 8) from the surrounding narrators. Conservative: candidates
    with unknown generation are never pruned, so nodes stay honestly ambiguous
    unless the evidence is decisive.
    """
    from eshia_research.models import Person as _Person

    selected_book_ids = _select_book_ids(db, source_book_ids, book_ids)
    stats = {"imam_disambiguated": 0, "narrator_disambiguated": 0, "nodes_examined": 0}
    if not selected_book_ids:
        return stats

    # `gen_point` (any non-conflict layer) is fine for testing whether a
    # CANDIDATE fits; `reliable_gen` (anchor-derived only) is what may fix the
    # expected layer — a propagated-only neighbour is advisory noise and must
    # not anchor disambiguation.
    gen_rows = db.execute(
        select(
            PersonGeneration.person_id,
            PersonGeneration.gen_point,
            PersonGeneration.method,
        ).where(PersonGeneration.gen_point.isnot(None))
    ).all()
    gen_point: dict[int, int] = {
        pid: pt for pid, pt, m in gen_rows if m != "conflict"
    }
    reliable_gen: dict[int, int] = {
        pid: pt for pid, pt, m in gen_rows if m in RELIABLE_GEN_METHODS
    }
    person_name_ar: dict[int, str] = {
        pid: name for pid, name in db.execute(select(_Person.id, _Person.canonical_name_ar))
    }

    chains = db.execute(
        select(Chain.id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .where(Hadith.book_id.in_(selected_book_ids))
        .order_by(Chain.id)
    ).scalars().all()

    total = len(chains)
    for done, chain_id in enumerate(chains, start=1):
        nodes = db.execute(
            select(ChainNode.id, ChainNode.position, ChainNode.node_type)
            .where(ChainNode.chain_id == chain_id)
            .order_by(ChainNode.position)
        ).all()
        # Current resolutions per node.
        node_res: dict[int, list[MentionResolution]] = {}
        for node_id, _, _ in nodes:
            node_res[node_id] = db.execute(
                select(MentionResolution)
                .where(
                    MentionResolution.chain_node_id == node_id,
                    MentionResolution.resolver_version == PERSON_RESOLVER_VERSION,
                )
                .order_by(MentionResolution.rank)
            ).scalars().all()

        # Anchor generations from currently-resolved single-person nodes — only
        # those whose generation is anchor-derived (reliable), so noise never
        # sets the expected layer.
        anchor_gen: dict[int, int] = {}  # position -> generation
        for node_id, position, _ in nodes:
            rows = node_res[node_id]
            if (
                len(rows) == 1
                and rows[0].status in ("resolved", "via_collective")
                and rows[0].person_id in reliable_gen
            ):
                anchor_gen[position] = reliable_gen[rows[0].person_id]

        if not anchor_gen:
            if on_progress and done % 1000 == 0:
                on_progress("refine", done, total)
            continue

        for node_id, position, node_type in nodes:
            rows = node_res[node_id]
            if len(rows) < 2 or any(r.status not in ("ambiguous",) for r in rows):
                continue
            stats["nodes_examined"] += 1
            candidate_pids = [r.person_id for r in rows if r.person_id is not None]
            cand_gens = {pid: gen_point.get(pid) for pid in candidate_pids}
            if any(g is None for g in cand_gens.values()):
                # Some candidate has unknown generation — cannot safely prune.
                continue
            # Nearest anchor by chain distance.
            nearest = min(anchor_gen, key=lambda pr: abs(position - pr))
            expected = anchor_gen[nearest] - (position - nearest)
            survivors = [pid for pid in candidate_pids if abs(cand_gens[pid] - expected) <= tolerance]
            if len(survivors) != 1:
                continue
            winner = survivors[0]
            # Replace this node's resolutions with a single tabaqa-resolved row.
            for r in rows:
                db.delete(r)
            db.flush()
            db.add(MentionResolution(
                chain_node_id=node_id,
                person_id=winner,
                rank=1,
                status="resolved",
                method="tabaqat_disambiguated",
                evidence_summary=(
                    f"Generation {gen_point[winner]} fits the chain: expected ~{expected} "
                    f"from {person_name_ar.get(_anchor_person(node_res, nodes, nearest))} "
                    f"(gen {anchor_gen[nearest]}, {abs(position - nearest)} step(s) away). "
                    f"Chosen {person_name_ar.get(winner)} over "
                    f"{len(candidate_pids) - 1} generation-incompatible candidate(s)."
                ),
                evidence_json={"expected_gen": expected, "winner_gen": gen_point[winner],
                               "anchor_position": nearest, "tolerance": tolerance},
                resolver_version=PERSON_RESOLVER_VERSION,
            ))
            if node_type == "imam":
                stats["imam_disambiguated"] += 1
            else:
                stats["narrator_disambiguated"] += 1
        if on_progress and done % 1000 == 0:
            on_progress("refine", done, total)

    if commit:
        db.commit()
    return stats


def _anchor_person(node_res, nodes, position: int) -> int | None:
    for node_id, pos, _ in nodes:
        if pos == position:
            rows = node_res.get(node_id, [])
            if rows:
                return rows[0].person_id
    return None


def _select_book_ids(db: Session, source_book_ids, book_ids) -> list[int]:
    query = db.query(Book.id)
    if book_ids:
        query = query.filter(Book.id.in_(book_ids))
    else:
        selected = tuple(source_book_ids or CANONICAL_FOUR_BOOK_SOURCE_IDS)
        query = query.filter(Book.source_book_id.in_(selected))
    return [row[0] for row in query.all()]


def _resolved_person_by_node(db: Session, book_ids: list[int]) -> dict[int, int]:
    """chain_node_id -> person_id for uniquely resolved mentions only."""
    rows = db.execute(
        select(MentionResolution.chain_node_id, MentionResolution.person_id)
        .join(ChainNode, ChainNode.id == MentionResolution.chain_node_id)
        .join(Chain, Chain.id == ChainNode.chain_id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .where(
            Hadith.book_id.in_(book_ids),
            MentionResolution.resolver_version == PERSON_RESOLVER_VERSION,
            MentionResolution.status == "resolved",
            MentionResolution.person_id.isnot(None),
        )
    ).all()
    return {node_id: pid for node_id, pid in rows}


_UNSPLIT_GAP_TOKEN_RE = re.compile(
    _n(r"(?:\bعمن\b|\bرفعه\b|\bيرفعه\b|\bمرفوعا\b|\bمرسلا\b|\bمضطربا\b)")
)


def _chain_position_persons(
    db: Session, book_ids: list[int], resolved_by_node: dict[int, int]
) -> list[list[tuple[int, int]]]:
    """Per chain, the sorted (position, person_id) of its resolved nodes.

    Nodes whose raw surface still carries an unsplit gap/anonymizer marker
    (`عمن`, `رفعه`, `مرسلا`) are excluded so adjacent positions across a gap
    never form a spurious direct student->teacher constraint.
    """
    rows = db.execute(
        select(ChainNode.chain_id, ChainNode.position, ChainNode.id, ChainNode.raw_token)
        .join(Chain, Chain.id == ChainNode.chain_id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .where(Hadith.book_id.in_(book_ids))
        .order_by(ChainNode.chain_id, ChainNode.position)
    ).all()
    by_chain: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for chain_id, position, node_id, raw_token in rows:
        if raw_token and _UNSPLIT_GAP_TOKEN_RE.search(_n(raw_token)):
            continue
        pid = resolved_by_node.get(node_id)
        if pid is not None:
            by_chain[chain_id].append((position, pid))
    return list(by_chain.values())
