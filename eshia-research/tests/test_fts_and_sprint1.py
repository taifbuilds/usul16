"""Tests for SQLite FTS5 search, Sprint 1 manifest ingestion guards, and MCP reference texts."""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from eshia_research.corpus import (
    HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS,
    NON_PUBLIC_STAGED_REFERENCE_SOURCE_BOOK_IDS,
    SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS,
    SPRINT1_KALAM_USUL_SOURCE_BOOK_IDS,
    SPRINT1_RIJAL_SPINE_SOURCE_BOOK_IDS,
    SPRINT2_AUDIT_SOURCE_BOOK_IDS,
    STAGED_AUDIT_SOURCE_BOOK_IDS,
    public_catalog_filters,
)
from eshia_research.corpus_ingest import (
    discover_host_units,
    load_manifest,
    select_manifest_records,
    stage_manifest_book,
)
from eshia_research.db import Base
from eshia_research.fts import (
    FTS_HADITHS_TABLE,
    FTS_PAGES_TABLE,
    build_fts_match_expression,
    fts_table_exists,
    rebuild_fts_indexes,
    search_hadiths_fts,
    search_pages_fts,
)
from eshia_research.mcp.server import (
    audit_claim_cluster,
    build_mcp_server,
    get_narrator_dossier,
    search_reference_texts,
)
from eshia_research.models import Book, Chain, ChainNode, Hadith, HadithCommentary, Page, Person
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.search import search_pages


