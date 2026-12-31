"""Build Chain/ChainNode rows from extracted hadiths' isnad_raw text."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import re

from sqlalchemy import delete, inspect, select
from sqlalchemy.orm import Session, selectinload

from eshia_research.corpus import CANONICAL_FOUR_BOOK_SOURCE_IDS
from eshia_research.isnad.tokenizer import (
    COLLECTIVE,
    IMAM,
    NAMED,
    PRONOUN,
    UNKNOWN,
    TokenizedChain,
    preprocess_compendium_isnad,
    split_gap_marker,
    tokenize_isnad,
    tokenize_isnad_with_route_groups,
)
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.rijal.effective_resolution import ADMIN_REVIEWER
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    ChainNodeCandidate,
    Hadith,
    HadithSplitReview,
    MashyakhaExpansion,
    MentionResolution,
    Person,
    PersonSurfaceForm,
    PersonResolutionDecision,
    PersonResolutionExternalReview,
)

REJECTED_HADITH_STATUS = "rejected_non_hadith_fragment"


@dataclass
class ChainIndexStats:
    hadiths: int = 0
    chains: int = 0
    nodes: int = 0
    needs_review: int = 0
    flag_counts: Counter = field(default_factory=Counter)
    # Only filled by the resolution-preserving rebuild.
    preserved_nodes: int = 0
    dropped_claim_nodes: int = 0
    dropped_reviewed_decisions: int = 0
    dropped_surviving_token_decisions: int = 0
    quarantined_conflicting_decisions: int = 0
    retired_obsolete_token_decisions: int = 0
    retired_unknown_node_decisions: int = 0
    changed_hadith_ids: list[int] = field(default_factory=list)
    quarantined_node_ids: list[int] = field(default_factory=list)

    @property
    def clean_ratio(self) -> float:
        return 0.0 if not self.chains else 1 - (self.needs_review / self.chains)


def _delete_node_dependents(db: Session, node_ids) -> None:
    """Delete every derived identity claim before replacing chain nodes."""
    db.execute(
        delete(PersonResolutionExternalReview).where(
            PersonResolutionExternalReview.chain_node_id.in_(node_ids)
        )
    )
    db.execute(
        delete(PersonResolutionDecision).where(
            PersonResolutionDecision.chain_node_id.in_(node_ids)
        )
    )
    db.execute(
        delete(MentionResolution).where(MentionResolution.chain_node_id.in_(node_ids))
    )
    db.execute(
        delete(ChainNodeCandidate).where(ChainNodeCandidate.chain_node_id.in_(node_ids))
    )


def _delete_chain_dependents(db: Session, chain_ids) -> None:
    """Delete claims keyed on the chain itself.

    A rebuild gives every chain a new id, so a Mashyakha expansion proposal
    left behind points at a chain that no longer exists — and the
    materializer only sweeps proposals for chains it can still see, so
    nothing else would ever collect them.
    """
    db.execute(
        delete(MashyakhaExpansion).where(MashyakhaExpansion.chain_id.in_(chain_ids))
    )


def rebuild_chain_index(
    db: Session,
    *,
    source_book_ids: tuple[str, ...] | list[str] | None = None,
    book_ids: list[int] | None = None,
    parser_version: str = "isnad_v1",
    allow_matn_opening_recovery: bool = False,
    commit: bool = True,
) -> ChainIndexStats:
    """Rebuild chains for the selected books' hadiths from isnad_raw.

    Deletes and recreates — chains are derived data; hadiths.isnad_raw is
    the source of truth.
    """
    query = db.query(Book.id)
    if book_ids:
        query = query.filter(Book.id.in_(book_ids))
    else:
        selected = tuple(source_book_ids or CANONICAL_FOUR_BOOK_SOURCE_IDS)
        query = query.filter(Book.source_book_id.in_(selected))
    selected_book_ids = [row[0] for row in query.all()]

    stats = ChainIndexStats()
    if not selected_book_ids:
        return stats

    hadith_ids_subq = select(Hadith.id).where(Hadith.book_id.in_(selected_book_ids))
    chain_ids_subq = select(Chain.id).where(Chain.hadith_id.in_(hadith_ids_subq))
    node_ids_subq = select(ChainNode.id).where(ChainNode.chain_id.in_(chain_ids_subq))
    _delete_node_dependents(db, node_ids_subq)
    _delete_chain_dependents(db, chain_ids_subq)
    db.execute(delete(ChainNode).where(ChainNode.chain_id.in_(chain_ids_subq)))
    db.execute(delete(Chain).where(Chain.hadith_id.in_(hadith_ids_subq)))
    # Rebuilding the hadith index replaces hadith rows (new ids), which can
    # strand chains pointing at deleted hadiths — sqlite doesn't enforce the
    # FK here. Sweep those (and their nodes/candidates) regardless of book
    # selection.
    orphan_chain_ids = select(Chain.id).where(~Chain.hadith_id.in_(select(Hadith.id)))
    orphan_node_ids = select(ChainNode.id).where(ChainNode.chain_id.in_(orphan_chain_ids))
    _delete_node_dependents(db, orphan_node_ids)
    _delete_chain_dependents(db, orphan_chain_ids)
    db.execute(delete(ChainNode).where(ChainNode.chain_id.in_(orphan_chain_ids)))
    db.execute(delete(Chain).where(~Chain.hadith_id.in_(select(Hadith.id))))
    # Proposals whose chain vanished in an earlier partial rebuild.
    db.execute(
        delete(MashyakhaExpansion).where(
            ~MashyakhaExpansion.chain_id.in_(select(Chain.id))
        )
    )
    # Derived claims whose node vanished in an earlier partial rebuild.
    live_node_ids = select(ChainNode.id)
    db.execute(
        delete(PersonResolutionExternalReview).where(
            ~PersonResolutionExternalReview.chain_node_id.in_(live_node_ids)
        )
    )
    db.execute(
        delete(PersonResolutionDecision).where(
            ~PersonResolutionDecision.chain_node_id.in_(live_node_ids)
        )
    )
    db.execute(
        delete(MentionResolution).where(~MentionResolution.chain_node_id.in_(live_node_ids))
    )
    db.execute(
        delete(ChainNodeCandidate).where(
            ~ChainNodeCandidate.chain_node_id.in_(live_node_ids)
        )
    )
    db.flush()

    for hadith_id, isnad_raw in _effective_isnads(
        db, Hadith.book_id.in_(selected_book_ids),
        allow_matn_opening_recovery=allow_matn_opening_recovery,
    ):
        _index_hadith(db, hadith_id, isnad_raw, parser_version, stats)
        # Chunked commits keep SQLite write locks short — a crawl may be
        # writing to the same database file concurrently.
        if commit and stats.hadiths % 500 == 0:
            db.commit()

    if commit:
        db.commit()
    return stats


def _effective_isnads(db: Session, *criteria, allow_matn_opening_recovery: bool = False) -> list[tuple[int, str]]:
    """(hadith_id, isnad) with an approved split overriding the extractor (including intentional null isnad)."""

    rows = db.execute(
        select(
            Hadith.id,
            Hadith.review_status,
            Hadith.isnad_raw,
            Hadith.matn_raw,
            Book.source_book_id,
            HadithSplitReview.id,
            HadithSplitReview.review_status,
            HadithSplitReview.approved_isnad_raw,
            HadithSplitReview.approved_matn_raw,
        )
        .join(Book, Book.id == Hadith.book_id)
        .outerjoin(
            HadithSplitReview,
            HadithSplitReview.hadith_id == Hadith.id,
        )
        .where(Hadith.review_status != REJECTED_HADITH_STATUS, *criteria)
        .order_by(Hadith.id)
    ).all()
    out: list[tuple[int, str]] = []
    for hid, h_status, raw_isnad, raw_matn, source_id, sr_id, sr_status, app_isnad, app_matn in rows:
        if (h_status or "") == REJECTED_HADITH_STATUS or (sr_id is not None and (sr_status or "") == "rejected"):
            continue
        if sr_id is not None and sr_status == "approved":
            # Never resurrect raw_isnad when an approved split explicitly cleared approved_isnad_raw!
            text = (app_isnad or "").strip()
        else:
            text = (raw_isnad or "").strip()
            if not text and allow_matn_opening_recovery:
                text = preprocess_compendium_isnad(
                    None, raw_matn, source_id, allow_matn_opening_recovery=True
                ).clean_isnad
        if text and source_id in {"11005", "71860"}:
            text = preprocess_compendium_isnad(text, source_book_id=source_id).clean_isnad
        if text:
            out.append((int(hid), text))
    return out


def _index_hadith(
    db: Session,
    hadith_id: int,
    isnad_raw: str,
    parser_version: str,
    stats: ChainIndexStats,
    route_by_chain_id: dict[int, int] | None = None,
) -> list[ChainNode]:
    stats.hadiths += 1
    nodes: list[ChainNode] = []
    for chain_number, (route_idx, parsed) in enumerate(
        tokenize_isnad_with_route_groups(isnad_raw), start=1
    ):
        needs_review = parsed.needs_review
        chain = Chain(
            hadith_id=hadith_id,
            chain_number=chain_number,
            raw_isnad=isnad_raw,
            parser_version=parser_version,
            node_count=len(parsed.tokens),
            flags=",".join(sorted(parsed.flags)) or None,
            review_status="needs_review" if needs_review else "pending",
        )
        db.add(chain)
        db.flush()  # chain.id for the nodes
        if route_by_chain_id is not None and chain.id is not None:
            route_by_chain_id[int(chain.id)] = int(route_idx)
        stats.chains += 1
        stats.needs_review += int(needs_review)
        stats.flag_counts.update(parsed.flags)
        for position, token in enumerate(parsed.tokens):
            node = ChainNode(
                chain_id=chain.id,
                position=position,
                raw_token=token.raw,
                token_normalised=token.norm[:512],
                transmission_phrase=token.phrase,
                node_type=token.node_type,
                relation_kind=token.relation_kind,
            )
            db.add(node)
            nodes.append(node)
            stats.nodes += 1
    return nodes


# --- resolution-preserving rebuild -------------------------------------------
_NODE_IDENTITY = (
    "canonical_narrator_id",
    "confidence",
    "resolution_method",
    "resolution_reason",
    "review_status",
)
# Decisions come before external reviews, which point at them; candidates preserved too.
_CLAIM_MODELS = (
    MentionResolution,
    PersonResolutionDecision,
    PersonResolutionExternalReview,
    ChainNodeCandidate,
)


_CLAIM_HONORIFIC_TAIL_RE = re.compile(
    normalise_arabic_persian(
        r"(?:\s+(?:عليه\s+السلام|عليهم\s+السلام|عليهما\s+السلام|عليها\s+السلام|صلي\s+الله\s+عليه\s+و\s*اله|رحمه\s+الله|رضي\s+الله\s+عنه|ع|ص))+$"
    )
)
_CLAIM_LEADING_QALA_RE = re.compile(normalise_arabic_persian(r"^(?:قال|عن)\s+(?=\S)"))
_CLAIM_TRAILING_AW_RE = re.compile(normalise_arabic_persian(r"\s+(?:او|قال)$"))
_CONJUNCT_TRANSMISSION_GUARD_RE = re.compile(
    normalise_arabic_persian(r"(?:^|\s)(?:عن|عمن|حدثنا|حدثني|اخبرنا|اخبرني|روي|باسناده)(?:\s|$)")
)


def _neighbor_conjunct_stems(st: str | None) -> tuple[str | None, ...]:
    """Expand an unsplit legacy co-narrator neighbor (`X و Y`) into its individual conjunct stems."""
    if st is None:
        return (None,)
    waw_sep = f" {normalise_arabic_persian('و')} "
    if waw_sep not in st or _CONJUNCT_TRANSMISSION_GUARD_RE.search(st):
        return (st,)
    parts = [_canon_claim_token(p) for p in st.split(waw_sep)]
    parts = [p for p in parts if p]
    if not (1 < len(parts) <= 6):
        return (st,)
    out: list[str | None] = [st]
    for p in parts:
        if p not in out:
            out.append(p)
    return tuple(out)
_FAMILY_PRONOUN_CANON_TOKENS: frozenset[str] = frozenset(
    normalise_arabic_persian(t)
    for t in ("أبيه", "أخيه", "جده", "عمه", "أمه", "ابنه", "أبيهما")
)
_PRONOUN_CANON_TOKENS: frozenset[str] = _FAMILY_PRONOUN_CANON_TOKENS | frozenset(
    normalise_arabic_persian(t)
    for t in ("عنه", "عنهما", "عنهم", "بهذا الإسناد", "بإسناده", "مثله")
)


def _canon_claim_token(norm: str | None) -> str:
    base = split_gap_marker((norm or "").strip())[0].strip()
    base = _CLAIM_HONORIFIC_TAIL_RE.sub("", base).strip()
    base = _CLAIM_LEADING_QALA_RE.sub("", base).strip()
    base = _CLAIM_TRAILING_AW_RE.sub("", base).strip()
    return base


def _exact_occurrence_stem(norm: str | None) -> str:
    s = re.sub(r"\s+(?:معا|کلاهما)$", "", (norm or "").strip())
    return _CLAIM_HONORIFIC_TAIL_RE.sub("", s).strip()


_ANCHOR_NODE_TYPES = (NAMED, PRONOUN, COLLECTIVE)


def _node_keys(hadith_id: int, nodes: list[ChainNode], route_group_id: int = 0):
    """Yield `(node, 5-tier route-scoped keys tuple)` ordered from exact context to route-wide token.

    Crucially:
    1. Every tier key includes `route_group_id` so claims, singleton buckets, and external-review
       provenance NEVER leak across independent routes (`ع و`, `ح و`, `. و`, `multi_route`).
    2. `neighbour()` includes `NAMED`, `PRONOUN` (`أبيه`), and `COLLECTIVE` (`عدة من أصحابنا`)
       links — skipping ONLY `UNKNOWN` gap markers and `IMAM` terminals — so intervening pronouns
       are never skipped when constructing neighbor keys.
    """

    def neighbour(index: int, step: int, strip: bool) -> str | None:
        index += step
        while 0 <= index < len(nodes):
            if nodes[index].node_type in _ANCHOR_NODE_TYPES:
                norm = nodes[index].token_normalised
                return _canon_claim_token(norm) if strip else norm
            index += step
        return None

    for index, node in enumerate(nodes):
        raw_norm = node.token_normalised
        strip_norm = _canon_claim_token(raw_norm)
        left_ex = neighbour(index, -1, False)
        right_ex = neighbour(index, 1, False)
        left_st = neighbour(index, -1, True)
        right_st = neighbour(index, 1, True)
        keys = (
            (hadith_id, route_group_id, "eb", raw_norm, left_ex, right_ex),
            (hadith_id, route_group_id, "sb", strip_norm, left_st, right_st),
            (hadith_id, route_group_id, "L", strip_norm, left_st),
            (hadith_id, route_group_id, "R", strip_norm, right_st),
            (hadith_id, route_group_id, "T", strip_norm),
        )
        yield node, keys


def _route_tok_eq(old_tok: str, new_tok: str) -> bool:
    if not old_tok or not new_tok:
        return False
    if old_tok == new_tok or new_tok in _neighbor_conjunct_stems(old_tok):
        return True
    if len(old_tok) >= 5 and len(new_tok) >= 5 and (old_tok in new_tok or new_tok in old_tok):
        return True
    return False


def _lcs_match_count(seq_a: list[str], seq_b: list[str]) -> int:
    if not seq_a or not seq_b:
        return 0
    dp = [0] * (len(seq_b) + 1)
    for a in seq_a:
        prev = 0
        for j, b in enumerate(seq_b, start=1):
            cur = dp[j]
            if _route_tok_eq(a, b):
                dp[j] = prev + 1
            elif dp[j - 1] > dp[j]:
                dp[j] = dp[j - 1]
            prev = cur
    return dp[-1]


def _slice_route_similarity(
    old_nodes: list[ChainNode], route_chains: list[TokenizedChain],
    ch_flags: set[str] | None = None,
) -> tuple[float, int]:
    """Return `(best_similarity_score, best_matched_token_count)` of `old_nodes` against `route_chains`."""
    o_ni = [
        _canon_claim_token(nd.token_normalised)
        for nd in old_nodes
        if nd.node_type not in (UNKNOWN, IMAM) and _canon_claim_token(nd.token_normalised)
    ]
    o_imam = next(
        (
            _canon_claim_token(nd.token_normalised)
            for nd in reversed(old_nodes)
            if nd.node_type == IMAM and _canon_claim_token(nd.token_normalised)
        ),
        None,
    )
    o_has_gap = bool({"raf", "mursal_opening"} & (ch_flags or set())) or any(
        nd.node_type == UNKNOWN or bool(split_gap_marker((nd.token_normalised or "").strip())[1])
        for nd in old_nodes
    )
    best_score = -1e9
    best_matched = 0
    for tc in route_chains:
        n_ni = [
            _canon_claim_token(t.norm)
            for t in tc.tokens
            if t.node_type not in (UNKNOWN, IMAM) and _canon_claim_token(t.norm)
        ]
        n_imam = next(
            (
                _canon_claim_token(t.norm)
                for t in reversed(tc.tokens)
                if t.node_type == IMAM and _canon_claim_token(t.norm)
            ),
            None,
        )
        n_has_gap = any(t.node_type == UNKNOWN for t in tc.tokens) or bool({"raf", "mursal_opening"} & tc.flags)
        lcs_ni = _lcs_match_count(o_ni, n_ni)
        unmatched_o = max(0, len(o_ni) - lcs_ni)
        unmatched_n = max(0, len(n_ni) - lcs_ni)
        starter_bonus = 2.0 if (o_ni and n_ni and _route_tok_eq(o_ni[0], n_ni[0])) else 0.0
        pre_imam_bonus = 2.0 if (o_ni and n_ni and _route_tok_eq(o_ni[-1], n_ni[-1])) else 0.0
        imam_matched = 1 if (o_imam and n_imam and _route_tok_eq(o_imam, n_imam)) else 0
        gap_parity_bonus = 1.0 if (o_has_gap == n_has_gap) else 0.0
        score = (
            3.0 * lcs_ni
            + starter_bonus
            + pre_imam_bonus
            + 1.0 * imam_matched
            + gap_parity_bonus
            - 1.5 * unmatched_o
            - 0.75 * unmatched_n
        )
        tot_m = lcs_ni + imam_matched
        if (score, tot_m) > (best_score, best_matched):
            best_score = score
            best_matched = tot_m
    return best_score, best_matched


def _segment_against_target_routes(
    old_chains_for_hid: list[Chain],
    target_parsed_routes: list[tuple[int, TokenizedChain]],
) -> list[tuple[int, list[ChainNode]]]:
    """Segment and align `old_chains_for_hid` against a specific `(route_id, TokenizedChain)` target parse."""
    distinct_routes = list(dict.fromkeys(r for r, _ in target_parsed_routes))
    if not old_chains_for_hid:
        return []
    if len(distinct_routes) <= 1:
        r0 = distinct_routes[0] if distinct_routes else 0
        return [(r0, sorted(ch.nodes, key=lambda n: n.position)) for ch in old_chains_for_hid]

    if len(old_chains_for_hid) == len(target_parsed_routes) == 2 and all(
        "convergence_expanded" in ch.flags for _, ch in target_parsed_routes
    ):
        # A markerless paired opening was previously expanded as two
        # Cartesian siblings [A,X,Z,...], [A,Y,Z,...]. Both copies of A
        # belong only to arm one, and both copies of Z only to arm two.
        (ra, left), (rb, right) = target_parsed_routes
        a, b = ([t.norm for t in tc.tokens] for tc in (left, right))
        x, y = (sorted(ch.nodes, key=lambda n: n.position) for ch in old_chains_for_hid)
        if (len(a) >= 3 and len(a) == len(b) and a[2:] == b[2:]
                and [n.token_normalised for n in x] == a[:2] + b[1:]
                and [n.token_normalised for n in y] == a[:1] + b):
            return [(ra, x[:2] + x[3:]), (rb, y[1:]), (ra, y[:1]), (rb, x[2:3])]

    # Legacy parsing split on ح but stopped at the first Imam within
    # each part. A newly visible “ع و” route cannot consume the next part.
    by_part: dict[int, list[tuple[int, TokenizedChain]]] = defaultdict(list)
    for route, parsed in target_parsed_routes:
        by_part[parsed.tahwil_part].append((route, parsed))
    if 1 < len(by_part) == len(old_chains_for_hid) < len(distinct_routes):
        return [
            segment
            for chain, targets in zip(old_chains_for_hid, by_part.values())
            for segment in _segment_against_target_routes([chain], targets)
        ]

    new_chains_by_r: dict[int, list[TokenizedChain]] = defaultdict(list)
    route_non_imam_seqs: dict[int, list[list[str]]] = defaultdict(list)
    route_starters: dict[int, set[str]] = defaultdict(set)
    route_imam_canons: dict[int, set[str]] = defaultdict(set)
    for r_id, tc in target_parsed_routes:
        new_chains_by_r[r_id].append(tc)
        ni_seq = [
            _canon_claim_token(t.norm)
            for t in tc.tokens
            if t.node_type not in (UNKNOWN, IMAM) and _canon_claim_token(t.norm)
        ]
        if ni_seq:
            route_non_imam_seqs[r_id].append(ni_seq)
        for t in reversed(tc.tokens):
            if t.node_type == IMAM:
                im_c = _canon_claim_token(t.norm)
                if im_c:
                    route_imam_canons[r_id].add(im_c)
                break
        if tc.tokens:
            first_raw_norm = tc.tokens[0].norm
            if first_raw_norm:
                route_starters[r_id].add(first_raw_norm)
            first_c = _canon_claim_token(first_raw_norm)
            if first_c:
                for st_v in _neighbor_conjunct_stems(first_c):
                    if st_v:
                        route_starters[r_id].add(st_v)

    _ghayruhu_canon = _canon_claim_token(normalise_arabic_persian("غيره"))

    def _matches_full_route(seq_nodes: list[ChainNode], r_id: int) -> bool:
        p_ni = [
            _canon_claim_token(nd.token_normalised)
            for nd in seq_nodes
            if nd.node_type not in (UNKNOWN, IMAM)
            and _canon_claim_token(nd.token_normalised)
            and _canon_claim_token(nd.token_normalised) != _ghayruhu_canon
        ]
        # Legacy parses occasionally misclassified a matn-spilled terminal Imam (`أبي إبراهيم ع في الرجل...`)
        # or honorific-less co-Imam (`أبي جعفر`) as `NAMED`; strip that trailing Imam token only when it
        # matches or begins with `r_id`'s terminal Imam.
        if (
            len(p_ni) >= 1
            and seq_nodes
            and seq_nodes[-1].node_type == NAMED
            and any(
                p_ni[-1] == im_c or p_ni[-1].startswith(f"{im_c} ")
                for im_c in route_imam_canons.get(r_id, ())
            )
        ):
            p_ni = p_ni[:-1]
        if p_ni:
            for target_seq in route_non_imam_seqs.get(r_id, ()):
                if len(p_ni) == len(target_seq) and all(
                    _route_tok_eq(a, b) for a, b in zip(p_ni, target_seq)
                ):
                    return True
            return False
        if not seq_nodes:
            return False
        if r_id not in route_non_imam_seqs:
            return seq_nodes[0].token_normalised in route_starters.get(r_id, set())
        return False

    def _matches_any_prefix(old_prefix: list[ChainNode], r_id: int) -> bool:
        p_ni = [
            _canon_claim_token(nd.token_normalised)
            for nd in old_prefix
            if nd.node_type not in (UNKNOWN, IMAM) and _canon_claim_token(nd.token_normalised)
        ]
        if not p_ni:
            return False
        for target_seq in route_non_imam_seqs.get(r_id, ()):
            if len(p_ni) == len(target_seq) and all(
                _route_tok_eq(a, b) for a, b in zip(p_ni, target_seq)
            ):
                return True
        return False

    def _try_split_spliced(
        nodes_seq: list[ChainNode],
        min_ri: int,
        *,
        has_tahwil: bool = False,
    ) -> list[tuple[int, list[ChainNode]]] | None:
        # 1. Explicit `tahwil` (`ح` / `ح و`) chains were ALREADY split by the legacy tokenizer.
        if has_tahwil:
            return None
        # 2. Never falsely split a complete legacy route whose non-Imam narrators already match
        #    a single complete target route (`P0-2` guard, e.g. `[A, B, A, K]`).
        if any(
            _matches_full_route(nodes_seq, distinct_routes[ri])
            for ri in range(min_ri, len(distinct_routes))
        ):
            return None
        for ri in range(min_ri, len(distinct_routes) - 1):
            r_id = distinct_routes[ri]
            for k in range(1, len(nodes_seq)):
                nxt_nd = nodes_seq[k]
                if nxt_nd.node_type == IMAM and k == len(nodes_seq) - 1:
                    continue
                if not _matches_any_prefix(nodes_seq[:k], r_id):
                    continue
                nxt_c = _canon_claim_token(nxt_nd.token_normalised)
                nxt_candidates = {nxt_nd.token_normalised}
                if nxt_c:
                    nxt_candidates.update(s for s in _neighbor_conjunct_stems(nxt_c) if s)
                for next_ri in range(ri + 1, len(distinct_routes)):
                    next_r_id = distinct_routes[next_ri]
                    if not (nxt_candidates & route_starters.get(next_r_id, set())):
                        continue
                    sub_tail = _try_split_spliced(nodes_seq[k:], next_ri, has_tahwil=False)
                    if sub_tail is not None:
                        return [(r_id, nodes_seq[:k]), *sub_tail]
                    # The right segment after a splice cut `k` MUST match a full target route `next_r_id`,
                    # never a truncated suffix missing `next_r_id`'s opening narrators!
                    if _matches_full_route(nodes_seq[k:], next_r_id):
                        return [(r_id, nodes_seq[:k]), (next_r_id, nodes_seq[k:])]
        return None

    ordered_by_idx: list[list[ChainNode]] = [
        sorted(ch.nodes, key=lambda n: n.position) for ch in old_chains_for_hid
    ]
    flags_by_idx: list[set[str]] = [
        set(filter(None, (ch.flags or "").split(","))) for ch in old_chains_for_hid
    ]
    spliced_results: dict[int, list[tuple[int, list[ChainNode]]]] = {}
    nonspliced_indices: list[int] = []
    for idx, oc in enumerate(ordered_by_idx):
        sp = _try_split_spliced(oc, 0, has_tahwil=("tahwil" in flags_by_idx[idx]))
        if sp is not None:
            spliced_results[idx] = sp
        else:
            nonspliced_indices.append(idx)

    nonspliced_route_by_idx: dict[int, int] = {}
    if nonspliced_indices:
        M = len(nonspliced_indices)
        K = len(distinct_routes)
        sim_matrix: list[list[tuple[float, int]]] = [
            [
                _slice_route_similarity(ordered_by_idx[idx], new_chains_by_r[distinct_routes[ri]], flags_by_idx[idx])
                for ri in range(K)
            ]
            for idx in nonspliced_indices
        ]
        caps = [max(1, len(new_chains_by_r[distinct_routes[ri]])) for ri in range(K)]

        memo: dict[tuple[int, int, int], tuple[float, tuple[int, ...]]] = {}

        def _solve_dp(m_idx: int, cur_ri: int, used_in_cur: int) -> tuple[float, tuple[int, ...]]:
            if m_idx == M:
                return 0.0, ()
            state = (m_idx, cur_ri, used_in_cur)
            if state in memo:
                return memo[state]
            best_val = -1e18
            best_path: tuple[int, ...] = ()
            for ri in range(cur_ri, K):
                sc, matched_cnt = sim_matrix[m_idx][ri]
                new_used = (used_in_cur + 1) if (ri == cur_ri and used_in_cur > 0) else 1
                cov_bonus = 2.0 if (new_used == 1 and matched_cnt > 0) else 0.0
                over_pen = 4.0 if new_used > caps[ri] else 0.0
                order_bias = (
                    0.01 * (1.0 - abs((m_idx / max(1, M - 1)) - (ri / max(1, K - 1))))
                    if M > 1 and K > 1
                    else 0.0
                )
                rem_val, rem_path = _solve_dp(m_idx + 1, ri, new_used)
                tot = sc + cov_bonus - over_pen + order_bias + rem_val
                if tot > best_val:
                    best_val = tot
                    best_path = (ri, *rem_path)
            memo[state] = (best_val, best_path)
            return memo[state]

        _, chosen_ris = _solve_dp(0, 0, 0)
        for m_pos, idx in enumerate(nonspliced_indices):
            nonspliced_route_by_idx[idx] = distinct_routes[chosen_ris[m_pos]]

    out_segments: list[tuple[int, list[ChainNode]]] = []
    for idx, oc in enumerate(ordered_by_idx):
        if idx in spliced_results:
            out_segments.extend(spliced_results[idx])
        else:
            out_segments.append((nonspliced_route_by_idx[idx], oc))
    return out_segments


def _segment_old_chains_by_route(
    old_chains_for_hid: list[Chain],
    parsed_with_routes: list[tuple[int, TokenizedChain]],
    fallback_old_raw: str | None = None,
) -> list[tuple[int, list[ChainNode]]]:
    """Segment legacy chains and map legacy routes AT MOST 1-to-1 to surviving routes across overrides."""
    if not old_chains_for_hid:
        return []
    old_raw_texts = {
        (ch.raw_isnad or "").strip() for ch in old_chains_for_hid if (ch.raw_isnad or "").strip()
    }
    if not old_raw_texts and (fallback_old_raw or "").strip():
        old_raw_texts = {(fallback_old_raw or "").strip()}
    if len(old_raw_texts) == 1:
        old_raw = next(iter(old_raw_texts))
        old_parsed = tokenize_isnad_with_route_groups(old_raw)
        distinct_old_r = list(dict.fromkeys(r for r, _ in old_parsed))
        distinct_new_r = list(dict.fromkeys(r for r, _ in parsed_with_routes))
        old_tok_sig = [(r, tc.flags, [(t.norm, t.node_type) for t in tc.tokens]) for r, tc in old_parsed]
        new_tok_sig = [(r, tc.flags, [(t.norm, t.node_type) for t in tc.tokens]) for r, tc in parsed_with_routes]
        if distinct_old_r and max(len(distinct_old_r), len(distinct_new_r)) >= 2 and old_tok_sig != new_tok_sig:
            # 1. Preserve original route boundaries on the legacy isnad BEFORE applying the override!
            pre_segments = _segment_against_target_routes(old_chains_for_hid, old_parsed)
            if not distinct_new_r:
                return [(-(distinct_old_r.index(or_id) + 1), seg) for or_id, seg in pre_segments]

            # Align the complete printed source, including routes for which
            # the legacy parser never materialized a chain. Only afterwards
            # project the assignment back onto the persisted occurrences.
            old_chains_by_r: dict[int, list[TokenizedChain]] = defaultdict(list)
            new_chains_by_r: dict[int, list[TokenizedChain]] = defaultdict(list)
            for route, parsed in old_parsed:
                old_chains_by_r[route].append(parsed)
            for route, parsed in parsed_with_routes:
                new_chains_by_r[route].append(parsed)

            def compare(a: TokenizedChain, b: TokenizedChain) -> tuple[float, int]:
                def narrators(tc):
                    return [_canon_claim_token(t.norm) for t in tc.tokens if t.node_type in _ANCHOR_NODE_TYPES]

                left, right = narrators(a), narrators(b)
                if left and right and not _lcs_match_count(left, right):
                    return (-1e9, 0)
                nodes = [ChainNode(token_normalised=t.norm, node_type=t.node_type) for t in a.tokens]
                return _slice_route_similarity(nodes, [b], a.flags)

            K_old, K_new = len(distinct_old_r), len(distinct_new_r)
            r_sim = [
                [
                    max(compare(a, b) for a in old_chains_by_r[oi] for b in new_chains_by_r[ni])
                    for ni in distinct_new_r
                ]
                for oi in distinct_old_r
            ]

            # 2. Strictly injective monotonic route alignment (`ni` advances by >= 1 on every match):
            #    two distinct legacy routes can NEVER collapse onto one surviving route (`P0-1` guard).
            inj_memo: dict[tuple[int, int], tuple[float, tuple[int | None, ...]]] = {}

            def _align_inj(oi: int, min_ni: int) -> tuple[float, tuple[int | None, ...]]:
                if oi == K_old:
                    return 0.0, ()
                st = (oi, min_ni)
                if st in inj_memo:
                    return inj_memo[st]
                # Option A: leave legacy route `oi` unmatched (deleted by override)
                best_v, best_p = _align_inj(oi + 1, min_ni)
                best_map: tuple[int | None, ...] = (None, *best_p)
                for ni in range(min_ni, K_new):
                    sc, mc = r_sim[oi][ni]
                    if mc <= 0 or sc <= 0.0:
                        continue
                    sub_v, sub_p = _align_inj(oi + 1, ni + 1)
                    cand_v = sc + sub_v
                    if cand_v > best_v + 1e-9:
                        best_v = cand_v
                        best_map = (ni, *sub_p)
                inj_memo[st] = (best_v, best_map)
                return inj_memo[st]

            _, matched_nis = _align_inj(0, 0)
            old_to_new_route: dict[int, int] = {}
            for oi, or_id in enumerate(distinct_old_r):
                ni_chosen = matched_nis[oi]
                if ni_chosen is None:
                    old_to_new_route[or_id] = -(oi + 1)
                elif any(
                    oi_other != oi
                    and matched_nis[oi_other] is None
                    and abs(r_sim[oi_other][ni_chosen][0] - r_sim[oi][ni_chosen][0]) < 1e-6
                    for oi_other in range(K_old)
                ) or any(
                    ni_other not in matched_nis
                    and abs(r_sim[oi][ni_other][0] - r_sim[oi][ni_chosen][0]) < 1e-6
                    for ni_other in range(K_new)
                ):
                    # Exact tie between a kept and a deleted identical legacy route: fail closed!
                    old_to_new_route[or_id] = -(oi + 1)
                else:
                    old_to_new_route[or_id] = distinct_new_r[ni_chosen]
            return [(old_to_new_route.get(or_id, -999), seg) for or_id, seg in pre_segments]

    return _segment_against_target_routes(old_chains_for_hid, parsed_with_routes)


def _columns(row) -> dict:
    return {
        attr.key: getattr(row, attr.key)
        for attr in inspect(type(row)).column_attrs
        if attr.key != "chain_node_id"
    }


def _merge_claim_bundles(existing: tuple, incoming: tuple) -> tuple:
    """Union distinct reviewer/evidence/candidate rows respecting each table's exact UNIQUE constraint."""
    ex_id, (ex_m, ex_d, ex_r, ex_c) = existing
    in_id, (in_m, in_d, in_r, in_c) = incoming
    merged_id = {
        k: ex_id.get(k) if ex_id.get(k) is not None else in_id.get(k)
        for k in _NODE_IDENTITY
    }

    # uq_mention_resolution: (chain_node_id, person_id, resolver_version)
    # Strictly preserve `existing`'s priority order and re-rank sequentially (1, 2, ...)
    # per `resolver_version` so a node NEVER holds multiple `rank=1` or multiple `resolved` rows.
    raw_mentions_by_ver: dict[Any, list[dict]] = defaultdict(list)
    for src_list in (ex_m, in_m):
        for r in sorted(src_list, key=lambda x: (x.get("rank") or 999)):
            raw_mentions_by_ver[r.get("resolver_version")].append(r)
    merged_m: list[dict] = []
    for rver, ver_rows in raw_mentions_by_ver.items():
        has_named_person = any(r.get("person_id") is not None for r in ver_rows)
        seen_pids: set[Any] = set()
        seen_null_statuses: set[Any] = set()
        next_rank: int | None = None
        seen_resolved = False
        for r in ver_rows:
            pid = r.get("person_id")
            if pid is None:
                if has_named_person:
                    continue
                st_key = r.get("status")
                if st_key in seen_null_statuses:
                    continue
                seen_null_statuses.add(st_key)
            else:
                if pid in seen_pids:
                    continue
                seen_pids.add(pid)
            if next_rank is None:
                next_rank = min(
                    int(x.get("rank") or 1)
                    for x in ver_rows
                    if (x.get("person_id") is not None or not has_named_person)
                )
            row_copy = dict(r)
            row_copy["rank"] = next_rank
            if row_copy.get("status") == "resolved":
                if next_rank > 1 or seen_resolved:
                    row_copy["status"] = "ambiguous"
                else:
                    seen_resolved = True
            merged_m.append(row_copy)
            next_rank += 1

    # uq_chain_node_candidate_version: (chain_node_id, narrator_id, resolver_version)
    raw_cands_by_ver: dict[Any, list[dict]] = defaultdict(list)
    for src_c in (ex_c, in_c):
        for r in sorted(src_c, key=lambda x: (x.get("rank") or 999)):
            raw_cands_by_ver[r.get("resolver_version")].append(r)
    merged_c: list[dict] = []
    for _cver, c_rows in raw_cands_by_ver.items():
        seen_nids: set[Any] = set()
        next_crank: int | None = None
        for r in c_rows:
            nid = r.get("narrator_id")
            if nid in seen_nids:
                continue
            seen_nids.add(nid)
            if next_crank is None:
                next_crank = int(r.get("rank") or 1)
            c_copy = dict(r)
            c_copy["rank"] = next_crank
            merged_c.append(c_copy)
            next_crank += 1

    # uq_person_resolution_decision_node_reviewer_version: (chain_node_id, reviewer, resolver_version)
    dec_key_to_canonical_id: dict[tuple, Any] = {}
    old_dec_id_to_canonical: dict[Any, Any] = {}
    merged_d: list[dict] = []
    for r in ex_d + in_d:
        dk = (r.get("reviewer"), r.get("resolver_version"))
        if dk not in dec_key_to_canonical_id:
            dec_key_to_canonical_id[dk] = r["id"]
            merged_d.append(r)
        old_dec_id_to_canonical[r["id"]] = dec_key_to_canonical_id[dk]

    # uq_person_resolution_external_review_case: (chain_node_id, source_label, case_id)
    seen_rev: set[tuple] = set()
    merged_r: list[dict] = []
    for r in ex_r + in_r:
        mapped_did = old_dec_id_to_canonical.get(r.get("decision_id"), r.get("decision_id"))
        norm_r = {**r, "decision_id": mapped_did}
        rk = (norm_r.get("source_label"), norm_r.get("case_id"))
        if rk not in seen_rev:
            seen_rev.add(rk)
            merged_r.append(norm_r)

    return merged_id, [merged_m, merged_d, merged_r, merged_c]


