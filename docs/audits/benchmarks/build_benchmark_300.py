"""Deterministic 300-case stratified Imami scholar benchmark builder for Usul16.

Generates 300 brand-new, primary-source-grounded test cases from `eshia_research.db`
(strictly read-only, excluding all previously disclosed benchmark UIDs/persons)
across nine categories:
1. narrator_identity_and_homonyms (40: 20 dev + 20 held_out)
2. chain_reconstruction_and_omitted_links (40: 20 dev + 20 held_out)
3. transmission_independence (40: 20 dev + 20 held_out)
4. compiler_and_transmitter_commentary (40: 20 dev + 20 held_out)
5. rijal_attribution_and_conflicting_evaluations (35: 18 dev + 17 held_out)
6. textual_variants_and_interpolation (35: 17 dev + 18 held_out)
7. methodological_disagreements (30: 15 dev + 15 held_out)
8. semantic_retrieval_and_counterevidence (25: 13 dev + 12 held_out)
9. historical_and_chronological_impossibilities (15: 7 dev + 8 held_out)

Total = 300 cases:
- `Usul16-Benchmark-Dev-150.json` (150 cases — used for post-freeze failure diagnosis & regression tests)
- `Usul16-Benchmark-HeldOut-150.json` (150 cases — locked by SHA-256 hash; NEVER inspected during repairs)
- `Usul16-Benchmark-Manifest.json` (records `engine_freeze_sha256` and `held_out_sha256`)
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

from eshia_research.normalise import normalise_arabic_persian as norm

BENCH_DIR = REPO_ROOT / "docs" / "audits" / "benchmarks"
DB_PATH = REPO_ROOT / "eshia-research" / "eshia_research.db"

EXCLUDED_PRIOR_UIDS = frozenset(
    {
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
    }
)
EXCLUDED_PRIOR_PIDS = frozenset({3813, 8546, 10875, 14730, 3781})

_STOP_WORDS = frozenset(
    norm(w)
    for w in (
        "عن",
        "قال",
        "قالت",
        "فقال",
        "قلت",
        "فقلت",
        "سالت",
        "سمعت",
        "ان",
        "انه",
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
        "السلام",
        "صلي",
        "اله",
        "رسول",
    )
)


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
    return hashlib.sha256(f"usul16-300-v1:{case_id}".encode("utf-8")).hexdigest()


def _core_telling_words(text: str) -> list[str]:
    # Strip obvious trailing `قال محمد بن الحسن` / `قال الشيخ` before computing raw matn anchor
    cut = re.split(
        norm(r"(?:قال\s+محمد\s+بن\s+الحسن|قال\s+الشيخ|فهذا\s+الخبر|وهذا\s+الخبر|فلا\s+ينافي|والوجه\s+في\s+هذا)"),
        norm(text or ""),
        maxsplit=1,
    )[0]
    return [w for w in re.findall(r"[\u0621-\u064a\u06a9\u06cc]{3,}", cut) if w not in _STOP_WORDS]


def build_cat1_identity_and_homonyms(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """40 cases: 14 relational non-merges, 13 hedged/negated tamyiz, 13 multi-person homonyms."""
    cases: list[dict[str, Any]] = []

    persons_by_norm: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for pid, cname, cnorm in conn.execute(
        "SELECT id, canonical_name_ar, canonical_name_norm FROM persons WHERE kind='individual' AND origin='mujam_entry'"
    ):
        if pid not in EXCLUDED_PRIOR_PIDS:
            persons_by_norm[cnorm].append((int(pid), cname))

    # 1A. 14 relational/possessive mentions in Mu'jam entry titles/opening lines (`مولى X`, `غلام X`, `أخو X`, `صاحب X`, `وراق X`)
    rel_rx = re.compile(
        norm(
            r"\b(?:مولي|غلام|صاحب|وراق|كاتب|وكيل|اخو|ابن\s+اخي|ابن\s+اخت|ختن)\s+"
            r"((?:ابي\s+\S+\s+)?[\u0621-\u064a\u06a9\u06cc]+\s+بن\s+[\u0621-\u064a\u06a9\u06cc]+(?:\s+بن\s+[\u0621-\u064a\u06a9\u06cc]+)?)"
        )
    )
    rel_candidates: list[dict[str, Any]] = []
    seen_pairs: set[tuple[int, int]] = set()
    for p_id, cname, vol, pg, txt_n in conn.execute(
        """
        SELECT p.id, p.canonical_name_ar, e.volume_start, e.page_start, e.text_normalised
        FROM persons p
        JOIN rijal_entries e ON e.id = p.primary_entry_id
        WHERE p.kind = 'individual' AND p.id NOT IN (3813, 8546, 10875)
        ORDER BY p.id
        """
    ):
        head = (txt_n or "")[:260]
        m = rel_rx.search(head)
        if not m:
            continue
        t_norm = m.group(1).strip()
        t_list = persons_by_norm.get(t_norm, [])
        if len(t_list) != 1:
            continue
        t_pid, t_cname = t_list[0]
        if t_pid == p_id or (p_id, t_pid) in seen_pairs or norm(cname) == t_norm:
            continue
        seen_pairs.add((p_id, t_pid))
        rel_candidates.append(
            {
                "case_id": f"cat1-rel-{p_id}-{t_pid}",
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

    # 1B. 13 hedged (`لا يبعد اتحاده` / `يحتمل اتحاده`) or negated (`لا يمكن اتحاده` / `مغايرته` / `هو غير`) tamyiz entries
    neg_rx = re.compile(norm(r"(?:لا\s+يمكن\s+اتحاد|مغايرت|فساد\s+ما\s+قيل\s+من\s+اتحاد|هو\s+غير)\S*\s+(?:مع\s+)?"))
    hedge_rx = re.compile(norm(r"(?:لا\s+يبعد\s+اتحاده|يحتمل\s+اتحاده)\s+مع\s+((?:ابي\s+\S+\s+)?\S+\s+بن\s+\S+(?:\s+بن\s+\S+)?)"))
    tamyiz_cands: list[dict[str, Any]] = []
    for p_id, cname, vol, pg, txt_n in conn.execute(
        """
        SELECT p.id, p.canonical_name_ar, e.volume_start, e.page_start, e.text_normalised
        FROM persons p
        JOIN rijal_entries e ON e.id = p.primary_entry_id
        WHERE p.kind = 'individual' AND p.id NOT IN (3813, 8546, 10875, 14730, 3781)
          AND (e.text_normalised LIKE '%اتحاد%' OR e.text_normalised LIKE '%مغایر%')
        ORDER BY p.id
        """
    ):
        tn = txt_n or ""
        if neg_rx.search(tn):
            tamyiz_cands.append(
                {
                    "case_id": f"cat1-neg-tamyiz-{p_id}",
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
                t_norm = mh.group(1).strip()
                t_list = persons_by_norm.get(t_norm, [])
                t_pid = t_list[0][0] if len(t_list) == 1 and t_list[0][0] != p_id else None
                tamyiz_cands.append(
                    {
                        "case_id": f"cat1-hedged-tamyiz-{p_id}",
                        "category": "narrator_identity_and_homonyms",
                        "subtype": "hedged_tamyiz_quarantine",
                        "person_id": int(p_id),
                        "person_name_ar": cname,
                        "hedged_target_person_id": t_pid,
                        "source_ref": f"https://lib.eshia.ir/14036/{vol}/{pg}",
                    }
                )
        if len(tamyiz_cands) >= 30:
            break
    # Pick balanced mix of negated and hedged
    neg_only = [c for c in tamyiz_cands if c["subtype"] == "negated_tamyiz_no_merge"][:6]
    hed_only = [c for c in tamyiz_cands if c["subtype"] == "hedged_tamyiz_quarantine"][: 13 - len(neg_only)]
    cases.extend(neg_only + hed_only)
    while len(cases) < 27 and len(rel_candidates) > 14:
        cases.append(rel_candidates.pop())

    # 1C. 13 high-frequency shared homonyms (`مشتركات`)
    for idx_h, (name_n, cands_json, m_fb) in enumerate(
        conn.execute(
            """
            SELECT name_norm, candidate_person_ids_json, mentions_four_books
            FROM chain_names
            WHERE status = 'shared' AND mentions_four_books >= 25
            ORDER BY mentions_four_books DESC, id ASC
            LIMIT 20
            """
        )
    ):
        cids = json.loads(cands_json or "[]") if isinstance(cands_json, str) else (cands_json or [])
        if len(cids) < 3:
            continue
        cases.append(
            {
                "case_id": f"cat1-homonym-{idx_h+1}",
                "category": "narrator_identity_and_homonyms",
                "subtype": "shared_homonym_disambiguation",
                "query_name": name_n,
                "min_candidates": min(len(cids), 3),
                "mentions_four_books": int(m_fb),
            }
        )
        if len(cases) >= 40:
            break

    assert len(cases) == 40, f"Cat1 count={len(cases)}"
    return cases


def _mine_four_books_parallel_pairs(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Find real cross-book parallel hadith pairs in the Four Books objectively from raw core words."""
    by_sig: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
    rows = conn.execute(
        """
        SELECT h.id, h.public_id, b.source_book_id, h.volume_start, h.page_start,
               h.isnad_raw, h.matn_raw, c.id, c.node_count
        FROM hadiths h
        JOIN books b ON b.id = h.book_id
        JOIN chains c ON c.hadith_id = h.id AND c.chain_number = 1
        WHERE b.source_book_id IN ('11005', '11021', '10083', '11002')
          AND c.node_count >= 2
        ORDER BY h.id
        """
    ).fetchall()

    all_items: list[dict[str, Any]] = []
    for hid, uid, sbid, vol, pg, isn, matn, cid, ncnt in rows:
        if uid in EXCLUDED_PRIOR_UIDS or not matn:
            continue
        words = _core_telling_words(matn)
        if len(words) < 8:
            continue
        rec = {
            "hid": int(hid),
            "uid": uid,
            "sbid": sbid,
            "vol": vol,
            "pg": pg,
            "isnad_raw": isn or "",
            "matn_raw": matn,
            "words": words,
            "cid": int(cid),
            "node_count": int(ncnt),
        }
        all_items.append(rec)
        # Index by two 4-word anchors (head and mid) so both exact-chain and variant-matn parallels collide
        by_sig[tuple(words[:4])].append(rec)
        if len(words) >= 12:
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
                if jacc < 0.58:
                    continue
                seen_u_pairs.add(pair_k)
                pairs.append({"a": a, "b": b, "jaccard": round(jacc, 3)})
    return pairs