@pytest.fixture()
def fts_db() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()

    kafi = Book(
        source_book_id="11005",
        title_original="الكافي",
        title_normalised=normalise_arabic_persian("الكافي"),
        source_url="https://lib.eshia.ir/11005/1/1",
    )
    najashi = Book(
        source_book_id="14028",
        title_original="رجال النجاشي",
        title_normalised=normalise_arabic_persian("رجال النجاشي"),
        source_url="https://lib.eshia.ir/14028",
        metadata_json={
            "usul16_manifest": {
                "eshia_id": "14028",
                "title_ar": "رجال النجاشي",
                "author_ah": "Najāshī 450",
                "role": "Bibliography and strata",
                "action": "CATALOGUE",
                "digital_warning": "uncorrected",
                "graph_partition": "bibliographic_only",
            }
        },
    )
    ghadairi = Book(
        source_book_id="27444",
        title_original="الرجال، الضعفاء",
        title_normalised=normalise_arabic_persian("الرجال، الضعفاء"),
        source_url="https://lib.eshia.ir/27444",
        metadata_json={
            "usul16_manifest": {
                "eshia_id": "27444",
                "title_ar": "الرجال، الضعفاء",
                "author_ah": "Attributed to Aḥmad b. al-Ḥusayn Ibn al-Ghaḍāʾirī, early 5th c.",
                "role": "Attributed excerpts",
                "action": "REFERENCE",
                "digital_warning": None,
                "graph_partition": "none",
            }
        },
    )
    fihrist = Book(
        source_book_id="14010",
        title_original="الفهرست",
        title_normalised=normalise_arabic_persian("الفهرست"),
        source_url="https://lib.eshia.ir/14010",
        metadata_json={
            "usul16_manifest": {
                "eshia_id": "14010",
                "title_ar": "الفهرست",
                "author_ah": "Ṭūsī 460",
                "role": "Bibliography and strata",
                "action": "CATALOGUE",
                "digital_warning": None,
                "graph_partition": "bibliographic_only",
            }
        },
    )
    db.add_all([kafi, najashi, ghadairi, fihrist])
    db.flush()

    p_kafi = Page(
        book_id=kafi.id,
        volume_number=1,
        page_number=2,
        text_raw="عن المفضل بن عمر عن أبي عبد الله عليه السلام في الصلاة",
        text_normalised=normalise_arabic_persian(
            "عن المفضل بن عمر عن أبي عبد الله عليه السلام في الصلاة"
        ),
        source_url="https://lib.eshia.ir/11005/1/2",
        checksum="k1",
    )
    p_najashi = Page(
        book_id=najashi.id,
        volume_number=1,
        page_number=416,
        text_raw=(
            "1112 - المفضل بن عمر الجعفي أبو عبد الله، قيل أبو محمد، فاسد المذهب، "
            "مضطرب الرواية، لا يعبأ به، وقيل إنه كان خطابيا، وقد ذكرت له مصنفات لا يعول عليها."
        ),
        text_normalised=normalise_arabic_persian(
            "1112 - المفضل بن عمر الجعفي أبو عبد الله، قيل أبو محمد، فاسد المذهب، "
            "مضطرب الرواية، لا يعبأ به، وقيل إنه كان خطابيا، وقد ذكرت له مصنفات لا يعول عليها."
        ),
        source_url="https://lib.eshia.ir/14028/1/416",
        checksum="n1",
    )
    p_ghadairi = Page(
        book_id=ghadairi.id,
        volume_number=1,
        page_number=87,
        text_raw="المفضل بن عمر الجعفي أبو عبد الله ضعيف متهافت مرتفع القول خطابي",
        text_normalised=normalise_arabic_persian(
            "المفضل بن عمر الجعفي أبو عبد الله ضعيف متهافت مرتفع القول خطابي"
        ),
        source_url="https://lib.eshia.ir/27444/1/87",
        checksum="g1",
    )
    p_fihrist = Page(
        book_id=fihrist.id,
        volume_number=1,
        page_number=221,
        text_raw=(
            "محمد بن الحسن الصفار له كتب منها بصائر الدرجات، أخبرنا بجميع كتبه "
            "عن ابن الوليد إلا كتاب بصائر الدرجات فإنه استثنى ذلك."
        ),
        text_normalised=normalise_arabic_persian(
            "محمد بن الحسن الصفار له كتب منها بصائر الدرجات، أخبرنا بجميع كتبه "
            "عن ابن الوليد إلا كتاب بصائر الدرجات فإنه استثنى ذلك."
        ),
        source_url="https://lib.eshia.ir/14010/1/221",
        checksum="f1",
    )
    db.add_all([p_kafi, p_najashi, p_ghadairi, p_fihrist])
    db.flush()

    h1 = Hadith(
        public_id="alkafi-1",
        book_id=kafi.id,
        page_start_id=p_kafi.id,
        page_end_id=p_kafi.id,
        sequence_in_book=1,
        sequence_in_page=1,
        volume_start=1,
        volume_end=1,
        page_start=2,
        page_end=2,
        full_text_raw="عن المفضل بن عمر عن أبي عبد الله عليه السلام قال: الغيبة الكبرى",
        full_text_normalised=normalise_arabic_persian(
            "عن المفضل بن عمر عن أبي عبد الله عليه السلام قال: الغيبة الكبرى"
        ),
        isnad_raw="عن المفضل بن عمر عن أبي عبد الله عليه السلام",
        isnad_normalised=normalise_arabic_persian("عن المفضل بن عمر عن أبي عبد الله عليه السلام"),
        matn_raw="قال: الغيبة الكبرى",
        matn_normalised=normalise_arabic_persian("قال: الغيبة الكبرى"),
        source_url="https://lib.eshia.ir/11005/1/2",
    )
    db.add(h1)
    db.flush()

    person_mufaddal = Person(
        canonical_name_ar="المفضل بن عمر الجعفي",
        canonical_name_norm=normalise_arabic_persian("المفضل بن عمر الجعفي"),
        kind="individual",
        origin="mujam_entry",
    )
    db.add(person_mufaddal)
    db.commit()

    rebuild_fts_indexes(db, commit=True)
    try:
        yield db
    finally:
        db.close()


