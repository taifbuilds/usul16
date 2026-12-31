"""The API answers alike for both report stores and for every person, not only narrators."""

from collections.abc import Iterator
from contextlib import nullcontext

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from eshia_research.api.main import app
from eshia_research.api.routes_books import _clean_matn
from eshia_research.db import Base, get_db
from eshia_research.mcp import server, tools
from eshia_research.mcp.corpus_tools import report_links
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    Hadith,
    MentionResolution,
    Narrator,
    Person,
    PersonRelation,
    PersonResolutionDecision,
    PersonSurfaceForm,
    ReportContextAssertion,
    ReportLineageLink,
    ReportRegistry,
    RijalEntry,
    StagedChain,
    StagedChainNode,
    StagedReport,
)
from eshia_research.rijal.effective_resolution import ADMIN_REVIEWER
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION

KAFI, BIHAR, EARLY, WASAIL = 1, 2, 3, 4
V6_TABLES = (ReportContextAssertion, ReportLineageLink, ReportRegistry)


def _hadith(id: int, book_id: int, public_id: str, sequence: int, matn: str, **more) -> Hadith:
    return Hadith(
        id=id, book_id=book_id, public_id=public_id, sequence_in_book=sequence, sequence_in_page=1,
        volume_start=1, volume_end=1, page_start=11, page_end=11, full_text_raw=matn,
        full_text_normalised=matn, matn_raw=matn, matn_normalised=matn, source_url="u",
        extraction_method="test", extraction_confidence=90, review_status="pending", **more,
    )


def _staged(id: int, source_book_id: str, tier: str, volume: int, page: int, matn: str, **more) -> StagedReport:
    return StagedReport(
        id=id, source_book_id=source_book_id, tier=tier, volume=volume, start_page=page,
        end_page=page, matn_raw=matn, matn_norm=matn, source_url="u",
        **({"layer": "primary_text", "parser_confidence": 0.9} | more),
    )


def _node(id: int, chain_id: int, position: int, token: str, **more) -> ChainNode:
    return ChainNode(
        id=id, chain_id=chain_id, position=position, raw_token=token, token_normalised=token,
        node_type="named_narrator", review_status="pending", **more,
    )


def _staged_node(id: int, chain_id: int, position: int, token: str, status: str, **more) -> StagedChainNode:
    return StagedChainNode(
        id=id, staged_chain_id=chain_id, position=position, surface_form=token, surface_norm=token,
        is_gap=status == "gap", resolution_status=status, **more,
    )


def _resolved(id: int, node_id: int, person_id: int) -> MentionResolution:
    return MentionResolution(
        id=id, chain_node_id=node_id, person_id=person_id, status="resolved", rank=1,
        resolver_version=PERSON_RESOLVER_VERSION, evidence_summary="x",
    )


