"""Materialise al-Khoei's explicit and tentative same-person & relational evidence.

Phase A stored Mu'jam tamyiz snippets as `person_entry_links` rows. This pass:
1. Refreshes truncated `tamyiz_discussion` quotes from `RijalEntry.text_normalised`
   so preceding hedges (`و لا يبعد`, `و يحتمل`, `قيل`) and negations (`لا يمكن`,
   `يبعد`) before `اتحاده مع` are preserved verbatim.
2. Distinguishes:
   - Definite identity (`same_person_as`): head-anchored target match or neighbour
     reference (`متحد مع من بعده/قبله`, `تقدم بعنوان X`) with zero negation or hedge.
   - Tentative / reported identity (`tentative_same_person_as`): hedged formulas
     (`لا يبعد اتحاده`, `يحتمل اتحاده`, `قيل إنه`, `لعله متحد`) — stored as inspectable
     relations (`confidence=65`) and NEVER collapsed in `same_person_clusters`.
   - Occupational / client / kinship modifiers (`مؤذن فلان`, `مولى فلان`, `غلام فلان`,
     `أخو فلان`, `والد فلان`, `كاتب فلان`, `وكيل فلان`) — extracted as typed non-identity
     relations and NEVER mistaken for the identity target itself.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
import dataclasses
import re

from sqlalchemy import and_, delete, func, select
from sqlalchemy.orm import Session

from eshia_research.models import Person, PersonEntryLink, PersonRelation, RijalEntry
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.rijal.person_builder import extract_tamyiz_quotes


def _n(text: str | None) -> str:
    return normalise_arabic_persian(text or "").strip()


def _fold_case_and_ibn(norm_text: str) -> str:
    """Fold genitive/accusative `أبي/أبا` -> `أبو` and `ابن` -> `بن` for head matching."""
    folded = re.sub(r"(?:(?<=^)|(?<=\s))(?:ابی|ابا)(?=\s)", "ابو", _n(norm_text))
    folded = re.sub(r"(?:(?<=^)|(?<=\s))ابن(?=\s)", "بن", folded)
    folded = folded.replace("الرحمان", "الرحمن")
    return " ".join(folded.split())


_MUSHTARAK_MARKERS = {_n("مشترك"), _n("مشترک"), _n("مردد بين")}
_NEXT_HEAD_RE = re.compile(_n(r"^(?:من|ما)\s+(?:بعده|ياتي\s+بعده)\b|^لاحقه\b"))
_PREV_HEAD_RE = re.compile(_n(r"^(?:من|ما)\s+(?:قبله|تقدمه)\b|^سابقه\b"))
_SAME_PERSON_MARKERS = (
    _n("متحد مع"),
    _n("اتحاده مع"),
    _n("يأتي بعنوان"),
    _n("یاتی بعنوان"),
    _n("تقدم بعنوان"),
    _n("تقدمت ترجمته بعنوان"),
    _n("تأتي ترجمته بعنوان"),
)

# Negations & refutations (note: `(?<!لا )يبعد` avoids matching tentative `لا يبعد`!).
_NEGATED_RE = re.compile(
    _n(
        r"لكن الامر علي خلاف|فكيف يمكن اتحاد|لا يمكن اتحاد|لم يثبت اتحاد|لم تثبت اتحاد|"
        r"لا شاهد عل|لا دليل عل|(?<!لا\s)يبعد\s+(?:ال)?اتحاد|بعيد الاتحاد|"
        r"لا وجه للاتحاد|لا وجه لاتحاده|لا اثر له|لا يساعد عليه|غير ظاهر|"
        r"محل تامل|محل نظر|فهو،?\s*و\s*الا\s+فهو|(?:ان|لو)\s+ثبت\s+اتحاد|"
        r"بطلان اتحاد|فساد اتحاد|توهم اتحاد|زعم اتحاد|مغاير ل"
    )
)

# Tentative / hedged / merely reported identifications -> `tentative_same_person_as`
_TENTATIVE_RE = re.compile(
    _n(
        r"لا\s*يبعد\s+(?:ال)?اتحاد|يحتمل\s+(?:ال)?اتحاد|احتمل\s+.*اتحاد|"
        r"احتمال\s+(?:ال)?اتحاد|قيل\s+(?:في\s+)?(?:انه|باتحاد|اتحاد)|"
        r"لعل(?:ه)?\s+(?:هو|متحد)|ربما\s+يتحد|اشبه\s+باتحاد"
    )
)

_TARGET_STOP_MARKERS = tuple(
    _n(s)
    for s in (
        ".",
        "۔",
        " اختلاف الكتب",
        " اختلاف الکتب",
        " طريق الشيخ",
        " طریق الشیخ",
        " طريق الصدوق",
        " طریق الصدوق",
        " روى الشيخ",
        " روی الشیخ",
        " الذی روی",
        " الذي روى",
    )
)

_OCCUPATIONAL_OR_CLIENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("muadhdhin_of", re.compile(_n(r"\b(?:مؤذن|موذن)\s+([^\n.،؛()]{4,60})"))),
    ("mawla", re.compile(_n(r"\bمولي\s+(?!بني\b|آل\b|ال\b)([^\n.،؛()]{4,60})"))),
    ("ghulam_of", re.compile(_n(r"\bغلام\s+([^\n.،؛()]{4,60})"))),
    ("katib_of", re.compile(_n(r"\bكاتب\s+([^\n.،؛()]{4,60})"))),
    ("wakil_of", re.compile(_n(r"\bوكيل\s+([^\n.،؛()]{4,60})"))),
)

_ORTHO_ISM_PAIRS = frozenset(
    {
        frozenset({_n("عمر"), _n("عمرو")}),
        frozenset({_n("جهم"), _n("جهيم")}),
        frozenset({_n("اسلم"), _n("سليم")}),
        frozenset({_n("بريد"), _n("يزيد")}),
        frozenset({_n("حريز"), _n("حذيفة")}),
        frozenset({_n("الحسن"), _n("الحسين")}),
        frozenset({_n("حسن"), _n("حسين")}),
    }
)


@dataclasses.dataclass
class SamePersonLinkStats:
    tamyiz_links_refreshed: int = 0
    tamyiz_links_examined: int = 0
    relation_rows_created: int = 0
    pairs_created: int = 0
    tentative_pairs_created: int = 0
    occupational_relations_created: int = 0
    skipped_mushtarak: int = 0
    skipped_no_target: int = 0
    skipped_ambiguous_target: int = 0
    skipped_proxy: int = 0
    skipped_negated: int = 0
    negated_relations_removed: int = 0
    existing_relations: int = 0
    method_counts: Counter[str] = dataclasses.field(default_factory=Counter)


@dataclasses.dataclass(frozen=True)
class _PersonLite:
    id: int
    name_norm: str
    folded_words: tuple[str, ...]
    opening_folded: str
    kind: str
    primary_entry_id: int | None
    entry_number: int | None
    book_id: int | None


def _contains_any(text: str, markers: Iterable[str]) -> bool:
    return any(marker and marker in text for marker in markers)


def _relation_note(method: str, quote: str | None) -> str:
    clean = " ".join((quote or "").split())
    if len(clean) > 430:
        clean = clean[:427] + "..."
    return f"al-Khoei tamyiz:{method}: {clean}"


def _split_pre_and_target_segment(quote_norm: str) -> tuple[str, str] | None:
    best: tuple[int, str] | None = None
    for marker in _SAME_PERSON_MARKERS:
        pos = quote_norm.find(marker)
        if pos >= 0 and (best is None or pos < best[0]):
            best = (pos, marker)
    if best is None:
        return None
    pos, marker = best
    pre = quote_norm[: pos + len(marker)]
    segment = quote_norm[pos + len(marker) :].strip(" :،؛(«")
    end = len(segment)
    for stop in _TARGET_STOP_MARKERS:
        spos = segment.find(stop)
        if spos >= 0:
            end = min(end, spos)
    return pre, segment[:end].strip(" :،؛)»")


def _leading_ism(folded_words: tuple[str, ...]) -> str | None:
    """Return explicit personal given name (ism), or None if kunya/nisba/laqab-headed."""
    if not folded_words:
        return None
    w0 = folded_words[0]
    if w0 in ("ابو", "ام", "ابن", "بنت", "اخو", "مولي"):
        return None
    # Single-word nisba/laqab title like `العقيلي` or `المؤذن`
    if len(folded_words) == 1 and w0.startswith("ال"):
        return None
    if w0 == "عبد" and len(folded_words) >= 2:
        return f"{w0} {folded_words[1]}"
    return w0


def _isms_compatible(a: _PersonLite, b: _PersonLite) -> bool:
    """Verify two entries do not have conflicting explicit first names (unless ortho variant)."""
    ia = _leading_ism(a.folded_words)
    ib = _leading_ism(b.folded_words)
    if ia is None or ib is None:
        return True
    ia_bare = ia[2:] if ia.startswith("ال") and len(ia) > 4 else ia
    ib_bare = ib[2:] if ib.startswith("ال") and len(ib) > 4 else ib
    if ia == ib or ia_bare == ib_bare:
        return True
    if frozenset({ia, ib}) in _ORTHO_ISM_PAIRS or frozenset({ia_bare, ib_bare}) in _ORTHO_ISM_PAIRS:
        return True
    return False


def _build_person_indexes(
    db: Session,
) -> tuple[
    dict[int, _PersonLite],
    dict[int, int],
    dict[tuple[int | None, int], int],
    dict[tuple[str, ...], list[_PersonLite]],
]:
    rows = db.execute(
        select(
            Person.id,
            Person.canonical_name_norm,
            Person.kind,
            Person.primary_entry_id,
            RijalEntry.entry_number,
            RijalEntry.book_id,
            func.substr(RijalEntry.text_normalised, 1, 160),
        )
        .select_from(Person)
        .outerjoin(RijalEntry, RijalEntry.id == Person.primary_entry_id)
        .where(Person.origin == "mujam_entry")
    ).all()

    people: dict[int, _PersonLite] = {}
    entry_to_person: dict[int, int] = {}
    entry_number_to_person: dict[tuple[int | None, int], int] = {}
    words_to_people: defaultdict[tuple[str, ...], list[_PersonLite]] = defaultdict(list)

    for pid, name_norm, kind, entry_id, entry_number, book_id, opening_txt in rows:
        nn = _n(name_norm)
        fwords = tuple(_fold_case_and_ibn(nn).split())
        person = _PersonLite(
            id=pid,
            name_norm=nn,
            folded_words=fwords,
            opening_folded=_fold_case_and_ibn(opening_txt or ""),
            kind=kind,
            primary_entry_id=entry_id,
            entry_number=entry_number,
            book_id=book_id,
        )
        people[pid] = person
        if entry_id is not None:
            entry_to_person[entry_id] = pid
        if entry_number is not None:
            entry_number_to_person[(book_id, entry_number)] = pid
        if person.kind != "bare_form_proxy" and fwords and len(" ".join(fwords)) >= 6:
            words_to_people[fwords].append(person)

    return people, entry_to_person, entry_number_to_person, words_to_people


def _clean_word_tokens(segment: str) -> list[str]:
    folded = _fold_case_and_ibn(segment)
    out: list[str] = []
    for raw_w in folded.split():
        w = raw_w.strip("،.:؛()«»[]-")
        if w:
            out.append(w)
    return out


def _target_from_head_anchored_name(
    target_segment: str,
    current: _PersonLite,
    words_to_people: dict[tuple[str, ...], list[_PersonLite]],
) -> tuple[int | None, str]:
    """Match ONLY a person title standing at the very head (word 0) of `target_segment`.

    Prevents matching fathers (`الحارث بن [محمد بن النعمان]`), occupational/client
    possessives (`مؤذن [علي بن يقطين]`, `مولى [...]`), siblings (`أخو [...]`), or
    narrators inside relative clauses (`الذي روى [...]`).
    """
    seg_words = _clean_word_tokens(target_segment)
    if not seg_words:
        return None, "empty-segment"

    max_w = min(len(seg_words), 12)
    for end in range(max_w, 0, -1):
        prefix = tuple(seg_words[:end])
        cands = [p for p in words_to_people.get(prefix, ()) if p.id != current.id]
        if not cands:
            continue
        # Never accept a truncated prefix when the segment continues the nasab (`... بن X`)
        next_word = seg_words[end] if end < len(seg_words) else ""
        if next_word in ("بن", "ابن"):
            return None, "truncated-nasab-prefix"
        # Require ism compatibility on head-anchored matches unless exact multi-word title
        tail_words = seg_words[end : end + 7]
        epithet_words = [
            w for w in tail_words if w not in (_n("المتقدم"), _n("الاتي"), _n("هذا"))
        ]
        if len(cands) > 1 and epithet_words:
            ep_phrase = " ".join(epithet_words[:4])
            narrowed = [
                p
                for p in cands
                if ep_phrase in p.opening_folded
                or all(ew in p.opening_folded for ew in epithet_words[:3])
            ]
            if len(narrowed) == 1:
                cands = narrowed
        if len(cands) > 1 and _n("المتقدم") in tail_words and current.entry_number is not None:
            cands = [
                p
                for p in cands
                if p.entry_number is not None and p.entry_number < current.entry_number
            ]
            if len(cands) > 1:
                cands = [max(cands, key=lambda p: p.entry_number or 0)]
        elif len(cands) > 1 and _n("الاتي") in tail_words and current.entry_number is not None:
            cands = [
                p
                for p in cands
                if p.entry_number is not None and p.entry_number > current.entry_number
            ]
            if len(cands) > 1:
                cands = [min(cands, key=lambda p: p.entry_number or 10**9)]

        cands = [p for p in cands if _isms_compatible(current, p)]
        if len(cands) == 1:
            return cands[0].id, "head_anchored_name"
        if len(cands) > 1:
            return None, "ambiguous-head-name"
    return None, "no-head-name"


def refresh_tamyiz_entry_links(db: Session) -> int:
    """Re-extract sentence-anchored `tamyiz_discussion` quotes from Mu'jam entries."""
    entry_rows = db.execute(
        select(RijalEntry.id, RijalEntry.text_normalised)
        .join(PersonEntryLink, PersonEntryLink.entry_id == RijalEntry.id)
        .where(PersonEntryLink.link_type == "tamyiz_discussion")
        .distinct()
    ).all()
    quotes_by_eid: dict[int, str] = {}
    for eid, text_norm in entry_rows:
        qs = extract_tamyiz_quotes(text_norm or "")
        if qs:
            # Join multiple tamyiz remarks in the same entry with ` | ` so none is dropped
            quotes_by_eid[int(eid)] = " | ".join(qs)

    updated = 0
    for link in db.scalars(
        select(PersonEntryLink).where(PersonEntryLink.link_type == "tamyiz_discussion")
    ):
        new_q = quotes_by_eid.get(link.entry_id)
        if new_q and link.evidence_quote != new_q:
            link.evidence_quote = new_q
            updated += 1
    if updated:
        db.flush()
    return updated


