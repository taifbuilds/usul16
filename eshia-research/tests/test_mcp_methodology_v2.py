"""Regression tests for Usul16 MCP v2 methodological & retrieval upgrades:
1. Symmetric Arabic `و` conjunction spacing across FTS5 and SQL fallbacks.
2. Embedded-dialogue (`وقد أخبرنا/أخبرني`), imperative `أخبرنا/أخبرني`, `به`, and
   cross-page unfinished-isnād preservation in `collection_split.split_volume`.
3. Source / compiler dependency detection (`transmits_via_extant_compiler`,
   `embedded_subchain_excerpt`, `intra_book_duplicate_transmission`) in
   `compute_witness_ledger` and `run_forensic_sweep`.
4. Structural sub-span segmentation and `proposition_queries` verification.
5. Independent `scattered_cross_chapter_benchmark` in `measure_blind_chapter_recall`.
6. Strict Ma'sum whole-name guard in `_explicit_masum_person` (preventing
   Ibn Qulawayh, al-Saduq, Ja'far b. Muhammad b. Malik, etc. from matching Imams).
"""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from eshia_research.collection_split import _REPORT, Rule, split_volume
from eshia_research.db import Base
from eshia_research.forensic_sweep import run_forensic_sweep
from eshia_research.fts import (
    FTS_HADITHS_TABLE,
    FTS_PAGES_TABLE,
    build_fts_match_expression,
    rebuild_fts_indexes,
    rebuild_staged_reports_fts,
    search_hadiths_fts,
    search_pages_fts,
    search_staged_reports_fts,
)
from eshia_research.mcp.audit import audit_claim_cluster, search_reference_texts
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    Hadith,
    MentionResolution,
    Page,
    Person,
    StagedChain,
    StagedChainNode,
    StagedReport,
    Volume,
)
from eshia_research.normalise import (
    fold_conjunction_spacing,
    normalise_arabic_persian as norm,
)
from eshia_research.rijal.person_resolver import (
    PERSON_RESOLVER_VERSION,
    PersonLookup,
    _explicit_masum_person,
)
from eshia_research.search import search_pages
from eshia_research.topic_census import (
    ScatteredRecallBenchmarkCase,
    measure_blind_chapter_recall,
    query_topic_hadiths,
)
from eshia_research.witness_ledger import compute_witness_ledger

AMRI_SPACED_MATN = (
    "قَالَ: اجْتَمَعْتُ أَنَا وَ الشَّيْخُ أَبُو عَمْرٍو عِنْدَ أَحْمَدَ بْنِ إِسْحَاقَ "
    "فَقُلْتُ لَهُ يَا أَبَا عَمْرٍو إِنِّي أُرِيدُ أَنْ أَسْأَلَكَ وَ مَا أَنَا بِشَاكٍّ. "
    "وَ قَدْ أَخْبَرَنَا أَحْمَدُ بْنُ إِسْحَاقَ أَبُو عَلِيٍّ عَنْ أَبِي الْحَسَنِ ع قَالَ سَأَلْتُهُ "
    "فَقَالَ لَهُ الْعَمْرِيُّ ثِقَتِي قَالَ وَ أَخْبَرَنِي أَبُو عَلِيٍّ أَنَّهُ سَأَلَ أَبَا مُحَمَّدٍ "
    "الْحَسَنَ بْنَ عَلِيٍّ عَنْ مِثْلِ ذَلِكَ فَقَالَ لَهُ الْعَمْرِيُّ وَ ابْنُهُ ثِقَتَانِ "
    "فَمَا أَدَّيَا إِلَيْكَ فَعَنِّي يُؤَدِّيَانِ فَهَذَا قَوْلُ إِمَامَيْنِ قَدْ مَضَيَا فِيكَ. "
    "قَالَ فَخَرَّ أَبُو عَمْرٍو سَاجِداً وَ بَكَى ثُمَّ قَالَ سَلْ. "
    "- قَالَ الْكُلَيْنِيُّ رَحِمَهُ اللَّهُ وَ حَدَّثَنِي شَيْخٌ مِنْ أَصْحَابِنَا ذَهَبَ عَنِّي اسْمُهُ "
    "أَنَّ أَبَا عَمْرٍو سَأَلَ عَنْ أَحْمَدَ بْنِ إِسْحَاقَ عَنْ مِثْلِ هَذَا فَأَجَابَ بِمِثْلِ هَذَا."
)
AMRI_ATTACHED_MATN = AMRI_SPACED_MATN.replace("وَ ابْنُهُ", "وَابْنُهُ")


