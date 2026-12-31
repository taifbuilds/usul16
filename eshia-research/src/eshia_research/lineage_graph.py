"""Cross-book quotation, primary parallel and internal repeat graph (Usul16 v6).

A link is evidence of shared wording, never of independence or authenticity.

- `quotes_source`: a later or compiling report -> the report it takes its text from.
- `parallel_primary`: two primary witnesses in different books.
- `internal_repeat`: the same report twice in one book.
"""

from __future__ import annotations

import re
import time
from array import array
from collections import Counter, defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import lru_cache
from hashlib import blake2b
from itertools import chain
from typing import Any

from sqlalchemy import delete, func, insert, or_, select
from sqlalchemy.orm import Session

from eshia_research.corpus import BIHAR_DAR_IHYA_SOURCE_BOOK_ID
from eshia_research.library_rechain import ReportRecord, iter_corpus_reports
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    Hadith,
    MentionResolution,
    ReportLineageLink,
    ReportRegistry,
    StagedChain,
    StagedChainNode,
    StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian, strip_diacritics
from eshia_research.report_groups import (
    _BIHAR_SIGLA,
    _COMMON,
    _NOT,
    WAFI,
    ReportItem,
    _polarity,
    _Text,
)
from eshia_research.report_identity import parse_report_uid
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION
from eshia_research.schemas import (
    BookHadithStatsRead,
    BookLineagePeerBookCountRead,
    HadithLineageRead,
    HadithLineageSummaryRead,
    LineagePeerSummaryRead,
)
from eshia_research.witness_eligibility import (
    is_derivative_compendium_book,
    is_primary_witness_eligible,
)

QUOTES, PARALLEL, REPEAT = "quotes_source", "parallel_primary", "internal_repeat"

_INDEXED_SHINGLES = 12
_MAX_DF = 1500
_BRIEF = 30  # words: up to here a word or two can turn one ruling into another
_MAX_CHARS = 12_000  # of one report's matn; a handful of entries are whole treatises
_QUOTES_PER_SOURCE = 4
_PARALLELS_PER_REPORT = 8
_REPEATS_PER_REPORT = 5

# This edition appends the page's footnotes to the matn: « [١]بضم الميم …».
_FOOTNOTE = re.compile(r"(?<=\s)\[\s*\d+\s*\](?=[^\s\[\]().،,؛:!؟«»*])")
# «امرؤ / امرئ / امرء» are one word in different seats of the hamza.
_FINAL_HAMZA = re.compile(r"(?<=[ء-ی]{3})(?:[يیى]ء|ئ|ؤ|ء)(?![ء-ی])")
_WAFI_LOCATOR = re.compile(r"(الکافی|التهذیب|الفقیه|الاستبصار)[\s،,]*(\d+)\s*/\s*(\d+)")
_WAFI_BOOKS = {"الکافی": "11005", "التهذیب": "10083", "الفقیه": "11021", "الاستبصار": "11002"}


def _without_footnotes(matn: str) -> str:
    for note in _FOOTNOTE.finditer(matn):
        if len(matn[: note.start()].split()) >= 4:
            return matn[: note.start()]
    return matn


def _matching_words(isnad_raw: str | None, matn_raw: str, source_book_id: str) -> tuple[str, ...]:
    """The statement's own words, folded as `report_groups` compares them."""
    matn = matn_raw[:_MAX_CHARS]
    if source_book_id == BIHAR_DAR_IHYA_SOURCE_BOOK_ID:
        matn = _without_footnotes(matn)
    item = ReportItem(
        uid="",
        source_book_id=source_book_id,
        isnad_raw=_FINAL_HAMZA.sub("", strip_diacritics(isnad_raw or "")) or None,
        matn_raw=_FINAL_HAMZA.sub("", strip_diacritics(matn)),
    )
    return _Text.of(item).words


@dataclass(slots=True)
class _Doc:
    uid: str
    source_book_id: str
    book_id: int
    words: array  # word ids
    substantive: int
    death: int | None
    volume: int | None
    page_start: int
    page_end: int
    eligible: bool
    derivative: bool
    sources: tuple[str, ...]
    sigla: dict[str, str]  # cited book -> the siglum printed for it
    locators: dict[str, tuple[int, int]]  # cited book -> printed (volume, page)


