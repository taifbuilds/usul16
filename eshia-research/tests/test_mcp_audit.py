"""Tests for the read-only MCP scholarly audit engine."""

from __future__ import annotations

from pathlib import Path
import sqlite3

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from eshia_research.db import Base
from eshia_research.mcp.server import (
    audit_claim_cluster,
    build_mcp_server,
    get_book_metadata,
    get_hadith_dossier,
    get_narrator_dossier,
    get_page,
    make_readonly_engine,
)
from eshia_research.models import (
    Author,
    Book,
    BookAuthor,
    Chain,
    ChainNode,
    Hadith,
    HadithCommentary,
    HadithGrading,
    HadithSplitReview,
    MashyakhaExpansion,
    MashyakhaPath,
    MentionResolution,
    Page,
    Person,
    PersonEntryLink,
    PersonGeneration,
    PersonRelation,
    PersonSurfaceForm,
    RijalEntry,
    RijalOccurrence,
    RijalStatement,
)
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.rijal.effective_resolution import ADMIN_REVIEWER
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION


@pytest.fixture()
def audit_db() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()

    # Books: Al-Kafi, Tahdhib, Mir'at, Mu'jam, External Najashi
    kafi = Book(
        source_book_id="11005",
        title_original="الكافي",
        title_normalised=normalise_arabic_persian("الكافي"),
        source_url="https://lib.eshia.ir/11005/1/1",
    )
    tahdhib = Book(
        source_book_id="10083",
        title_original="تهذيب الأحكام",
        title_normalised=normalise_arabic_persian("تهذيب الأحكام"),
        source_url="https://lib.eshia.ir/10083/1/1",
    )
    mirat = Book(
        source_book_id="71429",
        title_original="مرآة العقول",
        title_normalised=normalise_arabic_persian("مرآة العقول"),
        source_url="https://lib.eshia.ir/71429/1/1",
    )
    mujam = Book(
        source_book_id="14036",
        title_original="معجم رجال الحديث",
        title_normalised=normalise_arabic_persian("معجم رجال الحديث"),
        source_url="https://lib.eshia.ir/14036/1/1",
    )
    ext_najashi = Book(
        source_book_id="ext-rijal-najashi",
        title_original="رجال النجاشي",
        title_normalised=normalise_arabic_persian("رجال النجاشي"),
        source_url="urn:usul16:external-rijal:najashi",
    )
    kulayni = Author(
        name_original="محمد بن يعقوب الكليني",
        name_normalised=normalise_arabic_persian("محمد بن يعقوب الكليني"),
    )
    db.add_all([kafi, tahdhib, mirat, mujam, ext_najashi, kulayni])
    db.flush()
    db.add(BookAuthor(book_id=kafi.id, author_id=kulayni.id, position=0))

    # Persons:
    # - p_madar_a & p_madar_b united by same_person_as (should collapse to one madar!)
    # - p_student_1, p_student_2 narrating from madar
    # - p_imam (masum)
    # - p_homonym_1, p_homonym_2 sharing a bare surface form
    p_madar_a = Person(
        canonical_name_ar="زرارة بن أعين",
        canonical_name_norm=normalise_arabic_persian("زرارة بن أعين"),
        kunya="أبو الحسن",
        kind="individual",
        origin="mujam_entry",
    )
    p_madar_b = Person(
        canonical_name_ar="زرارة بن أعين الشيباني",
        canonical_name_norm=normalise_arabic_persian("زرارة بن أعين الشيباني"),
        kind="individual",
        origin="mujam_entry",
    )
    p_student_1 = Person(
        canonical_name_ar="جميل بن دراج",
        canonical_name_norm=normalise_arabic_persian("جميل بن دراج"),
        kind="individual",
        origin="mujam_entry",
    )
    p_student_2 = Person(
        canonical_name_ar="حماد بن عثمان",
        canonical_name_norm=normalise_arabic_persian("حماد بن عثمان"),
        kind="individual",
        origin="mujam_entry",
    )
    p_imam = Person(
        canonical_name_ar="أبو عبد الله عليه السلام",
        canonical_name_norm=normalise_arabic_persian("أبو عبد الله عليه السلام"),
        kind="masum",
        origin="fixed_masum",
    )
    p_homonym_1 = Person(
        canonical_name_ar="أحمد بن محمد بن عيسى",
        canonical_name_norm=normalise_arabic_persian("أحمد بن محمد بن عيسى"),
        kind="individual",
        origin="mujam_entry",
    )
    p_homonym_2 = Person(
        canonical_name_ar="أحمد بن محمد بن خالد البرقي",
        canonical_name_norm=normalise_arabic_persian("أحمد بن محمد بن خالد البرقي"),
        kind="individual",
        origin="mujam_entry",
    )
    db.add_all(
        [p_madar_a, p_madar_b, p_student_1, p_student_2, p_imam, p_homonym_1, p_homonym_2]
    )
    db.flush()

    # Same-person union between p_madar_a and p_madar_b
    db.add(
        PersonRelation(
            person_id=p_madar_a.id,
            related_person_id=p_madar_b.id,
            relation_kind="same_person_as",
            related_name_norm=p_madar_b.canonical_name_norm,
            source_note="Mu'jam explicit equivalence",
            confidence=95,
        )
    )

    # Tabaqat
    db.add_all(
        [
            PersonGeneration(
                person_id=p_madar_a.id,
                gen_lo=4,
                gen_hi=5,
                gen_point=4,
                method="ashab_anchor",
                evidence_summary="Companion of al-Baqir and al-Sadiq",
                resolver_version=PERSON_RESOLVER_VERSION,
            ),
            PersonGeneration(
                person_id=p_imam.id,
                gen_lo=4,
                gen_hi=4,
                gen_point=4,
                method="imam_fixed",
                evidence_summary="Imam al-Sadiq fixed layer",
                resolver_version=PERSON_RESOLVER_VERSION,
            ),
        ]
    )

    # Shared ambiguous surface form for homonyms
    bare_ahmad = normalise_arabic_persian("أحمد بن محمد")
    db.add_all(
        [
            PersonSurfaceForm(
                person_id=p_homonym_1.id,
                form_raw="أحمد بن محمد",
                form_norm=bare_ahmad,
                derivation="nasab_truncation",
                shared_count=2,
            ),
            PersonSurfaceForm(
                person_id=p_homonym_2.id,
                form_raw="أحمد بن محمد",
                form_norm=bare_ahmad,
                derivation="nasab_truncation",
                shared_count=2,
            ),
            PersonSurfaceForm(
                person_id=p_madar_a.id,
                form_raw="زرارة",
                form_norm=normalise_arabic_persian("زرارة"),
                derivation="first_name",
                shared_count=1,
            ),
        ]
    )

    # Mu'jam entry + conflicting rijal statements + external Najashi witness
    mujam_entry = RijalEntry(
        book_id=mujam.id,
        entry_kind="mujam_numbered_entry",
        entry_number=4710,
        title_raw="زرارة بن أعين",
        title_normalised=normalise_arabic_persian("زرارة بن أعين"),
        canonical_name_raw="زرارة بن أعين",
        canonical_name_normalised=normalise_arabic_persian("زرارة بن أعين"),
        volume_start=8,
        page_start=225,
        text_raw="زرارة بن أعين الشيباني: قال النجاشي ثقة جليل، وروى الكشي روايات في ذمه.",
        text_normalised=normalise_arabic_persian(
            "زرارة بن أعين الشيباني: قال النجاشي ثقة جليل، وروى الكشي روايات في ذمه."
        ),
        source_url="https://lib.eshia.ir/14036/8/225",
    )
    ext_entry = RijalEntry(
        book_id=ext_najashi.id,
        entry_kind="external_rijal_index_entry",
        entry_number=463,
        title_raw="زرارة بن أعين الشيباني",
        title_normalised=normalise_arabic_persian("زرارة بن أعين الشيباني"),
        canonical_name_raw="زرارة بن أعين الشيباني",
        canonical_name_normalised=normalise_arabic_persian("زرارة بن أعين الشيباني"),
        volume_start=1,
        page_start=175,
        text_raw="رجال النجاشي #463: زرارة بن أعين الشيباني",
        text_normalised=normalise_arabic_persian("رجال النجاشي #463: زرارة بن أعين الشيباني"),
        source_url=None,
    )
    db.add_all([mujam_entry, ext_entry])
    db.flush()
    p_madar_a.primary_entry_id = mujam_entry.id
    db.add_all(
        [
            PersonEntryLink(
                person_id=p_madar_a.id,
                entry_id=mujam_entry.id,
                link_type="is_subject",
                confidence=100,
            ),
            PersonEntryLink(
                person_id=p_madar_a.id,
                entry_id=ext_entry.id,
                link_type="external_exact_subject",
                evidence_quote="Matched Najashi #463",
                confidence=95,
            ),
            RijalStatement(
                entry_id=mujam_entry.id,
                source_name="najashi",
                statement_type="quoted_statement",
                quote_raw="شيخ أصحابنا في زمانه ومتقدمهم، وكان قارئا فقيها متكلما شاعرا أديبا... ثقة",
                quote_normalised=normalise_arabic_persian("ثقة"),
                confidence=95,
            ),
            RijalStatement(
                entry_id=mujam_entry.id,
                source_name="kashshi",
                statement_type="quoted_statement",
                quote_raw="روى الكشي أخبارا متعارضة في مدحه وذمه",
                quote_normalised=normalise_arabic_persian("روى الكشي أخبارا متعارضة"),
                confidence=90,
            ),
            RijalOccurrence(
                entry_id=mujam_entry.id,
                direction="narrated_to",
                related_name_raw="جميل بن دراج",
                related_name_normalised=normalise_arabic_persian("جميل بن دراج"),
                evidence_text_raw="روى عنه جميل بن دراج",
                confidence=90,
            ),
        ]
    )

    # Two hadiths sharing the same historical madar (via p_madar_a and p_madar_b!)
    h1 = Hadith(
        public_id="alkafi-101",
        book_id=kafi.id,
        sequence_in_book=101,
        sequence_in_page=1,
        printed_number="1",
        volume_start=1,
        volume_end=1,
        page_start=50,
        page_end=50,
        section_title="باب الغيبة",
        full_text_raw="جميل بن دراج، عن زرارة بن أعين، عن أبي عبد الله عليه السلام قال: لصاحب هذا الأمر غيبتان.",
        full_text_normalised=normalise_arabic_persian(
            "جميل بن دراج، عن زرارة بن أعين، عن أبي عبد الله عليه السلام قال: لصاحب هذا الأمر غيبتان."
        ),
        isnad_raw="جميل بن دراج، عن زرارة بن أعين، عن أبي عبد الله عليه السلام",
        isnad_normalised=normalise_arabic_persian(
            "جميل بن دراج، عن زرارة بن أعين، عن أبي عبد الله عليه السلام"
        ),
        matn_raw="قال: لصاحب هذا الأمر غيبتان.",
        matn_normalised=normalise_arabic_persian("قال: لصاحب هذا الأمر غيبتان."),
        source_url="https://lib.eshia.ir/11005/1/50",
    )
    h2 = Hadith(
        public_id="tahdhib-202",
        book_id=tahdhib.id,
        sequence_in_book=202,
        sequence_in_page=1,
        printed_number="2",
        volume_start=2,
        volume_end=2,
        page_start=80,
        page_end=80,
        section_title="باب الغيبة",
        full_text_raw="حماد بن عثمان، عن زرارة الشيباني، عن أبي عبد الله عليه السلام قال: لصاحب هذا الأمر غيبتان.",
        full_text_normalised=normalise_arabic_persian(
            "حماد بن عثمان، عن زرارة الشيباني، عن أبي عبد الله عليه السلام قال: لصاحب هذا الأمر غيبتان."
        ),
        isnad_raw="حماد بن عثمان، عن زرارة الشيباني، عن أبي عبد الله عليه السلام",
        isnad_normalised=normalise_arabic_persian(
            "حماد بن عثمان، عن زرارة الشيباني، عن أبي عبد الله عليه السلام"
        ),
        matn_raw="قال: لصاحب هذا الأمر غيبتان.",
        matn_normalised=normalise_arabic_persian("قال: لصاحب هذا الأمر غيبتان."),
        source_url="https://lib.eshia.ir/10083/2/80",
    )
    db.add_all([h1, h2])
    db.flush()

    # Chains & nodes
    c1 = Chain(hadith_id=h1.id, chain_number=1, raw_isnad=h1.isnad_raw or "", node_count=3)
    c2 = Chain(hadith_id=h2.id, chain_number=1, raw_isnad=h2.isnad_raw or "", node_count=3)
    db.add_all([c1, c2])
    db.flush()

    n1_0 = ChainNode(
        chain_id=c1.id, position=0, raw_token="جميل بن دراج",
        token_normalised=normalise_arabic_persian("جميل بن دراج"), node_type="named_narrator"
    )
    n1_1 = ChainNode(
        chain_id=c1.id, position=1, raw_token="زرارة بن أعين",
        token_normalised=normalise_arabic_persian("زرارة بن أعين"), node_type="named_narrator"
    )
    n1_2 = ChainNode(
        chain_id=c1.id, position=2, raw_token="أبي عبد الله عليه السلام",
        token_normalised=normalise_arabic_persian("أبي عبد الله عليه السلام"), node_type="imam"
    )
    n2_0 = ChainNode(
        chain_id=c2.id, position=0, raw_token="حماد بن عثمان",
        token_normalised=normalise_arabic_persian("حماد بن عثمان"), node_type="named_narrator"
    )
    n2_1 = ChainNode(
        chain_id=c2.id, position=1, raw_token="زرارة الشيباني",
        token_normalised=normalise_arabic_persian("زرارة الشيباني"), node_type="named_narrator"
    )
    n2_2 = ChainNode(
        chain_id=c2.id, position=2, raw_token="أبي عبد الله عليه السلام",
        token_normalised=normalise_arabic_persian("أبي عبد الله عليه السلام"), node_type="imam"
    )
    db.add_all([n1_0, n1_1, n1_2, n2_0, n2_1, n2_2])
    db.flush()

    db.add_all(
        [
            MentionResolution(
                chain_node_id=n1_0.id, person_id=p_student_1.id, rank=1, status="resolved",
                method="unique_surface", evidence_summary="Exact Mu'jam match",
                resolver_version=PERSON_RESOLVER_VERSION,
            ),
            MentionResolution(
                chain_node_id=n1_1.id, person_id=p_madar_a.id, rank=1, status="resolved",
                method="unique_surface", evidence_summary="Exact Mu'jam match",
                resolver_version=PERSON_RESOLVER_VERSION,
            ),
            MentionResolution(
                chain_node_id=n1_2.id, person_id=p_imam.id, rank=1, status="resolved",
                method="imam_kunya_prior", evidence_summary="Imam al-Sadiq kunya prior",
                resolver_version=PERSON_RESOLVER_VERSION,
            ),
            MentionResolution(
                chain_node_id=n2_0.id, person_id=p_student_2.id, rank=1, status="resolved",
                method="unique_surface", evidence_summary="Exact Mu'jam match",
                resolver_version=PERSON_RESOLVER_VERSION,
            ),
            # Note: n2_1 points to p_madar_b (which is same_person_as p_madar_a!)
            MentionResolution(
                chain_node_id=n2_1.id, person_id=p_madar_b.id, rank=1, status="resolved",
                method="unique_surface", evidence_summary="Same person cluster member",
                resolver_version=PERSON_RESOLVER_VERSION,
            ),
            MentionResolution(
                chain_node_id=n2_2.id, person_id=p_imam.id, rank=1, status="resolved",
                method="imam_kunya_prior", evidence_summary="Imam al-Sadiq kunya prior",
                resolver_version=PERSON_RESOLVER_VERSION,
            ),
        ]
    )

    # Mashyakha proposal attached to Tahdhib chain c2
    mpath = MashyakhaPath(
        source_book_id="11002",
        source_key="tusi-istibsar-mashyakha-v1",
        source_chapter=12,
        source_url="https://lib.eshia.ir/11002/4/310",
        target_raw="حماد بن عثمان",
        target_normalised=normalise_arabic_persian("حماد بن عثمان"),
        target_forms_json=[normalise_arabic_persian("حماد بن عثمان")],
        source_text_ar="وما ذكرته عن حماد بن عثمان فقد أخبرني به الشيخ المفيد...",
        source_sha256="abc123",
        parsed_path_json=["الشيخ المفيد", "أحمد بن محمد بن الحسن", "حماد بن عثمان"],
        review_status="parsed",
    )
    db.add(mpath)
    db.flush()
    db.add(
        MashyakhaExpansion(
            chain_id=c2.id,
            mashyakha_path_id=mpath.id,
            match_method="exact_first_narrator",
            match_evidence_json={"opening_token": "حماد بن عثمان"},
            review_status="proposed",
        )
    )

    # Grading + aligned Mir'at commentary on h1
    db.add(
        HadithGrading(
            hadith_id=h1.id,
            source="thaqalayn-api",
            grader_key="majlisi",
            author_name_en="Allamah al-Majlisi",
            grade_ar="صحيح",
            grade_en="Sahih",
            reference_en="Mir'at al-'Uqul 4/50",
            display_order=0,
        )
    )
    db.add(
        HadithCommentary(
            commentary_book_id=mirat.id,
            hadith_id=h1.id,
            source_key="mirat-al-uqul",
            source_sequence=1,
            source_label="الحديث الأول",
            section_title="باب الغيبة",
            report_raw="جميل بن دراج عن زرارة...",
            commentary_raw="الحديث الأول: صحيح، وبيان الغيبتين...",
            commentary_normalised=normalise_arabic_persian("الحديث الأول: صحيح"),
            volume_start=4,
            volume_end=4,
            page_start=50,
            page_end=50,
            source_url="https://lib.eshia.ir/71429/4/50",
            match_status="matched",
            match_method="section_number_and_text",
            match_score=0.99,
        )
    )
    db.commit()
    try:
        yield db
    finally:
        db.close()