@pytest.fixture()
def db() -> Iterator[Session]:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    for id, source_book_id in ((KAFI, "11005"), (BIHAR, "71860"), (EARLY, "27045"), (WASAIL, "11025"), (5, "14036"), (6, "99999")):
        session.add(Book(id=id, source_book_id=source_book_id, title_original=f"كتاب {source_book_id}", title_normalised="x", source_url="u"))
    session.flush()

    # 10: a Mu'jam man, 11: his duplicate row, 12: an Imam, 13: a Namazi-only man.
    session.add(Narrator(id=1234, canonical_name_ar="زرارة بن أعين", canonical_name_norm="زرارة"))
    session.add(RijalEntry(id=7, book_id=5, narrator_id=1234, entry_kind="narrator", title_raw="زرارة", title_normalised="زرارة", canonical_name_raw="زرارة", canonical_name_normalised="زرارة", text_raw="ثقة", text_normalised="ثقة", review_status="pending"))
    session.flush()
    for id, name, kind, origin, entry in (
        (10, "زرارة بن أعين", "individual", "mujam_entry", 7),
        (11, "زرارة", "individual", "external_rijal", None),
        (12, "جعفر بن محمد الصادق", "masum", "fixed_masum", None),
        (13, "رجل نمازي", "individual", "namazi_entry", None),
        (14, "أبو بصير", "bare_form_proxy", "mujam_entry", None),
    ):
        session.add(Person(id=id, canonical_name_ar=name, canonical_name_norm=name, kind=kind, origin=origin, primary_entry_id=entry))
    session.flush()
    session.add(PersonRelation(person_id=10, related_person_id=11, relation_kind="same_person_as", related_name_norm="زرارة"))
    session.add(PersonSurfaceForm(person_id=13, form_raw="النمازي", form_norm="النمازي", derivation="kunya", shared_count=3))

    session.add_all([
        _hadith(1, KAFI, "alkafi-1", 1, "طلب العلم [1] ، فريضة [على كل] مسلم [2]"),
        _hadith(2, KAFI, "alkafi-2", 2, "نص ثان"),
        _hadith(3, BIHAR, "bihar-1", 1, "طلب العلم فريضة", isnad_raw="كا :"),
        _staged(101, "27045", "1B", 1, 5, "طلب العلم فريضة", isnad_raw="زرارة عن الصادق", report_number="4", metadata_json={"chapter": "باب العلم"}),
        _staged(102, "27045", "1B", 1, 6, "نص المتن", metadata_json={"chapter": "باب العلم"}),
        _staged(103, "27045", "1B", 2, 1, "بلا عنوان"),
        _staged(104, "27045", "1B", 2, 2, "حاشية المحقق", layer="editorial_supplement"),
        _staged(201, "11025", "collection", 1, 9, "طلب العلم فريضة", isnad_raw="زرارة"),
    ])
    session.flush()
    session.add_all([
        Chain(id=1, hadith_id=1, chain_number=1, raw_isnad="i", parser_version="t", node_count=2, review_status="pending"),
        Chain(id=3, hadith_id=3, chain_number=1, raw_isnad="i", parser_version="t", node_count=1, review_status="pending"),
        StagedChain(id=1, staged_report_id=101, chain_index=0, isnad_raw="i"),
        StagedChain(id=2, staged_report_id=201, chain_index=0, isnad_raw="i"),
    ])
    session.flush()
    session.add_all([
        _node(1, 1, 0, "زرارة"), _node(2, 1, 1, "أبي عبد الله"),
        _node(3, 3, 0, "زرارة", canonical_narrator_id=1234),
        _staged_node(1, 1, 0, "زراره", "resolved", resolved_person_id=10, resolution_rule="unique_cluster_match"),
        _staged_node(2, 1, 1, "ابیه", "gap", gap_kind="pronoun_unresolved"),
        _staged_node(3, 1, 2, "ابو بصیر", "ambiguous", candidate_person_ids_json=[13, 14], resolution_rule="ambiguous_homonym"),
        _staged_node(4, 1, 3, "الصادق", "resolved", resolved_person_id=12, resolution_rule="explicit_masum"),
        _staged_node(5, 2, 0, "زراره", "resolved", resolved_person_id=10),
    ])
    session.flush()
    session.add_all([_resolved(1, 1, 11), _resolved(2, 2, 12)])

    def link(src, dst, kind, score, src_book, dst_book, **more):
        return ReportLineageLink(src_uid=src, dst_uid=dst, kind=kind, score=score, containment=0.9, match_method="t", src_book_id=src_book, dst_book_id=dst_book, **more)

    session.add_all([
        link("bihar-1", "alkafi-1", "quotes_source", 980, BIHAR, KAFI, evidence_json={"cited_siglum": "كا"}),
        link("staged-201", "alkafi-1", "quotes_source", 990, WASAIL, KAFI),
        link("alkafi-1", "staged-101", "parallel_primary", 900, KAFI, EARLY),
        link("alkafi-1", "alkafi-2", "internal_repeat", 800, KAFI, KAFI),
        link("staged-104", "alkafi-1", "quotes_source", 999, EARLY, KAFI),
        ReportContextAssertion(report_uid="staged-101", chain_number=1, assertion_kind="heard_from", evidence_field="matn_raw", rule_id="t", person_id=12),
        ReportContextAssertion(report_uid="staged-101", chain_number=None, assertion_kind="inherited_prefix", evidence_field="isnad_raw", rule_id="t", antecedent_uid="alkafi-1"),
    ])
    session.commit()
    yield session
    session.close()