def test_arabic_waw_conjunction_spacing_symmetry_fts_and_folding() -> None:
    q_attached = "العمري وابنه ثقتان"
    q_spaced = "العمري و ابنه ثقتان"

    assert fold_conjunction_spacing(norm(q_attached)) == fold_conjunction_spacing(norm(q_spaced))
    # Single-letter sequences like `م ح م د` must never be glued together
    assert fold_conjunction_spacing(norm("م ح م د")) == norm("م ح م د")

    assert build_fts_match_expression(q_attached, phrase=False) == build_fts_match_expression(
        q_spaced, phrase=False
    )
    assert build_fts_match_expression(q_attached, phrase=True) == build_fts_match_expression(
        q_spaced, phrase=True
    )


def test_embedded_dialogue_and_cross_page_isnad_preservation() -> None:
    rule = Rule(opening=_REPORT)

    # 1. Exact 15084 p. 359-361 structure across 3 pages (embedded `وقد أخبرنا` + tail `قال الكليني وحدثني`)
    pages_359_361 = [
        (
            359,
            [
                "وَ أَخْبَرَنَا جَمَاعَةٌ عَنْ أَبِي الْقَاسِمِ جَعْفَرِ بْنِ مُحَمَّدِ بْنِ قُولَوَيْهِ "
                "كُلِّهِمْ عَنْ مُحَمَّدِ بْنِ يَعْقُوبَ الْكُلَيْنِيِّ عَنْ مُحَمَّدِ بْنِ يَحْيَى "
                "عَنْ عَبْدِ اللَّهِ بْنِ جَعْفَرٍ الْحِمْيَرِيِّ قَالَ: اجْتَمَعْتُ أَنَا وَ الشَّيْخُ أَبُو عَمْرٍو.",
                "فَقُلْتُ لَهُ يَا بَا عَمْرٍو إِنِّي أُرِيدُ أَنْ",
            ],
        ),
        (
            360,
            [
                "أَسْأَلَكَ عَنْهُ فَإِنَّ اعْتِقَادِي أَنَّ الْأَرْضَ لَا تَخْلُو مِنْ حُجَّةٍ.",
                "وَ قَدْ أَخْبَرَنَا أَحْمَدُ بْنُ إِسْحَاقَ أَبُو عَلِيٍّ عَنْ أَبِي الْحَسَنِ ع قَالَ سَأَلْتُهُ "
                "فَقَالَ لَهُ الْعَمْرِيُّ وَ ابْنُهُ ثِقَتَانِ فَهَذَا قَوْلُ إِمَامَيْنِ قَدْ مَضَيَا فِيكَ.",
                "قَالَ فَخَرَّ أَبُو عَمْرٍو سَاجِداً وَ بَكَى.",
            ],
        ),
        (
            361,
            [
                "قال الكليني و حدثني شيخ من أصحابنا ذهب عني اسمه أن أبا عمرو سئل عن أحمد بن إسحاق عن مثل هذا.",
                "وَ أَخْبَرَنَا جَمَاعَةٌ عَنْ مُحَمَّدِ بْنِ عَلِيِّ بْنِ الْحُسَيْنِ بْنِ مُوسَى بْنِ بَابَوَيْهِ "
                "عَنْ أَحْمَدَ بْنِ هَارُونَ قَالَ: خَرَجَ التَّوْقِيعُ.",
            ],
        ),
    ]
    pieces = split_volume(pages_359_361, rule)
    assert len(pieces) == 2
    assert (pieces[0].start_page, pieces[0].end_page) == (359, 361)
    assert "الْعَمْرِيُّ وَ ابْنُهُ ثِقَتَانِ" in pieces[0].text
    assert "قال الكليني" in pieces[0].text
    assert pieces[1].start_page == 361

    # 2. 15084 p. 243 two-paragraph embedded proof (`وقد أخبرني` + `وأخبرني أبو علي أنه سأل ... عن مثل ذلك`)
    pages_243 = [
        (
            243,
            [
                "مُحَمَّدُ بْنُ يَعْقُوبَ عَنْ بَعْضِ أَصْحَابِنَا عَنْ عَبْدِ اللَّهِ بْنِ جَعْفَرٍ الْحِمْيَرِيِّ قَالَ: اجْتَمَعْتُ وَ الشَّيْخُ أَبُو عَمْرٍو.",
                "وَ قَدْ أَخْبَرَنِي أَبُو عَلِيٍّ أَحْمَدُ بْنُ إِسْحَاقَ أَنَّهُ سَأَلَ أَبَا الْحَسَنِ ع فَقَالَ الْعَمْرِيُّ ثِقَتِي.",
                "وَ أَخْبَرَنِي أَبُو عَلِيٍّ أَنَّهُ سَأَلَ أَبَا مُحَمَّدٍ ع عَنْ مِثْلِ ذَلِكَ فَقَالَ لَهُ الْعَمْرِيُّ وَ ابْنُهُ ثِقَتَانِ.",
                "قَالَ فَخَرَّ أَبُو عَمْرٍو سَاجِداً.",
            ],
        )
    ]
    pieces_243 = split_volume(pages_243, rule)
    assert len(pieces_243) == 1
    assert "الْعَمْرِيُّ وَ ابْنُهُ ثِقَتَانِ" in pieces_243[0].text

    # 3. Cross-page unfinished isnad (p. 64 -> p. 65) + imperative `أخبرني` + preposition `به`
    pages_cross = [
        (
            64,
            [
                "وَ رَوَى مُحَمَّدُ بْنُ الْحَسَنِ بْنِ الْوَلِيدِ عَنِ الصَّفَّارِ وَ سَعْدِ بْنِ عَبْدِ اللَّهِ"
            ],
        ),
        (
            65,
            [
                "الْأَشْعَرِيِّ جَمِيعاً عَنْ يَعْقُوبَ بْنِ يَزِيدَ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ إِنْ هَلَكْتُ فَاصْنَعُوا",
            ],
        ),
        (
            66,
            [
                "بِهِ مَا يُصْنَعُ بِقَاتِلِ النَّبِيِّ فَقَالَ لَهُ",
            ],
        ),
        (
            67,
            [
                "يَا جَابِرُ أَخْبِرْنِي عَنِ اللَّوْحِ الَّذِي رَأَيْتَهُ فِي يَدِ أُمِّي فَاطِمَةَ.",
            ],
        ),
    ]
    pieces_cross = split_volume(pages_cross, rule)
    assert len(pieces_cross) == 1
    assert (pieces_cross[0].start_page, pieces_cross[0].end_page) == (64, 67)