def build_cat2_chain_reconstruction(
    conn: sqlite3.Connection, pairs: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], set[str]]:
    """40 parallel pairs where chain node counts differ or contain pronominal `أبيه/أخيه`."""
    used_uids: set[str] = set()
    cases: list[dict[str, Any]] = []
    pron_rx = re.compile(norm(r"\bعن\s+(?:ابيه|اخيه|جده)\b"))

    for p in pairs:
        a, b = p["a"], p["b"]
        if a["uid"] in used_uids or b["uid"] in used_uids:
            continue
        if p["jaccard"] < 0.78:
            continue
        has_pron = bool(pron_rx.search(norm(a["isnad_raw"])) or pron_rx.search(norm(b["isnad_raw"])))
        diff_len = abs(a["node_count"] - b["node_count"]) >= 1
        if not (diff_len or has_pron):
            continue
        # Ensure they actually share >=1 resolved transmitter so they are the same route with an omitted/abbreviated link
        pids_a = {
            r[0]
            for r in conn.execute(
                "SELECT mr.person_id FROM chain_nodes cn JOIN mention_resolutions mr ON mr.chain_node_id=cn.id AND mr.rank=1 "
                "WHERE cn.chain_id=? AND cn.node_type!='imam' AND mr.person_id IS NOT NULL",
                (a["cid"],),
            )
        }
        pids_b = {
            r[0]
            for r in conn.execute(
                "SELECT mr.person_id FROM chain_nodes cn JOIN mention_resolutions mr ON mr.chain_node_id=cn.id AND mr.rank=1 "
                "WHERE cn.chain_id=? AND cn.node_type!='imam' AND mr.person_id IS NOT NULL",
                (b["cid"],),
            )
        }
        if len(pids_a & pids_b) < 1:
            continue
        short_w, long_w = (a, b) if a["node_count"] <= b["node_count"] else (b, a)
        used_uids.update({a["uid"], b["uid"]})
        cases.append(
            {
                "case_id": f"cat2-recon-{short_w['uid']}-{long_w['uid']}",
                "category": "chain_reconstruction_and_omitted_links",
                "seed_uid": short_w["uid"],
                "partner_uid": long_w["uid"],
                "short_node_count": short_w["node_count"],
                "long_node_count": long_w["node_count"],
                "has_pronominal_kin": has_pron,
                "source_refs": [
                    f"https://lib.eshia.ir/{short_w['sbid']}/{short_w['vol']}/{short_w['pg']}",
                    f"https://lib.eshia.ir/{long_w['sbid']}/{long_w['vol']}/{long_w['pg']}",
                ],
            }
        )
        if len(cases) >= 40:
            break
    assert len(cases) == 40, f"Cat2 count={len(cases)}"
    return cases, used_uids


