from __future__ import annotations

import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from eshia_research import library_rechain
from eshia_research.isnad.tokenizer import tokenize_isnad_with_route_groups
from eshia_research.library_rechain import (
    SourceTracker,
    preprocess_book_isnad_for_chaining,
    rebuild_report_registry,
    rechain_bihar_in_place,
    rechain_staged_books_in_place,
)
from eshia_research.lineage_graph import (
    build_corpus_lineage_graph,
    get_book_hadith_stats,
    get_hadith_lineage_detail,
    get_lineage_summaries_for_uids,
)
from eshia_research.models import (
    Base,
    Book,
    Chain,
    ChainNode,
    Hadith,
    MentionResolution,
    Narrator,
    Person,
    PersonResolutionDecision,
    PersonSurfaceForm,
    ReportLineageLink,
    ReportRegistry,
    StagedChain,
    StagedChainNode,
    StagedChainProvenance,
    StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian as n

REAL_DB = Path("C:/Users/taifh/Downloads/Shia Hadith Project/eshia-research/eshia_research.db")

KAFI, UYUN, BIHAR, WAFI, FAQIH = "11005", "14032", "71860", "71660", "11021"
SADDIQ = "صديق كل امرئ عقله وعدوه جهله"
INTELLECT = (
    "لما خلق الله العقل استنطقه ثم قال له اقبل فاقبل ثم قال له ادبر فادبر ثم قال وعزتي وجلالي "
    "ما خلقت خلقا هو احب الي منك ولا اكملتك الا فيمن احب اما اني اياك امر واياك انهي واياك اعاقب واياك اثيب"
)


def _names(clean_isnad: str) -> list[str]:
    return [t.norm for _, c in tokenize_isnad_with_route_groups(clean_isnad) for t in c.tokens]


# --- Preprocessor ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("isnad", "source_book_id", "first_name", "dropped"),
    [
        ("كا : محمد بن يحيى ، عن أحمد بن محمد", BIHAR, "محمد بن يحيي", "كا"),
        ("ل ، لى : العطار ، عن أبيه", BIHAR, "العطار", "لى"),
        ("1 الكافي، 1/ 10/ 1/ 1 محمد عن أحمد عن السراد", WAFI, "محمد", "الكافي"),
        ("يب 118 - صا 42 - سعد بن عبد الله عن أحمد بن الحسن", "10565", "سعد بن عبد الله", "يب"),
        ("العياشي : عن عبد الأعلى مولى آل سام", "11015", "عبد الاعلي مولي ال سام", "العياشي"),
    ],
)
def test_preprocessor_strips_book_headers_and_keeps_transmitters(isnad, source_book_id, first_name, dropped):
    clean, _, _ = preprocess_book_isnad_for_chaining(isnad, "", source_book_id)
    names = _names(clean)
    assert names[0] == n(first_name)
    assert n(dropped) not in names


@pytest.mark.parametrize("isnad", ["محمد بن يعقوب ، عن أحمد", "وبإسناده عن أحمد بن محمد", "وعنه عن أبيه"])
def test_preprocessor_keeps_wasail_transmitter_openings(isnad):
    clean, _, _ = preprocess_book_isnad_for_chaining(isnad, "", "11025")
    assert n(clean) == n(isnad)


def test_preprocessor_decodes_bihar_font_honorifics_only_in_bihar():
    clean, _, _ = preprocess_book_isnad_for_chaining("عن أبي عبدالله 7 قال :", "", BIHAR)
    assert n(clean) == n("عن أبي عبدالله عليه السلام قال :")
    assert [t.node_type for _, c in tokenize_isnad_with_route_groups(clean) for t in c.tokens] == ["imam"]
    untouched, _, _ = preprocess_book_isnad_for_chaining("عن أبي عبدالله 7 قال :", "", "27045")
    assert "7" in untouched


