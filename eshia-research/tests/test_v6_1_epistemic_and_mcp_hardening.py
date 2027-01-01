"""Regression suite for Usul16 v6.1 epistemic & MCP runtime hardening.

Covers:
1. Secondary compendium istidlal commentary + glued next-chapter heading separation
   (specifically Jami' Ahadith al-Shi'a 2:521 no. 2941 / staged_reports.id=224150
   and general compendium patterns without truncating 1st-person du'a `أقول: اللهم`).
2. Topic retrieval commentary firewall, primary attribution firewall on `verify_orphans`,
   and Arabic morphological / proclitic expansion (`لا تنقض اليقين بالشك` -> retrieves
   Zurara's primary istishab reports `لا ينقض اليقين [أبدا] بالشك`, records 224150 under
   `commentary_only`, and NEVER falsely credits `alkafi-4204`).
3. Isnad/matn situational-prompt seam reconciliation in `compare_parallel_matns` /
   `reconstruct_isnad_variants` (`alkafi-4204` vs `tahdhib-1217` >= 93.8% similarity,
   zero false `"حاضت"` addition, preserving printed `و ان` vs `وان` spacing difference).
4. Three-pool MCP job scheduler (`light`, `heavy`, `benchmark`) isolating
   `measure_topic_recall` and keeping `compute_witness_ledger` off the heavy pool,
   plus rich `status: "running"` metadata (`job_id`, `elapsed_seconds`, `poll_after_seconds`).
"""

from __future__ import annotations

import asyncio
import json
import threading

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from eshia_research.db import Base
from eshia_research.discourse_layers import segment_hadith_discourse
from eshia_research.fts import rebuild_fts_indexes, rebuild_staged_reports_fts
from eshia_research.mcp import corpus_tools, tools
from eshia_research.models import Book, Hadith, StagedReport
from eshia_research.normalise import normalise_arabic_persian as norm
from eshia_research.scholarly_reasoning import compare_parallel_matns, reconstruct_isnad_variants
from eshia_research.topic_census import query_topic_hadiths

JAMI_2941_RAW = (
    "2941 (3) كا 29 - محمد بن يحيى عن محمد بن أحمد عن أحمد بن الحسن بن علي يب 112 - "
    "محمد بن أحمد بن يحيى عن أحمد بن الحسن عن عمرو بن سعيد\n"
    "عن مصدق بن صدقة عن عمار (بن موسى - كا) (الساباطي - يب) عن أبي عبد الله (عليه السلام) "
    "في المرأة تكون في الصلاة فتظن انها قد حاضت قال تدخل يدها فتمس الموضع فان رأت شيئا "
    "انصرفت وإن لم تر شيئا أتمت صلاتها "
    "وقد استدل في الوسائل على عدم اعتبار الظن بالحيض ما لم يتيقن بعموم قوله (عليه السلام) "
    "لا تنقض اليقين بالشك "
    "(18) باب بطلان صوم الحائض متى صادف حيضها جزء من النهار واستحباب امساكها عن المفطرات"
)

KAFI_4204_ISNAD = (
    "مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ أَحْمَدَ عَنْ أَحْمَدَ بْنِ الْحَسَنِ بْنِ عَلِيٍّ "
    "عَنْ عَمْرِو بْنِ سَعِيدٍ عَنْ مُصَدِّقِ بْنِ صَدَقَةَ عَنْ عَمَّارِ بْنِ مُوسَى "
    "عَنْ أَبِي عَبْدِ اللَّهِ ع\u200c فِي الْمَرْأَةِ تَكُونُ فِي الصَّلَاةِ فَتَظُنُّ أَنَّهَا قَدْ حَاضَتْ قَالَ"
)
KAFI_4204_MATN = (
    "تُدْخِلُ يَدَهَا فَتَمَسُّ الْمَوْضِعَ فَإِنْ رَأَتْ شَيْئاً انْصَرَفَتْ "
    "وَ إِنْ لَمْ تَرَ شَيْئاً أَتَمَّتْ صَلَاتَهَا[1]."
)

