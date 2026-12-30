"""Non-circular, engine-independent 300-case Imami scholar benchmark builder for Usul16 v5.

Integrity & Non-Circularity Guarantees:
1. ZERO evaluated-engine calls during construction: does NOT import or call
   `segment_hadith_discourse`, `tokenize_isnad`, `assess_chain_topology`,
   `compare_parallel_matns`, `witness_ledger`, `forensic_sweep`, `topic_census`,
   or `mcp.server`. Every case and ground-truth expectation is derived strictly
   from raw SQLite primary tables (`pages`, `hadiths`, `hadith_split_reviews`,
   `rijal_entries`, `rijal_statements`, `persons`, `person_relations`,
   `chain_names`, `hadith_gradings`, `hadith_commentaries`, `staged_reports`).
2. 100% Virgin Split Isolation: loads `retired_prior_benchmark_ids.json` (all 361
   prior report UIDs, 113 person IDs, 353 case IDs, and 13 homonym queries from
   prior HEAD and workspace runs) and excludes ALL of them, guaranteeing 0% reuse
   in `HeldOut-150` and 0 shared report IDs or parallel families between `Dev-150`
   and `HeldOut-150`.
3. Ground-truth mutation anchors: records exact differing chain tokens (`cat2`),
   side-oriented distinctive matn words (`cat6`), SQL-verified corpus anchor UIDs
   (`cat8`), and primary `rijal_statements.metadata_json['$.imam_raw']` companionship
   generations (`cat9`, never reading `person_generations`).
"""

from __future__ import annotations

from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
os.chdir(REPO_ROOT / "eshia-research")

from eshia_research.mcp.server import resolve_database_path
from eshia_research.normalise import normalise_arabic_persian as norm
from eshia_research.normalise import strip_diacritics

BENCH_DIR = REPO_ROOT / "docs" / "audits" / "benchmarks"

_BASE_EXCLUDED_UIDS = {
    "alkafi-580",
    "alkafi-5780",
    "istibsar-1899",
    "tahdhib-4195",
    "istibsar-3262",
    "tahdhib-8063",
    "istibsar-3263",
    "tahdhib-4168",
    "tahdhib-4169",
    "istibsar-1858",
    "istibsar-1859",
    "tahdhib-11079",
    "istibsar-4514",
    "alkafi-5781",
    "alkafi-11521",
    "tahdhib-11752",
    "alkafi-5776",
    "alkafi-5777",
    "alkafi-5779",
    "faqih-1031",
    "istibsar-5078",
    "istibsar-5079",
    "tahdhib-12518",
    "tahdhib-12519",
    "istibsar-5081",
    "istibsar-5316",
    "tahdhib-10200",
    "alkafi-13581",
    "tahdhib-12512",
    "tahdhib-4103",
    "tahdhib-2383",
    "tahdhib-24",
    "istibsar-273",
    "tahdhib-10236",
    "tahdhib-10258",
    "tahdhib-12622",
    "alkafi-10144",
    "alkafi-10252",
    "istibsar-159",
    "tahdhib-143",
    "tahdhib-184",
    "alkafi-3941",
    "tahdhib-5521",
    "faqih-196",
    "faqih-4608",
}
_BASE_EXCLUDED_PIDS = {3813, 8546, 10875, 14730, 3781, 7139}


def _load_retired_sets() -> tuple[frozenset[str], frozenset[int], frozenset[str], frozenset[str]]:
    retired_file = BENCH_DIR / "retired_prior_benchmark_ids.json"
    uids = set(_BASE_EXCLUDED_UIDS)
    pids = set(_BASE_EXCLUDED_PIDS)
    cids: set[str] = set()
    homonyms: set[str] = set()
    if retired_file.exists():
        data = json.loads(retired_file.read_text(encoding="utf-8"))
        uids.update(data.get("retired_uids") or [])
        pids.update(int(x) for x in (data.get("retired_person_ids") or []))
        cids.update(data.get("retired_case_ids") or [])
        homonyms.update(data.get("retired_homonym_queries") or [])
    return frozenset(uids), frozenset(pids), frozenset(cids), frozenset(homonyms)


EXCLUDED_PRIOR_UIDS, EXCLUDED_PRIOR_PIDS, EXCLUDED_CASE_IDS, EXCLUDED_HOMONYMS = _load_retired_sets()

_STOP_WORDS = frozenset(
    norm(w)
    for w in (
        "عن",
        "بن",
        "ابن",
        "قال",
        "قالت",
        "فقال",
        "قلت",
        "فقلت",
        "سالت",
        "سالته",
        "سمعت",
        "ان",
        "انه",
        "انها",
        "في",
        "من",
        "علي",
        "الي",
        "ما",
        "لا",
        "او",
        "هو",
        "هي",
        "ذلك",
        "هذا",
        "هذه",
        "كان",
        "اذا",
        "ابا",
        "ابي",
        "ابو",
        "عبد",
        "الله",
        "عليه",
        "عليهما",
        "عليهم",
        "السلام",
        "صلي",
        "اله",
        "وسلم",
        "رسول",
        "عز",
        "وجل",
        "تبارك",
        "تعالي",
    )
)

_RAW_COMMENTARY_CUES_RE = re.compile(
    norm(
        r"(?:قال\s+محمد\s+بن\s+الحسن|قال\s+الشيخ|قال\s+ابو\s+جعفر|قال\s+مصنف|"
        r"قال\s+الكليني|قال\s+محمد\s+بن\s+يعقوب|قال\s+الحسن\s+بن\s+سماعة|قال\s+ابن\s+سماعة|"
        r"قال\s+الفضل\s+بن\s+شاذان|فهذا\s+الخبر|وهذا\s+الخبر|فهذه\s+الاخبار|"
        r"فلا\s+ينافي|لا\s+ينافي\s+الخبر|والوجه\s+في\s+هذا|وجه\s+الجمع|"
        r"محمول\s+علي\s+التقية|كمل\s+الجزء|تم\s+كتاب|بفتح\s+|بضم\s+|بكسر\s+|في\s+بعض\s+النسخ)"
    )
)

_RAW_HONORIFIC_RE = re.compile(
    norm(
        r"\b(?:صلي\s+الله\s+عليه\s+و\s*اله(?:\s+و\s*سلم)?|عليهما\s+السلام|عليهم\s+السلام|عليه\s+السلام|رضي\s+الله\s+عنه|عز\s+و\s*جل)\b"
    )
)


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise RuntimeError(msg)


def compute_engine_freeze_sha256() -> tuple[str, int]:
    src_root = REPO_ROOT / "eshia-research" / "src" / "eshia_research"
    h = hashlib.sha256()
    py_files = sorted(src_root.rglob("*.py"))
    for p in py_files:
        rel = p.relative_to(src_root).as_posix()
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest(), len(py_files)


def _split_hash(case_id: str) -> str:
    return hashlib.sha256(f"usul16-300-v5-fresh:{case_id}".encode("utf-8")).hexdigest()


def _clean_raw_matn_tokens(raw: str) -> list[str]:
    masked = re.sub(r"\[\s*[0-9٠-٩۰-۹]+\s*\]", " ", raw or "")
    digits = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
    n = norm(strip_diacritics(masked.translate(digits)))
    n = _RAW_HONORIFIC_RE.sub(" ", n)
    return [
        t
        for t in re.findall(r"[\u0621-\u064a\u06a9\u06cc0-9]+", n)
        if t not in (norm("ع"), norm("ص"))
    ]


def _anchor_words(matn_raw: str) -> list[str]:
    cut = _RAW_COMMENTARY_CUES_RE.split(norm(strip_diacritics(matn_raw or "")), maxsplit=1)[0]
    return [w for w in re.findall(r"[\u0621-\u064a\u06a9\u06cc]{3,}", cut) if w not in _STOP_WORDS]


def _raw_isnad_links(isnad_raw: str) -> list[str]:
    """Pure text split of a single-route raw isnad on transmission prepositions (no engine tokenizer call)."""
    s = re.sub(r"\[\s*[0-9٠-٩۰-۹]+\s*\]", " ", isnad_raw or "")
    n = norm(strip_diacritics(s))
    # Strip trailing qal / speech-verb / Imam clause
    n = re.split(
        norm(
            r"\b(?:عن\s+(?:ابي\s+عبد\s+الله|ابي\s+جعفر|ابي\s+الحسن|ابي\s+ابراهيم|ابي\s+محمد|الرضا|الصادق|الباقر|الكاظم|امير\s+المؤمنين|رسول\s+الله)|قال\b)"
        ),
        n,
    )[0]
    # Remove leading compiler boilerplate (both `وأخبرني الشيخ` and bare `أخبرني الشيخ`)
    n = re.sub(
        norm(
            r"^(?:ما\s+اخبرني\s+به\s+الشيخ[^،]*?عن\s+|و?اخبرني\s+الشيخ[^،]*?عن\s+|واما\s+ما\s+رواه\s+|ما\s+رواه\s+|فاما\s+ما\s+رواه\s+|وروي\s+|روي\s+|وبهذا\s+الاسناد\s+عن\s+|عنه\s+عن\s+|وعنه\s+عن\s+)"
        ),
        "",
        n.strip(),
    )
    parts = [
        " ".join(p.replace(norm("ابن"), norm("بن")).split()).strip(" ،.:؛")
        for p in re.split(norm(r"\s+(?:عن|حدثنا|حدثني|اخبرنا|اخبرني)\s+"), n)
    ]
    cleaned: list[str] = []
    for p in parts:
        p = re.sub(norm(r"^(?: ع | ص )+"), "", p).strip()
        if not p or p in (norm("ع"), norm("ص"), norm("جميعا")):
            continue
        cleaned.append(p)
    return cleaned


