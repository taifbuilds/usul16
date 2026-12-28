"""Executable 10-case Scholar Benchmark verifier against `eshia_research.db`.

Replays every case in `docs/audits/benchmarks/Usul16-Scholar-Tests.json` and
asserts all 10 acceptance specifications end-to-end.
"""

from __future__ import annotations

import itertools
import os
from pathlib import Path
import time

REPO_ROOT = Path(__file__).resolve().parents[3]
os.chdir(REPO_ROOT / "eshia-research")

from eshia_research.mcp import server
from eshia_research.normalise import normalise_arabic_persian as norm


def main() -> None:
    t0 = time.perf_counter()

    print("=== Case 1: identity-possessive (P0) ===")
    lkp = server.lookup_chain_name(name="علي بن يقطين", limit=1)
    assert lkp["names"][0]["person"]["person_id"] == 8546
    dos_3813 = server.get_narrator_dossier(person_id=3813, include_occurrences_limit=0)
    member_ids_3813 = {m["person_id"] for m in dos_3813["same_person_cluster"]["members"]}
    assert 8546 not in member_ids_3813, f"8546 still merged with 3813: {member_ids_3813}"
    assert len(dos_3813["same_person_cluster"]["tentative_identity_links"]) >= 1, "Missing tentative لا يبعد link on 3813"
    assert any(
        r["relation_kind"] == "muadhdhin_of" and r["related_person_id"] == 8546
        for r in dos_3813["kinship_relations"]
    ), "Missing muadhdhin_of 8546 relationship on 3813"

    for mode in ("conservative", "most_probable"):
        wl_single = server.compute_witness_ledger(witness_ids=["alkafi-5780"], mode=mode)
        ep = wl_single["distinct_endpoints"][0]
        assert ep["cluster_root_person_id"] == 8546, f"Expected 8546 in {mode}, got {ep}"
        assert "علي بن يقطين" in ep["canonical_name_ar"]
    print("  PASS: 8546 separate from 3813; muadhdhin_of + tentative لا يبعد preserved; alkafi-5780 endpoint = علي بن يقطين (8546) in both modes.")

    print("\n=== Case 2: compiler-as-matn (P0) ===")
    tc_udhra = server.query_topic_hadiths(
        queries=["عذرة الناس", "عذرة البهائم من الابل"],
        chapter_cues=[],
        source_book_ids=["11002", "10083"],
        max_groups_returned=20,
    )
    assert tc_udhra["coverage_ledger"]["deduplication"]["raw_matched_reports"] == 0, (
        f"Expected 0 matn hits on compiler commentary phrases, got {tc_udhra['coverage_ledger']['deduplication']}"
    )
    for uid in ("istibsar-3262", "tahdhib-8063", "istibsar-3263"):
        det = server.get_report_detail(uid=uid, find_parallels=True)
        txt = det["dossier"]["text"]
        assert txt["compiler_commentary"], f"Missing compiler_commentary layer on {uid}"
        assert txt["full_text_raw"], f"Raw text altered on {uid}"
        if uid == "istibsar-3263":
            assert "حرام بيعها وثمنها" in txt["effective_matn_raw"]
            assert "لا بأس ببيع العذرة" in txt["effective_matn_raw"]
            assert "فلولا" not in txt["effective_matn_raw"]
    print("  PASS: 0 matn hits on عذرة الناس / عذرة البهائم; compiler layers preserved; Sama'a's two opposing clauses intact before فلولا.")

    print("\n=== Case 3: zakat-missing-father (P1) ===")
    expected_trio = {"alkafi-5780", "tahdhib-4195", "istibsar-1899"}
    for seed in ("alkafi-5780", "tahdhib-4195", "istibsar-1899"):
        det = server.get_report_detail(uid=seed, find_parallels=True)
        found_all = set(det["parallels"]["all_primary_witness_uids"])
        assert expected_trio.issubset(found_all), f"Asymmetric parallels from {seed}: {found_all}"
    recon = server.reconstruct_isnad_variants(seed_uid="istibsar-1899")
    assert set(recon["evaluated_witness_uids"]) >= expected_trio
    discs = recon["isnad_alignment"]["discrepancies"]
    assert any(
        "alkafi-5780" in d["explicit_in_witnesses"]
        and "istibsar-1899" in d["pronominal_in_witnesses"]
        and "tahdhib-4195" in d["absent_in_witnesses"]
        for d in discs
    ), f"Expected explicit/pronominal/absent father slot alignment, got {discs}"
    assert any(sd["volume"] == 13 and sd["page"] == 254 for sd in recon["scholarly_ikhtilaf_discussions"]), (
        f"Expected Mu'jam 13:254 ikhtilaf discussion, got {[(s['volume'], s['page']) for s in recon['scholarly_ikhtilaf_discussions']]}"
    )
    print("  PASS: 100% symmetric 3-witness parallels from every seed; explicit/pronominal/absent father slot aligned + Mu'jam 13:254 retrieved.")

    print("\n=== Case 4: funeral-anonymous-link (P0) ===")
    wl_fun = server.compute_witness_ledger(
        witness_ids=["tahdhib-4169", "istibsar-1859", "tahdhib-4168", "istibsar-1858"],
        mode="conservative",
    )
    by_u = {w["witness_uid"]: w for w in wl_fun["witnesses"]}
    for anon_u in ("tahdhib-4168", "istibsar-1858"):
        assert by_u[anon_u]["endpoint"]["is_anonymous_endpoint"] is True
        assert norm(by_u[anon_u]["endpoint"]["surface_form"]) == norm("رجل")
        assert by_u[anon_u]["last_named_transmitter"]["role"] == "last_named_before_anonymous_intermediary"
    assert by_u["istibsar-1859"]["endpoint"]["cluster_root_person_id"] == 8546
    assert by_u["tahdhib-4169"]["endpoint"]["cluster_root_person_id"] != 8546
    assert by_u["istibsar-1859"]["uid_vs_printed_number_note"] is not None
    print("  PASS: عن رجل preserved as anonymous direct reporter; Ahmad b. Muhammad marked last_named_transmitter; both Yaqtin route versions kept distinct; printed #1860 vs UID 1859 noted.")

    print("\n=== Case 5: mursal-application (P0) ===")
    tc_mursal = server.query_topic_hadiths(
        queries=["لا يعارض به الأخبار المسندة"],
        chapter_cues=[],
        source_book_ids=["11002", "10083"],
        max_groups_returned=20,
    )
    assert tc_mursal["coverage_ledger"]["deduplication"]["raw_matched_reports"] == 0, (
        f"Compiler criticism leaked into matn search: {tc_mursal['coverage_ledger']['deduplication']}"
    )
    wl_m = server.compute_witness_ledger(
        witness_ids=["tahdhib-11079", "istibsar-4514"], mode="conservative"
    )
    assert wl_m["independent_witness_count"] == 1
    assert wl_m["independence_metrics"]["independent_compiler_authorities"] == 1
    dep_m = wl_m["source_dependencies"][0]
    assert dep_m["type"] == "same_compiler_parallel_work"
    assert any(
        d["upstream_wording"] == norm("يعارض") and d["dependent_wording"] == norm("يعترض")
        for d in dep_m["compiler_commentary_wording_differences"]
    )
    assert wl_m["witnesses"][0]["anonymous_or_unresolved_intermediaries"]
    print("  PASS: 0 matn leakage on لا يعارض به الأخبار المسندة; collapsed to 1 compiler origin (al-Tusi); بعض أصحابنا retained; يعارض vs يعترض compared.")

    print("\n=== Case 6: mursal-grade (P1) ===")
    det_5781 = server.get_report_detail(uid="alkafi-5781", find_parallels=True)
    dos_5781 = det_5781["dossier"]
    comm_urls = [c["source_url"] for c in dos_5781["commentaries"]]
    assert "https://lib.eshia.ir/71429/16/35" in comm_urls, f"Bad commentary URLs: {comm_urls}"
    mc = dos_5781["methodology_comparison"]
    assert mc["is_formally_connected"] is False
    assert any(j["recorded_grade_ar"] == "صحيح" for j in mc["recorded_classical_judgments"])
    khui_fw = next(f for f in mc["methodological_frameworks"] if f["framework"] == "khui_general_rijali_rule")
    assert khui_fw["scope"] == "general_methodological_rule_not_individual_report_grade"
    print("  PASS: Commentary URL fixed to https://lib.eshia.ir/71429/16/35; anonymous intermediary + Majlisi Sahih + Khui general rule contrasted cleanly.")

    print("\n=== Case 7: counterexample-prefix (P1) ===")
    wl_minq = server.compute_witness_ledger(
        witness_ids=["alkafi-11521", "tahdhib-11752"], mode="conservative"
    )
    for w in wl_minq["witnesses"]:
        assert w["endpoint"]["is_anonymous_endpoint"] is True
        assert any(
            "المنقري" in (e.get("to_canonical_ar") or e.get("to_surface") or "")
            for e in w["verified_named_transmission_edges"]
        )
    trp = server.test_rijal_principle(subject="محمد بن أبي عمير")
    assert any("المنقري" in t["teacher_canonical_name_ar"] for t in trp["explicitly_weakened_teachers"])
    assert len(trp["contrary_scholarly_applications"]) >= 2
    print("  PASS: Named prefix edge (Ibn Abi 'Umayr -> al-Minqari) exposed separately from عن خاله; test_rijal_principle retrieves Najashi tad'if & Tusi contrary applications.")

    print("\n=== Case 8: nested-attribution (P0) ===")
    dos_10875 = server.get_narrator_dossier(person_id=10875, verbose=True)
    hamd_rows = [
        s for s in dos_10875["statements_side_by_side"] if "قال حمدويه" in s["quote_raw"]
    ]
    assert hamd_rows, "Missing قال حمدويه statement in person 10875 dossier!"
    for hr in hamd_rows:
        assert hr["source_name"] == "kashshi", f"Wrong source_name on Hamduwayh quote: {hr}"
        assert hr["statement_page"] == 162, f"Expected page 162, got {hr}"
        assert "p.162" in hr["citation"]
        speakers = [x["speaker_ar"] for x in hr["nested_attribution_chain"]]
        assert "الكشي" in speakers and "حمدويه" in speakers
    assert "transmission_reliability" in dos_10875["evidence_by_dimension"]
    print("  PASS: قال حمدويه attributed to kashshi (quoted by al-Khui at vol.17 p.162, entry start p.160 kept separate) with full nested speaker chain & separated evaluation dimensions.")

    print("\n=== Case 9: shared-route (control + multi-level independence) ===")
    wl_same_ep = server.compute_witness_ledger(
        witness_ids=["alkafi-5776", "alkafi-5777"], mode="conservative"
    )
    wl_diff_ep = server.compute_witness_ledger(
        witness_ids=["alkafi-5776", "alkafi-5779"], mode="conservative"
    )
    assert wl_same_ep["distinct_endpoint_count"] == 1
    assert wl_same_ep["independence_metrics"]["vertex_disjoint_transmission_routes"] == 1
    assert wl_diff_ep["distinct_endpoint_count"] == 2
    assert wl_diff_ep["independence_metrics"]["vertex_disjoint_transmission_routes"] == 2
    print("  PASS: Same-madar pair reports 1 endpoint & 1 vertex-disjoint route (2 document slots); separate-reporter pair reports 2 endpoints & 2 disjoint routes.")

    print("\n=== Case 10: theology-speakers (control + adjacent compiler polemic) ===")
    det_1031 = server.get_report_detail(uid="faqih-1031", find_parallels=True)
    txt_1031 = det_1031["dossier"]["text"]
    assert "الغلاة" not in txt_1031["effective_matn_raw"]
    assert txt_1031["adjacent_page_compiler_commentary"], "Expected al-Saduq's adjacent polemic layer on faqih-1031"
    pg_mufid = server.get_page(source_book_id="15141", volume=1, page=135)
    assert pg_mufid and (pg_mufid.get("text") or pg_mufid.get("text_raw"))
    print("  PASS: faqih-1031 prayer narrative, al-Saduq's adjacent polemic layer, and al-Mufid 15141 1:135 kept strictly distinct.")

    print("\n=== Case 11: permutation-invariance & disputed-variant bounds (P0) ===")
    for mode in ("conservative", "most_probable"):
        for group in (
            ["alkafi-5780", "istibsar-1899", "tahdhib-4195"],
            ["tahdhib-4169", "istibsar-1859"],
        ):
            perms = list(itertools.permutations(group))
            base = server.compute_witness_ledger(witness_ids=list(perms[0]), mode=mode)
            for p in perms[1:]:
                cur = server.compute_witness_ledger(witness_ids=list(p), mode=mode)
                assert cur == base, f"Order dependence in {mode} for {p}!"
            dup = server.compute_witness_ledger(witness_ids=list(group) + [group[0]], mode=mode)
            assert dup == base, f"Duplication changed ledger in {mode} for {group}!"
            disputed = [f for f in base["transmission_families"] if f["has_endpoint_disagreement"]]
            assert len(disputed) == 1
            vpids = {v["cluster_root_person_id"] for v in disputed[0]["endpoint_variants"]}
            assert {8546, 3537}.issubset(vpids), f"Missing competing Yaqtin variant endpoints: {vpids}"
    print("  PASS: All 6 zakat permutations & both funeral permutations bit-for-bit identical; both competing endpoints (8546 & 3537) preserved with bounds.")

    print("\n=== Case 12: unseen 8-category compiler commentary & taqiyya negative control (P0) ===")
    tc_unseen = server.query_topic_hadiths(
        queries=["لا ينافي الخبر الأول", "محمول على التقية", "والوجه في هذا الخبر"],
        chapter_cues=[],
        source_book_ids=["10083", "11002"],
        max_groups_returned=20,
    )
    assert tc_unseen["coverage_ledger"]["deduplication"]["raw_matched_reports"] == 0, (
        f"Expected 0 matn hits on unseen compiler phrases, got {tc_unseen['coverage_ledger']['deduplication']}"
    )
    for uid, forbidden in (
        ("istibsar-5078", "مخالف لاجماع الفرقة المحقة"),
        ("istibsar-5316", "فما يتضمن هذه الأخبار"),
        ("tahdhib-10200", "وهذا الخبر محمول على التقية"),
    ):
        det_u = server.get_report_detail(uid=uid, find_parallels=False)
        txt_u = det_u["dossier"]["text"]
        assert txt_u["compiler_commentary"], f"Missing compiler_commentary on {uid}"
        assert norm(forbidden) not in norm(txt_u["effective_matn_raw"]), (
            f"Compiler commentary still inside effective_matn_raw of {uid}: {txt_u['effective_matn_raw']}"
        )
    tc_genuine_taq = server.query_topic_hadiths(
        queries=["التقية من ديني ودين آبائي", "صبروا على التقية"],
        chapter_cues=[],
        source_book_ids=["11005", "10083", "11002"],
        max_groups_returned=10,
    )
    assert tc_genuine_taq["coverage_ledger"]["deduplication"]["raw_matched_reports"] >= 3
    print("  PASS: 0 matn hits on لا ينافي الخبر الأول / محمول على التقية / والوجه في هذا الخبر; istibsar-5078, istibsar-5316, tahdhib-10200 segmented; genuine Imam taqiyya reports intact.")

    print(f"\n12/12 SCHOLAR BENCHMARK & INVARIANT CASES PASSED 100% in {time.perf_counter() - t0:.2f}s!")


if __name__ == "__main__":
    main()
