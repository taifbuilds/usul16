"""Unit tests for full-shelf belief & fiqh topic census (`topic_census.py`)."""

from __future__ import annotations

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from eshia_research.db import Base
from eshia_research.fts import (
    FTS_HADITHS_TABLE,
    FTS_PAGES_TABLE,
    FTS_STAGED_REPORTS_TABLE,
    rebuild_fts_indexes,
)
from eshia_research.models import (
    Book,
    Hadith,
    HadithGrading,
    HadithTranslation,
    Page,
    StagedReport,
    Volume,
)
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.topic_census import (
    RecallBenchmarkCase,
    infer_attributed_speaker,
    measure_blind_chapter_recall,
    query_topic_hadiths,
)


def _make_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return Session(engine)


def _seed_book_page(db: Session, sbid: str, title: str, vol: int = 1, pg: int = 10) -> tuple[Book, Page]:
    book = db.scalar(select(Book).where(Book.source_book_id == sbid))
    if book is None:
        book = Book(
            source_book_id=sbid,
            title_original=title,
            title_normalised=normalise_arabic_persian(title),
            source_url=f"https://lib.eshia.ir/{sbid}",
            volume_count=1,
        )
        db.add(book)
        db.flush()
    v = db.scalar(select(Volume).where(Volume.book_id == book.id, Volume.volume_number == vol))
    if v is None:
        v = Volume(
            book_id=book.id,
            volume_number=vol,
            source_url=f"https://lib.eshia.ir/{sbid}/{vol}/1",
        )
        db.add(v)
        db.flush()
    p = Page(
        book_id=book.id,
        volume_id=v.id,
        volume_number=vol,
        page_number=pg,
        text_raw=title,
        text_normalised=normalise_arabic_persian(title),
        source_url=f"https://lib.eshia.ir/{sbid}/{vol}/{pg}",
        checksum=f"{sbid}-{vol}-{pg}",
    )
    db.add(p)
    db.flush()
    return book, p


def test_infer_attributed_speaker_disambiguates_imam_kunyas() -> None:
    assert (
        infer_attributed_speaker("عن أبي عبد الله ع قال", "ما عبد الله بشيء")["speaker_key"]
        == "sadiq"
    )
    assert (
        infer_attributed_speaker("عن أبي جعفر الثاني ع", "قال كذا")["speaker_key"]
        == "jawad"
    )
    assert (
        infer_attributed_speaker("عن أبي جعفر ع", "قال كذا")["speaker_key"]
        == "baqir"
    )
    assert (
        infer_attributed_speaker("عن أبي الحسن الأول ع", "قال")["speaker_key"]
        == "kazim"
    )
    assert (
        infer_attributed_speaker("عن أبي الحسن الثالث ع", "قال")["speaker_key"]
        == "hadi"
    )
    assert (
        infer_attributed_speaker("", "قال رسول الله ص إني تارك فيكم")["speaker_key"]
        == "prophet"
    )


