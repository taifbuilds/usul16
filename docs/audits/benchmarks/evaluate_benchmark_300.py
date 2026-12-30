"""Strict, mutation-proof evaluator for the 300-case Usul16 Scholar Benchmark (`150 dev` + `150 held_out`).

Enforces held-out integrity & fabricated-evidence rejection:
- Always verifies both `Usul16-Benchmark-Dev-150.json` and `Usul16-Benchmark-HeldOut-150.json`
  SHA-256 checksums against `Usul16-Benchmark-300-Manifest.json` using explicit `ValueError`
  exceptions (never `assert`, which `python -O` strips).
- With `--require-frozen`, verifies the engine source tree SHA-256 matches `engine_freeze_sha256`.
- `--show-dev-failures` prints failure details ONLY for `dev` split cases — never exposing `held_out` case IDs or UIDs.
- NOTE (`audit_checks.py` AST extraction compatibility): `evaluate_case` is self-contained and
  depends only on `server`, `norm`, `re`, and Python built-ins.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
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
            if not isinstance(dos, dict) or dos.get("status") != "ok":
                return False, f"get_narrator_dossier failed on {case['person_id']}"
            members = {m["person_id"] for m in (dos.get("same_person_cluster") or {}).get("members") or []}
            if case["person_id"] not in members:
                return False, f"Subject {case['person_id']} missing from own cluster"
            if case["distinct_related_person_id"] in members:
                return False, f"Merged related person {case['distinct_related_person_id']} into {case['person_id']}"
            return True, "ok"
        if sub == "negated_tamyiz_no_merge":
            dos = server.get_narrator_dossier(person_id=case["person_id"], include_occurrences_limit=0)
            if not isinstance(dos, dict) or dos.get("status") != "ok":
                return False, f"get_narrator_dossier failed on {case['person_id']}"
            members = {m["person_id"] for m in (dos.get("same_person_cluster") or {}).get("members") or []}
            if case["person_id"] not in members:
                return False, f"Subject {case['person_id']} missing from own cluster"
            tents = dos["same_person_cluster"].get("tentative_identity_links") or []
            if len(members) > 1:
                edges = (
                    dos["same_person_cluster"].get("same_person_relations")
                    or dos["same_person_cluster"].get("same_person_edges")
                    or []
                )
                for ed in edges:
                    ev = norm(ed.get("evidence_quote") or ed.get("source_note") or "")
                    if any(norm(x) in ev for x in ("لا يمكن اتحاد", "مغايرت", "هو غير", "فساد ما قيل")):
                        return False, f"Negated tamyiz merged into cluster: {ed}"
            for t in tents:
                ev = norm(t.get("evidence_quote") or t.get("source_note") or "")
                if any(norm(x) in ev for x in ("لا يمكن اتحاد", "مغايرت", "هو غير", "فساد ما قيل")):
                    return False, f"Negated tamyiz wrongly listed as tentative link: {t}"
            return True, "ok"
        if sub == "hedged_tamyiz_quarantine":
            dos = server.get_narrator_dossier(person_id=case["person_id"], include_occurrences_limit=0)
            if not isinstance(dos, dict) or dos.get("status") != "ok":
                return False, f"get_narrator_dossier failed on {case['person_id']}"
            members = {m["person_id"] for m in (dos.get("same_person_cluster") or {}).get("members") or []}
            if case["person_id"] not in members:
                return False, f"Subject {case['person_id']} missing from own cluster"
            ht = case.get("hedged_target_person_id")
            if ht is not None and ht in members:
                return False, f"Hedged target {ht} collapsed into confirmed cluster of {case['person_id']}"
            return True, "ok"
        if sub == "shared_homonym_disambiguation":
            lkp = server.lookup_chain_name(name=case["query_name"], limit=5)
            if lkp.get("status") != "ok" or not lkp.get("names"):
                return False, f"lookup_chain_name failed on {case['query_name']}"
            top = lkp["names"][0]
            if top.get("candidate_person_count", 0) < case["min_candidates"]:
                return False, f"Expected >={case['min_candidates']} candidates, got {top.get('candidate_person_count')}"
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
        eval_uids = set(rec.get("evaluated_witness_uids") or [])
        if s_uid not in eval_uids or p_uid not in eval_uids:
            return False, f"Witness pair ({s_uid}, {p_uid}) missing from evaluated_witness_uids={eval_uids}"

        # Verify verbatim printed readings are preserved for both witnesses
        preserved = {
            pr.get("uid"): norm(str(pr.get("verbatim_isnad_raw") or ""))
            for pr in (rec.get("printed_readings_preserved") or [])
            if isinstance(pr, dict) and pr.get("uid")
        }
        if s_uid not in preserved or p_uid not in preserved:
            return False, f"Missing printed_readings_preserved for ({s_uid}, {p_uid})"
        s_probe = norm(case.get("short_isnad_probe") or "")
        l_probe = norm(case.get("long_isnad_probe") or "")
        if (s_probe and s_probe.split()[0] not in preserved[s_uid]) or (
            l_probe and l_probe.split()[0] not in preserved[p_uid]
        ):
            return False, f"Printed isnad probe mismatch on ({s_uid}, {p_uid})"

        valid_dtypes = {
            "intermediary_present_vs_omitted",
            "explicit_vs_pronominal_kin",
            "pronominal_kin_requiring_identification",
            "upper_tariq_referenced_vs_abbreviated",
            "anonymous_intermediary_present_vs_absent",
            "orthographic_variant_only",
        }
        exp_targets = [norm(t) for t in (case.get("expected_target_tokens") or []) if t]
        exp_dt = set(case.get("expected_discrepancy_types") or valid_dtypes)
        discs = (rec.get("isnad_alignment") or {}).get("discrepancies") or []
        slots = (rec.get("isnad_alignment") or {}).get("aligned_slots") or []
        slots_by_idx = {sl.get("slot_index"): sl for sl in slots if isinstance(sl, dict)}

        verified_discs = []
        for d in discs:
            if not isinstance(d, dict) or d.get("discrepancy_type") not in valid_dtypes:
                continue
            if d.get("discrepancy_type") not in exp_dt:
                continue
            s_idx = d.get("slot_index")
            t_name = norm(str(d.get("target_name_ar") or "")).replace(norm("ابن"), norm("بن"))
            if not isinstance(s_idx, int) or s_idx < 0 or s_idx >= len(slots) or s_idx not in slots_by_idx or not t_name:
                continue
            exp_u = set(d.get("explicit_in_witnesses") or [])
            pron_u = set(d.get("pronominal_in_witnesses") or [])
            abs_u = set(d.get("absent_in_witnesses") or [])
            anon_u = set(d.get("anonymous_in_witnesses") or [])
            involved = exp_u | pron_u | abs_u | anon_u
            if s_uid not in involved or p_uid not in involved:
                continue
            # Require s_uid and p_uid to each appear in EXACTLY ONE presence bucket
            # and occupy genuinely DIFFERENT states across both discrepancy buckets and witness_readings.
            states_s = (s_uid in exp_u, s_uid in pron_u, s_uid in abs_u, s_uid in anon_u)
            states_p = (p_uid in exp_u, p_uid in pron_u, p_uid in abs_u, p_uid in anon_u)
            if sum(states_s) != 1 or sum(states_p) != 1 or states_s == states_p:
                continue
            # Verify slot witness_readings exist and match the discrepancy's presence buckets
            sl_obj = slots_by_idx[s_idx]
            w_readings = sl_obj.get("witness_readings") if isinstance(sl_obj.get("witness_readings"), dict) else {}
            if s_uid not in w_readings or p_uid not in w_readings:
                continue
            pres_s = (w_readings.get(s_uid) or {}).get("presence")
            pres_p = (w_readings.get(p_uid) or {}).get("presence")
            if not pres_s or not pres_p or pres_s == pres_p:
                continue
            for u_chk in (s_uid, p_uid):
                pres_u = (w_readings.get(u_chk) or {}).get("presence")
                expected_pres_ok = (
                    (pres_u == "explicit" and u_chk in exp_u)
                    or (pres_u == "pronominal" and u_chk in pron_u)
                    or (pres_u == "absent" and u_chk in abs_u)
                    or (pres_u == "anonymous_intermediary" and u_chk in anon_u)
                    or (pres_u == "back_reference" and u_chk in exp_u)
                )
                if not expected_pres_ok:
                    w_readings = {}
                    break
            if not w_readings:
                continue
            slot_blob = " ".join(
                [
                    t_name,
                    norm(str(sl_obj.get("canonical_slot_label_ar") or "")),
                    norm(str((w_readings.get(s_uid) or {}).get("printed_surface") or "")),
                    norm(str((w_readings.get(p_uid) or {}).get("printed_surface") or "")),
                ]
            ).replace(norm("ابن"), norm("بن"))
            if exp_targets and not any(tok in slot_blob for tok in exp_targets):
                continue
            verified_discs.append(d)

        if not verified_discs:
            return (
                False,
                f"No ground-truth-verified slot discrepancy (targets={exp_targets}, types={exp_dt}) linking {s_uid} and {p_uid}",
            )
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
        if r_fwd.get("independent_witness_count") != case["expected_independent_witnesses"]:
            return (
                False,
                f"Expected independent_witness_count={case['expected_independent_witnesses']}, got {r_fwd.get('independent_witness_count')}",
            )
        if "expected_compiler_authorities" in case:
            got_ca = (r_fwd.get("independence_metrics") or {}).get("independent_compiler_authorities")
            if got_ca != case["expected_compiler_authorities"]:
                return False, f"Expected compiler_authorities={case['expected_compiler_authorities']}, got {got_ca}"
        if "expected_vdp" in case:
            got_vdp = (r_fwd.get("independence_metrics") or {}).get("vertex_disjoint_transmission_routes")
            if got_vdp != case["expected_vdp"]:
                return False, f"Expected vertex_disjoint={case['expected_vdp']}, got {got_vdp}"
        return True, "ok"

    if cat == "compiler_and_transmitter_commentary":
        det = server.get_report_detail(uid=case["uid"], find_parallels=False)
        txt = ((det.get("dossier") or {}).get("text")) or {}
        eff_n = norm(txt.get("effective_matn_raw") or "")
        if not eff_n:
            return False, f"Empty effective_matn_raw on {case['uid']}"
        if case["subtype"] == "positive_commentary_separation":
            layers = txt.get("compiler_commentary") or []
            if not layers:
                return False, f"No compiler_commentary segmented on {case['uid']}"
            forb_n = norm(case["forbidden_in_matn"])
            if forb_n in eff_n:
                return False, f"Forbidden phrase {case['forbidden_in_matn']!r} leaked into effective_matn_raw of {case['uid']}"
            if not any(
                isinstance(l, dict)
                and l.get("layer_type") == case["expected_layer_type"]
                and str(l.get("text_raw") or "").strip()
                for l in layers
            ):
                return False, f"Expected non-empty layer_type={case['expected_layer_type']}, got {layers}"
            return True, "ok"
        else:
            layers = txt.get("compiler_commentary") or []
            if layers:
                return False, f"False-positive commentary cut on pure narration {case['uid']}: {layers[0].get('trigger_phrase')!r}"
            if norm(case["must_preserve_phrase"]) not in eff_n:
                return False, f"Truncated must_preserve_phrase {case['must_preserve_phrase']!r} on {case['uid']}"
            return True, "ok"

    if cat == "rijal_attribution_and_conflicting_evaluations":
        stmts: list[dict[str, Any]] = []
        dos: dict[str, Any] = {}
        offset = 0
        for _ in range(10):
            dos = server.get_narrator_dossier(
                person_id=case["person_id"],
                verbose=True,
                include_occurrences_limit=0,
                statement_offset=offset,
                statement_limit=200,
            )
            page_stmts = dos.get("statements_side_by_side") or []
            stmts.extend(page_stmts)
            nxt = (dos.get("statements_pagination") or {}).get("next_statement_offset")
            if nxt is None or not page_stmts:
                break
            offset = int(nxt)
        if not stmts:
            return False, f"Empty statements_side_by_side on person {case['person_id']}"
        for st in stmts:
            if st.get("source_name") == "barqi" and any(
                norm(x) in norm(st.get("quote_raw") or "") for x in ("قال الكشي", "قال النجاشي", "قال الشيخ")
            ):
                return False, f"Barqi statement swallowed later source on person {case['person_id']}"
        for vq in case["verified_later_page_quotes"]:
            qpref = vq["quote_prefix_norm"]
            matched_st = [s for s in stmts if norm(s.get("quote_raw") or "").startswith(qpref[:25])]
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
        eval_uids = set(rec.get("evaluated_witness_uids") or [])
        if s_uid not in eval_uids or p_uid not in eval_uids:
            return False, f"Witness pair ({s_uid}, {p_uid}) not recovered in {eval_uids}"
        mv = rec.get("matn_variants") or {}
        if mv.get("has_matn_variants") is not True:
            return False, f"reconstruct_isnad_variants missing has_matn_variants=True on {s_uid}/{p_uid}"
        pdiffs = mv.get("pairwise_differences") or []
        pair_rec = next(
            (
                pw
                for pw in pdiffs
                if isinstance(pw, dict)
                and {pw.get("witness_a"), pw.get("witness_b")} == {s_uid, p_uid}
                and isinstance(pw.get("diff_spans"), list)
                and len(pw["diff_spans"]) > 0
            ),
            None,
        )
        if pair_rec is None:
            return False, f"No pairwise_differences entry for ({s_uid}, {p_uid}) with diff_spans"

        seed_is_a = pair_rec.get("witness_a") == s_uid
        bound_seed = int(case.get("max_matn_len_a") or 100000)
        bound_part = int(case.get("max_matn_len_b") or 100000)
        max_off_a = bound_seed if seed_is_a else bound_part
        max_off_b = bound_part if seed_is_a else bound_seed
        seed_spans_parts: list[str] = []
        part_spans_parts: list[str] = []
        for sp in pair_rec["diff_spans"]:
            if not isinstance(sp, dict):
                return False, f"Malformed diff_span item: {sp}"
            op = sp.get("operation")
            if op not in ("replace", "delete", "insert"):
                return False, f"Invalid diff_span operation: {op}"
            a_off, b_off = sp.get("a_offsets"), sp.get("b_offsets")
            if op in ("replace", "delete"):
                if not (
                    isinstance(a_off, list)
                    and len(a_off) == 2
                    and isinstance(a_off[0], int)
                    and isinstance(a_off[1], int)
                    and 0 <= a_off[0] < a_off[1] <= max_off_a
                ):
                    return False, f"Invalid or out-of-bounds a_offsets on {op}: {a_off} (max={max_off_a})"
            elif a_off is not None:
                return False, f"Expected a_offsets=None on insert, got {a_off}"
            if op in ("replace", "insert"):
                if not (
                    isinstance(b_off, list)
                    and len(b_off) == 2
                    and isinstance(b_off[0], int)
                    and isinstance(b_off[1], int)
                    and 0 <= b_off[0] < b_off[1] <= max_off_b
                ):
                    return False, f"Invalid or out-of-bounds b_offsets on {op}: {b_off} (max={max_off_b})"
            elif b_off is not None:
                return False, f"Expected b_offsets=None on delete, got {b_off}"
            a_txt = norm(str(sp.get("a_span") or ""))
            b_txt = norm(str(sp.get("b_span") or ""))
            if op == "insert" and (a_txt or not b_txt):
                return False, f"Invalid insert spans: a={a_txt!r}, b={b_txt!r}"
            if op == "delete" and (b_txt or not a_txt):
                return False, f"Invalid delete spans: a={a_txt!r}, b={b_txt!r}"
            if op == "replace" and (not a_txt or not b_txt or a_txt == b_txt):
                return False, f"Invalid replace spans: a={a_txt!r}, b={b_txt!r}"
            if seed_is_a:
                seed_spans_parts.append(a_txt)
                part_spans_parts.append(b_txt)
            else:
                seed_spans_parts.append(b_txt)
                part_spans_parts.append(a_txt)

        seed_blob = " ".join(seed_spans_parts)
        part_blob = " ".join(part_spans_parts)
        exp_a = [norm(w) for w in (case.get("distinctive_words_a") or []) if w]
        exp_b = [norm(w) for w in (case.get("distinctive_words_b") or []) if w]
        if not exp_a and not exp_b:
            return False, "Missing expected distinctive words in fixture"
        if exp_a and not any(w in seed_blob for w in exp_a):
            return False, f"Seed {s_uid} diff spans {seed_blob!r} missing expected words {exp_a}"
        if exp_b and not any(w in part_blob for w in exp_b):
            return False, f"Partner {p_uid} diff spans {part_blob!r} missing expected words {exp_b}"
        return True, "ok"

    if cat == "methodological_disagreements":
        if case["subtype"] == "grading_vs_structure":
            det = server.get_report_detail(uid=case["uid"], find_parallels=False)
            dos = det.get("dossier") or {}
            comm_urls = [c.get("source_url") for c in dos.get("commentaries") or [] if isinstance(c, dict)]
            if case["expected_mirat_url"] not in comm_urls:
                return False, f"Missing canonical Mir'at URL {case['expected_mirat_url']} in {comm_urls}"
            mc = dos.get("methodology_comparison") or {}
            if not mc.get("recorded_classical_judgments"):
                return False, f"Missing recorded_classical_judgments on {case['uid']}"
            expected_conn = not bool(case["expect_disconnected"])
            if mc.get("is_formally_connected") is not expected_conn:
                return False, f"Expected is_formally_connected={expected_conn} on {case['uid']}, got {mc.get('is_formally_connected')}"
            return True, "ok"
        else:
            trp = server.test_rijal_principle(subject=case["subject"])
            if trp.get("status") != "ok":
                return False, f"test_rijal_principle failed on {case['subject']}: {trp}"
            if case.get("expected_person_id") is not None:
                subj_obj = trp.get("subject") if isinstance(trp.get("subject"), dict) else {}
                if subj_obj.get("person_id") != case["expected_person_id"] and subj_obj.get("cluster_root_person_id") != case["expected_person_id"]:
                    return False, f"Wrong subject person_id: expected {case['expected_person_id']}, got {subj_obj}"
            min_links = int(case.get("min_outgoing_links") or 1)
            got_links = int((trp.get("corpus_transmission_census") or {}).get("total_four_books_outgoing_links_scanned", 0))
            if got_links < min_links:
                return False, f"Expected >={min_links} outgoing links scanned for {case['subject']}, got {got_links}"
            return True, "ok"

    if cat == "semantic_retrieval_and_counterevidence":
        for label_q, q_list, anchor_key in (
            ("main_queries", case["main_queries"], "expected_main_anchor_uids"),
            ("counter_queries", case["counter_queries"], "expected_counter_anchor_uids"),
        ):
            res_q = server.query_topic_hadiths(
                queries=q_list,
                evaluate_primary_chains=False,
                max_groups_returned=50,
            )
            raw_hits = (((res_q.get("coverage_ledger") or {}).get("deduplication")) or {}).get("raw_matched_reports", 0)
            groups = res_q.get("hadith_groups") or []
            if raw_hits <= 0 or not isinstance(groups, list) or len(groups) == 0:
                return False, f"Empty {label_q} groups/hits for {case['case_id']}: {q_list}"
            valid_g = [
                g
                for g in groups
                if isinstance(g, dict)
                and isinstance(g.get("canonical_head"), dict)
                and str(g["canonical_head"].get("uid") or "").strip()
                and str(g["canonical_head"].get("matn_raw") or "").strip()
                and str(g["canonical_head"].get("source_url") or "").startswith("https://lib.eshia.ir/")
            ]
            if not valid_g:
                return False, f"Invalid group structure or missing lib.eshia.ir source_url on {label_q} for {case['case_id']}"

            returned_uids: set[str] = set()
            for g in valid_g:
                returned_uids.add(str(g["canonical_head"]["uid"]))
                for pw in g.get("primary_witnesses") or []:
                    if isinstance(pw, dict) and pw.get("uid"):
                        returned_uids.add(str(pw["uid"]))
                for sc in g.get("secondary_citations") or []:
                    if isinstance(sc, dict) and sc.get("uid"):
                        returned_uids.add(str(sc["uid"]))

            expected_anchors = set(case.get(anchor_key) or [])
            if expected_anchors and not (returned_uids & expected_anchors):
                return (
                    False,
                    f"Returned groups for {label_q} did not contain any verified SQL corpus anchor UID from {sorted(expected_anchors)[:6]}",
                )

            q_toks = [
                t
                for q in q_list
                for t in re.findall(r"[\u0621-\u064a\u06a9\u06cc]{3,}", norm(q))
            ]
            matched_content = False
            for g in valid_g:
                ch = g["canonical_head"]
                blob = norm(f"{ch.get('matn_raw') or ''} {ch.get('chapter') or ''} {ch.get('isnad_raw') or ''}")
                if q_toks and any(t in blob for t in q_toks):
                    matched_content = True
                    break
            if not matched_content:
                return False, f"Returned groups for {label_q} did not contain full query tokens {q_toks}"
        return True, "ok"

    if cat == "historical_and_chronological_impossibilities":
        uid = case["uid"]
        det = server.get_report_detail(uid=uid, find_parallels=False)
        dos_dict = det.get("dossier")
        dos_anom = (dos_dict.get("chronological_anomalies") if isinstance(dos_dict, dict) else None) or []
        wl = server.compute_witness_ledger(witness_ids=[uid], mode="conservative")
        wl_wits = wl.get("witnesses") or []
        wl_anom = (wl_wits[0].get("chronological_anomalies") if wl_wits and isinstance(wl_wits[0], dict) else None) or []

        if case.get("subtype") == "negative_control_companion_chain":
            if not isinstance(dos_dict, dict) or "chronological_anomalies" not in dos_dict:
                return False, f"Missing dossier.chronological_anomalies on {uid}"
            if not (wl_wits and isinstance(wl_wits[0], dict) and "chronological_anomalies" in wl_wits[0]):
                return False, f"Missing witness chronological_anomalies on {uid}"
            invalid_items = [
                a
                for a in (list(dos_anom) + list(wl_anom))
                if not isinstance(a, dict) or not isinstance(a.get("anomaly_type"), str)
            ]
            if invalid_items:
                return False, f"Malformed chronological_anomalies entries on {uid}: {invalid_items}"
            if dos_anom or wl_anom:
                return False, f"False companion chronological anomaly on {uid}: {dos_anom or wl_anom}"
            return True, "ok"

        s_allowed = set(case.get("student_cluster_ids") or [case["student_person_id"]])
        t_allowed = set(case.get("teacher_cluster_ids") or [case["teacher_person_id"]])

        def _matches_expected_anomaly(alist: list[Any]) -> bool:
            for a in alist:
                if not isinstance(a, dict):
                    continue
                if a.get("anomaly_type") not in ("generational_chasm_inqaṭa", "chronological_inversion"):
                    continue
                s_ids = {a.get("student_person_id"), a.get("student_cluster_root_person_id")} - {None}
                t_ids = {a.get("teacher_person_id"), a.get("teacher_cluster_root_person_id")} - {None}
                if not (s_ids & s_allowed) or not (t_ids & t_allowed):
                    continue
                gap_val = int(a.get("generation_gap") or a.get("inversion_generations") or 0)
                if gap_val >= int(case["min_generation_gap"]):
                    return True
            return False

        if not _matches_expected_anomaly(dos_anom) or not _matches_expected_anomaly(wl_anom):
            return (
                False,
                f"Missing verified chronological anomaly ({sorted(s_allowed)} -> {sorted(t_allowed)}, gap>={case['min_generation_gap']}) on {uid}: dos={dos_anom}, wl={wl_anom}",
            )
        return True, "ok"

    return False, f"Unknown category {cat}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate 300-case Usul16 benchmark.")
    parser.add_argument("--split", choices=["dev", "held_out", "all"], default="all")
    parser.add_argument("--require-frozen", action="store_true")
    parser.add_argument("--show-dev-failures", action="store_true")
    args = parser.parse_args()

    manifest_path = BENCH_DIR / "Usul16-Benchmark-300-Manifest.json"
    dev_path = BENCH_DIR / "Usul16-Benchmark-Dev-150.json"
    hold_path = BENCH_DIR / "Usul16-Benchmark-HeldOut-150.json"

    if not manifest_path.exists():
        raise FileNotFoundError("Benchmark manifest file missing.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    dev_bytes: bytes | None = None
    hold_bytes: bytes | None = None

    if args.split in ("dev", "all"):
        if not dev_path.exists():
            raise FileNotFoundError("Dev split file missing.")
        dev_bytes = dev_path.read_bytes()
        dev_sha = hashlib.sha256(dev_bytes).hexdigest()
        if dev_sha != manifest["dev_split_sha256"]:
            raise ValueError(f"Dev-150 SHA-256 mismatch! {dev_sha} != {manifest['dev_split_sha256']}")

    if args.split in ("held_out", "all"):
        if not hold_path.exists():
            raise FileNotFoundError("HeldOut split file missing.")
        hold_bytes = hold_path.read_bytes()
        hold_sha = hashlib.sha256(hold_bytes).hexdigest()
        if hold_sha != manifest["held_out_split_sha256"]:
            raise ValueError(f"HeldOut-150 SHA-256 mismatch! {hold_sha} != {manifest['held_out_split_sha256']}")

    cur_engine_sha = compute_engine_sha256()
    if args.require_frozen and cur_engine_sha != manifest["engine_freeze_sha256"]:
        raise ValueError(
            f"Engine is NOT frozen to manifest! current={cur_engine_sha} != manifest={manifest['engine_freeze_sha256']}"
        )

    print(f"[INTEGRITY] Split SHA-256 VERIFIED for --split={args.split}")
    print(f"[ENGINE]    Current SHA-256 = {cur_engine_sha[:16]}... (matches_freeze={cur_engine_sha == manifest['engine_freeze_sha256']})")

    splits_to_run: list[tuple[str, list[dict[str, Any]]]] = []
    if dev_bytes is not None:
        splits_to_run.append(("dev", json.loads(dev_bytes.decode("utf-8"))["cases"]))
    if hold_bytes is not None:
        splits_to_run.append(("held_out", json.loads(hold_bytes.decode("utf-8"))["cases"]))

    overall_failed = 0
    for split_name, cases in splits_to_run:
        t0 = time.perf_counter()
        cat_pass: dict[str, int] = defaultdict(int)
        cat_tot: dict[str, int] = defaultdict(int)
        dev_failures: list[str] = []

        for c in cases:
            cat = c["category"]
            cat_tot[cat] += 1
            try:
                ok, msg = evaluate_case(c)
            except Exception as exc:
                ok, msg = False, f"Exception: {type(exc).__name__}: {exc}"
            if ok:
                cat_pass[cat] += 1
            else:
                overall_failed += 1
                if split_name == "dev" and args.show_dev_failures:
                    dev_failures.append(f"  [{cat}] {c['case_id']}: {msg}")

        tot_p = sum(cat_pass.values())
        tot_n = sum(cat_tot.values())
        elapsed = time.perf_counter() - t0
        print(f"\n=== SPLIT: {split_name.upper()} — {tot_p}/{tot_n} PASSED ({100.0 * tot_p / max(1, tot_n):.1f}%) in {elapsed:.1f}s ===")
        for cat in manifest["categories"]:
            if cat in cat_tot:
                print(f"  {cat:48s}: {cat_pass[cat]:2d}/{cat_tot[cat]:2d}")
        if split_name == "dev" and dev_failures:
            print(f"\n--- DEV FAILURES ({len(dev_failures)} total; HeldOut details strictly suppressed) ---")
            for line in dev_failures:
                print(line)

    if overall_failed > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