def _build_methodology_fixture_db() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = Session(engine)

    b_kafi = Book(
        source_book_id="11005",
        title_original="الكافي",
        title_normalised=norm("الكافي"),
        source_url="https://lib.eshia.ir/11005",
        volume_count=8,
    )
    b_ghayba = Book(
        source_book_id="15084",
        title_original="الغيبة للطوسي",
        title_normalised=norm("الغيبة للطوسي"),
        source_url="https://lib.eshia.ir/15084",
        volume_count=1,
    )
    b_wasail = Book(
        source_book_id="11025",
        title_original="وسائل الشيعة",
        title_normalised=norm("وسائل الشيعة"),
        source_url="https://lib.eshia.ir/11025",
        volume_count=30,
    )
    db.add_all([b_kafi, b_ghayba, b_wasail])
    db.flush()

    p_kulayni = Person(
        id=16355,
        canonical_name_ar="محمد بن يعقوب الكليني",
        canonical_name_norm=norm("محمد بن يعقوب الكليني"),
        kind="individual",
    )
    p_ibn_qul = Person(
        id=2252,
        canonical_name_ar="جعفر بن محمد بن قولويه",
        canonical_name_norm=norm("جعفر بن محمد بن قولويه"),
        kind="individual",
    )
    p_attar = Person(
        id=11938,
        canonical_name_ar="محمد بن يحيى العطار",
        canonical_name_norm=norm("محمد بن يحيى العطار"),
        kind="individual",
    )
    p_himyari = Person(
        id=6724,
        canonical_name_ar="عبد الله بن جعفر الحميري",
        canonical_name_norm=norm("عبد الله بن جعفر الحميري"),
        kind="individual",
    )
    p_zurara = Person(
        id=4945,
        canonical_name_ar="زرارة بن أعين",
        canonical_name_norm=norm("زرارة بن أعين"),
        kind="individual",
    )
    db.add_all([p_kulayni, p_ibn_qul, p_attar, p_himyari, p_zurara])
    db.flush()

    vol1 = Volume(book_id=b_kafi.id, volume_number=1, source_url="https://lib.eshia.ir/11005/1/1")
    vol_g = Volume(book_id=b_ghayba.id, volume_number=1, source_url="https://lib.eshia.ir/15084/1/1")
    db.add_all([vol1, vol_g])
    db.flush()

    pg_k = Page(
        book_id=b_kafi.id,
        volume_id=vol1.id,
        volume_number=1,
        page_number=329,
        text_raw=AMRI_SPACED_MATN,
        text_normalised=norm(AMRI_SPACED_MATN),
        source_url="https://lib.eshia.ir/11005/1/329",
        checksum="k-329",
    )
    pg_g = Page(
        book_id=b_ghayba.id,
        volume_id=vol_g.id,
        volume_number=1,
        page_number=360,
        text_raw=AMRI_SPACED_MATN,
        text_normalised=norm(AMRI_SPACED_MATN),
        source_url="https://lib.eshia.ir/15084/1/360",
        checksum="g-360",
    )
    db.add_all([pg_k, pg_g])
    db.flush()

    # 1. Primary witness in al-Kafi (`alkafi-863`, spaced `وَ ابْنُهُ`)
    isnad_k = "مُحَمَّدُ بْنُ عَبْدِ اللَّهِ وَ مُحَمَّدُ بْنُ يَحْيَى جَمِيعاً عَنْ عَبْدِ اللَّهِ بْنِ جَعْفَرٍ الْحِمْيَرِيِّ"
    h863 = Hadith(
        public_id="alkafi-863",
        book_id=b_kafi.id,
        page_start_id=pg_k.id,
        volume_start=1,
        page_start=329,
        volume_end=1,
        page_end=330,
        sequence_in_book=863,
        sequence_in_page=1,
        printed_number="1",
        section_title="بَابٌ فِي التَّسْمِيَةِ",
        isnad_raw=isnad_k,
        isnad_normalised=norm(isnad_k),
        matn_raw=AMRI_SPACED_MATN,
        matn_normalised=norm(AMRI_SPACED_MATN),
        full_text_raw=f"{isnad_k} {AMRI_SPACED_MATN}",
        full_text_normalised=norm(f"{isnad_k} {AMRI_SPACED_MATN}"),
        source_url="https://lib.eshia.ir/11005/1/329",
        review_status="pending",
    )
    # 2. Unrelated hadith in al-Kafi (scattered Bada' in Halal Food chapter for scattered recall & unmatched proposition test)
    bada_matn = "سمعت الرضا ع يقول ما بعث الله نبيا الا بتحريم الخمر وان يقر لله بالبداء"
    h_bada = Hadith(
        public_id="alkafi-9000",
        book_id=b_kafi.id,
        page_start_id=pg_k.id,
        volume_start=6,
        page_start=200,
        volume_end=6,
        page_end=200,
        sequence_in_book=9000,
        sequence_in_page=1,
        printed_number="2",
        section_title="باب الذبائح والأطعمة",
        isnad_raw="زرارة بن أعين عن أبي الحسن ع",
        isnad_normalised=norm("زرارة بن أعين عن أبي الحسن ع"),
        matn_raw=bada_matn,
        matn_normalised=norm(bada_matn),
        full_text_raw=bada_matn,
        full_text_normalised=norm(bada_matn),
        source_url="https://lib.eshia.ir/11005/6/200",
        review_status="pending",
    )
    db.add_all([h863, h_bada])
    db.flush()

    c863 = Chain(hadith_id=h863.id, chain_number=1, raw_isnad=isnad_k, node_count=2)
    db.add(c863)
    db.flush()
    cn0 = ChainNode(
        chain_id=c863.id,
        position=0,
        raw_token="محمد بن عبد الله ومحمد بن يحيى جميعا",
        token_normalised=norm("محمد بن عبد الله ومحمد بن يحيى جميعا"),
        node_type="named_narrator",
    )
    cn1 = ChainNode(
        chain_id=c863.id,
        position=1,
        raw_token="عبد الله بن جعفر الحميري",
        token_normalised=norm("عبد الله بن جعفر الحميري"),
        node_type="named_narrator",
    )
    db.add_all([cn0, cn1])
    db.flush()
    db.add(
        MentionResolution(
            chain_node_id=cn1.id,
            resolver_version=PERSON_RESOLVER_VERSION,
            rank=1,
            person_id=p_himyari.id,
            status="resolved",
            method="exact",
        )
    )

    # 3. Two Stage 2 citations in Ghayba al-Tusi (`15084`) transmitting explicitly through al-Kulayni
    sr_243 = StagedReport(
        id=5001,
        source_book_id="15084",
        tier="1B",
        compiler_death_ah=460,
        volume=1,
        start_page=243,
        end_page=244,
        layer="primary_text",
        isnad_raw="مُحَمَّدُ بْنُ يَعْقُوبَ عَنْ بَعْضِ أَصْحَابِنَا عَنْ عَبْدِ اللَّهِ بْنِ جَعْفَرٍ الْحِمْيَرِيِّ",
        matn_raw=AMRI_SPACED_MATN,
        matn_norm=norm(AMRI_SPACED_MATN),
        source_url="https://lib.eshia.ir/15084/1/243",
    )
    sr_359 = StagedReport(
        id=5002,
        source_book_id="15084",
        tier="1B",
        compiler_death_ah=460,
        volume=1,
        start_page=359,
        end_page=361,
        layer="primary_text",
        isnad_raw="وَ أَخْبَرَنَا جَمَاعَةٌ عَنْ أَبِي الْقَاسِمِ جَعْفَرِ بْنِ مُحَمَّدِ بْنِ قُولَوَيْهِ كُلِّهِمْ عَنْ مُحَمَّدِ بْنِ يَعْقُوبَ الْكُلَيْنِيِّ عَنْ مُحَمَّدِ بْنِ يَحْيَى عَنْ عَبْدِ اللَّهِ بْنِ جَعْفَرٍ الْحِمْيَرِيِّ",
        matn_raw=AMRI_SPACED_MATN,
        matn_norm=norm(AMRI_SPACED_MATN),
        source_url="https://lib.eshia.ir/15084/1/359",
    )
    # 4. Secondary compendium citation in Wasa'il (`11025`) with attached `وَابْنُهُ`
    sr_wasail = StagedReport(
        id=6001,
        source_book_id="11025",
        tier="collection",
        volume=27,
        start_page=138,
        end_page=138,
        layer="primary_text",
        isnad_raw="محمد بن يعقوب عن محمد بن يحيى عن عبد الله بن جعفر الحميري",
        matn_raw=AMRI_ATTACHED_MATN,
        matn_norm=norm(AMRI_ATTACHED_MATN),
        source_url="https://lib.eshia.ir/11025/27/138",
    )
    db.add_all([sr_243, sr_359, sr_wasail])
    db.flush()

    sc_243 = StagedChain(
        staged_report_id=sr_243.id,
        chain_index=0,
        isnad_raw=sr_243.isnad_raw or "",
        opening_type="full",
    )
    sc_359 = StagedChain(
        staged_report_id=sr_359.id,
        chain_index=0,
        isnad_raw=sr_359.isnad_raw or "",
        opening_type="full",
    )
    db.add_all([sc_243, sc_359])
    db.flush()

    db.add_all(
        [
            StagedChainNode(
                staged_chain_id=sc_243.id,
                position=0,
                surface_form="محمد بن يعقوب",
                surface_norm=norm("محمد بن يعقوب"),
                resolved_person_id=None,  # even if unresolved in conservative mode!
                resolution_status="ambiguous",
            ),
            StagedChainNode(
                staged_chain_id=sc_243.id,
                position=1,
                surface_form="بعض أصحابنا",
                surface_norm=norm("بعض أصحابنا"),
                is_gap=True,
                gap_kind="collective_iddah",
                resolution_status="gap",
            ),
            StagedChainNode(
                staged_chain_id=sc_243.id,
                position=2,
                surface_form="عبد الله بن جعفر الحميري",
                surface_norm=norm("عبد الله بن جعفر الحميري"),
                resolved_person_id=p_himyari.id,
                resolution_status="resolved",
            ),
            StagedChainNode(
                staged_chain_id=sc_359.id,
                position=0,
                surface_form="أبي القاسم جعفر بن محمد بن قولويه",
                surface_norm=norm("أبي القاسم جعفر بن محمد بن قولويه"),
                resolved_person_id=p_ibn_qul.id,
                resolution_status="resolved",
            ),
            StagedChainNode(
                staged_chain_id=sc_359.id,
                position=1,
                surface_form="محمد بن يعقوب الكليني",
                surface_norm=norm("محمد بن يعقوب الكليني"),
                resolved_person_id=p_kulayni.id,
                resolution_status="resolved",
            ),
            StagedChainNode(
                staged_chain_id=sc_359.id,
                position=2,
                surface_form="محمد بن يحيى",
                surface_norm=norm("محمد بن يحيى"),
                resolved_person_id=p_attar.id,
                resolution_status="resolved",
            ),
            StagedChainNode(
                staged_chain_id=sc_359.id,
                position=3,
                surface_form="عبد الله بن جعفر الحميري",
                surface_norm=norm("عبد الله بن جعفر الحميري"),
                resolved_person_id=p_himyari.id,
                resolution_status="resolved",
            ),
        ]
    )
    rebuild_fts_indexes(db, tables=[FTS_HADITHS_TABLE, FTS_PAGES_TABLE])
    rebuild_staged_reports_fts(db)
    db.commit()
    return db