def _project_convergence(
    db: Session,
    segmented: list[tuple[int, int, list[ChainNode]]],
    parsed_by_hid: dict[int, list[tuple[int, TokenizedChain]]],
    rows: list[dict[int, list[dict]]],
) -> None:
    """Reconstruct two occurrence lists from one printed, glued Y-junction.

    Negative ids are snapshot-local. Shared links carry their identity down
    both arms, but a review case has only one home. An unresolved compound
    claim stays on the retired compound for the loss accounting below.
    """
    counts = Counter(h for h, _, _ in segmented)
    result = []
    virtual_id = -1
    surfaces: dict[int, set[str]] = {}

    def matches(pid, choices):
        if pid is None:
            return None
        if pid not in surfaces:
            canonical = db.scalar(select(Person.canonical_name_norm).where(Person.id == pid))
            surfaces[pid] = set(db.scalars(
                select(PersonSurfaceForm.form_norm).where(PersonSurfaceForm.person_id == pid)
            ))
            if canonical:
                surfaces[pid].add(canonical)
        hits = [
            name for name in choices
            if name and any(form == name or form.startswith(name + " ") for form in surfaces[pid])
        ]
        return hits[0] if len(hits) == 1 else None

    for hid, route, nodes in segmented:
        targets = parsed_by_hid.get(hid, [])
        if (counts[hid] != 1 or route < 0 or len(targets) != 2
                or not all("convergence_expanded" in tc.flags for _, tc in targets)):
            result.append((hid, route, nodes))
            continue
        a, b = [[_canon_claim_token(t.norm) for t in tc.tokens] for _, tc in targets]
        old = [_canon_claim_token(n.token_normalised) for n in nodes]
        # Locate the actual printed conjunction, not another occurrence of
        # either name in the same report. Validate both sides and the stem.
        plans = []
        for i, node in enumerate(nodes):
            if node.node_type != NAMED or i >= len(a) or old[:i] != a[:i]:
                continue
            parts = re.split(r"(?<!بن)\s+و\s*", old[i])
            if len(parts) != 2 or parts[0] != a[i]:
                continue
            for j in range(min(i + 1, len(b))):
                if b[j] != parts[1] or a[:j] != b[:j]:
                    continue
                tail = len(b) - (len(a) - i - 1)
                stem_start = i + tail - j
                if (
                    tail > j
                    and stem_start < len(old)
                    and a[i + 1 :] == b[tail:]
                    and old[i + 1 : stem_start] == b[j + 1 : tail]
                    and old[stem_start] == b[tail]
                ):
                    plans.append((i, j, tail))
        if len(plans) != 1:
            result.append((hid, route, nodes))
            continue
        i, j, tail = plans[0]
        glued = nodes[i]
        choices = (a[i], b[j])
        decision_child = {
            d["id"]: matches(d.get("selected_person_id"), choices)
            for d in rows[1][glued.id]
        }

        def split_child(which):
            nonlocal virtual_id
            name = choices[which]
            token = targets[which][1].tokens[j if which else i]
            child = ChainNode(id=virtual_id, token_normalised=token.norm, node_type=token.node_type, review_status=glued.review_status)
            virtual_id -= 1
            for idx, key in ((0, "person_id"), (1, "selected_person_id"), (2, "decision_id")):
                keep = []
                for row in rows[idx][glued.id]:
                    target = decision_child.get(row[key]) if idx == 2 else matches(row[key], choices)
                    (rows[idx][child.id] if target == name else keep).append(row)
                rows[idx][glued.id] = keep
            return child

        def shared_copy(nd):
            nonlocal virtual_id
            copy = ChainNode(
                id=virtual_id, token_normalised=nd.token_normalised, node_type=nd.node_type,
                **{key: getattr(nd, key) for key in _NODE_IDENTITY},
            )
            virtual_id -= 1
            for idx in (0, 1, 3):
                rows[idx][copy.id] = rows[idx][nd.id]
            return copy

        stem_start = i + tail - j
        first = [*nodes[:i], split_child(0), *nodes[stem_start:]]
        second = [*(shared_copy(n) for n in nodes[:j]), split_child(1),
                  *nodes[i+1:stem_start], *(shared_copy(n) for n in nodes[stem_start:])]
        result.extend([(hid, targets[0][0], first), (hid, targets[1][0], second), (hid, -1, [glued])])
    segmented[:] = result


