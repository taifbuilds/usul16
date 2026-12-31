"""Full-library registry and in-place chainer (Usul16 v6).

`hadiths` and `staged_reports` rows are never deleted or rewritten. Only what is
derived from them is rebuilt: Bihar's `chains`, the staged books'
`staged_chains`, and `report_registry`. `iter_corpus_reports` is the one reading
of the corpus that the registry and the lineage graph share.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from types import SimpleNamespace

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from eshia_research.corpus import (
    ALL_SEGMENTED_HADITH_SOURCE_BOOK_IDS,
    BIHAR_DAR_IHYA_SOURCE_BOOK_ID,
    CANONICAL_FOUR_BOOK_SOURCE_IDS,
    SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS,
)
from eshia_research.effective_reports import (
    get_effective_hadith_text,
    is_retired_hadith,
    resolve_retired_uid_redirect,
)
from eshia_research.isnad import tokenizer
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    ChainNodeCandidate,
    Hadith,
    HadithSplitReview,
    MashyakhaExpansion,
    MentionResolution,
    PersonResolutionDecision,
    PersonResolutionExternalReview,
    ReportContextAssertion,
    ReportRegistry,
    StagedChain,
    StagedChainNode,
    StagedChainProvenance,
    StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian, strip_diacritics
from eshia_research.report_groups import (
    _BIHAR_SIGLA,
    _COLON_STYLE,
    COLLECTION_DEATH_AH,
    JAMI,
    WAFI,
    extract_cited_sources,
)
from eshia_research.report_identity import format_staged_uid
from eshia_research.rijal.identity_links import same_person_clusters
from eshia_research.rijal.name_grammar import parse_name
from eshia_research.rijal.person_resolver import (
    MAX_CANDIDATES,
    PERSON_RESOLVER_VERSION,
    PersonLookup,
    build_person_lookup,
)
from eshia_research.stage2_extract import (
    COMPILER_DEATH_AH,
    Stage2PillarContext,
    _build_stage2_pillar_context,
    _classify_gap_for_token,
    _detect_opening_type,
    _resolve_node_against_persons,
    strip_cross_ref_suffix,
)
from eshia_research.witness_eligibility import (
    _EDITORIAL_LAYERS,
    DERIVATIVE_COMPENDIUM_SOURCE_BOOK_IDS,
    is_primary_witness_eligible,
)

PARSER_VERSION = "isnad_v6"
_CHAINLESS_LAYERS = frozenset({"editorial_supplement", "author_commentary"})
_RECOVERY_LAYERS = frozenset({None, "primary_text", "embedded_letter"})
_n = normalise_arabic_persian


# --- Preprocessing --------------------------------------------------------------

_LEAD_NUMBERS = re.compile(r"^(?:\s*(?:\[\s*\d+\s*\]|\(\s*\d+\s*\)|/?\d+|[-ـ–.*])\s*)+")
_WAFI_HEADER = re.compile(
    _n(r"^(?:(?:الكافي|التهذيب|الفقيه|الاستبصار)(?!\w)[\s،,]*(?:\d[\d/\s:]*(?:رقم\s*\d+\s*)?)?)+[\s،,:-]*")
)
_JAMI_HEADER = re.compile(
    _n(r"^(?:[^\d\-–:]{1,60}?\s(?:ج\s*\d+\s*)?(?:ص\s*)?\d+(?:\s*ج\s*\d+)?\s*(?:\([^()]{1,12}\)\s*)?[-–]\s*)+")
)
_COLON_HEADING = re.compile(r"^([^:]{1,60}?)\s*:\s*")
_IN_KAFI = re.compile(_n(r"^و?\s*في\s+(?:روضة\s+|أصول\s+|اصول\s+|فروع\s+)?الكافي(?!\w)\s*:?\s*"))
_CHAIN_WORD = re.compile(
    _n(
        rf"(?:^|\s)و?(?:عن|عنه|عنها|عنهما|عنهم|{tokenizer.COMPRESSED_ISNAD_CORE_PATTERN}"
        r"|حدثنا|حدثني|أخبرنا|أخبرني|قال|روى|روي|سمعت|سألت)(?=\s|[،.:؛]|$)"
    )
)
# This edition prints its honorifics as font code digits after the name.
_FONT_HONORIFICS = {
    "7": "عليه السلام",
    "8": "عليهما السلام",
    "9": "صلى الله عليه وآله",
    "6": "رضي الله عنه",
    "2": "رحمه الله",
}
_FONT_DIGIT = re.compile(r"(?<=[ء-ی])(?<!\sص)(?<!\sج)(?<!باب)(?<!رقم) ?([26789])(?![\d/])(?=\s|[،,.:؛)\]]|$)")

_MASUM_NAMES = (
    "رسول الله|النبي|أمير المؤمنين|علي بن أبي طالب|علي|فاطمة|الحسن بن علي|الحسين بن علي|علي بن الحسين|"
    "أبو جعفر|أبي جعفر|أبو عبد الله|أبي عبد الله|أبو الحسن|أبي الحسن|أبو محمد|أبي محمد|"
    "الصادق|الباقر|الرضا|الكاظم|موسى بن جعفر|جعفر بن محمد|محمد بن علي|أحدهما"
)
_HONORIFIC = (
    "عليه السلام|عليها السلام|عليهما السلام|عليهم السلام|صلى الله عليه وآله(?: وسلم)?|"
    "صلى الله عليه و آله|صلوات الله عليه|ع|ص"
)
_DIRECT_ATTRIBUTION = re.compile(
    _n(
        rf"^و?\s*(?:قال|روي عن|روى عن|عن)\s+(?:الإمام\s+)?(?:{_MASUM_NAMES})(?!\w)"
        rf"(?:\s+[^\s:،.()]+){{0,4}}?\s*\(?\s*(?:{_HONORIFIC})(?!\w)\s*\)?"
    )
)
_MATN_CHAIN = re.compile(
    _n(
        r"^(?:(?:و?(?:حدثنا|حدثني|أخبرنا|أخبرني))\s[^:.]{5,300}?"
        r"|(?![^:]{0,80}(?:سأل|سئل|قلت))[^:.]{2,60}?\sعن\s[^:.]{2,200}?\sعن\s[^:.]{2,150}?)"
        r"(?=\s*(?:قال\s*)?:)"
    )
)


def _decode_font_honorifics(text: str) -> str:
    return _FONT_DIGIT.sub(lambda m: " " + _n(_FONT_HONORIFICS[m[1]]), text)


def _is_source_heading(head: str, source_book_id: str) -> bool:
    """«كا :», «ل ، لى :», «ومنه :», «العياشي :» — a book, not a link in the chain."""
    key = _n(head)
    if re.fullmatch(_n(r"و\s?منه"), key):
        return True
    if _CHAIN_WORD.search(key):
        return False
    parts = [p.strip() for p in re.split(r"[،,]", key) if p.strip()]
    if parts and all(part in _BIHAR_SIGLA for part in parts):
        return True
    return bool(extract_cited_sources(None, f"{head} :", source_book_id))


def _builtin_preprocess(isnad_raw: str, matn_raw: str, source_book_id: str) -> tuple[str, str]:
    recover = not isnad_raw
    compendium = source_book_id in DERIVATIVE_COMPENDIUM_SOURCE_BOOK_IDS
    if not recover and not compendium:
        return isnad_raw, "explicit_chain"  # primary books print their chains clean

    text = _n(strip_diacritics(matn_raw[:600] if recover else isnad_raw)).strip()
    if compendium:
        text = _LEAD_NUMBERS.sub("", text)
        if source_book_id == WAFI:
            text = _WAFI_HEADER.sub("", text)
        elif source_book_id == JAMI:
            text = _JAMI_HEADER.sub("", text)
        text = _IN_KAFI.sub("", text)
    heading = _COLON_HEADING.match(text)
    if heading and _is_source_heading(heading[1], source_book_id):
        text = text[heading.end() :]
    if source_book_id == BIHAR_DAR_IHYA_SOURCE_BOOK_ID:
        text = _decode_font_honorifics(text)
    text = " ".join(text.split())
    if not recover:
        return text, "explicit_chain" if text else "empty"
    if attributed := _DIRECT_ATTRIBUTION.match(text):
        return " ".join(re.sub(r"[()]", " ", attributed[0]).split()), "direct_masum"
    if chained := _MATN_CHAIN.match(text):
        return chained[0].strip(), "matn_chain"
    return "", "empty"


def preprocess_book_isnad_for_chaining(
    isnad_raw: str | None, matn_raw: str | None, source_book_id: str
) -> tuple[str, list[str], str]:
    """Return `(clean_isnad, cited_sources, opening_kind)`.

    `opening_kind` is `explicit_chain`, `matn_chain`, `direct_masum` or `empty`.
    `tokenizer.preprocess_compendium_isnad` does the cleaning where it exists.
    """
    isnad = (isnad_raw or "").strip()
    matn = matn_raw or ""
    cited = extract_cited_sources(isnad_raw, matn, source_book_id)
    shared = getattr(tokenizer, "preprocess_compendium_isnad", None)
    if shared is not None:
        result = shared(isnad_raw, matn_raw, source_book_id, allow_matn_opening_recovery=True)
        return result.clean_isnad, cited, result.opening_kind
    clean, kind = _builtin_preprocess(isnad, matn, source_book_id)
    return clean, cited, kind


# --- One reading of the corpus --------------------------------------------------

_CARRIES_ON = re.compile(_n(r"^[\s\d\[\]().\-/]*و\s?(?:منه|عنه)(?!\w)"))


class SourceTracker:
    """The book «ومنه» / «وعنه» points back to, within one chapter."""

    def __init__(self) -> None:
        self._key: tuple | None = None
        self._last: list[str] = []

    def sources_for(
        self, source_book_id: str, chapter: tuple, isnad_raw: str | None, matn_raw: str
    ) -> tuple[list[str], bool]:
        """Return `(cited_sources, inherited)`; reports must arrive in reading order."""
        cited = extract_cited_sources(isnad_raw, matn_raw, source_book_id)
        if source_book_id not in _COLON_STYLE:
            return cited, False
        key = (source_book_id, *chapter)
        if key != self._key:
            self._key, self._last = key, []
        if cited:
            self._last = cited
            return cited, False
        opening = _n(strip_diacritics(f"{isnad_raw or ''} {matn_raw[:40]}".strip()[:40]))
        if self._last and _CARRIES_ON.match(opening):
            return list(self._last), True
        return [], False


@dataclass(slots=True)
class ReportRecord:
    public_id: str
    store: str
    record_id: int
    book_id: int
    source_book_id: str
    tier: str
    layer: str
    compiler_death_ah: int | None
    volume: int | None
    page_start: int
    page_end: int
    printed_number: str | None
    isnad_raw: str | None
    matn_raw: str
    is_retired: bool
    sources: list[str]
    sources_inherited: bool


def _death_ah(source_book_id: str) -> int | None:
    return COMPILER_DEATH_AH.get(source_book_id) or COLLECTION_DEATH_AH.get(source_book_id)


def _books_by_source(db: Session, source_book_ids: Sequence[str]) -> dict[str, int]:
    return dict(
        db.execute(select(Book.source_book_id, Book.id).where(Book.source_book_id.in_(source_book_ids))).all()
    )


def _hadith_query(book_ids: Sequence[int]):
    return (
        select(
            Hadith.id,
            Hadith.public_id,
            Hadith.book_id,
            Hadith.volume_start,
            Hadith.page_start,
            Hadith.page_end,
            Hadith.printed_number,
            Hadith.section_title,
            Hadith.isnad_raw,
            Hadith.matn_raw,
            Hadith.review_status,
            HadithSplitReview.review_status.label("split_status"),
            HadithSplitReview.approved_isnad_raw,
            HadithSplitReview.approved_matn_raw,
        )
        .outerjoin(HadithSplitReview, HadithSplitReview.hadith_id == Hadith.id)
        .where(Hadith.book_id.in_(book_ids))
        .order_by(Hadith.book_id, Hadith.sequence_in_book, Hadith.id)
    )


def _effective(row) -> tuple[str | None, str, bool]:
    """`(isnad, matn, retired)` with any approved human split applied."""
    review = None
    if row.split_status is not None:
        review = SimpleNamespace(
            review_status=row.split_status,
            approved_isnad_raw=row.approved_isnad_raw,
            approved_matn_raw=row.approved_matn_raw,
        )
    isnad, matn, _ = get_effective_hadith_text(row, review)
    return isnad, matn, is_retired_hadith(row, review)


def iter_corpus_reports(db: Session) -> Iterator[ReportRecord]:
    """Every segmented report in reading order, retired ones marked."""
    books = _books_by_source(db, ALL_SEGMENTED_HADITH_SOURCE_BOOK_IDS)
    source_of = {book_id: sid for sid, book_id in books.items()}
    tracker = SourceTracker()

    for row in db.execute(_hadith_query(list(source_of)).execution_options(yield_per=5000)):
        sid = source_of[row.book_id]
        isnad, matn, retired = _effective(row)
        cited, inherited = tracker.sources_for(sid, (row.volume_start, row.section_title), isnad, matn)
        yield ReportRecord(
            public_id=row.public_id,
            store="hadith",
            record_id=row.id,
            book_id=row.book_id,
            source_book_id=sid,
            tier="1A" if sid in CANONICAL_FOUR_BOOK_SOURCE_IDS else "compendium",
            layer="primary_text",
            compiler_death_ah=_death_ah(sid),
            volume=row.volume_start,
            page_start=row.page_start,
            page_end=row.page_end,
            printed_number=row.printed_number,
            isnad_raw=isnad,
            matn_raw=matn,
            is_retired=retired,
            sources=cited,
            sources_inherited=inherited,
        )

    staged = (
        select(StagedReport.__table__)
        .where(StagedReport.source_book_id.in_(SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS))
        .order_by(StagedReport.source_book_id, StagedReport.volume, StagedReport.id)
        .execution_options(yield_per=5000)
    )
    for row in db.execute(staged):
        sid = row.source_book_id
        if sid not in books:
            raise ValueError(f"staged_reports {row.id}: no books row for source_book_id {sid!r}")
        chapter = (row.volume, (row.metadata_json or {}).get("chapter"))
        cited, inherited = tracker.sources_for(sid, chapter, row.isnad_raw, row.matn_raw)
        yield ReportRecord(
            public_id=format_staged_uid(row.id),
            store="staged",
            record_id=row.id,
            book_id=books[sid],
            source_book_id=sid,
            tier=row.tier,
            layer=row.layer,
            compiler_death_ah=row.compiler_death_ah or _death_ah(sid),
            volume=row.volume,
            page_start=row.start_page,
            page_end=row.end_page,
            printed_number=row.report_number,
            isnad_raw=row.isnad_raw,
            matn_raw=row.matn_raw,
            is_retired=False,
            sources=cited,
            sources_inherited=inherited,
        )


# --- Chaining and person resolution ---------------------------------------------


@dataclass
class _Resolver:
    lookup: PersonLookup
    clusters: dict[int, set[int]]
    pillars: Stage2PillarContext

    @classmethod
    def load(cls, db: Session) -> _Resolver:
        clusters = same_person_clusters(db)
        lookup = build_person_lookup(db)
        return cls(lookup, clusters, _build_stage2_pillar_context(db, clusters, lookup=lookup))

    def _by_bare_nasab(self, norm: str) -> int | None:
        """«الحسن بن محبوب السراد» is «الحسن بن محبوب» if only one man is."""
        parsed = parse_name(norm)
        if len(parsed.units) < 2 or parsed.is_ibn_form:
            return None
        bare = f" {_n('بن')} ".join(parsed.units)
        if bare == norm:
            return None
        ranked, _ = self.lookup.candidates_for(bare, limit=None)
        roots = {min(self.clusters.get(pid, {pid})) for pid, _, _ in ranked}
        return roots.pop() if len(roots) == 1 else None

    def chains(
        self,
        clean_isnad: str,
        raw_isnad: str,
        opening_kind: str,
        source_book_id: str,
        inherited: bool,
        cited_sources: Sequence[str] | None = None,
    ):
        """Tokenized and resolved chains: `(route_group, chain dict, [node dicts])`."""
        for route_group, parsed in tokenizer.tokenize_isnad_with_route_groups(clean_isnad):
            if not parsed.tokens:
                continue
            gaps = [
                marker
                for flag, marker in (("raf", "irsal_raf"), ("compressed_isnad", "compressed_muanan"))
                if flag in parsed.flags
            ]
            if opening_kind == "direct_masum" and "irsal_raf" not in gaps:
                gaps.append("irsal_raf")  # no printed chain behind the attribution
            nodes: list[dict] = []
            previous: int | None = None
            for position, token in enumerate(parsed.tokens):
                surface, norm, _ = strip_cross_ref_suffix(token.raw, token.norm)
                is_gap, gap_kind = _classify_gap_for_token(surface, norm, token.node_type, token.phrase)
                person, status, candidates, rule = None, "gap", None, gap_kind
                if not is_gap:
                    person, status, candidates, rule, is_gap, gap_kind = _resolve_node_against_persons(
                        norm,
                        token.node_type,
                        token.relation_kind,
                        previous,
                        position,
                        source_book_id,
                        self.lookup,
                        self.clusters,
                        self.pillars,
                        cited_sources=cited_sources,
                    )
                    if status == "unresolved" and (found := self._by_bare_nasab(norm)) is not None:
                        person, status, candidates, rule = found, "resolved", [found], "trailing_nisba_nasab"
                if gap_kind and gap_kind not in gaps:
                    gaps.append(gap_kind)
                previous = person if status == "resolved" else None
                nodes.append(
                    {
                        "position": position,
                        "surface": surface,
                        "norm": norm[:512],
                        "phrase": token.phrase,
                        "node_type": token.node_type,
                        "relation_kind": token.relation_kind,
                        "is_gap": is_gap,
                        "gap_kind": gap_kind,
                        "person": person,
                        "status": status,
                        "candidates": candidates,
                        "rule": rule,
                    }
                )
            opening = (
                "mursal_opening"
                if opening_kind == "direct_masum"
                else _detect_opening_type(raw_isnad, parsed.flags, inherited)
            )
            chain = {
                "flags": parsed.flags,
                "needs_review": parsed.needs_review,
                "gaps": gaps,
                "opening_type": opening,
            }
            yield route_group, chain, nodes


def _next_id(db: Session, model) -> int:
    return (db.scalar(select(func.max(model.id))) or 0) + 1


def _chunks(values: Sequence, size: int) -> Iterator[Sequence]:
    for start in range(0, len(values), size):
        yield values[start : start + size]


def _finish_batch(db: Session, commit: bool) -> None:
    db.commit() if commit else db.flush()


def _require_no_human_claims(db: Session, hadith_ids) -> None:
    """Fail closed: a rebuild replaces node ids, which would orphan human rulings."""
    nodes = select(ChainNode.id).join(Chain, Chain.id == ChainNode.chain_id).where(Chain.hadith_id.in_(hadith_ids))
    for model in (PersonResolutionDecision, PersonResolutionExternalReview):
        count = db.scalar(select(func.count()).select_from(model).where(model.chain_node_id.in_(nodes)))
        if count:
            raise RuntimeError(f"Refusing to rechain: {count} {model.__tablename__} rows hang on these chains")


# Mu'jam entry citations are another resolver's work; they follow the same name.
_CARRIED = ("canonical_narrator_id", "confidence", "resolution_method", "resolution_reason", "review_status")


def _take_narrator_claims(db: Session, hadith_ids) -> dict[tuple[int, str], tuple[dict, list[dict]]]:
    rows = db.execute(
        select(Chain.hadith_id, ChainNode.id, ChainNode.token_normalised, *(getattr(ChainNode, c) for c in _CARRIED))
        .join(ChainNode, ChainNode.chain_id == Chain.id)
        .where(Chain.hadith_id.in_(hadith_ids))
    ).all()
    candidates: dict[int, list[dict]] = defaultdict(list)
    columns = [c for c in ChainNodeCandidate.__table__.columns if c.name not in ("id", "chain_node_id")]
    node_ids = [row.id for row in rows]
    for chunk in _chunks(node_ids, 5000):
        for found in db.execute(
            select(ChainNodeCandidate.chain_node_id, *columns).where(ChainNodeCandidate.chain_node_id.in_(chunk))
        ).mappings():
            row = dict(found)
            candidates[row.pop("chain_node_id")].append(row)
    claims = {}
    for row in rows:
        if row.canonical_narrator_id is not None or row.id in candidates:
            claims[(row.hadith_id, row.token_normalised)] = (
                {column: getattr(row, column) for column in _CARRIED},
                candidates.get(row.id, []),
            )
    return claims


def _mention_rows(node_id: int, node: dict, names: dict[int, str]) -> list[dict]:
    if node["is_gap"]:
        return []
    if node["status"] == "resolved" and node["person"] is not None:
        status, persons = "resolved", [node["person"]]
    elif node["candidates"]:
        status, persons = "ambiguous", list(node["candidates"])[:MAX_CANDIDATES]
    else:
        status, persons = "unresolved", [None]
    return [
        {
            "chain_node_id": node_id,
            "person_id": person,
            "rank": rank,
            "status": status,
            "method": node["rule"],
            "evidence_summary": (
                f"«{node['norm']}»: {status} by {node['rule']}"
                + (f", {names[person]}" if person in names else "")
            ),
            "evidence_json": {"matched_token": node["norm"], "candidate_count": len(persons)},
            "resolver_version": PERSON_RESOLVER_VERSION,
        }
        for rank, person in enumerate(persons, start=1)
    ]


def rechain_bihar_in_place(db: Session, *, batch_size: int = 2000, commit: bool = False) -> dict[str, int]:
    """Rebuild Bihar's chains, nodes and mention resolutions. Its hadith rows stay."""
    stats: dict[str, int] = defaultdict(int)
    book_id = _books_by_source(db, [BIHAR_DAR_IHYA_SOURCE_BOOK_ID]).get(BIHAR_DAR_IHYA_SOURCE_BOOK_ID)
    if book_id is None:
        return dict(stats)
    reports = db.execute(_hadith_query([book_id])).all()
    _require_no_human_claims(db, select(Hadith.id).where(Hadith.book_id == book_id))
    resolver = _Resolver.load(db)
    tracker = SourceTracker()

    for batch in _chunks(reports, batch_size):
        ids = [row.id for row in batch]
        claims = _take_narrator_claims(db, ids)
        chain_ids = select(Chain.id).where(Chain.hadith_id.in_(ids))
        node_ids = select(ChainNode.id).where(ChainNode.chain_id.in_(chain_ids))
        db.execute(delete(MentionResolution).where(MentionResolution.chain_node_id.in_(node_ids)))
        db.execute(delete(ChainNodeCandidate).where(ChainNodeCandidate.chain_node_id.in_(node_ids)))
        db.execute(delete(MashyakhaExpansion).where(MashyakhaExpansion.chain_id.in_(chain_ids)))
        db.execute(delete(ChainNode).where(ChainNode.chain_id.in_(chain_ids)))
        db.execute(delete(Chain).where(Chain.hadith_id.in_(ids)))

        next_chain, next_node = _next_id(db, Chain), _next_id(db, ChainNode)
        chains, nodes, mentions, candidates = [], [], [], []
        for row in batch:
            isnad, matn, retired = _effective(row)
            cited, _ = tracker.sources_for(
                BIHAR_DAR_IHYA_SOURCE_BOOK_ID, (row.volume_start, row.section_title), isnad, matn
            )
            if retired:
                continue
            stats["reports"] += 1
            clean, direct_cited, kind = preprocess_book_isnad_for_chaining(isnad, matn, BIHAR_DAR_IHYA_SOURCE_BOOK_ID)
            if not clean:
                continue
            raw = isnad or clean
            resolved = resolver.chains(
                clean, raw, kind, BIHAR_DAR_IHYA_SOURCE_BOOK_ID, False, cited_sources=cited or direct_cited
            )
            for number, (_, chain, chain_nodes) in enumerate(resolved, start=1):
                chains.append(
                    {
                        "id": next_chain,
                        "hadith_id": row.id,
                        "chain_number": number,
                        "raw_isnad": raw,
                        "parser_version": PARSER_VERSION,
                        "node_count": len(chain_nodes),
                        "flags": ",".join(sorted(chain["flags"])) or None,
                        "review_status": "needs_review" if chain["needs_review"] else "pending",
                    }
                )
                for node in chain_nodes:
                    carried, carried_candidates = claims.get((row.id, node["norm"]), ({}, []))
                    nodes.append(
                        {
                            "id": next_node,
                            "chain_id": next_chain,
                            "position": node["position"],
                            "raw_token": node["surface"],
                            "token_normalised": node["norm"],
                            "transmission_phrase": node["phrase"],
                            "node_type": node["node_type"],
                            "relation_kind": node["relation_kind"],
                            **dict.fromkeys(_CARRIED),
                            "review_status": "pending",
                            **carried,
                        }
                    )
                    candidates.extend({**c, "chain_node_id": next_node} for c in carried_candidates)
                    mentions.extend(_mention_rows(next_node, node, resolver.lookup.person_name_ar))
                    stats["narrator_links_carried"] += carried.get("canonical_narrator_id") is not None
                    stats["gap" if node["is_gap"] else node["status"]] += 1
                    next_node += 1
                next_chain += 1
        for model, rows in (
            (Chain, chains),
            (ChainNode, nodes),
            (ChainNodeCandidate, candidates),
            (MentionResolution, mentions),
        ):
            if rows:
                db.execute(insert(model.__table__), rows)
        stats["chains"] += len(chains)
        stats["nodes"] += len(nodes)
        stats["mention_resolutions"] += len(mentions)
        _finish_batch(db, commit)
    return dict(stats)