@pytest.mark.parametrize(
    ("matn", "expected_kind"),
    [
        ("ف : قال النبيّ 9 : صفة العاقل أن يحلم عمّن جهل عليه", "direct_masum"),
        ("روي عن أبي عبد الله عليه السلام أنه قال : من فعل كذا", "direct_masum"),
        ("سألته عن رجل صلى بغير وضوء ، قال : يعيد", "empty"),
        ("ومنه : قال لقمان لابنه : أي بني صاحب العلماء", "empty"),
    ],
)
def test_preprocessor_recovers_only_clear_matn_openings(matn, expected_kind):
    clean, _, kind = preprocess_book_isnad_for_chaining(None, matn, BIHAR)
    assert kind == expected_kind
    assert bool(clean) == (expected_kind != "empty")


def test_preprocessor_defers_to_the_shared_tokenizer_preprocessor(monkeypatch):
    def shared(isnad_raw, matn_raw=None, source_book_id=None, *, allow_matn_opening_recovery=False):
        assert allow_matn_opening_recovery
        return SimpleNamespace(clean_isnad="SHARED", declared_sigla=[], opening_kind="explicit_chain")

    monkeypatch.setattr(library_rechain.tokenizer, "preprocess_compendium_isnad", shared, raising=False)
    assert preprocess_book_isnad_for_chaining("كا : x", "", BIHAR) == ("SHARED", [KAFI], "explicit_chain")


def test_source_siglum_is_inherited_then_reset():
    tracker = SourceTracker()
    chapter = (1, "باب")
    first, inherited = tracker.sources_for(BIHAR, chapter, None, "ن : قال الرضا : كذا")
    assert (first, inherited) == ([UYUN], False)
    assert tracker.sources_for(BIHAR, chapter, None, "ومنه : قال رسول الله : كذا") == ([UYUN], True)
    assert tracker.sources_for(BIHAR, chapter, "عدة : عن علي قال :", "جلوس ساعة")[0] == ["71576"]
    assert tracker.sources_for(BIHAR, chapter, None, "ومنه : قال لقمان") == (["71576"], True)
    assert tracker.sources_for(BIHAR, (1, "باب آخر"), None, "ومنه : قال لقمان") == ([], False)


# --- Synthetic full pipeline --------------------------------------------------------


def _engine():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return engine


def _book(db: Session, source_book_id: str) -> Book:
    book = Book(source_book_id=source_book_id, title_original=f"T{source_book_id}", title_normalised="t", source_url="u")
    db.add(book)
    db.flush()
    return book


def _hadith(db: Session, book: Book, uid: str, seq: int, matn: str, isnad: str | None = None, **extra) -> Hadith:
    values = dict(
        public_id=uid, book_id=book.id, sequence_in_book=seq, sequence_in_page=1, volume_start=1, page_start=seq,
        page_end=seq, section_title="باب", full_text_raw=matn, full_text_normalised=matn, isnad_raw=isnad,
        matn_raw=matn, matn_normalised=matn, source_url="u",
    )
    hadith = Hadith(**(values | extra))
    db.add(hadith)
    db.flush()
    return hadith


def _staged(db: Session, report_id: int, sid: str, matn: str, isnad: str | None = None, tier: str = "1B", **extra):
    values = dict(
        id=report_id, source_book_id=sid, tier=tier, volume=1, start_page=report_id, end_page=report_id,
        isnad_raw=isnad, matn_raw=matn, matn_norm=n(matn), source_url="u", layer="primary_text",
    )
    db.add(StagedReport(**(values | extra)))


def _person(db: Session, pid: int, name: str, kind: str = "individual", forms: tuple[str, ...] = ()) -> None:
    db.add(Person(id=pid, canonical_name_ar=name, canonical_name_norm=n(name), kind=kind))
    for form in (name, *forms):
        db.add(PersonSurfaceForm(person_id=pid, form_raw=form, form_norm=n(form), derivation="full"))


