"""Scholar v5 track B: gap links, branch splitting, topology, safe rebuild."""

import json
import os
from pathlib import Path
import re

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from eshia_research.isnad.indexer import (
    rebuild_chain_index_preserving_resolutions,
)
from eshia_research.isnad.tokenizer import IMAM, NAMED, UNKNOWN, tokenize_isnad
from eshia_research.isnad.topology import assess_chain_topology
from eshia_research.models import (
    Base,
    Book,
    Chain,
    ChainNode,
    Hadith,
    HadithSplitReview,
    MentionResolution,
    Person,
    PersonResolutionDecision,
    PersonResolutionExternalReview,
)
from eshia_research.normalise import normalise_arabic_persian as norm
from eshia_research.normalise import strip_diacritics

_PACK = Path("docs/audits/regression_pack_20261229/gaps.json")


def _gap_cases() -> list[dict]:
    """The audit pack sits in the repo root; USUL16_REPO_ROOT points elsewhere."""
    here = Path(__file__).resolve()
    roots = list(here.parents)
    if override := os.environ.get("USUL16_REPO_ROOT"):
        roots.insert(0, Path(override))
    for root in roots:
        if (root / _PACK).exists():
            return json.loads((root / _PACK).read_text(encoding="utf8"))
    return []


GAP_CASES = _gap_cases()


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", norm(strip_diacritics(text)))


def _surfaces(chain) -> list[str]:
    return [t.raw for t in chain.tokens]


def _named(chain) -> list[str]:
    return [t.raw for t in chain.tokens if t.node_type == NAMED]


# --- gap links --------------------------------------------------------------
@pytest.mark.skipif(not GAP_CASES, reason="audit regression pack not present")
def test_no_audited_case_absorbs_a_gap_marker_and_every_case_stays_disconnected():
    assert len(GAP_CASES) == 103
    for case in GAP_CASES:
        chains = tokenize_isnad(case["raw_isnad"])
        for chain in chains:
            for name in _named(chain):
                assert not re.search("عمن|رفعه$", _squash(name)), (case["uid"], name)
        assert assess_chain_topology(chains).is_formally_connected is False, case["uid"]


@pytest.mark.parametrize(
    "construction,kind",
    [
        ("عمن حدثه", "anonymous_person"),
        ("عمن أخبره", "anonymous_person"),
        ("عمن ذكره", "anonymous_person"),
        ("عَمَّنْ رَوَاهُ", "anonymous_person"),
        ("عمن حدثنا", "anonymous_person"),
        ("عمن سمعه", "anonymous_person"),
        ("عمن روى", "anonymous_person"),
        ("عمن حدثه ممن يوثق به", "anonymous_person"),
        ("عن من ذكره", "anonymous_person"),
        ("عمن ذكره من أصحابنا", "anonymous_person"),
        ("عمن سمع", "anonymous_person"),
        ("رفعه", "omitted_intermediary_raf"),
        ("يرفعه", "omitted_intermediary_raf"),
        ("رفعه إلى", "omitted_intermediary_raf"),
        ("مرسلا", "omitted_intermediary_raf"),
        ("مرفوعا", "omitted_intermediary_raf"),
    ],
)
def test_gap_construction_is_its_own_link(construction, kind):
    link = "" if construction.endswith("إلى") else "عن "
    raw = f"محمد بن يحيى عن محمد بن علي {construction} {link}أبي عبد الله ع قال"
    (chain,) = tokenize_isnad(raw)
    assert _named(chain) == [norm("محمد بن يحيى"), norm("محمد بن علي")]
    assert [t.node_type for t in chain.tokens] == [NAMED, NAMED, UNKNOWN, IMAM]
    assert chain.tokens[2].relation_kind == kind


@pytest.mark.parametrize("tail", ["رفعه", "رفعه قال:", "مرسلا"])
def test_terminal_raising_word_is_split_off(tail):
    (chain,) = tokenize_isnad(f"علي بن محمد عن بعض أصحابه {tail}")
    assert _surfaces(chain)[-1] == norm(tail.split()[0])
    assert chain.tokens[-1].relation_kind == "omitted_intermediary_raf"


def test_named_haddathahu_without_amman_is_not_a_gap():
    chains = tokenize_isnad("أحمد بن محمد حدثه زرارة عن أبي عبد الله ع")
    assert _named(chains[0]) == [norm("أحمد بن محمد"), norm("زرارة")]
    assert assess_chain_topology(chains).is_formally_connected is True


def test_raising_word_in_matn_after_the_imam_is_not_a_gap():
    chains = tokenize_isnad("محمد بن يحيى عن أبي عبد الله ع قال من رفعه الله مرسلا")
    assert assess_chain_topology(chains).is_formally_connected is True


def test_disjunctive_gap_after_imam_is_disconnected():
    raw = (
        "محمد بن يحيى عن أحمد بن محمد عن عبد الله الحجال عن حماد بن عثمان "
        "عن أبي عبد الله ع أو عمن ذكره عن أبي عبد الله ع قال:"
    )
    chains = tokenize_isnad(raw)
    assert "disjunctive_gap_doubt" in chains[0].flags
    assert assess_chain_topology(chains).is_formally_connected is False


# --- branches ---------------------------------------------------------------
_TWO_ROUTES = (
    "أَبُو عَلِيٍّ الْأَشْعَرِيُّ عَنْ بَعْضِ أَصْحَابِنَا عَنْ جَعْفَرِ بْنِ عَنْبَسَةَ "
    "عَنْ عَبَّادِ بْنِ زِيَادٍ الْأَسَدِيِّ عَنْ عَمْرِو بْنِ أَبِي الْمِقْدَامِ عَنْ أَبِي "
    "جَعْفَرٍ ع وَ أَحْمَدُ بْنُ مُحَمَّدٍ الْعَاصِمِيُّ عَمَّنْ حَدَّثَهُ عَنْ مُعَلَّى بْنِ "
    "مُحَمَّدٍ الْبَصْرِيِّ عَنْ عَلِيِّ بْنِ حَسَّانَ عَنْ عَبْدِ الرَّحْمَنِ بْنِ كَثِيرٍ "
    "عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ:"
)


def test_route_restarting_after_an_imam_is_not_spliced():
    first, second = tokenize_isnad(_TWO_ROUTES)
    assert _surfaces(first)[-2:] == [norm("عمرو بن أبي المقدام"), norm("أبي جعفر ع")]
    assert _surfaces(second) == [
        norm(x)
        for x in (
            "أحمد بن محمد العاصمي", "عمن حدثه", "معلى بن محمد البصري",
            "علي بن حسان", "عبد الرحمن بن كثير", "أبي عبد الله ع",
        )
    ]
    assessment = assess_chain_topology([first, second])
    assert [e["reporter"] for e in assessment.branch_endpoints] == [
        norm("عمرو بن أبي المقدام"),
        norm("عبد الرحمن بن كثير"),
    ]


@pytest.mark.parametrize("uid", ["alkafi-10144", "alkafi-10252"])
@pytest.mark.skipif(not GAP_CASES, reason="audit regression pack not present")
def test_audited_two_route_reports(uid):
    raw = next(c["raw_isnad"] for c in GAP_CASES if c["uid"] == uid)
    chains = tokenize_isnad(raw)
    assert len(chains) == 2
    for chain in chains:
        joined = " ".join(_surfaces(chain))
        assert not (norm("المقدام") in joined and norm("العاصمي") in joined)


def test_co_imams_are_alternatives_not_a_second_route():
    chains = tokenize_isnad("جميل عن زرارة عن أبي جعفر و أبي عبد الله ع")
    assert [_named(c) for c in chains] == [[norm("جميل"), norm("زرارة")]] * 2


def test_converging_routes_after_a_full_stop_are_left_linear():
    chains = tokenize_isnad(
        "محمد بن يحيى عن أحمد بن محمد . وعلي بن إبراهيم عن أبيه جميعا "
        "عن ابن محبوب عن أبي عبد الله ع"
    )
    assert len(chains) == 1
    assert "multi_route" in chains[0].flags


# --- topology ---------------------------------------------------------------
def _assess(raw):
    return assess_chain_topology(tokenize_isnad(raw))


def test_zero_chains_is_indeterminate_and_retired_is_not_applicable():
    empty = assess_chain_topology([])
    assert (empty.overall_state, empty.is_formally_connected) == ("indeterminate", None)
    assert not empty.all_connected
    retired = assess_chain_topology([], is_retired_fragment=True)
    assert (retired.overall_state, retired.is_formally_connected) == ("not_applicable", None)


def test_mursal_premise_needs_the_immediately_preceding_transmitter():
    later = _assess(
        "حميد بن زياد عن الحسن بن محمد عن صفوان عن عبد الرحمن بن الحجاج "
        "عمن حدثه عن أبي عبد الله ع"
    )
    (gap,) = later.branch_assessments[0].gaps
    assert gap.preceding_transmitter == norm("عبد الرحمن بن الحجاج")
    assert gap.mursal_exception_narrator is None
    direct = _assess("علي عن ابن أبي عمير عن بعض أصحابنا عن أبي عبد الله ع")
    (gap,) = direct.branch_assessments[0].gaps
    assert gap.mursal_exception_narrator == norm("ابن أبي عمير")
    assert direct.is_formally_connected is False


def test_legacy_glued_rows_give_the_same_answer_on_plain_dicts():
    def node(surface, phrase="عن", node_type=NAMED):
        return {"raw_token": surface, "transmission_phrase": phrase, "node_type": node_type}

    chain = {
        "flags": None,
        "nodes": [
            node("صفوان", None),
            node("عبد الرحمن بن الحجاج عمن"),
            node("عن ابی عبد الله ع", "حدثه", IMAM),
        ],
    }
    (gap,) = assess_chain_topology([chain]).branch_assessments[0].gaps
    assert gap.mursal_exception_narrator is None