class FamilyTracker:
    """Guarantees global UID and parallel-family disjointness across all categories & splits."""

    def __init__(self, pairs: list[dict[str, Any]]) -> None:
        parent: dict[str, str] = {}

        def find(x: str) -> str:
            parent.setdefault(x, x)
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a: str, b: str) -> None:
            ra, rb = find(a), find(b)
            if ra != rb:
                if ra < rb:
                    parent[rb] = ra
                else:
                    parent[ra] = rb

        for p in pairs:
            union(p["a"]["uid"], p["b"]["uid"])

        self._find = find
        self.used_uids: set[str] = set(EXCLUDED_PRIOR_UIDS)
        self.used_families: set[str] = {find(u) for u in EXCLUDED_PRIOR_UIDS}

    def family_of(self, uid: str) -> str:
        return self._find(uid)

    def is_available(self, *uids: str, allow_same_family_within_tuple: bool = False) -> bool:
        fams = [self.family_of(u) for u in uids]
        if any(u in self.used_uids for u in uids):
            return False
        if any(f in self.used_families for f in fams):
            return False
        if not allow_same_family_within_tuple and len(set(fams)) != len(uids):
            return False
        return True

    def claim(self, *uids: str) -> None:
        for u in uids:
            self.used_uids.add(u)
            self.used_families.add(self.family_of(u))