def materialize_same_person_relations(
    db: Session,
    *,
    refresh_quotes: bool = True,
    commit: bool = True,
) -> SamePersonLinkStats:
    """Rebuild tool-owned `same_person_as`, `tentative_same_person_as`, and occupational edges."""
    stats = SamePersonLinkStats()
    if refresh_quotes:
        stats.tamyiz_links_refreshed = refresh_tamyiz_entry_links(db)

    people, entry_to_person, entry_number_to_person, words_to_people = _build_person_indexes(db)

    # Cleanly remove all previously generated al-Khoei tamyiz identity/occupational edges
    # while preserving non-tamyiz manual or nasab (`father`, etc.) relations untouched.
    removed = db.execute(
        delete(PersonRelation).where(
            PersonRelation.source_note.like("al-Khoei tamyiz:%")
        )
    )
    stats.negated_relations_removed = int(removed.rowcount or 0)
    db.flush()

    existing: set[tuple[int, str, str]] = {
        (pid, rkind, _n(rname))
        for pid, rkind, rname in db.execute(
            select(
                PersonRelation.person_id,
                PersonRelation.relation_kind,
                PersonRelation.related_name_norm,
            )
        )
    }

    links = db.execute(
        select(
            PersonEntryLink.person_id,
            PersonEntryLink.evidence_quote,
            PersonEntryLink.entry_id,
        ).where(PersonEntryLink.link_type == "tamyiz_discussion")
    ).all()

    for current_pid, full_quote, entry_id in links:
        current = people.get(current_pid)
        if current is None and entry_id is not None:
            mapped_pid = entry_to_person.get(entry_id)
            current = people.get(mapped_pid) if mapped_pid is not None else None
        if current is None:
            stats.skipped_no_target += 1
            continue
        if current.kind == "bare_form_proxy":
            stats.skipped_proxy += 1
            continue

        sub_quotes = [sq.strip() for sq in (full_quote or "").split(" | ") if sq.strip()]
        for quote in sub_quotes:
            stats.tamyiz_links_examined += 1
            quote_norm = _n(quote)

            # Extract explicit occupational/client relationships (`مؤذن علي بن يقطين`, etc.)
            for rel_kind, rel_re in _OCCUPATIONAL_OR_CLIENT_PATTERNS:
                for occ_m in rel_re.finditer(quote_norm):
                    occ_seg = occ_m.group(1)
                    occ_words = _clean_word_tokens(occ_seg)
                    for end in range(min(len(occ_words), 8), 0, -1):
                        cand_p = [
                            p
                            for p in words_to_people.get(tuple(occ_words[:end]), ())
                            if p.id != current.id
                        ]
                        if len(cand_p) == 1:
                            rel_target = cand_p[0]
                            key = (current.id, rel_kind, rel_target.name_norm)
                            if key not in existing:
                                db.add(
                                    PersonRelation(
                                        person_id=current.id,
                                        related_person_id=rel_target.id,
                                        relation_kind=rel_kind,
                                        related_name_norm=rel_target.name_norm,
                                        source_note=_relation_note(rel_kind, quote),
                                        confidence=85,
                                    )
                                )
                                existing.add(key)
                                stats.occupational_relations_created += 1
                            break

            if _contains_any(quote_norm, _MUSHTARAK_MARKERS):
                stats.skipped_mushtarak += 1
                continue
            if _NEGATED_RE.search(quote_norm):
                stats.skipped_negated += 1
                stats.method_counts["skipped:explicit-negation"] += 1
                continue

            split = _split_pre_and_target_segment(quote_norm)
            if split is None:
                stats.skipped_no_target += 1
                continue
            pre_clause, target_seg = split
            is_tentative = bool(
                _TENTATIVE_RE.search(pre_clause) or _TENTATIVE_RE.search(target_seg[:80])
            )

            target_pid: int | None = None
            method = ""
            if _NEXT_HEAD_RE.match(target_seg):
                if current.entry_number is not None:
                    t_pid = entry_number_to_person.get(
                        (current.book_id, current.entry_number + 1)
                    )
                    if t_pid is not None and people[t_pid].kind != "bare_form_proxy":
                        target_pid, method = t_pid, "relative_next"
                    else:
                        method = "proxy-neighbour"
            elif _PREV_HEAD_RE.match(target_seg):
                if current.entry_number is not None:
                    t_pid = entry_number_to_person.get(
                        (current.book_id, current.entry_number - 1)
                    )
                    if t_pid is not None and people[t_pid].kind != "bare_form_proxy":
                        target_pid, method = t_pid, "relative_previous"
                    else:
                        method = "proxy-neighbour"
            else:
                target_pid, method = _target_from_head_anchored_name(
                    target_seg, current, words_to_people
                )

            if target_pid is None or target_pid == current.id:
                if "ambiguous" in method:
                    stats.skipped_ambiguous_target += 1
                elif method == "proxy-neighbour":
                    stats.skipped_proxy += 1
                else:
                    stats.skipped_no_target += 1
                stats.method_counts[f"skipped:{method or 'no-target'}"] += 1
                continue

            target = people[target_pid]
            if target.kind == "bare_form_proxy":
                stats.skipped_proxy += 1
                stats.method_counts["skipped:target-proxy"] += 1
                continue
            if not _isms_compatible(current, target):
                stats.skipped_no_target += 1
                stats.method_counts["skipped:incompatible-ism"] += 1
                continue

            rel_kind = "tentative_same_person_as" if is_tentative else "same_person_as"
            conf = 65 if is_tentative else (90 if method.startswith("relative") else 85)
            note_method = f"tentative_{method}" if is_tentative else method

            rows_created_for_pair = 0
            for src, dst in ((current, target), (target, current)):
                key = (src.id, rel_kind, dst.name_norm)
                if key in existing:
                    stats.existing_relations += 1
                    continue
                db.add(
                    PersonRelation(
                        person_id=src.id,
                        related_person_id=dst.id,
                        relation_kind=rel_kind,
                        related_name_norm=dst.name_norm,
                        source_note=_relation_note(note_method, quote),
                        confidence=conf,
                    )
                )
                existing.add(key)
                rows_created_for_pair += 1

            if rows_created_for_pair:
                if is_tentative:
                    stats.tentative_pairs_created += 1
                else:
                    stats.pairs_created += 1
                stats.relation_rows_created += rows_created_for_pair
                stats.method_counts[note_method] += 1

    if commit:
        db.commit()
    else:
        db.flush()

    return stats


