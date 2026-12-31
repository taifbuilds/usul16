"""Regression cases for the v6 chain, occurrence, context and witness boundaries."""

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from eshia_research.context_assertions import extract_matn_opening_masum, populate_report_context_assertions
from eshia_research.forensic_sweep import run_forensic_sweep
from eshia_research.isnad.indexer import (
    _segment_old_chains_by_route, rebuild_chain_index_preserving_resolutions,
)
from eshia_research.isnad.tokenizer import (
    COLLECTIVE, IMAM, NAMED, UNKNOWN, preprocess_compendium_isnad,
    tokenize_isnad, tokenize_isnad_with_route_groups,
)
from eshia_research.mcp.audit import audit_claim_cluster
from eshia_research.models import (
    Base, Book, Chain, ChainNode, Hadith, MentionResolution, Person, PersonResolutionDecision,
    PersonResolutionExternalReview, PersonSurfaceForm, ReportContextAssertion,
    RijalEntry, RijalOccurrence, StagedChain, StagedChainNode, StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian as norm
from eshia_research.rijal.person_builder import MASUMIN
from eshia_research.rijal.person_resolver import (
    PERSON_RESOLVER_VERSION, build_attested_edges, build_person_lookup, resolve_surface_token,
)
from eshia_research.witness_ledger import compute_witness_ledger

K68 = ("محمد بن يحيى عن أحمد بن محمد بن عيسى و محمد بن إسماعيل عن الفضل بن شاذان النيسابوري "
       "جميعا عن صفوان بن يحيى عن أبي الحسن الرضا ع قال")


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def _book(db, sbid="11005"):
    book = Book(source_book_id=sbid, title_original=sbid, title_normalised=sbid, source_url="u")
    db.add(book)
    db.flush()
    return book


def _report(db, book, num, raw, matn="متن", chapter="باب", volume=1):
    prefix = "bihar" if book.source_book_id == "71860" else "alkafi"
    h = Hadith(public_id=f"{prefix}-{num}", book_id=book.id, sequence_in_book=num,
               sequence_in_page=num, section_title=chapter, page_start=1, page_end=1,
               volume_start=volume, full_text_raw=matn, full_text_normalised=norm(matn),
               isnad_raw=raw, matn_raw=matn, matn_normalised=norm(matn), source_url="u")
    db.add(h)
    db.flush()
    return h


def _person(db, name, kind="individual", form=None):
    p = Person(canonical_name_ar=name, canonical_name_norm=norm(name), kind=kind)
    db.add(p)
    db.flush()
    form = form or name
    db.add(PersonSurfaceForm(person_id=p.id, form_raw=form, form_norm=norm(form), derivation="full"))
    db.flush()
    return p.id


@pytest.mark.parametrize("raw,heads", [
    (K68, ("محمد بن يحيى", "محمد بن إسماعيل")),
    ("علي بن إبراهيم عن أبيه و محمد بن يحيى عن أحمد بن محمد عن ابن محبوب عن الحسن بن صالح",
     ("علي بن إبراهيم", "محمد بن يحيى")),
    ("علي بن إبراهيم عن أبيه و محمد بن يحيى عن أحمد بن محمد بن عيسى جميعا عن ابن محبوب عن درست",
     ("علي بن إبراهيم", "محمد بن يحيى")),
    ("علي بن إبراهيم عن أبيه و محمد بن إسماعيل عن الفضل بن شاذان جميعا عن ابن أبي عمير عن جميل بن دراج قال",
     ("علي بن إبراهيم", "محمد بن إسماعيل")),
    ("محمد بن يحيى وعلي بن إبراهيم كلاهما عن صفوان", ("محمد بن يحيى", "علي بن إبراهيم")),
])
def test_single_convergence(raw, heads):
    branches = tokenize_isnad_with_route_groups(raw)
    assert [r for r, _ in branches] == [0, 1]
    assert [c.tokens[0].norm for _, c in branches] == list(map(norm, heads))
    assert branches[0][1].tokens[-1].norm == branches[1][1].tokens[-1].norm
    assert all("convergence_expanded" in c.flags and "multi_route" not in c.flags for _, c in branches)


def test_alkafi_59_and_bihar_81():
    raw = ("محمد بن الحسن و علي بن محمد عن سهل بن زياد و محمد بن يحيى عن أحمد بن محمد جميعا "
           "عن جعفر بن محمد الأشعري عن عبد الله بن ميمون القداح و علي بن إبراهيم عن أبيه عن حماد بن عيسى")
    chain, = tokenize_isnad(raw)
    assert "multi_route" in chain.flags
    pp = preprocess_compendium_isnad("ل : أبي ، عن سعد والحميري معاً ، عن البرقي عن علي بن حديد", source_book_id="71860")
    branches = tokenize_isnad_with_route_groups(pp.clean_isnad)
    assert [r for r, _ in branches] == [0, 1]
    assert [[t.norm for t in c.tokens[:3]] for _, c in branches] == [
        list(map(norm, ["أبي", name, "البرقي"])) for name in ("سعد", "الحميري")
    ]


def test_edge_spills():
    for name, words in (("هشام بن الحكم", "الزنديق الذي سأل أبا عبد الله ع فكان من سؤاله"),
                        ("فيض بن المختار", "طويل في أمر أبي الحسن ع حتى قال")):
        ch, = tokenize_isnad(f"محمد عن {name} في حديث {words}")
        assert ch.tokens[-2].norm == norm(name)
        assert [t.node_type for t in ch.tokens[-2:]] == [NAMED, IMAM]
    for verb in ("رفعاه إلى", "يرفعانه إلى", "يرفعونه إلى"):
        chains = tokenize_isnad(f"محمد بن أبي عبد الله و محمد بن يحيى جميعا {verb} أبي عبد الله ع")
        assert all("raf" in ch.flags and ch.tokens[-2].node_type == UNKNOWN for ch in chains)
    k = "قال أبو جعفر محمد بن يعقوب الكليني مصنف هذا الكتاب رحمه الله حدثنا علي بن إبراهيم عن أبيه"
    assert tokenize_isnad(k)[0].tokens[0].norm == norm("علي بن إبراهيم")
    k = k.replace("مصنف هذا الكتاب ", "")
    pp = preprocess_compendium_isnad(k, source_book_id="11005")
    assert tokenize_isnad(pp.clean_isnad)[0].tokens[0].norm == norm("علي بن إبراهيم")
    assert [t.node_type for t in tokenize_isnad("غيره عن غير واحد عن بعض أصحابنا")[0].tokens] == [
        UNKNOWN, COLLECTIVE, COLLECTIVE
    ]


def test_bihar_headers_digits_and_recovery():
    for sigla in ("كا", "الكافي", "ل ، لى", "ومنه", "ن", "ع", "ير", "سن"):
        pp = preprocess_compendium_isnad(f"{sigla} : عن أبي عبد الله 7 قال :", source_book_id="71860")
        assert pp.declared_sigla == sigla.split(" ، ")
        assert "عليه السلام" in pp.clean_isnad
        ch, = tokenize_isnad(pp.clean_isnad)
        assert [t.node_type for t in ch.tokens] == [IMAM]
        assert "citation_noise" not in ch.flags
    for name, digit, honorific in (("أحدهما", 8, "عليهما السلام"), ("رسول الله", 9, "صلى الله عليه وآله"),
                                     ("الصدوق", 6, "رضي الله عنه"), ("الشيخ", 2, "رحمه الله")):
        pp = preprocess_compendium_isnad(f"ل : عن {name} {digit}", source_book_id="71860")
        assert honorific in pp.clean_isnad
    noise = "ج 7 ص 9 [8] سنة 276"
    assert preprocess_compendium_isnad(noise, source_book_id="71860").clean_isnad == noise
    for text in ("ف : قال النبي 9 : صفة العاقل", "قال الصادق عليه السلام : كذا", "وروي عن أبي عبد الله ع قال"):
        assert not preprocess_compendium_isnad(None, text, "71860").clean_isnad
        pp = preprocess_compendium_isnad(None, text, "71860", allow_matn_opening_recovery=True)
        assert tokenize_isnad(pp.clean_isnad)[0].tokens[-1].node_type == IMAM
    assert not preprocess_compendium_isnad(None, "دخل رجل ثم قال الصادق ع", allow_matn_opening_recovery=True).clean_isnad


@pytest.mark.parametrize("sbid,header,link", [
    ("71660", "1 الكافي، 1/ 10/ 1/ 1 ", "محمد عن أحمد"),
    ("10565", "1 (1) كا 30 ج 1 - أصول - ", "محمد بن يحيى عن أحمد"),
    ("11015", "الصدوق في الخصال : ", "عن محمد بن الحسن"),
    ("11025", "[1] ", "محمد بن يعقوب عن أحمد"),
    ("11025", "", "وبإسناده عن أحمد"),
    ("11025", "", "وعنه عن أحمد"),
])
def test_headers(sbid, header, link):
    assert preprocess_compendium_isnad(header + link, source_book_id=sbid).clean_isnad == link


def _legacy(raw, printed, flags=""):
    ch = Chain(raw_isnad=raw, flags=flags)
    ch.nodes = [ChainNode(position=i, raw_token=t.norm, token_normalised=t.norm, node_type=t.node_type)
                for i, t in enumerate(tokenize_isnad(printed)[0].tokens)]
    return ch


A = "أحمد بن محمد عن ابن محبوب عن أبي عبد الله ع"
B = "أحمد بن محمد عن ابن محبوب رفعه عن أبي جعفر ع"
C = "علي بن إبراهيم عن أبيه عن الرضا ع"


def _assign(old, new):
    return [r for r, _ in _segment_old_chains_by_route(old, tokenize_isnad_with_route_groups(new))]


def test_p01_unmaterialized_route_owns_its_surviving_target():
    assert _assign([_legacy(A + " ح " + B, A)], B)[0] < 0


def test_p02_tahwil_parts_and_chain_gap_flags():
    raw = A + " و " + B + " ح " + B
    assert _assign([_legacy(raw, A, "tahwil"), _legacy(raw, B, "tahwil,raf")], raw) == [0, 2]
    for flag in ("raf", "mursal_opening"):
        raw = A + " و " + A.replace("عن أبي عبد", "رفعه عن أبي عبد")
        assert _assign([_legacy(raw, A, flag)], raw) == [1]


def test_p03_unmatched_ties_are_symmetric_including_equal_cardinality():
    duplicated = A + " ح " + A
    assert _assign([_legacy(A, A)], duplicated)[0] < 0
    assert all(r < 0 for r in _assign([_legacy(duplicated, A), _legacy(duplicated, A)], A + " ح " + C))
    assert _assign([_legacy(A + " ح " + C, A)], duplicated)[0] < 0


@pytest.mark.parametrize("selected,expected", [("أحمد بن محمد بن عيسى الأشعري", 1), ("محمد بن إسماعيل", 2)])
def test_glued_decision_unique_child_and_shared_stem(db, selected, expected):
    h = _report(db, _book(db), 68, K68)
    ch = Chain(hadith_id=h.id, chain_number=1, raw_isnad=K68, flags="multi_route")
    db.add(ch)
    db.flush()
    for i, name in enumerate(("محمد بن يحيى", "أحمد بن محمد بن عيسى و محمد بن إسماعيل",
                              "الفضل بن شاذان النيسابوري", "صفوان بن يحيى", "أبي الحسن الرضا ع")):
        n = ChainNode(chain_id=ch.id, position=i, raw_token=name, token_normalised=norm(name),
                      node_type=IMAM if i == 4 else NAMED)
        db.add(n)
        db.flush()
        if i not in (1, 2, 3):
            continue
        d = PersonResolutionDecision(chain_node_id=n.id, selected_person_id=_person(db, selected if i == 1 else name),
                                     decision_type="approve_current", confidence_tier="high", resolver_version="v")
        db.add(d)
        db.flush()
        db.add(PersonResolutionExternalReview(chain_node_id=n.id, decision_id=d.id, source_label="s",
                                              case_id=str(i), verdict="agree", raw_case_text="t"))
    db.commit()
    stats = rebuild_chain_index_preserving_resolutions(db, only_changed=True)
    assert stats.dropped_surviving_token_decisions == 0
    rows = db.execute(select(Chain.chain_number, ChainNode.position, PersonResolutionExternalReview.case_id)
                      .select_from(Chain).join(ChainNode).join(PersonResolutionDecision)
                      .outerjoin(PersonResolutionExternalReview,
                                 PersonResolutionDecision.id == PersonResolutionExternalReview.decision_id)).all()
    assert {(num, case) for num, _, case in rows if case} == {(expected, "1"), (2, "2"), (1, "3")}
    assert sorted(num for num, pos, _ in rows if pos == 2) == [1, 2]
    assert len(rows) == 4


def test_context_boundaries_and_idempotency(db):
    k, b = _book(db), _book(db, "71860")
    people = [_person(db, name, "masum") for name, _ in MASUMIN]
    opening = _person(db, "محمد بن يحيى")
    _report(db, k, 1, "محمد بن يحيى", "سمعت الرضا ع يقول")
    _report(db, k, 2, "وعنه عن صفوان", "قلت له")
    _report(db, k, 3, "محمد بن يحيى", "سألت أبا الحسن ع")
    _report(db, k, 4, "بهذا الإسناد", "سألته")
    _report(db, k, 5, "عنه", "قلت له", chapter="باب آخر")
    _report(db, b, 294, None, "كنز الكراجكيّ : قال أمير المؤمنين 7 : من جالس")
    _report(db, b, 295, None, "ومنه : قال رسول الله 9 : طوبى")
    _report(db, b, 296, None, "ومنه : قال لقمان لابنه")
    _report(db, b, 297, "عدة : عن علي 7 قال :", "جلوس ساعة")
    _report(db, b, 298, None, "ومنه : قال الصادق ع", volume=2)
    counts = populate_report_context_assertions(db, batch_size=1)
    assert counts["inherited_source_book"] == 2
    assert counts["previous_imam"] == 1
    assert counts["inherited_prefix"] == 1
    populate_report_context_assertions(db, source_book_ids=["11005"], batch_size=2)
    rows = list(db.scalars(select(ReportContextAssertion)))
    assert len(rows) == counts["assertions"]
    by_key = {(a.report_uid, a.assertion_kind): a for a in rows}
    assert by_key["alkafi-2", "inherited_prefix"].person_id == opening
    assert by_key["alkafi-2", "previous_imam"].person_id == people[9]
    assert by_key["alkafi-4", "inherited_chain"].inherited_person_ids_json == [opening]
    ambiguous = by_key["alkafi-3", "addressed_to"]
    assert ambiguous.person_id is None and len(ambiguous.candidate_ids_json) > 1
    for i in (295, 296):
        a = by_key[f"bihar-{i}", "inherited_source_book"]
        assert a.antecedent_uid == "bihar-294" and a.resolved_source_book_ids_json == ["15229"]
    assert db.scalar(select(ChainNode.id)) is None
    lookup = build_person_lookup(db)
    for text in ("قلت لأبي عبد الله ع", "ذكرت لأبي عبد الله ع", "قال الصادق ع"):
        assert extract_matn_opening_masum(text, lookup).person_id == people[7]
    assert extract_matn_opening_masum("رأيت الرضا ع", lookup).assertion_kind == "reported_action"
    assert extract_matn_opening_masum("قال أبو جعفر ع", lookup).candidate_ids == (people[6], people[10])


def test_ranked_fallbacks(db):
    pid = _person(db, "الحسن بن محبوب")
    grandson = _person(db, "محمد بن علي بن الحسن بن راشد")
    grandfather = _person(db, "الحسن بن راشد")
    lookup = build_person_lookup(db)
    assert resolve_surface_token(lookup, "الحسن بن محبوب السراد").person_id == pid
    assert resolve_surface_token(lookup, "الحسن بن محبوب السراد", allow_nisba_strip=False).person_id is None
    assert resolve_surface_token(lookup, "جده الحسن بن راشد", prev_person_id=grandson).person_id == grandfather
    assert resolve_surface_token(lookup, "جده الحسن بن راشد", prev_person_id=pid).person_id is None
    _person(db, "الحسن بن محبوب آخر", form="الحسن بن محبوب")
    lookup = build_person_lookup(db)
    assert resolve_surface_token(lookup, "الحسن بن محبوب السراد").person_id is None
    assert resolve_surface_token(lookup, "الحسن بن محبوب", prev_person_id=grandson,
                                 attested_edges={(grandson, pid)}).person_id == pid


def test_derivatives_cannot_enter_witness_counts_or_packing(db):
    for sbid, name in (("11005", "زرارة"), ("71860", "صفوان")):
        h = _report(db, _book(db, sbid), 1, name)
        ch = Chain(hadith_id=h.id, raw_isnad=name)
        db.add(ch)
        db.flush()
        n = ChainNode(chain_id=ch.id, position=0, raw_token=name, token_normalised=norm(name), node_type=NAMED)
        db.add(n)
        db.flush()
        db.add(MentionResolution(chain_node_id=n.id, person_id=_person(db, name), status="resolved",
                                 rank=1, resolver_version=PERSON_RESOLVER_VERSION))
    uids = ["alkafi-1", "bihar-1"]
    for sbid in ("11025", "71660", "10565", "11015", "15101"):
        sr = StagedReport(source_book_id=sbid, tier="collection", layer="primary_text", volume=1,
                          start_page=1, end_page=1, isnad_raw="سعد", matn_raw="متن", matn_norm="متن", source_url="u")
        db.add(sr)
        db.flush()
        sc = StagedChain(staged_report_id=sr.id, isnad_raw="سعد")
        db.add(sc)
        db.flush()
        db.add(StagedChainNode(staged_chain_id=sc.id, position=0, surface_form="سعد", surface_norm="سعد",
                               resolved_person_id=_person(db, "سعد"), resolution_status="resolved"))
        uids.append(f"staged-{sr.id}")
    db.commit()
    baseline = compute_witness_ledger(db, witness_ids=uids[:1])
    result = compute_witness_ledger(db, witness_ids=uids)
    assert result["total_witnesses"] == len(uids)
    for k in ("independent_witness_count", "distinct_endpoint_count", "independent_endpoint_count"):
        assert result[k] == baseline[k] == 1
    assert result["independence_metrics"]["vertex_disjoint_transmission_routes"] == baseline["independence_metrics"]["vertex_disjoint_transmission_routes"]
    assert result["independence_metrics"]["quarantined_secondary_witness_count"] == len(uids)-1
    cluster = audit_claim_cluster(db, public_ids=uids[:2], include_quarantined=True)
    assert cluster["summary"]["report_count"] == 1
    assert [r["public_id"] for r in cluster["secondary_reports"]] == ["bihar-1"]
    sweep = run_forensic_sweep(db, explicit_report_uids=uids, include_quarantined=True, include_supplemental_layers=True)
    assert sweep["summary"]["total_reports"] == 1
    assert set(sweep["secondary_report_uids"]) == set(uids[1:])


def test_rijal_attestation_excludes_derivative_sources(db):
    teacher = _person(db, "ابن محبوب")
    students = []
    for sbid in ("14036", "71860", "11025"):
        entry = RijalEntry(book_id=_book(db, sbid).id, title_raw="س", title_normalised="س",
                           canonical_name_raw="س", canonical_name_normalised="س",
                           text_raw="س", text_normalised="س")
        db.add(entry)
        db.flush()
        student = _person(db, "التلميذ " + sbid)
        db.get(Person, student).primary_entry_id = entry.id
        students.append(student)
        db.add(RijalOccurrence(entry_id=entry.id, direction="narrates_from", related_name_raw="ابن محبوب",
                               related_name_normalised="ابن محبوب", evidence_text_raw="عن ابن محبوب"))
    lookup = build_person_lookup(db)
    assert build_attested_edges(db, lookup) == {(students[0], teacher)}


def test_opt_in_index_recovery_and_staged_context(db):
    b = _book(db, "71860")
    h = _report(db, b, 86, None, "ف : قال النبي 9 : صفة العاقل")
    assert rebuild_chain_index_preserving_resolutions(db, hadith_ids=[h.id]).chains == 0
    assert rebuild_chain_index_preserving_resolutions(
        db, hadith_ids=[h.id], allow_matn_opening_recovery=True
    ).chains == 1
    assert db.scalar(select(ChainNode.node_type)) == IMAM
    pid = _person(db, "سعد")
    for i, name in enumerate(("سعد", "وبإسناده عن محمد"), 1):
        sr = StagedReport(source_book_id="15101", tier="1B", volume=1, start_page=i, end_page=i,
                          isnad_raw=name, matn_raw="متن", matn_norm="متن", metadata_json={"chapter": "باب"},
                          source_url="u")
        db.add(sr)
        db.flush()
        if i == 1:
            sc = StagedChain(staged_report_id=sr.id, isnad_raw=name)
            db.add(sc)
            db.flush()
            db.add(StagedChainNode(staged_chain_id=sc.id, position=0, surface_form=name, surface_norm=name,
                                   resolved_person_id=pid, resolution_status="resolved"))
    populate_report_context_assertions(db, source_book_ids=["15101"], batch_size=1)
    a = db.scalars(select(ReportContextAssertion)).one()
    assert a.report_uid == "staged-2" and a.antecedent_uid == "staged-1"
    assert a.inherited_person_ids_json == [pid]


def test_unresolved_opening_pronoun_without_antecedent_blocks_strict_connectivity(db):
    from eshia_research.mcp.audit import get_hadith_dossier

    b = _book(db, "10083")
    # Antecedent starts with unresolved non-narrator token, then next report opens with `عنه`
    h1 = _report(db, b, 1197, "وما رواه علي بن الحسن بن فضال", "متن ١")
    h2 = _report(db, b, 1199, "عنه عن عبد الرحمن بن أبي نجران عن عبد الله بن سنان عن أبي عبد الله عليه السلام", "متن ٢")
    rebuild_chain_index_preserving_resolutions(db, hadith_ids=[h1.id, h2.id])
    # Mark inner named narrators on h2 as resolved, leaving position-0 `عنه` unresolved
    p_abd1 = _person(db, "عبد الرحمن بن أبي نجران")
    p_abd2 = _person(db, "عبد الله بن سنان")
    p_sadiq = _person(db, "جعفر بن محمد الصادق عليه السلام", kind="masum")
    c2 = db.scalar(select(Chain).where(Chain.hadith_id == h2.id))
    for nd in db.scalars(select(ChainNode).where(ChainNode.chain_id == c2.id).order_by(ChainNode.position)):
        if nd.position == 1:
            db.add(MentionResolution(chain_node_id=nd.id, person_id=p_abd1, rank=1, status="resolved", method="t", resolver_version=PERSON_RESOLVER_VERSION))
        elif nd.position == 2:
            db.add(MentionResolution(chain_node_id=nd.id, person_id=p_abd2, rank=1, status="resolved", method="t", resolver_version=PERSON_RESOLVER_VERSION))
        elif nd.position == 3:
            db.add(MentionResolution(chain_node_id=nd.id, person_id=p_sadiq, rank=1, status="resolved", method="t", resolver_version=PERSON_RESOLVER_VERSION))
    db.flush()
    populate_report_context_assertions(db, source_book_ids=["10083"])
    dos = get_hadith_dossier(db, h2.public_id)
    mc = dos["methodology_comparison"]
    assert mc["is_formally_connected"] is False
    fw = mc["methodological_frameworks"][0]
    assert fw["result"] == "unresolved_anonymous_intermediary"
    assert any("عنه" in blk for blk in fw["blocking_links"])


def test_opening_pronoun_with_ambiguous_named_antecedent_keeps_topology_but_blocks_strict_ittisal(db):
    from eshia_research.mcp.audit import get_hadith_dossier

    b = _book(db, "11005")
    h1 = _report(db, b, 14803, "محمد عن علي بن الحكم عن أبي عبد الله عليه السلام", "متن ١")
    h2 = _report(db, b, 14804, "عنه عن ابن فضال عن أبي عبد الله عليه السلام", "متن ٢")
    rebuild_chain_index_preserving_resolutions(db, hadith_ids=[h1.id, h2.id])
    m1 = _person(db, "محمد بن يحيى")
    m2 = _person(db, "محمد بن إسماعيل")
    p_ali = _person(db, "علي بن الحكم")
    p_fad = _person(db, "الحسن بن علي بن فضال")
    p_sadiq = _person(db, "جعفر بن محمد الصادق عليه السلام", kind="masum")

    c1 = db.scalar(select(Chain).where(Chain.hadith_id == h1.id))
    for nd in db.scalars(select(ChainNode).where(ChainNode.chain_id == c1.id).order_by(ChainNode.position)):
        if nd.position == 0:
            db.add(MentionResolution(chain_node_id=nd.id, person_id=m1, rank=1, status="ambiguous", method="t", resolver_version=PERSON_RESOLVER_VERSION))
            db.add(MentionResolution(chain_node_id=nd.id, person_id=m2, rank=2, status="ambiguous", method="t", resolver_version=PERSON_RESOLVER_VERSION))
        elif nd.position == 1:
            db.add(MentionResolution(chain_node_id=nd.id, person_id=p_ali, rank=1, status="resolved", method="t", resolver_version=PERSON_RESOLVER_VERSION))
        elif nd.position == 2:
            db.add(MentionResolution(chain_node_id=nd.id, person_id=p_sadiq, rank=1, status="resolved", method="t", resolver_version=PERSON_RESOLVER_VERSION))

    c2 = db.scalar(select(Chain).where(Chain.hadith_id == h2.id))
    for nd in db.scalars(select(ChainNode).where(ChainNode.chain_id == c2.id).order_by(ChainNode.position)):
        if nd.position == 1:
            db.add(MentionResolution(chain_node_id=nd.id, person_id=p_fad, rank=1, status="resolved", method="t", resolver_version=PERSON_RESOLVER_VERSION))
        elif nd.position == 2:
            db.add(MentionResolution(chain_node_id=nd.id, person_id=p_sadiq, rank=1, status="resolved", method="t", resolver_version=PERSON_RESOLVER_VERSION))
    db.flush()
    populate_report_context_assertions(db, source_book_ids=["11005"])
    ctx_row = db.scalar(
        select(ReportContextAssertion).where(
            ReportContextAssertion.report_uid == h2.public_id,
            ReportContextAssertion.assertion_kind == "inherited_prefix",
        )
    )
    assert ctx_row is not None and ctx_row.status == "ambiguous"
    assert set(ctx_row.candidate_ids_json) == {m1, m2}

    dos = get_hadith_dossier(db, h2.public_id)
    mc = dos["methodology_comparison"]
    assert mc["is_formally_connected"] is True
    fw = mc["methodological_frameworks"][0]
    assert fw["result"] == "ambiguous_or_unidentified_link"
    assert any("عنه" in blk for blk in fw["blocking_links"])


def test_pre_v5_y_junction_with_matn_spill_preserves_both_arm_decisions(db):
    b = _book(db, "11005")
    raw = (
        "علي بن إبراهيم عن أبيه و محمد بن إسماعيل عن الفضل بن شاذان جميعا "
        "عن ابن أبي عمير عن أبي عبد الله ع في الرجل يكون له على الرجل المال فيجحده قال"
    )
    h = _report(db, b, 14574, raw, "متن")
    # Simulate pre-v5 `isnad_v1` glued single chain with trailing matn spill on Imam token
    c_old = Chain(hadith_id=h.id, chain_number=1, raw_isnad=raw, parser_version="isnad_v1", node_count=5)
    db.add(c_old)
    db.flush()
    old_specs = [
        (0, "علي بن إبراهيم", NAMED),
        (1, "أبيه و محمد بن إسماعيل", NAMED),
        (2, "الفضل بن شاذان", NAMED),
        (3, "ابن أبي عمير", NAMED),
        (4, "أبي عبد الله ع في الرجل يكون له على الرجل المال فيجحده", NAMED),
    ]
    old_nodes = []
    for pos, tok, ntype in old_specs:
        cn = ChainNode(chain_id=c_old.id, position=pos, raw_token=tok, token_normalised=norm(tok), node_type=ntype)
        db.add(cn)
        old_nodes.append(cn)
    db.flush()
    p_ali = _person(db, "علي بن إبراهيم بن هاشم")
    p_fadl = _person(db, "الفضل بن شاذان")
    p_umayr = _person(db, "محمد بن أبي عمير")
    for cn, pid in ((old_nodes[0], p_ali), (old_nodes[2], p_fadl), (old_nodes[3], p_umayr)):
        db.add(
            PersonResolutionDecision(
                chain_node_id=cn.id,
                reviewer="codex-machine-v1",
                decision_type="approve_current",
                selected_person_id=pid,
                confidence_tier="high",
                decision_summary="ok",
                resolver_version=PERSON_RESOLVER_VERSION,
            )
        )
    db.flush()

    st = rebuild_chain_index_preserving_resolutions(db, hadith_ids=[h.id], only_changed=True, commit=False)
    assert st.dropped_surviving_token_decisions == 0
    assert st.chains == 2


def test_unresolved_bi_isnadihi_without_antecedent_is_pronoun_and_disconnected(db):
    from eshia_research.mcp.audit import get_hadith_dossier

    b = _book(db, "71860")
    h = _report(db, b, 22910, "وبإسناده ، عن ابن فضال ، عن أبي عبد الله عليه السلام", "متن")
    rebuild_chain_index_preserving_resolutions(db, hadith_ids=[h.id], commit=False)
    c = db.scalar(select(Chain).where(Chain.hadith_id == h.id))
    nds = list(db.scalars(select(ChainNode).where(ChainNode.chain_id == c.id).order_by(ChainNode.position)))
    assert nds[0].node_type == "pronoun_relation"
    assert nds[0].relation_kind == "same_isnad"
    p_fad = _person(db, "الحسن بن علي بن فضال")
    p_sadiq = _person(db, "جعفر بن محمد الصادق عليه السلام", kind="masum")
    db.add(MentionResolution(chain_node_id=nds[1].id, person_id=p_fad, rank=1, status="resolved", method="t", resolver_version=PERSON_RESOLVER_VERSION))
    db.add(MentionResolution(chain_node_id=nds[2].id, person_id=p_sadiq, rank=1, status="resolved", method="t", resolver_version=PERSON_RESOLVER_VERSION))
    db.flush()
    dos = get_hadith_dossier(db, h.public_id)
    assert dos["methodology_comparison"]["is_formally_connected"] is False


@pytest.mark.parametrize(
    "qualified_isnad",
    [
        "بالإسناد المتقدم عن ثعلبة ، عن عبد الرحمن بن سلمة الحريري قال :",
        "بالإسناد المذكور عن ابن فضال عن أبي عبد الله عليه السلام",
        "وبالإسناد الأول عن ابن محبوب عن أبي جعفر عليه السلام",
        "بالأسانيد الثلاثة عن الرضا عليه السلام",
        "عنهما جميعا عن ابن فضال عن أبي عبد الله عليه السلام",
        "وعنه أيضا عن أبي عبد الله عليه السلام",
        "عنها عن أبي جعفر عليه السلام",
    ],
)
def test_qualified_backreferences_without_antecedent_are_pronouns_and_disconnected(db, qualified_isnad):
    from eshia_research.mcp.audit import get_hadith_dossier

    b = _book(db, "10083")
    h = _report(db, b, 181, qualified_isnad, "متن")
    rebuild_chain_index_preserving_resolutions(db, hadith_ids=[h.id], commit=False)
    c = db.scalar(select(Chain).where(Chain.hadith_id == h.id))
    nds = list(db.scalars(select(ChainNode).where(ChainNode.chain_id == c.id).order_by(ChainNode.position)))
    assert nds[0].node_type == "pronoun_relation"
    assert nds[0].relation_kind in ("same_isnad", "anaphora")
    for nd in nds[1:]:
        p = _person(db, nd.raw_token, kind="masum" if nd.node_type == "imam" else "individual")
        db.add(MentionResolution(chain_node_id=nd.id, person_id=p, rank=1, status="resolved", method="t", resolver_version=PERSON_RESOLVER_VERSION))
    db.flush()
    dos = get_hadith_dossier(db, h.public_id)
    assert dos["methodology_comparison"]["is_formally_connected"] is False


@pytest.mark.parametrize(
    "imam_embedded_backref",
    [
        "أقول : وروى مؤلف المزار الكبير ، عن محمد بن جعفر الرزاز بالإسناد المتقدم إلى قوله : وسلم بهذا على أبي جعفر عليه السلام ثم قال :",
        "الذكرى : نقلا عن كتاب علي بن إسماعيل الميثمي بإسناده إلى الصادق عليه السلام قال :",
    ],
)
def test_compressed_backreference_embedded_in_imam_node_is_disconnected(db, imam_embedded_backref):
    from eshia_research.mcp.audit import get_hadith_dossier

    b = _book(db, "71860")
    h = _report(db, b, 45972, imam_embedded_backref, "متن")
    rebuild_chain_index_preserving_resolutions(db, hadith_ids=[h.id], commit=False)
    c = db.scalar(select(Chain).where(Chain.hadith_id == h.id))
    for nd in db.scalars(select(ChainNode).where(ChainNode.chain_id == c.id).order_by(ChainNode.position)):
        p = _person(db, nd.raw_token[:40], kind="masum" if nd.node_type == "imam" else "individual")
        db.add(MentionResolution(chain_node_id=nd.id, person_id=p, rank=1, status="resolved", method="t", resolver_version=PERSON_RESOLVER_VERSION))
    db.flush()
    dos = get_hadith_dossier(db, h.public_id)
    assert dos["methodology_comparison"]["is_formally_connected"] is False


@pytest.mark.parametrize(
    ("sbid", "seq", "isnad_raw"),
    [
        ("71860", 21353, "ختص : بالاسنادالمتقدم عن زكريا بن آدم قال :"),
        ("71860", 22834, "نى : وبهذالاسناد ، عن البطائني ، عن أبي عبدالله 7 قال :"),
        ("71860", 8133, "أقول : في تفسير النعماني بسنده المذكور في كتاب القرآن عن الصادق 7 قال :"),
        ("71860", 37788, "ومنه: في خبر الأعمش بالسند المتقدم، عن الصادق عليه السلام قال:"),
        ("71860", 40014, "جمال الأسبوع: باسنادي إلى الكليني عن علي بن محمد، عن سهل بن زياد، عن عمر بن يزيد قال:"),
        ("71860", 27005, "وبهذا الاسناد: عن ابن عيسى، عن بعض الحضينيين، عن أبي الحسن عليه السلام"),
        ("71860", 48913, "أقول: \" وروي الصدوق في الفقيه بسند حسن، عن الحسين بن زيد، عن جعفر بن محمد، عن أبيه عليهما السلام قال:"),
        ("71860", 36475, "قرب الإسناد وكتاب المسائل: بسنديهما عن علي بن جعفر، عن أخيه عليه السلام قال:"),
        ("71860", 37381, "قرب الإسناد وكتاب المسائل: بسنديهما المتقدمين عن علي بن جعفر عن أخيه موسى عليه السلام قال:"),
        ("71860", 40354, "العيون: بثلاثة أسانيد عن الرضا عن آبائه عليهما السلام قال:"),
        ("71860", 12419, "ير : أحمد بن محمد عن الحسين بن سعيد عن محمد بن خالد عن زكريا بن عمران القمي عن هارون بن الجهم عن رجل من أصحاب أبي عبدالله 7 لم يحفظ اسمه قال :"),
        ("71860", 4737, "شى : عن مسعدة بن صدقة ، عن أبي عبدالله 7 رفعه إلى النبي (ص)"),
        ("11025", 139969, "وبالإِسنادين الأولين عن حمّاد ، عن حريز ، عن زرارة ، عن أبي جعفر عليه‌السلام"),
        ("71660", 269636, "5 الكافي، 3/ 33/ 2/ 1 التهذيب، 1/ 100/ 110/ 1 بإسناديهما المتقدمين عن أبي جعفر ع"),
        ("71660", 281182, "14 الكافي، 7/ 331/ 3/ 1 التهذيب، 10/ 256/ 47/ 1 بالإسنادين عن أبي عبد اللَّه ع‌"),
        ("13244", 334185, "(1) مهج الدعوات: (بإسناد تقدّم ص 233) عن عبد اللّه بن سلمان الفارسي، عن أبيه- في حديث"),
        ("71664", 317612, "/55 - مُحَمَّدُ بْنُ عَلِيِّ بْنِ بَابَوَيْهِ،فِي كِتَابِ(النُّصُوصِ عَلَى الْأَئِمَّةِ الاِثْنَيْ عَشَرَ(عَلَيْهِمُ السَّلاَمُ):بِإِسْنَادِهِ،عَنْ عُمَرَ بْنِ الْخَطَّابِ،قَالَ"),
        ("71860", 3533, "فر : بإ سناده عن جابر بن عبدالله الانصاري قال :"),
        ("71860", 44981, "كامل الزيارة: الكليني، عن عدة من أصحابنا منهم أحمد بن إدريس ومحمد بن يحيى، عن العمركي، عن يحيى وكان خادما لأبي جعفر الثاني عليه السلام، عن بعض أصحابنا رفعه إلى محمد بن علي بن الحسين عليه السلام قال:"),
        ("71860", 46809, "قرب الإسناد: هارون عن ابن صدقة عن الصادق عن أبيه عليهما السلام يرفعه قال:"),
        ("11015", 173284, "وعن عبيد الله بن أبي عبد الله ، في إسناد له ، عن أبي عبد الله ( عليه السلام )"),
        ("16045", 352218, "وعن الطبري بإسناده له من عباد ، عن علي عليه‌السلام"),
        ("16066", 354949, "الطبري باسناده له عن عباد عن علي ( ع )"),
        ("27049", 215149, "عن محمد بن أحمد ، عن يوسف بن إسماعيل بإسناده له قال"),
        ("10565", 222181, "967 (15) - وعنه 145 - عن أبيه عن حمزة بن عبد الله عن جميل بن دراج عن عبد الله بن مسكان عن أبي عمرو الكليني (الكلبي - ئل)"),
        ("10565", 223664, "2454 (14) وعنه 427 - عن أبيه عن القاسم بن محمد عن الحسين ابن أبي العلاء قال سئلت ابا عبد الله (عليه السلام) عن الوضوء بعد الطعام فقال"),
        ("27788", 393355, "زيارة أخرى له عليه‌السلام من كتاب الأنوار ، وقيل : ان الخضر عليه‌السلام زار بها.\nوبالاسناد عن يوسف الكناسي وعن معاوية بن عمار جميعا عن أبي عبد الله عليه‌السلام"),
        ("10565", 240786, "4314 (12) الكامل 11 - حدثني محمد بن يعقوب قال حدثني عدة من أصحابنا منهم أحمد بن إدريس ومحمد بن يحيى عن العمركي بن علي عن يحيى وكان خادما لابي جعفر الثاني عليه السلام عن بعض أصحابنا رفعه إلى محمد بن علي بن الحسين عليهما السلام قال"),
        ("86827", 375255, "حَدَّثَنِي مُحَمَّدُ بْنُ يَعْقُوبَ قَالَ حَدَّثَنِي عِدَّةٌ مِنْ أَصْحَابِنَا مِنْهُمْ أَحْمَدُ بْنُ إِدْرِيسَ وَ مُحَمَّدُ بْنُ يَحْيَى عَنِ الْعَمْرَكِيِّ بْنِ عَلِيٍّ عَنْ يَحْيَى وَ كَانَ خَادِماً لِأَبِي جَعْفَرٍ الثَّانِي ع عَنْ بَعْضِ أَصْحَابِنَا رَفَعَهُ إِلَى مُحَمَّدِ بْنِ عَلِيِّ بْنِ الْحُسَيْنِ ع قَالَ"),
        ("11025", 152195, "جعفر بن محمد بن قولويه في ( المزار ) ، عن محمد بن\nيعقوب ، عن عدة من أصحابنا منهم أحمد بن إدريس ومحمد بن يحيى ، عن العمركي بن علي ، عن يحيى ، وكان خادما لأبي جعفر الثاني عليه‌السلام رفعه عن محمد بن علي بن الحسين عليهما‌السلام"),
        ("10565", 239512, "3023 (1) كا 285 - محمد بن يحيى عن حمد ان - 1 - بن سليمان عن الحسن بن علي بن الوليد رفعه عن أبي عبد الله عليه السلام"),
        ("13244", 334047, "*** 3- من بعض كتب المناقب: روي في المراسيل"),
        ("13244", 334124, "(2) مقتل الحسين (عليه السّلام) للخوارزمي: و روي في المراسيل:\nأنّ الحسن و الحسين (عليهما السّلام) كانا يكتبان"),
        ("11015", 175713, "وفيه روى لي بعض الثقات ، عن الشيخ الفاضل الشيخ جعفر البحريني ، أنه رأى في بعض مؤلفات أصحابنا الإمامية ، أنه روى مرسلاً عن الصادق ( عليه السلام )"),
        ("10565", 227074, "872 (3) الذكرى 146 - وفى مرفوع أحمد بن حماد عن أبي عبد الله عليه السلام"),
        ("11025", 153118, "وفي ( معاني الأخبار ) عن أبيه ، عن سعد بن عبدالله ، عن أحمد بن أبي عبدالله ، عن أبيه ـ في حديث مرفوع إلى النبي ( صلّى الله عليه وآله )"),
        ("10565", 244096, "2348 (64) معاني الاخبار 260 - حدثنا أبي - رحمه الله - قال:\nحدثنا سعد بن عبد الله، عن أحمد ابن أبي عبد الله، عن أبيه في حديث مرفوع إلى النبي صلى الله عليه وآله وسلم"),
        ("15257", 379910, "حدثنا أبي ـ رحمه‌الله ـ قال : حدثنا سعد بن عبد الله ، عن أحمد بن أبي عبد الله ، عن أبيه في حديث مرفوع إلى النبي صلى‌الله‌عليه‌وآله"),
        ("15253", 206820, "() - محاسن الأخلاق: عن محمد بن خالد البرقي في حديث مرفوع إلى النبي: (صلى الله عليه وآله) قال جبرئيل إلى النبي (صلى الله عليه وآله): فقال: يا رسول الله"),
        ("27197", 392519, "حذف الاسناد فيه عن جابر بن سمرة العامري"),
        ("27197", 392521, "الاسناد عن جابر الجعفي ، عن أبي جعفر محمّد بن علي ، عن أبيه عن جده"),
        ("27197", 392522, "الاسناد قال : حدثنا يحيى بن سابق ، عن أبي حازم"),
        ("27197", 392523, "الاسناد عن محمّد بن أبي حمزة ، عن أبيه"),
        ("11005", 1827, "عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ وَ مُحَمَّدُ بْنُ إِسْمَاعِيلَ عَنِ الْفَضْلِ بْنِ شَاذَانَ جَمِيعاً عَنِ ابْنِ أَبِي عُمَيْرٍ عَنْ إِبْرَاهِيمَ بْنِ عَبْدِ الْحَمِيدِ عَنْ قَيْسٍ أَبِي إِسْمَاعِيلَ وَ ذَكَرَ أَنَّهُ لَا بَأْسَ بِهِ مِنْ أَصْحَابِنَا رَفَعَهُ قَالَ:"),
        ("11005", 2384, "مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنْ مُحَمَّدِ بْنِ الْحَسَنِ الْأَشْعَرِيِّ عَنْ بَعْضِ مَشَايِخِهِ عَنْ إِدْرِيسَ بْنِ عَبْدِ اللَّهِ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ"),
        ("11005", 13385, "الْفَضْلُ عَنِ ابْنِ مَحْبُوبٍ عَنْ سَعْدِ بْنِ أَبِي خَلَفٍ عَنْ بَعْضِ أَصْحَابِ أَبِي عَبْدِ اللَّهِ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ:"),
        ("10083", 7273, "محمد بن علي بن محبوب عن أحمد بن محمد عن ابن محبوب عن هشام بن سالم عن بعض أصحاب ابي عبد الله عن ابي عبد الله عليه‌السلام"),
        ("71405", 314057, "و عن أبيه ; قال: حدثني سعد بن عبد اللّه عن أحمد بن محمّد بن عيسى، عن الحسين بن سعيد"),
        ("71664", 317574, "/17 - وَ عَنْهُ،قَالَ:أَخْبَرَنَا جَمَاعَةٌ،عَنْ أَبِي الْمُفَضَّلِ"),
        ("71664", 321745, "/3607 - وَ عَنْهُ:عَنْ أَحْمَدَ بْنِ إِدْرِيسَ،عَنْ مُحَمَّدِ بْنِ عَبْدِ الْجَبَّارِ،عَنْ صَفْوَانَ بْنِ يَحْيَى،قَالَ: سَأَلَنِي أَبُو قُرَّةَ الْمُحَدِّثُ أَنْ أُدْخِلَهُ عَلَى أَبِي الْحَسَنِ الرِّضَا(عَلَيْهِ السَّلاَمُ)"),
        ("10083", 69, "محمد بن أحمد بن يحيى عن ابراهيم بن هاشم أو غيره عن صفوان عن أبي الحسن الرضا عليه‌السلام"),
        ("11005", 6608, "أَحْمَدُ بْنُ مُحَمَّدٍ عَنْ عَلِيِّ بْنِ الْحُسَيْنِ عَنْ مُحَمَّدِ بْنِ عِيسَى عَنْ أَيُّوبَ بْنِ يَقْطِينٍ أَوْ غَيْرِهِ عَنْهُمْ ع‌"),
        ("11005", 1698, "مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عِيسَى قَالَ أَخْبَرَنِي يَحْيَى بْنُ سُلَيْمٍ الطَّائِفِيُّ قَالَ أَخْبَرَنِي عَمْرُو بْنُ شِمْرٍ الْيَمَانِيُّ يَرْفَعُ الْحَدِيثَ إِلَى عَلِيٍّ ع قَالَ"),
        ("71860", 4798, "مع : أبي ، عن سعد ، عن القاسم بن محمد ، عن سليمان بن داود يرفع الحديث قال :"),
        ("71664", 324049, "/5591 - وَ مِنْ تَفْسِيرِ الثَّعْلَبِيِّ:يَرْفَعُ الْإِسْنَادَ إِلَى جَابِرٍ،عَنْ أَبِي جَعْفَرٍ(عَلَيْهِ السَّلاَمُ)،قَالَ"),
        ("71860", 41474, "التمحيص: عن عمار بن مروان، عن بعض ولد أبي عبد الله عليه السلام قال:"),
        ("11015", 171266, "وعن عمار بن مروان ، عن بعض ولد أبي عبد الله ( عليه السلام )"),
        ("71860", 21431, "ير : محمد بن عيسى ، عن قارن ، عن رجل كان رضيع أبي جعفر 7 قال :"),
        ("71860", 28409, "المحاسن: عن ابن يزيد، عن ابن محبوب، عن محمد بن سليمان، عن رجلين عن أبي بصير قال:"),
        ("27041", 213826, "عن شريك بن عبد الله ، عن شيخ ، عن أمه"),
        ("11015", 186630, "(١٧٧٢٤) ٢ ـ وعن سليمان الخوري ، عن شيخ مدائني ، عن زرارة ، عن أبي جعفر ( عليه السلام )"),
        ("11005", 10389, "عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ خَالِدٍ عَنْ مُحَمَّدِ بْنِ إِسْمَاعِيلَ بْنِ بَزِيعٍ عَنْ إِبْرَاهِيمَ بْنِ مِهْزَمٍ عَنْ إِبْرَاهِيمَ الْكَرْخِيِّ عَنْ ثِقَةٍ حَدَّثَهُ مِنْ أَصْحَابِنَا قَالَ:"),
        ("11005", 12454, "عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنِ ابْنِ مَحْبُوبٍ عَنْ يُونُسَ بْنِ يَعْقُوبَ قَالَ حَدَّثَنِي مَنْ أَثِقُ بِهِ‌"),
        ("71860", 21837, "غط : الشلمغاني قال : حدثني الثقة ، عن إبراهيم بن إدريس قال :"),
        ("11025", 155526, "وعن هشام ، عن الثقة ، عن أبي عبد الله ( عليه السلام )"),
        ("71576", 207427, "ورواه في العلل عن أبيه عن سعد عن محمد بن الحسين ببقية السند إلا"),
        ("71576", 207983, "وعن ابيه ومحمد بن موسى بن المتوكل عن علي بن الحسين السعد ابادي عن احمد بن ابي عبد الله - ببقية السند والمتن الا"),
        ("11005", 1797, "عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ خَالِدٍ عَنْ إِسْمَاعِيلَ بْنِ مِهْرَانَ عَنْ سَيْفِ بْنِ عَمِيرَةَ قَالَ حَدَّثَنِي مَنْ سَمِعَ أَبَا عَبْدِ اللَّهِ ع"),
        ("11005", 3938, "أَحْمَدُ بْنُ إِدْرِيسَ عَنْ مُحَمَّدِ بْنِ أَحْمَدَ عَنْ مُحَمَّدِ بْنِ عِيسَى عَنْ يُونُسَ قَالَ: أَخْبَرَنِي مَنْ رَأَى أَبَا الْحَسَنِ ع"),
        ("11005", 7865, "عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ سَهْلِ بْنِ زِيَادٍ عَنْ عَلِيِّ بْنِ أَسْبَاطٍ عَنْ مَوْلًى لِأَبِي عَبْدِ اللَّهِ ع قَالَ:"),
        ("11005", 7174, "عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ أَبِي عَبْدِ اللَّهِ عَنِ ابْنِ فَضَّالٍ عَنْ رِجَالٍ شَتَّى عَنْ أَبِي جَعْفَرٍ ع قَالَ"),
        ("11005", 8844, "عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ رِجَالِهِ ذَكَرَهُ قَالَ:"),
        ("71860", 802, "لى : ابن مسرور ، عن ابن عامر ، عن معلى ، عن ابن أسباط ، عن جعفربن سماعة ، عن غيرواحد ، عن زرارة بن أعين قال :"),
        ("10083", 8224, "أحمد بن ابي عبد الله عن غيرو احد من اصحابه عن علي ابن اسباط عن حسين بن خارجة عن ميسر بن عبد العزيز قال :"),
        ("71860", 30988, "الحسين بن سعيد أو النوادر: فضالة عن ابن عميرة، عن علي بن المغيرة، عن أخ له قال:"),
        ("71860", 33466, "المحاسن: ابن عيسى، عن عدة رفعوا إلى أبي عبد الله عليه السلام قال:"),
        ("11005", 4974, "مُحَمَّدُ بْنُ يَحْيَى بِإِسْنَادٍ لَهُ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ:"),
        ("10083", 5945, "سعد بن عبد الله عن أحمد بن محمد عن أحمد بن محمد ابن ابي نصر باسناد له عن أحدهما عليهما‌السلام قال :"),
    ],
)
def test_compressed_sanad_and_bi_isnadin_lahu_variants_block_formal_connectivity(db, sbid, seq, isnad_raw):
    from eshia_research.api.routes_books import _staged_chain_items
    from eshia_research.isnad.topology import assess_chain_topology
    from eshia_research.library_rechain import rechain_staged_books_in_place
    from eshia_research.mcp.audit import get_hadith_dossier

    b = _book(db, sbid)
    if sbid not in {"11005", "11021", "10083", "11002", "71860"}:
        sr = StagedReport(
            id=seq,
            source_book_id=sbid,
            tier="collection",
            layer="primary_text",
            volume=1,
            start_page=1,
            end_page=1,
            isnad_raw=isnad_raw,
            matn_raw="متن",
            matn_norm="متن",
            source_url="u",
        )
        db.add(sr)
        db.flush()
        rechain_staged_books_in_place(db, source_book_ids=[sbid], commit=False)
        citems = _staged_chain_items(db, sr)
        top = assess_chain_topology(citems)
        assert top.is_formally_connected is False
        assert len(top.branch_assessments[0].gaps) >= 1
        return

    h = _report(db, b, seq, isnad_raw, "متن")
    db.flush()
    rebuild_chain_index_preserving_resolutions(db, hadith_ids=[h.id], commit=False)
    c = db.scalar(select(Chain).where(Chain.hadith_id == h.id))
    nds = list(db.scalars(select(ChainNode).where(ChainNode.chain_id == c.id).order_by(ChainNode.position)))
    for nd in nds:
        if nd.node_type in ("named_narrator", "imam"):
            p = _person(db, nd.raw_token[:40], kind="masum" if nd.node_type == "imam" else "individual")
            db.add(MentionResolution(chain_node_id=nd.id, person_id=p, rank=1, status="resolved", method="t", resolver_version=PERSON_RESOLVER_VERSION))
    db.flush()
    dos = get_hadith_dossier(db, h.public_id)
    mc = dos["methodology_comparison"]
    assert mc["is_formally_connected"] is False
    fw = mc["methodological_frameworks"][0]
    assert fw["result"] == "unresolved_anonymous_intermediary"
    assert len(fw["blocking_links"]) >= 1
    if seq == 5945:
        assert any(norm("باسناد له") == norm(nd.raw_token) and nd.node_type == "unknown_person" for nd in nds)


def test_raw_isnad_recovers_omitted_bi_isnadin_lahu_on_legacy_rows():
    from eshia_research.isnad.topology import assess_chain_topology

    legacy_chain = {
        "raw_isnad": "سعد بن عبد الله عن أحمد بن محمد عن أحمد بن محمد ابن ابي نصر باسناد له عن أحدهما عليهما‌السلام قال :",
        "flags": [],
        "nodes": [
            {"raw_token": "سعد بن عبد الله", "node_type": "named_narrator", "effective_resolution": {"status": "resolved", "confident": True}},
            {"raw_token": "احمد بن محمد", "node_type": "named_narrator", "effective_resolution": {"status": "resolved", "confident": True}},
            {"raw_token": "احمد بن محمد ابن ابی نصر", "node_type": "named_narrator", "effective_resolution": {"status": "resolved", "confident": True}},
            {"raw_token": "احدهما علیهما السلام", "node_type": "imam", "effective_resolution": {"status": "unresolved", "confident": False}},
        ],
    }
    res = assess_chain_topology([legacy_chain])
    assert res.is_formally_connected is False
    assert any(g.reason == "omitted_or_anonymous_link" for g in res.branch_assessments[0].gaps)


def test_al_sindi_nisba_and_rajul_salih_imam_title_are_not_falsely_disconnected():
    from eshia_research.isnad.topology import assess_chain_topology

    chains = [
        {
            "raw_isnad": "عن أبي الفرج أبان بن محمد المعروف بالسندي عن رجل صالح عليه السلام قال سمعت يقول لا يحتمله ملك مقرب ولا نبي مرسل ثم رفعه الله إلى السماء :",
            "flags": [],
            "nodes": [
                {"raw_token": "أبان بن محمد المعروف بالسندي", "node_type": "named_narrator", "effective_resolution": {"status": "resolved", "confident": True}},
                {"raw_token": "رجل صالح عليه السلام", "node_type": "imam", "effective_resolution": {"status": "resolved", "confident": True}},
            ],
        }
    ]
    res = assess_chain_topology(chains)
    assert res.is_formally_connected is True

    from eshia_research.isnad.tokenizer import tokenize_isnad
    yuqalu_chains = tokenize_isnad("الحسين بن محمد الأشعري قال حدثني شيخ من أصحابنا يقال له عبد الله بن رزين عن أبي عبد الله ع")
    assert any(t.norm == norm("عبد الله بن رزين") and t.node_type == "named_narrator" for t in yuqalu_chains[0].tokens)
    assert assess_chain_topology(yuqalu_chains).is_formally_connected is True


def test_cartesian_unknown_reclassification_preserves_co_imam_reviews_alkafi_2728(db):
    from eshia_research.models import PersonResolutionExternalReview

    b = _book(db, "11005")
    raw = "عَلِيُّ بْنُ مُحَمَّدٍ عَنْ صَالِحِ بْنِ أَبِي حَمَّادٍ عَنِ ابْنِ أَبِي عُمَيْرٍ وَ ابْنِ فَضَّالٍ عَنْ رِجَالٍ شَتَّى عَنْ أَبِي جَعْفَرٍ وَ أَبِي عَبْدِ اللَّهِ ع"
    h = _report(db, b, 2728, raw, "متن")
    p_salih = _person(db, "صالح بن أبي حماد")
    p_umayr = _person(db, "محمد بن أبي عمير")
    p_sadiq = _person(db, "جعفر بن محمد الصادق عليه السلام", kind="masum")

    legacy_chains = [
        [("علي بن محمد", NAMED), ("صالح بن أبي حماد", NAMED), ("ابن أبي عمير", NAMED), ("رجال شتى", NAMED), ("أبي جعفر", NAMED)],
        [("علي بن محمد", NAMED), ("صالح بن أبي حماد", NAMED), ("ابن أبي عمير", NAMED), ("رجال شتى", NAMED), ("أبي عبد الله ع", "imam")],
        [("علي بن محمد", NAMED), ("صالح بن أبي حماد", NAMED), ("ابن فضال", NAMED), ("رجال شتى", NAMED), ("أبي جعفر", NAMED)],
        [("علي بن محمد", NAMED), ("صالح بن أبي حماد", NAMED), ("ابن فضال", NAMED), ("رجال شتى", NAMED), ("أبي عبد الله ع", "imam")],
    ]
    for cnum, specs in enumerate(legacy_chains, start=1):
        ch = Chain(hadith_id=h.id, chain_number=cnum, raw_isnad=raw, parser_version="isnad_v1", node_count=5, flags="co_narrator_expanded,expanded")
        db.add(ch)
        db.flush()
        nodes = []
        for pos, (tok, ntype) in enumerate(specs):
            cn = ChainNode(chain_id=ch.id, position=pos, raw_token=tok, token_normalised=norm(tok), node_type=ntype)
            db.add(cn)
            nodes.append(cn)
        db.flush()
        db.add(PersonResolutionDecision(chain_node_id=nodes[1].id, reviewer="codex-machine-v1", decision_type="approve_current", selected_person_id=p_salih, confidence_tier="high", decision_summary="ok", resolver_version=PERSON_RESOLVER_VERSION))
        if cnum in (1, 2):
            d2 = PersonResolutionDecision(chain_node_id=nodes[2].id, reviewer="codex-admin-external-v1", decision_type="approve_external_override", selected_person_id=p_umayr, confidence_tier="high", decision_summary="ok", resolver_version=PERSON_RESOLVER_VERSION)
            db.add(d2)
            db.flush()
            db.add(PersonResolutionExternalReview(chain_node_id=nodes[2].id, decision_id=d2.id, source_label="ext", case_id=f"c{cnum}:pos2", verdict="override", matched_person_id=p_umayr, raw_case_text="t"))
        d3 = PersonResolutionDecision(chain_node_id=nodes[3].id, reviewer="codex-admin-external-v1", decision_type="keep_ambiguous", selected_person_id=None, confidence_tier="low", decision_summary="anon", resolver_version=PERSON_RESOLVER_VERSION)
        db.add(d3)
        db.flush()
        db.add(PersonResolutionExternalReview(chain_node_id=nodes[3].id, decision_id=d3.id, source_label="ext", case_id=f"c{cnum}:pos3", verdict="ambiguous", matched_person_id=None, raw_case_text="t"))
        if cnum in (1, 3):
            d4 = PersonResolutionDecision(chain_node_id=nodes[4].id, reviewer="codex-admin-external-v1", decision_type="keep_ambiguous", selected_person_id=None, confidence_tier="low", decision_summary="baqir", resolver_version=PERSON_RESOLVER_VERSION)
            db.add(d4)
            db.flush()
            db.add(PersonResolutionExternalReview(chain_node_id=nodes[4].id, decision_id=d4.id, source_label="ext", case_id=f"c{cnum}:pos4", verdict="ambiguous", matched_person_id=None, raw_case_text="t"))
        else:
            db.add(PersonResolutionDecision(chain_node_id=nodes[4].id, reviewer="codex-machine-v1", decision_type="approve_current", selected_person_id=p_sadiq, confidence_tier="high", decision_summary="ok", resolver_version=PERSON_RESOLVER_VERSION))
    db.flush()

    st = rebuild_chain_index_preserving_resolutions(db, hadith_ids=[h.id], only_changed=True, commit=False)
    assert st.dropped_surviving_token_decisions == 0
    assert st.retired_obsolete_token_decisions == 5

    # Also verify kilahuma stripping without unknown reclassification (alkafi-8208) preserves both co-narrators
    raw2 = "عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنِ الْوَشَّاءِ عَنْ مُحَمَّدِ بْنِ حُمْرَانَ وَ جَمِيلِ بْنِ دَرَّاجٍ كِلَاهُمَا عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ:"
    h2 = _report(db, b, 8208, raw2, "متن")
    p_humran = _person(db, "محمد بن حمران")
    p_jamil = _person(db, "جميل بن دراج")
    for cnum, co_tok, co_pid in ((1, "محمد بن حمران", p_humran), (2, "جميل بن دراج كلاهما", p_jamil)):
        ch2 = Chain(hadith_id=h2.id, chain_number=cnum, raw_isnad=raw2, parser_version="isnad_v1", node_count=5, flags="co_narrator_expanded,expanded")
        db.add(ch2)
        db.flush()
        n_list = []
        for pos, (tok, ntype) in enumerate([
            ("عدة من أصحابنا", "collective_phrase"),
            ("أحمد بن محمد", NAMED),
            ("الوشاء", NAMED),
            (co_tok, NAMED),
            ("أبي عبد الله ع", "imam"),
        ]):
            cn = ChainNode(chain_id=ch2.id, position=pos, raw_token=tok, token_normalised=norm(tok), node_type=ntype)
            db.add(cn)
            n_list.append(cn)
        db.flush()
        db.add(PersonResolutionDecision(chain_node_id=n_list[3].id, reviewer="codex-machine-v1", decision_type="approve_current", selected_person_id=co_pid, confidence_tier="high", decision_summary="ok", resolver_version=PERSON_RESOLVER_VERSION))
    db.flush()
    st2 = rebuild_chain_index_preserving_resolutions(db, hadith_ids=[h2.id], only_changed=True, commit=False)
    assert st2.dropped_surviving_token_decisions == 0


def test_father_resolution_covers_masum_pillars_eulogies_and_cited_compilers(db):
    from eshia_research.rijal.identity_links import same_person_clusters
    from eshia_research.rijal.person_resolver import build_person_lookup
    from eshia_research.stage2_extract import (
        _build_stage2_pillar_context,
        _resolve_node_against_persons,
        clean_kin_pronoun_token,
    )

    p_ali_imam = _person(db, "علي بن أبي طالب أمير المؤمنين عليه السلام", kind="masum")
    p_husayn = _person(db, "الحسين بن علي سيد الشهداء عليه السلام", kind="masum")
    p_sajjad = _person(db, "علي بن الحسين زين العابدين عليه السلام", kind="masum")
    p_baqir = _person(db, "محمد بن علي الباقر عليه السلام", kind="masum")
    p_sadiq = _person(db, "جعفر بن محمد الصادق عليه السلام", kind="masum")
    p_kazim = _person(db, "موسى بن جعفر الكاظم عليه السلام", kind="masum")
    p_ismail = _person(db, "إسماعيل بن موسى بن جعفر")
    p_musa_ism = _person(db, "موسى بن إسماعيل بن موسى بن جعفر")
    p_ibrahim = _person(db, "إبراهيم بن هاشم أبو إسحاق القمي")
    p_ali_ibrahim = _person(db, "علي بن إبراهيم بن هاشم")
    p_ali_bab = _person(db, "علي بن الحسين بن موسى بن بابويه")
    p_barqi_sr = _person(db, "محمد بن خالد البرقي")
    p_barqi_jr = _person(db, "البرقي")
    db.flush()

    clusters = same_person_clusters(db)
    lookup = build_person_lookup(db)
    pctx = _build_stage2_pillar_context(db, clusters, strict=False, lookup=lookup)

    # 1. Eulogy & variant cleaning on father tokens
    assert clean_kin_pronoun_token(norm("أبيه (رحمه الله)")) == "father"
    assert clean_kin_pronoun_token(norm("أبيه - خ")) == "father"
    assert clean_kin_pronoun_token(norm("أبي رضي الله عنه")) == "speaker_father"

    # 2. Ali b. Ibrahim -> abihi (with manuscript variant tag) = Ibrahim b. Hashim
    pid1, st1, _, rule1, gap1, _ = _resolve_node_against_persons(
        norm("أبيه خ"), "pronoun_relation", "father", p_ali_ibrahim, 1, "10565", lookup, clusters, pctx
    )
    assert st1 == "resolved" and pid1 == p_ibrahim and not gap1

    # 3. Al-Barqi -> abihi = Muhammad b. Khalid al-Barqi
    pid2, st2, _, _, gap2, _ = _resolve_node_against_persons(
        norm("أبيه"), "pronoun_relation", "father", p_barqi_jr, 1, "10083", lookup, clusters, pctx
    )
    assert st2 == "resolved" and pid2 == p_barqi_sr and not gap2

    # 4. Bihar pos-0 `أبي` and `أبيه` citing al-Saduq (`10107` 'Ilal) = 'Ali b. al-Husayn b. Babawayh
    for pos0_tok in ("أبي", "أبيه"):
        pid3, st3, _, rule3, gap3, _ = _resolve_node_against_persons(
            norm(pos0_tok), "pronoun_relation", "father", None, 0, "71860", lookup, clusters, pctx, cited_sources=["10107"]
        )
        assert st3 == "resolved" and pid3 == p_ali_bab and rule3 == "cited_compiler_father_scope" and not gap3

    # 5. Ja'fariyyat Alid chain: Musa b. Isma'il -> abihi (Isma'il) -> abihi (al-Kazim) -> jaddihi Ja'far b. Muhammad (al-Sadiq) -> abihi (al-Baqir)
    f_ism, _, _, _, _, _ = _resolve_node_against_persons(
        norm("أبيه"), "pronoun_relation", "father", p_musa_ism, 1, "71525", lookup, clusters, pctx
    )
    assert f_ism == p_ismail
    f_kaz, _, _, _, _, _ = _resolve_node_against_persons(
        norm("أبيه"), "pronoun_relation", "father", f_ism, 2, "71525", lookup, clusters, pctx
    )
    assert f_kaz == p_kazim
    f_sad, _, _, r_app, _, _ = _resolve_node_against_persons(
        norm("جده جعفر بن محمد"), "named_narrator", None, f_kaz, 3, "71525", lookup, clusters, pctx
    )
    assert f_sad == p_sadiq and r_app == "kin_apposition"
    f_baq, _, _, _, _, _ = _resolve_node_against_persons(
        norm("أبيه"), "pronoun_relation", "father", f_sad, 4, "71525", lookup, clusters, pctx
    )
    assert f_baq == p_baqir
    f_saj, _, _, _, _, _ = _resolve_node_against_persons(
        norm("جده علي بن الحسين"), "named_narrator", None, f_baq, 5, "71525", lookup, clusters, pctx
    )
    assert f_saj == p_sajjad
    f_hus, _, _, _, _, _ = _resolve_node_against_persons(
        norm("أبيه"), "pronoun_relation", "father", f_saj, 6, "71525", lookup, clusters, pctx
    )
    assert f_hus == p_husayn
    f_ali, _, _, _, _, _ = _resolve_node_against_persons(
        norm("أبيه"), "pronoun_relation", "father", f_hus, 7, "71525", lookup, clusters, pctx
    )
    assert f_ali == p_ali_imam










