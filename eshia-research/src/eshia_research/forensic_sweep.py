"""100% deterministic full-corpus forensic sweep engine over Four Books + Stage 2.

Operates strictly read-only against SQLite (`eshia_research.db` or in-memory
test databases), processing 100% of matching reports with zero LLM sampling
caps and zero theological priors:

1. Exhaustive FTS5 retrieval across Four Books (`hadiths`) and isolated Stage 2
   (`staged_reports`), excluding `71860` Bihar and all `QUARANTINE` works by
   default while separately logging their parallel counts.
2. Normalised Arabic 5-gram shingle matn clustering & `high_textual_coupling`
   documentary-dependence detection.
3. Explicit 4-part split gap taxonomy (`textual_irsal_gaps`,
   `defined_collective_rosters`, `ambiguous_homonyms` + `raw_surface_bottlenecks`,
   `mashyakha_or_inherited_openings`).
4. Three reversible sensitivity modes (`conservative`, `most_probable`,
   `max_dependence`) with exact/tight vertex-disjoint independent path counts
   (capacity 1 per internal person and per coupled documentary family).
5. Chronological stratification (`<=300 AH`, `301-350 AH`, `351-400 AH`,
   `401-460 AH`, `>460 AH`), isolating `modern_mustadrak` / `editorial_supplement`
   / `author_commentary` from early counts.
6. 100% programmatic Rijāl matrix join across Najāshī (`14028`), Kashshī
   (`10241`), Ṭūsī (`12146`/`14010`), disputed Ibn al-Ghaḍāʾirī (`27444`),
   Khulāṣa (`14022`), and Muʿjam (`14036`) without collapsing conflicting
   records into a single boolean, plus deterministic 4-bucket chain survival
   classification (`unbroken_individually_attested`, `conditional_only`,
   `broken_by_rijal`, `broken_by_gap`).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import datetime as dt
import json
from pathlib import Path
import re
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from eshia_research.corpus import (
    BIHAR_DAR_IHYA_SOURCE_BOOK_ID,
    CANONICAL_FOUR_BOOK_SOURCE_IDS,
    STAGE2_CHAINED_SOURCE_BOOK_IDS,
)
from eshia_research.fts import (
    FTS_HADITHS_TABLE,
    FTS_PAGES_TABLE,
    FTS_STAGED_REPORTS_TABLE,
    fts_table_exists,
    search_hadiths_fts,
    search_pages_fts,
    search_staged_reports_fts,
)
from eshia_research.mcp.audit import (
    _cached_same_person_clusters,
    _extract_distinct_rijal_signals,
    _extract_verbatim_window,
    _get_manifest_index,
    _page_entry_priority_score,
    quarantined_source_book_ids,
)
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    CollectiveRoster,
    Hadith,
    MashyakhaExpansion,
    MentionResolution,
    Page,
    Person,
    PersonEntryLink,
    RijalEntry,
    RijalStatement,
    StagedChain,
    StagedChainNode,
    StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian, strip_diacritics
from eshia_research.rijal.effective_resolution import (
    ADMIN_REVIEWER,
    apply_admin_decision,
    load_admin_decisions,
)
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION
from eshia_research.stage2_extract import COMPILER_DEATH_AH

_REJECTED_HADITH_STATUS = "rejected_non_hadith_fragment"
_PRIMARY_LAYERS = frozenset({"primary_text", "embedded_letter"})
_EARLY_RIJAL_IDS = ("14028", "10241", "12146", "14010")
_ALL_MATRIX_RIJAL_IDS = ("14028", "10241", "12146", "14010", "27444", "14022")
_RIJAL_LABELS = {
    "14028": "Najashi (14028, uncorrected)",
    "10241": "Kashshi (10241)",
    "12146": "Rijal al-Tusi (12146)",
    "14010": "Fihrist al-Tusi (14010)",
    "27444": "Ibn al-Ghada'iri (27444, disputed_attribution)",
    "14022": "Khulasa (14022)",
    "14036": "Mu'jam (14036)",
}

# Built-in comprehensive Arabic query presets (precise multi-word phrases to
# avoid unrelated homographs such as ghība/backbiting, night-prayer qā'im, or
# cosmological Lawḥ wa-l-Qalam while maintaining 100% recall of the target corpus)
SWEEP_PRESETS: dict[str, list[str]] = {
    "twelve_imams_ghayba": [
        "اثنا عشر اماما",
        "اثنا عشر اميرا",
        "اثنا عشر خليفة",
        "اثنا عشر مهديا",
        "اثنا عشر محدثا",
        "اثنا عشر من اهل بيتي",
        "اثني عشر اماما",
        "اثني عشر نقيبا",
        "اثنا عشر نقيبا",
        "احد عشر من ولده",
        "احد عشر من صلبي",
        "احد عشر مهديا",
        "تسعة ائمة بعد الحسين",
        "تسعة من ولد الحسين",
        "لوح فاطمة",
        "اللوح الذي",
        "الخلف الصالح",
        "صاحب هذا الامر لا يسميه",
        "لا يسميه باسمه",
        "غيبة القائم",
        "غيبة صاحب",
        "له غيبتان",
        "الغيبة الطويلة",
        "الغيبة التامة",
        "خروج القائم",
        "اذا خرج القائم",
        "مولد القائم",
        "صاحب الزمان",
        "السفراء",
        "عثمان بن سعيد العمري",
        "محمد بن عثمان العمري",
        "ابو عمرو العمري",
        "قبل الحيرة",
        "ولد لابي محمد",
        "اراني ابو محمد ابنه",
        "سمي رسول الله",
    ],
}

# Normalised filler words stripped before matn shingling
_HONORIFIC_STRIP_RE = re.compile(
    normalise_arabic_persian(
        r"(?:صلى الله عليه واله وسلم|صلى الله عليه واله|صلى الله عليه وسلم|"
        r"عليه السلام|عليها السلام|عليهما السلام|عليهم السلام|صلوات الله عليه|"
        r"رضي الله عنه|رحمه الله|عز وجل|تبارك وتعالى|سبحانه وتعالى|جل جلاله)"
    )
)
_NON_WORD_RE = re.compile(r"[^\u0600-\u06ff\s]+")
_TEXTUAL_GAP_KINDS = frozenset(
    {
        "irsal_raf",
        "anonymous_rajul",
        "unnamed_intermediary",
        "compressed_muanan",
        "pronoun_unresolved",
    }
)

# Rijāl signal patterns (explicitly distinguishing transmission reliability,
# criticism, and doctrinal/sectarian labels without collapsing them)
_TAWTHIQ_RE = re.compile(
    normalise_arabic_persian(
        r"(?:ثقة|ثبت|اوثق الناس|معتمد|صادق اللهجة|صادق فيما يرويه|صادق|صدوق|صحيح الحديث|لا باس به|عين من عيون|عين\b|جليل القدر ثقة)"
    )
)
_TADIF_RE = re.compile(
    normalise_arabic_persian(
        r"(?:ضعيف|يضعفه|كذاب|وضاع|يضع الحديث|متروك الحديث|متروك|فاسد الرواية|فاسد المذهب والرواية|مضطرب|مختلط|لا يعتمد|منكر الحديث|معدن التخليط|ردي الحديث|غال كذاب|ضعفوه)"
    )
)
_DOCTRINAL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ghuluw", re.compile(normalise_arabic_persian(r"(?:غلو|غال|غالي|غلاة|الغلاة|يرمى بالغلو|ارتفاع)"))),
    ("khattabi", re.compile(normalise_arabic_persian(r"(?:خطابي|الخطابية)"))),
    ("waqifi", re.compile(normalise_arabic_persian(r"(?:واقفي|الواقفة|وقف)"))),
    ("fathi", re.compile(normalise_arabic_persian(r"(?:فطحي|الفطحية)"))),
    ("zaydi_jarudi_batri", re.compile(normalise_arabic_persian(r"(?:زيدي|الجارودية|بتري|البتري)"))),
    ("nawusi_mukhammis", re.compile(normalise_arabic_persian(r"(?:ناووسي|مخمس|مفوض|تخليط)"))),
)


@dataclass
class SweepNode:
    position: int
    surface_form: str
    surface_norm: str
    node_type: str  # named_narrator | imam | collective_phrase | unknown_person | pronoun_relation | gap
    is_gap: bool
    gap_kind: str | None
    resolved_person_id: int | None
    cluster_root_id: int | None
    resolution_status: str  # resolved | ambiguous | unresolved | gap
    candidate_cluster_ids: list[int] = field(default_factory=list)
    is_masum: bool = False
    is_defined_collective: bool = False
    collective_key: str | None = None
    prior_inferred_person_id: int | None = None
    prior_rule: str | None = None


@dataclass
class SweepChain:
    chain_uid: str
    report_uid: str
    source_book_id: str
    compiler_death_ah: int | None
    isnad_raw: str
    opening_type: str
    has_mashyakha_proposal: bool
    has_explicit_gap: bool
    gap_markers: list[str]
    nodes: list[SweepNode]
    family_id: int = -1
    classification: str = ""
    classification_reasons: list[str] = field(default_factory=list)


@dataclass
class SweepReport:
    report_uid: str  # e.g. "alkafi-1385" or "staged:15220:1:62:5"
    origin: str  # "four_books" | "stage2"
    source_book_id: str
    book_title_ar: str
    compiler_death_ah: int | None
    volume: int | None
    page_start: int | None
    report_number: str | None
    layer: str
    isnad_raw: str | None
    matn_raw: str
    matn_norm: str
    source_url: str
    matched_queries: list[str] = field(default_factory=list)
    chains: list[SweepChain] = field(default_factory=list)
    family_id: int = -1
    words: list[str] = field(default_factory=list)
    shingles5: frozenset[tuple[str, ...]] = field(default_factory=frozenset)
    shingles3: frozenset[tuple[str, ...]] = field(default_factory=frozenset)


def _stratum_bucket(death_ah: int | None) -> str:
    if death_ah is None:
        return "unknown"
    if death_ah <= 300:
        return "<=300 AH"
    if death_ah <= 350:
        return "301-350 AH"
    if death_ah <= 400:
        return "351-400 AH"
    if death_ah <= 460:
        return "401-460 AH"
    return ">460 AH"


def _normalise_matn_words(matn_norm: str) -> list[str]:
    text = _HONORIFIC_STRIP_RE.sub(" ", matn_norm or "")
    text = _NON_WORD_RE.sub(" ", text)
    words = [w for w in text.split() if len(w) >= 2]
    return words


def _make_shingles(words: list[str], k: int) -> frozenset[tuple[str, ...]]:
    if len(words) < k:
        return frozenset()
    return frozenset(tuple(words[i : i + k]) for i in range(len(words) - k + 1))


def _load_compiler_priors(db: Session, clusters: dict[int, set[int]]) -> dict[tuple[str, str], tuple[int, str]]:
    """Build explicit, reversible compiler-contextual priors for `most_probable` mode.

    Never mutates conservative mode; always explicitly tagged as `prior_inferred`.
    """
    priors: dict[tuple[str, str], tuple[int, str]] = {}
    targets: list[tuple[str, str, str, str]] = [
        # (source_book_id, bare_opening_token, canonical_search, rule_name)
        ("11005", "علي بن محمد", "علي بن محمد بن إبراهيم", "kulayni_opening_ali_b_muhammad_allan"),
        ("11005", "محمد بن يحيى", "محمد بن يحيى أبو جعفر العطار", "kulayni_opening_muhammad_b_yahya_attar"),
        ("11005", "أحمد بن إدريس", "أحمد بن إدريس", "kulayni_opening_ahmad_b_idris"),
        ("11005", "الحسين بن محمد", "الحسين بن محمد بن عامر", "kulayni_opening_husayn_b_muhammad_ashari"),
    ]
    for sbid, bare_tok, canon_like, rule in targets:
        p = db.scalar(
            select(Person)
            .where(Person.canonical_name_norm.like(f"%{normalise_arabic_persian(canon_like)}%"))
            .order_by(Person.id)
            .limit(1)
        )
        if p is not None:
            root = min(clusters.get(p.id, {p.id}))
            priors[(sbid, normalise_arabic_persian(bare_tok))] = (root, rule)
    return priors


def _load_defined_rosters(db: Session) -> set[str]:
    """Return normalised keys for documented `CollectiveRoster` definitions."""
    keys: set[str] = set()
    for row in db.execute(select(CollectiveRoster.keyed_by_norm)):
        if row[0]:
            keys.add(str(row[0]))
    # Canonical Kulayni opening collective phrase
    keys.add(normalise_arabic_persian("عدة من أصحابنا"))
    return keys


def _cluster_matns(reports: list[SweepReport]) -> list[dict[str, Any]]:
    """Cluster reports into narrative families via 5-gram shingle similarity.

    Rules:
    - >= 12 words: 5-gram Jaccard >= 0.75 OR |A ∩ B| / min(|A|, |B|) >= 0.90
    - < 12 words: exact normalised core or 3-gram Jaccard >= 0.80 AND compatible
      Imam endpoint or overlapping non-Ma'sum narrator.
    Also detects `high_textual_coupling` whenever >= 2 chains in a family have
    distinct upper transmitters yet near-identical long matn (>= 20 words).
    """
    n = len(reports)
    if n == 0:
        return []

    for r in reports:
        r.words = _normalise_matn_words(r.matn_norm)
        r.shingles5 = _make_shingles(r.words, 5)
        r.shingles3 = _make_shingles(r.words, 3)

    # Inverted index on 5-grams for fast candidate pair generation
    inv5: dict[tuple[str, ...], list[int]] = defaultdict(list)
    inv3_short: dict[tuple[str, ...], list[int]] = defaultdict(list)
    for idx, r in enumerate(reports):
        if len(r.words) >= 12:
            for sh in r.shingles5:
                inv5[sh].append(idx)
        else:
            for sh in r.shingles3:
                inv3_short[sh].append(idx)

    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    # Long-matn pairs (>= 12 words)
    max_df = min(120, max(35, int(n * 0.15)))
    pair_shared: Counter[tuple[int, int]] = Counter()
    for sh, idxs in inv5.items():
        if len(idxs) < 2 or len(idxs) > max_df:
            continue
        for i in range(len(idxs)):
            a = idxs[i]
            for j in range(i + 1, len(idxs)):
                b = idxs[j]
                pair_shared[(a, b) if a < b else (b, a)] += 1

    coupled_pairs: set[tuple[int, int]] = set()
    for (a, b), inter in pair_shared.items():
        sa, sb = len(reports[a].shingles5), len(reports[b].shingles5)
        if sa == 0 or sb == 0:
            continue
        jaccard = inter / (sa + sb - inter)
        containment = inter / min(sa, sb)
        if jaccard >= 0.75 or containment >= 0.90:
            union(a, b)
            if len(reports[a].words) >= 20 and len(reports[b].words) >= 20:
                coupled_pairs.add((a, b))

    # Short-matn pairs (< 12 words): require compatible Imam endpoint or shared narrator
    def _report_endpoints_and_narrators(r: SweepReport) -> tuple[set[int], set[int]]:
        imams: set[int] = set()
        narrs: set[int] = set()
        for ch in r.chains:
            for nd in ch.nodes:
                if nd.cluster_root_id is not None:
                    if nd.is_masum:
                        imams.add(nd.cluster_root_id)
                    else:
                        narrs.add(nd.cluster_root_id)
        return imams, narrs

    short_shared: Counter[tuple[int, int]] = Counter()
    for sh, idxs in inv3_short.items():
        if len(idxs) < 2 or len(idxs) > max_df:
            continue
        for i in range(len(idxs)):
            a = idxs[i]
            for j in range(i + 1, len(idxs)):
                b = idxs[j]
                short_shared[(a, b) if a < b else (b, a)] += 1

    short_meta = {
        idx: _report_endpoints_and_narrators(r)
        for idx, r in enumerate(reports)
        if len(r.words) < 12
    }
    for (a, b), inter in short_shared.items():
        sa, sb = len(reports[a].shingles3), len(reports[b].shingles3)
        if sa == 0 or sb == 0:
            continue
        jacc3 = inter / (sa + sb - inter)
        exact_core = reports[a].words == reports[b].words and len(reports[a].words) >= 4
        if not (exact_core or jacc3 >= 0.80):
            continue
        im_a, nr_a = short_meta[a]
        im_b, nr_b = short_meta[b]
        if (im_a and im_b and (im_a & im_b)) or (nr_a and nr_b and (nr_a & nr_b)):
            union(a, b)

    # Group into families
    groups: dict[int, list[int]] = defaultdict(list)
    for idx in range(n):
        groups[find(idx)].append(idx)

    families: list[dict[str, Any]] = []
    sorted_groups = sorted(groups.values(), key=lambda g: (-len(g), g[0]))
    for fam_id, member_idxs in enumerate(sorted_groups):
        member_set = set(member_idxs)
        for idx in member_idxs:
            reports[idx].family_id = fam_id
            for ch in reports[idx].chains:
                ch.family_id = fam_id

        # Check high_textual_coupling: >= 2 chains with distinct upper transmitters
        # sharing a long coupled matn pair
        upper_sigs: set[tuple[str, ...]] = set()
        has_long_coupled_pair = any(
            (a in member_set and b in member_set) for (a, b) in coupled_pairs
        )
        for idx in member_idxs:
            for ch in reports[idx].chains:
                top_two = tuple(
                    f"p:{nd.cluster_root_id}" if nd.cluster_root_id else f"s:{nd.surface_norm}"
                    for nd in ch.nodes[:2]
                    if not nd.is_masum
                )
                if top_two:
                    upper_sigs.add(top_two)

        high_coupling = has_long_coupled_pair and len(upper_sigs) >= 2
        deaths = [
            reports[i].compiler_death_ah
            for i in member_idxs
            if reports[i].compiler_death_ah is not None
        ]
        earliest_death = min(deaths) if deaths else None
        rep_sample = reports[member_idxs[0]]
        families.append(
            {
                "family_id": fam_id,
                "report_count": len(member_idxs),
                "chain_count": sum(len(reports[i].chains) for i in member_idxs),
                "distinct_books": sorted({reports[i].source_book_id for i in member_idxs}),
                "earliest_compiler_death_ah": earliest_death,
                "earliest_stratum": _stratum_bucket(earliest_death),
                "high_textual_coupling": high_coupling,
                "distinct_upper_openings": len(upper_sigs),
                "representative_uid": rep_sample.report_uid,
                "representative_url": rep_sample.source_url,
                "representative_snippet": " ".join(rep_sample.matn_raw.split())[:220],
                "report_uids": [reports[i].report_uid for i in member_idxs],
            }
        )
    return families


def _max_vertex_disjoint_packing(chain_vertex_sets: list[set[str]]) -> tuple[int, bool]:
    """Compute maximum vertex-disjoint chain packing (capacity 1 per vertex).

    Returns `(max_independent_paths, is_exact)`.
    Uses exact branch-and-bound on connected components with <= 28 chains and
    conflict-degree greedy + 1-to-2 swap local search on larger components.
    """
    m = len(chain_vertex_sets)
    if m == 0:
        return 0, True

    # Build adjacency between chains that share >= 1 vertex
    vertex_to_chains: dict[str, list[int]] = defaultdict(list)
    for idx, vset in enumerate(chain_vertex_sets):
        for v in vset:
            vertex_to_chains[v].append(idx)

    adj: list[set[int]] = [set() for _ in range(m)]
    for c_list in vertex_to_chains.values():
        if len(c_list) < 2:
            continue
        for i in range(len(c_list)):
            u = c_list[i]
            for j in range(i + 1, len(c_list)):
                w = c_list[j]
                adj[u].add(w)
                adj[w].add(u)

    # Decompose into connected components
    visited = [False] * m
    total_indep = 0
    all_exact = True

    for start in range(m):
        if visited[start]:
            continue
        comp: list[int] = []
        stack = [start]
        visited[start] = True
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nb in adj[cur]:
                if not visited[nb]:
                    visited[nb] = True
                    stack.append(nb)

        k = len(comp)
        if k == 1:
            total_indep += 1
            continue

        # Compress component adjacency to bitmasks
        local_id = {g: i for i, g in enumerate(comp)}
        nb_mask = [0] * k
        for i, g in enumerate(comp):
            mask = 0
            for nb in adj[g]:
                mask |= 1 << local_id[nb]
            nb_mask[i] = mask

        if k <= 28:
            best = 0
            # Order by lowest degree for fast branch-and-bound pruning
            order = sorted(range(k), key=lambda i: nb_mask[i].bit_count())
            all_mask = (1 << k) - 1

            def _dfs(avail_mask: int, chosen: int) -> None:
                nonlocal best
                if chosen > best:
                    best = chosen
                rem = avail_mask.bit_count()
                if chosen + rem <= best:
                    return
                if avail_mask == 0:
                    return
                # Pick first available node in low-degree order
                v = -1
                for cand in order:
                    if (avail_mask >> cand) & 1:
                        v = cand
                        break
                if v == -1:
                    return
                v_bit = 1 << v
                # Branch 1: include v
                _dfs(avail_mask & ~v_bit & ~nb_mask[v], chosen + 1)
                # Branch 2: exclude v (only if v has at least one neighbor in avail_mask)
                if avail_mask & nb_mask[v]:
                    _dfs(avail_mask & ~v_bit, chosen)

            _dfs(all_mask, 0)
            total_indep += best
        else:
            all_exact = False
            # Minimum-degree greedy independent set using bitmasks
            avail_mask = (1 << k) - 1
            chosen_mask = 0
            chosen_list: list[int] = []
            while avail_mask:
                best_v = -1
                best_deg = k + 1
                tmp = avail_mask
                while tmp:
                    lsb = tmp & -tmp
                    v = lsb.bit_length() - 1
                    deg = (nb_mask[v] & avail_mask).bit_count()
                    if deg < best_deg:
                        best_deg = deg
                        best_v = v
                        if deg == 0:
                            break
                    tmp ^= lsb
                chosen_mask |= 1 << best_v
                chosen_list.append(best_v)
                avail_mask &= ~((1 << best_v) | nb_mask[best_v])

            # Fast bitmask 1-for-2 swap local search (bounded to 40 improvements)
            swaps = 0
            while swaps < 40:
                only_by: dict[int, list[int]] = defaultdict(list)
                non_chosen = ((1 << k) - 1) ^ chosen_mask
                tmp = non_chosen
                while tmp:
                    lsb = tmp & -tmp
                    u = lsb.bit_length() - 1
                    hit = nb_mask[u] & chosen_mask
                    if hit and (hit & (hit - 1)) == 0:
                        blocker = hit.bit_length() - 1
                        only_by[blocker].append(u)
                    tmp ^= lsb

                found_swap = None
                for v, cands in only_by.items():
                    if len(cands) < 2:
                        continue
                    for i in range(len(cands)):
                        a = cands[i]
                        for j in range(i + 1, len(cands)):
                            b = cands[j]
                            if not ((nb_mask[a] >> b) & 1):
                                found_swap = (v, a, b)
                                break
                        if found_swap:
                            break
                    if found_swap:
                        break
                if not found_swap:
                    break
                v, a, b = found_swap
                chosen_mask = (chosen_mask ^ (1 << v)) | (1 << a) | (1 << b)
                swaps += 1
            total_indep += chosen_mask.bit_count()

    return total_indep, all_exact


def _compute_sensitivity_mode(
    chains: list[SweepChain],
    mode: str,
    coupled_family_ids: set[int],
    person_labels: dict[int, str],
) -> dict[str, Any]:
    """Compute independence, bottlenecks, and vertex-disjoint path counts for one mode.

    Evaluates ALL three modes over the exact same set of chains (every chain with
    >= 1 non-Ma'sum transmitter), guaranteeing monotonic worst-case compression:
        conservative >= most_probable >= max_dependence.
    Also computes `resolved_only_independent_paths` strictly over chains that
    have at least one explicitly resolved transmitter in `conservative` mode so
    unresolved singleton chains never inflate proven independence.
    """
    all_chain_vsets: list[set[str]] = []
    resolved_only_vsets: list[set[str]] = []
    vertex_chains: dict[str, set[str]] = defaultdict(set)
    vertex_reports: dict[str, set[str]] = defaultdict(set)
    vertex_books: dict[str, set[str]] = defaultdict(set)
    signatures: set[tuple[str, ...]] = set()
    prior_applied_count = 0

    for ch in chains:
        non_masum_nodes = [nd for nd in ch.nodes if not nd.is_masum]
        if not non_masum_nodes:
            continue

        has_conservative_resolved = any(
            nd.resolution_status == "resolved" and nd.cluster_root_id is not None
            for nd in non_masum_nodes
        )

        vset: set[str] = set()
        sig_parts: list[str] = []

        if ch.family_id in coupled_family_ids:
            vset.add(f"doc_family:{ch.family_id}")

        for nd in non_masum_nodes:
            token_vertex: str | None = None
            is_bottleneck_trackable = True

            if mode == "conservative":
                if nd.resolution_status == "resolved" and nd.cluster_root_id is not None:
                    token_vertex = f"p:{nd.cluster_root_id}"
                else:
                    # Keep unmerged per chain so conservative never fabricates hidden merges
                    token_vertex = f"unres:{ch.chain_uid}:{nd.position}"
                    is_bottleneck_trackable = False
            elif mode == "most_probable":
                if nd.resolution_status == "resolved" and nd.cluster_root_id is not None:
                    token_vertex = f"p:{nd.cluster_root_id}"
                elif nd.prior_inferred_person_id is not None:
                    token_vertex = f"p:{nd.prior_inferred_person_id}"
                    prior_applied_count += 1
                elif nd.is_defined_collective and nd.collective_key:
                    token_vertex = f"roster:{nd.collective_key}"
                else:
                    token_vertex = f"unres:{ch.chain_uid}:{nd.position}"
                    is_bottleneck_trackable = False
            elif mode == "max_dependence":
                if nd.resolution_status == "resolved" and nd.cluster_root_id is not None:
                    token_vertex = f"p:{nd.cluster_root_id}"
                elif nd.prior_inferred_person_id is not None:
                    token_vertex = f"p:{nd.prior_inferred_person_id}"
                elif nd.candidate_cluster_ids:
                    token_vertex = f"cand:{nd.candidate_cluster_ids[0]}"
                elif nd.is_defined_collective and nd.collective_key:
                    token_vertex = f"roster:{nd.collective_key}"
                elif nd.surface_norm and not nd.is_gap:
                    token_vertex = f"surf:{nd.surface_norm}"
                else:
                    token_vertex = f"unres:{ch.chain_uid}:{nd.position}"
                    is_bottleneck_trackable = False

            if token_vertex is not None:
                vset.add(token_vertex)
                sig_parts.append(token_vertex)
                if is_bottleneck_trackable:
                    vertex_chains[token_vertex].add(ch.chain_uid)
                    vertex_reports[token_vertex].add(ch.report_uid)
                    vertex_books[token_vertex].add(ch.source_book_id)

        if sig_parts:
            signatures.add(tuple(sig_parts))
        if vset:
            all_chain_vsets.append(vset)
            if has_conservative_resolved:
                resolved_only_vsets.append(vset)

    # Connected route components over resolved-trackable chains
    comp_parent = list(range(len(all_chain_vsets)))

    def find(x: int) -> int:
        while comp_parent[x] != x:
            comp_parent[x] = comp_parent[comp_parent[x]]
            x = comp_parent[x]
        return x

    v_first: dict[str, int] = {}
    for idx, vset in enumerate(all_chain_vsets):
        for v in vset:
            if v in v_first:
                ra, rb = find(v_first[v]), find(idx)
                if ra != rb:
                    comp_parent[max(ra, rb)] = min(ra, rb)
            else:
                v_first[v] = idx
    comp_count = len({find(i) for i in range(len(all_chain_vsets))})

    indep_all, exact_all = _max_vertex_disjoint_packing(all_chain_vsets)
    indep_resolved, exact_resolved = _max_vertex_disjoint_packing(resolved_only_vsets)

    bottlenecks = []
    for vkey, rep_set in sorted(
        vertex_reports.items(),
        key=lambda kv: (-len(kv[1]), -len(vertex_chains[kv[0]]), kv[0]),
    ):
        if len(rep_set) < 2 or vkey.startswith("doc_family:"):
            continue
        label = vkey
        if vkey.startswith("p:") or vkey.startswith("cand:"):
            pid = int(vkey.split(":", 1)[1])
            label = person_labels.get(pid, vkey)
        bottlenecks.append(
            {
                "vertex": vkey,
                "label": label,
                "distinct_reports": len(rep_set),
                "distinct_chains": len(vertex_chains[vkey]),
                "distinct_books": len(vertex_books[vkey]),
            }
        )
        if len(bottlenecks) >= 20:
            break

    return {
        "mode": mode,
        "raw_chains": len(chains),
        "chains_with_internal_vertices": len(all_chain_vsets),
        "chains_with_resolved_vertices": len(resolved_only_vsets),
        "unique_chain_signatures": len(signatures),
        "connected_route_components": comp_count,
        "vertex_disjoint_independent_paths": indep_resolved,
        "vertex_disjoint_all_chains_upper_bound": indep_all,
        "packing_exact": exact_resolved,
        "packing_all_exact": exact_all,
        "prior_inferred_links_applied": prior_applied_count,
        "top_madar_bottlenecks": bottlenecks,
    }


def _programmatic_rijal_join(
    db: Session,
    person_roots: set[int],
    clusters: dict[int, set[int]],
    persons_by_id: dict[int, Person],
) -> dict[int, dict[str, Any]]:
    """Programmatically join every resolved narrator root against 14028, 10241, 12146,
    14010, 27444 (flagged disputed_attribution), 14022, and 14036 (Mu'jam).

    Never collapses conflicting verdicts into a single boolean.
    """
    if not person_roots:
        return {}

    expanded_pids: set[int] = set()
    root_of: dict[int, int] = {}
    for root in person_roots:
        for mid in clusters.get(root, {root}):
            expanded_pids.add(mid)
            root_of[mid] = root

    # 1. Structured RijalStatements from Mu'jam (14036) via PersonEntryLink
    entry_links = list(
        db.execute(
            select(PersonEntryLink.person_id, PersonEntryLink.entry_id)
            .where(PersonEntryLink.person_id.in_(expanded_pids))
        )
    )
    entry_ids = {eid for _, eid in entry_links}
    entry_to_roots: dict[int, set[int]] = defaultdict(set)
    for pid, eid in entry_links:
        if pid in root_of:
            entry_to_roots[eid].add(root_of[pid])

    mujam_statements_by_root: dict[int, list[tuple[str, str]]] = defaultdict(list)
    if entry_ids:
        for eid, st_type, st_text in db.execute(
            select(
                RijalStatement.entry_id,
                RijalStatement.statement_type,
                RijalStatement.quote_raw,
            ).where(RijalStatement.entry_id.in_(entry_ids))
        ):
            for rpid in entry_to_roots.get(eid, set()):
                mujam_statements_by_root[rpid].append((st_type or "", st_text or ""))

    # 2. Check if Sprint 1 primary rijal pages exist in pages_fts
    has_pages_fts = fts_table_exists(db, FTS_PAGES_TABLE)
    rijal_books = {
        b.source_book_id: b
        for b in db.scalars(
            select(Book).where(Book.source_book_id.in_(_ALL_MATRIX_RIJAL_IDS))
        )
    }

    matrix: dict[int, dict[str, Any]] = {}
    for root in sorted(person_roots):
        person = persons_by_id.get(root)
        if person is None:
            continue
        if person.kind == "masum":
            continue

        name_ar = person.canonical_name_ar
        name_norm = person.canonical_name_norm or normalise_arabic_persian(name_ar)
        # Use up to 4 core tokens for primary rijal FTS5 lookup
        q_tokens = [w for w in name_norm.split() if len(w) >= 2]
        search_q = " ".join(q_tokens[:4]) if len(q_tokens) >= 2 else name_norm

        tawthiq_sources: list[str] = []
        tadif_sources: list[str] = []
        doctrinal_labels: set[str] = set()
        proof_excerpts: dict[str, dict[str, Any]] = {}

        # A) Primary Sprint 1 verbatim rijal texts via batched FTS5 across all 6 books
        if has_pages_fts and search_q and rijal_books:
            page_ids = search_pages_fts(
                db,
                search_q,
                source_book_ids=list(rijal_books.keys()),
                limit=40,
            )
            if page_ids:
                pages = list(
                    db.scalars(
                        select(Page)
                        .options(joinedload(Page.book))
                        .where(Page.id.in_(page_ids))
                    )
                )
                by_book: dict[str, list[Page]] = defaultdict(list)
                for pg in pages:
                    by_book[pg.book.source_book_id].append(pg)

                for sbid in _ALL_MATRIX_RIJAL_IDS:
                    cands = by_book.get(sbid)
                    if not cands:
                        continue
                    order_map = {pid: idx for idx, pid in enumerate(page_ids)}
                    cands.sort(
                        key=lambda p: (
                            _page_entry_priority_score(
                                p.text_raw or "",
                                [search_q],
                                order_map.get(p.id, 99),
                            ),
                            p.volume_number or 0,
                            p.page_number,
                        )
                    )
                    best_pg = cands[0]
                    raw = best_pg.text_raw or ""
                    excerpt = _extract_verbatim_window(raw, [search_q], radius=220)
                    excerpt_norm = normalise_arabic_persian(strip_diacritics(excerpt))

                    # Verify subject match in excerpt AND ensure it is a biography
                    # entry rather than a passing transmission-chain mention
                    core_hits = sum(1 for t in q_tokens[:3] if t in excerpt_norm)
                    if len(q_tokens) >= 2 and core_hits < 2:
                        continue

                    idx_hit = excerpt_norm.find(q_tokens[0]) if q_tokens else 0
                    # Reject mentions immediately preceded by 'عن ' / 'حدثنا ' / 'اخبرنا '
                    # (that means the person is a link in someone ELSE's route!)
                    prefix_before = excerpt_norm[max(0, idx_hit - 22) : idx_hit]
                    if re.search(
                        normalise_arabic_persian(r"(?:عن|حدثنا|حدثني|اخبرنا|اخبرني|طريق)\s*$"),
                        prefix_before,
                    ):
                        continue

                    verdict_slice = excerpt_norm[max(0, idx_hit) : max(0, idx_hit) + 280]
                    # For Fihrist (14010), strip appended route-rating clauses
                    # (e.g. 'طريقه ضعيف بأبي المفضل') so route criticism never
                    # triggers personal taḍʿīf on the author/subject.
                    if sbid == "14010":
                        verdict_slice = re.split(
                            normalise_arabic_persian(r"(?:اخبرنا به|اخبرنا بكتابه|وطريقه|الطريق|ضعيف ب)"),
                            verdict_slice,
                            maxsplit=1,
                        )[0]

                    has_taw = bool(_TAWTHIQ_RE.search(verdict_slice))
                    has_tad = bool(_TADIF_RE.search(verdict_slice))
                    if has_taw:
                        tag = f"{sbid}[disputed]" if sbid == "27444" else sbid
                        tawthiq_sources.append(tag)
                    if has_tad:
                        tag = f"{sbid}[disputed]" if sbid == "27444" else sbid
                        tadif_sources.append(tag)
                    for lbl, pat in _DOCTRINAL_PATTERNS:
                        if pat.search(verdict_slice):
                            doctrinal_labels.add(f"{lbl}({sbid})")

                    proof_excerpts[sbid] = {
                        "source_label": _RIJAL_LABELS.get(sbid, sbid),
                        "volume": best_pg.volume_number,
                        "page": best_pg.page_number,
                        "source_url": best_pg.source_url,
                        "digital_warning": "uncorrected" if sbid == "14028" else None,
                        "attribution_status": (
                            "disputed_attribution" if sbid == "27444" else "primary"
                        ),
                        "excerpt": excerpt[:360],
                    }

        # B) Mu'jam (14036) structured statements
        mujam_rows = mujam_statements_by_root.get(root, [])
        mujam_taw = False
        mujam_tad = False
        mujam_snippets: list[str] = []
        for st_type, st_text in mujam_rows:
            st_norm = normalise_arabic_persian(strip_diacritics(st_text))
            if st_type in ("tawthiq", "praise") or _TAWTHIQ_RE.search(st_norm):
                mujam_taw = True
            if st_type in ("tadif", "criticism") or _TADIF_RE.search(st_norm):
                mujam_tad = True
            for lbl, pat in _DOCTRINAL_PATTERNS:
                if pat.search(st_norm):
                    doctrinal_labels.add(f"{lbl}(14036)")
            if st_text and len(mujam_snippets) < 2:
                mujam_snippets.append(" ".join(st_text.split())[:180])
        if mujam_taw:
            tawthiq_sources.append("14036")
        if mujam_tad:
            tadif_sources.append("14036")
        if mujam_snippets:
            proof_excerpts["14036"] = {
                "source_label": _RIJAL_LABELS["14036"],
                "attribution_status": "late_synthesis",
                "excerpt": " | ".join(mujam_snippets),
            }

        early_taw = [s for s in tawthiq_sources if s in _EARLY_RIJAL_IDS]
        early_tad = [s for s in tadif_sources if s in _EARLY_RIJAL_IDS]
        conflicting_early = bool(early_taw and early_tad)
        unmentioned_early = not early_taw and not early_tad

        matrix[root] = {
            "person_id": root,
            "canonical_name_ar": name_ar,
            "explicit_tawthiq_sources": tawthiq_sources,
            "explicit_tadif_sources": tadif_sources,
            "early_tawthiq_sources": early_taw,
            "early_tadif_sources": early_tad,
            "doctrinal_or_sect_labels": sorted(doctrinal_labels),
            "conflicting_early_verdicts": conflicting_early,
            "unmentioned_in_early_rijal": unmentioned_early,
            "proof_excerpts": proof_excerpts,
        }

    return matrix


def _classify_chains(
    chains: list[SweepChain],
    rijal_matrix: dict[int, dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """Classify every chain into 4 deterministic structural buckets."""
    buckets: dict[str, list[dict[str, Any]]] = {
        "unbroken_individually_attested": [],
        "conditional_only": [],
        "broken_by_rijal": [],
        "broken_by_gap": [],
    }

    for ch in chains:
        gap_reasons: list[str] = []
        rijal_fail_reasons: list[str] = []
        cond_reasons: list[str] = []

        # 1. Textual gaps
        for gm in ch.gap_markers:
            if gm in _TEXTUAL_GAP_KINDS or gm in ("raf", "compressed_isnad"):
                gap_reasons.append(f"chain_marker:{gm}")
        if ch.opening_type in ("mursal_opening", "compressed_muanan"):
            gap_reasons.append(f"opening:{ch.opening_type}")

        non_masum_count = 0
        for nd in ch.nodes:
            if nd.is_masum:
                continue
            non_masum_count += 1
            if nd.is_gap and nd.gap_kind in _TEXTUAL_GAP_KINDS:
                gap_reasons.append(f"{nd.gap_kind}:{nd.surface_form}")
            elif nd.node_type == "unknown_person":
                gap_reasons.append(f"unknown_person:{nd.surface_form}")
            elif nd.is_defined_collective or nd.gap_kind == "collective_iddah":
                cond_reasons.append(f"collective_iddah:{nd.surface_form}")
            elif nd.resolution_status == "ambiguous":
                cond_reasons.append(f"ambiguous_homonym:{nd.surface_form}")
            elif nd.resolution_status != "resolved" or nd.cluster_root_id is None:
                cond_reasons.append(f"unresolved:{nd.surface_form}")
            else:
                rm = rijal_matrix.get(nd.cluster_root_id)
                if rm is None:
                    cond_reasons.append(f"no_rijal_record:{nd.surface_form}")
                else:
                    early_tad = rm["early_tadif_sources"]
                    early_taw = rm["early_tawthiq_sources"]
                    if early_tad and not early_taw:
                        rijal_fail_reasons.append(
                            f"{rm['canonical_name_ar']} (early_tadif={','.join(early_tad)})"
                        )
                    elif early_tad and early_taw:
                        # Contested early verdict (e.g. Ja'far b. Muhammad b. Malik)
                        rijal_fail_reasons.append(
                            f"{rm['canonical_name_ar']} (conflicting_early: taw={','.join(early_taw)} vs tad={','.join(early_tad)})"
                        )
                    elif not early_taw:
                        # Unmentioned in early rijal or late-only (e.g. Ibrahim b. Hashim)
                        late_taw = [s for s in rm["explicit_tawthiq_sources"] if s not in _EARLY_RIJAL_IDS]
                        disputed_tad = [s for s in rm["explicit_tadif_sources"] if "27444" in s]
                        tag = f"late_only({','.join(late_taw)})" if late_taw else "unmentioned_in_early_rijal"
                        if disputed_tad:
                            tag += "+disputed_27444_tadif"
                        cond_reasons.append(f"{rm['canonical_name_ar']}:{tag}")
                    else:
                        # Has early tawthiq; check if disputed 27444 criticized them
                        if any("27444" in s for s in rm["explicit_tadif_sources"]):
                            cond_reasons.append(
                                f"{rm['canonical_name_ar']}:disputed_27444_criticism"
                            )

        if ch.has_mashyakha_proposal or ch.opening_type in ("block_header_inherited", "back_reference"):
            cond_reasons.append(
                "mashyakha_proposal"
                if ch.has_mashyakha_proposal
                else f"opening:{ch.opening_type}"
            )
        if non_masum_count == 0 and not gap_reasons:
            gap_reasons.append("no_non_masum_transmitters")

        if gap_reasons:
            ch.classification = "broken_by_gap"
            ch.classification_reasons = gap_reasons[:8]
        elif rijal_fail_reasons:
            ch.classification = "broken_by_rijal"
            ch.classification_reasons = rijal_fail_reasons[:8]
        elif cond_reasons:
            ch.classification = "conditional_only"
            ch.classification_reasons = cond_reasons[:8]
        else:
            ch.classification = "unbroken_individually_attested"
            ch.classification_reasons = ["all_internal_links_early_attested_without_conflict"]

        buckets[ch.classification].append(
            {
                "chain_uid": ch.chain_uid,
                "report_uid": ch.report_uid,
                "source_book_id": ch.source_book_id,
                "compiler_death_ah": ch.compiler_death_ah,
                "family_id": ch.family_id,
                "isnad_raw": ch.isnad_raw,
                "reasons": ch.classification_reasons,
            }
        )

    return buckets


def run_forensic_sweep(
    db: Session,
    *,
    queries: list[str] | None = None,
    topic_preset: str | None = None,
    source_book_ids: list[str] | None = None,
    tiers: list[str] | None = None,
    include_quarantined: bool = False,
    include_supplemental_layers: bool = False,
    resolver_version: str = PERSON_RESOLVER_VERSION,
) -> dict[str, Any]:
    """Run a 100% deterministic full-corpus forensic sweep across Four Books + Stage 2."""
    query_list = list(queries or [])
    if topic_preset:
        preset_q = SWEEP_PRESETS.get(topic_preset)
        if preset_q is None:
            return {
                "status": "error",
                "error": f"Unknown topic_preset '{topic_preset}'. Available: {sorted(SWEEP_PRESETS)}",
            }
        for q in preset_q:
            if q not in query_list:
                query_list.append(q)

    query_list = [q.strip() for q in query_list if q and q.strip()]
    if not query_list:
        return {"status": "error", "error": "Provide at least one query or topic_preset."}

    manifest_index = _get_manifest_index()
    quarantined = quarantined_source_book_ids()
    excluded_q = set() if include_quarantined else quarantined

    # Determine allowed books (Four Books + 37 Stage 2 books by default)
    allowed_sids: set[str] | None = set(source_book_ids) if source_book_ids else None
    if tiers:
        tier_set = {t.strip().upper() for t in tiers if t and t.strip()}
        tier_books: set[str] = set()
        if "FOUR_BOOKS" in tier_set or "CORE" in tier_set:
            tier_books.update(CANONICAL_FOUR_BOOK_SOURCE_IDS)
        for eid, rec in manifest_index.items():
            if str(rec.get("tier") or "").upper() in tier_set:
                tier_books.add(eid)
        allowed_sids = tier_books if allowed_sids is None else (allowed_sids & tier_books)

    four_book_filter = [
        sid
        for sid in CANONICAL_FOUR_BOOK_SOURCE_IDS
        if (allowed_sids is None or sid in allowed_sids) and sid not in excluded_q
    ]
    if include_quarantined and (
        allowed_sids is None or BIHAR_DAR_IHYA_SOURCE_BOOK_ID in allowed_sids
    ):
        four_book_filter.append(BIHAR_DAR_IHYA_SOURCE_BOOK_ID)

    stage2_filter = [
        sid
        for sid in STAGE2_CHAINED_SOURCE_BOOK_IDS
        if (allowed_sids is None or sid in allowed_sids) and sid not in excluded_q
    ]

    # --- 1. Exhaustive retrieval (100% recall, no 25-hit cap) ---
    hadith_hits_queries: dict[int, list[str]] = defaultdict(list)
    staged_hits_queries: dict[int, list[str]] = defaultdict(list)
    quarantined_bihar_ids: set[int] = set()
    quarantined_ayyashi_page_ids: set[int] = set()

    has_hadiths_fts = fts_table_exists(db, FTS_HADITHS_TABLE)
    has_staged_fts = fts_table_exists(db, FTS_STAGED_REPORTS_TABLE)
    has_pages_fts = fts_table_exists(db, FTS_PAGES_TABLE)

    for q in query_list:
        norm_q = normalise_arabic_persian(q)
        if not norm_q:
            continue

        # Four Books (and optional Bihar if include_quarantined)
        if four_book_filter:
            if has_hadiths_fts:
                hids = search_hadiths_fts(
                    db, q, source_book_ids=four_book_filter, limit=100000
                )
            else:
                hids = list(
                    db.scalars(
                        select(Hadith.id)
                        .join(Book, Book.id == Hadith.book_id)
                        .where(
                            Book.source_book_id.in_(four_book_filter),
                            Hadith.review_status != _REJECTED_HADITH_STATUS,
                            or_(
                                Hadith.matn_normalised.ilike(f"%{norm_q}%"),
                                Hadith.full_text_normalised.ilike(f"%{norm_q}%"),
                            ),
                        )
                    )
                )
            for hid in hids:
                hadith_hits_queries[hid].append(q)

        # Stage 2 isolated reports
        if stage2_filter:
            if has_staged_fts:
                sids = search_staged_reports_fts(
                    db, q, source_book_ids=stage2_filter, limit=100000
                )
            else:
                sids = list(
                    db.scalars(
                        select(StagedReport.id).where(
                            StagedReport.source_book_id.in_(stage2_filter),
                            StagedReport.matn_norm.ilike(f"%{norm_q}%"),
                        )
                    )
                )
            for sid in sids:
                staged_hits_queries[sid].append(q)

        # Separate non-independent quarantined parallel census (Bihar 71860 & 'Ayyashi 12013)
        if not include_quarantined:
            if has_hadiths_fts:
                quarantined_bihar_ids.update(
                    search_hadiths_fts(
                        db,
                        q,
                        source_book_ids=[BIHAR_DAR_IHYA_SOURCE_BOOK_ID],
                        limit=100000,
                    )
                )
            if has_pages_fts:
                quarantined_ayyashi_page_ids.update(
                    search_pages_fts(db, q, source_book_ids=["12013"], limit=100000)
                )

    # Load Person metadata, clusters, priors, and defined collective rosters
    all_clusters = _cached_same_person_clusters(db, set())
    if not all_clusters:
        from eshia_research.rijal.identity_links import same_person_clusters

        all_clusters = same_person_clusters(db, None)

    compiler_priors = _load_compiler_priors(db, all_clusters)
    defined_rosters = _load_defined_rosters(db)

    # --- 2. Materialise unified SweepReport / SweepChain / SweepNode objects ---
    reports: list[SweepReport] = []
    non_primary_excluded: Counter[str] = Counter()
    referenced_person_roots: set[int] = set()

    # Load Four Books hadiths in chunks
    hadith_ids_list = sorted(hadith_hits_queries.keys())
    if hadith_ids_list:
        loaded_hadiths: list[Hadith] = []
        for i in range(0, len(hadith_ids_list), 500):
            batch = hadith_ids_list[i : i + 500]
            loaded_hadiths.extend(
                db.scalars(
                    select(Hadith)
                    .options(joinedload(Hadith.book))
                    .where(
                        Hadith.id.in_(batch),
                        Hadith.review_status != _REJECTED_HADITH_STATUS,
                    )
                )
            )
        h_ids_ok = [h.id for h in loaded_hadiths]
        chains_by_h: dict[int, list[Chain]] = defaultdict(list)
        all_chain_ids: list[int] = []
        all_node_ids: list[int] = []
        for i in range(0, len(h_ids_ok), 500):
            batch = h_ids_ok[i : i + 500]
            for c in db.scalars(
                select(Chain)
                .options(selectinload(Chain.nodes))
                .where(Chain.hadith_id.in_(batch))
                .order_by(Chain.hadith_id, Chain.chain_number)
            ):
                chains_by_h[c.hadith_id].append(c)
                all_chain_ids.append(c.id)
                for nd in c.nodes:
                    all_node_ids.append(nd.id)

        rank1_by_node: dict[int, MentionResolution] = {}
        cands_by_node: dict[int, list[int]] = defaultdict(list)
        admin_decs: dict[int, Any] = {}
        for i in range(0, len(all_node_ids), 500):
            batch = all_node_ids[i : i + 500]
            for mr in db.scalars(
                select(MentionResolution)
                .where(
                    MentionResolution.chain_node_id.in_(batch),
                    MentionResolution.resolver_version == resolver_version,
                )
                .order_by(MentionResolution.chain_node_id, MentionResolution.rank)
            ):
                if mr.rank == 1:
                    rank1_by_node[mr.chain_node_id] = mr
                if mr.person_id is not None:
                    root = min(all_clusters.get(mr.person_id, {mr.person_id}))
                    if root not in cands_by_node[mr.chain_node_id]:
                        cands_by_node[mr.chain_node_id].append(root)
            admin_decs.update(
                load_admin_decisions(
                    db,
                    resolver_version=resolver_version,
                    chain_node_ids=batch,
                    reviewer=ADMIN_REVIEWER,
                )
            )

        mashyakha_chains: set[int] = set()
        for i in range(0, len(all_chain_ids), 500):
            batch = all_chain_ids[i : i + 500]
            for cid, cnt in db.execute(
                select(MashyakhaExpansion.chain_id, func.count(MashyakhaExpansion.id))
                .where(
                    MashyakhaExpansion.chain_id.in_(batch),
                    MashyakhaExpansion.review_status.in_(("proposed", "approved")),
                )
                .group_by(MashyakhaExpansion.chain_id)
            ):
                if cnt > 0:
                    mashyakha_chains.add(cid)

        # Preload Person kind for all referenced person IDs
        fb_pids: set[int] = set()
        for mr in rank1_by_node.values():
            if mr.person_id:
                fb_pids.add(mr.person_id)
        for dec in admin_decs.values():
            if dec.selected_person_id:
                fb_pids.add(dec.selected_person_id)
        for clist in cands_by_node.values():
            fb_pids.update(clist)

        fb_person_kind: dict[int, str] = {}
        fb_pid_list = list(fb_pids)
        for i in range(0, len(fb_pid_list), 500):
            for pid, kind in db.execute(
                select(Person.id, Person.kind).where(Person.id.in_(fb_pid_list[i : i + 500]))
            ):
                fb_person_kind[pid] = kind

        for h in loaded_hadiths:
            sbid = h.book.source_book_id
            death_ah = COMPILER_DEATH_AH.get(sbid)
            rep = SweepReport(
                report_uid=h.public_id,
                origin="four_books",
                source_book_id=sbid,
                book_title_ar=h.book.title_original,
                compiler_death_ah=death_ah,
                volume=h.volume_start,
                page_start=h.page_start,
                report_number=h.printed_number,
                layer="primary_text",
                isnad_raw=h.isnad_raw,
                matn_raw=h.matn_raw or h.full_text_raw or "",
                matn_norm=h.matn_normalised or normalise_arabic_persian(h.matn_raw or ""),
                source_url=h.source_url or "",
                matched_queries=hadith_hits_queries[h.id],
            )
            for c in chains_by_h.get(h.id, []):
                cflags = [f for f in (c.flags or "").split(",") if f]
                gap_markers: list[str] = []
                if "raf" in cflags:
                    gap_markers.append("irsal_raf")
                if "compressed_isnad" in cflags:
                    gap_markers.append("compressed_muanan")
                opening_type = (
                    "mursal_opening"
                    if "mursal_opening" in cflags
                    else ("compressed_muanan" if "compressed_isnad" in cflags else "full")
                )

                s_nodes: list[SweepNode] = []
                for nd in sorted(c.nodes, key=lambda x: x.position):
                    top = rank1_by_node.get(nd.id)
                    dec = admin_decs.get(nd.id)
                    eff = apply_admin_decision(
                        top.status if top else None,
                        top.person_id if top else None,
                        dec,
                    )
                    res_pid = eff.person_id if eff.confident else None
                    root_pid = (
                        min(all_clusters.get(res_pid, {res_pid}))
                        if res_pid is not None
                        else None
                    )
                    if root_pid is not None:
                        referenced_person_roots.add(root_pid)

                    tok_norm = nd.token_normalised or normalise_arabic_persian(nd.raw_token)
                    is_masum = (
                        nd.node_type == "imam"
                        or (root_pid is not None and fb_person_kind.get(root_pid) == "masum")
                        or (res_pid is not None and fb_person_kind.get(res_pid) == "masum")
                    )

                    is_gap = False
                    gap_kind: str | None = None
                    is_def_coll = False
                    coll_key: str | None = None

                    if nd.node_type == "unknown_person":
                        is_gap = True
                        gap_kind = "anonymous_rajul"
                        gap_markers.append(gap_kind)
                    elif nd.node_type == "collective_phrase":
                        is_def_coll = any(k in tok_norm for k in defined_rosters)
                        coll_key = tok_norm if is_def_coll else None
                        if not is_def_coll:
                            is_gap = True
                            gap_kind = "collective_iddah"
                    elif nd.node_type == "pronoun_relation" and root_pid is None:
                        is_gap = True
                        gap_kind = "pronoun_unresolved"
                        gap_markers.append(gap_kind)

                    if root_pid is not None:
                        rstatus = "resolved"
                    elif is_gap:
                        rstatus = "gap"
                    elif cands_by_node.get(nd.id):
                        rstatus = "ambiguous"
                    else:
                        rstatus = "unresolved"

                    prior_pid, prior_rule = (None, None)
                    if rstatus != "resolved" and nd.position == 0:
                        prior_pid, prior_rule = compiler_priors.get((sbid, tok_norm), (None, None))
                        if prior_pid is not None:
                            referenced_person_roots.add(prior_pid)

                    s_nodes.append(
                        SweepNode(
                            position=nd.position,
                            surface_form=nd.raw_token,
                            surface_norm=tok_norm,
                            node_type=nd.node_type,
                            is_gap=is_gap,
                            gap_kind=gap_kind,
                            resolved_person_id=res_pid,
                            cluster_root_id=root_pid,
                            resolution_status=rstatus,
                            candidate_cluster_ids=cands_by_node.get(nd.id, [])[:6],
                            is_masum=is_masum,
                            is_defined_collective=is_def_coll,
                            collective_key=coll_key,
                            prior_inferred_person_id=prior_pid,
                            prior_rule=prior_rule,
                        )
                    )

                rep.chains.append(
                    SweepChain(
                        chain_uid=f"{h.public_id}:c{c.chain_number}",
                        report_uid=h.public_id,
                        source_book_id=sbid,
                        compiler_death_ah=death_ah,
                        isnad_raw=c.raw_isnad,
                        opening_type=opening_type,
                        has_mashyakha_proposal=(c.id in mashyakha_chains),
                        has_explicit_gap=bool(gap_markers),
                        gap_markers=sorted(set(gap_markers)),
                        nodes=s_nodes,
                    )
                )
            reports.append(rep)

    # Load Stage 2 reports in chunks
    staged_ids_list = sorted(staged_hits_queries.keys())
    if staged_ids_list:
        book_titles = {
            b.source_book_id: (
                (manifest_index.get(b.source_book_id) or {}).get("title_ar")
                or b.title_original
            )
            for b in db.scalars(select(Book).where(Book.source_book_id.in_(STAGE2_CHAINED_SOURCE_BOOK_IDS)))
        }
        loaded_staged: list[StagedReport] = []
        for i in range(0, len(staged_ids_list), 500):
            batch = staged_ids_list[i : i + 500]
            loaded_staged.extend(
                db.scalars(
                    select(StagedReport)
                    .options(selectinload(StagedReport.chains).selectinload(StagedChain.nodes))
                    .where(StagedReport.id.in_(batch))
                )
            )

        st_pids: set[int] = set()
        for sr in loaded_staged:
            for sc in sr.chains:
                for sn in sc.nodes:
                    if sn.resolved_person_id:
                        st_pids.add(sn.resolved_person_id)
        st_person_kind: dict[int, str] = {}
        st_pid_list = list(st_pids)
        for i in range(0, len(st_pid_list), 500):
            for pid, kind in db.execute(
                select(Person.id, Person.kind).where(Person.id.in_(st_pid_list[i : i + 500]))
            ):
                st_person_kind[pid] = kind

        for sr in loaded_staged:
            if not include_supplemental_layers and sr.layer not in _PRIMARY_LAYERS:
                non_primary_excluded[f"{sr.source_book_id}:{sr.layer}"] += 1
                continue
            ruid = f"staged:{sr.source_book_id}:{sr.volume}:{sr.start_page}:{sr.id}"
            rep = SweepReport(
                report_uid=ruid,
                origin="stage2",
                source_book_id=sr.source_book_id,
                book_title_ar=book_titles.get(sr.source_book_id, sr.source_book_id),
                compiler_death_ah=sr.compiler_death_ah or COMPILER_DEATH_AH.get(sr.source_book_id),
                volume=sr.volume,
                page_start=sr.start_page,
                report_number=sr.report_number,
                layer=sr.layer,
                isnad_raw=sr.isnad_raw,
                matn_raw=sr.matn_raw,
                matn_norm=sr.matn_norm,
                source_url=sr.source_url,
                matched_queries=staged_hits_queries[sr.id],
            )
            for sc in sorted(sr.chains, key=lambda x: x.chain_index):
                s_nodes: list[SweepNode] = []
                for sn in sorted(sc.nodes, key=lambda x: x.position):
                    root_pid = (
                        min(all_clusters.get(sn.resolved_person_id, {sn.resolved_person_id}))
                        if sn.resolved_person_id is not None
                        else None
                    )
                    if root_pid is not None:
                        referenced_person_roots.add(root_pid)
                    is_masum = (
                        sn.resolution_rule == "explicit_masum"
                        or (
                            sn.resolved_person_id is not None
                            and st_person_kind.get(sn.resolved_person_id) == "masum"
                        )
                    )
                    is_def_coll = sn.gap_kind == "collective_iddah" and any(
                        k in sn.surface_norm for k in defined_rosters
                    )
                    s_nodes.append(
                        SweepNode(
                            position=sn.position,
                            surface_form=sn.surface_form,
                            surface_norm=sn.surface_norm,
                            node_type="imam" if is_masum else ("gap" if sn.is_gap else "named_narrator"),
                            is_gap=sn.is_gap,
                            gap_kind=sn.gap_kind,
                            resolved_person_id=sn.resolved_person_id,
                            cluster_root_id=root_pid,
                            resolution_status=sn.resolution_status,
                            candidate_cluster_ids=list(sn.candidate_person_ids_json or [])[:6],
                            is_masum=is_masum,
                            is_defined_collective=is_def_coll,
                            collective_key=sn.surface_norm if is_def_coll else None,
                        )
                    )
                rep.chains.append(
                    SweepChain(
                        chain_uid=f"{ruid}:c{sc.chain_index}",
                        report_uid=ruid,
                        source_book_id=sr.source_book_id,
                        compiler_death_ah=rep.compiler_death_ah,
                        isnad_raw=sc.isnad_raw,
                        opening_type=sc.opening_type,
                        has_mashyakha_proposal=False,
                        has_explicit_gap=sc.has_explicit_gap,
                        gap_markers=list(sc.gap_markers_json or []),
                        nodes=s_nodes,
                    )
                )
            reports.append(rep)

    # Load canonical Person objects for all referenced cluster roots
    persons_by_id: dict[int, Person] = {}
    root_list = sorted(referenced_person_roots)
    for i in range(0, len(root_list), 500):
        for p in db.scalars(select(Person).where(Person.id.in_(root_list[i : i + 500]))):
            persons_by_id[p.id] = p
    person_labels = {pid: p.canonical_name_ar for pid, p in persons_by_id.items()}

    # --- 3. Matn clustering & documentary-dependence detection ---
    families = _cluster_matns(reports)
    coupled_family_ids = {f["family_id"] for f in families if f["high_textual_coupling"]}
    all_chains = [ch for rep in reports for ch in rep.chains]

    # --- 4. Split gap taxonomy ---
    textual_irsal_chains: set[str] = set()
    textual_irsal_kinds: Counter[str] = Counter()
    defined_collective_chains: set[str] = set()
    defined_collective_nodes = 0
    ambiguous_chains: set[str] = set()
    ambiguous_nodes = 0
    mashyakha_or_inherited_chains: set[str] = set()
    raw_surface_bottlenecks: Counter[str] = Counter()

    for ch in all_chains:
        if ch.has_mashyakha_proposal or ch.opening_type in ("block_header_inherited", "back_reference"):
            mashyakha_or_inherited_chains.add(ch.chain_uid)
        if ch.opening_type in ("mursal_opening", "compressed_muanan"):
            textual_irsal_chains.add(ch.chain_uid)
            textual_irsal_kinds[ch.opening_type] += 1
        for gm in ch.gap_markers:
            if gm in _TEXTUAL_GAP_KINDS:
                textual_irsal_chains.add(ch.chain_uid)
                textual_irsal_kinds[gm] += 1
        for nd in ch.nodes:
            if nd.is_masum:
                continue
            if nd.is_gap and nd.gap_kind in _TEXTUAL_GAP_KINDS:
                textual_irsal_chains.add(ch.chain_uid)
                textual_irsal_kinds[nd.gap_kind] += 1
            elif nd.is_defined_collective:
                defined_collective_chains.add(ch.chain_uid)
                defined_collective_nodes += 1
            elif nd.resolution_status == "ambiguous":
                ambiguous_chains.add(ch.chain_uid)
                ambiguous_nodes += 1
                raw_surface_bottlenecks[nd.surface_norm] += 1
            elif nd.resolution_status == "unresolved" and nd.surface_norm:
                raw_surface_bottlenecks[nd.surface_norm] += 1

    gap_taxonomy = {
        "total_chains": len(all_chains),
        "textual_irsal_gaps": {
            "chain_count": len(textual_irsal_chains),
            "by_kind": dict(textual_irsal_kinds.most_common()),
        },
        "defined_collective_rosters": {
            "chain_count": len(defined_collective_chains),
            "node_count": defined_collective_nodes,
        },
        "ambiguous_homonyms": {
            "chain_count": len(ambiguous_chains),
            "node_count": ambiguous_nodes,
        },
        "mashyakha_or_inherited_openings": {
            "chain_count": len(mashyakha_or_inherited_chains),
        },
        "raw_surface_bottlenecks": [
            {"surface_norm": surf, "occurrences": cnt}
            for surf, cnt in raw_surface_bottlenecks.most_common(30)
        ],
    }

    # --- 5. Three reversible sensitivity modes ---
    sensitivity = {
        mode: _compute_sensitivity_mode(all_chains, mode, coupled_family_ids, person_labels)
        for mode in ("conservative", "most_probable", "max_dependence")
    }

    # --- 6. Chronological stratification ---
    stratum_order = ("<=300 AH", "301-350 AH", "351-400 AH", "401-460 AH", ">460 AH", "unknown")
    reports_by_stratum: Counter[str] = Counter()
    families_by_earliest_stratum: Counter[str] = Counter()
    books_by_count: Counter[str] = Counter()
    for r in reports:
        reports_by_stratum[_stratum_bucket(r.compiler_death_ah)] += 1
        books_by_count[r.source_book_id] += 1
    for f in families:
        families_by_earliest_stratum[f["earliest_stratum"]] += 1

    chronology = {
        "reports_by_stratum": {k: reports_by_stratum.get(k, 0) for k in stratum_order},
        "unique_families_by_earliest_stratum": {
            k: families_by_earliest_stratum.get(k, 0) for k in stratum_order
        },
        "excluded_non_primary_layers": dict(non_primary_excluded.most_common()),
    }

    # --- 7. Programmatic Rijāl matrix join & 4-bucket chain classification ---
    non_masum_roots = {
        pid
        for pid in referenced_person_roots
        if pid in persons_by_id and persons_by_id[pid].kind != "masum"
    }
    rijal_matrix = _programmatic_rijal_join(db, non_masum_roots, all_clusters, persons_by_id)
    chain_buckets = _classify_chains(all_chains, rijal_matrix)

    # Attach provenance URL and matn snippet to every unbroken chain (and top conditional chains)
    report_by_uid = {r.report_uid: r for r in reports}
    for bucket_name in ("unbroken_individually_attested", "conditional_only"):
        for item in chain_buckets[bucket_name]:
            rep = report_by_uid.get(item["report_uid"])
            if rep is not None:
                item["book_title_ar"] = rep.book_title_ar
                item["volume"] = rep.volume
                item["page_start"] = rep.page_start
                item["source_url"] = rep.source_url
                item["matn_snippet"] = " ".join(rep.matn_raw.split())[:260]

    # Top Rijāl killers summary
    killer_counts: Counter[str] = Counter()
    for item in chain_buckets["broken_by_rijal"]:
        for reason in item["reasons"]:
            killer_counts[reason] += 1

    return {
        "status": "ok",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "topic_preset": topic_preset,
        "queries": query_list,
        "include_quarantined": include_quarantined,
        "include_supplemental_layers": include_supplemental_layers,
        "summary": {
            "total_reports": len(reports),
            "four_books_reports": sum(1 for r in reports if r.origin == "four_books"),
            "stage2_reports": sum(1 for r in reports if r.origin == "stage2"),
            "total_chains": len(all_chains),
            "unique_narrative_families": len(families),
            "high_textual_coupling_families": len(coupled_family_ids),
            "unique_resolved_narrators_audited": len(rijal_matrix),
            "books_represented_count": len(books_by_count),
            "books_represented": dict(books_by_count.most_common()),
            "quarantined_parallels_excluded": {
                "bihar_71860_hadiths": len(quarantined_bihar_ids),
                "ayyashi_12013_pages": len(quarantined_ayyashi_page_ids),
            },
            "chain_classification_counts": {
                k: len(v) for k, v in chain_buckets.items()
            },
        },
        "chronology": chronology,
        "gap_taxonomy": gap_taxonomy,
        "sensitivity": sensitivity,
        "top_rijal_killers": [
            {"narrator_and_verdict": k, "chains_broken": v}
            for k, v in killer_counts.most_common(25)
        ],
        "chain_classification": {
            "unbroken_individually_attested": chain_buckets["unbroken_individually_attested"],
            "conditional_only_sample": chain_buckets["conditional_only"][:100],
            "conditional_only_total": len(chain_buckets["conditional_only"]),
            "broken_by_rijal_sample": chain_buckets["broken_by_rijal"][:60],
            "broken_by_rijal_total": len(chain_buckets["broken_by_rijal"]),
            "broken_by_gap_total": len(chain_buckets["broken_by_gap"]),
        },
        "top_narrative_families": families[:60],
        "rijal_matrix": list(rijal_matrix.values()),
    }


def render_sweep_markdown(result: dict[str, Any], *, title: str | None = None) -> str:
    """Render a concise, human/AI-ready forensic census Markdown report."""
    s = result["summary"]
    chron = result["chronology"]
    gaps = result["gap_taxonomy"]
    sens = result["sensitivity"]
    cc = s["chain_classification_counts"]

    lines: list[str] = []
    heading = title or f"Full-Corpus Forensic Sweep: {result.get('topic_preset') or 'Custom Query Pack'}"
    lines.append(f"# {heading}")
    lines.append("")
    lines.append(f"- **Generated:** {result['generated_at']}")
    lines.append(f"- **Queries ({len(result['queries'])}):** " + ", ".join(f"`{q}`" for q in result["queries"]))
    lines.append(f"- **Quarantined works included:** `{result['include_quarantined']}` (excluded parallels: Biḥār `71860` = **{s['quarantined_parallels_excluded']['bihar_71860_hadiths']}** hadiths; ʿAyyāshī `12013` = **{s['quarantined_parallels_excluded']['ayyashi_12013_pages']}** pages)")
    lines.append("")

    lines.append("## 1. Corpus Census Totals")
    lines.append("")
    lines.append("| Metric | Count |")
    lines.append("|---|---:|")
    lines.append(f"| Total primary matching reports (Four Books + Stage 2) | **{s['total_reports']:,}** |")
    lines.append(f"| Four Books reports | {s['four_books_reports']:,} |")
    lines.append(f"| Stage 2 staged primary reports | {s['stage2_reports']:,} |")
    lines.append(f"| Total parsed chains | **{s['total_chains']:,}** |")
    lines.append(f"| Distinct primary books represented | {s['books_represented_count']} |")
    lines.append(f"| Collapsed unique narrative families | **{s['unique_narrative_families']:,}** |")
    lines.append(f"| Families flagged `high_textual_coupling` | **{s['high_textual_coupling_families']:,}** |")
    lines.append(f"| Unique resolved non-Maʿṣūm narrators audited in Rijāl join | **{s['unique_resolved_narrators_audited']:,}** |")
    lines.append("")

    lines.append("## 2. Chronological Stratification (Primary Layers Only)")
    lines.append("")
    lines.append("| Compiler Stratum | Primary Reports | Unique Families (by Earliest Stratum) |")
    lines.append("|---|---:|---:|")
    for k, v in chron["reports_by_stratum"].items():
        fv = chron["unique_families_by_earliest_stratum"].get(k, 0)
        lines.append(f"| {k} | {v:,} | {fv:,} |")
    lines.append("")
    if chron["excluded_non_primary_layers"]:
        lines.append("**Excluded non-primary layers (`modern_mustadrak` / `editorial_supplement` / `author_commentary`):**")
        for k, v in chron["excluded_non_primary_layers"].items():
            lines.append(f"- `{k}`: {v:,}")
        lines.append("")

    lines.append("## 3. Split Gap Taxonomy")
    lines.append("")
    lines.append("| Category | Chains | Details |")
    lines.append("|---|---:|---|")
    lines.append(
        f"| `textual_irsal_gaps` | **{gaps['textual_irsal_gaps']['chain_count']:,}** | "
        + ", ".join(f"{k}={v}" for k, v in gaps["textual_irsal_gaps"]["by_kind"].items())
        + " |"
    )
    lines.append(
        f"| `defined_collective_rosters` | **{gaps['defined_collective_rosters']['chain_count']:,}** | "
        f"{gaps['defined_collective_rosters']['node_count']:,} nodes |"
    )
    lines.append(
        f"| `ambiguous_homonyms` | **{gaps['ambiguous_homonyms']['chain_count']:,}** | "
        f"{gaps['ambiguous_homonyms']['node_count']:,} nodes |"
    )
    lines.append(
        f"| `mashyakha_or_inherited_openings` | **{gaps['mashyakha_or_inherited_openings']['chain_count']:,}** | abbreviated / inherited openings |"
    )
    lines.append("")
    if gaps["raw_surface_bottlenecks"]:
        lines.append("**Top Unresolved / Ambiguous Surface Bottlenecks:**")
        lines.append("")
        lines.append("| Surface Form (Normalised) | Occurrences |")
        lines.append("|---|---:|")
        for row in gaps["raw_surface_bottlenecks"][:15]:
            lines.append(f"| `{row['surface_norm']}` | {row['occurrences']:,} |")
        lines.append("")

    lines.append("## 4. Sensitivity Analysis & Vertex-Disjoint Independent Paths")
    lines.append("")
    lines.append("| Mode | Resolved Chains | All Chains w/ Narrators | Unique Signatures | Route Components | Vertex-Disjoint Paths (Resolved) | All-Chains Upper Bound | Exact? |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---|")
    for mode in ("conservative", "most_probable", "max_dependence"):
        sm = sens[mode]
        lines.append(
            f"| `{mode}` | {sm['chains_with_resolved_vertices']:,} | {sm['chains_with_internal_vertices']:,} | "
            f"{sm['unique_chain_signatures']:,} | {sm['connected_route_components']:,} | "
            f"**{sm['vertex_disjoint_independent_paths']:,}** | {sm['vertex_disjoint_all_chains_upper_bound']:,} | {sm['packing_exact']} |"
        )
    lines.append("")

    lines.append("### Top *Madār* / Bottleneck Concentrations (`conservative`)")
    lines.append("")
    lines.append("| Narrator | Distinct Reports | Distinct Chains | Distinct Books |")
    lines.append("|---|---:|---:|---:|")
    for b in sens["conservative"]["top_madar_bottlenecks"][:15]:
        lines.append(
            f"| {b['label']} (`{b['vertex']}`) | {b['distinct_reports']:,} | {b['distinct_chains']:,} | {b['distinct_books']} |"
        )
    lines.append("")

    lines.append("## 5. Programmatic Rijāl Survival Classification (100% of Chains)")
    lines.append("")
    lines.append("| Structural Bucket | Chain Count |")
    lines.append("|---|---:|")
    for bucket in (
        "unbroken_individually_attested",
        "conditional_only",
        "broken_by_rijal",
        "broken_by_gap",
    ):
        lines.append(f"| `{bucket}` | **{cc.get(bucket, 0):,}** |")
    lines.append("")

    if result["top_rijal_killers"]:
        lines.append("### Top Rijāl Chain-Breaking Transmitters")
        lines.append("")
        lines.append("| Narrator & Early Verdict | Chains Broken |")
        lines.append("|---|---:|")
        for row in result["top_rijal_killers"][:15]:
            lines.append(f"| {row['narrator_and_verdict']} | {row['chains_broken']:,} |")
        lines.append("")

    unbroken = result["chain_classification"]["unbroken_individually_attested"]
    lines.append(f"### Complete Verbatim List of `unbroken_individually_attested` Chains ({len(unbroken)})")
    lines.append("")
    if not unbroken:
        lines.append("_None._")
    else:
        for idx, item in enumerate(unbroken, 1):
            url = item.get("source_url") or ""
            loc = f"{item['source_book_id']} ({item.get('book_title_ar', '')}) v{item.get('volume')}:p{item.get('page_start')}"
            lines.append(
                f"{idx}. **`{item['chain_uid']}`** — {loc} · AH≤{item.get('compiler_death_ah')} · fam `{item['family_id']}`"
                + (f" · [source]({url})" if url else "")
            )
            lines.append(f"   - **Isnād:** {item['isnad_raw']}")
            if item.get("matn_snippet"):
                lines.append(f"   - **Matn:** {item['matn_snippet']}")
    lines.append("")

    lines.append("## 6. Top Narrative Families & Documentary Coupling")
    lines.append("")
    lines.append("| Fam | Reports | Chains | Earliest Stratum | Coupled? | Books | Representative Snippet |")
    lines.append("|---:|---:|---:|---|---|---|")
    for fam in result["top_narrative_families"][:25]:
        snip = fam["representative_snippet"][:90].replace("|", "/")
        lines.append(
            f"| {fam['family_id']} | {fam['report_count']} | {fam['chain_count']} | "
            f"{fam['earliest_stratum']} | {'YES' if fam['high_textual_coupling'] else 'no'} | "
            f"{','.join(fam['distinct_books'][:5])} | {snip} |"
        )
    lines.append("")
    return "\n".join(lines)


def write_sweep_outputs(
    result: dict[str, Any],
    *,
    output_dir: str | Path,
    topic_slug: str,
    date_tag: str | None = None,
    title: str | None = None,
) -> tuple[Path, Path]:
    """Write machine-readable JSON + Markdown census files."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    dtag = date_tag or dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d")
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", topic_slug).strip("-") or "sweep"
    json_path = out_dir / f"{safe_slug}-{dtag}.json"
    md_path = out_dir / f"{safe_slug}-{dtag}.md"

    json_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    md_path.write_text(render_sweep_markdown(result, title=title), encoding="utf-8")
    return json_path, md_path