@pytest.mark.parametrize(
    "surface", ["رجل", "خاله", "عمه", "بعض أصحابنا", "غير واحد", "رجل من أصحابنا"]
)
def test_unnamed_surfaces_disconnect(surface):
    assert _assess(f"محمد بن يحيى عن {surface} عن أبي عبد الله ع").is_formally_connected is False


def test_defined_idda_and_appositive_kin_stay_connected():
    assert _assess("عدة من أصحابنا عن سهل بن زياد عن أبي عبد الله ع").is_formally_connected
    assert _assess("علي عن عمه يعقوب بن سالم عن أبي عبد الله ع").is_formally_connected


def test_one_connected_branch_carries_the_report_but_not_all_connected():
    assessment = _assess(
        "محمد بن يحيى عن أحمد بن محمد عن أبي جعفر ع و علي بن إبراهيم عن رجل "
        "عن أبي عبد الله ع"
    )
    assert assessment.is_formally_connected is True
    assert not assessment.all_connected
    assert assessment.state_counts == {"connected": 1, "disconnected": 1}


def test_chain_flag_alone_disconnects():
    chain = {"flags": "compressed_isnad", "nodes": [{"raw_token": "زرارة", "node_type": NAMED}]}
    assert assess_chain_topology([chain]).is_formally_connected is False


# --- resolution-preserving rebuild ------------------------------------------
def _db_with_legacy_chain(isnad: str, nodes: list[tuple]) -> tuple[Session, Hadith]:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = Session(engine)
    book = Book(source_book_id="11005", title_original="k", title_normalised="k", source_url="u")
    db.add(book)
    db.flush()
    hadith = Hadith(
        public_id="t-1", book_id=book.id, sequence_in_book=1, sequence_in_page=1,
        page_start=1, page_end=1, full_text_raw=isnad, full_text_normalised=norm(isnad),
        isnad_raw=isnad, matn_raw="m", matn_normalised="m", source_url="u",
    )
    db.add(hadith)
    db.flush()
    chain = Chain(hadith_id=hadith.id, raw_isnad=isnad)
    db.add(chain)
    db.flush()
    for position, (surface, node_type, person_id) in enumerate(nodes):
        node = ChainNode(
            chain_id=chain.id, position=position, raw_token=surface,
            token_normalised=norm(surface), node_type=node_type,
        )
        db.add(node)
        db.flush()
        if person_id is None:
            continue
        db.add(Person(id=person_id, canonical_name_ar=surface, canonical_name_norm=norm(surface)))
        db.add(MentionResolution(
            chain_node_id=node.id, person_id=person_id, status="resolved",
            resolver_version="v",
        ))
        decision = PersonResolutionDecision(
            chain_node_id=node.id, selected_person_id=person_id,
            decision_type="approve_current", confidence_tier="high", resolver_version="v",
        )
        db.add(decision)
        db.flush()
        db.add(PersonResolutionExternalReview(
            chain_node_id=node.id, decision_id=decision.id, case_id="c", source_label="s",
            verdict="agree", raw_case_text="t",
        ))
    db.commit()
    return db, hadith


def _resolved(db: Session) -> list[tuple[str, str, int]]:
    return [
        (node.raw_token, node.node_type, claim.person_id)
        for claim, node in db.execute(
            select(MentionResolution, ChainNode).join(
                ChainNode, ChainNode.id == MentionResolution.chain_node_id
            )
        )
    ]


def test_rebuild_moves_a_glued_resolution_to_the_name_and_never_to_the_gap():
    db, _ = _db_with_legacy_chain(
        "صفوان عن عبد الرحمان بن الحجاج عمن حدثه عن أبي عبد الله ع",
        [
            ("صفوان", NAMED, 1),
            ("عبد الرحمان بن الحجاج عمن", NAMED, 2),
            ("عن أبي عبد الله ع", IMAM, None),
        ],
    )
    stats = rebuild_chain_index_preserving_resolutions(db)
    assert sorted(_resolved(db)) == sorted(
        [(norm("صفوان"), NAMED, 1), (norm("عبد الرحمان بن الحجاج"), NAMED, 2)]
    )
    assert (stats.preserved_nodes, stats.dropped_claim_nodes) == (2, 0)
    review = db.scalars(select(PersonResolutionExternalReview)).first()
    decision = db.get(PersonResolutionDecision, review.decision_id)
    assert decision.chain_node_id == review.chain_node_id


def test_rebuild_drops_an_ambiguous_claim_instead_of_guessing():
    db, _ = _db_with_legacy_chain(
        "زرارة عن أبي عبد الله ع",
        [("زرارة", NAMED, 1), ("أبي عبد الله ع", IMAM, None)],
    )
    # A second chain resolving the same context to someone else.
    other = Chain(hadith_id=1, chain_number=2, raw_isnad="x")
    db.add(other)
    db.flush()
    node = ChainNode(
        chain_id=other.id, position=0, raw_token="زرارة",
        token_normalised=norm("زرارة"), node_type=NAMED,
    )
    db.add_all([node, Person(id=9, canonical_name_ar="x", canonical_name_norm="x")])
    db.flush()
    db.add(MentionResolution(
        chain_node_id=node.id, person_id=9, status="resolved", resolver_version="v"
    ))
    db.commit()
    stats = rebuild_chain_index_preserving_resolutions(db)
    assert _resolved(db) == []
    assert stats.dropped_claim_nodes == 2


def test_rebuild_reads_the_approved_split():
    db, hadith = _db_with_legacy_chain("زرارة", [])
    db.add(HadithSplitReview(
        hadith_id=hadith.id, review_status="approved",
        approved_isnad_raw="محمد بن مسلم عن أبي جعفر ع",
    ))
    db.commit()
    rebuild_chain_index_preserving_resolutions(db, hadith_ids=[hadith.id])
    assert [n.raw_token for n in db.scalars(select(ChainNode).order_by(ChainNode.position))] == [
        norm("محمد بن مسلم"), norm("أبي جعفر ع"),
    ]


def test_rebuild_preserves_decision_when_right_neighbour_was_imam_matn_spill():
    """Reproduces alkafi-14437: Ibrahim b. 'Abd al-Hamid before repaired Imam spill keeps its decision."""
    raw = "ابن أبي عمير عن إبراهيم بن عبد الحميد عن أبي عبد الله ع في شاهدين شهدا على امرأة قال"
    db, _ = _db_with_legacy_chain(
        raw,
        [
            ("ابن أبي عمير", NAMED, 9985),
            ("إبراهيم بن عبد الحميد", NAMED, 191),
            ("أبي عبد الله ع في شاهدين شهدا على امرأة", NAMED, None),
        ],
    )
    # Attach an obsolete needs_external_review decision on the old matn-spill node too
    spill_node = db.scalar(select(ChainNode).where(ChainNode.position == 2))
    db.add(PersonResolutionDecision(
        chain_node_id=spill_node.id, selected_person_id=None,
        decision_type="needs_external_review", confidence_tier="low", resolver_version="v",
    ))
    db.commit()

    stats = rebuild_chain_index_preserving_resolutions(db)
    assert stats.dropped_surviving_token_decisions == 0
    assert stats.retired_obsolete_token_decisions == 1
    decs = {
        (cn.token_normalised, d.selected_person_id)
        for d, cn in db.execute(
            select(PersonResolutionDecision, ChainNode).join(ChainNode, ChainNode.id == PersonResolutionDecision.chain_node_id)
        )
    }
    assert (norm("ابن أبي عمير"), 9985) in decs
    assert (norm("إبراهيم بن عبد الحميد"), 191) in decs


def test_rebuild_unions_distinct_reviewers_on_expanded_chains():
    """Two distinct reviewers agreeing on the same target across expanded branches must both survive."""
    db, hadith = _db_with_legacy_chain(
        "زرارة عن أبي عبد الله ع",
        [("زرارة", NAMED, 1), ("أبي عبد الله ع", IMAM, None)],
    )
    ch2 = Chain(hadith_id=hadith.id, chain_number=2, raw_isnad=hadith.isnad_raw)
    db.add(ch2)
    db.flush()
    n2 = ChainNode(chain_id=ch2.id, position=0, raw_token="زرارة", token_normalised=norm("زرارة"), node_type=NAMED)
    db.add(n2)
    db.flush()
    d2 = PersonResolutionDecision(
        chain_node_id=n2.id, selected_person_id=1,
        decision_type="approve_current", confidence_tier="high",
        reviewer="second-independent-reviewer", resolver_version="v",
    )
    db.add(d2)
    db.flush()
    db.add(PersonResolutionExternalReview(
        chain_node_id=n2.id, decision_id=d2.id, case_id="c2", source_label="s2",
        verdict="agree", raw_case_text="t2",
    ))
    db.commit()

    stats = rebuild_chain_index_preserving_resolutions(db)
    assert stats.dropped_surviving_token_decisions == 0
    reviewers = {d.reviewer for d in db.scalars(select(PersonResolutionDecision))}
    assert "second-independent-reviewer" in reviewers and len(reviewers) == 2
    ext_cases = {r.case_id for r in db.scalars(select(PersonResolutionExternalReview))}
    assert ext_cases == {"c", "c2"}