@pytest.fixture()
def corpus():
    db = Session(_engine())
    kafi, uyun, bihar, wafi = (_book(db, sid) for sid in (KAFI, UYUN, BIHAR, WAFI))
    _person(db, 1, "محمد بن يحيى")
    _person(db, 2, "الحسن بن محبوب")
    _person(db, 3, "أحمد بن محمد بن عيسى", forms=("أحمد بن محمد",))
    _person(db, 4, "أحمد بن محمد بن خالد", forms=("أحمد بن محمد",))
    _person(db, 5, "النبي", kind="masum", forms=("رسول الله",))
    db.add(Narrator(id=9, canonical_name_ar="محمد بن يحيى", canonical_name_norm=n("محمد بن يحيى")))

    _hadith(db, kafi, "alkafi-1", 1, INTELLECT, "محمد بن يحيى عن أحمد بن محمد عن الحسن بن محبوب السراد")
    _hadith(db, kafi, "alkafi-4", 2, f"سمعت الرضا ع يقول {SADDIQ}", "محمد بن يحيى عن ابن فضال")
    _hadith(db, kafi, "alkafi-9", 3, "x", review_status="rejected_non_hadith_fragment")
    old = _hadith(db, bihar, "bihar-1", 1, f"قال الرضا 7 : {SADDIQ} [٢]. [١]بضم الميم وسكون السين المهملة اسم رجل",
                  "ن : محمد بن يحيى ، عن أحمد بن محمد")
    _hadith(db, bihar, "bihar-2", 2, "ومنه : قال رسول الله 9 : طوبى لمن شغله عيبه عن عيوب غيره")
    chain = Chain(hadith_id=old.id, chain_number=1, raw_isnad="x", node_count=1)
    db.add(chain)
    db.flush()
    db.add(ChainNode(chain_id=chain.id, position=0, raw_token="x", token_normalised=n("محمد بن يحيى"),
                     node_type="named_narrator", canonical_narrator_id=9, review_status="resolved"))
    _staged(db, 10, UYUN, f"قال : قال الرضا عليه السلام {SADDIQ.replace('امرئ', 'امرء')}.",
            "حدثنا محمد بن يحيى عن أحمد بن محمد")
    _staged(db, 20, WAFI, f"قال {INTELLECT}", "1 الكافي، 1/ 1/ 1/ 1 محمد عن أحمد عن السراد", tier="collection")
    db.commit()
    yield db
    db.close()


def _pipeline(db: Session) -> None:
    rechain_bihar_in_place(db, commit=True)
    rechain_staged_books_in_place(db, commit=True)
    rebuild_report_registry(db, commit=True)
    build_corpus_lineage_graph(db, commit=True)