def test_get_hadith_dossier_returns_full_evidence_and_mashyakha(audit_db: Session) -> None:
    kafi_dossier = get_hadith_dossier("alkafi-101", db=audit_db)
    assert kafi_dossier is not None
    assert kafi_dossier["hadith"]["public_id"] == "alkafi-101"
    assert kafi_dossier["hadith"]["source_book_id"] == "11005"
    assert kafi_dossier["gradings"][0]["grade_ar"] == "صحيح"
    assert len(kafi_dossier["commentaries"]) == 1
    assert kafi_dossier["commentaries"][0]["source_key"] == "mirat-al-uqul"
    assert kafi_dossier["commentaries"][0]["evidence_basis"] == "text"
    assert len(kafi_dossier["chains"]) == 1
    assert kafi_dossier["chains"][0]["nodes"][1]["effective_resolution"]["confident"] is True
    assert kafi_dossier["chains"][0]["nodes"][1]["ranked_resolutions"][0]["dalil"] == "Exact Mu'jam match"

    # Tahdhib hadith surfaces its Mashyakha proposal without rewriting literal nodes
    tahdhib_dossier = get_hadith_dossier("tahdhib-202", db=audit_db)
    assert tahdhib_dossier is not None
    chain = tahdhib_dossier["chains"][0]
    assert chain["mashyakha_summary"]["total"] == 1
    assert chain["mashyakha_summary"]["proposed_or_approved"] == 1
    assert chain["mashyakha_proposals"][0]["review_status"] == "proposed"
    assert chain["mashyakha_proposals"][0]["path"]["parsed_path_json"][0] == "الشيخ المفيد"