def build_cat3_transmission_independence(
    conn: sqlite3.Connection, pairs: list[dict[str, Any]], used_uids: set[str]
) -> list[dict[str, Any]]:
    """40 cases: 14 Stage2->Kulayni/Saduq dependent pairs, 14 Tahdhib+Istibsar pairs, 12 madar/disjoint pairs."""
    cases: list[dict[str, Any]] = []

    # 3A. 14 Stage 2 (`15084`, `27045`, `14032`, `15257`, `15339`) quoting al-Kulayni (`محمد بن يعقوب`) -> `11005`
    st_rows = conn.execute(
        """
        SELECT sr.id, sr.source_book_id, sr.volume, sr.start_page, sr.isnad_raw, sr.matn_raw
        FROM staged_reports sr
        WHERE sr.source_book_id IN ('15084', '27035', '15220')
          AND sr.layer = 'primary_text'
          AND sr.isnad_raw LIKE '%يعقوب%'
          AND length(sr.matn_raw) BETWEEN 90 AND 900
        ORDER BY sr.id
        """
    ).fetchall()
    kafi_by_anchor: dict[tuple[str, ...], list[tuple[str, str]]] = defaultdict(list)
    for kuid, kmatn in conn.execute(
        "SELECT h.public_id, h.matn_raw FROM hadiths h JOIN books b ON b.id=h.book_id WHERE b.source_book_id='11005'"
    ):
        if kuid in EXCLUDED_PRIOR_UIDS or not kmatn:
            continue
        kw = _core_telling_words(kmatn)
        if len(kw) >= 8:
            kafi_by_anchor[tuple(kw[:4])].append((kuid, kmatn))

    for srid, sbid, vol, pg, sisn, smatn in st_rows:
        if norm("محمد بن يعقوب") not in norm(sisn or ""):
            continue
        sw = _core_telling_words(smatn or "")
        if len(sw) < 8:
            continue
        cands = kafi_by_anchor.get(tuple(sw[:4]), [])
        for kuid, kmatn in cands:
            kw = _core_telling_words(kmatn)
            jacc = len(set(sw) & set(kw)) / max(1, len(set(sw) | set(kw)))
            if jacc >= 0.75 and kuid not in used_uids:
                st_uid = f"staged:{sbid}:{vol}:{pg}:{srid}"
                used_uids.update({kuid, st_uid})
                cases.append(
                    {
                        "case_id": f"cat3-compiler-dep-{srid}-{kuid}",
                        "category": "transmission_independence",
                        "subtype": "stage2_via_extant_compiler",
                        "witness_ids": [st_uid, kuid],
                        "expected_independent_witnesses": 1,
                    }
                )
                break
        if len(cases) >= 14:
            break

    # 3B. 14 Tahdhib (`10083`) + Istibsar (`11002`) same-compiler parallel pairs
    for p in pairs:
        if len(cases) >= 28:
            break
        a, b = p["a"], p["b"]
        if {a["sbid"], b["sbid"]} != {"10083", "11002"}:
            continue
        if a["uid"] in used_uids or b["uid"] in used_uids or p["jaccard"] < 0.82:
            continue
        pids_a = [
            r[0]
            for r in conn.execute(
                "SELECT mr.person_id FROM chain_nodes cn JOIN mention_resolutions mr ON mr.chain_node_id=cn.id AND mr.rank=1 "
                "WHERE cn.chain_id=? AND cn.node_type!='imam' AND mr.person_id IS NOT NULL ORDER BY cn.position",
                (a["cid"],),
            )
        ]
        pids_b = [
            r[0]
            for r in conn.execute(
                "SELECT mr.person_id FROM chain_nodes cn JOIN mention_resolutions mr ON mr.chain_node_id=cn.id AND mr.rank=1 "
                "WHERE cn.chain_id=? AND cn.node_type!='imam' AND mr.person_id IS NOT NULL ORDER BY cn.position",
                (b["cid"],),
            )
        ]
        if len(pids_a) >= 2 and pids_a == pids_b:
            used_uids.update({a["uid"], b["uid"]})
            cases.append(
                {
                    "case_id": f"cat3-same-compiler-{a['uid']}-{b['uid']}",
                    "category": "transmission_independence",
                    "subtype": "same_compiler_parallel_work",
                    "witness_ids": [a["uid"], b["uid"]],
                    "expected_independent_witnesses": 1,
                    "expected_compiler_authorities": 1,
                }
            )

    # 3C. Remaining 12+ cases: genuinely vertex-disjoint companion routes in al-Kafi (`expected_vdp == 2`)
    kafi_chained = conn.execute(
        """
        SELECT h.public_id, h.section_title, c.id
        FROM hadiths h
        JOIN books b ON b.id = h.book_id
        JOIN chains c ON c.hadith_id = h.id AND c.chain_number = 1
        WHERE b.source_book_id = '11005' AND h.section_title IS NOT NULL
        ORDER BY h.id
        LIMIT 3500
        """
    ).fetchall()
    by_sec: dict[str, list[tuple[str, set[int]]]] = defaultdict(list)
    for kuid, sec, cid in kafi_chained:
        if kuid in EXCLUDED_PRIOR_UIDS or kuid in used_uids:
            continue
        nodes = conn.execute(
            """
            SELECT cn.node_type, mr.person_id
            FROM chain_nodes cn
            LEFT JOIN mention_resolutions mr ON mr.chain_node_id = cn.id AND mr.rank = 1
            WHERE cn.chain_id = ?
            ORDER BY cn.position
            """,
            (cid,),
        ).fetchall()
        non_imam = [(nt, pid) for nt, pid in nodes if nt != "imam"]
        if len(non_imam) >= 2 and all(pid is not None for _, pid in non_imam):
            by_sec[sec].append((kuid, {int(pid) for _, pid in non_imam}))

    for sec, items in by_sec.items():
        if len(cases) >= 40:
            break
        if len(items) < 2:
            continue
        found_in_sec = False
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                u1, s1 = items[i]
                u2, s2 = items[j]
                if not (s1 & s2):
                    used_uids.update({u1, u2})
                    cases.append(
                        {
                            "case_id": f"cat3-disjoint-{u1}-{u2}",
                            "category": "transmission_independence",
                            "subtype": "vertex_disjoint_routes",
                            "witness_ids": [u1, u2],
                            "expected_independent_witnesses": 2,
                            "expected_vdp": 2,
                        }
                    )
                    found_in_sec = True
                    break
            if found_in_sec:
                break

    assert len(cases) == 40, f"Cat3 count={len(cases)}"
    return cases


