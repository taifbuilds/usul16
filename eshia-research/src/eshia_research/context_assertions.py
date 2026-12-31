"""Contextual evidence for reports. Literal chains and their topology stay untouched."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
import re

from sqlalchemy import and_, delete, select
from sqlalchemy.orm import Session

from eshia_research.isnad.tokenizer import IMAM, NAMED, preprocess_compendium_isnad, tokenize_isnad
from eshia_research.models import (
    Book, Chain, ChainNode, Hadith, HadithSplitReview, MentionResolution, PersonResolutionDecision,
    ReportContextAssertion, StagedChain, StagedChainNode, StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian as norm
from eshia_research.report_groups import _BIHAR_SIGLA
from eshia_research.report_identity import format_staged_uid
from eshia_research.rijal.effective_resolution import ADMIN_REVIEWER, apply_admin_decision
from eshia_research.rijal.person_builder import MASUMIN
from eshia_research.rijal.person_resolver import (
    PERSON_RESOLVER_VERSION, PersonLookup, build_person_lookup, resolve_surface_token,
)

VERSION = "context_v6"
_SIGLA = {
    **{norm(k): v for k, v in _BIHAR_SIGLA.items() if v[:1].isdigit()},
    **{norm(k): v for k, v in {
        "كا": "11005", "الكافي": "11005", "يب": "10083", "التهذيب": "10083",
        "صا": "11002", "الاستبصار": "11002", "يه": "11021", "الفقيه": "11021",
        "ل": "15339", "لى": "15033", "ن": "14032", "ع": "10107", "ير": "15136",
        "سن": "15101", "كنز الكراجكي": "15229", "عدة": "71576", "ف": "15139",
        "ثو": "15151", "مع": "15257", "يد": "15046", "ب": "27041", "فس": "12015",
    }.items()},
}

# The same kunya may denote multiple Imams. Unqualified Abu Abd Allah
# in the dialogue formulas is the conventional title for al-Sadiq.
_ALIASES: dict[str, set[str]] = defaultdict(set)
for canonical, aliases in MASUMIN:
    for alias in aliases:
        if norm(alias) == norm("أبو عبد الله") and norm("الصادق") not in norm(canonical):
            continue
        for case in ("أبو", "أبي", "أبا"):
            key = norm(alias).replace(norm("أبو"), norm(case))
            _ALIASES[key].add(norm(canonical))
for kunya, title in (("أبو الحسن", "الرضا"), ("أبو الحسن", "الكاظم"),
                     ("أبو جعفر", "الباقر"), ("أبو جعفر", "الجواد"),
                     ("أبو عبد الله", "الصادق"), ("أبو الحسن", "الهادي")):
    for case in ("أبو", "أبي", "أبا"):
        key = norm(kunya).replace(norm("أبو"), norm(case))
        _ALIASES[f"{key} {norm(title)}"] = _ALIASES[norm(title)]
_TITLE = "|".join(map(re.escape, sorted(_ALIASES, key=len, reverse=True)))
_FRAME = re.compile(
    norm(r"^[«،:.\s]*و?\s*(?:قال\s*[:،]?\s+)?(?:"
         r"(?P<heard_from>سمعت|سمعنا)|"
         r"(?P<addressed_to>قلت|قلنا|ذكرت|كتبت|سألت|سألنا)|"
         r"(?P<quoted_speaker>قال|فقال|يقول)|"
         r"(?P<reported_action>كان|رأيت|دخلت على|كنت عند|كنا عند|مررت ب))")
    + r"\s+ل?\s*(?P<title>" + _TITLE + r")(?=\s|[.:،»]|$)"
    + norm(r"(?:\s+(?:عليه السلام|صلى الله عليه وآله|ع|ص|7|9)(?=\s|[.:،»]|$))?")
)
_ANAPHOR = re.compile(norm(r"^و?\s*(?:قال\s*[:،]?\s+)?(?:سألته|قلت له)(?=\s|[.:،]|$)"))
_BACKREF = re.compile(norm(r"^و?\s*(?P<ref>عنه|بهذ[اا]?\s*الإسناد|بإسناده)(?=\s|[.:،]|$)"))
_ALIAS_TOKEN = re.compile(r"^(?P<title>" + _TITLE + r")(?=\s|$)")


@dataclass(frozen=True)
class MatnOpening:
    assertion_kind: str
    title: str
    person_id: int | None
    candidate_ids: tuple[int, ...]
    evidence_raw: str


def _index_masum(lookup: PersonLookup) -> dict[str, int]:
    return {lookup.person_name[p]: p for p, kind in lookup.person_kind.items() if kind == "masum"}


def _ids(title, people):
    return tuple(sorted({people[k] for k in _ALIASES.get(title, set()) | {title} if k in people}))


def _opening_text(raw: str) -> str:
    text = norm(raw[:250]).replace("عبدالله", "عبد الله")
    text = re.sub(norm(r"\b(أب[اوي])(?=عبد الله|جعفر|الحسن)"), r"\1 ", text)
    return " ".join(re.sub(r"[()\[\]]", " ", text).split())


def _extract(raw: str, people: dict[str, int]) -> MatnOpening | None:
    text = _opening_text(raw)
    m = _FRAME.match(text)
    if not m:
        return None
    kind = next(k for k, value in m.groupdict().items() if k != "title" and value)
    title = m["title"]
    # Do not mistake the beginning of a narrator's nasab for a title.
    if re.match(norm(r"^(?:بن|ابن|و|أو|\w+ بن)\b"), text[m.end():].strip()):
        return None
    if title in {norm("علي"), norm("الحسن"), norm("الحسين")} and m.end() == m.end("title"):
        return None
    ids = _ids(title, people)
    # The raw opening window, including diacritics, is the cited evidence.
    evidence = raw[:250]
    return MatnOpening(kind, title, ids[0] if len(ids) == 1 else None, ids, evidence)


def extract_matn_opening_masum(matn_raw: str, lookup: PersonLookup | None = None) -> MatnOpening | None:
    """Read only the opening dialogue, never a later quotation in the body."""
    return _extract(matn_raw, _index_masum(lookup) if lookup else {})


def _chain_rows(db, ids, staged):
    """Batch-load authoritative literal identities, ordered by route and position."""
    chains = defaultdict(lambda: defaultdict(list))
    if staged:
        for rid, num, name, pid, status, gap, cands_json in db.execute(
            select(StagedChain.staged_report_id, StagedChain.chain_index,
                   StagedChainNode.surface_norm, StagedChainNode.resolved_person_id,
                   StagedChainNode.resolution_status, StagedChainNode.is_gap,
                   StagedChainNode.candidate_person_ids_json)
            .join(StagedChainNode, StagedChain.id == StagedChainNode.staged_chain_id)
            .where(StagedChain.staged_report_id.in_(ids))
            .order_by(StagedChain.id, StagedChainNode.position)
        ):
            cands = tuple(int(c) for c in (cands_json or []) if c is not None) if status == "ambiguous" else ()
            chains[rid][num + 1].append((name, pid if status == "resolved" else None,
                                        None if gap else NAMED, status == "ambiguous", cands))
    else:
        pos0_ambig: dict[int, list[int]] = defaultdict(list)
        for nid, apid in db.execute(
            select(MentionResolution.chain_node_id, MentionResolution.person_id)
            .join(ChainNode, ChainNode.id == MentionResolution.chain_node_id)
            .join(Chain, Chain.id == ChainNode.chain_id)
            .where(
                Chain.hadith_id.in_(ids),
                ChainNode.position == 0,
                MentionResolution.resolver_version == PERSON_RESOLVER_VERSION,
                MentionResolution.status.in_(("ambiguous", "via_collective")),
                MentionResolution.person_id.isnot(None),
            )
            .order_by(MentionResolution.chain_node_id, MentionResolution.rank)
        ):
            if int(apid) not in pos0_ambig[int(nid)]:
                pos0_ambig[int(nid)].append(int(apid))

        d = PersonResolutionDecision
        m = MentionResolution
        for rid, num, nid, pos, name, kind, pid, status, decision in db.execute(
            select(Chain.hadith_id, Chain.chain_number, ChainNode.id, ChainNode.position,
                   ChainNode.token_normalised, ChainNode.node_type, m.person_id, m.status, d)
            .select_from(Chain).join(ChainNode, ChainNode.chain_id == Chain.id)
            .outerjoin(m, and_(m.chain_node_id == ChainNode.id, m.rank == 1,
                               m.resolver_version == PERSON_RESOLVER_VERSION))
            .outerjoin(d, and_(d.chain_node_id == ChainNode.id, d.reviewer == ADMIN_REVIEWER,
                               d.resolver_version == PERSON_RESOLVER_VERSION))
            .where(Chain.hadith_id.in_(ids)).order_by(Chain.id, ChainNode.position)
        ):
            eff = apply_admin_decision(status, pid, decision)
            cands = tuple(pos0_ambig.get(int(nid), ())) if (pos == 0 and not eff.confident) else ()
            chains[rid][num].append((name, eff.person_id if eff.confident else None,
                                     kind, bool(status or decision), cands))
    return chains


def _antecedent(chains, opening, people, lookup):
    """Return only facts common to every route. Never bridge unresolved gaps."""
    routes = []
    imams = set()
    first_cand_sets: list[tuple[int, ...]] = []
    for nodes in chains.values():
        path = []
        route_first_cands: tuple[int, ...] = ()
        for idx, (name, pid, kind, reviewed, cands) in enumerate(nodes):
            if kind == IMAM or lookup.person_kind.get(pid) == "masum":
                match = _ALIAS_TOKEN.match(_opening_text(name))
                ids = _ids(match["title"], people) if match else ()
                if lookup.person_kind.get(pid) == "masum":
                    ids = (pid,)
                imams.update(ids or (None,))
                break
            if not pid and not reviewed and kind == NAMED:
                surf = resolve_surface_token(lookup, name)
                pid = surf.person_id
                if idx == 0 and not pid and surf.candidate_person_ids:
                    route_first_cands = tuple(surf.candidate_person_ids)
            if idx == 0 and not pid and cands:
                route_first_cands = tuple(cands)
            path.append(pid)
        routes.append(tuple(path))
        first_cand_sets.append(route_first_cands)
    if opening:
        imams.update(opening.candidate_ids or (None,))
    unique = set(routes)
    first = {path[0] if path else None for path in routes}
    path = next(iter(unique)) if len(unique) == 1 else ()
    first_pid = next(iter(first)) if len(first) == 1 else None
    merged_first_cands: tuple[int, ...] = ()
    if first_pid is None and first_cand_sets and all(bool(cs) for cs in first_cand_sets):
        merged_first_cands = tuple(dict.fromkeys(cid for cs in first_cand_sets for cid in cs))[:10]
    return (
        first_pid,
        merged_first_cands,
        path if all(path) else (),
        next(iter(imams)) if len(imams) == 1 else None,
    )


def populate_report_context_assertions(
    db: Session, *, source_book_ids: Sequence[str] | None = None,
    batch_size: int = 2000, commit: bool = False,
) -> dict[str, int]:
    """Rebuild context_v6 for selected reports, retaining scope across batches."""
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    db.flush()
    lookup = build_person_lookup(db)
    people = _index_masum(lookup)
    stats = Counter(reports=0, assertions=0)
    h, sr = Hadith, StagedReport
    review = HadithSplitReview
    hadith = (
        select(h.id, Book.source_book_id, h.public_id, h.volume_start, h.section_title,
               h.isnad_raw, h.matn_raw, h.review_status, review.review_status,
               review.approved_isnad_raw, review.approved_matn_raw)
        .join(Book, Book.id == h.book_id).outerjoin(review, review.hadith_id == h.id)
        .order_by(h.book_id, h.sequence_in_book)
    )
    staged = select(sr.id, sr.source_book_id, sr.volume, sr.metadata_json,
                    sr.isnad_raw, sr.matn_raw).order_by(sr.source_book_id, sr.volume, sr.start_page, sr.id)
    if source_book_ids is not None:
        hadith = hadith.where(Book.source_book_id.in_(source_book_ids))
        staged = staged.where(sr.source_book_id.in_(source_book_ids))
    for is_staged, stmt in ((False, hadith), (True, staged)):
        scope = previous = source = None
        for batch in db.execute(stmt.execution_options(yield_per=batch_size)).partitions(batch_size):
            uids = [format_staged_uid(r[0]) if is_staged else r[2] for r in batch]
            db.execute(delete(ReportContextAssertion).where(
                ReportContextAssertion.parser_version == VERSION, ReportContextAssertion.report_uid.in_(uids)
            ))
            literal = _chain_rows(db, [r[0] for r in batch], is_staged)
            for row, uid in zip(batch, uids):
                stats["reports"] += 1
                if is_staged:
                    rid, sbid, vol, meta, raw, matn = row
                    chapter = (meta or {}).get("chapter")
                else:
                    rid, sbid, _, vol, chapter, raw, matn, status, split, app_raw, app_matn = row
                    if status == "rejected_non_hadith_fragment" or split == "rejected":
                        previous = source = None
                        continue
                    if split == "approved":
                        raw, matn = app_raw, app_matn
                if scope != (sbid, vol, chapter):
                    scope = (sbid, vol, chapter)
                    previous = source = None
                raw, matn = raw or "", matn or ""
                field = "isnad_raw" if raw.strip() else "matn_raw"
                pp = preprocess_compendium_isnad(raw, matn, sbid)
                evidence = raw if raw.strip() else matn

                def emit(kind, field_name, excerpt, **kwargs):
                    stats[kind] += 1
                    stats["assertions"] += 1
                    db.add(ReportContextAssertion(
                        report_uid=uid, assertion_kind=kind, evidence_field=field_name,
                        evidence_raw=excerpt, span_start=0, span_end=len(excerpt),
                        parser_version=VERSION, rule_id=f"{VERSION}.{kind}", **kwargs,
                    ))

                if sbid == "71860":
                    sigla = [norm(s) for s in pp.declared_sigla]
                    if sigla == ["ومنه"] and source:
                        emit("inherited_source_book", field, evidence.partition(":")[0] + ":",
                             resolved_source_book_ids_json=source[1], antecedent_uid=source[0])
                    else:
                        ids = list(dict.fromkeys(_SIGLA[s] for s in sigla if s in _SIGLA))
                        source = (uid, ids) if ids else None

                body = matn
                if not raw.strip() and pp.declared_sigla and ":" in matn:
                    body = matn.partition(":")[2]
                opening = _extract(body, people)
                chains = literal.get(rid)
                if not chains and pp.clean_isnad:
                    chains = {
                        i: [(t.norm, None, t.node_type, False, ()) for t in ch.tokens]
                        for i, ch in enumerate(tokenize_isnad(pp.clean_isnad), 1)
                    }
                single_cnum = next(iter(chains)) if chains and len(chains) == 1 else None
                if opening:
                    emit(opening.assertion_kind, "matn_raw", matn[:len(matn)-len(body)+len(opening.evidence_raw)],
                         chain_number=single_cnum,
                         person_id=opening.person_id, candidate_ids_json=list(opening.candidate_ids),
                         status="resolved" if opening.person_id else "ambiguous" if opening.candidate_ids else "unresolved")

                first, first_cands, path, imam = _antecedent(chains or {}, opening, people, lookup)
                if (not opening and not imam and previous and previous[4]
                        and _ANAPHOR.match(_opening_text(body))):
                    emit("previous_imam", "matn_raw", matn[:100], chain_number=single_cnum,
                         person_id=previous[4], antecedent_uid=previous[0])

                ref = _BACKREF.match(norm(pp.clean_isnad if raw.strip() else body))
                if previous and ref:
                    if ref["ref"] == "عنه" and previous[1]:
                        first = previous[1]
                        first_cands = ()
                        emit("inherited_prefix", field, evidence[:100], chain_number=single_cnum,
                             person_id=first, node_position=0, antecedent_uid=previous[0], status="resolved")
                    elif ref["ref"] == "عنه" and previous[2]:
                        first_cands = previous[2]
                        emit("inherited_prefix", field, evidence[:100], chain_number=single_cnum,
                             person_id=None, candidate_ids_json=list(first_cands),
                             node_position=0, antecedent_uid=previous[0], status="ambiguous")
                    elif ref["ref"] != "عنه" and previous[3]:
                        emit("inherited_chain", field, evidence[:100], chain_number=single_cnum,
                             node_position=0,
                             inherited_person_ids_json=list(previous[3]), antecedent_uid=previous[0])
                previous = (uid, first, first_cands, path, imam)
            db.flush()
    if commit:
        db.commit()
    return dict(stats)