@pytest.fixture()
def client(db: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def ok(client: TestClient, path: str):
    response = client.get(path)
    assert response.status_code == 200, response.text
    return response.json()


def test_stage_1_hadiths_carry_clean_text_and_lineage(client: TestClient):
    first, second = ok(client, f"/books/{KAFI}/hadiths")
    assert first["matn_raw"] == "طلب العلم [1] ، فريضة [على كل] مسلم [2]"
    assert first["matn_clean"] == "طلب العلم، فريضة [على كل] مسلم"
    summary = first["lineage_summary"]
    assert summary["quoted_from_count"] == 0
    assert [peer["public_id"] for peer in summary["quoted_in_top"]] == ["staged-201", "bihar-1"]
    assert summary["parallels_top"][0]["public_id"] == "staged-101"
    assert summary["internal_repeat_count"] == second["lineage_summary"]["internal_repeat_count"] == 1


@pytest.mark.parametrize(("raw", "clean"), [
    ("قال [٣] نعم", "قال نعم"),
    ("قال[3]نعم", "قال نعم"),
    ("قال [يعني] نعم", "قال [يعني] نعم"),
    ("سنة 3 نعم", "سنة 3 نعم"),
])
def test_only_numbered_footnote_marks_are_stripped(raw: str, clean: str):
    assert _clean_matn(raw) == clean


def test_stage_2_hadiths_are_served_in_the_same_shape(client: TestClient):
    reports = ok(client, f"/books/{EARLY}/hadiths")
    assert [report["public_id"] for report in reports] == ["staged-101", "staged-102", "staged-103"]
    first = reports[0]
    assert first["book_id"] == EARLY and first["sequence_in_book"] == 1 and first["printed_number"] == "4"
    assert first["full_text_raw"] == "زرارة عن الصادق\nطلب العلم فريضة"
    assert (first["extraction_method"], first["extraction_confidence"]) == ("stage2_1B", 90)
    assert first["review_status"] == "primary_text" and first["is_derivative_compendium"] is False
    assert first["lineage_summary"]["parallel_primary_count"] == 1
    assert reports[2]["lineage_summary"] is None
    assert [r["id"] for r in ok(client, f"/books/{EARLY}/hadiths?skip=1&limit=1")] == [102]
    assert [r["id"] for r in ok(client, f"/books/{EARLY}/hadiths?volume=1&page=6")] == [102]
    assert ok(client, f"/books/{WASAIL}/hadiths")[0]["is_derivative_compendium"] is True


def test_stage_2_chapters_follow_headings_and_volumes(client: TestClient):
    chapters = ok(client, f"/books/{EARLY}/chapters")
    assert [(c["title"], c["volume"], c["hadith_count"]) for c in chapters] == [
        ("باب العلم", 1, 2), ("المجلد 2 · ص 1", 2, 1),
    ]
    assert [r["id"] for r in ok(client, f"/books/{EARLY}/chapters/1/hadiths")] == [101, 102]
    assert client.get(f"/books/{EARLY}/chapters/3/hadiths").status_code == 404
    assert ok(client, f"/books/{EARLY}/kitabs/2/chapters/1/hadiths")[0]["id"] == 103


def test_long_stage_2_runs_are_cut_into_parts(client: TestClient, db: Session):
    db.add_all(_staged(1000 + n, "11025", "collection", 1, 10 + n, "نص", metadata_json={"chapter": "باب"}) for n in range(150))
    db.commit()
    chapters = ok(client, f"/books/{WASAIL}/chapters")
    assert [(c["title"], c["hadith_count"]) for c in chapters] == [("ص 9", 1), ("باب · ص 10–109", 100), ("باب · ص 110–159", 50)]


def test_book_counts_and_stats_cover_both_stores(client: TestClient):
    kafi = ok(client, f"/books/{KAFI}")
    assert (kafi["segmented_hadith_count"], kafi["chained_hadith_count"], kafi["corpus_tier"]) == (2, 1, "four_books")
    assert (kafi["incoming_quote_count"], kafi["outgoing_quote_count"]) == (3, 0)
    assert (kafi["resolved_node_count"], kafi["total_human_node_count"]) == (2, 2)

    stats = ok(client, f"/books/{KAFI}/hadith-stats")
    assert {row["book_id"] for row in stats["top_quoting_collections"]} == {BIHAR, EARLY, WASAIL}
    assert [row["source_book_id"] for row in stats["top_parallel_collections"]] == ["27045"]
    assert (stats["parallel_primary_total"], stats["internal_repeat_total"]) == (1, 1)

    early = ok(client, f"/books/{EARLY}/hadith-stats")
    assert (early["segmented_hadith_count"], early["chained_hadith_count"], early["no_printed_chain_count"]) == (3, 1, 2)
    assert (early["total_human_nodes"], early["resolved_human_nodes"], early["ambiguous_human_nodes"]) == (3, 2, 1)
    assert early["parallel_primary_total"] == 1

    plain = ok(client, "/books/6/hadith-stats")
    assert plain["corpus_tier"] == "reference" and plain["segmented_hadith_count"] == 0


@pytest.mark.parametrize("uid", ["staged-101", "S101", "staged:27045:101", "staged:27045:1:5:101"])
def test_every_alias_of_a_staged_report_opens_it(client: TestClient, uid: str):
    assert ok(client, f"/hadiths/{uid}")["public_id"] == "staged-101"
    assert ok(client, f"/hadiths/{uid}/commentaries") == []


def test_reports_that_are_not_public_are_not_found(client: TestClient, db: Session):
    db.add(ReportRegistry(public_id="staged-102", store="staged", record_id=102, book_id=EARLY, source_book_id="27045", tier="1B", page_start=6, page_end=6, is_retired=True))
    db.commit()
    for uid in ("staged-104", "staged-102", "staged-999", "staged:11025:101", "alkafi-99", "not a uid"):
        assert client.get(f"/hadiths/{uid}").status_code == 404, uid
    assert client.get("/hadiths/staged-103").status_code == 200


def test_stage_1_chain_links_every_person_to_his_profile(client: TestClient):
    chains = ok(client, "/hadiths/alkafi-1/chains")
    people = [node["person_resolution"]["resolved_person"] for node in chains["chains"][0]["nodes"]]
    assert [person["profile_id"] for person in people] == ["p-11", "p-12"]
    assert chains["report_context_assertions"] == []


def test_stage_2_chain_keeps_printed_links_apart_from_context(client: TestClient):
    body = ok(client, "/hadiths/staged-101/chains")
    (chain,) = body["chains"]
    named, gap, shared, imam = chain["nodes"]
    assert chain["chain_number"] == 1
    assert named["person_resolution"]["resolved_person"] | {"generation": None} == {
        "id": 10, "profile_id": "p-10", "canonical_name_ar": "زرارة بن أعين", "kind": "individual",
        "narrator_id": 1234, "generation": None, "generation_method": None,
    }
    assert (gap["node_type"], gap["relation_kind"], gap["person_resolution"]) == ("pronoun_relation", "father", None)
    assert shared["person_resolution"]["resolved_person"] is None
    assert [c["person"]["profile_id"] for c in shared["person_resolution"]["candidates"]] == ["p-13", "p-14"]
    assert imam["node_type"] == "imam"
    assert [a["person"]["profile_id"] for a in chain["context_assertions"]] == ["p-12"]
    assert [a["antecedent_uid"] for a in body["report_context_assertions"]] == ["alkafi-1"]


def test_lineage_reads_each_link_from_both_ends(client: TestClient):
    quoted = ok(client, "/hadiths/alkafi-1/lineage")
    # staged-104 is editorial apparatus: it has no page to open, so it is not listed.
    assert [peer["public_id"] for peer in quoted["quoted_in"]] == ["staged-201", "bihar-1"]
    assert (quoted["quoted_in_total"], quoted["quoted_from"]) == (2, [])
    assert quoted["quoted_in"][0]["kind"] == "quoted_by"

    quoting = ok(client, "/hadiths/bihar-1/lineage")
    assert [(p["public_id"], p["kind"], p["cited_siglum"]) for p in quoting["quoted_from"]] == [("alkafi-1", "quotes_source", "كا")]
    assert quoting["is_derivative_compendium"] is True
    assert ok(client, "/hadiths/staged-101/lineage")["parallel_primary"][0]["public_id"] == "alkafi-1"


@pytest.mark.parametrize("route", ["1234", "p-10", "p-11"])
def test_one_man_has_one_record_under_each_of_his_ids(client: TestClient, route: str):
    profile = ok(client, f"/narrators/{route}")
    assert (profile["primary_appearances_total"], profile["secondary_appearances_total"]) == (2, 2)
    assert [row["source_book_id"] for row in profile["appearance_counts"]] == ["11005", "27045", "71860", "11025"]
    page = ok(client, f"/narrators/{route}/hadith-appearances?skip=1&limit=2")
    assert (page["total"], [a["public_id"] for a in page["appearances"]]) == (4, ["staged-101", "bihar-1"])
    edges = ok(client, f"/narrators/{route}/transmission-edges")
    assert [(e["related_narrator"]["profile_id"], e["total"]) for e in edges["teachers"]] == [("p-12", 1)]
    assert edges["students"] == []


def test_narrator_id_and_person_id_name_the_same_profile(client: TestClient):
    by_narrator, by_person = ok(client, "/narrators/1234"), ok(client, "/narrators/p-10")
    assert by_narrator == by_person
    assert (by_narrator["id"], by_narrator["profile_id"], by_narrator["person_kind"]) == (1234, "p-10", "individual")
    assert [entry["title_raw"] for entry in by_narrator["rijal_entries"]] == ["زرارة"]


def test_people_without_a_narrator_row_have_profiles(client: TestClient):
    imam = ok(client, "/narrators/p-12")
    assert (imam["id"], imam["person_kind"], imam["person_origin"]) == (12, "masum", "fixed_masum")
    assert (imam["primary_appearances_total"], imam["secondary_appearances_total"]) == (2, 0)
    assert ok(client, "/narrators/p-12/transmission-edges")["students"][0]["related_narrator"]["profile_id"] == "p-10"

    namazi = ok(client, "/narrators/p-13")
    assert namazi["person_origin"] == "namazi_entry" and namazi["appearances"] == []
    assert [(a["alias_raw"], a["source_note"]) for a in namazi["aliases"]] == [("النمازي", "Shared by 3 people")]
    # He is only a candidate for a shared name, which is not an appearance.
    assert namazi["appearances_total"] == 0


@pytest.mark.parametrize("route", ["p-999", "999", "0", "p-", "abc"])
def test_unknown_profiles_are_not_found(client: TestClient, route: str):
    for path in ("", "/hadith-appearances", "/transmission-edges"):
        assert client.get(f"/narrators/{route}{path}").status_code == 404


def test_admin_override_moves_the_appearance_to_the_chosen_man(client: TestClient, db: Session):
    db.add(PersonResolutionDecision(chain_node_id=1, resolver_version=PERSON_RESOLVER_VERSION, reviewer=ADMIN_REVIEWER, decision_type="approve_external_override", selected_person_id=13, confidence_tier="high"))
    db.commit()
    assert [a["public_id"] for a in ok(client, "/narrators/p-13")["appearances"]] == ["alkafi-1"]
    assert "11005" not in {row["source_book_id"] for row in ok(client, "/narrators/p-10")["appearance_counts"]}


def test_reader_works_before_the_v6_tables_exist(client: TestClient, db: Session):
    Base.metadata.drop_all(db.get_bind(), tables=[model.__table__ for model in V6_TABLES])
    db.info.clear()
    assert ok(client, f"/books/{EARLY}/hadiths")[0]["lineage_summary"] is None
    assert ok(client, "/hadiths/staged-101/chains")["report_context_assertions"] == []
    assert ok(client, "/hadiths/alkafi-1/lineage")["quoted_in_total"] == 0
    assert ok(client, f"/books/{KAFI}/hadith-stats")["quoted_in_total"] == 0
    assert ok(client, "/books")
    assert report_links(db, "alkafi-1") == {}


def test_mcp_reports_gain_links_only_where_rows_exist(db: Session, monkeypatch: pytest.MonkeyPatch):
    detail = server.get_report_detail("S101", find_parallels=False, db=db)
    assert detail["report"]["matn_raw"] == "طلب العلم فريضة"
    assert detail["lineage_summary"]["parallel_primary_count"] == 1
    assert [a["chain_number"] for a in detail["context_assertions"]] == [1, None]
    bare = server.get_report_detail("S102", find_parallels=False, db=db)
    assert not {"lineage_summary", "context_assertions"} & bare.keys()

    monkeypatch.setattr(server, "readonly_session", lambda given=None: nullcontext(db))
    dossier = tools.get_hadith_dossier("alkafi-1")
    assert dossier["lineage_summary"]["quoted_in_count"] == 2 and "context_assertions" not in dossier
    assert tools.get_hadith_dossier("alkafi-99") == {"status": "not_found", "public_id": "alkafi-99"}