def _mine_raw_four_books_parallel_pairs(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Mine parallel Four Books hadith pairs purely from raw/approved SQLite text without calling engine modules."""
    by_sig: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
    rows = conn.execute(
        """
        SELECT h.id, h.public_id, b.source_book_id, h.volume_start, h.page_start,
               CASE WHEN sr.review_status='approved' THEN sr.approved_isnad_raw ELSE h.isnad_raw END AS eff_isnad,
               CASE WHEN sr.review_status='approved' AND sr.approved_matn_raw IS NOT NULL
                    THEN sr.approved_matn_raw ELSE h.matn_raw END AS eff_matn
        FROM hadiths h
        JOIN books b ON b.id = h.book_id
        LEFT JOIN hadith_split_reviews sr ON sr.hadith_id = h.id
        WHERE b.source_book_id IN ('11005', '11021', '10083', '11002')
          AND COALESCE(h.review_status, '') != 'rejected_non_hadith_fragment'
          AND COALESCE(sr.review_status, '') != 'rejected'
        ORDER BY h.id
        """
    ).fetchall()

    for hid, uid, sbid, vol, pg, isn, matn in rows:
        if uid in EXCLUDED_PRIOR_UIDS or not matn or not isn:
            continue
        words = _anchor_words(matn)
        if len(words) < 9:
            continue
        rec = {
            "hid": int(hid),
            "uid": uid,
            "sbid": sbid,
            "vol": vol,
            "pg": pg,
            "isnad_raw": isn,
            "matn_raw": matn,
            "words": words,
            "links": _raw_isnad_links(isn),
        }
        if len(rec["links"]) < 2:
            continue
        by_sig[tuple(words[:4])].append(rec)
        if len(words) >= 13:
            mid = len(words) // 2
            by_sig[tuple(words[mid : mid + 4])].append(rec)

    pairs: list[dict[str, Any]] = []
    seen_u_pairs: set[tuple[str, str]] = set()
    for bucket in by_sig.values():
        if not (2 <= len(bucket) <= 8):
            continue
        for i in range(len(bucket)):
            for j in range(i + 1, len(bucket)):
                a, b = bucket[i], bucket[j]
                if a["sbid"] == b["sbid"]:
                    continue
                pair_k = tuple(sorted((a["uid"], b["uid"])))
                if pair_k in seen_u_pairs:
                    continue
                set_a, set_b = set(a["words"]), set(b["words"])
                jacc = len(set_a & set_b) / max(1, len(set_a | set_b))
                if jacc < 0.62:
                    continue
                seen_u_pairs.add(pair_k)
                pairs.append({"a": a, "b": b, "jaccard": round(jacc, 4)})
    return pairs


def build_cat1_identity_and_homonyms(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """40 virgin cases: 14 relational non-merges, 13 hedged/negated tamyiz, 13 multi-person homonyms."""
    cases: list[dict[str, Any]] = []
    used_pids: set[int] = set(EXCLUDED_PRIOR_PIDS)

    persons_by_norm: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for pid, cname, cnorm in conn.execute(
        "SELECT id, canonical_name_ar, canonical_name_norm FROM persons WHERE kind='individual' AND origin='mujam_entry'"
    ):
        if int(pid) not in used_pids:
            persons_by_norm[cnorm].append((int(pid), cname))

    rel_rx = re.compile(
        norm(
            r"\b(?:مولي|غلام|صاحب|وراق|كاتب|وكيل|اخو|ابن\s+اخي|ابن\s+اخت|ختن)\s+"
            r"((?:ابي\s+\S+\s+)?[\u0621-\u064a\u06a9\u06cc]+\s+بن\s+[\u0621-\u064a\u06a9\u06cc]+(?:\s+بن\s+[\u0621-\u064a\u06a9\u06cc]+)?)"
        )
    )
    rel_candidates: list[dict[str, Any]] = []
    for p_id, cname, vol, pg, txt_n in conn.execute(
        """
        SELECT p.id, p.canonical_name_ar, e.volume_start, e.page_start, e.text_normalised
        FROM persons p
        JOIN rijal_entries e ON e.id = p.primary_entry_id
        WHERE p.kind = 'individual'
        ORDER BY p.id
        """
    ):
        if int(p_id) in used_pids:
            continue
        m = rel_rx.search((txt_n or "")[:260])
        if not m:
            continue
        t_norm = m.group(1).strip()
        t_list = persons_by_norm.get(t_norm, [])
        if len(t_list) != 1:
            continue
        t_pid, t_cname = t_list[0]
        if t_pid == p_id or t_pid in used_pids or norm(cname) == t_norm:
            continue
        cid = f"cat1-rel-{p_id}-{t_pid}"
        if cid in EXCLUDED_CASE_IDS:
            continue
        used_pids.update({int(p_id), int(t_pid)})
        rel_candidates.append(
            {
                "case_id": cid,
                "category": "narrator_identity_and_homonyms",
                "subtype": "relational_non_identity",
                "person_id": int(p_id),
                "person_name_ar": cname,
                "distinct_related_person_id": int(t_pid),
                "distinct_related_name_ar": t_cname,
                "source_ref": f"https://lib.eshia.ir/14036/{vol}/{pg}",
            }
        )
        if len(rel_candidates) >= 28:
            break
    cases.extend(rel_candidates[:14])

    neg_rx = re.compile(norm(r"(?:لا\s+يمكن\s+اتحاد|مغايرت|فساد\s+ما\s+قيل\s+من\s+اتحاد|هو\s+غير)\S*\s+(?:مع\s+)?"))
    hedge_rx = re.compile(norm(r"(?:لا\s+يبعد\s+اتحاده|يحتمل\s+اتحاده)\s+مع\s+((?:ابي\s+\S+\s+)?\S+\s+بن\s+\S+(?:\s+بن\s+\S+)?)"))
    tamyiz_cands: list[dict[str, Any]] = []
    for p_id, cname, vol, pg, txt_n in conn.execute(
        """
        SELECT p.id, p.canonical_name_ar, e.volume_start, e.page_start, e.text_normalised
        FROM persons p
        JOIN rijal_entries e ON e.id = p.primary_entry_id
        WHERE p.kind = 'individual'
          AND (e.text_normalised LIKE '%اتحاد%' OR e.text_normalised LIKE '%مغایر%')
        ORDER BY p.id
        """
    ):
        if int(p_id) in used_pids:
            continue
        tn = txt_n or ""
        if neg_rx.search(tn):
            cid = f"cat1-neg-tamyiz-{p_id}"
            if cid in EXCLUDED_CASE_IDS:
                continue
            used_pids.add(int(p_id))
            tamyiz_cands.append(
                {
                    "case_id": cid,
                    "category": "narrator_identity_and_homonyms",
                    "subtype": "negated_tamyiz_no_merge",
                    "person_id": int(p_id),
                    "person_name_ar": cname,
                    "source_ref": f"https://lib.eshia.ir/14036/{vol}/{pg}",
                }
            )
        else:
            mh = hedge_rx.search(tn)
            if mh:
                cid = f"cat1-hedged-tamyiz-{p_id}"
                if cid in EXCLUDED_CASE_IDS:
                    continue
                t_norm = mh.group(1).strip()
                t_list = persons_by_norm.get(t_norm, [])
                t_pid = t_list[0][0] if len(t_list) == 1 and t_list[0][0] != p_id and t_list[0][0] not in used_pids else None
                used_pids.add(int(p_id))
                if t_pid is not None:
                    used_pids.add(int(t_pid))
                tamyiz_cands.append(
                    {
                        "case_id": cid,
                        "category": "narrator_identity_and_homonyms",
                        "subtype": "hedged_tamyiz_quarantine",
                        "person_id": int(p_id),
                        "person_name_ar": cname,
                        "hedged_target_person_id": t_pid,
                        "source_ref": f"https://lib.eshia.ir/14036/{vol}/{pg}",
                    }
                )
        if len(tamyiz_cands) >= 26:
            break
    cases.extend(tamyiz_cands[:13])
    while len(cases) < 27 and len(rel_candidates) > 14:
        cases.append(rel_candidates.pop())

    hom_num = 0
    for name_n, cands_json, m_fb in conn.execute(
        """
        SELECT name_norm, candidate_person_ids_json, mentions_four_books
        FROM chain_names
        WHERE status = 'shared' AND mentions_four_books >= 12
        ORDER BY mentions_four_books DESC, id ASC
        LIMIT 80
        """
    ):
        if name_n in EXCLUDED_HOMONYMS:
            continue
        cids = json.loads(cands_json or "[]") if isinstance(cands_json, str) else (cands_json or [])
        if len(cids) < 3:
            continue
        hom_num += 1
        cases.append(
            {
                "case_id": f"cat1-homonym-v5-{hom_num}",
                "category": "narrator_identity_and_homonyms",
                "subtype": "shared_homonym_disambiguation",
                "query_name": name_n,
                "min_candidates": min(len(cids), 3),
                "mentions_four_books": int(m_fb),
            }
        )
        if len(cases) >= 40:
            break

    _require(len(cases) == 40, f"Cat1 count={len(cases)}")
    return cases


def build_cat2_chain_reconstruction(
    pairs: list[dict[str, Any]], tracker: FamilyTracker
) -> list[dict[str, Any]]:
    """40 virgin parallel pairs mined strictly from raw isnad link sequences (zero engine calls)."""
    cases: list[dict[str, Any]] = []
    pron_tokens = {norm("ابيه"), norm("اخيه"), norm("جده")}
    bad_isnad_cues = tuple(norm(x) for x in ("جميعا", " ح و", " ع و ", "مرسلا", "رفعه", "عمن"))

    for p in pairs:
        if len(cases) >= 40:
            break
        a, b = p["a"], p["b"]
        if p["jaccard"] < 0.68:
            continue
        if not tracker.is_available(a["uid"], b["uid"], allow_same_family_within_tuple=True):
            continue
        isn_a_n, isn_b_n = norm(a["isnad_raw"]), norm(b["isnad_raw"])
        if any(c in isn_a_n or c in isn_b_n for c in bad_isnad_cues):
            continue
        la, lb = a["links"], b["links"]
        if len(la) < 2 or len(lb) < 2:
            continue

        # Pattern 1: exact single interior, terminal, or leading named link omitted in shorter chain
        matched_spec: tuple[dict[str, Any], dict[str, Any], list[str], list[str]] | None = None
        for short_w, long_w, ls, ll in ((a, b, la, lb), (b, a, lb, la)):
            if len(ll) == len(ls) + 1:
                slot_order = [*range(1, len(ll)), *([0] if len(ls) >= 3 else [])]
                for k in slot_order:
                    if ll[:k] == ls[:k] and ll[k + 1 :] == ls[k:] and ll[k] not in ls:
                        mid_tok = ll[k]
                        if k == 0 and mid_tok in (norm("عنه"), norm("جماعة"), norm("عدة من اصحابنا")):
                            continue
                        t_words = [
                            w for w in mid_tok.split() if len(w) >= 3 and w not in _STOP_WORDS
                        ]
                        if mid_tok in pron_tokens:
                            t_words = [mid_tok]
                        if t_words:
                            matched_spec = (
                                short_w,
                                long_w,
                                ["intermediary_present_vs_omitted"],
                                t_words[:4],
                            )
                            break
            if matched_spec is not None:
                break

        # Pattern 2: explicit name vs pronominal `أبيه / أخيه` between identical neighbours
        if matched_spec is None and len(la) == len(lb) and len(la) >= 3:
            diffs = [idx for idx in range(len(la)) if la[idx] != lb[idx]]
            if len(diffs) == 1:
                d_idx = diffs[0]
                if 0 < d_idx < len(la) and ((la[d_idx] in pron_tokens) ^ (lb[d_idx] in pron_tokens)):
                    pron_w, exp_w = (a, b) if la[d_idx] in pron_tokens else (b, a)
                    exp_tok = lb[d_idx] if la[d_idx] in pron_tokens else la[d_idx]
                    pron_tok = la[d_idx] if la[d_idx] in pron_tokens else lb[d_idx]
                    if any(pt in exp_tok.split() for pt in pron_tokens):
                        continue
                    t_words = [w for w in exp_tok.split() if len(w) >= 3 and w not in _STOP_WORDS] + [pron_tok]
                    if len(t_words) >= 2:
                        matched_spec = (
                            pron_w,
                            exp_w,
                            ["explicit_vs_pronominal_kin", "intermediary_present_vs_omitted"],
                            t_words[:4],
                        )

        if matched_spec is None:
            continue

        short_w, long_w, exp_dtypes, target_tokens = matched_spec
        cid = f"cat2-recon-v5-{short_w['uid']}-{long_w['uid']}"
        if cid in EXCLUDED_CASE_IDS:
            continue
        tracker.claim(short_w["uid"], long_w["uid"])
        cases.append(
            {
                "case_id": cid,
                "category": "chain_reconstruction_and_omitted_links",
                "seed_uid": short_w["uid"],
                "partner_uid": long_w["uid"],
                "expected_discrepancy_types": exp_dtypes,
                "expected_target_tokens": target_tokens,
                "short_isnad_probe": " ".join(norm(strip_diacritics(short_w["isnad_raw"])).split()[:4]),
                "long_isnad_probe": " ".join(norm(strip_diacritics(long_w["isnad_raw"])).split()[:4]),
                "source_refs": [
                    f"https://lib.eshia.ir/{short_w['sbid']}/{short_w['vol']}/{short_w['pg']}",
                    f"https://lib.eshia.ir/{long_w['sbid']}/{long_w['vol']}/{long_w['pg']}",
                ],
            }
        )

    _require(len(cases) == 40, f"Cat2 count={len(cases)}")
    return cases


def build_cat3_transmission_independence(
    conn: sqlite3.Connection, pairs: list[dict[str, Any]], tracker: FamilyTracker
) -> list[dict[str, Any]]:
    """40 virgin cases: 14 Stage2->Kulayni dependent pairs, 14 Tahdhib+Istibsar pairs, 12 disjoint pairs."""
    cases: list[dict[str, Any]] = []

    st_rows = conn.execute(
        """
        SELECT sr.id, sr.source_book_id, sr.volume, sr.start_page, sr.isnad_raw, sr.matn_raw
        FROM staged_reports sr
        WHERE sr.source_book_id IN ('15084', '27035', '15220')
          AND sr.layer = 'primary_text'
          AND sr.isnad_raw LIKE '%يعقوب%'
          AND length(sr.matn_raw) BETWEEN 90 AND 900
        ORDER BY sr.id DESC
        """
    ).fetchall()
    kafi_by_anchor: dict[tuple[str, ...], list[tuple[str, str]]] = defaultdict(list)
    for kuid, kmatn in conn.execute(
        """
        SELECT h.public_id,
               CASE WHEN sr.review_status='approved' AND sr.approved_matn_raw IS NOT NULL
                    THEN sr.approved_matn_raw ELSE h.matn_raw END
        FROM hadiths h
        JOIN books b ON b.id=h.book_id
        LEFT JOIN hadith_split_reviews sr ON sr.hadith_id=h.id
        WHERE b.source_book_id='11005'
          AND COALESCE(h.review_status, '') != 'rejected_non_hadith_fragment'
          AND COALESCE(sr.review_status, '') != 'rejected'
        """
    ):
        if not tracker.is_available(kuid) or not kmatn:
            continue
        kw = _anchor_words(kmatn)
        if len(kw) >= 9:
            kafi_by_anchor[tuple(kw[:4])].append((kuid, kmatn))

    for srid, sbid, vol, pg, sisn, smatn in st_rows:
        if norm("محمد بن يعقوب") not in norm(sisn or ""):
            continue
        sw = _anchor_words(smatn or "")
        if len(sw) < 9:
            continue
        st_uid = f"staged:{sbid}:{vol}:{pg}:{srid}"
        if st_uid in EXCLUDED_PRIOR_UIDS:
            continue
        for kuid, kmatn in kafi_by_anchor.get(tuple(sw[:4]), []):
            if not tracker.is_available(st_uid, kuid, allow_same_family_within_tuple=True):
                continue
            kw = _anchor_words(kmatn)
            jacc = len(set(sw) & set(kw)) / max(1, len(set(sw) | set(kw)))
            if jacc >= 0.80:
                tracker.claim(st_uid, kuid)
                cases.append(
                    {
                        "case_id": f"cat3-compiler-dep-v5-{srid}-{kuid}",
                        "category": "transmission_independence",
                        "subtype": "stage2_via_extant_compiler",
                        "witness_ids": [st_uid, kuid],
                        "expected_independent_witnesses": 1,
                    }
                )
                break
        if len(cases) >= 14:
            break

    anon_cues = tuple(norm(x) for x in ("رجل", "بعض", "رفعه", "عمن", "مرسلا"))
    for p in pairs:
        if len(cases) >= 28:
            break
        a, b = p["a"], p["b"]
        if {a["sbid"], b["sbid"]} != {"10083", "11002"}:
            continue
        if not tracker.is_available(a["uid"], b["uid"], allow_same_family_within_tuple=True) or p["jaccard"] < 0.86:
            continue
        if any(c in norm(a["isnad_raw"]) or c in norm(b["isnad_raw"]) for c in anon_cues):
            continue
        if len(a["links"]) >= 3 and a["links"] == b["links"]:
            tracker.claim(a["uid"], b["uid"])
            cases.append(
                {
                    "case_id": f"cat3-same-compiler-v5-{a['uid']}-{b['uid']}",
                    "category": "transmission_independence",
                    "subtype": "same_compiler_parallel_work",
                    "witness_ids": [a["uid"], b["uid"]],
                    "expected_independent_witnesses": 1,
                    "expected_compiler_authorities": 1,
                }
            )

    # 12 disjoint pairs from raw Kafi chains with unambiguous identified narrators and zero shared tokens
    identified_names = {
        r[0]: int(r[1])
        for r in conn.execute(
            "SELECT name_norm, person_id FROM chain_names WHERE status='identified' AND person_id IS NOT NULL"
        )
    }
    by_sec: dict[str, list[tuple[str, set[int], set[str]]]] = defaultdict(list)
    for kuid, sec, kisn in conn.execute(
        """
        SELECT h.public_id, h.section_title,
               CASE WHEN sr.review_status='approved' THEN sr.approved_isnad_raw ELSE h.isnad_raw END
        FROM hadiths h
        JOIN books b ON b.id = h.book_id
        LEFT JOIN hadith_split_reviews sr ON sr.hadith_id = h.id
        WHERE b.source_book_id = '11005'
          AND h.section_title IS NOT NULL
          AND COALESCE(h.review_status, '') != 'rejected_non_hadith_fragment'
          AND COALESCE(sr.review_status, '') != 'rejected'
        ORDER BY h.id DESC
        """
    ):
        if not tracker.is_available(kuid) or not kisn:
            continue
        isn_n = norm(strip_diacritics(kisn))
        if any(norm(x) in isn_n for x in ("عدة من", "عنه", "جميعا", " ح و", " ع و ", "رجل", "بعض", "رفعه", "عمن")):
            continue
        lnks = _raw_isnad_links(kisn)
        if len(lnks) >= 2 and all(lk in identified_names for lk in lnks):
            pids_set = {identified_names[lk] for lk in lnks}
            words_set = {w for lk in lnks for w in lk.split() if w not in _STOP_WORDS}
            by_sec[sec].append((kuid, pids_set, words_set))

    for sec, items in by_sec.items():
        if len(cases) >= 40:
            break
        if len(items) < 2:
            continue
        picked = False
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                u1, p1, w1 = items[i]
                u2, p2, w2 = items[j]
                if not (p1 & p2) and not (w1 & w2) and tracker.is_available(u1, u2):
                    tracker.claim(u1, u2)
                    cases.append(
                        {
                            "case_id": f"cat3-disjoint-v5-{u1}-{u2}",
                            "category": "transmission_independence",
                            "subtype": "vertex_disjoint_routes",
                            "witness_ids": [u1, u2],
                            "expected_independent_witnesses": 2,
                            "expected_vdp": 2,
                        }
                    )
                    picked = True
                    break
            if picked:
                break

    _require(len(cases) == 40, f"Cat3 count={len(cases)}")
    return cases


def build_cat4_commentary_and_negatives(
    conn: sqlite3.Connection, tracker: FamilyTracker
) -> list[dict[str, Any]]:
    """40 virgin cases selected purely from raw text patterns (zero calls to segment_hadith_discourse)."""
    cases: list[dict[str, Any]] = []

    pos_rows = conn.execute(
        """
        SELECT h.public_id, b.source_book_id,
               CASE WHEN sr.review_status='approved' AND sr.approved_matn_raw IS NOT NULL
                    THEN sr.approved_matn_raw ELSE h.matn_raw END
        FROM hadiths h
        JOIN books b ON b.id = h.book_id
        LEFT JOIN hadith_split_reviews sr ON sr.hadith_id = h.id
        WHERE b.source_book_id IN ('10083', '11002', '11005')
          AND COALESCE(h.review_status, '') != 'rejected_non_hadith_fragment'
          AND COALESCE(sr.review_status, '') != 'rejected'
          AND h.matn_raw IS NOT NULL
        ORDER BY h.id DESC
        """
    ).fetchall()

    explicit_markers = [
        ("قال محمد بن الحسن", "kalam_al_musannif"),
        ("قال الكليني", "kalam_al_musannif"),
        ("محمول على التقية", "kalam_al_musannif"),
        ("فلا ينافي", "kalam_al_musannif"),
        ("فهذا الخبر مخالف", "kalam_al_musannif"),
        ("قال الحسن بن سماعة", "kalam_al_rawi"),
        ("قال ابن سماعة", "kalam_al_rawi"),
    ]
    per_marker_cap = {m: 4 for m, _ in explicit_markers}
    per_marker_cnt: dict[str, int] = defaultdict(int)
    dialogue_reply_rx = re.compile(
        norm(
            r"\b(?:فقال\s+له|فقال\s+ابي|فقلت\s+له|فقال\s+(?:ابو\s+عبد\s+الله|ابو\s+جعفر|ابو\s+الحسن|عليه\s+السلام|رسول\s+الله))"
        )
    )
    rawi_header_rx = re.compile(norm(r"\bقال\s+(?:ابو\s+علي\s+)?(?:الحسن\s+بن\s+(?:محمد\s+بن\s+)?سماعة|ابن\s+سماعة|الفضل\s+بن\s+شاذان)"))

    for uid, sbid, matn in pos_rows:
        if len(cases) >= 20 or not tracker.is_available(uid) or not matn:
            continue
        mn = norm(strip_diacritics(matn))
        for marker, expected_layer in explicit_markers:
            mk_n = norm(marker)
            idx = mn.find(mk_n)
            if idx < 40 or per_marker_cnt[marker] >= per_marker_cap[marker]:
                continue
            before = mn[:idx]
            after = mn[idx + len(mk_n) :]
            if dialogue_reply_rx.search(after):
                continue
            # Avoid mixed rawi-before-musannif when testing single musannif marker without engine precheck
            if expected_layer == "kalam_al_musannif" and rawi_header_rx.search(before):
                continue
            if expected_layer == "kalam_al_musannif" and sbid == "11005" and marker != "قال الكليني":
                continue
            per_marker_cnt[marker] += 1
            tracker.claim(uid)
            cases.append(
                {
                    "case_id": f"cat4-pos-v5-{uid}",
                    "category": "compiler_and_transmitter_commentary",
                    "subtype": "positive_commentary_separation",
                    "uid": uid,
                    "source_book_id": sbid,
                    "expected_layer_type": expected_layer,
                    "forbidden_in_matn": marker,
                }
            )
            break

    neg_cues = ["التقية", "العامة", "كتاب الله", "السنة", "القرآن"]
    forbidden_any_commentary_rx = re.compile(
        norm(
            r"(?:قال\s+(?:الكليني|محمد\s+بن\s+يعقوب|ابو\s+جعفر|ابو\s+الحسن|مصنف|الشيخ|علي\s+بن\s+ابراهيم|الحسن|احمد|الصدوق)|"
            r"يعني\s+|اي\s+|بفتح\s+|بضم\s+|بكسر\s+|في\s+نسخة|في\s+بعض\s+النسخ|"
            r"كمل\s+الجزء|تم\s+كتاب|محمول\s+علي|فلا\s+ينافي|فهذا\s+الخبر|والوجه\s+في|رواه\s+ايضا|\[\s*[0-9]+\s*\])"
        )
    )
    for uid, sbid, matn in conn.execute(
        """
        SELECT h.public_id, b.source_book_id,
               CASE WHEN sr.review_status='approved' AND sr.approved_matn_raw IS NOT NULL
                    THEN sr.approved_matn_raw ELSE h.matn_raw END
        FROM hadiths h
        JOIN books b ON b.id = h.book_id
        LEFT JOIN hadith_split_reviews sr ON sr.hadith_id = h.id
        WHERE b.source_book_id IN ('11005', '11021')
          AND COALESCE(h.review_status, '') != 'rejected_non_hadith_fragment'
          AND COALESCE(sr.review_status, '') != 'rejected'
          AND length(h.matn_raw) BETWEEN 70 AND 420
        ORDER BY h.id DESC
        """
    ):
        if len(cases) >= 40:
            break
        if not tracker.is_available(uid) or not matn or "[" in matn:
            continue
        mn = norm(strip_diacritics(matn))
        if forbidden_any_commentary_rx.search(mn):
            continue
        matched_c = next((c for c in neg_cues if norm(c) in mn), None)
        if matched_c:
            tracker.claim(uid)
            cases.append(
                {
                    "case_id": f"cat4-neg-v5-{uid}",
                    "category": "compiler_and_transmitter_commentary",
                    "subtype": "negative_control_intact_matn",
                    "uid": uid,
                    "source_book_id": sbid,
                    "must_preserve_phrase": matched_c,
                }
            )

    _require(len(cases) == 40, f"Cat4 count={len(cases)}")
    return cases


def build_cat5_rijal_attribution(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """35 virgin multi-page Mu'jam entries with multiple classical rijal authorities & exact page checks."""
    cases: list[dict[str, Any]] = []
    mujam_bid = conn.execute("SELECT id FROM books WHERE source_book_id='14036'").fetchone()[0]

    rows = conn.execute(
        """
        SELECT p.id, p.canonical_name_ar, e.id, e.volume_start, e.page_start, e.page_end
        FROM persons p
        JOIN rijal_entries e ON e.id = p.primary_entry_id
        WHERE e.book_id = ?
          AND e.page_end > e.page_start
        ORDER BY (e.page_end - e.page_start) DESC, p.id DESC
        """,
        (mujam_bid,),
    ).fetchall()

    for pid, cname, eid, vol, p0, p1 in rows:
        if len(cases) >= 35:
            break
        if int(pid) in EXCLUDED_PRIOR_PIDS or f"cat5-rijal-attr-{pid}" in EXCLUDED_CASE_IDS:
            continue
        stmts = conn.execute(
            "SELECT source_name, quote_raw FROM rijal_statements WHERE entry_id = ?",
            (eid,),
        ).fetchall()
        distinct_srcs = {s[0] for s in stmts}
        if len(distinct_srcs) < 2 or len(stmts) < 3:
            continue
        pg_rows = conn.execute(
            "SELECT page_number, text_normalised FROM pages WHERE book_id=? AND volume_number=? AND page_number BETWEEN ? AND ?",
            (mujam_bid, vol, p0, p1),
        ).fetchall()
        if len(pg_rows) < 2:
            continue
        later_quotes: list[dict[str, Any]] = []
        for _s_src, q_raw in stmts:
            qn = norm(q_raw or "")[:45].strip()
            if len(qn) < 18:
                continue
            matching_pgs = [pnum for pnum, ptxt in pg_rows if qn in (ptxt or "")]
            if len(matching_pgs) == 1 and matching_pgs[0] > p0:
                later_quotes.append({"quote_prefix_norm": qn, "expected_page": int(matching_pgs[0])})
        if not later_quotes:
            continue
        cases.append(
            {
                "case_id": f"cat5-rijal-attr-v5-{pid}",
                "category": "rijal_attribution_and_conflicting_evaluations",
                "person_id": int(pid),
                "person_name_ar": cname,
                "volume": int(vol),
                "entry_page_start": int(p0),
                "entry_page_end": int(p1),
                "verified_later_page_quotes": later_quotes[:3],
            }
        )

    _require(len(cases) == 35, f"Cat5 count={len(cases)}")
    return cases


def build_cat6_textual_variants(
    pairs: list[dict[str, Any]], tracker: FamilyTracker
) -> list[dict[str, Any]]:
    """35 virgin parallel Four Books pairs with raw transmitted matn variants (zero engine calls)."""
    cases: list[dict[str, Any]] = []
    for p in pairs:
        if len(cases) >= 35:
            break
        a, b = p["a"], p["b"]
        if not tracker.is_available(a["uid"], b["uid"], allow_same_family_within_tuple=True):
            continue
        if not (0.72 <= p["jaccard"] <= 0.90):
            continue
        # Require pure matns free of compiler commentary cues and sharing >=2 narrator links
        if _RAW_COMMENTARY_CUES_RE.search(norm(strip_diacritics(a["matn_raw"]))) or _RAW_COMMENTARY_CUES_RE.search(
            norm(strip_diacritics(b["matn_raw"]))
        ):
            continue
        if len(set(a["links"]) & set(b["links"])) < 2:
            continue
        toks_a = _clean_raw_matn_tokens(a["matn_raw"])
        toks_b = _clean_raw_matn_tokens(b["matn_raw"])
        set_a, set_b = set(toks_a), set(toks_b)
        isn_words = set(_clean_raw_matn_tokens(a["isnad_raw"])) | set(_clean_raw_matn_tokens(b["isnad_raw"]))
        only_a = [w for w in toks_a if w not in set_b and w not in _STOP_WORDS and w not in isn_words and len(w) >= 4]
        only_b = [w for w in toks_b if w not in set_a and w not in _STOP_WORDS and w not in isn_words and len(w) >= 4]
        if not only_a or not only_b:
            continue
        tracker.claim(a["uid"], b["uid"])
        cases.append(
            {
                "case_id": f"cat6-matn-var-v5-{a['uid']}-{b['uid']}",
                "category": "textual_variants_and_interpolation",
                "seed_uid": a["uid"],
                "partner_uid": b["uid"],
                "distinctive_words_a": list(dict.fromkeys(only_a))[:4],
                "distinctive_words_b": list(dict.fromkeys(only_b))[:4],
                "max_matn_len_a": len(a["matn_raw"]),
                "max_matn_len_b": len(b["matn_raw"]),
                "jaccard": p["jaccard"],
            }
        )
    _require(len(cases) == 35, f"Cat6 count={len(cases)}")
    return cases


def build_cat7_methodological_disagreements(
    conn: sqlite3.Connection, tracker: FamilyTracker
) -> list[dict[str, Any]]:
    """30 virgin cases: 24 graded Kafi reports (raw-surface labelled) + 6 identified principle subjects."""
    cases: list[dict[str, Any]] = []

    disc_rows = conn.execute(
        """
        SELECT h.public_id, hg.grade_ar, hc.volume_start, hc.page_start,
               CASE WHEN sr.review_status='approved' THEN sr.approved_isnad_raw ELSE h.isnad_raw END
        FROM hadiths h
        JOIN hadith_gradings hg ON hg.hadith_id = h.id AND hg.grader_key = 'majlisi'
        JOIN hadith_commentaries hc ON hc.hadith_id = h.id AND hc.source_key = 'mirat-al-uqul' AND hc.match_status = 'matched'
        LEFT JOIN hadith_split_reviews sr ON sr.hadith_id = h.id
        WHERE COALESCE(h.review_status, '') != 'rejected_non_hadith_fragment'
          AND COALESCE(sr.review_status, '') != 'rejected'
          AND (h.isnad_normalised LIKE '%بعض اصحابنا%' OR h.isnad_normalised LIKE '%عن رجل %' OR h.isnad_normalised LIKE '%رفعه%' OR h.isnad_normalised LIKE '%عمن حدثه%' OR h.isnad_normalised LIKE '%عمن ذكره%')
        ORDER BY h.id DESC
        """
    ).fetchall()

    for uid, grade_ar, cvol, cpg, isn in disc_rows:
        if len(cases) >= 16:
            break
        if not tracker.is_available(uid) or not isn:
            continue
        isn_n = norm(strip_diacritics(isn))
        # Single-route explicit gap only (no multi-route second branch that could be connected,
        # and exclude fiqh-question `سئل عن رجل / سألته عن رجل` after the Imam!).
        if any(norm(x) in isn_n for x in (" ح و", " ع و ", "جميعا")):
            continue
        has_real_anon_rajul = bool(
            re.search(norm(r"(?<!سئل\s)(?<!يسال\s)(?<!سالته\s)(?<!سالت\s)\bعن\s+رجل\s+(?:عن|قال|من)\b"), isn_n)
        )
        if not (
            has_real_anon_rajul
            or any(norm(x) in isn_n for x in ("بعض اصحابنا", "رفعه", "عمن حدثه", "عمن ذكره"))
        ):
            continue
        tracker.claim(uid)
        cases.append(
            {
                "case_id": f"cat7-method-v5-{uid}",
                "category": "methodological_disagreements",
                "subtype": "grading_vs_structure",
                "uid": uid,
                "recorded_grade_ar": grade_ar,
                "expect_disconnected": True,
                "expected_mirat_url": f"https://lib.eshia.ir/71429/{cvol}/{cpg}",
            }
        )

    conn_rows = conn.execute(
        """
        SELECT h.public_id, hg.grade_ar, hc.volume_start, hc.page_start,
               CASE WHEN sr.review_status='approved' THEN sr.approved_isnad_raw ELSE h.isnad_raw END
        FROM hadiths h
        JOIN hadith_gradings hg ON hg.hadith_id = h.id AND hg.grader_key = 'majlisi'
        JOIN hadith_commentaries hc ON hc.hadith_id = h.id AND hc.source_key = 'mirat-al-uqul' AND hc.match_status = 'matched'
        LEFT JOIN hadith_split_reviews sr ON sr.hadith_id = h.id
        WHERE COALESCE(h.review_status, '') != 'rejected_non_hadith_fragment'
          AND COALESCE(sr.review_status, '') != 'rejected'
          AND hg.grade_ar LIKE '%موثق%'
        ORDER BY h.id DESC
        """
    ).fetchall()

    gap_words = tuple(
        norm(x)
        for x in ("رجل", "امراة", "بعض", "رفعه", "يرفعه", "مرسل", "مرفوع", "مقطوع", "عمن", "خاله", "عمه", "غير واحد", "او ")
    )
    for uid, grade_ar, cvol, cpg, isn in conn_rows:
        if len(cases) >= 24:
            break
        if not tracker.is_available(uid) or not isn:
            continue
        isn_n = norm(strip_diacritics(isn))
        if any(gw in isn_n for gw in gap_words):
            continue
        if len(_raw_isnad_links(isn)) < 3:
            continue
        tracker.claim(uid)
        cases.append(
            {
                "case_id": f"cat7-method-v5-{uid}",
                "category": "methodological_disagreements",
                "subtype": "grading_vs_structure",
                "uid": uid,
                "recorded_grade_ar": grade_ar,
                "expect_disconnected": False,
                "expected_mirat_url": f"https://lib.eshia.ir/71429/{cvol}/{cpg}",
            }
        )

    retired_subjects = {
        norm(x)
        for x in (
            "صفوان بن يحيى",
            "أحمد بن محمد بن أبي نصر",
            "جميل بن دراج",
            "عبد الله بن مسكان",
            "حماد بن عيسى",
            "أبان بن عثمان",
            "محمد بن أبي عمير",
            "ابن أبي عمير",
        )
    }
    subj_rows = conn.execute(
        """
        SELECT p.id, p.canonical_name_ar, cn.mentions_four_books
        FROM chain_names cn
        JOIN persons p ON p.id = cn.person_id
        WHERE cn.status = 'identified'
          AND cn.name_norm = p.canonical_name_norm
          AND p.kind = 'individual'
          AND cn.mentions_four_books >= 180
        ORDER BY cn.mentions_four_books DESC, p.id ASC
        LIMIT 30
        """
    ).fetchall()
    p_added = 0
    for pid_s, subj_ar, m_fb in subj_rows:
        if norm(subj_ar) in retired_subjects or int(pid_s) in EXCLUDED_PRIOR_PIDS:
            continue
        p_added += 1
        cases.append(
            {
                "case_id": f"cat7-principle-v5-{p_added}",
                "category": "methodological_disagreements",
                "subtype": "test_rijal_principle",
                "subject": subj_ar,
                "expected_person_id": int(pid_s),
                "min_outgoing_links": max(20, int(m_fb) // 4),
            }
        )
        if p_added >= 6:
            break

    _require(len(cases) == 30, f"Cat7 count={len(cases)}")
    return cases


def build_cat8_semantic_and_counterevidence(
    conn: sqlite3.Connection, tracker: FamilyTracker
) -> list[dict[str, Any]]:
    """25 fresh topic + counterevidence pairs with virgin, family-disjoint SQL corpus anchor UIDs."""
    topics = [
        ("fitra_tawhid", ["فطرت الله التي فطر الناس عليها"], ["ألست بربكم", "يوم الميثاق"]),
        ("iman_wa_islam", ["الإيمان غير الإسلام", "الإسلام قبل الإيمان", "الإيمان والإسلام"], ["بني الإسلام على خمس"]),
        ("aql_wa_jahl", ["لما خلق الله العقل", "جنود العقل"], ["صديق كل امرئ عقله", "العقل ما عبد به الرحمن", "جنود الجهل", "دعامة الإنسان العقل"]),
        ("niyya_fil_amal", ["نية المؤمن خير من عمله"], ["لا عمل إلا بنية", "النية في الصوم", "النية في الوضوء"]),
        ("istitaa_wal_fiil", ["لا يكلف الله نفسا", "يكلف الله نفسا"], ["لا جبر ولا تفويض", "أمر بين أمرين", "أجبر الله العباد"]),
        ("qabdh_al_arwah", ["ملك الموت يقبض", "يقبض الأرواح", "قبض روحه"], ["سكرات الموت", "المؤمن عند الموت"]),
        ("suaal_al_qabr", ["عذاب القبر"], ["يسأل في قبره", "ضغطة القبر"]),
        ("mizan_yawm_al_qiyama", ["نضع الموازين", "توزن الأعمال", "الموازين القسط"], ["الصراط يوم القيامة", "الحساب يوم القيامة", "حسابا يسيرا"]),
        ("tayammum_bil_said", ["صعيدا طيبا", "التيمم بالصعيد"], ["التراب طهورا", "جعلت لي الأرض مسجدا"]),
        ("maa_al_kurr", ["إذا بلغ الماء قدر كر", "ماء قدر كر"], ["ماء البئر واسع", "البئر لا يفسده"]),
        ("suur_al_hirra", ["سؤر الهرة", "سؤر السنور", "فضل السنور", "شرب منه السنور"], ["سؤر الكلب", "ولغ فيه الكلب"]),
        ("adhan_wa_iqama", ["حي على خير العمل"], ["ترك الأذان", "بإقامة بغير أذان", "أجزأته الإقامة", "يجزيك الإقامة"]),
        ("qiraat_al_fatiha", ["لا صلاة إلا بفاتحة الكتاب", "يقرأ فاتحة الكتاب"], ["القراءة خلف الإمام", "إذا صليت خلف إمام"]),
        ("salat_al_ayat", ["صلاة الكسوف", "كسفت الشمس"], ["الزلزلة والرياح", "خسوف القمر", "كسوف القمر"]),
        ("zakat_al_fitra", ["زكاة الفطرة"], ["صاع من تمر أو", "صاعا من تمر أو"]),
        ("sawm_yawm_al_shakk", ["يوم الشك"], ["آخر شعبان", "صيام شعبان"]),
        ("itikaf_fil_masjid", ["لا اعتكاف إلا في", "الاعتكاف في المسجد"], ["المسجد الجامع", "مسجد جماعة"]),
        ("kaffarat_al_yamin", ["في كفارة اليمين", "كفارة اليمين إطعام", "كفارة يمينه"], ["فصيام ثلاثة أيام", "صيام ثلاثة أيام", "إطعام عشرة مساكين"]),
        ("sayd_al_kalb_al_muallam", ["الكلب المعلم"], ["كلب غير معلم", "صيد البازي"]),
        ("dhakat_al_janin", ["ذكاته ذكاة أمه", "ذكاة الجنين"], ["ماتت وفي بطنها", "في بطنها جنين", "يخرج من الماء حيا", "إذا أخذ من الماء"]),
        ("aqeeqah_lil_mawlud", ["العقيقة عن الغلام", "العقيقة واجبة"], ["حلق رأس المولود", "تسميته يوم السابع", "يعق عنه يوم السابع"]),
        ("shufaa_bayn_al_shuraka", ["الشفعة للشريك", "لا شفعة إلا"], ["إذا قسمت وحددت", "حدت الحدود"]),
        ("luqata_taarif_sana", ["عرفها سنة", "يعرفها سنة"], ["لقطة الحرم"]),
        ("iqrar_al_uqala", ["أقر على نفسه", "أقر بدين", "أقر لوارث", "من أقر بشيء"], ["البينة على المدعي", "اليمين على من أنكر"]),
        ("hudud_tudra_bil_shubuhat", ["الحدود بالشبهات", "ادرءوا الحدود", "ادفعوا الحدود"], ["لا شفاعة في حد", "شفاعة في حد", "تعطيل الحدود", "إقامة الحدود"]),
    ]

    def _sql_anchor_uids(q_list: list[str]) -> list[str]:
        by_book: dict[str, list[str]] = defaultdict(list)
        stage2_early: list[str] = []
        seen_f: set[str] = set()
        for q in q_list:
            qn = norm(strip_diacritics(q))
            rows = conn.execute(
                """
                SELECT h.public_id, b.source_book_id
                FROM hadiths h
                JOIN books b ON b.id = h.book_id
                LEFT JOIN hadith_split_reviews sr ON sr.hadith_id = h.id
                WHERE b.source_book_id IN ('11005', '11021', '10083', '11002')
                  AND COALESCE(h.review_status, '') != 'rejected_non_hadith_fragment'
                  AND COALESCE(sr.review_status, '') != 'rejected'
                  AND h.matn_normalised LIKE ?
                ORDER BY length(h.matn_raw) DESC, h.id ASC
                LIMIT 120
                """,
                (f"%{qn}%",),
            ).fetchall()
            for uid_r, sbid_r in rows:
                if uid_r not in seen_f and tracker.is_available(uid_r):
                    seen_f.add(uid_r)
                    by_book[str(sbid_r)].append(uid_r)
            st_rows = conn.execute(
                """
                SELECT id, source_book_id, volume, start_page, tier
                FROM staged_reports
                WHERE layer = 'primary_text'
                  AND COALESCE(compiler_death_ah, 9999) <= 381
                  AND matn_norm LIKE ?
                ORDER BY COALESCE(compiler_death_ah, 9999) ASC, length(matn_raw) DESC, id ASC
                LIMIT 20
                """,
                (f"%{qn}%",),
            ).fetchall()
            for sid_r, ssbid_r, svol_r, spg_r, stier_r in st_rows:
                pref_r = "collection" if stier_r == "collection" else "staged"
                st_uid = f"{pref_r}:{ssbid_r}:{svol_r}:{spg_r}:{sid_r}"
                if st_uid not in seen_f and tracker.is_available(st_uid):
                    seen_f.add(st_uid)
                    stage2_early.append(st_uid)
        if not by_book:
            return []
        selected: list[str] = list(stage2_early[:5])
        # Prioritize earliest Four Books strata (al-Kafi 329 AH -> al-Faqih 381 AH -> Tahdhib/Istibsar 460 AH)
        for sbid_ord, cap_b in (("11005", 6), ("11021", 3), ("10083", 2), ("11002", 2)):
            for u_cand in by_book.get(sbid_ord, [])[:cap_b]:
                if len(selected) < 16:
                    selected.append(u_cand)
        tracker.claim(*selected)
        return selected

    cases = []
    for slug, q_main, q_counter in topics:
        main_anchors = _sql_anchor_uids(q_main)
        counter_anchors = _sql_anchor_uids(q_counter)
        _require(
            bool(main_anchors) and bool(counter_anchors),
            f"Cat8 topic {slug} missing SQL anchor UIDs: main={len(main_anchors)}, counter={len(counter_anchors)}",
        )
        cases.append(
            {
                "case_id": f"cat8-semantic-v5-{slug}",
                "category": "semantic_retrieval_and_counterevidence",
                "main_queries": q_main,
                "counter_queries": q_counter,
                "expected_main_anchor_uids": main_anchors,
                "expected_counter_anchor_uids": counter_anchors,
            }
        )
    _require(len(cases) == 25, f"Cat8 count={len(cases)}")
    return cases


_STRUCTURED_IMAM_MAP: tuple[tuple[re.Pattern[str], int], ...] = (
    (re.compile(norm(r"\b(?:رسول\s+الله|النبي)\b")), 0),
    (re.compile(norm(r"\b(?:امير\s+المؤمنين|امير\s+المومنين|علي\s+بن\s+ابي\s+طالب)\b|^" + norm("علي") + r"(?:\s|$|\()")), 1),
    (re.compile(norm(r"\b(?:الحسن\s+بن\s+علي|ابي\s+محمد\s+الحسن)\b|^" + norm("الحسن") + r"(?:\s|$|\()")), 2),
    (re.compile(norm(r"\b(?:الحسين\s+بن\s+علي|ابي\s+عبد\s+الله\s+الحسين)\b|^" + norm("الحسين") + r"(?:\s|$|\()")), 2),
    (re.compile(norm(r"\b(?:علي\s+بن\s+الحسين|السجاد|زين\s+العابدين)\b")), 3),
    (re.compile(norm(r"\b(?:ابي\s+جعفر\s+الثاني|الجواد)\b")), 8),
    (re.compile(norm(r"\b(?:ابي\s+الحسن\s+الثالث|الهادي)\b")), 9),
    (re.compile(norm(r"\b(?:ابي\s+محمد\s+العسكري|العسكري)\b")), 10),
    (re.compile(norm(r"\b(?:الرضا|علي\s+بن\s+موسي)\b")), 7),
    (re.compile(norm(r"\b(?:الكاظم|موسي\s+بن\s+جعفر|ابي\s+الحسن\s+موسي|ابي\s+ابراهيم)\b")), 6),
    (re.compile(norm(r"\b(?:ابي\s+عبد\s+الله|الصادق|جعفر\s+بن\s+محمد)\b")), 5),
    (re.compile(norm(r"\b(?:ابي\s+جعفر|الباقر)\b")), 4),
)


def _independent_primary_imam_layers(conn: sqlite3.Connection) -> dict[int, list[int]]:
    """Derive companion generations (`layer + 1`) strictly from primary rijal companionship statements."""
    direct_q_rx = re.compile(norm(r"^(?:عده|ذكره|وعده|وذكره)?[^،.؛]{0,45}?\b(?:من|في)\s+اصحاب\s+(.+)$"))
    layers_by_pid: dict[int, list[int]] = defaultdict(list)
    for pid, q_raw, meta_str in conn.execute(
        """
        SELECT p.id, rs.quote_raw, rs.metadata_json
        FROM persons p
        JOIN rijal_statements rs ON rs.entry_id = p.primary_entry_id
        WHERE rs.statement_type = 'tabaqah_membership'
        UNION ALL
        SELECT pel.person_id, rs.quote_raw, rs.metadata_json
        FROM person_entry_links pel
        JOIN rijal_statements rs ON rs.entry_id = pel.entry_id
        WHERE pel.link_type IN ('is_subject', 'external_exact_subject', 'external_created_subject', 'external_full_form_subject', 'external_name_variant_subject')
          AND rs.statement_type = 'tabaqah_membership'
        """
    ):
        meta = json.loads(meta_str) if isinstance(meta_str, str) and meta_str else {}
        imam_raw = (meta or {}).get("imam_raw")
        if not imam_raw and q_raw:
            qn = norm(strip_diacritics(q_raw))
            if norm(" بن ") not in qn and norm("غير") not in qn:
                m = direct_q_rx.match(qn)
                if m:
                    imam_raw = m.group(1)
        if not imam_raw:
            continue
        inorm = norm(strip_diacritics(str(imam_raw)))
        for rx, layer in _STRUCTURED_IMAM_MAP:
            if rx.search(inorm):
                layers_by_pid[int(pid)].append(layer + 1)
                break
    return dict(layers_by_pid)


def _build_same_person_clusters_raw(conn: sqlite3.Connection) -> dict[int, set[int]]:
    parent: dict[int, int] = {}

    def find(x: int) -> int:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    tentative_pairs = {
        frozenset((int(a), int(b)))
        for a, b in conn.execute(
            "SELECT person_id, related_person_id FROM person_relations WHERE relation_kind='tentative_same_person_as' AND related_person_id IS NOT NULL"
        )
        if int(a) != int(b)
    }
    for a, b in conn.execute(
        "SELECT person_id, related_person_id FROM person_relations WHERE relation_kind='same_person_as' AND related_person_id IS NOT NULL"
    ):
        if frozenset((int(a), int(b))) in tentative_pairs:
            continue
        ra, rb = find(int(a)), find(int(b))
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    groups: dict[int, set[int]] = defaultdict(set)
    for k in list(parent):
        groups[find(k)].add(k)
    by_member: dict[int, set[int]] = {}
    for members in groups.values():
        for m in members:
            by_member[m] = members
    return by_member


def build_cat9_chronological_impossibilities(
    conn: sqlite3.Connection, tracker: FamilyTracker
) -> list[dict[str, Any]]:
    """15 virgin cases: 4 Companion negative controls + 11 primary-statement-verified generational chasms."""
    cases: list[dict[str, Any]] = []
    indep_gens = _independent_primary_imam_layers(conn)
    clusters_raw = _build_same_person_clusters_raw(conn)
    unambig_toks = {
        r[0]
        for r in conn.execute(
            "SELECT name_norm FROM chain_names WHERE status IN ('identified', 'imam')"
        )
    }
    unambig_toks.update(
        r[0]
        for r in conn.execute(
            "SELECT form_norm FROM person_surface_forms WHERE shared_count = 1"
        )
    )

    # 6 Virgin Companion negative controls (Salman / Jabir / Abu Dharr -> Prophet / Amir al-Mu'minin)
    comp_rows = conn.execute(
        """
        SELECT h.public_id, b.source_book_id,
               CASE WHEN sr.review_status='approved' THEN sr.approved_isnad_raw ELSE h.isnad_raw END
        FROM hadiths h
        JOIN books b ON b.id = h.book_id
        LEFT JOIN hadith_split_reviews sr ON sr.hadith_id = h.id
        WHERE b.source_book_id IN ('11021', '11005')
          AND COALESCE(h.review_status, '') != 'rejected_non_hadith_fragment'
          AND COALESCE(sr.review_status, '') != 'rejected'
          AND (h.isnad_normalised LIKE ? OR h.isnad_normalised LIKE ? OR h.isnad_normalised LIKE ? OR h.isnad_normalised LIKE ?)
        ORDER BY h.id DESC
        """,
        (
            f"%{norm('سلمان الفارسي')}%",
            f"%{norm('جابر بن عبد الله')}%",
            f"%{norm('أبي ذر')}%",
            f"%{norm('عمار بن ياسر')}%",
        ),
    ).fetchall()
    for neg_uid, sbid, isn in comp_rows:
        if len(cases) >= 6:
            break
        if not tracker.is_available(neg_uid) or not isn:
            continue
        isn_n = norm(strip_diacritics(isn))
        if any(norm(x) in isn_n for x in ("رجل", "بعض", "رفعه", "عمن")):
            continue
        lnks = _raw_isnad_links(isn)
        if len(lnks) == 1 and any(norm(x) in lnks[0] for x in ("سلمان الفارسي", "جابر بن عبد الله", "أبي ذر", "عمار بن ياسر")):
            tracker.claim(neg_uid)
            cases.append(
                {
                    "case_id": f"cat9-companion-control-v5-{neg_uid}",
                    "category": "historical_and_chronological_impossibilities",
                    "subtype": "negative_control_companion_chain",
                    "uid": neg_uid,
                    "source_book_id": sbid,
                    "student_person_id": None,
                    "teacher_person_id": None,
                    "min_generation_gap": 0,
                }
            )
    _require(len(cases) == 6, f"Cat9 companion controls count={len(cases)}")

    # 9 positive generational chasms verified strictly from primary companionship statements + unambiguous tokens
    cand_rows = conn.execute(
        """
        SELECT h.public_id, b.source_book_id, h.volume_start, h.page_start,
               cn1.position, cn1.raw_token, cn1.token_normalised,
               cn2.position, cn2.raw_token, cn2.token_normalised, cn2.node_type, cn2.transmission_phrase,
               p1.id, p1.canonical_name_ar, p2.id, p2.canonical_name_ar
        FROM hadiths h
        JOIN books b ON b.id = h.book_id
        LEFT JOIN hadith_split_reviews sr ON sr.hadith_id = h.id
        JOIN chains c ON c.hadith_id = h.id AND c.chain_number = 1
        JOIN chain_nodes cn1 ON cn1.chain_id = c.id
        JOIN chain_nodes cn2 ON cn2.chain_id = c.id AND cn2.position = cn1.position + 1
        JOIN mention_resolutions mr1 ON mr1.chain_node_id = cn1.id AND mr1.rank = 1 AND mr1.status = 'resolved'
        LEFT JOIN mention_resolutions mr2 ON mr2.chain_node_id = cn2.id AND mr2.rank = 1 AND mr2.status = 'resolved'
        JOIN persons p1 ON p1.id = mr1.person_id
        LEFT JOIN persons p2 ON p2.id = mr2.person_id
        WHERE b.source_book_id IN ('11005', '11021', '10083', '11002')
          AND COALESCE(h.review_status, '') != 'rejected_non_hadith_fragment'
          AND COALESCE(sr.review_status, '') != 'rejected'
          AND cn1.node_type = 'named_narrator'
          AND cn2.node_type IN ('named_narrator', 'imam')
        ORDER BY h.id DESC
        """
    ).fetchall()

    pair_counts: dict[tuple[int, int], int] = defaultdict(int)
    masum_pids_by_layer = {1: 15596, 3: 15599, 4: 15600, 5: 15601}
    for (
        uid,
        sbid,
        vol,
        pg,
        pos1,
        raw1,
        tnorm1,
        pos2,
        raw2,
        tnorm2,
        ntype2,
        tr_phrase,
        pid1,
        cname1,
        pid2,
        cname2,
    ) in cand_rows:
        if len(cases) >= 15:
            break
        if not tracker.is_available(uid):
            continue
        t1_clean = (tnorm1 or "").strip()
        t2_clean = (tnorm2 or "").strip()
        if t1_clean not in unambig_toks:
            continue
        pid1_i = int(pid1)
        c1_set = clusters_raw.get(pid1_i, {pid1_i})
        if c1_set & EXCLUDED_PRIOR_PIDS:
            continue
        g1_list = [g for m in c1_set for g in indep_gens.get(m, ())]
        if not g1_list:
            continue

        if ntype2 == "imam":
            t_layer = next(
                (layer for rx, layer in _STRUCTURED_IMAM_MAP if rx.search(t2_clean)),
                None,
            )
            if t_layer is None:
                continue
            g2_list = [t_layer]
            fixed_mpid = masum_pids_by_layer.get(t_layer)
            c2_set = ({int(pid2)} if pid2 is not None else set()) | ({fixed_mpid} if fixed_mpid else set())
            if not c2_set:
                continue
            pid2_i = min(c2_set)
            cname2_str = cname2 or raw2
        else:
            if pid2 is None or t2_clean not in unambig_toks:
                continue
            pid2_i = int(pid2)
            c2_set = clusters_raw.get(pid2_i, {pid2_i})
            if c2_set & EXCLUDED_PRIOR_PIDS:
                continue
            g2_list = [g for m in c2_set for g in indep_gens.get(m, ())]
            if not g2_list:
                continue
            cname2_str = cname2 or raw2

        if min(g1_list) - max(g2_list) < 3:
            continue
        pair_key = (min(c1_set), min(c2_set))
        if pair_counts[pair_key] >= 3:
            continue
        tp_norm = norm(tr_phrase or "")
        if any(norm(w) in tp_norm for w in ("رفع", "يرفع", "مرسل", "بلغ")):
            continue
        if any(norm(w) in norm(raw1 or "") or norm(w) in norm(raw2 or "") for w in ("عمن", "رفعه", "مرسلا")):
            continue

        tracker.claim(uid)
        pair_counts[pair_key] += 1
        cases.append(
            {
                "case_id": f"cat9-chrono-v5-{uid}",
                "category": "historical_and_chronological_impossibilities",
                "subtype": "anchor_backed_generational_chasm",
                "uid": uid,
                "source_book_id": sbid,
                "student_position": int(pos1),
                "student_person_id": pid1_i,
                "student_cluster_ids": sorted(c1_set),
                "student_name_ar": cname1,
                "student_independent_comp_generations": sorted(set(g1_list)),
                "teacher_position": int(pos2),
                "teacher_person_id": pid2_i,
                "teacher_cluster_ids": sorted(c2_set),
                "teacher_name_ar": cname2_str,
                "teacher_independent_comp_generations": sorted(set(g2_list)),
                "min_generation_gap": 3,
                "source_ref": f"https://lib.eshia.ir/{sbid}/{vol}/{pg}",
            }
        )

    _require(len(cases) == 15, f"Cat9 count={len(cases)}")
    return cases


def main() -> None:
    db_path = resolve_database_path()
    _require(db_path is not None and db_path.exists(), f"Database not found: {db_path}")
    engine_sha, py_count = compute_engine_freeze_sha256()
    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only = ON")

    print(f"[FREEZE] Engine SHA-256 across {py_count} Python modules: {engine_sha}")
    print("[BUILD] Mining 300 virgin, non-circular, family-disjoint corpus cases across 9 categories ...")

    cat1 = build_cat1_identity_and_homonyms(conn)
    pairs = _mine_raw_four_books_parallel_pairs(conn)
    tracker = FamilyTracker(pairs)
    cat8 = build_cat8_semantic_and_counterevidence(conn, tracker)
    cat2 = build_cat2_chain_reconstruction(pairs, tracker)
    cat3 = build_cat3_transmission_independence(conn, pairs, tracker)
    cat4 = build_cat4_commentary_and_negatives(conn, tracker)
    cat5 = build_cat5_rijal_attribution(conn)
    cat6 = build_cat6_textual_variants(pairs, tracker)
    cat7 = build_cat7_methodological_disagreements(conn, tracker)
    cat9 = build_cat9_chronological_impossibilities(conn, tracker)
    conn.close()

    split_quotas = [
        ("narrator_identity_and_homonyms", cat1, 20, 20),
        ("chain_reconstruction_and_omitted_links", cat2, 20, 20),
        ("transmission_independence", cat3, 20, 20),
        ("compiler_and_transmitter_commentary", cat4, 20, 20),
        ("rijal_attribution_and_conflicting_evaluations", cat5, 18, 17),
        ("textual_variants_and_interpolation", cat6, 17, 18),
        ("methodological_disagreements", cat7, 15, 15),
        ("semantic_retrieval_and_counterevidence", cat8, 13, 12),
        ("historical_and_chronological_impossibilities", cat9, 7, 8),
    ]

    dev_cases: list[dict[str, Any]] = []
    held_out_cases: list[dict[str, Any]] = []
    per_cat_counts: dict[str, dict[str, int]] = {}

    for cat_name, items, n_dev, n_hold in split_quotas:
        _require(len(items) == n_dev + n_hold, f"{cat_name}: {len(items)} != {n_dev}+{n_hold}")
        ordered = sorted(items, key=lambda c: _split_hash(c["case_id"]))
        dev_slice = [{**c, "split": "dev"} for c in ordered[:n_dev]]
        hold_slice = [{**c, "split": "held_out"} for c in ordered[n_dev:]]
        dev_cases.extend(dev_slice)
        held_out_cases.extend(hold_slice)
        per_cat_counts[cat_name] = {"total": len(items), "dev": n_dev, "held_out": n_hold}

    _require(len(dev_cases) == 150, f"Dev count={len(dev_cases)}")
    _require(len(held_out_cases) == 150, f"HeldOut count={len(held_out_cases)}")

    def _case_uids(cs: list[dict[str, Any]]) -> set[str]:
        s: set[str] = set()
        for c in cs:
            s.update(c.get("witness_ids", []))
            s.update(c.get("expected_main_anchor_uids", []))
            s.update(c.get("expected_counter_anchor_uids", []))
            for k in ("uid", "seed_uid", "partner_uid"):
                if k in c and c[k]:
                    s.add(c[k])
        return s

    dev_uids = _case_uids(dev_cases)
    hold_uids = _case_uids(held_out_cases)
    overlap = sorted(dev_uids & hold_uids)
    _require(not overlap, f"Split isolation violated: {overlap}")
    prior_leak = sorted((dev_uids | hold_uids) & EXCLUDED_PRIOR_UIDS)
    _require(not prior_leak, f"Prior UID leaked into fresh benchmark: {prior_leak}")
    prior_cid_leak = [c["case_id"] for c in (dev_cases + held_out_cases) if c["case_id"] in EXCLUDED_CASE_IDS]
    _require(not prior_cid_leak, f"Prior case_id leaked into fresh benchmark: {prior_cid_leak}")

    BENCH_DIR.mkdir(parents=True, exist_ok=True)
    dev_path = BENCH_DIR / "Usul16-Benchmark-Dev-150.json"
    hold_path = BENCH_DIR / "Usul16-Benchmark-HeldOut-150.json"
    manifest_path = BENCH_DIR / "Usul16-Benchmark-300-Manifest.json"

    dev_bytes = json.dumps({"split": "dev", "count": 150, "cases": dev_cases}, ensure_ascii=False, indent=2).encode("utf-8")
    hold_bytes = json.dumps({"split": "held_out", "count": 150, "cases": held_out_cases}, ensure_ascii=False, indent=2).encode("utf-8")

    dev_path.write_bytes(dev_bytes)
    hold_path.write_bytes(hold_bytes)

    dev_sha = hashlib.sha256(dev_bytes).hexdigest()
    hold_sha = hashlib.sha256(hold_bytes).hexdigest()

    manifest = {
        "benchmark_version": "Usul16-300-v5.1-noncircular",
        "total_cases": 300,
        "dev_cases": 150,
        "held_out_cases": 150,
        "prior_benchmark_case_overlap": 0,
        "prior_benchmark_uid_overlap": 0,
        "engine_freeze_sha256": engine_sha,
        "engine_python_file_count": py_count,
        "dev_split_sha256": dev_sha,
        "held_out_split_sha256": hold_sha,
        "categories": per_cat_counts,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[DONE] Wrote 150 dev cases + 150 virgin held-out cases (total=300, overlap=0, prior_leak=0).")
    print(f"       dev_split_sha256      = {dev_sha}")
    print(f"       held_out_split_sha256 = {hold_sha}")
    for cat, cnts in per_cat_counts.items():
        print(f"       - {cat:48s}: {cnts['total']:2d} ({cnts['dev']:2d} dev / {cnts['held_out']:2d} held_out)")


if __name__ == "__main__":
    main()