def test_all_search_tools_match_attached_and_spaced_waw_identically() -> None:
    db = _build_methodology_fixture_db()
    q1 = "العمري وابنه ثقتان"
    q2 = "العمري و ابنه ثقتان"

    assert search_hadiths_fts(db, q1, phrase=False) == search_hadiths_fts(db, q2, phrase=False) == [1]
    assert search_hadiths_fts(db, q1, phrase=True) == search_hadiths_fts(db, q2, phrase=True) == [1]
    assert set(search_staged_reports_fts(db, q1, phrase=False)) == {5001, 5002, 6001}
    assert set(search_staged_reports_fts(db, q1, phrase=True)) == {5001, 5002, 6001}
    assert set(search_staged_reports_fts(db, q2, phrase=True)) == {5001, 5002, 6001}
    assert set(search_pages_fts(db, q1, phrase=True)) == set(search_pages_fts(db, q2, phrase=True))

    sw1 = run_forensic_sweep(db, queries=[q1])
    sw2 = run_forensic_sweep(db, queries=[q2])
    assert sw1["summary"]["total_reports"] == sw2["summary"]["total_reports"] == 3
    assert sw1["summary"]["independent_primary_reports"] == 1
    assert sw1["summary"]["compiler_dependent_reports"] == 2

    tc1 = query_topic_hadiths(db, queries=[q1])
    tc2 = query_topic_hadiths(db, queries=[q2])
    assert (
        tc1["coverage_ledger"]["deduplication"]["raw_matched_reports"]
        == tc2["coverage_ledger"]["deduplication"]["raw_matched_reports"]
        == 4
    )
    assert len(search_pages(db, q1)) == len(search_pages(db, q2)) >= 1
    assert (
        search_reference_texts(db, q1, source_book_ids=["15084"], phrase=True)["count"]
        == search_reference_texts(db, q2, source_book_ids=["15084"], phrase=True)["count"]
        == 1
    )
    assert (
        audit_claim_cluster(db, query=q1)["summary"]["report_count"]
        == audit_claim_cluster(db, query=q2)["summary"]["report_count"]
        == 1
    )