def test_imam_only_and_single_node_missing_terminal_disconnect():
    assert assess_chain_topology([{"flags": None, "nodes": [{"raw_token": "جعفر بن محمد ع", "node_type": IMAM}]}]).is_formally_connected is False
    assert assess_chain_topology([{"flags": "no_imam_terminal", "nodes": [{"raw_token": "عمرو بن أبي المقدام", "node_type": NAMED}]}]).is_formally_connected is False


def test_qala_kulayni_haddathani_preserves_full_chain_while_bare_qala_imam_stays_direct():
    """Reproduces alkafi-3795 vs Faqih direct opening: transmission verbs after قال keep full chain."""
    kafi_3795 = "قال أبو جعفر محمد بن يعقوب الكليني رحمه الله حدثني علي بن إبراهيم بن هاشم عن أبيه عن النوفلي عن السكوني عن أبي عبد الله ع قال"
    chs = tokenize_isnad(kafi_3795)
    assert len(chs) == 1
    assert len(chs[0].tokens) == 6
    assert chs[0].tokens[-1].node_type == IMAM
    assert [t.node_type for t in chs[0].tokens[:-1]] == [NAMED, NAMED, "pronoun_relation", NAMED, NAMED]

    bare_imam = "قال الصادق عليه السلام :"
    chs_bare = tokenize_isnad(bare_imam)
    assert len(chs_bare) == 1 and [t.node_type for t in chs_bare[0].tokens] == [IMAM]


def test_post_imam_single_word_narrator_starts_second_branch():
    """Reproduces alkafi-10968 / alkafi-5798: single-word narrator after `ع و` starts branch 2."""
    raw = "صفوان عن عبد الله بن مسكان عن محمد بن مسلم عن أبي جعفر ع و صفوان عن عنبسة بن مصعب عن سماعة عن أبي عبد الله ع قال"
    chs = tokenize_isnad(raw)
    assert len(chs) == 2
    assert [t.raw for t in chs[0].tokens] == [norm("صفوان"), norm("عبد الله بن مسكان"), norm("محمد بن مسلم"), norm("أبي جعفر ع")]
    assert [t.raw for t in chs[1].tokens] == [norm("صفوان"), norm("عنبسة بن مصعب"), norm("سماعة"), norm("أبي عبد الله ع")]


def test_co_imam_cartesian_sibling_never_shadows_admin_override_or_nulls_decision_id():
    """Reproduces alkafi-439: co-Imam branch where `أبي جعفر` becomes IMAM keeps `بريد -> 1669` override and non-null decision_id."""
    from eshia_research.rijal.effective_resolution import ADMIN_REVIEWER

    raw = "مروان بن مسلم عن بريد عن أبي جعفر و أبي عبد الله ع"
    db, hadith = _db_with_legacy_chain(
        raw,
        [("مروان بن مسلم", NAMED, 12184), ("بريد", NAMED, 1676), ("أبي جعفر", NAMED, None)],
    )
    # Upgrade Chain 1's بريد to an external admin override -> 1669
    db.add(Person(id=1669, canonical_name_ar="بريد بن معاوية", canonical_name_norm=norm("بريد بن معاوية")))
    b_node1 = db.scalar(select(ChainNode).where(ChainNode.position == 1))
    d_admin = PersonResolutionDecision(
        chain_node_id=b_node1.id, selected_person_id=1669,
        decision_type="approve_external_override", confidence_tier="high",
        reviewer=ADMIN_REVIEWER, resolver_version="v",
    )
    db.add(d_admin)
    db.flush()
    db.add(PersonResolutionExternalReview(
        chain_node_id=b_node1.id, decision_id=d_admin.id, case_id="alkafi-439:b",
        source_label="ext", verdict="approve_current", matched_person_id=1669, raw_case_text="t",
    ))

    # Add Cartesian sibling Chain 2 ending in IMAM (`أبي عبد الله ع`) with only machine `needs_external_review`
    ch2 = Chain(hadith_id=hadith.id, chain_number=2, raw_isnad=raw)
    db.add(ch2)
    db.flush()
    n_m2 = ChainNode(chain_id=ch2.id, position=0, raw_token="مروان بن مسلم", token_normalised=norm("مروان بن مسلم"), node_type=NAMED)
    n_b2 = ChainNode(chain_id=ch2.id, position=1, raw_token="بريد", token_normalised=norm("بريد"), node_type=NAMED)
    n_i2 = ChainNode(chain_id=ch2.id, position=2, raw_token="أبي عبد الله ع", token_normalised=norm("أبي عبد الله ع"), node_type=IMAM)
    db.add_all([n_m2, n_b2, n_i2])
    db.flush()
    db.add(MentionResolution(chain_node_id=n_b2.id, person_id=1676, status="resolved", resolver_version="v"))
    db.add(PersonResolutionDecision(
        chain_node_id=n_b2.id, selected_person_id=None,
        decision_type="needs_external_review", confidence_tier="low",
        reviewer="codex-machine-v1", resolver_version="v",
    ))
    db.commit()

    stats = rebuild_chain_index_preserving_resolutions(db)
    assert stats.dropped_surviving_token_decisions == 0
    burayd_nodes = list(db.scalars(select(ChainNode).where(ChainNode.token_normalised == norm("بريد"))))
    assert len(burayd_nodes) == 2
    for bn in burayd_nodes:
        admin_dec = db.scalar(
            select(PersonResolutionDecision).where(
                PersonResolutionDecision.chain_node_id == bn.id,
                PersonResolutionDecision.reviewer == ADMIN_REVIEWER,
            )
        )
        assert admin_dec is not None and admin_dec.selected_person_id == 1669
    null_rev_links = list(
        db.scalars(select(PersonResolutionExternalReview).where(PersonResolutionExternalReview.decision_id.is_(None)))
    )
    assert null_rev_links == []


def test_fts_shadow_swap_rejects_count_mismatch(monkeypatch):
    """If shadow FTS population produces fewer rows than eligible hadiths, live FTS stays untouched."""
    from sqlalchemy import text
    import pytest
    from eshia_research.fts import FTS_HADITHS_TABLE, rebuild_fts_indexes

    db, _ = _db_with_legacy_chain("زرارة عن أبي عبد الله ع", [("زرارة", NAMED, 1), ("أبي عبد الله ع", IMAM, None)])
    rebuild_fts_indexes(db, tables=[FTS_HADITHS_TABLE], commit=True)
    assert db.execute(text(f"SELECT count(*) FROM {FTS_HADITHS_TABLE}")).scalar() == 1

    orig_exec = db.execute

    def sabotaged_execute(stmt, *args, **kwargs):
        sql = str(stmt)
        if "INSERT INTO hadiths_fts__building" in sql:
            return orig_exec(text("SELECT 1"))
        return orig_exec(stmt, *args, **kwargs)

    monkeypatch.setattr(db, "execute", sabotaged_execute)
    with pytest.raises(RuntimeError, match="Shadow FTS rebuild row-count mismatch"):
        rebuild_fts_indexes(db, tables=[FTS_HADITHS_TABLE], commit=True)
    monkeypatch.undo()
    assert db.execute(text(f"SELECT count(*) FROM {FTS_HADITHS_TABLE}")).scalar() == 1


def test_repeated_pronoun_and_repeated_name_in_chain_never_spread_across_positions():
    """Opus P1-A: alkafi-3563 (`أبيه` twice) and alkafi-14581 (`محمد بن يحيى` twice) never leak pos 0/1 to pos 2/3."""
    raw = "علي بن إبراهيم عن أبيه عن علي بن معبد عن أبيه عمن ذكره عن أبي عبد الله ع"
    db, _ = _db_with_legacy_chain(
        raw,
        [
            ("علي بن إبراهيم", NAMED, 7781),
            ("أبيه", "pronoun_relation", 332),
            ("علي بن معبد", NAMED, 8481),
            ("أبيه عمن ذكره", NAMED, None),
            ("أبي عبد الله ع", IMAM, 15601),
        ],
    )
    unresolved_node = db.scalar(select(ChainNode).where(ChainNode.position == 3))
    db.add(PersonResolutionDecision(
        chain_node_id=unresolved_node.id, selected_person_id=None,
        decision_type="needs_external_review", confidence_tier="low",
        reviewer="codex-machine-v1", resolver_version="v",
    ))
    db.add(MentionResolution(
        chain_node_id=unresolved_node.id, person_id=None, rank=1, status="unresolved", resolver_version="v",
    ))
    db.commit()

    stats = rebuild_chain_index_preserving_resolutions(db)
    assert stats.dropped_surviving_token_decisions == 0
    abihi_nodes = list(
        db.scalars(select(ChainNode).where(ChainNode.token_normalised == norm("أبيه")).order_by(ChainNode.position))
    )
    assert len(abihi_nodes) == 2
    d_pos1 = db.scalar(select(PersonResolutionDecision).where(PersonResolutionDecision.chain_node_id == abihi_nodes[0].id))
    d_pos3 = db.scalar(select(PersonResolutionDecision).where(PersonResolutionDecision.chain_node_id == abihi_nodes[1].id))
    assert d_pos1 is not None and d_pos1.selected_person_id == 332
    assert d_pos3 is None or d_pos3.selected_person_id is None


