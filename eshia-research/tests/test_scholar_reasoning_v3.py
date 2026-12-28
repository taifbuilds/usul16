"""Unit & regression tests for Usul16 v3 scholarly reasoning upgrades:
1. Relationship- and certainty-aware `identity_links` (`مؤذن علي بن يقطين`, `لا يبعد اتحاده`).
2. Contextual compiler commentary segmentation (`discourse_layers` + `hadiths_fts.compiler_norm`).
3. Nested rijal quotation tracking, exact page attribution, and evaluation dimensions (`mujam_parser`).
4. Anonymous-preserving endpoints (`عن رجل`, `عن بعض أصحابنا`, `عن خاله`), appositive kinship,
   same-compiler parallel deduplication (`10083` + `11002`), and multi-level `independence_metrics`.
5. `reconstruct_isnad_variants` and `test_rijal_principle`.
"""

from __future__ import annotations

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from eshia_research.db import Base
from eshia_research.discourse_layers import segment_hadith_discourse
from eshia_research.fts import FTS_HADITHS_TABLE, FTS_PAGES_TABLE, rebuild_fts_indexes, search_hadiths_fts
from eshia_research.mcp.audit import get_hadith_dossier, get_narrator_dossier
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    Hadith,
    HadithCommentary,
    HadithGrading,
    MentionResolution,
    Page,
    Person,
    PersonEntryLink,
    PersonRelation,
    PersonSurfaceForm,
    RijalEntry,
    Volume,
)
from eshia_research.normalise import normalise_arabic_persian as norm
from eshia_research.rijal.identity_links import (
    materialize_same_person_relations,
    same_person_clusters,
)
from eshia_research.rijal.mujam_parser import MujamPage, _page_spans, extract_statements
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION
from eshia_research.scholarly_reasoning import (
    reconstruct_isnad_variants,
    test_rijal_principle,
)
from eshia_research.topic_census import query_topic_hadiths
from eshia_research.witness_ledger import compute_witness_ledger


def test_discourse_layers_separates_tusi_tawjih_and_preserves_samaa_clauses() -> None:
    # Case 2: istibsar-3262
    s1 = segment_hadith_discourse(
        "11002",
        "ثمن العذرة من السحت. فلا ينافي الخبر الأول لان الخبر الأول محمول على ما عدا عذرة الآدميين وهذا الخبر محمول على عذرة الناس ، والذي يدل على ذلك :",
    )
    assert s1["has_inline_compiler_commentary"] is True
    assert s1["transmitted_matn_raw"] == "ثمن العذرة من السحت."
    assert "عذرة الناس" in (s1["compiler_commentary_raw"] or "")
    assert "reconciliation_tawjih" in s1["compiler_commentary"][0]["subkinds"]

    # Case 2: istibsar-3263 (Sama'a's two opposing clauses must BOTH stay in transmitted_matn_raw!)
    s2 = segment_hadith_discourse(
        "11002",
        "سأل رجل أبا عبد الله عليه السلام وأنا حاضر فقال إني رجل أبيع العذرة فما تقول؟ فقال : حرام بيعها وثمنها وقال : لا بأس ببيع العذرة. فلولا أن المراد بقوله حرام بيعها وثمنها ما ذكرناه لكان قوله عليه السلام بعد ذلك ولا بأس ببيع العذرة مناقضا له وذلك منتف عن أقوالهم.",
    )
    assert s2["has_inline_compiler_commentary"] is True
    assert "حرام بيعها وثمنها" in s2["transmitted_matn_raw"]
    assert "لا بأس ببيع العذرة." in s2["transmitted_matn_raw"]
    assert "فلولا" not in s2["transmitted_matn_raw"]
    assert (s2["compiler_commentary_raw"] or "").startswith("فلولا")

    # Case 5: tahdhib-11079
    s3 = segment_hadith_discourse(
        "10083",
        "السائبة وغير السائبة سواء في المعتق. فاول ما فيه انه مرسل وما هذا سبيله لا يعارض به الاخبار المسندة.",
    )
    assert s3["has_inline_compiler_commentary"] is True
    assert s3["transmitted_matn_raw"] == "السائبة وغير السائبة سواء في المعتق."
    assert "chain_criticism_itirad" in s3["compiler_commentary"][0]["subkinds"]