def test_witness_ledger_collapses_compiler_dependence_and_verifies_subspans() -> None:
    db = _build_methodology_fixture_db()
    for mode in ("conservative", "most_probable"):
        ledger = compute_witness_ledger(
            db,
            witness_ids=[
                "alkafi-863",
                "staged:15084:1:243:5001",
                "staged:15084:1:359:5002",
                "alkafi-9000",
            ],
            mode=mode,
            proposition_queries=["العمري وابنه ثقتان"],
        )
        assert ledger["status"] == "ok"
        assert ledger["total_witnesses"] == 4
        # Both 15084 witnesses route through al-Kulayni (`alkafi-863`), leaving only alkafi-863 + alkafi-9000 independent
        assert ledger["independent_witness_count"] == 2
        assert ledger["derivative_or_duplicate_witness_count"] == 2
        assert len(ledger["source_dependencies"]) == 2
        assert all(
            dep["via_compiler_key"] == "kulayni"
            and dep["upstream_witness_uids"] == ["alkafi-863"]
            for dep in ledger["source_dependencies"]
        )

        # Proposition-specific verification excludes off-topic `alkafi-9000` and attributes `alkafi-863` to embedded span!
        pv = ledger["proposition_verification"]
        assert pv["verified_matching_witness_count"] == 3
        assert pv["verified_independent_witness_count"] == 1
        assert pv["verified_independent_endpoint_count"] == 1
        assert pv["unmatched_witness_uids"] == ["alkafi-9000"]
        assert "alkafi-863" in pv["embedded_narration_witness_uids"]

        w863 = next(w for w in ledger["witnesses"] if w["witness_uid"] == "alkafi-863")
        assert w863["is_independent_witness"] is True
        assert w863["proposition_match"]["governing_span"] == "embedded_sub_narration"
        assert "احمد بن اسحاق" in w863["proposition_match"]["effective_clause_transmitter"]
        assert w863["appended_tail_note"]["has_anonymous_or_mursal_link"] is True

        # Tail-note-only query (`ذهب عني اسمه`) must NOT count as a main/embedded verified witness
        tail_ledger = compute_witness_ledger(
            db,
            witness_ids=["alkafi-863"],
            mode=mode,
            proposition_queries=["ذهب عني اسمه"],
        )
        tpv = tail_ledger["proposition_verification"]
        assert tpv["verified_matching_witness_count"] == 0
        assert tpv["verified_independent_witness_count"] == 0
        assert tpv["tail_note_only_witness_uids"] == ["alkafi-863"]

    # Even if caller omits `alkafi-863` and passes only the two 15084 repeats, intra-book repeat collapses 2 -> 1
    # AND `unlisted_upstream_compiler_parallels` warns that `alkafi-863` exists in 11005!
    only_tusi = compute_witness_ledger(
        db,
        witness_ids=["staged:15084:1:243:5001", "staged:15084:1:359:5002"],
        mode="conservative",
    )
    assert only_tusi["independent_witness_count"] == 1
    assert only_tusi["witnesses"][0]["unlisted_upstream_compiler_parallels"] == ["alkafi-863"]