def same_person_clusters(
    db: Session,
    person_ids: set[int] | None = None,
    *,
    include_tentative: bool = False,
) -> dict[int, set[int]]:
    """Return transitive identity clusters touching `person_ids`.

    By default (`include_tentative=False`), ONLY confirmed `same_person_as`
    edges are merged; tentative identifications (`لا يبعد اتحاده`, `يحتمل اتحاده`,
    `قيل`) remain distinct persons unless explicitly requested.
    """
    kinds = (
        ("same_person_as", "tentative_same_person_as")
        if include_tentative
        else ("same_person_as",)
    )
    tentative_pairs: set[frozenset[int]] = set()
    if not include_tentative:
        tentative_stmt = select(
            PersonRelation.person_id, PersonRelation.related_person_id
        ).where(
            and_(
                PersonRelation.relation_kind == "tentative_same_person_as",
                PersonRelation.related_person_id.isnot(None),
            )
        )
        tentative_pairs = {
            frozenset((int(a), int(b)))
            for a, b in db.execute(tentative_stmt)
            if a is not None and b is not None and int(a) != int(b)
        }

    stmt = select(PersonRelation.person_id, PersonRelation.related_person_id).where(
        and_(
            PersonRelation.relation_kind.in_(kinds),
            PersonRelation.related_person_id.isnot(None),
        )
    )
    edges = [
        (a, b)
        for a, b in db.execute(stmt)
        if a is not None
        and b is not None
        and frozenset((int(a), int(b))) not in tentative_pairs
    ]

    parent: dict[int, int] = {}

    def find(x: int) -> int:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    for a, b in edges:
        union(a, b)
    if person_ids is not None:
        for pid in person_ids:
            find(pid)

    grouped: defaultdict[int, set[int]] = defaultdict(set)
    for pid in list(parent):
        grouped[find(pid)].add(pid)

    if person_ids is None:
        return {pid: grouped[find(pid)] for pid in parent}
    return {pid: grouped[find(pid)] for pid in person_ids}