def test_get_narrator_dossier_merges_cluster_and_refuses_homonym_conflation(audit_db: Session) -> None:
    # Exact individual lookup merges same_person_as cluster + Mu'jam + external statements
    dossier = get_narrator_dossier(name="زرارة بن أعين", db=audit_db)
    assert dossier["status"] == "ok"
    assert len(dossier["same_person_cluster"]["members"]) == 2
    assert len(dossier["tabaqat"]) == 1
    assert dossier["tabaqat"][0]["anchor_derived"] is True
    sources = {row["source_name"] for row in dossier["statements_side_by_side"]}
    assert {"najashi", "kashshi", "ext-rijal-najashi"}.issubset(sources)
    assert dossier["mujam_occurrences"]["total"] == 1
    # Should reflect appearances across BOTH al-Kafi (p_madar_a) and Tahdhib (p_madar_b)!
    books = {row["source_book_id"]: row["confident_hadiths"] for row in dossier["corpus_appearances"]}
    assert books == {"11005": 1, "10083": 1}

    # Ambiguous bare name refuses to conflate homonyms
    amb = get_narrator_dossier(name="أحمد بن محمد", db=audit_db)
    assert amb["status"] == "ambiguous_name"
    assert len(amb["matches"]) == 2


def test_audit_claim_cluster_collapses_same_person_madar(audit_db: Session) -> None:
    report = audit_claim_cluster(query="غيبتان", db=audit_db)
    assert report["status"] == "ok"
    assert report["summary"]["report_count"] == 2
    # Both reports share Zurara via p_madar_a == p_madar_b, so they collapse into 1 component!
    assert report["summary"]["distinct_route_components"] == 1
    assert len(report["common_links"]) == 1
    cl = report["common_links"][0]
    assert cl["canonical_name_ar"] == "زرارة بن أعين"
    assert cl["distinct_hadith_count"] == 2
    assert cl["distinct_book_count"] == 2
    assert cl["downstream_student_fanout"] == 2
    assert cl["fraction_of_chained_reports"] == 1.0
    assert any("Single-madar concentration" in c for c in report["caveats"])