def test_mujam_parser_never_swallows_nested_kashshi_into_barqi_and_tracks_exact_page() -> None:
    pages = [
        MujamPage(
            id=1,
            volume_number=17,
            page_number=160,
            text_raw="10938- محمد بن سنان:\nقال النجاشي: «محمد بن سنان أبو جعفر الزاهري».",
            source_url="https://lib.eshia.ir/14036/17/160",
        ),
        MujamPage(
            id=2,
            volume_number=17,
            page_number=162,
            text_raw=(
                "عده البرقي (تارة) من أصحاب الكاظم (ع) ، و (أخرى) من أصحاب الرضا (ع) . "
                "و قال الكشي (245): «قال حمدويه: كتب أحاديث محمد بن سنان، عن أيوب بن نوح، "
                "و قال: لا أستحل أن أروي أحاديث محمد بن سنان»."
            ),
            source_url="https://lib.eshia.ir/14036/17/162",
        ),
    ]
    full_txt, starts, ordered = _page_spans(pages)
    stmts = extract_statements(full_txt, base_offset=0, starts=starts, pages=ordered)
    hamd = next(s for s in stmts if "قال حمدويه" in s.quote_raw)
    assert hamd.source_name == "kashshi"
    assert hamd.metadata is not None
    assert hamd.metadata["statement_volume"] == 17
    assert hamd.metadata["statement_page"] == 162
    chain_speakers = [layer["speaker_ar"] for layer in hamd.metadata["nested_attribution_chain"]]
    assert "الكشي" in chain_speakers
    assert "حمدويه" in chain_speakers
    assert "أيوب بن نوح" in chain_speakers

    barqi_st = next(s for s in stmts if s.source_name == "barqi")
    assert barqi_st.statement_type == "tabaqah_membership"
    assert "قال حمدويه" not in barqi_st.quote_raw