def test_query_topic_hadiths_groups_compendia_resolves_ditto_and_flags_orphans() -> None:
    db = _make_session()
    kafi, p_kafi = _seed_book_page(db, "11005", "الكافي", 1, 146)
    _seed_book_page(db, "15046", "التوحيد", 1, 332)
    _seed_book_page(db, "11025", "وسائل الشيعة", 15, 200)
    _seed_book_page(db, "11015", "مستدرك الوسائل", 12, 90)

    matn1 = "ما عبد الله بشيء مثل البداء وما تنبأ نبي قط حتى يقر لله بالبداء"
    h1 = Hadith(
        public_id="alkafi-390",
        book_id=kafi.id,
        page_start_id=p_kafi.id,
        page_end_id=p_kafi.id,
        sequence_in_book=1,
        sequence_in_page=1,
        printed_number="1",
        volume_start=1,
        volume_end=1,
        page_start=146,
        page_end=146,
        section_title="باب البداء",
        full_text_raw=matn1,
        full_text_normalised=normalise_arabic_persian(matn1),
        isnad_raw="محمد بن يحيى عن أحمد بن محمد بن عيسى عن الحجال عن أبي اسحاق الثعلبي عن أبي عبد الله ع",
        isnad_normalised=normalise_arabic_persian("محمد بن يحيى عن أبي عبد الله ع"),
        matn_raw=matn1,
        matn_normalised=normalise_arabic_persian(matn1),
        source_url="https://lib.eshia.ir/11005/1/146",
        extraction_method="test",
    )
    db.add(h1)
    db.flush()

    # Ditto hadith ("مثله") inside the same chapter — lacks keyword "البداء" in its own matn!
    h2 = Hadith(
        public_id="alkafi-391",
        book_id=kafi.id,
        page_start_id=p_kafi.id,
        page_end_id=p_kafi.id,
        sequence_in_book=2,
        sequence_in_page=2,
        printed_number="2",
        volume_start=1,
        volume_end=1,
        page_start=146,
        page_end=146,
        section_title="باب البداء",
        full_text_raw="مثله",
        full_text_normalised=normalise_arabic_persian("مثله"),
        isnad_raw="علي بن إبراهيم عن أبيه عن ابن أبي عمير عن هشام بن سالم عن أبي عبد الله ع",
        isnad_normalised=normalise_arabic_persian("علي بن إبراهيم عن أبي عبد الله ع"),
        matn_raw="مثله",
        matn_normalised=normalise_arabic_persian("مثله"),
        source_url="https://lib.eshia.ir/11005/1/146",
        extraction_method="test",
    )
    db.add(h2)
    db.flush()

    db.add(
        HadithGrading(
            hadith_id=h1.id,
            source="mirat",
            grader_key="majlisi",
            author_name_en="Allamah Baqir al-Majlisi",
            grade_ar="مجهول",
            grade_en="Majhul",
            reference_en="Mir'at al-'Uqul 2/125",
        )
    )
    db.add(
        HadithTranslation(
            hadith_id=h1.id,
            language="en",
            translation_version="matn_en_v1",
            source_full_sha256="a" * 64,
            source_matn_sha256="b" * 64,
            matn_translation="God has not been worshipped with anything like bada'.",
            status="published",
        )
    )

    # Secondary re-quote in Wasa'il al-Shi'a (11025)
    db.add(
        StagedReport(
            source_book_id="11025",
            tier="collection",
            volume=15,
            start_page=200,
            end_page=200,
            report_number="20101",
            layer="primary_text",
            isnad_raw="محمد بن يعقوب عن محمد بن يحيى عن أبي عبد الله ع",
            matn_raw=matn1,
            matn_norm=normalise_arabic_persian(matn1),
            source_url="https://lib.eshia.ir/11025/15/200",
            parser_confidence=0.95,
            metadata_json={"chapter": "باب البداء في الدعاء"},
        )
    )

    # Late-only orphan report surviving ONLY in Mustadrak al-Wasa'il (11015)
    orphan_matn = "من لم يعرف البداء في القضاء والقدر لم يعرف عظمة الرب سبحانه في ملكوته"
    db.add(
        StagedReport(
            source_book_id="11015",
            tier="collection",
            volume=12,
            start_page=90,
            end_page=90,
            report_number="13555",
            layer="primary_text",
            isnad_raw="كتاب زيد النرسي عن أبي عبد الله ع",
            matn_raw=orphan_matn,
            matn_norm=normalise_arabic_persian(orphan_matn),
            source_url="https://lib.eshia.ir/11015/12/90",
            parser_confidence=0.9,
            metadata_json={"chapter": "باب البداء"},
        )
    )
    db.commit()
    rebuild_fts_indexes(
        db,
        tables=(FTS_HADITHS_TABLE, FTS_PAGES_TABLE, FTS_STAGED_REPORTS_TABLE),
    )

    res = query_topic_hadiths(
        db,
        queries=["البداء"],
        evaluate_primary_chains=False,
    )
    assert res["status"] == "ok"
    dedup = res["coverage_ledger"]["deduplication"]
    # 4 raw items (h1, h2 via chapter+ditto, Wasa'il re-quote, Mustadrak orphan)
    assert dedup["raw_matched_reports"] == 4
    # Wasa'il re-quote (and ditto h2) collapse into the early_primary group(s), Mustadrak stays late_compendium_orphan
    origins = dedup["groups_by_origin_class"]
    assert origins.get("early_primary", 0) >= 1
    assert origins.get("late_compendium_orphan", 0) == 1
    assert dedup["secondary_requotes_collapsed"] >= 1

    early_groups = [g for g in res["hadith_groups"] if g["origin_class"] == "early_primary"]
    assert any("الصادق" in g["attributed_speaker"] or "al-Ṣādiq" in g["attributed_speaker"] for g in early_groups)
    # Check gradings and English translation preserved on alkafi-390
    all_pws = [pw for g in early_groups for pw in g["primary_witnesses"]]
    pw_390 = next(pw for pw in all_pws if pw["uid"] == "alkafi-390")
    assert pw_390["gradings_labelled"][0]["grader_key"] == "majlisi"
    assert "bada'" in (pw_390["english_translation"] or "")

    # Check blind recall benchmark detects the ditto report miss when chapter heading is masked
    bench = measure_blind_chapter_recall(
        db,
        cases=[
            RecallBenchmarkCase(
                slug="test_bada",
                description="Synthetic Bada chapter with ditto report",
                source_book_id="11005",
                chapter_substring="باب البداء",
                text_queries=("البداء",),
            )
        ],
    )
    assert bench["status"] == "ok"
    c0 = bench["cases"][0]
    assert c0["ground_truth_count"] == 2
    assert c0["blind_text_only_found"] == 1
    assert "alkafi-391" in c0["blind_missed_uids"]
    assert c0["hybrid_with_chapters_found"] == 2
    assert c0["hybrid_recall_rate"] == 1.0