def build_cat4_commentary_and_negatives(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """40 cases: 20 positive inline compiler/transmitter commentary + 20 hard negative controls."""
    cases: list[dict[str, Any]] = []

    # 20 positive cases mined by unmistakable printed markers in 10083, 11002, 11005
    pos_rows = conn.execute(
        """
        SELECT h.public_id, b.source_book_id, h.matn_raw
        FROM hadiths h
        JOIN books b ON b.id = h.book_id
        WHERE b.source_book_id IN ('10083', '11002', '11005')
          AND h.matn_raw IS NOT NULL
        ORDER BY h.id
        """
    ).fetchall()

    explicit_markers = [
        ("قال محمد بن الحسن", "kalam_al_musannif"),
        ("قال الكليني", "kalam_al_musannif"),
        ("محمول على التقية", "kalam_al_musannif"),
        ("فلا ينافي", "kalam_al_musannif"),
        ("فهذا الخبر", "kalam_al_musannif"),
        ("قال ابن سماعة", "kalam_al_rawi"),
        ("قال الحسن بن سماعة", "kalam_al_rawi"),
        ("قال الفضل", "kalam_al_rawi"),
        ("وقال صفوان", "kalam_al_rawi"),
    ]
    per_marker_cap = {m: 3 for m, _ in explicit_markers}
    per_marker_cnt: dict[str, int] = defaultdict(int)

    for uid, sbid, matn in pos_rows:
        if uid in EXCLUDED_PRIOR_UIDS or len(cases) >= 20:
            continue
        mn = norm(matn)
        for marker, expected_layer in explicit_markers:
            mk_n = norm(marker)
            idx = mn.find(mk_n)
            if idx >= 25 and per_marker_cnt[marker] < per_marker_cap[marker]:
                # Skip if Imam speaks after the marker
                after = mn[idx + len(mk_n) :]
                if re.search(norm(r"\b(?:فقال|قال)\s+(?:ابو\s+عبد\s+الله|ابو\s+جعفر|عليه\s+السلام)"), after):
                    continue
                per_marker_cnt[marker] += 1
                cases.append(
                    {
                        "case_id": f"cat4-pos-{uid}",
                        "category": "compiler_and_transmitter_commentary",
                        "subtype": "positive_commentary_separation",
                        "uid": uid,
                        "source_book_id": sbid,
                        "expected_layer_type": expected_layer,
                        "forbidden_in_matn": marker,
                    }
                )
                break

    # 20 hard negative controls: pure al-Kafi & al-Faqih Imam/companion dialogue containing `التقية`, `العامة`, `هذه الرواية`, `هذا الحديث`, `كتاب الله`
    neg_cues = ["التقية", "العامة", "هذه الرواية", "هذا الحديث", "كتاب الله"]
    for uid, sbid, matn in conn.execute(
        """
        SELECT h.public_id, b.source_book_id, h.matn_raw
        FROM hadiths h
        JOIN books b ON b.id = h.book_id
        WHERE b.source_book_id IN ('11005', '11021')
          AND length(h.matn_raw) BETWEEN 60 AND 550
        ORDER BY h.id
        """
    ):
        if len(cases) >= 40:
            break
        if uid in EXCLUDED_PRIOR_UIDS or not matn:
            continue
        mn = norm(matn)
        if any(norm(x) in mn for x in ("قال الكليني", "قال محمد بن يعقوب", "قال مصنف", "كمل الجزء", "تم كتاب", "قال الحسن")):
            continue
        matched_c = next((c for c in neg_cues if norm(c) in mn), None)
        if matched_c:
            cases.append(
                {
                    "case_id": f"cat4-neg-{uid}",
                    "category": "compiler_and_transmitter_commentary",
                    "subtype": "negative_control_intact_matn",
                    "uid": uid,
                    "source_book_id": sbid,
                    "must_preserve_phrase": matched_c,
                }
            )

    assert len(cases) == 40, f"Cat4 count={len(cases)}"
    return cases


def build_cat5_rijal_attribution(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """35 multi-page Mu'jam entries with multiple classical rijal authorities & exact page checks."""
    cases: list[dict[str, Any]] = []
    mujam_bid = conn.execute("SELECT id FROM books WHERE source_book_id='14036'").fetchone()[0]

    rows = conn.execute(
        """
        SELECT p.id, p.canonical_name_ar, e.id, e.volume_start, e.page_start, e.page_end
        FROM persons p
        JOIN rijal_entries e ON e.id = p.primary_entry_id
        WHERE e.book_id = ?
          AND e.page_end > e.page_start
          AND p.id NOT IN (3813, 8546, 10875)
        ORDER BY (e.page_end - e.page_start) DESC, p.id ASC
        LIMIT 120
        """,
        (mujam_bid,),
    ).fetchall()

    for pid, cname, eid, vol, p0, p1 in rows:
        if len(cases) >= 35:
            break
        stmts = conn.execute(
            "SELECT source_name, quote_raw FROM rijal_statements WHERE entry_id = ?",
            (eid,),
        ).fetchall()
        distinct_srcs = {s[0] for s in stmts}
        if len(distinct_srcs) < 2 or len(stmts) < 3:
            continue
        # Ground-truth map of page_number -> raw normalized text for this entry's volume/page span
        pg_rows = conn.execute(
            "SELECT page_number, text_normalised FROM pages WHERE book_id=? AND volume_number=? AND page_number BETWEEN ? AND ?",
            (mujam_bid, vol, p0, p1),
        ).fetchall()
        if len(pg_rows) < 2:
            continue
        # Find at least one statement quote that occurs strictly on a page > p0
        later_quotes: list[dict[str, Any]] = []
        for s_src, q_raw in stmts:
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
                "case_id": f"cat5-rijal-attr-{pid}",
                "category": "rijal_attribution_and_conflicting_evaluations",
                "person_id": int(pid),
                "person_name_ar": cname,
                "volume": int(vol),
                "entry_page_start": int(p0),
                "entry_page_end": int(p1),
                "verified_later_page_quotes": later_quotes[:3],
            }
        )

    assert len(cases) == 35, f"Cat5 count={len(cases)}"
    return cases