def test_scattered_cross_chapter_recall_benchmark() -> None:
    db = _build_methodology_fixture_db()
    custom_scattered = (
        ScatteredRecallBenchmarkCase(
            slug="scattered_bada_in_food_chapter",
            description="Bada' report buried inside Halal Food chapter",
            ground_truth_uids=("alkafi-9000",),
            standard_queries=("البداء", "بدا لله"),
            standard_chapter_cues=("البداء",),
        ),
    )
    res = measure_blind_chapter_recall(db, cases=(), scattered_cases=custom_scattered)
    sb = res["scattered_cross_chapter_benchmark"]
    assert sb["cases_evaluated"] == 1
    assert sb["total_scattered_ground_truth_reports"] == 1
    assert sb["text_only_recovered"] == 1
    assert sb["scattered_hybrid_recall_rate"] == 1.0


def test_explicit_masum_never_misclassifies_scholars_or_books() -> None:
    # Minimal PersonLookup containing all 14 Ma'sumin
    from eshia_research.rijal.person_resolver import MASUMIN

    person_kind = {}
    person_name = {}
    for idx, (canon_ar, _) in enumerate(MASUMIN, start=1):
        person_kind[idx] = "masum"
        person_name[idx] = norm(canon_ar)
    lookup = PersonLookup(
        form_index={},
        person_kind=person_kind,
        person_name=person_name,
        person_name_ar={},
        father_of={},
        rosters={},
    )

    for scholar_or_book in (
        "جعفر بن محمد بن قولويه",
        "أبو القاسم جعفر بن محمد",
        "الجليل أبو جعفر محمد بن علي بن الحسين بن موسى بن بابويه القمي",
        "جعفر بن محمد بن مالك الفزاري",
        "جعفر بن محمد بن مسرور",
        "موسى بن جعفر البغدادي",
        "علي بن الحسين السعدآبادي",
        "محمد بن يعقوب بن الحكم العسكري",
        "عيون أخبار الرضا",
    ):
        assert _explicit_masum_person(norm(scholar_or_book), lookup, strict_whole_name=True) is None
        assert _explicit_masum_person(norm(scholar_or_book), lookup, strict_whole_name=False) is None

    for true_masum in (
        "رسول الله ص",
        "أمير المؤمنين علي بن أبي طالب",
        "فاطمة الزهراء",
        "علي بن الحسين زين العابدين",
        "جعفر بن محمد الصادق",
        "أبو عبد الله الصادق",
        "علي بن موسى الرضا",
        "الحسن بن علي العسكري",
        "صاحب الزمان",
    ):
        assert _explicit_masum_person(norm(true_masum), lookup, strict_whole_name=True) is not None
        assert _explicit_masum_person(norm(true_masum), lookup, strict_whole_name=False) is not None