TAHDHIB_1217_ISNAD = (
    "محمد بن احمد بن يحيى عن احمد بن الحسن عن عمرو بن سعيد عن مصدق بن صدقة "
    "عن عمار الساباطي عن أبي عبد الله عليه\u200cالسلام في المرأة تكون في الصلاة فتظن"
)
TAHDHIB_1217_MATN = (
    "أنها قد حاضت قال : تدخل يدها فتمس الموضع فان رأت شيئا انصرفت "
    "وان لم تر شيئا أتمت صلاتها."
)

ZURARA_TAHDHIB_11_MATN = (
    "قلت فان حرك إلى جنبه شئ ولم يعلم به قال : لا حتى يستيقن انه قد نام حتى يجيئ "
    "من ذلك أمر بين وإلا فانه على يقين من وضوئه ، ولا ينقض اليقين أبدا بالشك ولكن ينقضه بيقين آخر."
)
ZURARA_KAFI_5151_MATN = (
    "قَامَ فَأَضَافَ إِلَيْهَا أُخْرَى وَ لَا شَيْءَ عَلَيْهِ وَ لَا يَنْقُضُ الْيَقِينَ بِالشَّكِّ "
    "وَ لَا يُدْخِلُ الشَّكَّ فِي الْيَقِينِ وَ لَا يَخْلِطُ أَحَدَهُمَا بِالْآخَرِ."
)


def test_jami_2941_three_layer_lossless_segmentation() -> None:
    res = segment_hadith_discourse("10565", JAMI_2941_RAW)
    assert res["has_inline_compiler_commentary"] is True
    assert "".join(sp["raw_slice"] for sp in res["leaf_spans"]) == JAMI_2941_RAW
    assert len(res["leaf_spans"]) == 3
    body, note, heading = res["leaf_spans"]
    assert body["layer_type"] == "transmitted_matn"
    assert res["transmitted_matn_raw"].endswith("أتمت صلاتها")
    assert "لا تنقض" not in res["transmitted_matn_raw"]
    assert "(18) باب" not in res["transmitted_matn_raw"]
    assert note["layer_type"] == "kalam_al_musannif"
    assert "وقد استدل في الوسائل" in note["text_raw"]
    assert "لا تنقض اليقين بالشك" in note["text_raw"]
    assert heading["layer_type"] == "editorial_apparatus"
    assert heading["text_raw"].startswith("(18) باب بطلان صوم الحائض")
    assert heading["primary_subkind"] == "trailing_chapter_heading"


def test_first_person_dua_aqul_never_falsely_truncated() -> None:
    dua_matn = (
        "فقال صل الركعتين ثم قل كما أقول: اللهم راد الضالة هاديا من الضلالة رد علي ضالتي "
        "فإنها من فضل الله وعطائه."
    )
    res = segment_hadith_discourse("10565", dua_matn)
    assert res["has_inline_compiler_commentary"] is False
    assert res["transmitted_matn_raw"] == dua_matn


def test_ammar_prayer_seam_reconciliation_no_false_hadat_addition() -> None:
    cmp_res = compare_parallel_matns(
        [("alkafi-4204", KAFI_4204_MATN), ("tahdhib-1217", TAHDHIB_1217_MATN)],
        witness_isnads={"alkafi-4204": KAFI_4204_ISNAD, "tahdhib-1217": TAHDHIB_1217_ISNAD},
    )
    assert cmp_res.get("seam_reconciled_pairs")
    assert len(cmp_res["pairwise_differences"]) == 1
    pair = cmp_res["pairwise_differences"][0]
    assert pair["similarity_ratio"] >= 0.938
    for span in pair["diff_spans"]:
        assert "حاضت" not in (span["a_span"] + " " + span["b_span"])
        if span["a_offsets"] is not None:
            assert 0 <= span["a_offsets"][0] < span["a_offsets"][1] <= len(KAFI_4204_MATN)
        if span["b_offsets"] is not None:
            assert 0 <= span["b_offsets"][0] < span["b_offsets"][1] <= len(TAHDHIB_1217_MATN)