def test_merged_bundles_never_create_duplicate_rank1_or_duplicate_resolved_mentions():
    """Opus P1-B: _merge_claim_bundles re-ranks sequentially and demotes secondary resolved rows."""
    from eshia_research.isnad.indexer import _merge_claim_bundles

    b1 = (
        {"canonical_narrator_id": 11741},
        [
            [
                {"id": 1, "person_id": 11741, "rank": 1, "status": "resolved", "resolver_version": "v"},
                {"id": 2, "person_id": 11736, "rank": 2, "status": "ambiguous", "resolver_version": "v"},
            ],
            [],
            [],
            [],
        ],
    )
    b2 = (
        {"canonical_narrator_id": 11736},
        [
            [
                {"id": 3, "person_id": 11736, "rank": 1, "status": "resolved", "resolver_version": "v"},
                {"id": 4, "person_id": None, "rank": 1, "status": "unresolved", "resolver_version": "v"},
            ],
            [],
            [],
            [],
        ],
    )
    _, (merged_m, _, _, _) = _merge_claim_bundles(b1, b2)
    rank1_rows = [m for m in merged_m if m["rank"] == 1]
    resolved_rows = [m for m in merged_m if m["status"] == "resolved"]
    assert len(rank1_rows) == 1 and rank1_rows[0]["person_id"] == 11741
    assert len(resolved_rows) == 1 and resolved_rows[0]["person_id"] == 11741
    assert all(m["person_id"] is not None for m in merged_m)