def test_identity_possessive_and_tentative_never_merge_ali_b_yaqtin() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = Session(engine)

    mujam = Book(
        source_book_id="14036",
        title_original="معجم رجال الحديث",
        title_normalised=norm("معجم رجال الحديث"),
        source_url="https://lib.eshia.ir/14036",
    )
    db.add(mujam)
    db.flush()

    e_hafs_umar = RijalEntry(
        id=101,
        book_id=mujam.id,
        entry_kind="mujam_numbered_entry",
        entry_number=3800,
        title_raw="حفص بن عمر",
        title_normalised=norm("حفص بن عمر"),
        canonical_name_raw="حفص بن عمر",
        canonical_name_normalised=norm("حفص بن عمر"),
        text_raw="3800- حفص بن عمر: أبو محمد مؤذن علي بن يقطين.",
        text_normalised=norm("3800- حفص بن عمر: أبو محمد مؤذن علي بن يقطين."),
    )
    e_hafs_muadhdhin = RijalEntry(
        id=102,
        book_id=mujam.id,
        entry_kind="mujam_numbered_entry",
        entry_number=3836,
        title_raw="حفص المؤذن",
        title_normalised=norm("حفص المؤذن"),
        canonical_name_raw="حفص المؤذن",
        canonical_name_normalised=norm("حفص المؤذن"),
        text_raw="3836- حفص المؤذن: حفص بن عمر أبو محمد. و لا يبعد اتحاده مع حفص بن عمر أبي محمد مؤذن علي بن يقطين المتقدم.",
        text_normalised=norm(
            "3836- حفص المؤذن: حفص بن عمر أبو محمد. و لا يبعد اتحاده مع حفص بن عمر أبي محمد مؤذن علي بن يقطين المتقدم."
        ),
    )
    e_ali = RijalEntry(
        id=103,
        book_id=mujam.id,
        entry_kind="mujam_numbered_entry",
        entry_number=8600,
        title_raw="علي بن يقطين",
        title_normalised=norm("علي بن يقطين"),
        canonical_name_raw="علي بن يقطين",
        canonical_name_normalised=norm("علي بن يقطين"),
        text_raw="8600- علي بن يقطين: ثقة جليل القدر.",
        text_normalised=norm("8600- علي بن يقطين: ثقة جليل القدر."),
    )
    e_abu_m = RijalEntry(
        id=104,
        book_id=mujam.id,
        entry_kind="mujam_numbered_entry",
        entry_number=14822,
        title_raw="أبو محمد المؤذن",
        title_normalised=norm("أبو محمد المؤذن"),
        canonical_name_raw="أبو محمد المؤذن",
        canonical_name_normalised=norm("أبو محمد المؤذن"),
        text_raw="14822- أبو محمد المؤذن: تقدم بعنوان حفص المؤذن.",
        text_normalised=norm("14822- أبو محمد المؤذن: تقدم بعنوان حفص المؤذن."),
    )
    db.add_all([e_hafs_umar, e_hafs_muadhdhin, e_ali, e_abu_m])
    db.flush()

    p_umar = Person(id=3781, canonical_name_ar="حفص بن عمر", canonical_name_norm=norm("حفص بن عمر"), kind="individual", origin="mujam_entry", primary_entry_id=101)
    p_hafs = Person(id=3813, canonical_name_ar="حفص المؤذن", canonical_name_norm=norm("حفص المؤذن"), kind="individual", origin="mujam_entry", primary_entry_id=102)
    p_ali = Person(id=8546, canonical_name_ar="علي بن يقطين", canonical_name_norm=norm("علي بن يقطين"), kind="individual", origin="mujam_entry", primary_entry_id=103)
    p_abum = Person(id=14730, canonical_name_ar="أبو محمد المؤذن", canonical_name_norm=norm("أبو محمد المؤذن"), kind="individual", origin="mujam_entry", primary_entry_id=104)
    db.add_all([p_umar, p_hafs, p_ali, p_abum])
    db.flush()

    # Simulate old truncated quote missing `و لا يبعد`
    db.add_all(
        [
            PersonEntryLink(
                person_id=3813,
                entry_id=102,
                link_type="tamyiz_discussion",
                evidence_quote=norm("اتحاده مع حفص بن عمر أبي محمد مؤذن علي بن يقطين المتقدم."),
            ),
            PersonEntryLink(
                person_id=14730,
                entry_id=104,
                link_type="tamyiz_discussion",
                evidence_quote=norm("تقدم بعنوان حفص المؤذن."),
            ),
        ]
    )
    db.commit()

    stats = materialize_same_person_relations(db, refresh_quotes=True, commit=True)
    assert stats.tentative_pairs_created == 1
    assert stats.occupational_relations_created == 1

    clusters = same_person_clusters(db, {3813, 8546, 14730, 3781})
    assert clusters[8546] == {8546}
    assert clusters[3813] == {3813, 14730}
    assert clusters[3781] == {3781}

    dossier = get_narrator_dossier(db, person_id=3813)
    assert len(dossier["same_person_cluster"]["tentative_identity_links"]) == 1
    assert any(r["relation_kind"] == "muadhdhin_of" and r["related_person_id"] == 8546 for r in dossier["kinship_relations"])