def test_istishab_search_firewall_and_morphological_expansion() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        b_kafi = Book(source_book_id="11005", title_original="الكافي", title_normalised=norm("الكافي"), source_url="https://lib.eshia.ir/11005", volume_count=8)
        b_tah = Book(source_book_id="10083", title_original="تهذيب الأحكام", title_normalised=norm("تهذيب الأحكام"), source_url="https://lib.eshia.ir/10083", volume_count=10)
        b_jami = Book(source_book_id="10565", title_original="جامع أحاديث الشيعة", title_normalised=norm("جامع أحاديث الشيعة"), source_url="https://lib.eshia.ir/10565", volume_count=31)
        db.add_all([b_kafi, b_tah, b_jami])
        db.flush()

        def add_h(book: Book, pid: str, seq: int, sec: str, isn: str, mtn: str) -> Hadith:
            h = Hadith(
                public_id=pid,
                book_id=book.id,
                volume_start=1,
                page_start=seq,
                volume_end=1,
                page_end=seq,
                sequence_in_book=seq,
                sequence_in_page=1,
                printed_number=str(seq),
                section_title=sec,
                isnad_raw=isn,
                isnad_normalised=norm(isn),
                matn_raw=mtn,
                matn_normalised=norm(mtn),
                full_text_raw=f"{isn} {mtn}",
                full_text_normalised=norm(f"{isn} {mtn}"),
                source_url=f"https://lib.eshia.ir/{book.source_book_id}/1/{seq}",
                review_status="pending",
            )
            db.add(h)
            db.flush()
            return h

        add_h(b_kafi, "alkafi-4204", 1, "باب الحائض", KAFI_4204_ISNAD, KAFI_4204_MATN)
        add_h(b_tah, "tahdhib-1217", 2, "باب الحيض", TAHDHIB_1217_ISNAD, TAHDHIB_1217_MATN)
        add_h(b_tah, "tahdhib-11", 3, "باب الاحداث الموجبة للطهارة", "عن زرارة عن أبي جعفر ع", ZURARA_TAHDHIB_11_MATN)
        add_h(b_kafi, "alkafi-5151", 4, "باب من شك في صلاته", "عن زرارة عن أبي جعفر ع", ZURARA_KAFI_5151_MATN)

        sr_2941 = StagedReport(
            id=224150,
            source_book_id="10565",
            tier="collection",
            volume=2,
            start_page=521,
            end_page=522,
            report_number="2941",
            layer="primary_text",
            isnad_raw=None,
            matn_raw=JAMI_2941_RAW,
            matn_norm=norm(JAMI_2941_RAW),
            parser_confidence=0.25,
            source_url="https://lib.eshia.ir/10565/2/521",
            metadata_json={"chapter": "باب حكم المرأة تظن الحيض في الصلاة"},
        )
        db.add(sr_2941)
        db.flush()
        rebuild_fts_indexes(db)
        rebuild_staged_reports_fts(db)

        # 1. Searching `لا تنقض اليقين بالشك` MUST find Zurara's primary hadiths,
        #    record 224150 under commentary_only, and NEVER return alkafi-4204 or tahdhib-1217!
        res = query_topic_hadiths(
            db,
            queries=["لا تنقض اليقين بالشك"],
            evaluate_primary_chains=False,
        )
        assert res["status"] == "ok"
        ret_stats = res["coverage_ledger"]["retrieval"]
        assert ret_stats["commentary_only_count"] == 1
        assert "collection:10565:2:521:224150" in ret_stats["commentary_only_sample_uids"]

        all_uids = {
            u
            for g in res["hadith_groups"]
            for u in (
                g["canonical_head"]["uid"],
                *(pw["uid"] for pw in g["primary_witnesses"]),
                *(sc["uid"] for sc in g["secondary_citations"]),
            )
        }
        assert "alkafi-4204" not in all_uids
        assert "tahdhib-1217" not in all_uids
        assert "collection:10565:2:521:224150" not in all_uids
        assert {"tahdhib-11", "alkafi-5151"} <= all_uids

        # 2. Glued next-chapter heading (`بطلان صوم الحائض`) MUST NOT match 224150 or alkafi-4204
        bleed_res = query_topic_hadiths(
            db,
            queries=["بطلان صوم الحائض"],
            evaluate_primary_chains=False,
        )
        assert bleed_res["hadith_groups"] == []
        assert bleed_res["coverage_ledger"]["retrieval"]["apparatus_bleed_excluded_count"] == 1

        # 3. Positive control: searching `تدخل يدها فتمس الموضع` groups 224150 cleanly under alkafi-4204 & tahdhib-1217
        pos_res = query_topic_hadiths(
            db,
            queries=["تدخل يدها فتمس الموضع"],
            evaluate_primary_chains=False,
        )
        assert len(pos_res["hadith_groups"]) == 1
        grp = pos_res["hadith_groups"][0]
        assert {pw["uid"] for pw in grp["primary_witnesses"]} == {"alkafi-4204", "tahdhib-1217"}
        assert grp["secondary_citations"][0]["uid"] == "collection:10565:2:521:224150"
        assert grp["secondary_citations"][0]["low_parser_confidence"] is True

        # 4. get_report_detail on 224150 exposes cleaned matn_raw, compiler_commentary, and low_parser_confidence_warning
        det = corpus_tools.get_report_detail(db, "collection:10565:2:521:224150", find_parallel_reports=True)
        assert det["status"] == "ok"
        rep = det["report"]
        assert rep["matn_raw"].endswith("أتمت صلاتها")
        assert "لا تنقض" not in rep["matn_raw"]
        assert rep["printed_matn_with_compiler_raw"] == JAMI_2941_RAW
        assert len(rep["compiler_commentary"]) == 2
        assert "low_parser_confidence_warning" in rep

        # 5. reconstruct_isnad_variants on alkafi-4204 + tahdhib-1217 reports >= 93.8% similarity & no `حاضت` diff
        rec = reconstruct_isnad_variants(db, witness_ids=["alkafi-4204", "tahdhib-1217"])
        assert rec["status"] == "ok"
        pdiffs = rec["matn_variants"]["pairwise_differences"]
        assert len(pdiffs) == 1
        assert pdiffs[0]["similarity_ratio"] >= 0.938
        assert all("حاضت" not in (sp["a_span"] + " " + sp["b_span"]) for sp in pdiffs[0]["diff_spans"])