def _snapshot_claims(
    db: Session,
    segmented_chains: list[tuple[int, int, list[ChainNode]]],
    parsed_by_hid: dict[int, list[tuple[int, TokenizedChain]]] | None = None,
):
    """Map all 5 route-scoped key tiers to distinct substantive identity claims (bulk-loaded)."""
    tier_indices: list[dict] = [defaultdict(dict) for _ in range(5)]
    claim_nodes: list[tuple[int, int, str, tuple, bool]] = []
    all_node_ids = [
        nd.id
        for _hid, _rgrp, seg_nodes in segmented_chains
        for nd in seg_nodes
        if nd.node_type != UNKNOWN and nd.id is not None
    ]
    rows_by_model_and_nid: list[dict[int, list[dict]]] = [defaultdict(list) for _ in _CLAIM_MODELS]
    for m_idx, model in enumerate(_CLAIM_MODELS):
        for start_i in range(0, len(all_node_ids), 900):
            chunk_ids = all_node_ids[start_i : start_i + 900]
            for r_obj in db.scalars(
                select(model).where(model.chain_node_id.in_(chunk_ids)).order_by(model.id)
            ):
                rows_by_model_and_nid[m_idx][int(r_obj.chain_node_id)].append(_columns(r_obj))

    if parsed_by_hid:
        _project_convergence(db, segmented_chains, parsed_by_hid, rows_by_model_and_nid)
    for hadith_id, route_group_id, ordered_nodes in segmented_chains:
        for node, keys in _node_keys(hadith_id, ordered_nodes, route_group_id):
            if node.node_type == UNKNOWN:
                continue
            rows = [
                rows_by_model_and_nid[m_idx].get(int(node.id), [])
                for m_idx in range(len(_CLAIM_MODELS))
            ]
            identity = {name: getattr(node, name) for name in _NODE_IDENTITY}
            strip_norm = keys[4][3]
            left_st_vars = _neighbor_conjunct_stems(keys[1][4])
            right_st_vars = _neighbor_conjunct_stems(keys[1][5])
            expanded_keys_by_tier = (
                (keys[0],),
                tuple(
                    (hadith_id, route_group_id, "sb", strip_norm, l_v, r_v)
                    for l_v in left_st_vars
                    for r_v in right_st_vars
                ),
                tuple((hadith_id, route_group_id, "L", strip_norm, l_v) for l_v in left_st_vars),
                tuple((hadith_id, route_group_id, "R", strip_norm, r_v) for r_v in right_st_vars),
                (keys[4],),
            )
            if node.canonical_narrator_id is None and not any(rows):
                for t_idx, tier_keys in enumerate(expanded_keys_by_tier):
                    for key in tier_keys:
                        tier_indices[t_idx][key].setdefault("__unclaimed__", None)
                continue
            # Expanded chains repeat a node; only differing substantive target identities are ambiguity.
            if rows[1]:
                signature = repr(
                    ("decision", sorted({(r["selected_person_id"] or 0, r["decision_type"]) for r in rows[1]}))
                )
            elif rows[0]:
                rank1_rows = [r for r in rows[0] if (r.get("rank") or 1) == 1] or rows[0]
                signature = repr(
                    ("mention", sorted({(r["person_id"] or 0, r["status"]) for r in rank1_rows}))
                )
            elif rows[2]:
                signature = repr(
                    ("external", sorted({(r["matched_person_id"] or 0, r["verdict"]) for r in rows[2]}))
                )
            else:
                signature = repr(("node_id", node.canonical_narrator_id))
            has_reviewed_decision = bool(rows[1] or rows[2])
            claim_nodes.append((hadith_id, route_group_id, strip_norm, keys, has_reviewed_decision))
            bundle = (identity, rows)
            for t_idx, tier_keys in enumerate(expanded_keys_by_tier):
                for key in tier_keys:
                    bucket = tier_indices[t_idx][key]
                    if signature in bucket:
                        bucket[signature] = _merge_claim_bundles(bucket[signature], bundle)
                    else:
                        bucket[signature] = bundle
    return tier_indices, claim_nodes, rows_by_model_and_nid


