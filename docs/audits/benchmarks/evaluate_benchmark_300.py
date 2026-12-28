"""Strict evaluator for the 300-case Usul16 Scholar Benchmark (`150 dev` + `150 held_out`).

Enforces held-out integrity:
- Always verifies `Usul16-Benchmark-HeldOut-150.json` SHA-256 against `Usul16-Benchmark-300-Manifest.json`.
- With `--require-frozen`, verifies the engine source tree SHA-256 matches `engine_freeze_sha256`.
- `--show-dev-failures` prints failure details ONLY for `dev` split cases — never exposing `held_out` case IDs or UIDs.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import time
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
os.chdir(REPO_ROOT / "eshia-research")

from eshia_research.mcp import server
from eshia_research.normalise import normalise_arabic_persian as norm

BENCH_DIR = REPO_ROOT / "docs" / "audits" / "benchmarks"


def compute_engine_sha256() -> str:
    src_root = REPO_ROOT / "eshia-research" / "src" / "eshia_research"
    h = hashlib.sha256()
    for p in sorted(src_root.rglob("*.py")):
        h.update(p.relative_to(src_root).as_posix().encode("utf-8"))
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def evaluate_case(case: dict[str, Any]) -> tuple[bool, str]:
    cat = case["category"]

    if cat == "narrator_identity_and_homonyms":
        sub = case["subtype"]
        if sub == "relational_non_identity":
            dos = server.get_narrator_dossier(person_id=case["person_id"], include_occurrences_limit=0)
            members = {m["person_id"] for m in dos["same_person_cluster"]["members"]}
            if case["distinct_related_person_id"] in members:
                return False, f"Merged related person {case['distinct_related_person_id']} into {case['person_id']}"
            return True, "ok"
        if sub == "negated_tamyiz_no_merge":
            dos = server.get_narrator_dossier(person_id=case["person_id"], include_occurrences_limit=0)
            members = {m["person_id"] for m in dos["same_person_cluster"]["members"]}
            tents = dos["same_person_cluster"].get("tentative_identity_links") or []
            if len(members) > 1:
                # Check if any same_person_as edge came from negated union quote
                edges = dos["same_person_cluster"].get("same_person_edges") or []
                for ed in edges:
                    ev = norm(ed.get("evidence_quote") or "")
                    if any(norm(x) in ev for x in ("لا يمكن اتحاد", "مغايرت", "هو غير", "فساد ما قيل")):
                        return False, f"Negated tamyiz merged into cluster: {ed}"
            for t in tents:
                ev = norm(t.get("evidence_quote") or "")
                if any(norm(x) in ev for x in ("لا يمكن اتحاد", "مغايرت", "هو غير", "فساد ما قيل")):
                    return False, f"Negated tamyiz wrongly listed as tentative link: {t}"
            return True, "ok"
        if sub == "hedged_tamyiz_quarantine":
            dos = server.get_narrator_dossier(person_id=case["person_id"], include_occurrences_limit=0)
            members = {m["person_id"] for m in dos["same_person_cluster"]["members"]}
            ht = case.get("hedged_target_person_id")
            if ht is not None and ht in members:
                return False, f"Hedged target {ht} collapsed into confirmed cluster of {case['person_id']}"
            return True, "ok"
        if sub == "shared_homonym_disambiguation":
            lkp = server.lookup_chain_name(name=case["query_name"], limit=5)
            if lkp.get("status") != "ok" or not lkp.get("names"):
                return False, f"lookup_chain_name failed on {case['query_name']}"
            top = lkp["names"][0]
            if top["candidate_person_count"] < case["min_candidates"]:
                return False, f"Expected >={case['min_candidates']} candidates, got {top['candidate_person_count']}"
            dos_n = server.get_narrator_dossier(name=case["query_name"], include_occurrences_limit=0)
            if dos_n.get("status") != "ambiguous_name" and not dos_n.get("homonym_candidates"):
                return False, f"Homonym {case['query_name']} neither flagged ambiguous_name nor returned homonym_candidates"
            return True, "ok"

    if cat == "chain_reconstruction_and_omitted_links":
        s_uid, p_uid = case["seed_uid"], case["partner_uid"]
        d_s = server.get_report_detail(uid=s_uid, find_parallels=True)
        d_p = server.get_report_detail(uid=p_uid, find_parallels=True)
        p_from_s = set((d_s.get("parallels") or {}).get("all_primary_witness_uids") or [])
        p_from_p = set((d_p.get("parallels") or {}).get("all_primary_witness_uids") or [])
        if p_uid not in p_from_s or s_uid not in p_from_p:
            return False, f"Asymmetric or missed parallel between {s_uid} ({p_from_s}) and {p_uid} ({p_from_p})"
        rec = server.reconstruct_isnad_variants(seed_uid=s_uid)
        if rec.get("status") != "ok":
            return False, f"reconstruct_isnad_variants returned {rec.get('status')}: {rec.get('error')}"
        if p_uid not in set(rec.get("evaluated_witness_uids") or []):
            return False, f"Partner {p_uid} missing from evaluated_witness_uids"
        if not (rec.get("isnad_alignment") or {}).get("discrepancies"):
            return False, f"No aligned slot discrepancies detected between {s_uid} and {p_uid}"
        return True, "ok"

    if cat == "transmission_independence":
        wids = list(case["witness_ids"])
        r_fwd = server.compute_witness_ledger(witness_ids=wids, mode="conservative")
        r_rev = server.compute_witness_ledger(witness_ids=list(reversed(wids)), mode="conservative")
        if r_fwd != r_rev:
            return False, f"Permutation order dependence on {wids}"
        r_dup = server.compute_witness_ledger(witness_ids=wids + [wids[0]], mode="conservative")
        if r_dup != r_fwd:
            return False, f"Duplication changed ledger on {wids}"
        if r_fwd["independent_witness_count"] != case["expected_independent_witnesses"]:
            return (
                False,
                f"Expected independent_witness_count={case['expected_independent_witnesses']}, got {r_fwd['independent_witness_count']}",
            )
        if "expected_compiler_authorities" in case:
            got_ca = r_fwd["independence_metrics"]["independent_compiler_authorities"]
            if got_ca != case["expected_compiler_authorities"]:
                return False, f"Expected compiler_authorities={case['expected_compiler_authorities']}, got {got_ca}"
        if "expected_vdp" in case:
            got_vdp = r_fwd["independence_metrics"]["vertex_disjoint_transmission_routes"]
            if got_vdp != case["expected_vdp"]:
                return False, f"Expected vertex_disjoint={case['expected_vdp']}, got {got_vdp}"
        return True, "ok"

    if cat == "compiler_and_transmitter_commentary":
        det = server.get_report_detail(uid=case["uid"], find_parallels=False)
        txt = det["dossier"]["text"]
        eff_n = norm(txt["effective_matn_raw"] or "")
        if case["subtype"] == "positive_commentary_separation":
            layers = txt.get("compiler_commentary") or []
            if not layers:
                return False, f"No compiler_commentary segmented on {case['uid']}"
            forb_n = norm(case["forbidden_in_matn"])
            if forb_n in eff_n:
                return False, f"Forbidden phrase {case['forbidden_in_matn']!r} leaked into effective_matn_raw of {case['uid']}"
            if not any(l["layer_type"] == case["expected_layer_type"] for l in layers):
                return False, f"Expected layer_type={case['expected_layer_type']}, got {[l['layer_type'] for l in layers]}"
            return True, "ok"
        else:
            layers = txt.get("compiler_commentary") or []
            if layers:
                return False, f"False-positive commentary cut on pure narration {case['uid']}: {layers[0]['trigger_phrase']!r}"
            if norm(case["must_preserve_phrase"]) not in eff_n:
                return False, f"Truncated must_preserve_phrase {case['must_preserve_phrase']!r} on {case['uid']}"
            return True, "ok"

    if cat == "rijal_attribution_and_conflicting_evaluations":
        dos = server.get_narrator_dossier(person_id=case["person_id"], verbose=True, include_occurrences_limit=0)
        stmts = dos.get("statements_side_by_side") or []
        if not stmts:
            return False, f"Empty statements_side_by_side on person {case['person_id']}"
        for st in stmts:
            if st["source_name"] == "barqi" and any(
                norm(x) in norm(st["quote_raw"]) for x in ("قال الكشي", "قال النجاشي", "قال الشيخ")
            ):
                return False, f"Barqi statement swallowed later source on person {case['person_id']}"
        for vq in case["verified_later_page_quotes"]:
            qpref = vq["quote_prefix_norm"]
            matched_st = [s for s in stmts if norm(s["quote_raw"]).startswith(qpref[:25])]
            if not matched_st:
                return False, f"Could not find verified quote {qpref!r} in statements_side_by_side"
            if not any(s.get("statement_page") == vq["expected_page"] for s in matched_st):
                return (
                    False,
                    f"Wrong statement_page on person {case['person_id']}: expected {vq['expected_page']}, got {[s.get('statement_page') for s in matched_st]}",
                )
        if not dos.get("evidence_by_dimension"):
            return False, f"Missing evidence_by_dimension on person {case['person_id']}"
        return True, "ok"

    if cat == "textual_variants_and_interpolation":
        s_uid, p_uid = case["seed_uid"], case["partner_uid"]
        rec = server.reconstruct_isnad_variants(seed_uid=s_uid)
        if rec.get("status") != "ok":
            return False, f"reconstruct_isnad_variants returned {rec.get('status')} on {s_uid}"
        if p_uid not in set(rec.get("evaluated_witness_uids") or []):
            return False, f"Partner {p_uid} not recovered by reconstruct_isnad_variants({s_uid})"
        mv = rec.get("matn_variants")
        if not mv or not mv.get("has_matn_variants"):
            return False, f"reconstruct_isnad_variants missing structured matn_variants comparison on {s_uid}/{p_uid}"
        if not mv.get("pairwise_differences"):
            return False, f"matn_variants.pairwise_differences empty on {s_uid}/{p_uid}"
        return True, "ok"

    if cat == "methodological_disagreements":
        if case["subtype"] == "grading_vs_structure":
            det = server.get_report_detail(uid=case["uid"], find_parallels=False)
            dos = det["dossier"]
            comm_urls = [c.get("source_url") for c in dos.get("commentaries") or []]
            if case["expected_mirat_url"] not in comm_urls:
                return False, f"Missing canonical Mir'at URL {case['expected_mirat_url']} in {comm_urls}"
            mc = dos.get("methodology_comparison") or {}
            if not mc.get("recorded_classical_judgments"):
                return False, f"Missing recorded_classical_judgments on {case['uid']}"
            if case["expect_disconnected"] and mc.get("is_formally_connected") is not False:
                return False, f"Expected is_formally_connected=False on {case['uid']}"
            return True, "ok"
        else:
            trp = server.test_rijal_principle(subject=case["subject"])
            if trp.get("status") != "ok":
                return False, f"test_rijal_principle failed on {case['subject']}: {trp}"
            if trp["corpus_transmission_census"]["total_four_books_outgoing_links_scanned"] <= 0:
                return False, f"Zero outgoing links scanned for {case['subject']}"
            return True, "ok"

    if cat == "semantic_retrieval_and_counterevidence":
        r_main = server.query_topic_hadiths(queries=case["main_queries"], max_groups_returned=10)
        r_cnt = server.query_topic_hadiths(queries=case["counter_queries"], max_groups_returned=10)
        m_hits = r_main["coverage_ledger"]["deduplication"]["raw_matched_reports"]
        c_hits = r_cnt["coverage_ledger"]["deduplication"]["raw_matched_reports"]
        if m_hits <= 0:
            return False, f"0 main_queries hits for {case['case_id']}: {case['main_queries']}"
        if c_hits <= 0:
            return False, f"0 counter_queries hits for {case['case_id']}: {case['counter_queries']}"
        return True, "ok"

    if cat == "historical_and_chronological_impossibilities":
        uid = case["uid"]
        det = server.get_report_detail(uid=uid, find_parallels=False)
        dos_anom = det["dossier"].get("chronological_anomalies") or []
        wl = server.compute_witness_ledger(witness_ids=[uid], mode="conservative")
        wl_anom = (wl["witnesses"][0].get("chronological_anomalies") if wl.get("witnesses") else None) or []
        if not dos_anom or not wl_anom:
            return (
                False,
                f"Missing chronological_anomalies on {uid} (gap>={case['min_generation_gap']} tabaqat: {case['student_name_ar']} -> {case['teacher_name_ar']})",
            )
        return True, "ok"

    return False, f"Unknown category {cat}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=("dev", "held_out", "all"), default="all")
    ap.add_argument("--require-frozen", action="store_true")
    ap.add_argument("--show-dev-failures", action="store_true")
    args = ap.parse_args()

    t0 = time.perf_counter()
    manifest = json.loads((BENCH_DIR / "Usul16-Benchmark-300-Manifest.json").read_text(encoding="utf-8"))
    hold_bytes = (BENCH_DIR / "Usul16-Benchmark-HeldOut-150.json").read_bytes()
    actual_hold_sha = hashlib.sha256(hold_bytes).hexdigest()
    assert actual_hold_sha == manifest["held_out_split_sha256"], (
        f"TAMPER DETECTED on HeldOut-150! Expected {manifest['held_out_split_sha256']}, got {actual_hold_sha}"
    )

    cur_engine_sha = compute_engine_sha256()
    is_frozen = cur_engine_sha == manifest["engine_freeze_sha256"]
    if args.require_frozen:
        assert is_frozen, (
            f"Engine is NOT frozen! Expected {manifest['engine_freeze_sha256']}, got {cur_engine_sha}"
        )

    print(f"[INTEGRITY] HeldOut-150 SHA-256 VERIFIED ({actual_hold_sha[:16]}...)")
    print(f"[ENGINE]    Current SHA-256 = {cur_engine_sha[:16]}... (matches_freeze={is_frozen})")

    splits_to_run: list[tuple[str, list[dict[str, Any]]]] = []
    if args.split in ("dev", "all"):
        dev_data = json.loads((BENCH_DIR / "Usul16-Benchmark-Dev-150.json").read_text(encoding="utf-8"))
        splits_to_run.append(("dev", dev_data["cases"]))
    if args.split in ("held_out", "all"):
        hold_data = json.loads(hold_bytes.decode("utf-8"))
        splits_to_run.append(("held_out", hold_data["cases"]))

    for split_name, cases in splits_to_run:
        cat_pass: dict[str, int] = defaultdict(int)
        cat_tot: dict[str, int] = defaultdict(int)
        dev_failures: list[tuple[str, str, str]] = []
        tot_pass = 0
        for c in cases:
            cat = c["category"]
            cat_tot[cat] += 1
            try:
                ok, msg = evaluate_case(c)
            except Exception as exc:
                ok, msg = False, f"EXCEPTION: {type(exc).__name__}: {exc}"
            if ok:
                tot_pass += 1
                cat_pass[cat] += 1
            elif split_name == "dev" and args.show_dev_failures:
                dev_failures.append((cat, c["case_id"], msg))

        print(f"\n=== SPLIT: {split_name.upper()} — {tot_pass}/{len(cases)} PASSED ({100.0 * tot_pass / len(cases):.1f}%) ===")
        for cat in manifest["categories"]:
            if cat_tot[cat]:
                print(f"  {cat:48s}: {cat_pass[cat]:2d}/{cat_tot[cat]:2d}")

        if split_name == "dev" and args.show_dev_failures and dev_failures:
            print(f"\n--- DEV FAILURES ({len(dev_failures)} total; HeldOut details strictly suppressed) ---")
            for cat, cid, msg in dev_failures:
                print(f"  [{cat}] {cid}: {msg}")

    print(f"\nCompleted evaluation in {time.perf_counter() - t0:.1f}s.")


if __name__ == "__main__":
    main()