def test_mcp_three_pool_isolation_and_running_metadata() -> None:
    by_name = {t.name: t for t in tools.TOOLS}
    assert by_name["compute_witness_ledger"].heavy is False
    assert by_name["measure_topic_recall"].heavy == "benchmark"
    assert by_name["query_topic_hadiths"].heavy is True
    assert by_name["run_forensic_sweep"].heavy is True
    assert by_name["test_rijal_principle"].heavy is True

    gate = threading.Event()

    def blocked_bench() -> dict:
        gate.wait(5)
        return {"status": "ok", "kind": "bench"}

    def fast_light(x: str) -> dict:
        return {"status": "ok", "x": x}

    bench_tool = tools.Tool(blocked_bench, "Bench", "GET", "", heavy="benchmark")
    light_tool = tools.Tool(fast_light, "Light", "GET", "", heavy=False)

    async def run_check() -> None:
        running_json = json.loads(await tools.call_tool(bench_tool, {}, wait_seconds=0.05))
        assert running_json["status"] == "running"
        assert isinstance(running_json.get("job_id"), str) and len(running_json["job_id"]) == 12
        assert isinstance(running_json.get("elapsed_seconds"), (int, float))
        assert running_json.get("poll_after_seconds") == 3

        # Light tool finishes immediately even while benchmark worker is occupied
        fast_res = json.loads(await tools.call_tool(light_tool, {"x": "ready"}, wait_seconds=1.0))
        assert fast_res == {"status": "ok", "x": "ready"}
        gate.set()
        done_bench = json.loads(await tools.call_tool(bench_tool, {}, wait_seconds=2.0))
        assert done_bench == {"status": "ok", "kind": "bench"}

    asyncio.run(run_check())