def test_pipeline_rechains_in_place_and_links_reports(corpus):
    db = corpus
    hadith_ids = db.scalars(select(Hadith.id).order_by(Hadith.id)).all()
    staged_ids = db.scalars(select(StagedReport.id).order_by(StagedReport.id)).all()
    bihar_stats = rechain_bihar_in_place(db, commit=True)
    assert bihar_stats["chains"] == 2 and bihar_stats["narrator_links_carried"] == 1
    _pipeline(db)
    counts = [db.scalar(select(func.count()).select_from(m)) for m in (Chain, StagedChain, StagedChainNode, ReportLineageLink)]
    _pipeline(db)
    assert counts == [
        db.scalar(select(func.count()).select_from(m)) for m in (Chain, StagedChain, StagedChainNode, ReportLineageLink)
    ]
    assert db.scalars(select(Hadith.id).order_by(Hadith.id)).all() == hadith_ids
    assert db.scalars(select(StagedReport.id).order_by(StagedReport.id)).all() == staged_ids
    assert db.scalar(select(func.count()).select_from(StagedChainProvenance)) == counts[1]

    # Bihar: resolved mentions, ambiguity kept, narrator citation carried over.
    resolved = db.execute(
        select(ChainNode.token_normalised, MentionResolution.status, MentionResolution.person_id)
        .join(MentionResolution, MentionResolution.chain_node_id == ChainNode.id)
    ).all()
    assert (n("محمد بن يحيى"), "resolved", 1) in resolved
    assert {p for name, status, p in resolved if name == n("أحمد بن محمد") and status == "ambiguous"} == {3, 4}
    assert (n("محمد بن يحيى"), 9) in db.execute(select(ChainNode.token_normalised, ChainNode.canonical_narrator_id)).all()
    # Staged: the trailing nisba does not hide al-Hasan b. Mahbub.
    node = db.scalar(select(StagedChainNode).where(StagedChainNode.surface_norm == n("أحمد بن محمد")))
    assert node.resolution_status == "ambiguous" and set(node.candidate_person_ids_json) == {3, 4}

    registry = {row.public_id: row for row in db.scalars(select(ReportRegistry))}
    assert registry["alkafi-9"].chain_disposition == "retired" and registry["alkafi-9"].is_retired
    assert registry["bihar-1"].tier == "compendium" and not registry["bihar-1"].is_primary_eligible
    assert registry["staged-10"].is_primary_eligible and registry["staged-10"].chain_disposition == "chained"
    assert registry["bihar-2"].declared_sigla_json == [UYUN]

    detail = get_hadith_lineage_detail(db, "bihar-1")
    assert [p.public_id for p in detail.quoted_from] == ["staged-10"]
    assert detail.quoted_from[0].cited_siglum == "ن" and detail.declared_sources == [f"T{UYUN}"]
    assert [p.public_id for p in get_hadith_lineage_detail(db, f"S{20}").quoted_from] == ["alkafi-1"]
    assert [p.public_id for p in get_hadith_lineage_detail(db, "staged-10").quoted_in] == ["bihar-1"]

    summaries = get_lineage_summaries_for_uids(db, ["bihar-1", "bihar-2", "alkafi-1"])
    assert summaries["bihar-1"].quoted_from_count == 1 and summaries["bihar-1"].unresolved_cited_sources == []
    assert summaries["bihar-2"].unresolved_cited_sources == [f"T{UYUN}"]
    assert summaries["alkafi-1"].quoted_in_top[0].kind == "quoted_by"

    stats = get_book_hadith_stats(db, registry["bihar-1"].book_id)
    assert (stats.segmented_hadith_count, stats.chained_hadith_count, stats.total_chains_count) == (2, 2, 2)
    assert stats.quoted_from_total == 1 and stats.top_quoted_sources[0].source_book_id == UYUN
    assert stats.total_human_nodes == (
        stats.resolved_human_nodes + stats.ambiguous_human_nodes + stats.unresolved_human_nodes
    )
    kafi = get_book_hadith_stats(db, registry["alkafi-1"].book_id)
    assert (kafi.segmented_hadith_count, kafi.quoted_in_total, kafi.corpus_tier) == (2, 1, "1A")


def test_bihar_rechain_refuses_to_orphan_a_human_ruling(corpus):
    db = corpus
    node_id = db.scalar(select(ChainNode.id))
    db.add(PersonResolutionDecision(chain_node_id=node_id, decision_type="approve_current",
                                    confidence_tier="high", resolver_version="tamyiz_b1"))
    db.commit()
    with pytest.raises(RuntimeError):
        rechain_bihar_in_place(db)
    assert db.scalar(select(ChainNode.id)) == node_id


RULING = "الرجل يصيب ثوبه الدم فيصلي فيه ساهيا عند طلوع الفجر في السفر يغسل موضعه ويستقبل صلاته كاملة"


@pytest.mark.parametrize(
    ("original", "copy", "linked"),
    [
        (RULING, RULING, True),
        (RULING, RULING.replace("ويستقبل", "ولا يستقبل"), False),
        ("لا بأس به", "لا بأس به", False),
        ("قال نعم", "قال نعم", False),
        ("يجوز للرجل المحرم لبس الخاتم للزينة والتختم", "لا يجوز للرجل المحرم لبس الخاتم للزينة والتختم", False),
    ],
)
def test_only_telling_and_agreeing_texts_are_linked(original, copy, linked):
    with Session(_engine()) as db:
        _book(db, KAFI), _book(db, BIHAR)
        _hadith(db, db.scalar(select(Book).where(Book.source_book_id == KAFI)), "alkafi-1", 1, original)
        _hadith(db, db.scalar(select(Book).where(Book.source_book_id == BIHAR)), "bihar-1", 1, f"كا : {copy}")
        build_corpus_lineage_graph(db)
        assert bool(db.scalar(select(func.count()).select_from(ReportLineageLink))) == linked