def _printed_sigla(record: ReportRecord) -> dict[str, str]:
    if record.sources_inherited:
        return dict.fromkeys(record.sources, "ومنه")
    head, colon, _ = f"{record.isnad_raw or ''} {record.matn_raw[:80]}".partition(":")
    if not colon or len(head) > 60:
        return {}
    found = {}
    for word in re.split(r"[\s،,]+", normalise_arabic_persian(strip_diacritics(head))):
        for book in _BIHAR_SIGLA.get(word, "").split():
            if book in record.sources:
                found[book] = word
    return found


def _printed_locators(record: ReportRecord) -> dict[str, tuple[int, int]]:
    head = normalise_arabic_persian(f"{record.isnad_raw or ''} {record.matn_raw}"[:300])
    return {_WAFI_BOOKS[name]: (int(vol), int(page)) for name, vol, page in _WAFI_LOCATOR.findall(head)}


def _runs(words: Sequence[int], size: int = 5) -> Iterator[int]:
    """Hashes of every run of `size` words, in order (deterministic: the words are ints)."""
    return map(hash, zip(*(words[i:] for i in range(size))))


def _compatible(short: list[str], long: list[str]) -> bool:
    """Guard against opposite rulings (affirmation vs negation) at any report length."""
    known_l = set(long)
    pol_s = _polarity(short)
    pol_l = _polarity(long)
    if {pair for pair in pol_s if pair[0] in known_l} - pol_l:
        return False
    if 2 * len(short) >= len(long):
        known_s = set(short)
        tight_len = 4 * len(short) >= 3 * len(long)
        for w, neg in pol_l:
            if w in known_s and (tight_len or w not in _COMMON) and (w, neg) not in pol_s:
                return False
        if bool(_NOT & known_s) != bool(_NOT & known_l):
            return False
    return True