def test_sprint1_books_are_excluded_from_public_catalog(fts_db: Session) -> None:
    for sid in NON_PUBLIC_STAGED_REFERENCE_SOURCE_BOOK_IDS:
        assert sid in HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS
    for sid in SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS:
        assert sid not in HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS

    public_books = list(fts_db.scalars(select(Book).where(*public_catalog_filters())))
    assert [b.source_book_id for b in public_books] == ["11005"]

    # Public search must not leak staged Sprint 1 reference books
    hits = search_pages(fts_db, "بصائر الدرجات")
    assert all(h.book.source_book_id not in NON_PUBLIC_STAGED_REFERENCE_SOURCE_BOOK_IDS for h in hits)
    assert len(hits) == 0


def test_fts5_indexes_and_accelerates_hadith_and_reference_search(fts_db: Session) -> None:
    assert fts_table_exists(fts_db, FTS_HADITHS_TABLE)
    assert fts_table_exists(fts_db, FTS_PAGES_TABLE)
    assert build_fts_match_expression("المفضّل بن عمر", phrase=True) == '"المفضل بن عمر"'

    h_ids = search_hadiths_fts(fts_db, "الغيبة الكبرى")
    assert len(h_ids) == 1

    # Cluster audit uses FTS5 retrieval path
    cluster = audit_claim_cluster(query="الغيبة الكبرى", db=fts_db)
    assert cluster["retrieval_mode"] == "arabic_hadith_fts5"
    assert cluster["summary"]["report_count"] == 1

    # Reference text search surfaces Fihrist exception cleanly
    ref = search_reference_texts("الصفار بصائر الدرجات", db=fts_db)
    assert ref["retrieval_mode"] == "pages_fts5"
    assert ref["count"] == 1
    hit = ref["results"][0]
    assert hit["eshia_id"] == "14010"
    assert "استثنى" in hit["verbatim_excerpt"]
    assert any("route_exception" in m for m in hit["distinct_signals"]["book_route_markers"])


def test_narrator_dossier_surfaces_distinct_primary_witnesses_and_warnings(fts_db: Session) -> None:
    dossier = get_narrator_dossier(name="المفضل بن عمر الجعفي", db=fts_db)
    assert dossier["status"] == "ok"
    witnesses = {w["eshia_id"]: w for w in dossier["primary_rijal_witnesses"]}
    assert {"14028", "27444"}.issubset(witnesses.keys())

    # 14028 must carry uncorrected digital warning & separate doctrinal/transmission markers
    w_naj = witnesses["14028"]
    assert w_naj["digital_warning"] == "uncorrected"
    assert w_naj["disputed_attribution"] is False
    assert any("khattabi" in m for m in w_naj["distinct_signals"]["doctrinal_sectarian_markers"])
    assert any("mudtarib" in m for m in w_naj["distinct_signals"]["transmission_evaluation_markers"])

    # 27444 must be flagged attributed_excerpt + disputed_attribution
    w_gha = witnesses["27444"]
    assert w_gha["attribution_status"] == "attributed_excerpt"
    assert w_gha["disputed_attribution"] is True


def test_manifest_selection_and_crawler_safety_guards() -> None:
    manifest = load_manifest()
    s1 = select_manifest_records(manifest, sprint=1)
    assert len(s1) == 13
    s1_expected = set(SPRINT1_RIJAL_SPINE_SOURCE_BOOK_IDS) | set(SPRINT1_KALAM_USUL_SOURCE_BOOK_IDS)
    assert {r["eshia_id"] for r in s1} == s1_expected
    assert all(r["chain_nodes_allowed_at_ingest"] is False for r in s1)

    s2 = select_manifest_records(manifest, sprint=2)
    assert len(s2) == 28
    s2_ids = {r["eshia_id"] for r in s2}
    assert s2_ids == set(SPRINT2_AUDIT_SOURCE_BOOK_IDS)
    assert all(r["chain_nodes_allowed_at_ingest"] is False for r in s2)
    # AB-only, HOLD, REDIRECT_ALIAS, and COLLATION_ONLY must never enter Sprint 2 queue
    for forbidden in ("86543", "10890", "12021", "14035", "86650", "27044", "12021"):
        assert forbidden not in s2_ids
    assert all(r["action"] != "HOLD" for r in s2)
    assert all(
        sid in HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS
        for sid in SPRINT2_AUDIT_SOURCE_BOOK_IDS
        if sid not in SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS
    )

    # Unit 0 discovery from select + hrefs
    sample_html = """
    <html><body>
      <select id="VolumeSelector">
        <option value="0">0</option>
        <option value="1">1</option>
        <option value="2">2</option>
      </select>
      <a href="/10241/0/2">start</a>
    </body></html>
    """
    units = discover_host_units(sample_html, "https://lib.eshia.ir/10241/0/2", "10241")
    assert sorted(units.keys()) == [0, 1, 2]