def test_two_independent_namesake_branches_preserve_via_right_neighbour_or_abort_never_quarantine():
    """Astra P0-1: two independent `أحمد بن محمد` branches (901 vs 860) never silently escape via quarantine."""
    from eshia_research.rijal.effective_resolution import ADMIN_REVIEWER

    # Case A: Branch 2 loses left neighbor (`عمن ذكره` becomes GAP) -> symmetric R neighbor preserves 860!
    raw_a = "أحمد بن محمد عن ابن محبوب عن أبي عبد الله ع و عمن ذكره عن أحمد بن محمد عن علي بن الحكم عن أبي عبد الله ع"
    db_a, hadith_a = _db_with_legacy_chain(
        raw_a,
        [("أحمد بن محمد", NAMED, 901), ("ابن محبوب", NAMED, 3063), ("أبي عبد الله ع", IMAM, None)],
    )
    db_a.add_all([
        Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")),
        Person(id=8000, canonical_name_ar="علي بن الحكم", canonical_name_norm=norm("علي بن الحكم")),
    ])
    ch2_a = Chain(hadith_id=hadith_a.id, chain_number=2, raw_isnad=raw_a)
    db_a.add(ch2_a)
    db_a.flush()
    n_gap_old = ChainNode(chain_id=ch2_a.id, position=0, raw_token="عمن ذكره", token_normalised=norm("عمن ذكره"), node_type=NAMED)
    n_ahm2 = ChainNode(chain_id=ch2_a.id, position=1, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
    n_ali = ChainNode(chain_id=ch2_a.id, position=2, raw_token="علي بن الحكم", token_normalised=norm("علي بن الحكم"), node_type=NAMED)
    n_imam2 = ChainNode(chain_id=ch2_a.id, position=3, raw_token="أبي عبد الله ع", token_normalised=norm("أبي عبد الله ع"), node_type=IMAM)
    db_a.add_all([n_gap_old, n_ahm2, n_ali, n_imam2])
    db_a.flush()
    d2_a = PersonResolutionDecision(
        chain_node_id=n_ahm2.id, selected_person_id=860,
        decision_type="approve_external_override", confidence_tier="high",
        reviewer=ADMIN_REVIEWER, resolver_version="v",
    )
    db_a.add(d2_a)
    db_a.flush()
    db_a.add(PersonResolutionExternalReview(
        chain_node_id=n_ahm2.id, decision_id=d2_a.id, case_id="b2:860",
        source_label="ext", verdict="approve_current", matched_person_id=860, raw_case_text="t",
    ))
    db_a.commit()

    stats_a = rebuild_chain_index_preserving_resolutions(db_a)
    assert stats_a.dropped_surviving_token_decisions == 0
    assert stats_a.quarantined_conflicting_decisions == 0
    ahmad_pids = {
        d.selected_person_id
        for d, cn in db_a.execute(
            select(PersonResolutionDecision, ChainNode).join(ChainNode, ChainNode.id == PersonResolutionDecision.chain_node_id)
        )
        if cn.token_normalised == norm("أحمد بن محمد")
    }
    assert ahmad_pids == {901, 860}

    # Case B: Branch 2 loses BOTH neighbors (`عمن ذكره` left AND `رفعه` right) -> refuses to guess AND sets dropped_surviving_token_decisions > 0!
    raw_b = "أحمد بن محمد عن ابن محبوب عن أبي عبد الله ع و عمن ذكره عن أحمد بن محمد رفعه عن أبي عبد الله ع"
    db_b, hadith_b = _db_with_legacy_chain(
        raw_b,
        [("أحمد بن محمد", NAMED, 901), ("ابن محبوب", NAMED, 3063), ("أبي عبد الله ع", IMAM, None)],
    )
    db_b.add(Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")))
    ch2_b = Chain(hadith_id=hadith_b.id, chain_number=2, raw_isnad=raw_b)
    db_b.add(ch2_b)
    db_b.flush()
    nb0 = ChainNode(chain_id=ch2_b.id, position=0, raw_token="عمن ذكره", token_normalised=norm("عمن ذكره"), node_type=NAMED)
    nb1 = ChainNode(chain_id=ch2_b.id, position=1, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
    nb2 = ChainNode(chain_id=ch2_b.id, position=2, raw_token="رفعه", token_normalised=norm("رفعه"), node_type=NAMED)
    nb3 = ChainNode(chain_id=ch2_b.id, position=3, raw_token="أبي عبد الله ع", token_normalised=norm("أبي عبد الله ع"), node_type=IMAM)
    db_b.add_all([nb0, nb1, nb2, nb3])
    db_b.flush()
    d2_b = PersonResolutionDecision(
        chain_node_id=nb1.id, selected_person_id=860,
        decision_type="approve_external_override", confidence_tier="high",
        reviewer=ADMIN_REVIEWER, resolver_version="v",
    )
    db_b.add(d2_b)
    db_b.flush()
    db_b.add(PersonResolutionExternalReview(
        chain_node_id=nb1.id, decision_id=d2_b.id, case_id="b2b:860",
        source_label="ext", verdict="approve_current", matched_person_id=860, raw_case_text="t",
    ))
    db_b.commit()

    stats_b = rebuild_chain_index_preserving_resolutions(db_b)
    assert stats_b.quarantined_conflicting_decisions == 0
    assert stats_b.dropped_surviving_token_decisions >= 2


def test_migration_reset_from_snapshot_restores_original_live_values_on_subsequent_abort(tmp_path, monkeypatch):
    """Astra P0-2: if migration aborts after --reset-from-snapshot, live DB restores original pre-reset values."""
    import importlib.util
    from pathlib import Path
    import sqlite3
    import pytest
    from eshia_research.fts import FTS_HADITHS_TABLE, rebuild_fts_indexes
    from eshia_research.models import Base

    spec = importlib.util.spec_from_file_location(
        "apply_scholar_v5_db_migration",
        Path(__file__).resolve().parents[1] / "scripts" / "apply_scholar_v5_db_migration.py",
    )
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)

    live_path = tmp_path / "live.sqlite"
    snap_path = tmp_path / "snap.sqlite"
    for p, note_marker in ((live_path, "ORIGINAL_LIVE_DECISION"), (snap_path, "SNAPSHOT_DECISION")):
        eng = create_engine(f"sqlite:///{p.as_posix()}", future=True)
        Base.metadata.create_all(eng)
        with Session(eng) as s:
            bk = Book(id=1, source_book_id="11005", title_original="k", title_normalised="k", source_url="u")
            hd = Hadith(
                id=1, public_id="t-1", book_id=1, sequence_in_book=1, sequence_in_page=1,
                page_start=1, page_end=1,
                full_text_raw="زرارة عن أبي عبد الله ع قال نعم",
                full_text_normalised=norm("زرارة عن أبي عبد الله ع قال نعم"),
                isnad_raw="زرارة عن أبي عبد الله ع", matn_raw="نعم", matn_normalised="نعم",
                source_url="u",
            )
            pr = Person(id=1, canonical_name_ar="زرارة", canonical_name_norm=norm("زرارة"))
            ch = Chain(id=1, hadith_id=1, chain_number=1, raw_isnad="زرارة عن أبي عبد الله ع")
            cn = ChainNode(id=1, chain_id=1, position=0, raw_token="زرارة", token_normalised=norm("زرارة"), node_type=NAMED)
            dec = PersonResolutionDecision(
                id=1, chain_node_id=1, selected_person_id=1,
                decision_type="approve_current", confidence_tier="high",
                reviewer=note_marker, resolver_version="v",
            )
            s.add_all([bk, hd, pr, ch, cn, dec])
            s.commit()
            rebuild_fts_indexes(s, tables=[FTS_HADITHS_TABLE], commit=True)
        eng.dispose()

    def forced_abort(*_a, **_kw):
        raise RuntimeError("Forced abort after snapshot reset")

    monkeypatch.setattr(mig, "build_tabaqat", forced_abort)
    with pytest.raises(RuntimeError, match="Forced abort after snapshot reset"):
        mig.run_migration(live_path, backup_dir=tmp_path / "bkp", reset_from_snapshot=snap_path)

    conn = sqlite3.connect(str(live_path))
    try:
        surviving_reviewer = conn.execute("SELECT reviewer FROM person_resolution_decisions").fetchall()
    finally:
        conn.close()
    assert surviving_reviewer == [("ORIGINAL_LIVE_DECISION",)]

    # Astra Round-5 P0-2a: KeyboardInterrupt during step 4 ALSO restores ORIGINAL_LIVE_DECISION
    def forced_kb_interrupt(*_a, **_kw):
        raise KeyboardInterrupt("Simulated operator Ctrl-C")

    monkeypatch.setattr(mig, "build_tabaqat", forced_kb_interrupt)
    with pytest.raises(KeyboardInterrupt, match="Simulated operator Ctrl-C"):
        mig.run_migration(live_path, backup_dir=tmp_path / "bkp2", reset_from_snapshot=snap_path)
    conn = sqlite3.connect(str(live_path))
    try:
        assert conn.execute("SELECT reviewer FROM person_resolution_decisions").fetchall() == [("ORIGINAL_LIVE_DECISION",)]
    finally:
        conn.close()

    # Astra Round-5 P0-2b: Session-factory failure immediately after reset ALSO restores ORIGINAL_LIVE_DECISION
    monkeypatch.undo()
    orig_make_sf = mig._make_bound_session_factory
    calls = {"n": 0}

    def failing_first_sf(p):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("Session factory init failure right after reset")
        return orig_make_sf(p)

    monkeypatch.setattr(mig, "_make_bound_session_factory", failing_first_sf)
    with pytest.raises(RuntimeError, match="Session factory init failure right after reset"):
        mig.run_migration(live_path, backup_dir=tmp_path / "bkp3", reset_from_snapshot=snap_path)
    conn = sqlite3.connect(str(live_path))
    try:
        assert conn.execute("SELECT reviewer FROM person_resolution_decisions").fetchall() == [("ORIGINAL_LIVE_DECISION",)]
    finally:
        conn.close()


def test_collective_roster_ranks_2_3_4_never_promote_to_rank1_while_1_2_3_preserves_rank1():
    """Opus Round-5 P1: `عدة من أصحابنا` stored at ranks 2,3,4 gains no rank=1 on merge, while 1,2,3 keeps rank=1."""
    from eshia_research.isnad.indexer import _merge_claim_bundles

    coll_bundle = (
        {"canonical_narrator_id": None},
        [
            [
                {"id": 10, "person_id": 7781, "rank": 2, "status": "via_collective", "resolver_version": "v"},
                {"id": 11, "person_id": 11961, "rank": 3, "status": "via_collective", "resolver_version": "v"},
                {"id": 12, "person_id": 8362, "rank": 4, "status": "via_collective", "resolver_version": "v"},
            ],
            [],
            [],
            [],
        ],
    )
    _, (merged_coll, _, _, _) = _merge_claim_bundles(coll_bundle, coll_bundle)
    assert [m["rank"] for m in merged_coll] == [2, 3, 4]
    assert all(m["rank"] != 1 for m in merged_coll)
    assert all(m["status"] == "via_collective" for m in merged_coll)

    rank1_bundle = (
        {"canonical_narrator_id": 7781},
        [
            [
                {"id": 20, "person_id": 7781, "rank": 1, "status": "via_collective", "resolver_version": "v"},
                {"id": 21, "person_id": 11961, "rank": 2, "status": "via_collective", "resolver_version": "v"},
                {"id": 22, "person_id": 8362, "rank": 3, "status": "via_collective", "resolver_version": "v"},
            ],
            [],
            [],
            [],
        ],
    )
    _, (merged_r1, _, _, _) = _merge_claim_bundles(rank1_bundle, rank1_bundle)
    assert [m["rank"] for m in merged_r1] == [1, 2, 3]
    assert sum(1 for m in merged_r1 if m["rank"] == 1) == 1


def test_same_position_namesakes_on_independent_branches_keep_distinct_effective_graph_identities():
    """Astra Round-5 P0-1: pos-0 `أحمد بن محمد -> ابن محبوب (901)` vs `أحمد بن محمد -> علي بن الحكم (admin 860)` keep 901 and 860 in load_graph_nodes."""
    from eshia_research.isnad.tokenizer import PRONOUN
    from eshia_research.rijal.effective_resolution import ADMIN_REVIEWER, load_graph_nodes

    raw = "أحمد بن محمد عن ابن محبوب عن أبي عبد الله ع و أحمد بن محمد عن علي بن الحكم رفعه عن أبي عبد الله ع"
    db, hadith = _db_with_legacy_chain(
        raw,
        [("أحمد بن محمد", NAMED, 901), ("ابن محبوب", NAMED, 3063), ("أبي عبد الله ع", IMAM, None)],
    )
    db.add_all([
        Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")),
        Person(id=8052, canonical_name_ar="علي بن الحكم", canonical_name_norm=norm("علي بن الحكم")),
    ])
    ch2 = Chain(hadith_id=hadith.id, chain_number=2, raw_isnad=raw)
    db.add(ch2)
    db.flush()
    n_ahm2 = ChainNode(chain_id=ch2.id, position=0, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
    n_ali2 = ChainNode(chain_id=ch2.id, position=1, raw_token="علي بن الحكم رفعه", token_normalised=norm("علي بن الحكم رفعه"), node_type=NAMED)
    n_im2 = ChainNode(chain_id=ch2.id, position=2, raw_token="أبي عبد الله ع", token_normalised=norm("أبي عبد الله ع"), node_type=IMAM)
    db.add_all([n_ahm2, n_ali2, n_im2])
    db.flush()
    db.add(MentionResolution(chain_node_id=n_ahm2.id, person_id=860, rank=1, status="ambiguous", resolver_version="v"))
    d_adm = PersonResolutionDecision(
        chain_node_id=n_ahm2.id, selected_person_id=860,
        decision_type="approve_external_override", confidence_tier="high",
        reviewer=ADMIN_REVIEWER, resolver_version="v",
    )
    db.add(d_adm)
    db.flush()
    db.add(PersonResolutionExternalReview(
        chain_node_id=n_ahm2.id, decision_id=d_adm.id, case_id="b2:pos0:860",
        source_label="ext", verdict="approve_current", matched_person_id=860, raw_case_text="t",
    ))
    db.commit()

    stats = rebuild_chain_index_preserving_resolutions(db, only_changed=True)
    assert stats.dropped_surviving_token_decisions == 0
    assert stats.quarantined_conflicting_decisions == 0

    eff_nodes = load_graph_nodes(db, "11005", "v", include_uncertain=False)
    ahmad_by_chain = {
        db.get(Chain, en.chain_id).chain_number: en.person_id
        for en in eff_nodes
        if en.position == 0
    }
    assert ahmad_by_chain == {1: 901, 2: 860}

    # Astra Round-6 repro 1: legacy neighbour `ابن محبوب قال` on Branch 1 STILL preserves `{1: 901, 2: 860}`!
    db2, hadith2 = _db_with_legacy_chain(
        raw,
        [("أحمد بن محمد", NAMED, 901), ("ابن محبوب قال", NAMED, 3063), ("أبي عبد الله ع", IMAM, None)],
    )
    db2.add_all([
        Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")),
        Person(id=8052, canonical_name_ar="علي بن الحكم", canonical_name_norm=norm("علي بن الحكم")),
    ])
    ch2_b = Chain(hadith_id=hadith2.id, chain_number=2, raw_isnad=raw)
    db2.add(ch2_b)
    db2.flush()
    n_ahm2_b = ChainNode(chain_id=ch2_b.id, position=0, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
    n_ali2_b = ChainNode(chain_id=ch2_b.id, position=1, raw_token="علي بن الحكم رفعه", token_normalised=norm("علي بن الحكم رفعه"), node_type=NAMED)
    n_im2_b = ChainNode(chain_id=ch2_b.id, position=2, raw_token="أبي عبد الله ع", token_normalised=norm("أبي عبد الله ع"), node_type=IMAM)
    db2.add_all([n_ahm2_b, n_ali2_b, n_im2_b])
    db2.flush()
    db2.add(MentionResolution(chain_node_id=n_ahm2_b.id, person_id=860, rank=1, status="ambiguous", resolver_version="v"))
    d_adm2 = PersonResolutionDecision(
        chain_node_id=n_ahm2_b.id, selected_person_id=860,
        decision_type="approve_external_override", confidence_tier="high",
        reviewer=ADMIN_REVIEWER, resolver_version="v",
    )
    db2.add(d_adm2)
    db2.flush()
    db2.add(PersonResolutionExternalReview(
        chain_node_id=n_ahm2_b.id, decision_id=d_adm2.id, case_id="b2:pos0:860:qala",
        source_label="ext", verdict="approve_current", matched_person_id=860, raw_case_text="t",
    ))
    db2.commit()
    st2 = rebuild_chain_index_preserving_resolutions(db2, only_changed=True)
    assert st2.dropped_surviving_token_decisions == 0
    eff2 = load_graph_nodes(db2, "11005", "v", include_uncertain=False)
    assert {db2.get(Chain, en.chain_id).chain_number: en.person_id for en in eff2 if en.position == 0} == {1: 901, 2: 860}

    # Astra Round-6 repro 2: completely corrupted unrecoverable legacy neighbour `ابن محبوب في الصوم`
    # NEVER borrows 860 onto Branch 1 (`can_use_unanchored` blocked -> `dropped_surviving_token_decisions >= 1`!)
    db3, hadith3 = _db_with_legacy_chain(
        raw,
        [("أحمد بن محمد", NAMED, 901), ("ابن محبوب في الصوم", NAMED, 3063), ("أبي عبد الله ع", IMAM, None)],
    )
    db3.add_all([
        Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")),
        Person(id=8052, canonical_name_ar="علي بن الحكم", canonical_name_norm=norm("علي بن الحكم")),
    ])
    ch2_c = Chain(hadith_id=hadith3.id, chain_number=2, raw_isnad=raw)
    db3.add(ch2_c)
    db3.flush()
    n_ahm2_c = ChainNode(chain_id=ch2_c.id, position=0, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
    n_ali2_c = ChainNode(chain_id=ch2_c.id, position=1, raw_token="علي بن الحكم رفعه", token_normalised=norm("علي بن الحكم رفعه"), node_type=NAMED)
    n_im2_c = ChainNode(chain_id=ch2_c.id, position=2, raw_token="أبي عبد الله ع", token_normalised=norm("أبي عبد الله ع"), node_type=IMAM)
    db3.add_all([n_ahm2_c, n_ali2_c, n_im2_c])
    db3.flush()
    db3.add(MentionResolution(chain_node_id=n_ahm2_c.id, person_id=860, rank=1, status="ambiguous", resolver_version="v"))
    d_adm3 = PersonResolutionDecision(
        chain_node_id=n_ahm2_c.id, selected_person_id=860,
        decision_type="approve_external_override", confidence_tier="high",
        reviewer=ADMIN_REVIEWER, resolver_version="v",
    )
    db3.add(d_adm3)
    db3.flush()
    db3.add(PersonResolutionExternalReview(
        chain_node_id=n_ahm2_c.id, decision_id=d_adm3.id, case_id="b2:pos0:860:corrupt",
        source_label="ext", verdict="approve_current", matched_person_id=860, raw_case_text="t",
    ))
    db3.commit()
    st3 = rebuild_chain_index_preserving_resolutions(db3, only_changed=True)
    assert st3.dropped_surviving_token_decisions >= 1
    eff3 = load_graph_nodes(db3, "11005", "v", include_uncertain=False)
    assert {db3.get(Chain, en.chain_id).chain_number: en.person_id for en in eff3 if en.position == 0} == {2: 860}

    # Case 4: unclaimed Branch 1 (no legacy decision) + admin 860 on Branch 2 NEVER leaks 860 onto Branch 1!
    db4, hadith4 = _db_with_legacy_chain(
        raw,
        [("أحمد بن محمد", NAMED, None), ("ابن محبوب في الصوم", NAMED, 3063), ("أبي عبد الله ع", IMAM, None)],
    )
    db4.add_all([
        Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")),
        Person(id=8052, canonical_name_ar="علي بن الحكم", canonical_name_norm=norm("علي بن الحكم")),
    ])
    ch2_d = Chain(hadith_id=hadith4.id, chain_number=2, raw_isnad=raw)
    db4.add(ch2_d)
    db4.flush()
    n_ahm2_d = ChainNode(chain_id=ch2_d.id, position=0, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
    n_ali2_d = ChainNode(chain_id=ch2_d.id, position=1, raw_token="علي بن الحكم رفعه", token_normalised=norm("علي بن الحكم رفعه"), node_type=NAMED)
    n_im2_d = ChainNode(chain_id=ch2_d.id, position=2, raw_token="أبي عبد الله ع", token_normalised=norm("أبي عبد الله ع"), node_type=IMAM)
    db4.add_all([n_ahm2_d, n_ali2_d, n_im2_d])
    db4.flush()
    db4.add(MentionResolution(chain_node_id=n_ahm2_d.id, person_id=860, rank=1, status="ambiguous", resolver_version="v"))
    d_adm4 = PersonResolutionDecision(
        chain_node_id=n_ahm2_d.id, selected_person_id=860,
        decision_type="approve_external_override", confidence_tier="high",
        reviewer=ADMIN_REVIEWER, resolver_version="v",
    )
    db4.add(d_adm4)
    db4.commit()
    st4 = rebuild_chain_index_preserving_resolutions(db4, only_changed=True)
    assert st4.dropped_surviving_token_decisions == 0
    eff4 = load_graph_nodes(db4, "11005", "v", include_uncertain=False)
    assert {db4.get(Chain, en.chain_id).chain_number: en.person_id for en in eff4 if en.position == 0} == {2: 860}

    # Case 5: multi-route with zero NAMED neighbors (`أحمد بن محمد عن أبيه` vs `أحمد بن محمد رفعه`)
    # NEVER collides on unanchored `(None, None)` Tier 0/1 keys!
    raw_unanchored_routes = "أحمد بن محمد عن أبيه عن أبي عبد الله ع و أحمد بن محمد رفعه عن أبي عبد الله ع"
    db5, hadith5 = _db_with_legacy_chain(
        raw_unanchored_routes,
        [("أحمد بن محمد", NAMED, None), ("أبيه", PRONOUN, None), ("أبي عبد الله ع", IMAM, None)],
    )
    db5.add(Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")))
    ch2_e = Chain(hadith_id=hadith5.id, chain_number=2, raw_isnad=raw_unanchored_routes)
    db5.add(ch2_e)
    db5.flush()
    n_ahm2_e = ChainNode(chain_id=ch2_e.id, position=0, raw_token="أحمد بن محمد رفعه", token_normalised=norm("أحمد بن محمد رفعه"), node_type=NAMED)
    n_im2_e = ChainNode(chain_id=ch2_e.id, position=1, raw_token="أبي عبد الله ع", token_normalised=norm("أبي عبد الله ع"), node_type=IMAM)
    db5.add_all([n_ahm2_e, n_im2_e])
    db5.flush()
    d_adm5 = PersonResolutionDecision(
        chain_node_id=n_ahm2_e.id, selected_person_id=860,
        decision_type="approve_external_override", confidence_tier="high",
        reviewer=ADMIN_REVIEWER, resolver_version="v",
    )
    db5.add(d_adm5)
    db5.commit()
    st5 = rebuild_chain_index_preserving_resolutions(db5, only_changed=True)
    # Branch 1 NEVER steals 860; since Branch 2 also lacks a named anchor across two routes,
    # unanchored `(None, None)` fails closed (`dropped_surviving_token_decisions == 1`) rather than leaking!
    eff5 = load_graph_nodes(db5, "11005", "v", include_uncertain=False)
    assert 1 not in {db5.get(Chain, en.chain_id).chain_number for en in eff5 if en.position == 0 and en.person_id == 860}

    # Case 6: legacy unsplit co-narrator neighbor (`عبيد بن زرارة و فضل أبي العباس`) preserves
    # upstream `أبان بن عثمان` (person 37) across both expanded co-narrator chains via Tier 1 conjunct stems!
    raw_conarr = "أبان بن عثمان عن عبيد بن زرارة و فضل أبي العباس عن أبي عبد الله ع"
    db6, _hadith6 = _db_with_legacy_chain(
        raw_conarr,
        [("أبان بن عثمان", NAMED, 37), ("عبيد بن زرارة و فضل أبي العباس", NAMED, None), ("أبي عبد الله ع", IMAM, None)],
    )
    st6 = rebuild_chain_index_preserving_resolutions(db6, only_changed=True)
    assert st6.dropped_surviving_token_decisions == 0
    eff6 = load_graph_nodes(db6, "11005", "v", include_uncertain=False)
    assert {db6.get(Chain, en.chain_id).chain_number: en.person_id for en in eff6 if en.position == 0} == {1: 37, 2: 37}

    # Case 7 (Astra Round-7 exact repro): intervening pronoun (`أبيه`) + legacy `ابن محبوب قال` (machine 901)
    # on Route 1 vs `أحمد بن محمد عن ابن محبوب عن زرارة رفعه` (admin 860) on Route 2:
    # - Route 1 preserves 901, Route 2 preserves 860 (`{1: 901, 2: 860}`),
    # - Route 2's external review (`b2:r7:860`) attaches STRICTLY to Chain 2 (zero cross-route duplication!).
    raw_r7 = (
        "أحمد بن محمد عن أبيه عن ابن محبوب عن أبي عبد الله ع "
        "و أحمد بن محمد عن ابن محبوب عن زرارة رفعه عن أبي عبد الله ع"
    )
    db7, hadith7 = _db_with_legacy_chain(
        raw_r7,
        [
            ("أحمد بن محمد", NAMED, 901),
            ("أبيه", PRONOUN, None),
            ("ابن محبوب قال", NAMED, 3063),
            ("أبي عبد الله ع", IMAM, None),
        ],
    )
    db7.add_all([
        Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")),
        Person(id=4500, canonical_name_ar="زرارة", canonical_name_norm=norm("زرارة")),
    ])
    ch2_r7 = Chain(hadith_id=hadith7.id, chain_number=2, raw_isnad=raw_r7)
    db7.add(ch2_r7)
    db7.flush()
    n_ahm_r7 = ChainNode(chain_id=ch2_r7.id, position=0, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
    n_mah_r7 = ChainNode(chain_id=ch2_r7.id, position=1, raw_token="ابن محبوب", token_normalised=norm("ابن محبوب"), node_type=NAMED)
    n_zur_r7 = ChainNode(chain_id=ch2_r7.id, position=2, raw_token="زرارة رفعه", token_normalised=norm("زرارة رفعه"), node_type=NAMED)
    n_im_r7 = ChainNode(chain_id=ch2_r7.id, position=3, raw_token="أبي عبد الله ع", token_normalised=norm("أبي عبد الله ع"), node_type=IMAM)
    db7.add_all([n_ahm_r7, n_mah_r7, n_zur_r7, n_im_r7])
    db7.flush()
    db7.add(MentionResolution(chain_node_id=n_ahm_r7.id, person_id=860, rank=1, status="ambiguous", resolver_version="v"))
    d_adm_r7 = PersonResolutionDecision(
        chain_node_id=n_ahm_r7.id, selected_person_id=860,
        decision_type="approve_external_override", confidence_tier="high",
        reviewer=ADMIN_REVIEWER, resolver_version="v",
    )
    db7.add(d_adm_r7)
    db7.flush()
    db7.add(PersonResolutionExternalReview(
        chain_node_id=n_ahm_r7.id, decision_id=d_adm_r7.id, case_id="b2:r7:860",
        source_label="ext", verdict="approve_current", matched_person_id=860, raw_case_text="t",
    ))
    db7.commit()
    st7 = rebuild_chain_index_preserving_resolutions(db7, only_changed=True)
    assert st7.dropped_surviving_token_decisions == 0
    eff7 = load_graph_nodes(db7, "11005", "v", include_uncertain=False)
    assert {db7.get(Chain, en.chain_id).chain_number: en.person_id for en in eff7 if en.position == 0} == {1: 901, 2: 860}
    rev7_chains = [
        db7.get(Chain, db7.get(ChainNode, r.chain_node_id).chain_id).chain_number
        for r in db7.scalars(
            select(PersonResolutionExternalReview).where(
                PersonResolutionExternalReview.case_id == "b2:r7:860"
            )
        ).all()
    ]
    assert rev7_chains == [2]

    # Case 8 (Astra Round-7 explicit `ح` route with shared named neighbor + unclaimed Branch 1):
    # `أحمد بن محمد عن ابن محبوب عن جميل ... ح و أحمد بن محمد عن ابن محبوب عن زرارة رفعه ...`
    # Even though BOTH routes share exact `(left=None, right='ابن محبوب')` and Branch 1 is unclaimed,
    # singleton bucket `860` on Route 2 NEVER leaks onto Route 1!
    raw_tahwil = (
        "أحمد بن محمد عن ابن محبوب عن جميل عن أبي عبد الله ع "
        "ح و أحمد بن محمد عن ابن محبوب عن زرارة رفعه عن أبي عبد الله ع"
    )
    db8, hadith8 = _db_with_legacy_chain(
        raw_tahwil,
        [
            ("أحمد بن محمد", NAMED, None),
            ("ابن محبوب", NAMED, 3063),
            ("جميل", NAMED, None),
            ("أبي عبد الله ع", IMAM, None),
        ],
    )
    db8.add(Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")))
    ch2_r8 = Chain(hadith_id=hadith8.id, chain_number=2, raw_isnad=raw_tahwil)
    db8.add(ch2_r8)
    db8.flush()
    n_ahm_r8 = ChainNode(chain_id=ch2_r8.id, position=0, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
    n_mah_r8 = ChainNode(chain_id=ch2_r8.id, position=1, raw_token="ابن محبوب", token_normalised=norm("ابن محبوب"), node_type=NAMED)
    n_zur_r8 = ChainNode(chain_id=ch2_r8.id, position=2, raw_token="زرارة رفعه", token_normalised=norm("زرارة رفعه"), node_type=NAMED)
    n_im_r8 = ChainNode(chain_id=ch2_r8.id, position=3, raw_token="أبي عبد الله ع", token_normalised=norm("أبي عبد الله ع"), node_type=IMAM)
    db8.add_all([n_ahm_r8, n_mah_r8, n_zur_r8, n_im_r8])
    db8.flush()
    db8.add(MentionResolution(chain_node_id=n_ahm_r8.id, person_id=860, rank=1, status="ambiguous", resolver_version="v"))
    d_adm_r8 = PersonResolutionDecision(
        chain_node_id=n_ahm_r8.id, selected_person_id=860,
        decision_type="approve_external_override", confidence_tier="high",
        reviewer=ADMIN_REVIEWER, resolver_version="v",
    )
    db8.add(d_adm_r8)
    db8.commit()
    st8 = rebuild_chain_index_preserving_resolutions(db8, only_changed=True)
    assert st8.dropped_surviving_token_decisions == 0
    eff8 = load_graph_nodes(db8, "11005", "v", include_uncertain=False)
    assert {db8.get(Chain, en.chain_id).chain_number: en.person_id for en in eff8 if en.position == 0} == {2: 860}

    # Case 9: even WITHIN a single route (`co_narrator_expanded`), an unclaimed co-narrator branch
    # sharing right neighbor `زرارة` (`العلاء بن رزين و أبي أيوب عن أحمد بن محمد عن زرارة`)
    # NEVER steals `860` from its sibling co-narrator branch!
    raw_same_route_conarr = (
        "محمد بن يحيى عن العلاء بن رزين و أبي أيوب عن أحمد بن محمد عن زرارة رفعه عن أبي عبد الله ع"
    )
    db9, hadith9 = _db_with_legacy_chain(
        raw_same_route_conarr,
        [
            ("محمد بن يحيى", NAMED, 11938),
            ("العلاء بن رزين", NAMED, None),
            ("أحمد بن محمد", NAMED, None),
            ("زرارة رفعه", NAMED, None),
            ("أبي عبد الله ع", IMAM, None),
        ],
    )
    db9.add(Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")))
    ch2_r9 = Chain(hadith_id=hadith9.id, chain_number=2, raw_isnad=raw_same_route_conarr)
    db9.add(ch2_r9)
    db9.flush()
    n_m_r9 = ChainNode(chain_id=ch2_r9.id, position=0, raw_token="محمد بن يحيى", token_normalised=norm("محمد بن يحيى"), node_type=NAMED)
    n_ay_r9 = ChainNode(chain_id=ch2_r9.id, position=1, raw_token="أبي أيوب", token_normalised=norm("أبي أيوب"), node_type=NAMED)
    n_ah_r9 = ChainNode(chain_id=ch2_r9.id, position=2, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
    n_zu_r9 = ChainNode(chain_id=ch2_r9.id, position=3, raw_token="زرارة رفعه", token_normalised=norm("زرارة رفعه"), node_type=NAMED)
    n_im_r9 = ChainNode(chain_id=ch2_r9.id, position=4, raw_token="أبي عبد الله ع", token_normalised=norm("أبي عبد الله ع"), node_type=IMAM)
    db9.add_all([n_m_r9, n_ay_r9, n_ah_r9, n_zu_r9, n_im_r9])
    db9.flush()
    d_m_r9 = PersonResolutionDecision(
        chain_node_id=n_m_r9.id, selected_person_id=11938,
        decision_type="approve_current", confidence_tier="high",
        reviewer="codex-machine-v1", resolver_version="v",
    )
    d_adm_r9 = PersonResolutionDecision(
        chain_node_id=n_ah_r9.id, selected_person_id=860,
        decision_type="approve_external_override", confidence_tier="high",
        reviewer=ADMIN_REVIEWER, resolver_version="v",
    )
    db9.add_all([d_m_r9, d_adm_r9])
    db9.commit()
    st9 = rebuild_chain_index_preserving_resolutions(db9, only_changed=True)
    assert st9.dropped_surviving_token_decisions == 0
    eff9 = load_graph_nodes(db9, "11005", "v", include_uncertain=False)
    assert {db9.get(Chain, en.chain_id).chain_number: en.person_id for en in eff9 if en.position == 2} == {2: 860}

    # Case 10 (Astra Round-8 Failure #1): `ح` / `ح و` routes differing ONLY at terminal Imam / gap marker
    # (`أحمد بن محمد عن ابن محبوب عن أبي عبد الله ع ح و أحمد بن محمد عن ابن محبوب رفعه عن أبي جعفر ع`)
    # NEVER collapse into one legacy shape or transfer `route-2` onto Chain 1!
    raw_r8_tahwil_imams = (
        "أحمد بن محمد عن ابن محبوب عن أبي عبد الله ع "
        "ح و أحمد بن محمد عن ابن محبوب رفعه عن أبي جعفر ع"
    )
    for ch1_pid, expected_graph in ((901, {1: 901, 2: 860}), (None, {2: 860})):
        db10, hadith10 = _db_with_legacy_chain(
            raw_r8_tahwil_imams,
            [
                ("أحمد بن محمد", NAMED, ch1_pid),
                ("ابن محبوب", NAMED, 3063),
                ("أبي عبد الله ع", IMAM, None),
            ],
        )
        db10.add(Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")))
        ch2_r10 = Chain(hadith_id=hadith10.id, chain_number=2, raw_isnad=raw_r8_tahwil_imams)
        db10.add(ch2_r10)
        db10.flush()
        n_ah_r10 = ChainNode(chain_id=ch2_r10.id, position=0, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
        n_ma_r10 = ChainNode(chain_id=ch2_r10.id, position=1, raw_token="ابن محبوب رفعه", token_normalised=norm("ابن محبوب رفعه"), node_type=NAMED)
        n_im_r10 = ChainNode(chain_id=ch2_r10.id, position=2, raw_token="أبي جعفر ع", token_normalised=norm("أبي جعفر ع"), node_type=IMAM)
        db10.add_all([n_ah_r10, n_ma_r10, n_im_r10])
        db10.flush()
        db10.add(MentionResolution(chain_node_id=n_ah_r10.id, person_id=860, rank=1, status="ambiguous", resolver_version="v"))
        d_adm_r10 = PersonResolutionDecision(
            chain_node_id=n_ah_r10.id, selected_person_id=860,
            decision_type="approve_external_override", confidence_tier="high",
            reviewer=ADMIN_REVIEWER, resolver_version="v",
        )
        db10.add(d_adm_r10)
        db10.flush()
        db10.add(PersonResolutionExternalReview(
            chain_node_id=n_ah_r10.id, decision_id=d_adm_r10.id, case_id="route-2",
            source_label="ext", verdict="agree", matched_person_id=860, raw_case_text="t",
        ))
        db10.commit()
        st10 = rebuild_chain_index_preserving_resolutions(db10, only_changed=True)
        assert st10.dropped_surviving_token_decisions == 0
        eff10 = load_graph_nodes(db10, "11005", "v", include_uncertain=False)
        assert {db10.get(Chain, en.chain_id).chain_number: en.person_id for en in eff10 if en.position == 0} == expected_graph
        rev10_chains = [
            db10.get(Chain, db10.get(ChainNode, r.chain_node_id).chain_id).chain_number
            for r in db10.scalars(select(PersonResolutionExternalReview).where(PersonResolutionExternalReview.case_id == "route-2")).all()
        ]
        assert rev10_chains == [2]

    # Case 11 (Astra Round-8 Failure #2): an approved split reducing two distinct-context occurrences
    # (`pos 0: admin 860, pos 2: machine 901` OR co-narrators `B: machine 901 vs K: admin 860`)
    # to one surviving occurrence MUST report `dropped_surviving_token_decisions >= 1` (never masked!).
    raw_two_pos = "أحمد بن محمد عن علي بن الحكم عن أحمد بن محمد عن ابن محبوب عن أبي عبد الله ع"
    db11, hadith11 = _db_with_legacy_chain(
        raw_two_pos,
        [
            ("أحمد بن محمد", NAMED, None),
            ("علي بن الحكم", NAMED, 8052),
            ("أحمد بن محمد", NAMED, 901),
            ("ابن محبوب", NAMED, 3063),
            ("أبي عبد الله ع", IMAM, None),
        ],
    )
    db11.add(Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")))
    pos0_nd = db11.scalar(select(ChainNode).where(ChainNode.position == 0))
    db11.add(PersonResolutionDecision(
        chain_node_id=pos0_nd.id, selected_person_id=860,
        decision_type="approve_external_override", confidence_tier="high",
        reviewer=ADMIN_REVIEWER, resolver_version="v",
    ))
    db11.add(HadithSplitReview(
        hadith_id=hadith11.id, review_status="approved",
        approved_isnad_raw="أحمد بن محمد عن علي بن الحكم عن أبي عبد الله ع",
    ))
    db11.commit()
    st11 = rebuild_chain_index_preserving_resolutions(db11, only_changed=True)
    assert st11.dropped_surviving_token_decisions >= 1
    assert st11.dropped_reviewed_decisions >= 1

    # Case 12 (Astra Round-9 P0-1): approved override deleting Route 2 of a multi-route isnad
    # NEVER transfers Route 2's admin 860 / `route-2` review onto Route 1 (whether Route 1 had 901 or Unclaimed,
    # and across both `ح و` and `ح`), and reports non-zero dropped decisions!
    for sep_p01 in (" ح و ", " ح "):
        raw_p01 = (
            f"أحمد بن محمد عن ابن محبوب عن أبي عبد الله ع"
            f"{sep_p01}أحمد بن محمد عن ابن محبوب رفعه عن أبي جعفر ع"
        )
        for ch1_pid, expected_g12 in ((901, {1: 901}), (None, {})):
            db12, hadith12 = _db_with_legacy_chain(
                raw_p01,
                [
                    ("أحمد بن محمد", NAMED, ch1_pid),
                    ("ابن محبوب", NAMED, 3063),
                    ("أبي عبد الله ع", IMAM, None),
                ],
            )
            db12.add(Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")))
            ch2_r12 = Chain(hadith_id=hadith12.id, chain_number=2, raw_isnad=raw_p01, flags="expanded,tahwil")
            db12.add(ch2_r12)
            db12.flush()
            n_ah_r12 = ChainNode(chain_id=ch2_r12.id, position=0, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
            n_ma_r12 = ChainNode(chain_id=ch2_r12.id, position=1, raw_token="ابن محبوب رفعه", token_normalised=norm("ابن محبوب رفعه"), node_type=NAMED)
            n_im_r12 = ChainNode(chain_id=ch2_r12.id, position=2, raw_token="أبي جعفر ع", token_normalised=norm("أبي جعفر ع"), node_type=IMAM)
            db12.add_all([n_ah_r12, n_ma_r12, n_im_r12])
            db12.flush()
            db12.add(MentionResolution(chain_node_id=n_ah_r12.id, person_id=860, rank=1, status="ambiguous", resolver_version="v"))
            d_adm_r12 = PersonResolutionDecision(
                chain_node_id=n_ah_r12.id, selected_person_id=860,
                decision_type="approve_external_override", confidence_tier="high",
                reviewer=ADMIN_REVIEWER, resolver_version="v",
            )
            db12.add(d_adm_r12)
            db12.flush()
            db12.add(PersonResolutionExternalReview(
                chain_node_id=n_ah_r12.id, decision_id=d_adm_r12.id, case_id="route-2",
                source_label="ext", verdict="agree", matched_person_id=860, raw_case_text="t",
            ))
            db12.add(HadithSplitReview(
                hadith_id=hadith12.id, review_status="approved",
                approved_isnad_raw="أحمد بن محمد عن ابن محبوب عن أبي عبد الله ع",
            ))
            db12.commit()
            st12 = rebuild_chain_index_preserving_resolutions(db12, only_changed=True)
            eff12 = load_graph_nodes(db12, "11005", "v", include_uncertain=False)
            assert {db12.get(Chain, en.chain_id).chain_number: en.person_id for en in eff12 if en.position == 0} == expected_g12
            assert db12.scalars(select(PersonResolutionExternalReview).where(PersonResolutionExternalReview.case_id == "route-2")).all() == []
            assert st12.dropped_surviving_token_decisions >= 1
            assert st12.dropped_reviewed_decisions >= 1

    # Case 13 (Astra Round-9 P0-2): a complete independent route starting with Route 1's non-Imam prefix
    # followed by a second occurrence of Route 2's starter (`[A, B, I] + [A, B, A, K رفعه, J]`)
    # is NEVER falsely split into `[(0, 3), (0, 2), (1, 3)]` across `ح و`, `ح`, or `و`!
    for sep_p02 in (" ح و ", " ح ", " و "):
        raw_p02 = (
            f"أحمد بن محمد عن ابن محبوب عن أبي عبد الله ع"
            f"{sep_p02}أحمد بن محمد عن ابن محبوب عن أحمد بن محمد عن علي بن الحكم رفعه عن أبي جعفر ع"
        )
        for ch1_pid, expected_g13 in ((901, {1: 901, 2: 860}), (None, {2: 860})):
            db13, hadith13 = _db_with_legacy_chain(
                raw_p02,
                [
                    ("أحمد بن محمد", NAMED, ch1_pid),
                    ("ابن محبوب", NAMED, 3063),
                    ("أبي عبد الله ع", IMAM, None),
                ],
            )
            db13.add_all([
                Person(id=860, canonical_name_ar="أحمد بن محمد بن خالد", canonical_name_norm=norm("أحمد بن محمد بن خالد")),
                Person(id=8052, canonical_name_ar="علي بن الحكم", canonical_name_norm=norm("علي بن الحكم")),
            ])
            ch2_r13 = Chain(hadith_id=hadith13.id, chain_number=2, raw_isnad=raw_p02)
            db13.add(ch2_r13)
            db13.flush()
            n_a0_r13 = ChainNode(chain_id=ch2_r13.id, position=0, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
            n_b1_r13 = ChainNode(chain_id=ch2_r13.id, position=1, raw_token="ابن محبوب", token_normalised=norm("ابن محبوب"), node_type=NAMED)
            n_a2_r13 = ChainNode(chain_id=ch2_r13.id, position=2, raw_token="أحمد بن محمد", token_normalised=norm("أحمد بن محمد"), node_type=NAMED)
            n_k3_r13 = ChainNode(chain_id=ch2_r13.id, position=3, raw_token="علي بن الحكم رفعه", token_normalised=norm("علي بن الحكم رفعه"), node_type=NAMED)
            n_j4_r13 = ChainNode(chain_id=ch2_r13.id, position=4, raw_token="أبي جعفر ع", token_normalised=norm("أبي جعفر ع"), node_type=IMAM)
            db13.add_all([n_a0_r13, n_b1_r13, n_a2_r13, n_k3_r13, n_j4_r13])
            db13.flush()
            for target_nd in (n_a0_r13, n_a2_r13):
                db13.add(MentionResolution(chain_node_id=target_nd.id, person_id=860, rank=1, status="ambiguous", resolver_version="v"))
                d_adm_r13 = PersonResolutionDecision(
                    chain_node_id=target_nd.id, selected_person_id=860,
                    decision_type="approve_external_override", confidence_tier="high",
                    reviewer=ADMIN_REVIEWER, resolver_version="v",
                )
                db13.add(d_adm_r13)
                db13.flush()
                db13.add(PersonResolutionExternalReview(
                    chain_node_id=target_nd.id, decision_id=d_adm_r13.id, case_id=f"route-2:{target_nd.position}",
                    source_label="ext", verdict="agree", matched_person_id=860, raw_case_text="t",
                ))
            db13.commit()
            st13 = rebuild_chain_index_preserving_resolutions(db13, only_changed=True)
            assert st13.dropped_surviving_token_decisions == 0
            eff13 = load_graph_nodes(db13, "11005", "v", include_uncertain=False)
            assert {db13.get(Chain, en.chain_id).chain_number: en.person_id for en in eff13 if en.position == 0} == expected_g13
            rev13_chains = {
                db13.get(Chain, db13.get(ChainNode, r.chain_node_id).chain_id).chain_number
                for r in db13.scalars(select(PersonResolutionExternalReview).where(PersonResolutionExternalReview.case_id.like("route-2:%"))).all()
            }
            assert rev13_chains == {2}