def rechain_staged_books_in_place(
    db: Session,
    *,
    source_book_ids: Sequence[str] | None = None,
    batch_size: int = 2500,
    commit: bool = False,
) -> dict[str, int]:
    """Rebuild `staged_chains`, their nodes and provenance. `staged_reports` stay."""
    stats: dict[str, int] = defaultdict(int)
    selected = tuple(source_book_ids or SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS)
    report_ids = db.scalars(
        select(StagedReport.id)
        .where(StagedReport.source_book_id.in_(selected))
        .order_by(StagedReport.source_book_id, StagedReport.volume, StagedReport.id)
    ).all()
    resolver = _Resolver.load(db)
    tracker = SourceTracker()

    for batch_ids in _chunks(report_ids, batch_size):
        chain_ids = select(StagedChain.id).where(StagedChain.staged_report_id.in_(batch_ids))
        db.execute(delete(StagedChainNode).where(StagedChainNode.staged_chain_id.in_(chain_ids)))
        db.execute(delete(StagedChainProvenance).where(StagedChainProvenance.staged_chain_id.in_(chain_ids)))
        db.execute(delete(StagedChain).where(StagedChain.staged_report_id.in_(batch_ids)))

        rows = {
            row.id: row
            for row in db.execute(select(StagedReport.__table__).where(StagedReport.id.in_(batch_ids)))
        }
        next_chain = _next_id(db, StagedChain)
        chains, nodes, provenance = [], [], []
        for report_id in batch_ids:
            row = rows[report_id]
            stats["reports"] += 1
            metadata = row.metadata_json or {}
            cited, _ = tracker.sources_for(
                row.source_book_id, (row.volume, metadata.get("chapter")), row.isnad_raw, row.matn_raw
            )
            if row.layer in _CHAINLESS_LAYERS or (not row.isnad_raw and row.layer not in _RECOVERY_LAYERS):
                continue
            clean, _, kind = preprocess_book_isnad_for_chaining(row.isnad_raw, row.matn_raw, row.source_book_id)
            if not clean:
                continue
            raw = row.isnad_raw or clean
            resolved = resolver.chains(
                clean,
                raw,
                kind,
                row.source_book_id,
                bool(metadata.get("inherited_block_header")),
                cited_sources=cited,
            )
            for index, (route_group, chain, chain_nodes) in enumerate(resolved):
                chains.append(
                    {
                        "id": next_chain,
                        "staged_report_id": report_id,
                        "chain_index": index,
                        "isnad_raw": raw,
                        "has_explicit_gap": bool(chain["gaps"]),
                        "gap_markers_json": chain["gaps"] or None,
                        "opening_type": chain["opening_type"],
                    }
                )
                provenance.append(
                    {
                        "staged_chain_id": next_chain,
                        "route_group_id": route_group,
                        "parser_version": PARSER_VERSION,
                        "flags": ",".join(sorted(chain["flags"])) or None,
                        "declared_sigla_json": cited or None,
                    }
                )
                for node in chain_nodes:
                    nodes.append(
                        {
                            "staged_chain_id": next_chain,
                            "position": node["position"],
                            "surface_form": node["surface"][:512],
                            "surface_norm": node["norm"],
                            "transmission_mode": node["phrase"] or None,
                            "is_gap": node["is_gap"],
                            "gap_kind": node["gap_kind"],
                            "resolved_person_id": node["person"],
                            "resolution_status": node["status"],
                            "candidate_person_ids_json": node["candidates"],
                            "resolution_rule": node["rule"],
                        }
                    )
                    stats[node["status"]] += 1
                next_chain += 1
        for model, values in ((StagedChain, chains), (StagedChainNode, nodes), (StagedChainProvenance, provenance)):
            if values:
                db.execute(insert(model.__table__), values)
        stats["chains"] += len(chains)
        stats["nodes"] += len(nodes)
        _finish_batch(db, commit)
    return dict(stats)