def test_search_reference_texts_supports_tier_sprint_action_filters_and_quarantine() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()

    ayyashi = Book(
        source_book_id="12013",
        title_original="تفسير العياشي",
        title_normalised=normalise_arabic_persian("تفسير العياشي"),
        source_url="https://lib.eshia.ir/12013",
        metadata_json={
            "usul16_manifest": {
                "eshia_id": "12013",
                "tier": "1C",
                "sprint": 2,
                "title_ar": "تفسير العياشي",
                "author_ah": "Muḥammad b. Masʿūd c. 320",
                "role": "QUARANTINE",
                "action": "QUARANTINE",
                "graph_partition": "none",
                "digital_warning": None,
                "trap": "Surviving abridgement strips chains.",
            }
        },
    )
    bayan = Book(
        source_book_id="12010",
        title_original="البيان في تفسير القرآن",
        title_normalised=normalise_arabic_persian("البيان في تفسير القرآن"),
        source_url="https://lib.eshia.ir/12010",
        metadata_json={
            "usul16_manifest": {
                "eshia_id": "12010",
                "tier": "1C",
                "sprint": 2,
                "title_ar": "البيان في تفسير القرآن",
                "author_ah": "Khūʾī 1413",
                "role": "Reference only",
                "action": "REFERENCE",
                "graph_partition": "none",
                "digital_warning": "uncorrected",
                "trap": "Digital text marked uncorrected.",
            }
        },
    )
    db.add_all([ayyashi, bayan])
    db.flush()
    db.add_all(
        [
            Page(
                book_id=ayyashi.id,
                volume_number=1,
                page_number=12,
                text_raw="عن أبي عبد الله في تفسير القرآن و التحريف",
                text_normalised=normalise_arabic_persian("عن أبي عبد الله في تفسير القرآن و التحريف"),
                source_url="https://lib.eshia.ir/12013/1/12",
                checksum="a1",
            ),
            Page(
                book_id=bayan.id,
                volume_number=1,
                page_number=197,
                text_raw="صيانة القرآن من التحريف وبطلان دعوى النقيصة",
                text_normalised=normalise_arabic_persian("صيانة القرآن من التحريف وبطلان دعوى النقيصة"),
                source_url="https://lib.eshia.ir/12010/1/197",
                checksum="b1",
            ),
        ]
    )
    db.commit()
    rebuild_fts_indexes(db, commit=True)

    # Filter by action=QUARANTINE -> only 12013
    q_only = search_reference_texts("التحريف", actions=["QUARANTINE"], db=db)
    assert q_only["count"] == 1
    hit = q_only["results"][0]
    assert hit["eshia_id"] == "12013"
    assert hit["action"] == "QUARANTINE"
    assert hit["graph_partition"] == "none"
    assert hit["attribution_status"] == "quarantined_text_only"
    assert "abridgement" in (hit["trap"] or "")

    # Filter by tier=1C, sprint=2, action=REFERENCE -> only 12010 with uncorrected warning
    ref_only = search_reference_texts(
        "التحريف", tiers=["1C"], sprints=[2], actions=["REFERENCE"], db=db
    )
    assert ref_only["count"] == 1
    hit2 = ref_only["results"][0]
    assert hit2["eshia_id"] == "12010"
    assert hit2["digital_warning"] == "uncorrected"
    assert hit2["tier"] == "1C"
    assert hit2["sprint"] == 2
    db.close()