def test_anonymous_endpoints_compiler_fts_separation_and_scholarly_tools() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = Session(engine)

    b_kafi = Book(source_book_id="11005", title_original="الكافي", title_normalised=norm("الكافي"), source_url="https://lib.eshia.ir/11005")
    b_tah = Book(source_book_id="10083", title_original="التهذيب", title_normalised=norm("التهذيب"), source_url="https://lib.eshia.ir/10083")
    b_ist = Book(source_book_id="11002", title_original="الاستبصار", title_normalised=norm("الاستبصار"), source_url="https://lib.eshia.ir/11002")
    b_mirat = Book(source_book_id="71429", title_original="مرآة العقول", title_normalised=norm("مرآة العقول"), source_url="https://lib.eshia.ir")
    b_naj = Book(source_book_id="14028", title_original="رجال النجاشي", title_normalised=norm("رجال النجاشي"), source_url="https://lib.eshia.ir/14028")
    db.add_all([b_kafi, b_tah, b_ist, b_mirat, b_naj])
    db.flush()

    p_ibn_umayr = Person(id=101, canonical_name_ar="محمد بن أبي عمير", canonical_name_norm=norm("محمد بن أبي عمير"), kind="individual")
    p_minqari = Person(id=102, canonical_name_ar="الحسين بن أحمد المنقري", canonical_name_norm=norm("الحسين بن أحمد المنقري"), kind="individual")
    p_zurara = Person(id=103, canonical_name_ar="زرارة بن أعين", canonical_name_norm=norm("زرارة بن أعين"), kind="individual")
    db.add_all([p_ibn_umayr, p_minqari, p_zurara])
    db.flush()
    db.add(PersonSurfaceForm(person_id=101, form_raw="ابن أبي عمير", form_norm=norm("ابن أبي عمير"), derivation="ibn_form", shared_count=1))

    v_naj = Volume(book_id=b_naj.id, volume_number=1)
    db.add(v_naj)
    db.flush()
    db.add(
        Page(
            book_id=b_naj.id,
            volume_id=v_naj.id,
            volume_number=1,
            page_number=53,
            text_raw="118- الحسين بن أحمد المنقري: ضعيف جدا لا يعتمد عليه.",
            text_normalised=norm("118- الحسين بن أحمد المنقري: ضعيف جدا لا يعتمد عليه."),
            source_url="https://lib.eshia.ir/14028/1/53",
            checksum="naj-53",
        )
    )

    # 1. Tahdhib + Istibsar parallel mursal with al-Tusi's inline criticism (`يعارض` vs `يعترض`)
    h_t = Hadith(
        public_id="tahdhib-11079",
        book_id=b_tah.id,
        sequence_in_book=1,
        sequence_in_page=1,
        printed_number="932",
        volume_start=8,
        page_start=257,
        volume_end=8,
        page_end=257,
        isnad_raw="محمد بن أبي عمير عن بعض أصحابنا عن زرارة عن أبي جعفر ع",
        isnad_normalised=norm("محمد بن أبي عمير عن بعض أصحابنا عن زرارة عن أبي جعفر ع"),
        matn_raw="السائبة وغير السائبة سواء في المعتق. فأول ما فيه أنه مرسل وما هذا سبيله لا يعارض به الأخبار المسندة.",
        matn_normalised=norm("السائبة وغير السائبة سواء في المعتق. فأول ما فيه أنه مرسل وما هذا سبيله لا يعارض به الأخبار المسندة."),
        full_text_raw="السائبة",
        full_text_normalised=norm("السائبة"),
        source_url="https://lib.eshia.ir/10083/8/257",
    )
    h_i = Hadith(
        public_id="istibsar-4514",
        book_id=b_ist.id,
        sequence_in_book=1,
        sequence_in_page=1,
        printed_number="87",
        volume_start=4,
        page_start=27,
        volume_end=4,
        page_end=27,
        isnad_raw="محمد بن أبي عمير عن بعض أصحابنا عن زرارة عن أبي جعفر ع",
        isnad_normalised=norm("محمد بن أبي عمير عن بعض أصحابنا عن زرارة عن أبي جعفر ع"),
        matn_raw="السائبة وغير السائبة سواء في العتق. فأول ما فيه أنه مرسل وما هذا سبيله لا يعترض به على الأخبار المسندة.",
        matn_normalised=norm("السائبة وغير السائبة سواء في العتق. فأول ما فيه أنه مرسل وما هذا سبيله لا يعترض به على الأخبار المسندة."),
        full_text_raw="السائبة",
        full_text_normalised=norm("السائبة"),
        source_url="https://lib.eshia.ir/11002/4/27",
    )
    # 2. alkafi-5781 (`ابن أبي عمير عن بعض أصحابنا` + Majlisi `صحيح` + malformed Mir'at URL)
    h_k_mursal = Hadith(
        public_id="alkafi-5781",
        book_id=b_kafi.id,
        sequence_in_book=1,
        sequence_in_page=1,
        printed_number="6",
        volume_start=3,
        page_start=518,
        volume_end=3,
        page_end=518,
        isnad_raw="ابن أبي عمير عن بعض أصحابنا عن أبي عبد الله ع",
        isnad_normalised=norm("ابن أبي عمير عن بعض أصحابنا عن أبي عبد الله ع"),
        matn_raw="زكاة الحلي عاريته.",
        matn_normalised=norm("زكاة الحلي عاريته."),
        full_text_raw="زكاة الحلي عاريته.",
        full_text_normalised=norm("زكاة الحلي عاريته."),
        source_url="https://lib.eshia.ir/11005/3/518",
    )
    # 3. alkafi-11521 (`ابن أبي عمير عن الحسين بن أحمد المنقري عن خاله`)
    h_minq = Hadith(
        public_id="alkafi-11521",
        book_id=b_kafi.id,
        sequence_in_book=2,
        sequence_in_page=1,
        printed_number="2",
        volume_start=6,
        page_start=270,
        volume_end=6,
        page_end=270,
        isnad_raw="ابن أبي عمير عن الحسين بن أحمد المنقري عن خاله",
        isnad_normalised=norm("ابن أبي عمير عن الحسين بن أحمد المنقري عن خاله"),
        matn_raw="من أكل طعاما لم يدع إليه فإنما أكل قطعة من النار.",
        matn_normalised=norm("من أكل طعاما لم يدع إليه فإنما أكل قطعة من النار."),
        full_text_raw="من أكل طعاما لم يدع إليه",
        full_text_normalised=norm("من أكل طعاما لم يدع إليه"),
        source_url="https://lib.eshia.ir/11005/6/270",
    )
    db.add_all([h_t, h_i, h_k_mursal, h_minq])
    db.flush()

    db.add(
        HadithGrading(
            hadith_id=h_k_mursal.id,
            grader_key="majlisi_mirat",
            author_name_en="Allamah Majlisi",
            grade_ar="صحيح",
            grade_en="Sahih",
            reference_en="Mir'at al-'Uqul 16:35",
            source="mirat",
        )
    )
    db.add(
        HadithCommentary(
            commentary_book_id=b_mirat.id,
            hadith_id=h_k_mursal.id,
            source_key="mirat-al-uqul",
            source_sequence=1,
            report_raw="زكاة الحلي",
            report_normalised=norm("زكاة الحلي"),
            commentary_raw="الحديث السادس: صحيح.",
            commentary_normalised=norm("الحديث السادس: صحيح."),
            volume_start=16,
            volume_end=16,
            page_start=35,
            page_end=35,
            source_url="https://lib.eshia.ir/16/35",  # malformed without 71429!
            match_status="matched",
        )
    )

    for h_obj in (h_t, h_i):
        c = Chain(hadith_id=h_obj.id, chain_number=1, raw_isnad=h_obj.isnad_raw or "", node_count=4)
        db.add(c)
        db.flush()
        n0 = ChainNode(chain_id=c.id, position=0, raw_token="محمد بن أبي عمير", token_normalised=norm("محمد بن أبي عمير"), node_type="named_narrator")
        n1 = ChainNode(chain_id=c.id, position=1, raw_token="بعض أصحابنا", token_normalised=norm("بعض أصحابنا"), node_type="collective_phrase")
        n2 = ChainNode(chain_id=c.id, position=2, raw_token="زرارة", token_normalised=norm("زرارة"), node_type="named_narrator")
        n3 = ChainNode(chain_id=c.id, position=3, raw_token="أبي جعفر ع", token_normalised=norm("أبي جعفر ع"), node_type="imam")
        db.add_all([n0, n1, n2, n3])
        db.flush()
        db.add(MentionResolution(chain_node_id=n0.id, resolver_version=PERSON_RESOLVER_VERSION, rank=1, person_id=101, status="resolved"))
        db.add(MentionResolution(chain_node_id=n2.id, resolver_version=PERSON_RESOLVER_VERSION, rank=1, person_id=103, status="resolved"))

    c_km = Chain(hadith_id=h_k_mursal.id, chain_number=1, raw_isnad=h_k_mursal.isnad_raw or "", node_count=3)
    db.add(c_km)
    db.flush()
    km0 = ChainNode(chain_id=c_km.id, position=0, raw_token="ابن أبي عمير", token_normalised=norm("ابن أبي عمير"), node_type="named_narrator")
    km1 = ChainNode(chain_id=c_km.id, position=1, raw_token="بعض أصحابنا", token_normalised=norm("بعض أصحابنا"), node_type="collective_phrase")
    km2 = ChainNode(chain_id=c_km.id, position=2, raw_token="أبي عبد الله ع", token_normalised=norm("أبي عبد الله ع"), node_type="imam")
    db.add_all([km0, km1, km2])
    db.flush()
    db.add(MentionResolution(chain_node_id=km0.id, resolver_version=PERSON_RESOLVER_VERSION, rank=1, person_id=101, status="resolved"))

    c_mq = Chain(hadith_id=h_minq.id, chain_number=1, raw_isnad=h_minq.isnad_raw or "", node_count=3)
    db.add(c_mq)
    db.flush()
    mq0 = ChainNode(chain_id=c_mq.id, position=0, raw_token="ابن أبي عمير", token_normalised=norm("ابن أبي عمير"), node_type="named_narrator")
    mq1 = ChainNode(chain_id=c_mq.id, position=1, raw_token="الحسين بن أحمد المنقري", token_normalised=norm("الحسين بن أحمد المنقري"), node_type="named_narrator")
    mq2 = ChainNode(chain_id=c_mq.id, position=2, raw_token="خاله", token_normalised=norm("خاله"), node_type="named_narrator")
    db.add_all([mq0, mq1, mq2])
    db.flush()
    db.add(MentionResolution(chain_node_id=mq0.id, resolver_version=PERSON_RESOLVER_VERSION, rank=1, person_id=101, status="resolved"))
    db.add(MentionResolution(chain_node_id=mq1.id, resolver_version=PERSON_RESOLVER_VERSION, rank=1, person_id=102, status="resolved"))

    rebuild_fts_indexes(db, tables=[FTS_HADITHS_TABLE, FTS_PAGES_TABLE])
    db.commit()

    # 1. Compiler commentary excluded from default matn search, searchable via compiler_commentary_only
    assert search_hadiths_fts(db, "لا يعارض به الأخبار المسندة", phrase=True) == []
    assert search_hadiths_fts(db, "لا يعارض به الأخبار المسندة", phrase=True, compiler_commentary_only=True) == [h_t.id]
    tc = query_topic_hadiths(db, queries=["لا يعارض به الأخبار المسندة"], chapter_cues=[], source_book_ids=["10083", "11002"])
    assert tc["coverage_ledger"]["deduplication"]["raw_matched_reports"] == 0

    # 2. Witness ledger collapses same-compiler Tahdhib+Istibsar -> 1 independent witness & compares `يعارض`/`يعترض`
    wl_ti = compute_witness_ledger(db, witness_ids=["tahdhib-11079", "istibsar-4514"], mode="conservative")
    assert wl_ti["independent_witness_count"] == 1
    assert wl_ti["independence_metrics"]["independent_compiler_authorities"] == 1
    dep = wl_ti["source_dependencies"][0]
    assert dep["type"] == "same_compiler_parallel_work"
    assert any(
        d["upstream_wording"] == norm("يعارض") and d["dependent_wording"] == norm("يعترض")
        for d in dep["compiler_commentary_wording_differences"]
    )
    assert len(wl_ti["witnesses"][0]["anonymous_or_unresolved_intermediaries"]) == 1

    # 3. Anonymous terminal link (`عن بعض أصحابنا` in alkafi-5781 & `عن خاله` in alkafi-11521) preserved as endpoint
    wl_anon = compute_witness_ledger(db, witness_ids=["alkafi-5781", "alkafi-11521"], mode="conservative")
    assert wl_anon["independence_metrics"]["distinct_named_direct_reporters"] == 0
    assert wl_anon["independence_metrics"]["anonymous_direct_reporter_routes"] == 2
    w_minq = next(w for w in wl_anon["witnesses"] if w["witness_uid"] == "alkafi-11521")
    assert w_minq["endpoint"]["is_anonymous_endpoint"] is True
    assert w_minq["last_named_transmitter"]["canonical_name_ar"] == "الحسين بن أحمد المنقري"
    assert any(e["to_canonical_ar"] == "الحسين بن أحمد المنقري" for e in w_minq["verified_named_transmission_edges"])

    # 4. Hadith dossier canonicalizes malformed commentary URL + surfaces methodology_comparison
    dos = get_hadith_dossier(db, "alkafi-5781")
    assert dos is not None
    assert dos["commentaries"][0]["source_url"] == "https://lib.eshia.ir/71429/16/35"
    mc = dos["methodology_comparison"]
    assert mc["is_formally_connected"] is False
    assert any(f["framework"] == "khui_general_rijali_rule" for f in mc["methodological_frameworks"])

    # 5. `test_rijal_principle` empirically finds al-Minqari (weakened in Najashi 14028), anonymous links, and al-Tusi's rejection!
    trp = test_rijal_principle(db, subject="محمد بن أبي عمير")
    assert trp["status"] == "ok"
    assert any(t["teacher_canonical_name_ar"] == "الحسين بن أحمد المنقري" for t in trp["explicitly_weakened_teachers"])
    assert trp["corpus_transmission_census"]["anonymous_intermediary_transmissions"] >= 2
    assert len(trp["contrary_scholarly_applications"]) == 2