# --- Registry -------------------------------------------------------------------


def rebuild_report_registry(db: Session, *, commit: bool = False) -> dict[str, int]:
    """One `report_registry` row per segmented report, across both stores."""
    chained = {
        "hadith": set(db.scalars(select(Chain.hadith_id).distinct())),
        "staged": set(db.scalars(select(StagedChain.staged_report_id).distinct())),
    }
    # An inherited source book says where the text came from, not who spoke it.
    attributed = set(
        db.scalars(
            select(ReportContextAssertion.report_uid)
            .where(ReportContextAssertion.assertion_kind != "inherited_source_book")
            .distinct()
        )
    )
    db.execute(delete(ReportRegistry))
    stats: dict[str, int] = defaultdict(int)
    rows: list[dict] = []
    retired: list[dict] = []
    for record in iter_corpus_reports(db):
        if record.is_retired:
            disposition = "retired"
        elif record.layer in _EDITORIAL_LAYERS:
            disposition = "editorial"
        elif record.record_id in chained[record.store]:
            disposition = "chained"
        elif record.public_id in attributed:
            disposition = "context_attributed"
        else:
            disposition = "no_printed_chain"
        row = {
            "public_id": record.public_id,
            "store": record.store,
            "record_id": record.record_id,
            "book_id": record.book_id,
            "source_book_id": record.source_book_id,
            "tier": record.tier,
            "layer": record.layer,
            "compiler_death_ah": record.compiler_death_ah,
            "volume": record.volume,
            "page_start": record.page_start,
            "page_end": record.page_end,
            "printed_number": record.printed_number,
            "is_retired": record.is_retired,
            "redirect_public_id": None,
            "is_primary_eligible": is_primary_witness_eligible(
                source_book_id=record.source_book_id,
                store=record.store,
                tier=record.tier,
                layer=record.layer,
                is_retired=record.is_retired,
            ),
            "chain_disposition": disposition,
            "declared_sigla_json": record.sources or None,
        }
        rows.append(row)
        if record.is_retired:
            retired.append(row)
        stats["rows"] += 1
        stats[record.store] += 1
        stats[disposition] += 1

    for row in retired:
        hadith = db.get(Hadith, row["record_id"])
        review = db.scalar(select(HadithSplitReview).where(HadithSplitReview.hadith_id == hadith.id))
        row["redirect_public_id"] = resolve_retired_uid_redirect(db, hadith, review)["redirect_uid"]
    for chunk in _chunks(rows, 5000):
        db.execute(insert(ReportRegistry.__table__), chunk)
    _finish_batch(db, commit)
    return dict(stats)