def test_readonly_engine_rejects_writes_and_missing_files(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.db"
    with pytest.raises(FileNotFoundError):
        make_readonly_engine(missing)
    assert not missing.exists()

    db_file = tmp_path / "sample.db"
    con = sqlite3.connect(db_file)
    con.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, val TEXT)")
    con.execute("INSERT INTO items (val) VALUES ('ok')")
    con.commit()
    con.close()

    engine = make_readonly_engine(db_file)
    try:
        with engine.connect() as conn:
            assert conn.execute(text("SELECT val FROM items")).scalar() == "ok"
            with pytest.raises(Exception):
                conn.execute(text("INSERT INTO items (val) VALUES ('mutate')"))
    finally:
        engine.dispose()


def test_mcp_server_registers_expected_audit_tools() -> None:
    server = build_mcp_server()
    assert server is not None
    # Verify tools are registered via public/list_tools interface
    import asyncio

    tools = asyncio.run(server.list_tools())
    names = {t.name for t in tools}
    assert {
        "get_hadith_dossier",
        "get_narrator_dossier",
        "audit_claim_cluster",
        "search_reference_texts",
        "search_library",
        "get_page",
        "get_book_metadata",
    }.issubset(names)


def test_get_page_and_book_metadata_accept_eshia_id_and_return_manifest_caveats(
    audit_db: Session,
) -> None:
    staged = Book(
        source_book_id="86022",
        title_original="الأصول الستة عشر",
        title_normalised=normalise_arabic_persian("الأصول الستة عشر"),
        source_url="https://lib.eshia.ir/86022",
        metadata_json={
            "usul16_manifest": {
                "eshia_id": "86022",
                "tier": "1B",
                "sprint": 2,
                "title_ar": "الأصول الستة عشر",
                "author_ah": "Multiple attributed authors",
                "role": "Mixed reports",
                "action": "STAGE_ONLY",
                "graph_partition": "reports",
                "digital_warning": None,
                "trap": "See apparatus p. 109.",
            }
        },
    )
    audit_db.add(staged)
    audit_db.flush()
    audit_db.add(
        Page(
            book_id=staged.id,
            volume_number=1,
            page_number=109,
            text_raw="نص الأصل ص 109",
            text_normalised=normalise_arabic_persian("نص الأصل ص 109"),
            source_url="https://lib.eshia.ir/86022/1/109",
            checksum="u109",
        )
    )
    audit_db.commit()

    # Works via internal book_id, numeric eshia_id passed as book_id, AND explicit source_book_id
    p1 = get_page(book_id=staged.id, volume=1, page=109, db=audit_db)
    p2 = get_page(book_id=86022, volume=1, page=109, db=audit_db)
    p3 = get_page(source_book_id="86022", volume=1, page=109, db=audit_db)
    assert p1 is not None and p2 is not None and p3 is not None
    assert p1["eshia_id"] == "86022"
    assert p2["text"] == "نص الأصل ص 109"
    assert p3["provenance"]["action"] == "STAGE_ONLY"
    assert "p. 109" in (p3["provenance"]["trap"] or "")

    m1 = get_book_metadata(book_id=86022, db=audit_db)
    m2 = get_book_metadata(source_book_id="86022", db=audit_db)
    assert m1 is not None and m2 is not None
    assert m1["source_book_id"] == "86022"
    assert m2["manifest"]["tier"] == "1B"


def test_narrator_dossier_respects_zero_occurrences_and_compact_default(
    audit_db: Session,
) -> None:
    d_zero = get_narrator_dossier(
        name="زرارة بن أعين", include_occurrences_limit=0, db=audit_db
    )
    assert d_zero["status"] == "ok"
    assert d_zero["mujam_occurrences"]["total"] == 1
    assert d_zero["mujam_occurrences"]["returned"] == 0
    assert d_zero["mujam_occurrences"]["items"] == []
    assert d_zero["external_rijal_witnesses"]["resolved_total"] == 1