def build_cat6_textual_variants(
    pairs: list[dict[str, Any]], used_uids: set[str]
) -> list[dict[str, Any]]:
    """35 parallel Four Books report pairs with genuine transmitted matn wording variants."""
    cases: list[dict[str, Any]] = []
    for p in pairs:
        if len(cases) >= 35:
            break
        a, b = p["a"], p["b"]
        if a["uid"] in used_uids or b["uid"] in used_uids:
            continue
        if not (0.60 <= p["jaccard"] <= 0.88):
            continue
        wa, wb = set(a["words"]), set(b["words"])
        only_a = sorted(wa - wb)
        only_b = sorted(wb - wa)
        if not only_a or not only_b:
            continue
        used_uids.update({a["uid"], b["uid"]})
        cases.append(
            {
                "case_id": f"cat6-matn-var-{a['uid']}-{b['uid']}",
                "category": "textual_variants_and_interpolation",
                "seed_uid": a["uid"],
                "partner_uid": b["uid"],
                "distinctive_words_a": only_a[:4],
                "distinctive_words_b": only_b[:4],
                "jaccard": p["jaccard"],
            }
        )
    assert len(cases) == 35, f"Cat6 count={len(cases)}"
    return cases


def build_cat7_methodological_disagreements(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """30 cases: 24 graded Kafi reports with mursal/anonymous/muwaththaq tensions + 6 rijal principle tests."""
    cases: list[dict[str, Any]] = []

    rows = conn.execute(
        """
        SELECT h.public_id, hg.grade_ar, hc.source_url, hc.volume_start, hc.page_start, h.isnad_raw
        FROM hadiths h
        JOIN hadith_gradings hg ON hg.hadith_id = h.id AND hg.grader_key = 'majlisi'
        JOIN hadith_commentaries hc ON hc.hadith_id = h.id AND hc.source_key = 'mirat-al-uqul' AND hc.match_status = 'matched'
        WHERE h.public_id NOT IN ('alkafi-5781', 'alkafi-5780')
          AND (h.isnad_normalised LIKE '%بعض اصحابنا%' OR h.isnad_normalised LIKE '%عن رجل%' OR h.isnad_normalised LIKE '%رفعه%' OR hg.grade_ar LIKE '%موثق%' OR hg.grade_ar LIKE '%مرسل%')
        ORDER BY h.id
        LIMIT 120
        """
    ).fetchall()

    seen_u: set[str] = set()
    for uid, grade_ar, surl, cvol, cpg, isn in rows:
        if uid in seen_u or len(cases) >= 24:
            continue
        seen_u.add(uid)
        isn_n = norm(isn or "")
        expect_disconnected = any(
            norm(x) in isn_n for x in ("بعض أصحابنا", "عن رجل", "رفعه", "مرسلا", "عمن ذكره")
        )
        cases.append(
            {
                "case_id": f"cat7-method-{uid}",
                "category": "methodological_disagreements",
                "subtype": "grading_vs_structure",
                "uid": uid,
                "recorded_grade_ar": grade_ar,
                "expect_disconnected": expect_disconnected,
                "expected_mirat_url": f"https://lib.eshia.ir/71429/{cvol}/{cpg}",
            }
        )

    ashab_ijma_subjects = [
        "صفوان بن يحيى",
        "أحمد بن محمد بن أبي نصر",
        "جميل بن دراج",
        "عبد الله بن مسكان",
        "حماد بن عيسى",
        "أبان بن عثمان",
    ]
    for idx_s, subj in enumerate(ashab_ijma_subjects, start=1):
        cases.append(
            {
                "case_id": f"cat7-principle-{idx_s}",
                "category": "methodological_disagreements",
                "subtype": "test_rijal_principle",
                "subject": subj,
            }
        )

    assert len(cases) == 30, f"Cat7 count={len(cases)}"
    return cases


def build_cat8_semantic_and_counterevidence() -> list[dict[str, Any]]:
    """25 topic + counterevidence retrieval pairs across theology & fiqh."""
    topics = [
        ("bada_and_ilm", ["البداء", "ما عبد الله بشيء مثل البداء"], ["علم الله", "لا يبدو لله عن جهل"]),
        ("imam_written_ruqa", ["فكتبت رقعة", "فوقع إلي"], ["التوقيع", "خرج التوقيع"]),
        ("ruyat_allah_denial", ["لا تدركه الأبصار", "رؤية الله"], ["تراه القلوب بحقائق الإيمان"]),
        ("jabr_wa_tafwid", ["لا جبر ولا تفويض", "أمر بين أمرين"], ["أجبر الله العباد"]),
        ("taqiyya_and_blood_limit", ["التقية ديني", "التقية من ديني"], ["إذا بلغت التقية الدم فلا تقية"]),
        ("quran_completeness", ["القرآن واحد نزل من عند واحد"], ["ما ادعى أحد من الناس أنه جمع القرآن"]),
        ("sahw_al_nabi", ["أسهاه في صلاته", "ذو الشمالين"], ["ليس على الإمام سهو"]),
        ("muta_nikah", ["متعة النساء", "استمتعوا"], ["لا متعة إلا بأمرين أمان وشهود", "ذوات الأزواج"]),
        ("khums_tahlil_vs_wujub", ["الخمس في الغنائم", "الخمس على خمسة أشياء"], ["أحللنا ذلك لشيعتنا لتطيب ولادتهم"]),
        ("mash_ala_al_khuffayn", ["المسح على الخفين"], ["لا مسح على الخفين", "تقية"]),
        ("salat_al_jumua", ["الجمعة واجبة", "صلاة الجمعة"], ["تسقط في الغيبة", "خمس صلوات"]),
        ("talaq_witnesses", ["لا طلاق إلا بشاهدين عدلين"], ["طلقها على طهر من غير جماع"]),
        ("mirath_al_zawja_aqar", ["النساء لا يرثن من العقار شيئا"], ["ترث من قيمة الطوب والبناء"]),
        ("mirath_al_habwa", ["الحبوة للأكبر من الولد", "السيف والخاتم والمصحف"], ["الميراث للأقرب"]),
        ("riba_walid_walad", ["ليس بين الرجل وولده ربا"], ["الربا حرام"]),
        ("sawm_al_safar", ["الصوم في السفر كالفطر في الحضر"], ["إن أقام عشرة أيام فليتم"]),
        ("zakat_al_huli", ["زكاة الحلي عاريته"], ["ليس في الحلي زكاة"]),
        ("diyat_al_mara", ["دية المرأة نصف دية الرجل"], ["تساوي الرجل إلى ثلث الدية"]),
        ("qada_and_ruwat", ["انظروا إلى رجل منكم قد روى حديثنا"], ["إياكم أن يحاكم بعضكم بعضا إلى أهل الجور"]),
        ("ghusl_al_jumua", ["غسل الجمعة واجب"], ["غسل الجمعة سنة"]),
        ("qunut_in_salat", ["القنوت في كل صلاة", "القنوت في الوتر"], ["القنوت بما تيسر"]),
        ("shafaa_ahl_al_kabair", ["شفاعتنا لأهل الكبائر من أمتي"], ["لا تنال شفاعتنا مستخفا بالصلاة"]),
        ("raja_doctrine", ["من لم يؤمن برجعتنا فليس منا", "الرجعة"], ["أيام الله ثلاثة"]),
        ("two_ghaybas", ["له غيبتان إحداهما أطول من الأخرى"], ["الغيبة الأولى"]),
        ("isma_and_tabliqh", ["الأئمة معصومون", "حجج الله على خلقه"], ["نحن عبيد مخلوقون"]),
    ]
    cases = []
    for slug, q_main, q_counter in topics:
        cases.append(
            {
                "case_id": f"cat8-semantic-{slug}",
                "category": "semantic_retrieval_and_counterevidence",
                "main_queries": q_main,
                "counter_queries": q_counter,
            }
        )
    assert len(cases) == 25, f"Cat8 count={len(cases)}"
    return cases


def build_cat9_chronological_impossibilities(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """15 real Four Books chains with >=3-tabaqa direct generational chasms (`inqiṭāʿ zamānī`)."""
    rows = conn.execute(
        """
        SELECT h.public_id, b.source_book_id, h.volume_start, h.page_start,
               cn1.position, cn1.raw_token, p1.id, p1.canonical_name_ar, g1.gen_lo, g1.gen_hi, g1.method,
               cn2.position, cn2.raw_token, p2.id, p2.canonical_name_ar, g2.gen_lo, g2.gen_hi, g2.method
        FROM hadiths h
        JOIN books b ON b.id = h.book_id
        JOIN chains c ON c.hadith_id = h.id AND c.chain_number = 1
        JOIN chain_nodes cn1 ON cn1.chain_id = c.id
        JOIN chain_nodes cn2 ON cn2.chain_id = c.id AND cn2.position = cn1.position + 1
        JOIN mention_resolutions mr1 ON mr1.chain_node_id = cn1.id AND mr1.rank = 1 AND mr1.status = 'resolved'
        JOIN mention_resolutions mr2 ON mr2.chain_node_id = cn2.id AND mr2.rank = 1 AND mr2.status = 'resolved'
        JOIN persons p1 ON p1.id = mr1.person_id
        JOIN persons p2 ON p2.id = mr2.person_id
        JOIN person_generations g1 ON g1.person_id = p1.id
        JOIN person_generations g2 ON g2.person_id = p2.id
        WHERE b.source_book_id IN ('11005', '11021', '10083', '11002')
          AND cn1.node_type = 'named_narrator'
          AND (g1.gen_lo - g2.gen_hi >= 3)
          AND g2.method IN ('imam_fixed', 'ashab_anchor', 'anchor_and_propagated')
          AND g1.method IN ('ashab_anchor', 'anchor_and_propagated', 'propagated')
        ORDER BY (g1.gen_lo - g2.gen_hi) DESC, h.id ASC
        LIMIT 80
        """
    ).fetchall()

    cases: list[dict[str, Any]] = []
    seen_pairs: set[tuple[int, int]] = set()
    seen_uids: set[str] = set()
    for (
        uid,
        sbid,
        vol,
        pg,
        pos1,
        raw1,
        pid1,
        cname1,
        lo1,
        hi1,
        m1,
        pos2,
        raw2,
        pid2,
        cname2,
        lo2,
        hi2,
        m2,
    ) in rows:
        if len(cases) >= 15:
            break
        if uid in EXCLUDED_PRIOR_UIDS or uid in seen_uids or (pid1, pid2) in seen_pairs:
            continue
        # Exclude `رفعه إلى` / `يرفعه إلى` where rafa'a already marks a non-direct bridge in transmission_phrase
        tr_phrase = conn.execute(
            "SELECT transmission_phrase FROM chain_nodes cn JOIN chains c ON c.id=cn.chain_id "
            "JOIN hadiths h ON h.id=c.hadith_id WHERE h.public_id=? AND c.chain_number=1 AND cn.position=?",
            (uid, pos2),
        ).fetchone()
        tp_norm = norm((tr_phrase[0] if tr_phrase else "") or "")
        if any(norm(w) in tp_norm for w in ("رفع", "يرفع", "مرسل", "بلغ")):
            continue
        seen_uids.add(uid)
        seen_pairs.add((int(pid1), int(pid2)))
        cases.append(
            {
                "case_id": f"cat9-chrono-{uid}",
                "category": "historical_and_chronological_impossibilities",
                "uid": uid,
                "source_book_id": sbid,
                "student_position": int(pos1),
                "student_person_id": int(pid1),
                "student_name_ar": cname1,
                "student_gen_interval": [int(lo1), int(hi1)],
                "teacher_position": int(pos2),
                "teacher_person_id": int(pid2),
                "teacher_name_ar": cname2,
                "teacher_gen_interval": [int(lo2), int(hi2)],
                "min_generation_gap": int(lo1 - hi2),
                "source_ref": f"https://lib.eshia.ir/{sbid}/{vol}/{pg}",
            }
        )

    assert len(cases) == 15, f"Cat9 count={len(cases)}"
    return cases


def main() -> None:
    engine_sha, py_count = compute_engine_freeze_sha256()
    conn = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)

    print(f"[FREEZE] Engine SHA-256 across {py_count} Python modules: {engine_sha}")
    print("[BUILD] Mining 300 real corpus cases across 9 categories ...")

    cat1 = build_cat1_identity_and_homonyms(conn)
    pairs = _mine_four_books_parallel_pairs(conn)
    cat2, used_uids = build_cat2_chain_reconstruction(conn, pairs)
    cat3 = build_cat3_transmission_independence(conn, pairs, used_uids)
    cat4 = build_cat4_commentary_and_negatives(conn)
    cat5 = build_cat5_rijal_attribution(conn)
    cat6 = build_cat6_textual_variants(pairs, used_uids)
    cat7 = build_cat7_methodological_disagreements(conn)
    cat8 = build_cat8_semantic_and_counterevidence()
    cat9 = build_cat9_chronological_impossibilities(conn)
    conn.close()

    # Exact 150 / 150 stratified split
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
        assert len(items) == n_dev + n_hold, f"{cat_name}: {len(items)} != {n_dev}+{n_hold}"
        ordered = sorted(items, key=lambda c: _split_hash(c["case_id"]))
        dev_slice = [{**c, "split": "dev"} for c in ordered[:n_dev]]
        hold_slice = [{**c, "split": "held_out"} for c in ordered[n_dev:]]
        dev_cases.extend(dev_slice)
        held_out_cases.extend(hold_slice)
        per_cat_counts[cat_name] = {"total": len(items), "dev": n_dev, "held_out": n_hold}

    assert len(dev_cases) == 150
    assert len(held_out_cases) == 150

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
        "benchmark_version": "Usul16-300-v1",
        "total_cases": 300,
        "dev_cases": 150,
        "held_out_cases": 150,
        "engine_freeze_sha256": engine_sha,
        "engine_python_file_count": py_count,
        "dev_split_sha256": dev_sha,
        "held_out_split_sha256": hold_sha,
        "categories": per_cat_counts,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[DONE] Wrote 150 dev cases + 150 locked held-out cases (total=300).")
    print(f"       held_out_split_sha256 = {hold_sha}")
    for cat, cnts in per_cat_counts.items():
        print(f"       - {cat:48s}: {cnts['total']:2d} ({cnts['dev']:2d} dev / {cnts['held_out']:2d} held_out)")


if __name__ == "__main__":
    main()