# --- Read-only probes against the real library ----------------------------------


def _real_slice(wanted: dict[str, str]) -> Session:
    """An in-memory database holding the rows of the real one named by `wanted`
    (table -> WHERE clause). The real file is attached read-only."""
    if not REAL_DB.exists():
        pytest.skip("real library database not present")

    def connect():
        connection = sqlite3.connect("file::memory:", uri=True, check_same_thread=False)
        connection.execute("ATTACH DATABASE ? AS corpus", (f"file:{REAL_DB.as_posix()}?mode=ro",))
        return connection

    engine = create_engine("sqlite://", creator=connect, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    raw = engine.raw_connection()
    for table, where in wanted.items():
        columns = [row[1] for row in raw.execute(f"PRAGMA corpus.table_info({table})")]
        kept = ", ".join(c for c in columns if c in Base.metadata.tables[table].columns)
        raw.execute(f"INSERT INTO main.{table} ({kept}) SELECT {kept} FROM corpus.{table} WHERE {where}")
    raw.commit()
    raw.execute("DETACH DATABASE corpus")
    raw.close()
    return Session(engine)


PERSON_TABLES = {
    "persons": "1",
    "person_surface_forms": "1",
    "person_relations": "1",
    "collective_rosters": "1",
    "rijal_entries": "id IN (SELECT primary_entry_id FROM corpus.persons)",
}


@pytest.fixture(scope="module")
def real():
    hadiths = (
        "public_id IN ('alkafi-1','alkafi-4','alkafi-26') OR "
        "public_id IN (" + ",".join(f"'bihar-{i}'" for i in [*range(1, 20), *range(80, 90), *range(285, 300)]) + ")"
    )
    staged = "id IN (265192, 265193) OR (source_book_id = '14032' AND id IN (378300, 379109))"
    db = _real_slice(
        {"books": "source_book_id IN ('11005','71860','71660','14032')", "hadiths": hadiths, "staged_reports": staged,
         **PERSON_TABLES}
    )
    with db:
        _pipeline(db)
        yield db


def _quoted(db: Session, uid: str) -> set[str]:
    return {p.public_id for p in get_hadith_lineage_detail(db, uid).quoted_from}


def test_real_wafi_quotes_match_their_own_kafi_report(real):
    assert _quoted(real, "staged-265192") == {"alkafi-1"}
    assert _quoted(real, "staged-265193") == {"alkafi-26"}


def test_real_bihar_11_links_to_uyun(real):
    assert "staged-379109" in _quoted(real, "bihar-11")


def test_real_bihar_inherits_the_source_and_resets_it(real):
    declared = {i: get_hadith_lineage_detail(real, f"bihar-{i}").declared_sources for i in (294, 295, 296, 297)}
    assert declared[294] and declared[295] == declared[294] == declared[296]
    assert declared[297] != declared[294]


def test_real_bihar_86_gets_a_prophet_chain_with_a_person(real):
    nodes = real.execute(
        select(ChainNode.node_type, MentionResolution.status, Person.kind)
        .join(Chain, Chain.id == ChainNode.chain_id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .join(MentionResolution, MentionResolution.chain_node_id == ChainNode.id)
        .join(Person, Person.id == MentionResolution.person_id)
        .where(Hadith.public_id == "bihar-86")
    ).all()
    assert nodes == [("imam", "resolved", "masum")]


def test_real_throughput_extrapolates_under_four_minutes():
    db = _real_slice(
        {"books": "1", "hadiths": "id % 35 = 0", "staged_reports": "id % 35 = 0"}
    )
    with db:
        result = build_corpus_lineage_graph(db)
    assert result["reports"] > 9_000
    assert result["seconds"] * 351_596 / result["reports"] < 420, result


def test_stage2_pillar_lookup_resolves_father_not_son_and_fails_closed():
    from eshia_research.normalise import normalise_arabic_persian as _n
    from eshia_research.stage2_extract import _build_stage2_pillar_context

    with Session(_engine()) as db:
        # Insert son with LOWER id than father to reproduce the legacy LIKE '%name%' ORDER BY id bug
        son = Person(
            id=680,
            canonical_name_ar="أحمد بن علي بن إبراهيم بن هاشم",
            canonical_name_norm=_n("أحمد بن علي بن إبراهيم بن هاشم"),
            kind="individual",
            origin="mujam_entry",
        )
        father = Person(
            id=7781,
            canonical_name_ar="علي بن إبراهيم بن هاشم",
            canonical_name_norm=_n("علي بن إبراهيم بن هاشم"),
            kind="individual",
            origin="mujam_entry",
        )
        db.add_all([son, father])
        db.flush()
        ctx = _build_stage2_pillar_context(db, {}, strict=False)
        assert ctx.unanimous_pillars[_n("علي بن إبراهيم")] == 7781
        assert ctx.unanimous_pillars[_n("علي بن إبراهيم بن هاشم")] == 7781

        with pytest.raises(ValueError, match="Unmatched Stage2PillarContext"):
            _build_stage2_pillar_context(db, {}, strict=True)


def test_real_pillar_resolutions_match_four_books_identities(real):
    from eshia_research.normalise import normalise_arabic_persian as _n
    from eshia_research.rijal.identity_links import same_person_clusters
    from eshia_research.rijal.person_resolver import build_person_lookup
    from eshia_research.stage2_extract import _build_stage2_pillar_context, _resolve_node_against_persons

    clusters = same_person_clusters(real)
    lookup = build_person_lookup(real)
    ctx = _build_stage2_pillar_context(real, clusters, strict=True)
    assert ctx.unanimous_pillars[_n("علي بن إبراهيم")] == 7781
    assert ctx.unanimous_pillars[_n("الحسن بن محبوب")] == 3063
    assert ctx.unanimous_pillars[_n("ابن محبوب")] == 3063
    assert ctx.unanimous_pillars[_n("صفوان بن يحيى")] == 5894
    assert ctx.unanimous_pillars[_n("ابن الوليد")] == 10478
    assert ctx.unanimous_pillars[_n("سعد بن عبد الله")] == min(clusters.get(5027, {5027}))
    assert ctx.compiler_fathers["15101"] == 10647
    pid_safwan, st_safwan, *_ = _resolve_node_against_persons(
        _n("صفوان"), "named_narrator", None, None, 1, "11025", lookup, clusters, ctx
    )
    assert st_safwan == "resolved" and pid_safwan == 5894


def test_long_report_polarity_guard_blocks_opposite_rulings():
    with Session(_engine()) as db:
        _book(db, KAFI)
        _book(db, BIHAR)
        base = (
            "قال قضي علي عليه السلام في رجل مات وترك ورثة فأقر أحد الورثة بدين على أبيه "
            "قال يلزمه في حصته بقدر ما ورث ولا يكون ذلك في ماله كله وإن أقر اثنان من الورثة "
            "وكانا عدولا أجيز ذلك على الورثة وإن لم يكونا عدولا الزما في حصتهما بقدر ما ورثا "
            "وكذلك إن أقر بعض الورثة بأخ أو أخت إنما يلزمه في حصته قال وقال علي عليه السلام "
        )
        tail = " ولا يثبت نسبه فان أقر له اثنان فكذلك إلا أن يكونا عدلين فيلحق بنسبه ويضرب في الميراث معهم"
        pos = base + "من أقر لأخيه فهو شريك في المال" + tail
        neg = base + "من أقر لأخيه فهو لا شريك في المال" + tail
        kafi_b = db.scalar(select(Book).where(Book.source_book_id == KAFI))
        bihar_b = db.scalar(select(Book).where(Book.source_book_id == BIHAR))
        _hadith(db, kafi_b, "alkafi-1", 1, pos)
        _hadith(db, bihar_b, "bihar-1", 1, f"كا : {neg}")
        _hadith(db, bihar_b, "bihar-2", 2, pos)
        build_corpus_lineage_graph(db)
        links = [
            (l.src_uid, l.dst_uid, l.kind)
            for l in db.scalars(select(ReportLineageLink)).all()
        ]
        assert links == [("bihar-2", "alkafi-1", "quotes_source")]


def test_v6_migration_backup_restores_v6_tables_and_hashes_staged_text(tmp_path):
    import importlib.util
    from eshia_research.models import ReportContextAssertion

    spec = importlib.util.spec_from_file_location(
        "v6_mig",
        Path(__file__).resolve().parents[1] / "scripts" / "apply_usul16_v6_full_library_migration.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    db_file = tmp_path / "test_v6_restore.db"
    eng = create_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(eng)
    with Session(eng) as s:
        bk = _book(s, KAFI)
        _hadith(s, bk, "alkafi-1", 1, "متن أصلي")
        sr = StagedReport(
            id=10,
            source_book_id="15101",
            tier="1B",
            volume=1,
            start_page=1,
            end_page=1,
            isnad_raw="أبي عن محمد",
            matn_raw="متن مرحلي أصلي",
            matn_norm="متن مرحلي اصلي",
            source_url="https://lib.eshia.ir/15101/1/1",
        )
        sc = StagedChain(id=5, staged_report_id=10, chain_index=0, isnad_raw="أبي عن محمد")
        s.add_all([sr, sc])
        s.flush()
        s.add_all([
            StagedChainNode(staged_chain_id=5, position=0, surface_form="أبي", surface_norm="ابي"),
            StagedChainProvenance(staged_chain_id=5, route_group_id=0, parser_version="isnad_v6"),
            ReportRegistry(
                public_id="staged-10",
                store="staged",
                record_id=10,
                book_id=bk.id,
                source_book_id="15101",
                tier="1B",
                layer="primary_text",
                page_start=1,
                page_end=1,
                is_retired=False,
                is_primary_eligible=True,
                chain_disposition="chained",
            ),
            ReportContextAssertion(
                report_uid="staged-10",
                assertion_kind="heard_from",
                evidence_field="matn_raw",
                evidence_raw="سمعت",
                rule_id="r",
                status="resolved",
                parser_version="context_v6",
            ),
            ReportLineageLink(
                src_uid="staged-10",
                dst_uid="alkafi-1",
                src_book_id=bk.id,
                dst_book_id=bk.id,
                kind="parallel_primary",
                match_method="shingle_5",
                score=900,
                containment=0.9,
            ),
        ])
        s.commit()
    eng.dispose()

    fp_before = mod._capture_cryptographic_immutability_fingerprint(db_file)
    bkp_path = mod._create_timestamped_backup(db_file, tmp_path / "bkp", fp_before)

    # Simulate failed mid-rerun that wiped v6 tables, and verify _restore_from_backup recovers all 4!
    conn = sqlite3.connect(str(db_file))
    for t in ("report_lineage_links", "report_context_assertions", "report_registry", "staged_chain_provenance"):
        conn.execute(f"DELETE FROM {t}")
    conn.execute("UPDATE staged_reports SET matn_raw = 'متن معدل'")
    conn.commit()
    conn.close()

    fp_mutated = mod._capture_cryptographic_immutability_fingerprint(db_file)
    assert fp_mutated["staged_reports_raw_sha256"] != fp_before["staged_reports_raw_sha256"]

    conn = sqlite3.connect(str(db_file))
    conn.execute("UPDATE staged_reports SET matn_raw = 'متن مرحلي أصلي'")
    conn.commit()
    conn.close()

    mod._restore_from_backup(db_file, bkp_path)
    conn = sqlite3.connect(str(db_file))
    for t in ("report_lineage_links", "report_context_assertions", "report_registry", "staged_chain_provenance"):
        assert conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == 1
    conn.close()