@dataclass
class _FakeResponse:
    url: str
    status_code: int
    text: str


class _FakeClient:
    def __init__(self, responses: dict[str, _FakeResponse]) -> None:
        self._responses = responses

    def get(self, url: str) -> _FakeResponse:
        return self._responses[url]


def test_stage_manifest_book_rejects_silent_redirect_and_writes_zero_chain_nodes() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()

    rec = {
        "id": "eshia:86765",
        "eshia_id": "86765",
        "tier": "1A",
        "sprint": 1,
        "priority": "S1",
        "title_ar": "رسالة أبي غالب الزراري",
        "title_en": "Āl Aʿyan family and books",
        "author_ah": "Abū Ghālib 368",
        "catalogue_url": "https://lib.eshia.ir/86765",
        "observed_url": "https://lib.eshia.ir/86765/1/2",
        "host_units": 1,
        "role": "Bibliography and strata",
        "action": "CATALOGUE",
        "fetch_scope": "discover_and_stage",
        "graph_partition": "bibliographic_only",
        "chain_nodes_allowed_at_ingest": False,
        "digital_warning": None,
        "trap": "Host byline is unsafe.",
    }

    # Case 1: silent redirect to another book ID is rejected
    fake_redirect = _FakeClient(
        {
            "https://lib.eshia.ir/86765": _FakeResponse(
                url="https://lib.eshia.ir/99999/1/0", status_code=200, text="<html></html>"
            ),
            "https://lib.eshia.ir/86765/1/2": _FakeResponse(
                url="https://lib.eshia.ir/99999/1/2", status_code=200, text="<html></html>"
            ),
        }
    )
    rep_bad = stage_manifest_book(db, rec, fake_redirect)  # type: ignore[arg-type]
    assert rep_bad.redirect_rejections == 2
    assert rep_bad.pages_fetched == 0

    # Case 2: valid page with wrong HTML author byline trusts manifest metadata & writes 0 chain_nodes
    html_p2 = """
    <html><body>
      <h1 class="book_title_heading">عنوان خاطئ</h1>
      <h2 class="book_author_heading"><a href="/a/1">الغضائري، أبو عبد الله</a></h2>
      <select id="VolumeSelector"><option value="1">1</option></select>
      <td class="book-page-show"><p>رسالة أبي غالب الزراري في ذكر آل أعين</p></td>
      <a title="نمایش صفحه‌آخر" href="/86765/1/2">last</a>
    </body></html>
    """
    fake_ok = _FakeClient(
        {
            "https://lib.eshia.ir/86765": _FakeResponse(
                url="https://lib.eshia.ir/86765/1/2", status_code=200, text=html_p2
            ),
            "https://lib.eshia.ir/86765/1/2": _FakeResponse(
                url="https://lib.eshia.ir/86765/1/2", status_code=200, text=html_p2
            ),
        }
    )
    rep_ok = stage_manifest_book(db, rec, fake_ok)  # type: ignore[arg-type]
    assert rep_ok.pages_fetched == 1
    assert rep_ok.redirect_rejections == 0

    book = db.scalar(select(Book).where(Book.source_book_id == "86765"))
    assert book is not None
    assert book.title_original == "رسالة أبي غالب الزراري"
    assert book.metadata_json["usul16_manifest"]["author_ah"] == "Abū Ghālib 368"
    assert len(book.authors) == 0  # unsafe HTML byline ignored!
    assert db.scalar(select(func.count(ChainNode.id))) == 0
    assert db.scalar(select(func.count(Chain.id))) == 0
    assert db.scalar(select(func.count(Hadith.id))) == 0
    db.close()


def test_mcp_server_exposes_search_reference_texts_tool() -> None:
    import asyncio

    server = build_mcp_server()
    names = {t.name for t in asyncio.run(server.list_tools())}
    assert "search_reference_texts" in names