class _Matcher:
    def __init__(self, docs: list[_Doc], vocabulary: list[str], word_df: Counter) -> None:
        self.docs = docs
        self.vocabulary = vocabulary
        self.word_df = word_df
        self.rare_word_df = max(50, len(docs) // 100)
        self.common = {i for i, word in enumerate(vocabulary) if word in _COMMON}
        total = sum(len(doc.words) for doc in docs)
        bits = min(26, max(20, (total * 4).bit_length()))
        self.mask = (1 << bits) - 1
        self.df = array("H", bytes(2 << bits))
        self.grams = lru_cache(maxsize=40_000)(lambda i: set(_runs(self.docs[i].words)))
        self.quotes: dict[tuple[int, str], dict[int, tuple]] = defaultdict(dict)
        self.uncited: dict[int, dict[int, tuple]] = defaultdict(dict)
        self.pairs: dict[str, dict[tuple[int, int], tuple]] = {PARALLEL: {}, REPEAT: {}}

    # --- candidates -----------------------------------------------------------

    def run(self) -> None:
        df, mask, docs = self.df, self.mask, self.docs
        for doc in docs:
            for gram in set(_runs(doc.words)):
                slot = gram & mask
                if df[slot] < 65535:
                    df[slot] += 1

        index: dict[int, list[int]] = defaultdict(list)
        exact: dict[tuple[str, bytes], list[int]] = defaultdict(list)
        for i, doc in enumerate(docs):
            for gram in self._index_terms(doc):
                index[gram].append(i)
            if len(doc.words) >= 6:
                exact[(doc.source_book_id, self._digest(doc))].append(i)

        # 4-grams, only for short reports that name a book we hold.
        held = {doc.source_book_id for doc in docs}
        short = {
            i: [(book, g) for book in doc.sources if book in held for g in _runs(doc.words, 4)]
            for i, doc in enumerate(docs)
            if 8 <= len(doc.words) <= 11 and held.intersection(doc.sources)
        }
        wanted = set(chain.from_iterable(short.values()))
        cited_books = {book for book, _ in wanted}
        index4: dict[tuple[str, int], list[int]] = defaultdict(list)
        for i, doc in enumerate(docs):
            if doc.source_book_id in cited_books:
                for gram in set(_runs(doc.words, 4)):
                    if (doc.source_book_id, gram) in wanted:
                        index4[(doc.source_book_id, gram)].append(i)

        for i, doc in enumerate(docs):
            found = set(chain.from_iterable(filter(None, map(index.get, _runs(doc.words)))))
            size = (len(doc.words), i)
            # Each pair once, from its longer side.
            candidates = {j for j in found if (len(docs[j].words), j) < size}
            if len(doc.words) >= 6:
                digest = self._digest(doc)
                for book in doc.sources:
                    candidates.update(exact.get((book, digest), ()))
            for key in short.get(i, ()):
                candidates.update(index4.get(key, ()))
            candidates.discard(i)
            for j in sorted(candidates):
                self._compare(i, j)

    def _index_terms(self, doc: _Doc) -> set[int]:
        """Its rarest shingles that another report shares, formulae left out."""
        found = sorted((self.df[g & self.mask], g) for g in set(_runs(doc.words)))
        return {g for df, g in [term for term in found if 2 <= term[0] <= _MAX_DF][:_INDEXED_SHINGLES]}

    @staticmethod
    def _digest(doc: _Doc) -> bytes:
        return blake2b(doc.words.tobytes(), digest_size=8).digest()

    # --- one pair --------------------------------------------------------------

    def _may_quote_uncited(self, src: _Doc, dst: _Doc) -> bool:
        """A compiler or later anthology that names no source; two primary
        witnesses are parallels, not a quotation of one by the other."""
        if src.sources or src.source_book_id == dst.source_book_id or dst.derivative:
            return False
        later = (src.death or 9999) >= (dst.death or 9999) + 80
        return src.derivative or (later and not src.eligible)

    def _compare(self, i: int, j: int) -> None:
        a, b = self.docs[i], self.docs[j]
        cited = [(s, d) for s, d in ((i, j), (j, i)) if self.docs[d].source_book_id in self.docs[s].sources]
        uncited = [(s, d) for s, d in ((i, j), (j, i)) if self._may_quote_uncited(self.docs[s], self.docs[d])]
        same_book = a.source_book_id == b.source_book_id
        parallel = not same_book and a.eligible and b.eligible
        if not (cited or uncited or parallel or same_book):
            return
        substantive = min(a.substantive, b.substantive)
        exact = a.words == b.words
        if substantive < (5 if exact else 8):
            return

        grams_a, grams_b = self.grams(i), self.grams(j)
        shared = grams_a & grams_b
        containment = len(shared) / min(len(grams_a), len(grams_b)) if shared else 0.0
        rare = sum(1 for g in shared if 2 <= self.df[g & self.mask] <= _MAX_DF)
        short, long = sorted((a, b), key=lambda doc: len(doc.words))
        compat_checked: bool | None = None

        def is_compatible() -> bool:
            nonlocal compat_checked
            if compat_checked is None:
                compat_checked = _compatible(
                    [self.vocabulary[w] for w in short.words],
                    [self.vocabulary[w] for w in long.words],
                )
            return compat_checked

        if cited:
            match = None
            if exact and len(a.words) >= 6:
                match = 1.0
            elif substantive >= 10 and containment >= 0.62 and rare >= 2:
                match = containment
            else:
                words = set(short.words)
                both = words.intersection(long.words)
                telling = sum(1 for w in both if w not in self.common and self.word_df[w] <= self.rare_word_df)
                if len(both) / len(words) >= 0.78 and telling >= 4:
                    match = len(both) / len(words)
            if match is not None and is_compatible():
                for s, d in cited:
                    score = min(1000, round(850 * match) + 150)
                    self.quotes[(s, self.docs[d].source_book_id)][d] = (score, match, exact)
        if uncited and substantive >= 15 and containment >= 0.80 and rare >= 3 and is_compatible():
            for s, d in uncited:
                self.uncited[s][d] = (round(850 * containment), containment, exact)
        if substantive >= 14 and rare >= 3:
            pair = (i, j) if a.uid < b.uid else (j, i)
            if parallel:
                if containment >= 0.82 and is_compatible():
                    self.pairs[PARALLEL][pair] = (round(1000 * containment), containment)
                elif containment >= 0.45:
                    words_s = set(short.words)
                    both_w = words_s.intersection(long.words)
                    word_cov = len(both_w) / len(words_s) if words_s else 0.0
                    telling_w = sum(
                        1 for w in both_w if w not in self.common and self.word_df[w] <= self.rare_word_df
                    )
                    if word_cov >= 0.86 and telling_w >= 5 and is_compatible():
                        eff_sim = round(0.5 * containment + 0.5 * word_cov, 4)
                        self.pairs[PARALLEL][pair] = (round(1000 * eff_sim), eff_sim)
            if same_book and substantive >= 16 and containment >= 0.88 and is_compatible():
                self.pairs[REPEAT][pair] = (round(1000 * containment), containment)

    # --- which candidates become links ------------------------------------------

    def _best(self, src: _Doc, found: dict[int, tuple]) -> list[tuple[int, tuple]]:
        """A quotation points at one report: the printed locator decides, then the
        exact words; otherwise only candidates about as good as the best stay."""
        docs = self.docs

        def at_locator(d: int) -> bool:
            volume, page = src.locators.get(docs[d].source_book_id, (None, None))
            return volume == docs[d].volume and page is not None and docs[d].page_start <= page <= docs[d].page_end

        pool = list(found.items())
        pool = [c for c in pool if at_locator(c[0])] or pool
        pool = [c for c in pool if c[1][2]] or pool
        floor = max(match for _, (_, match, _) in pool) - 0.1
        pool = [c for c in pool if c[1][1] >= floor]
        pool.sort(key=lambda c: (-c[1][0], not docs[c[0]].eligible, docs[c[0]].death or 9999, c[0]))
        return pool[:_QUOTES_PER_SOURCE]

    def links(self, build_id: int) -> list[dict]:
        docs = self.docs
        rows: list[dict] = []

        def add(s: int, d: int, kind: str, score: int, containment: float, method: str, evidence=None) -> None:
            rows.append(
                {
                    "src_uid": docs[s].uid,
                    "dst_uid": docs[d].uid,
                    "kind": kind,
                    "score": score,
                    "containment": round(containment, 4),
                    "match_method": method,
                    "src_book_id": docs[s].book_id,
                    "dst_book_id": docs[d].book_id,
                    "evidence_json": evidence,
                    "build_id": build_id,
                }
            )

        for (s, book), found in self.quotes.items():
            for d, (score, match, _) in self._best(docs[s], found):
                evidence = {"cited_source": book, "cited_siglum": docs[s].sigla.get(book)}
                add(s, d, QUOTES, score, match, "explicit_citation_and_text", evidence)
        for s, found in self.uncited.items():
            for d, (score, containment, _) in self._best(docs[s], found):
                add(s, d, QUOTES, score, containment, "high_confidence_text_quote")
        for kind, cap, method in (
            (PARALLEL, _PARALLELS_PER_REPORT, "primary_parallel_shingle"),
            (REPEAT, _REPEATS_PER_REPORT, "internal_duplicate"),
        ):
            degree: Counter = Counter()
            ranked = sorted(self.pairs[kind].items(), key=lambda p: (-p[1][0], docs[p[0][0]].uid, docs[p[0][1]].uid))
            for (s, d), (score, containment) in ranked:
                if degree[s] < cap and degree[d] < cap:
                    degree[s] += 1
                    degree[d] += 1
                    add(s, d, kind, score, containment, method)
        return rows


def build_corpus_lineage_graph(db: Session, *, build_id: int = 1, commit: bool = False) -> dict[str, Any]:
    """Replace `report_lineage_links` from every non-retired report."""
    started = time.perf_counter()
    vocabulary: dict[str, int] = {}
    word_df: Counter = Counter()
    docs: list[_Doc] = []
    for record in iter_corpus_reports(db):
        if record.is_retired:
            continue
        words = _matching_words(record.isnad_raw, record.matn_raw, record.source_book_id)
        ids = array("I", (vocabulary.setdefault(word, len(vocabulary)) for word in words))
        word_df.update(set(ids))
        docs.append(
            _Doc(
                uid=record.public_id,
                source_book_id=record.source_book_id,
                book_id=record.book_id,
                words=ids,
                substantive=sum(1 for word in words if word not in _COMMON),
                death=record.compiler_death_ah,
                volume=record.volume,
                page_start=record.page_start,
                page_end=record.page_end,
                eligible=is_primary_witness_eligible(
                    source_book_id=record.source_book_id,
                    store=record.store,
                    tier=record.tier,
                    layer=record.layer,
                ),
                derivative=is_derivative_compendium_book(record.source_book_id),
                sources=tuple(book for book in record.sources if book != record.source_book_id),
                sigla=_printed_sigla(record) if record.sources else {},
                locators=_printed_locators(record) if record.source_book_id == WAFI else {},
            )
        )

    matcher = _Matcher(docs, list(vocabulary), word_df)
    matcher.run()
    rows = matcher.links(build_id)
    db.execute(delete(ReportLineageLink))
    for start in range(0, len(rows), 5000):
        db.execute(insert(ReportLineageLink.__table__), rows[start : start + 5000])
    db.commit() if commit else db.flush()
    kinds = Counter(row["kind"] for row in rows)
    return {
        "reports": len(docs),
        "links": len(rows),
        QUOTES: kinds[QUOTES],
        PARALLEL: kinds[PARALLEL],
        REPEAT: kinds[REPEAT],
        "seconds": round(time.perf_counter() - started, 2),
    }


# --- Reading the graph -----------------------------------------------------------

_Edge = tuple[str, ReportLineageLink]  # (peer uid, link)


def _edges_for(db: Session, uids: Sequence[str]) -> dict[str, dict[str, list[_Edge]]]:
    """uid -> {quotes_source, quoted_by, parallel_primary, internal_repeat}, best first."""
    out: dict[str, dict[str, list[_Edge]]] = {uid: defaultdict(list) for uid in uids}
    for start in range(0, len(uids), 500):
        chunk = uids[start : start + 500]
        for column, other in (("src_uid", "dst_uid"), ("dst_uid", "src_uid")):
            for link in db.scalars(
                select(ReportLineageLink).where(getattr(ReportLineageLink, column).in_(chunk))
            ):
                label = "quoted_by" if link.kind == QUOTES and column == "dst_uid" else link.kind
                out[getattr(link, column)][label].append((getattr(link, other), link))
    for groups in out.values():
        for edges in groups.values():
            edges.sort(key=lambda edge: (-edge[1].score, edge[0]))
    return out


def _registry(db: Session, uids: Sequence[str]) -> dict[str, tuple[ReportRegistry, str]]:
    found: dict[str, tuple[ReportRegistry, str]] = {}
    for start in range(0, len(uids), 500):
        for row, title in db.execute(
            select(ReportRegistry, Book.title_original)
            .join(Book, Book.id == ReportRegistry.book_id)
            .where(ReportRegistry.public_id.in_(uids[start : start + 500]))
        ):
            found[row.public_id] = (row, title)
    return found


def _excerpts(db: Session, registry: dict[str, tuple[ReportRegistry, str]]) -> dict[str, str]:
    uid_of = {(row.store, row.record_id): uid for uid, (row, _) in registry.items()}
    out: dict[str, str] = {}
    for store, model in (("hadith", Hadith), ("staged", StagedReport)):
        ids = [record_id for s, record_id in uid_of if s == store]
        for start in range(0, len(ids), 500):
            for record_id, matn in db.execute(
                select(model.id, func.substr(model.matn_raw, 1, 161)).where(model.id.in_(ids[start : start + 500]))
            ):
                text = matn if len(matn) <= 160 else matn[:160].rsplit(" ", 1)[0] + " …"
                out[uid_of[(store, record_id)]] = text
    return out


def _peers(
    edges: list[_Edge], label: str, registry: dict, excerpts: dict[str, str], top: int
) -> list[LineagePeerSummaryRead]:
    peers = []
    for uid, link in edges:
        if len(peers) == top:
            break
        if uid not in registry:
            continue
        row, title = registry[uid]
        peers.append(
            LineagePeerSummaryRead(
                public_id=uid,
                book_id=row.book_id,
                source_book_id=row.source_book_id,
                book_title_ar=title,
                volume_start=row.volume,
                page_start=row.page_start,
                page_end=row.page_end,
                printed_number=row.printed_number,
                kind=label,
                score=link.score,
                containment=link.containment,
                match_method=link.match_method,
                cited_siglum=(link.evidence_json or {}).get("cited_siglum"),
                matn_excerpt_ar=excerpts.get(uid),
            )
        )
    return peers


def _source_titles(db: Session, sources: set[str]) -> dict[str, str]:
    """A cited book we hold is stored by id; anything else is already its printed name."""
    if not sources:
        return {}
    return dict(
        db.execute(select(Book.source_book_id, Book.title_original).where(Book.source_book_id.in_(sources))).all()
    )


def get_lineage_summaries_for_uids(
    db: Session, public_uids: Sequence[str], *, top_k: int = 3
) -> dict[str, HadithLineageSummaryRead]:
    """Counts and strongest peers for a page of reports, in a fixed number of queries."""
    uids = list(dict.fromkeys(public_uids))
    edges = _edges_for(db, uids)
    shown = ("quotes_source", "quoted_by", PARALLEL)
    peer_uids = {uid for groups in edges.values() for label in shown for uid, _ in groups[label][:top_k]}
    quoted = {uid for groups in edges.values() for uid, _ in groups["quotes_source"]}
    registry = _registry(db, list(peer_uids | quoted | set(uids)))
    excerpts = _excerpts(db, {uid: registry[uid] for uid in peer_uids if uid in registry})
    declared = {uid: (registry[uid][0].declared_sigla_json or []) if uid in registry else [] for uid in uids}
    titles = _source_titles(db, set(chain.from_iterable(declared.values())))

    summaries = {}
    for uid in uids:
        groups = edges[uid]
        found = {registry[peer][0].source_book_id for peer, _ in groups["quotes_source"] if peer in registry}
        own = registry[uid][0].source_book_id if uid in registry else None
        summaries[uid] = HadithLineageSummaryRead(
            quoted_from_count=len(groups["quotes_source"]),
            quoted_in_count=len(groups["quoted_by"]),
            parallel_primary_count=len(groups[PARALLEL]),
            internal_repeat_count=len(groups[REPEAT]),
            quoted_from_top=_peers(groups["quotes_source"], "quotes_source", registry, excerpts, top_k),
            quoted_in_top=_peers(groups["quoted_by"], "quoted_by", registry, excerpts, top_k),
            parallels_top=_peers(groups[PARALLEL], PARALLEL, registry, excerpts, top_k),
            unresolved_cited_sources=[
                titles.get(book, book) for book in declared[uid] if book not in found and book != own
            ],
        )
    return summaries


def get_hadith_lineage_detail(db: Session, public_id: str, *, limit: int = 50) -> HadithLineageRead:
    uid = parse_report_uid(public_id).canonical_uid
    groups = _edges_for(db, [uid])[uid]
    peer_uids = [peer for edges in groups.values() for peer, _ in edges[:limit]]
    registry = _registry(db, list(dict.fromkeys([uid, *peer_uids])))
    excerpts = _excerpts(db, {peer: registry[peer] for peer in peer_uids if peer in registry})
    own = registry[uid][0] if uid in registry else None
    declared = (own.declared_sigla_json or []) if own else []
    titles = _source_titles(db, set(declared))
    return HadithLineageRead(
        public_id=uid,
        is_derivative_compendium=bool(own and is_derivative_compendium_book(own.source_book_id)),
        declared_sources=[titles.get(book, book) for book in declared],
        quoted_from=_peers(groups["quotes_source"], "quotes_source", registry, excerpts, limit),
        quoted_in=_peers(groups["quoted_by"], "quoted_by", registry, excerpts, limit),
        parallel_primary=_peers(groups[PARALLEL], PARALLEL, registry, excerpts, limit),
        internal_repeats=_peers(groups[REPEAT], REPEAT, registry, excerpts, limit),
        quoted_from_total=len(groups["quotes_source"]),
        quoted_in_total=len(groups["quoted_by"]),
        parallel_primary_total=len(groups[PARALLEL]),
        internal_repeats_total=len(groups[REPEAT]),
    )


def _chain_counts(db: Session, book: Book) -> dict[str, int]:
    """Chains and the people in them. Gaps are not people."""
    if db.scalar(select(Hadith.id).where(Hadith.book_id == book.id).limit(1)) is not None:
        total = db.scalar(
            select(func.count(Chain.id)).join(Hadith, Hadith.id == Chain.hadith_id).where(Hadith.book_id == book.id)
        )

        def nodes(*columns):
            return (
                select(*columns)
                .select_from(ChainNode)
                .join(Chain, Chain.id == ChainNode.chain_id)
                .join(Hadith, Hadith.id == Chain.hadith_id)
                .where(
                    Hadith.book_id == book.id,
                    ChainNode.node_type.in_(("named_narrator", "imam", "pronoun_relation")),
                )
            )

        human = db.scalar(nodes(func.count(ChainNode.id)))
        by_status = dict(
            db.execute(
                nodes(MentionResolution.status, func.count(func.distinct(ChainNode.id)))
                .join(MentionResolution, MentionResolution.chain_node_id == ChainNode.id)
                .where(
                    MentionResolution.resolver_version == PERSON_RESOLVER_VERSION,
                    MentionResolution.rank == 1,
                )
                .group_by(MentionResolution.status)
            ).all()
        )
        resolved = by_status.get("resolved", 0) + by_status.get("latent", 0)
        ambiguous = by_status.get("ambiguous", 0)
    else:
        scope = StagedReport.source_book_id == book.source_book_id
        total = db.scalar(
            select(func.count(StagedChain.id))
            .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
            .where(scope)
        )
        by_status = dict(
            db.execute(
                select(StagedChainNode.resolution_status, func.count(StagedChainNode.id))
                .join(StagedChain, StagedChain.id == StagedChainNode.staged_chain_id)
                .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
                .where(scope, StagedChainNode.is_gap.is_(False))
                .group_by(StagedChainNode.resolution_status)
            ).all()
        )
        human = sum(by_status.values())
        resolved = by_status.get("resolved", 0)
        ambiguous = by_status.get("ambiguous", 0)
    return {
        "total_chains_count": total or 0,
        "total_human_nodes": human or 0,
        "resolved_human_nodes": resolved,
        "ambiguous_human_nodes": ambiguous,
        "unresolved_human_nodes": (human or 0) - resolved - ambiguous,
    }


def get_book_hadith_stats(db: Session, book_id: int) -> BookHadithStatsRead:
    book = db.get(Book, book_id)
    if book is None:
        raise ValueError(f"Unknown book_id: {book_id}")
    dispositions: Counter = Counter()
    tiers: Counter = Counter()
    for disposition, tier, count in db.execute(
        select(ReportRegistry.chain_disposition, ReportRegistry.tier, func.count())
        .where(ReportRegistry.book_id == book_id)
        .group_by(ReportRegistry.chain_disposition, ReportRegistry.tier)
    ):
        dispositions[disposition] += count
        tiers[tier] += count

    link = ReportLineageLink

    def by_peer(own, peer, kind: str) -> Counter:
        return Counter(
            dict(db.execute(select(peer, func.count()).where(own == book_id, link.kind == kind).group_by(peer)).all())
        )

    sources = by_peer(link.src_book_id, link.dst_book_id, QUOTES)
    quoting = by_peer(link.dst_book_id, link.src_book_id, QUOTES)
    parallels = by_peer(link.src_book_id, link.dst_book_id, PARALLEL) + by_peer(
        link.dst_book_id, link.src_book_id, PARALLEL
    )
    repeats = db.scalar(
        select(func.count()).select_from(link).where(link.src_book_id == book_id, link.kind == REPEAT)
    )
    peer_ids = {peer for counts in (sources, quoting, parallels) for peer, _ in counts.most_common(10)}
    peers = {
        row.id: row
        for row in db.execute(
            select(Book.id, Book.source_book_id, Book.title_original).where(Book.id.in_(peer_ids))
        )
    }

    def top(counts: Counter) -> list[BookLineagePeerBookCountRead]:
        return [
            BookLineagePeerBookCountRead(
                book_id=peer,
                source_book_id=peers[peer].source_book_id,
                title_original=peers[peer].title_original,
                link_count=count,
            )
            for peer, count in counts.most_common(10)
            if peer in peers
        ]

    return BookHadithStatsRead(
        book_id=book.id,
        source_book_id=book.source_book_id,
        title_original=book.title_original,
        corpus_tier=tiers.most_common(1)[0][0] if tiers else "unsegmented",
        is_derivative_compendium=is_derivative_compendium_book(book.source_book_id),
        segmented_hadith_count=sum(count for name, count in dispositions.items() if name != "retired"),
        chained_hadith_count=dispositions["chained"],
        context_attributed_count=dispositions["context_attributed"],
        no_printed_chain_count=dispositions["no_printed_chain"],
        quoted_from_total=sum(sources.values()),
        quoted_in_total=sum(quoting.values()),
        parallel_primary_total=sum(parallels.values()),
        internal_repeat_total=repeats or 0,
        top_quoted_sources=top(sources),
        top_quoting_collections=top(quoting),
        top_parallel_collections=top(parallels),
        **_chain_counts(db, book),
    )