def _bundle_has_authoritative_review(bundle: tuple | None) -> bool:
    """True strictly for human/external `ADMIN_REVIEWER` decisions or external review records."""
    if bundle is None:
        return False
    _, (_ms, decs, revs, _cs) = bundle
    if revs:
        return True
    return any(d.get("reviewer") == ADMIN_REVIEWER for d in decs)


def _resolve_bucket_winner(
    found: dict,
    cluster_root_of: dict[int, int],
    *,
    allow_cross_target_admin_override: bool = True,
) -> tuple | None:
    """Return a single unanimous claim bundle if all authoritative/positive claims agree, else None."""
    if not found:
        return None
    has_unclaimed_sentinel = "__unclaimed__" in found
    non_null_found = {k: v for k, v in found.items() if k != "__unclaimed__" and v is not None}
    if not non_null_found:
        return None
    # If a distinct branch/context in this bucket was explicitly unclaimed in the legacy DB
    # and we are NOT in a single-surviving-context node (`allow_cross_target_admin_override=False`),
    # refuse to leak another branch's claim onto the unclaimed branch!
    if has_unclaimed_sentinel and not allow_cross_target_admin_override:
        return None
    if len(non_null_found) == 1:
        return next(iter(non_null_found.values()))

    bundles = list(non_null_found.values())

    # 1. Check authoritative human/external admin decisions (`ADMIN_REVIEWER`) first:
    # `codex-admin-external-v1` overrides automated `codex-machine-v1` triage on the SAME node,
    # provided all `ADMIN_REVIEWER` decisions in the bucket agree on (decision_type, person_cluster).
    # Across multi-branch single-sided/unanchored buckets (`allow_cross_target_admin_override=False`),
    # `ADMIN_REVIEWER` on one branch must NEVER swallow a distinct positive/resolved target on another branch.
    admin_sigs: set[tuple[str | None, int | None]] = set()
    admin_bundles: list[tuple] = []
    admin_baseline_mention_roots: set[int] = set()
    non_positive_resolved_roots: set[int] = set()
    for b in bundles:
        _, (ms, decs, revs, _cs) = b
        b_admin = [d for d in decs if d.get("reviewer") == ADMIN_REVIEWER]
        b_has_pos = any(d.get("selected_person_id") is not None for d in decs)
        b_res_roots = {
            cluster_root_of.get(int(m["person_id"]), int(m["person_id"]))
            for m in ms
            if (m.get("rank") or 1) == 1 and m.get("status") == "resolved" and m.get("person_id")
        }
        if b_admin:
            admin_bundles.append(b)
            admin_baseline_mention_roots.update(b_res_roots)
            for d in b_admin:
                spid = d.get("selected_person_id")
                croot = cluster_root_of.get(int(spid), int(spid)) if spid else None
                admin_sigs.add((d.get("decision_type"), croot))
        elif not decs and not revs:
            non_positive_resolved_roots.update(b_res_roots)

    if admin_bundles:
        if len(admin_sigs) > 1:
            return None
        if not allow_cross_target_admin_override:
            admin_pos_roots = {cr for _dt, cr in admin_sigs if cr is not None}
            allowed_sibling_roots = admin_pos_roots | admin_baseline_mention_roots
            if non_positive_resolved_roots - allowed_sibling_roots:
                return None
            other_machine_pos_roots = {
                cluster_root_of.get(int(d["selected_person_id"]), int(d["selected_person_id"]))
                for b in bundles
                if b not in admin_bundles
                for d in b[1][1]
                if d.get("selected_person_id")
            }
            if admin_pos_roots:
                if other_machine_pos_roots - admin_pos_roots:
                    return None
            elif other_machine_pos_roots:
                return None
        merged = admin_bundles[0]
        for other in admin_bundles[1:]:
            merged = _merge_claim_bundles(merged, other)
        for b in bundles:
            if b not in admin_bundles:
                merged = _merge_claim_bundles(merged, b)
        return merged

    # 2. No `ADMIN_REVIEWER` decisions: check machine/other positive decisions + non-positive rank-1 mentions.
    pos_dec_roots: set[int] = set()
    pos_dec_bundles: list[tuple] = []
    any_decisions = False
    for b in bundles:
        _, (_ms, decs, _r, _c) = b
        if decs:
            any_decisions = True
        b_roots = {
            cluster_root_of.get(int(d["selected_person_id"]), int(d["selected_person_id"]))
            for d in decs
            if d.get("selected_person_id")
        }
        if b_roots:
            pos_dec_roots.update(b_roots)
            pos_dec_bundles.append(b)

    if pos_dec_roots:
        if len(pos_dec_roots | non_positive_resolved_roots) != 1:
            return None
        merged = pos_dec_bundles[0]
        for other in pos_dec_bundles[1:]:
            merged = _merge_claim_bundles(merged, other)
        for b in bundles:
            if b not in pos_dec_bundles:
                merged = _merge_claim_bundles(merged, b)
        return merged

    if any_decisions:
        res_m_roots = {
            cluster_root_of.get(int(m["person_id"]), int(m["person_id"]))
            for _, (ms, _d, _r, _c) in bundles
            for m in ms
            if (m.get("rank") or 1) == 1 and m.get("status") == "resolved" and m.get("person_id")
        }
        if len(res_m_roots) > 1:
            return None
        merged = bundles[0]
        for other in bundles[1:]:
            merged = _merge_claim_bundles(merged, other)
        return merged

    return None


def _attach_claims(db: Session, node: ChainNode, claims: tuple) -> None:
    identity, (mentions, decisions, reviews, candidates) = claims
    for name, value in identity.items():
        setattr(node, name, value)
    for row in mentions:
        db.add(MentionResolution(**{**row, "id": None, "chain_node_id": node.id}))
    for row in candidates:
        db.add(ChainNodeCandidate(**{**row, "id": None, "chain_node_id": node.id}))
    decision_ids: dict[int, int] = {}
    for row in decisions:
        decision = PersonResolutionDecision(**{**row, "id": None, "chain_node_id": node.id})
        db.add(decision)
        db.flush()
        decision_ids[row["id"]] = decision.id
    for row in reviews:
        db.add(
            PersonResolutionExternalReview(
                **{
                    **row,
                    "id": None,
                    "chain_node_id": node.id,
                    "decision_id": decision_ids.get(row["decision_id"]),
                }
            )
        )


def rebuild_chain_index_preserving_resolutions(
    db: Session,
    *,
    source_book_ids: tuple[str, ...] | list[str] | None = None,
    hadith_ids: list[int] | None = None,
    parser_version: str = "isnad_v2",
    allow_matn_opening_recovery: bool = False,
    only_changed: bool = False,
    commit: bool = True,
) -> ChainIndexStats:
    """Re-parse chains and carry identity claims across to the new nodes.

    A claim moves only when its key names one unambiguous identity, and never
    onto an unknown_person node. When `only_changed=True`, skips hadiths whose
    stored chain tokens and flags already match `tokenize_isnad(effective_isnad)`,
    and preserves `MashyakhaExpansion` rows by `(hadith_id, chain_number)`.
    """
    if hadith_ids is None:
        selected = tuple(source_book_ids or CANONICAL_FOUR_BOOK_SOURCE_IDS)
        hadith_ids = list(
            db.scalars(
                select(Hadith.id)
                .join(Book, Book.id == Hadith.book_id)
                .where(Book.source_book_id.in_(selected))
            )
        )
    from eshia_research.rijal.identity_links import same_person_clusters

    cluster_map = same_person_clusters(db)
    cluster_root_of = {pid: min(members) for pid, members in cluster_map.items()}
    stats = ChainIndexStats()
    db.flush()
    for start in range(0, len(hadith_ids), 500):
        raw_batch = list(hadith_ids[start : start + 500])
        eff_map = dict(_effective_isnads(
            db, Hadith.id.in_(raw_batch), allow_matn_opening_recovery=allow_matn_opening_recovery,
        ))
        chains = list(
            db.scalars(
                select(Chain)
                .options(selectinload(Chain.nodes))
                .where(Chain.hadith_id.in_(raw_batch))
                .order_by(Chain.hadith_id, Chain.chain_number)
            )
        )
        if only_changed:
            chains_by_hid: dict[int, list[Chain]] = defaultdict(list)
            for ch in chains:
                chains_by_hid[ch.hadith_id].append(ch)
            changed_hids: list[int] = []
            for hid in raw_batch:
                eff_isnad = eff_map.get(hid)
                old_chs = chains_by_hid.get(hid, [])
                if not eff_isnad:
                    if old_chs:
                        changed_hids.append(hid)
                    continue
                parsed_chs = tokenize_isnad(eff_isnad)
                old_sig = [
                    (
                        ch.raw_isnad,
                        ch.flags or "",
                        [
                            (nd.raw_token, nd.token_normalised, nd.transmission_phrase, nd.node_type, nd.relation_kind)
                            for nd in sorted(ch.nodes, key=lambda n: n.position)
                        ],
                    )
                    for ch in old_chs
                ]
                new_sig = [
                    (
                        eff_isnad,
                        ",".join(sorted(pc.flags)),
                        [
                            (t.raw, t.norm[:512], t.phrase, t.node_type, t.relation_kind)
                            for t in pc.tokens
                        ],
                    )
                    for pc in parsed_chs
                ]
                if old_sig != new_sig:
                    changed_hids.append(hid)
            batch = changed_hids
            if not batch:
                continue
            chains = [ch for ch in chains if ch.hadith_id in set(batch)]
        else:
            batch = raw_batch

        stats.changed_hadith_ids.extend(batch)
        old_chains_grouped: dict[int, list[Chain]] = defaultdict(list)
        for ch in chains:
            old_chains_grouped[ch.hadith_id].append(ch)
        parsed_routes_by_hid: dict[int, list[tuple[int, TokenizedChain]]] = {
            hid: tokenize_isnad_with_route_groups(eff_map[hid])
            for hid in batch
            if eff_map.get(hid)
        }
        hadith_raw_map: dict[int, str] = {
            int(h_id): (h_isn or "")
            for h_id, h_isn in db.execute(
                select(Hadith.id, Hadith.isnad_raw).where(Hadith.id.in_(batch))
            ).all()
        }
        segmented_old_chains: list[tuple[int, int, list[ChainNode]]] = []
        for hid_seg in batch:
            for r_grp_old, seg_nodes in _segment_old_chains_by_route(
                old_chains_grouped.get(hid_seg, []),
                parsed_routes_by_hid.get(hid_seg, []),
                hadith_raw_map.get(hid_seg),
            ):
                segmented_old_chains.append((hid_seg, r_grp_old, seg_nodes))

        tier_indices, claim_nodes, rows_by_model_and_nid = _snapshot_claims(
            db, segmented_old_chains, parsed_routes_by_hid
        )
        # Full occurrence equality is stronger than any pair of neighbours.
        # In particular, changing غيره from named to unknown removes an
        # anchor, and two Cartesian siblings can have contradictory reviews.
        exact_occurrences: dict[tuple[int, int, int], tuple | None] = {}
        for hid, legacy in old_chains_grouped.items():
            targets = parsed_routes_by_hid.get(hid, [])
            if (len(legacy) != len(targets) or len(legacy) < 2
                    or any(ch.raw_isnad != eff_map.get(hid) for ch in legacy)):
                continue
            old_lists = [sorted(ch.nodes, key=lambda n: n.position) for ch in legacy]
            has_reclassified_anchor = any(
                nd.node_type == NAMED and t.node_type in (UNKNOWN, PRONOUN)
                for nds, (_, parsed) in zip(old_lists, targets)
                for nd, t in zip(nds, parsed.tokens)
            )
            if not all(
                ("co_narrator_expanded" in parsed.flags or "convergence_expanded" in parsed.flags)
                and len(nds) == len(parsed.tokens)
                and all(
                    (
                        re.sub(r"\s+(?:معا|کلاهما)$", "", nd.token_normalised) == t.norm
                        or (
                            has_reclassified_anchor
                            and _exact_occurrence_stem(nd.token_normalised) == _exact_occurrence_stem(t.norm)
                        )
                    )
                    and (
                        nd.node_type == t.node_type
                        or (nd.node_type == NAMED and t.node_type in (UNKNOWN, PRONOUN))
                        or (has_reclassified_anchor and nd.node_type == NAMED and t.node_type == IMAM)
                    )
                    for nd, t in zip(nds, parsed.tokens)
                )
                for nds, (_, parsed) in zip(old_lists, targets)
            ):
                continue
            for num, nds in enumerate(old_lists, 1):
                for pos, nd in enumerate(nds):
                    if nd.node_type == UNKNOWN:
                        continue
                    identity = {k: getattr(nd, k) for k in _NODE_IDENTITY}
                    rows = [table.get(nd.id, []) for table in rows_by_model_and_nid]
                    exact_occurrences[hid, num, pos] = (
                        (identity, rows) if nd.canonical_narrator_id is not None or any(rows) else None
                    )

        # Snapshot MashyakhaExpansion proposals keyed by (hadith_id, chain_number)
        old_cid_to_key = {ch.id: (ch.hadith_id, ch.chain_number) for ch in chains}
        mash_by_chain_key: dict[tuple[int, int], list[dict]] = defaultdict(list)
        if old_cid_to_key:
            for mrow in db.scalars(
                select(MashyakhaExpansion).where(MashyakhaExpansion.chain_id.in_(list(old_cid_to_key.keys())))
            ):
                ckey = old_cid_to_key.get(mrow.chain_id)
                if ckey is not None:
                    mash_by_chain_key[ckey].append(
                        {
                            attr.key: getattr(mrow, attr.key)
                            for attr in inspect(MashyakhaExpansion).column_attrs
                            if attr.key not in ("id", "chain_id")
                        }
                    )

        # Snapshot every individual substantive reviewed claim per `(hadith_id, route_group_id)`
        # before deletion so no namesake, sibling route, or Cartesian branch can ever mask a loss.
        old_substantive_claims: set[tuple] = set()
        old_placeholder_tokens: list[tuple[int, int, str]] = []
        old_claim_node_keys: list[tuple[int, int, str, bool]] = []
        old_chains_by_hid_route: dict[tuple[int, int], list[list[ChainNode]]] = defaultdict(list)
        old_token_counts_by_hid_route: dict[tuple[int, int], Counter] = defaultdict(Counter)
        old_positions_by_hid_route_tok: dict[tuple[int, int, str], set[int]] = defaultdict(set)
        old_positive_roots_by_hid_route_tok: dict[tuple[int, int, str], set[int]] = defaultdict(set)
        old_unsuperseded_machine_roots_by_hid_route_tok: dict[tuple[int, int, str], set[int]] = defaultdict(set)
        old_admin_ctx_by_hid_route_tok: dict[tuple[int, int, str], set[tuple]] = defaultdict(set)
        old_sb_contexts_by_hid_route_tok: dict[tuple[int, int, str], set[tuple[str | None, str | None]]] = defaultdict(set)
        old_unknown_node_ids: list[int] = []
        for hid_c, rgrp_c, s_norm_c, _old_keys, has_reviewed in claim_nodes:
            old_claim_node_keys.append((hid_c, rgrp_c, s_norm_c, has_reviewed))

        # Pre-pass: record exact `(sub_pos, left_st, right_st)` contexts carrying an `ADMIN_REVIEWER`
        # decision so a machine decision on a DIFFERENT legacy position or co-narrator neighbor
        # (even if an approved split later deletes that second occurrence!) is NEVER treated as superseded!
        for hid_pre, rgrp_pre, seg_pre in segmented_old_chains:
            for sub_pos_pre, (nd_pre, pre_old_keys) in enumerate(
                _node_keys(hid_pre, seg_pre, rgrp_pre)
            ):
                if nd_pre.node_type == UNKNOWN or nd_pre.id is None:
                    continue
                ctok_pre = pre_old_keys[4][3]
                if not ctok_pre:
                    continue
                old_token_counts_by_hid_route[(hid_pre, rgrp_pre)][ctok_pre] += 1
                l_vars_pre = [v for v in _neighbor_conjunct_stems(pre_old_keys[1][4]) if v != pre_old_keys[1][4]] or [pre_old_keys[1][4]]
                r_vars_pre = [v for v in _neighbor_conjunct_stems(pre_old_keys[1][5]) if v != pre_old_keys[1][5]] or [pre_old_keys[1][5]]
                for l_vp in l_vars_pre:
                    for r_vp in r_vars_pre:
                        old_sb_contexts_by_hid_route_tok[(hid_pre, rgrp_pre, ctok_pre)].add((l_vp, r_vp))
                nd_decs_pre = rows_by_model_and_nid[1].get(int(nd_pre.id), [])
                if any(d.get("reviewer") == ADMIN_REVIEWER for d in nd_decs_pre):
                    for l_v in _neighbor_conjunct_stems(pre_old_keys[1][4]):
                        for r_v in _neighbor_conjunct_stems(pre_old_keys[1][5]):
                            old_admin_ctx_by_hid_route_tok[(hid_pre, rgrp_pre, ctok_pre)].add(
                                (int(sub_pos_pre), l_v, r_v)
                            )

        for hid_old, rgrp_old, seg_old in segmented_old_chains:
            old_chains_by_hid_route[(hid_old, rgrp_old)].append(seg_old)
            for sub_pos, (nd_old, old_keys_nd) in enumerate(
                _node_keys(hid_old, seg_old, rgrp_old)
            ):
                if nd_old.node_type == UNKNOWN:
                    if nd_old.id is not None:
                        old_unknown_node_ids.append(int(nd_old.id))
                    continue
                ctok_old = old_keys_nd[4][3]
                if not ctok_old:
                    continue
                old_positions_by_hid_route_tok[(hid_old, rgrp_old, ctok_old)].add(int(sub_pos))
                nd_decs = rows_by_model_and_nid[1].get(int(nd_old.id), []) if nd_old.id is not None else []
                nd_revs = rows_by_model_and_nid[2].get(int(nd_old.id), []) if nd_old.id is not None else []
                nd_has_admin = any(d.get("reviewer") == ADMIN_REVIEWER for d in nd_decs)
                nd_ctx_has_admin = nd_has_admin or any(
                    (int(sub_pos), l_v, r_v)
                    in old_admin_ctx_by_hid_route_tok[(hid_old, rgrp_old, ctok_old)]
                    for l_v in _neighbor_conjunct_stems(old_keys_nd[1][4])
                    for r_v in _neighbor_conjunct_stems(old_keys_nd[1][5])
                )
                has_subst_on_node = False
                has_any_dec_on_node = False
                for d_row in nd_decs:
                    has_any_dec_on_node = True
                    if (
                        d_row.get("reviewer") == ADMIN_REVIEWER
                        or d_row.get("selected_person_id") is not None
                        or d_row.get("decision_type") != "needs_external_review"
                    ):
                        has_subst_on_node = True
                        spid_old = d_row.get("selected_person_id")
                        croot_old = (
                            cluster_root_of.get(int(spid_old), int(spid_old))
                            if spid_old is not None
                            else None
                        )
                        if croot_old is not None:
                            old_positive_roots_by_hid_route_tok[(hid_old, rgrp_old, ctok_old)].add(
                                croot_old
                            )
                            if d_row.get("reviewer") != ADMIN_REVIEWER and not nd_ctx_has_admin:
                                old_unsuperseded_machine_roots_by_hid_route_tok[
                                    (hid_old, rgrp_old, ctok_old)
                                ].add(croot_old)
                        old_substantive_claims.add(
                            (
                                hid_old,
                                rgrp_old,
                                ctok_old,
                                "dec",
                                d_row.get("reviewer"),
                                d_row.get("decision_type"),
                                croot_old,
                            )
                        )
                for r_row in nd_revs:
                    has_subst_on_node = True
                    old_substantive_claims.add(
                        (
                            hid_old,
                            rgrp_old,
                            ctok_old,
                            "rev",
                            r_row.get("source_label"),
                            r_row.get("case_id"),
                        )
                    )
                if has_any_dec_on_node and not has_subst_on_node:
                    old_placeholder_tokens.append((hid_old, rgrp_old, ctok_old))

        # Explicitly account for retired claims on pre-existing `unknown_person` nodes
        # (never migrated onto gap tokens by design, but counted in `retired_unknown_node_decisions`).
        if old_unknown_node_ids:
            unk_subst: set[tuple] = set()
            for start_u in range(0, len(old_unknown_node_ids), 900):
                u_chunk = old_unknown_node_ids[start_u : start_u + 900]
                for d_u in db.scalars(
                    select(PersonResolutionDecision).where(
                        PersonResolutionDecision.chain_node_id.in_(u_chunk)
                    )
                ):
                    if (
                        d_u.reviewer == ADMIN_REVIEWER
                        or d_u.selected_person_id is not None
                        or d_u.decision_type != "needs_external_review"
                    ):
                        unk_subst.add(("dec", int(d_u.id)))
                for r_u in db.scalars(
                    select(PersonResolutionExternalReview).where(
                        PersonResolutionExternalReview.chain_node_id.in_(u_chunk)
                    )
                ):
                    unk_subst.add(("rev", int(r_u.id)))
            stats.retired_unknown_node_decisions += len(unk_subst)
            stats.retired_obsolete_token_decisions += len(unk_subst)
            stats.dropped_reviewed_decisions += len(unk_subst)

        # Detect `(hadith_id, route_group_id)` groups where multiple old chains were pure
        # phantom-terminal clones (`nodes[:-1]` identical, differing only in a trailing apparatus split).
        old_identical_prefix_tokens_by_hid_route: dict[tuple[int, int], set[str]] = {}
        for hr_key, old_ch_list in old_chains_by_hid_route.items():
            if len(old_ch_list) > 1 and all(len(oc) >= 2 for oc in old_ch_list):
                prefix_sigs = {
                    tuple((idx_p, _canon_claim_token(nd.token_normalised)) for idx_p, nd in enumerate(oc[:-1]))
                    for oc in old_ch_list
                }
                if len(prefix_sigs) == 1:
                    only_prefix = next(iter(prefix_sigs))
                    old_identical_prefix_tokens_by_hid_route[hr_key] = {
                        tok for _pos, tok in only_prefix if tok
                    }

        chain_ids = select(Chain.id).where(Chain.hadith_id.in_(batch))
        _delete_node_dependents(db, select(ChainNode.id).where(ChainNode.chain_id.in_(chain_ids)))
        _delete_chain_dependents(db, chain_ids)
        db.execute(delete(ChainNode).where(ChainNode.chain_id.in_(chain_ids)))
        db.execute(delete(Chain).where(Chain.hadith_id.in_(batch)))
        db.expire_all()  # bulk deletes leave stale identities behind

        attached_substantive_claims: set[tuple] = set()
        attached_tokens_by_hid_route: dict[tuple[int, int], set[str]] = defaultdict(set)
        attached_admin_roots_by_hid_route_tok: dict[tuple[int, int, str], set[int | None]] = defaultdict(set)
        attached_admin_node_counts_by_hid_route_tok: dict[tuple[int, int, str], int] = defaultdict(int)
        surviving_tokens_by_hid: dict[int, set[str]] = defaultdict(set)
        surviving_tokens_by_hid_route: dict[tuple[int, int], set[str]] = defaultdict(set)
        surviving_routes_by_hid_tok: dict[tuple[int, str], set[int]] = defaultdict(set)
        surviving_token_counts_by_hid_route: dict[tuple[int, int], Counter] = defaultdict(Counter)
        surviving_nodes_by_hid_route_tok: dict[tuple[int, int, str], list[int]] = defaultdict(list)
        surviving_chain_count_by_hid_route: dict[tuple[int, int], int] = defaultdict(int)
        surviving_single_ctx_by_hid_route_tok: dict[tuple[int, int, str], bool] = {}
        surviving_non_imam_count_by_hid: dict[int, int] = defaultdict(int)
        for hadith_id in sorted(batch):
            isnad_raw = eff_map.get(hadith_id)
            if not isnad_raw:
                continue
            raw_isnad_changed = any(
                (ch_o.raw_isnad or "").strip() != isnad_raw.strip()
                for ch_o in old_chains_grouped.get(hadith_id, ())
            )
            route_by_chain_id: dict[int, int] = {}
            nodes = _index_hadith(
                db, hadith_id, isnad_raw, parser_version, stats, route_by_chain_id
            )
            db.flush()
            by_chain: dict[int, list[ChainNode]] = defaultdict(list)
            for node in nodes:
                by_chain[node.chain_id].append(node)
                r_node = route_by_chain_id.get(int(node.chain_id), 0)
                if node.node_type != UNKNOWN:
                    ctok_surv = _canon_claim_token(node.token_normalised)
                    surviving_tokens_by_hid[hadith_id].add(ctok_surv)
                    surviving_tokens_by_hid_route[(hadith_id, r_node)].add(ctok_surv)
                    surviving_routes_by_hid_tok[(hadith_id, ctok_surv)].add(r_node)
                    surviving_token_counts_by_hid_route[(hadith_id, r_node)][ctok_surv] += 1
                    if node.id is not None:
                        surviving_nodes_by_hid_route_tok[(hadith_id, r_node, ctok_surv)].append(
                            int(node.id)
                        )
                    if node.node_type != IMAM:
                        surviving_non_imam_count_by_hid[hadith_id] += 1
            for cid_cnt in by_chain:
                r_cnt = route_by_chain_id.get(int(cid_cnt), 0)
                surviving_chain_count_by_hid_route[(hadith_id, r_cnt)] += 1

            surviving_sb_contexts_by_hid_route_tok: dict[
                tuple[int, int, str], set[tuple]
            ] = defaultdict(set)
            for cid_pre, pre_nodes in by_chain.items():
                r_grp = route_by_chain_id.get(int(cid_pre), 0)
                for p_idx, (pre_node, pre_keys) in enumerate(
                    _node_keys(hadith_id, pre_nodes, r_grp)
                ):
                    if pre_node.node_type == UNKNOWN:
                        continue
                    imm_l = (
                        (
                            pre_nodes[p_idx - 1].node_type,
                            _canon_claim_token(pre_nodes[p_idx - 1].token_normalised),
                        )
                        if p_idx > 0 and pre_nodes[p_idx - 1].node_type != IMAM
                        else None
                    )
                    imm_r = (
                        (
                            pre_nodes[p_idx + 1].node_type,
                            _canon_claim_token(pre_nodes[p_idx + 1].token_normalised),
                        )
                        if p_idx + 1 < len(pre_nodes) and pre_nodes[p_idx + 1].node_type != IMAM
                        else None
                    )
                    surviving_sb_contexts_by_hid_route_tok[
                        (hadith_id, r_grp, pre_keys[4][3])
                    ].add((imm_l, imm_r, pre_keys[1][4], pre_keys[1][5]))
            for hr_tok_k, ctx_set in surviving_sb_contexts_by_hid_route_tok.items():
                surviving_single_ctx_by_hid_route_tok[hr_tok_k] = len(ctx_set) == 1

            for c_idx, (new_cid, chain_nodes) in enumerate(by_chain.items(), start=1):
                r_cur = route_by_chain_id.get(int(new_cid), 0)
                for mdict in mash_by_chain_key.get((hadith_id, c_idx), ()):
                    db.add(MashyakhaExpansion(chain_id=new_cid, **mdict))
                chain_tok_counts = Counter(
                    _canon_claim_token(nd.token_normalised)
                    for nd in chain_nodes
                    if nd.node_type != UNKNOWN
                )
                for node, new_keys in _node_keys(hadith_id, chain_nodes, r_cur):
                    if node.node_type == UNKNOWN:
                        continue
                    ctok_new = new_keys[4][3]
                    is_family_pronoun = ctok_new in _FAMILY_PRONOUN_CANON_TOKENS
                    is_pronoun_like = (
                        is_family_pronoun
                        or node.node_type == PRONOUN
                        or ctok_new in _PRONOUN_CANON_TOKENS
                    )
                    old_positions_for_tok = old_positions_by_hid_route_tok.get(
                        (hadith_id, r_cur, ctok_new), set()
                    )
                    is_pos0_backref = (
                        is_pronoun_like
                        and not is_family_pronoun
                        and int(node.position) == 0
                        and old_positions_for_tok <= {0}
                    )
                    left_st = new_keys[2][4]
                    right_st = new_keys[3][4]
                    has_named_anchor = left_st is not None or right_st is not None
                    old_lr_pairs = old_sb_contexts_by_hid_route_tok.get(
                        (hadith_id, r_cur, ctok_new), set()
                    )
                    had_distinct_context_reduction = (
                        len(old_positions_for_tok) > 1
                        or (
                            raw_isnad_changed
                            and len(old_lr_pairs) > 1
                            and surviving_token_counts_by_hid_route[(hadith_id, r_cur)][ctok_new]
                            < old_token_counts_by_hid_route[(hadith_id, r_cur)][ctok_new]
                        )
                    )
                    no_deleted_old_context = not had_distinct_context_reduction
                    single_route_context = (
                        len(surviving_sb_contexts_by_hid_route_tok[(hadith_id, r_cur, ctok_new)]) == 1
                        and not had_distinct_context_reduction
                    )
                    tok_unique_to_this_route = (
                        len(surviving_routes_by_hid_tok[(hadith_id, ctok_new)]) == 1
                    )
                    # Unanchored fallback (`L0`/`R0`/`T` and `(None, None)`) is strictly blocked
                    # whenever `ctok_new` appears in >1 independent route of the hadith!
                    can_use_unanchored = (
                        (not is_pronoun_like or is_pos0_backref)
                        and chain_tok_counts[ctok_new] == 1
                        and (
                            (single_route_context and tok_unique_to_this_route)
                            or is_pos0_backref
                        )
                        and len(old_positions_for_tok) <= 1
                    )
                    can_use_unanchored_tier01 = (
                        chain_tok_counts[ctok_new] == 1
                        and (
                            (single_route_context and tok_unique_to_this_route)
                            or is_pos0_backref
                        )
                        and len(old_positions_for_tok) <= 1
                    )
                    winner_bundle = None
                    matched_t_idx = -1
                    matched_exact_unclaimed = False

                    # Tiers 0 (`eb`) and 1 (`sb`): route-scoped two-sided neighbor match.
                    found_0 = (
                        tier_indices[0].get(new_keys[0])
                        if (has_named_anchor or can_use_unanchored_tier01)
                        else None
                    )
                    if found_0:
                        if set(found_0.keys()) == {"__unclaimed__"} and not single_route_context:
                            matched_exact_unclaimed = True
                        else:
                            winner_bundle = _resolve_bucket_winner(
                                found_0,
                                cluster_root_of,
                                allow_cross_target_admin_override=single_route_context,
                            )
                            if winner_bundle is not None:
                                matched_t_idx = 0
                    if winner_bundle is None and not matched_exact_unclaimed:
                        found_1 = (
                            tier_indices[1].get(new_keys[1])
                            if (has_named_anchor or can_use_unanchored_tier01)
                            else None
                        )
                        if found_1:
                            if set(found_1.keys()) == {"__unclaimed__"} and not single_route_context:
                                matched_exact_unclaimed = True
                            else:
                                winner_bundle = _resolve_bucket_winner(
                                    found_1,
                                    cluster_root_of,
                                    allow_cross_target_admin_override=single_route_context,
                                )
                                if winner_bundle is not None:
                                    matched_t_idx = 1
                    if (
                        winner_bundle is None
                        and not matched_exact_unclaimed
                        and chain_tok_counts[ctok_new] == 1
                    ):
                        # Tiers 2 (`L`) and 3 (`R`): route-scoped symmetric single-sided lookup
                        # (disabled when `ctok_new` repeats within the same chain or matched exact unclaimed).
                        found_L_lex = (
                            tier_indices[2].get(new_keys[2])
                            if left_st is not None
                            else None
                        )
                        found_R_lex = (
                            tier_indices[3].get(new_keys[3])
                            if (right_st is not None and not is_family_pronoun)
                            else None
                        )
                        if found_L_lex or found_R_lex:
                            win_L = (
                                _resolve_bucket_winner(
                                    found_L_lex,
                                    cluster_root_of,
                                    allow_cross_target_admin_override=single_route_context,
                                )
                                if found_L_lex
                                else None
                            )
                            win_R = (
                                _resolve_bucket_winner(
                                    found_R_lex,
                                    cluster_root_of,
                                    allow_cross_target_admin_override=single_route_context,
                                )
                                if found_R_lex
                                else None
                            )
                            if win_L is not None and win_R is not None:
                                winner_bundle = _resolve_bucket_winner(
                                    {"L": win_L, "R": win_R},
                                    cluster_root_of,
                                    allow_cross_target_admin_override=single_route_context,
                                )
                                if winner_bundle is not None:
                                    matched_t_idx = 2
                            elif win_L is not None:
                                winner_bundle = win_L
                                matched_t_idx = 2
                            elif win_R is not None:
                                winner_bundle = win_R
                                matched_t_idx = 3
                        if winner_bundle is None and not (found_L_lex or found_R_lex):
                            if can_use_unanchored:
                                found_L0 = (
                                    tier_indices[2].get(new_keys[2])
                                    if left_st is None
                                    else None
                                )
                                found_R0 = (
                                    tier_indices[3].get(new_keys[3])
                                    if (right_st is None and not is_pos0_backref)
                                    else None
                                )
                                if found_L0 or found_R0:
                                    w_l0 = (
                                        _resolve_bucket_winner(
                                            found_L0,
                                            cluster_root_of,
                                            allow_cross_target_admin_override=single_route_context,
                                        )
                                        if found_L0
                                        else None
                                    )
                                    w_r0 = (
                                        _resolve_bucket_winner(
                                            found_R0,
                                            cluster_root_of,
                                            allow_cross_target_admin_override=single_route_context,
                                        )
                                        if found_R0
                                        else None
                                    )
                                    if w_l0 is not None and w_r0 is not None:
                                        winner_bundle = _resolve_bucket_winner(
                                            {"L0": w_l0, "R0": w_r0},
                                            cluster_root_of,
                                            allow_cross_target_admin_override=single_route_context,
                                        )
                                        if winner_bundle is not None:
                                            matched_t_idx = 2
                                    elif w_l0 is not None:
                                        winner_bundle = w_l0
                                        matched_t_idx = 2
                                    elif w_r0 is not None:
                                        winner_bundle = w_r0
                                        matched_t_idx = 3
                                if (
                                    winner_bundle is None
                                    and not (found_L0 or found_R0)
                                    and not is_pronoun_like
                                ):
                                    found_4 = tier_indices[4].get(new_keys[4])
                                    if found_4:
                                        winner_bundle = _resolve_bucket_winner(
                                            found_4,
                                            cluster_root_of,
                                            allow_cross_target_admin_override=single_route_context,
                                        )
                                        if winner_bundle is not None:
                                            matched_t_idx = 4

                    # 1. Decision upgrade across co-Imam / phantom-tail siblings WITHIN THE SAME ROUTE ONLY:
                    if (
                        winner_bundle is not None
                        and matched_t_idx >= 0
                        and (not is_pronoun_like or is_pos0_backref)
                        and chain_tok_counts[ctok_new] == 1
                        and single_route_context
                    ):
                        for broader_idx in range(matched_t_idx + 1, 4):
                            if broader_idx == 2 and new_keys[2][4] is None and not is_pos0_backref:
                                continue
                            if broader_idx == 3 and (new_keys[3][4] is None or is_pos0_backref):
                                continue
                            b_found = tier_indices[broader_idx].get(new_keys[broader_idx])
                            if b_found and any(
                                _bundle_has_authoritative_review(b_val) for b_val in b_found.values()
                            ):
                                combined_pool = {**b_found, "__narrow__": winner_bundle}
                                upgraded = _resolve_bucket_winner(
                                    combined_pool,
                                    cluster_root_of,
                                    allow_cross_target_admin_override=single_route_context,
                                )
                                if upgraded is not None:
                                    winner_bundle = upgraded

                    # 2. Route-scoped external-review `case_id` provenance union (ZERO cross-route or deleted-branch leakage):
                    # Because all `new_keys[broader_idx]` carry `r_cur` and `no_deleted_old_context` holds,
                    # `case_id` union NEVER crosses routes and NEVER absorbs a review from a deleted branch/position!
                    if (
                        winner_bundle is not None
                        and matched_t_idx >= 0
                        and not is_family_pronoun
                        and chain_tok_counts[ctok_new] == 1
                        and no_deleted_old_context
                    ):
                        w_id, (w_m, w_d, w_r, w_c) = winner_bundle
                        w_admin = [d for d in w_d if d.get("reviewer") == ADMIN_REVIEWER]
                        if len(w_admin) == 1:
                            w_sp = w_admin[0].get("selected_person_id")
                            w_sig = (
                                w_admin[0].get("decision_type"),
                                cluster_root_of.get(int(w_sp), int(w_sp)) if w_sp is not None else None,
                            )
                            w_admin_id = w_admin[0]["id"]
                            seen_rk = {(r.get("source_label"), r.get("case_id")) for r in w_r}
                            extra_r: list[dict] = []
                            for broader_idx in range(matched_t_idx + 1, len(new_keys)):
                                b_found = tier_indices[broader_idx].get(new_keys[broader_idx]) or {}
                                for b_val in b_found.values():
                                    if b_val is None:
                                        continue
                                    _, (_bm, bd, br, _bc) = b_val
                                    b_admin = [d for d in bd if d.get("reviewer") == ADMIN_REVIEWER]
                                    if not b_admin or not br:
                                        continue
                                    b_sigs = {
                                        (
                                            d.get("decision_type"),
                                            cluster_root_of.get(int(d["selected_person_id"]), int(d["selected_person_id"]))
                                            if d.get("selected_person_id") is not None
                                            else None,
                                        )
                                        for d in b_admin
                                    }
                                    if b_sigs == {w_sig}:
                                        for r_row in br:
                                            rk = (r_row.get("source_label"), r_row.get("case_id"))
                                            if rk not in seen_rk:
                                                seen_rk.add(rk)
                                                extra_r.append({**r_row, "decision_id": w_admin_id})
                            if extra_r:
                                winner_bundle = (w_id, [w_m, w_d, list(w_r) + extra_r, w_c])
                    winner_bundle = exact_occurrences.get(
                        (hadith_id, c_idx, node.position), winner_bundle
                    )
                    if winner_bundle is not None:
                        _attach_claims(db, node, winner_bundle)
                        attached_tokens_by_hid_route[(hadith_id, r_cur)].add(ctok_new)
                        stats.preserved_nodes += 1
                        _, (_wm, wd, wr, _wc) = winner_bundle
                        node_has_admin = False
                        for d_row in wd:
                            spid_new = d_row.get("selected_person_id")
                            croot_new = (
                                cluster_root_of.get(int(spid_new), int(spid_new))
                                if spid_new is not None
                                else None
                            )
                            if d_row.get("reviewer") == ADMIN_REVIEWER:
                                attached_admin_roots_by_hid_route_tok[
                                    (hadith_id, r_cur, ctok_new)
                                ].add(croot_new)
                                node_has_admin = True
                            if (
                                d_row.get("reviewer") == ADMIN_REVIEWER
                                or d_row.get("selected_person_id") is not None
                                or d_row.get("decision_type") != "needs_external_review"
                            ):
                                attached_substantive_claims.add(
                                    (
                                        hadith_id,
                                        r_cur,
                                        ctok_new,
                                        "dec",
                                        d_row.get("reviewer"),
                                        d_row.get("decision_type"),
                                        croot_new,
                                    )
                                )
                        if node_has_admin:
                            attached_admin_node_counts_by_hid_route_tok[
                                (hadith_id, r_cur, ctok_new)
                            ] += 1
                        for r_row in wr:
                            attached_substantive_claims.add(
                                (
                                    hadith_id,
                                    r_cur,
                                    ctok_new,
                                    "rev",
                                    r_row.get("source_label"),
                                    r_row.get("case_id"),
                                )
                            )

        for hid_c, rgrp_c, s_norm_c, _has_rev in old_claim_node_keys:
            if s_norm_c not in attached_tokens_by_hid_route.get((hid_c, rgrp_c), set()):
                stats.dropped_claim_nodes += 1

        quarantined_node_id_set: set[int] = set()
        missing_substantive = old_substantive_claims - attached_substantive_claims
        for miss in missing_substantive:
            hid_m, r_m, tok_m = miss[0], miss[1], miss[2]
            # Machine triage row superseded on every surviving occurrence of `(hid_m, r_m, tok_m)`
            # WITHIN THE EXACT SAME ROUTE `r_m` ONLY when `croot_old` was not an unsuperseded
            # standalone positive identity on that route (or matches the attached admin cluster).
            croot_miss = miss[6] if miss[3] == "dec" else None
            if (
                miss[3] == "dec"
                and miss[4] != ADMIN_REVIEWER
                and surviving_token_counts_by_hid_route[(hid_m, r_m)].get(tok_m, 0) > 0
                and attached_admin_node_counts_by_hid_route_tok.get((hid_m, r_m, tok_m), 0)
                == surviving_token_counts_by_hid_route[(hid_m, r_m)].get(tok_m, 0)
                and (
                    croot_miss is None
                    or croot_miss in attached_admin_roots_by_hid_route_tok.get((hid_m, r_m, tok_m), set())
                    or croot_miss
                    not in old_unsuperseded_machine_roots_by_hid_route_tok.get((hid_m, r_m, tok_m), set())
                )
            ):
                continue
            stats.dropped_reviewed_decisions += 1
            eff_isn_norm = normalise_arabic_persian(eff_map.get(hid_m) or "")
            collapsed_chain_still_printed = bool(
                tok_m
                and len(tok_m) >= 3
                and surviving_non_imam_count_by_hid.get(hid_m, 0) == 0
                and tok_m in eff_isn_norm
            )
            if tok_m and tok_m in surviving_tokens_by_hid_route.get((hid_m, r_m), set()):
                is_phantom_clone_self_contradiction = (
                    surviving_chain_count_by_hid_route.get((hid_m, r_m), 0) == 1
                    and surviving_token_counts_by_hid_route[(hid_m, r_m)].get(tok_m, 0) == 1
                    and tok_m in old_identical_prefix_tokens_by_hid_route.get((hid_m, r_m), set())
                    and tok_m not in attached_tokens_by_hid_route.get((hid_m, r_m), set())
                    and len(old_positive_roots_by_hid_route_tok.get((hid_m, r_m, tok_m), set())) <= 1
                )
                if is_phantom_clone_self_contradiction:
                    stats.quarantined_conflicting_decisions += 1
                    for q_nid in surviving_nodes_by_hid_route_tok.get((hid_m, r_m, tok_m), ()):
                        quarantined_node_id_set.add(q_nid)
                else:
                    stats.dropped_surviving_token_decisions += 1
            elif tok_m and tok_m in surviving_tokens_by_hid.get(hid_m, set()):
                # Surviving token exists on another route of `hid_m`, meaning this route lost its claim!
                stats.dropped_surviving_token_decisions += 1
            elif collapsed_chain_still_printed:
                stats.dropped_surviving_token_decisions += 1
            else:
                stats.retired_obsolete_token_decisions += 1
        stats.quarantined_node_ids.extend(sorted(quarantined_node_id_set))
        for hid_p, r_p, tok_p in old_placeholder_tokens:
            if tok_p not in surviving_tokens_by_hid_route.get((hid_p, r_p), set()):
                stats.dropped_reviewed_decisions += 1
                stats.retired_obsolete_token_decisions += 1
            elif tok_p not in attached_tokens_by_hid_route.get((hid_p, r_p), set()):
                # Unreviewed machine `needs_external_review` (selected_person_id=None, 0 external reviews)
                # is a triage placeholder, not an adjudicated decision; record under retired_obsolete.
                stats.dropped_reviewed_decisions += 1
                stats.retired_obsolete_token_decisions += 1
        db.flush()

    if commit:
        db.commit()
    return stats
