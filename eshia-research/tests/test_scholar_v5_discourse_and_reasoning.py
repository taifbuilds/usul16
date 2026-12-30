"""Offline Track A regressions using printed matns and isolated in-memory ledgers."""

from itertools import permutations
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from eshia_research import scholarly_reasoning as reasoning
from eshia_research.discourse_layers import segment_hadith_discourse
from eshia_research.mcp import corpus_tools
from eshia_research.models import (
    Base, Book, Chain, ChainNode, Hadith, MentionResolution, Page, Person, PersonSurfaceForm,
)
from eshia_research.normalise import normalise_arabic_persian as norm


REPORTS = {
    "tahdhib-10236": (
        'سألته عن رجل طلق امرأته حتى بانت منه وانقضت عدتها ثم تزوجت زوجا آخر فطلقها ايضا ، ثم تزوجت '
        'زوجها الاول أيهدم ذلك الطلاق الاول؟ قال : نعم ، قال ابن سماعة : وكان ابن بكير يقول : المطلقة '
        'إذا طلقها زوجها ثم تركها حتى تبين ثم تزوجها فانما هي عنده على طلاق مستأنف ، قال ابن سماعة : '
        'وذكر الحسين بن هاشم انه سأل ابن بكير عنها فاجابه بهذا الجواب فقال له : سمعت في هذا شيئا؟ فقال :'
        ' رواية رفاعة فقال ان رفاعة روى : انه إذا دخل بينهما زوج فقال : زوج وغير زوج عندي سواء ، فقلت : '
        'سمعت في هذا شيئا؟ فقال : لا هذا مما رزق الله من الرأى ، قال ابن سماعة : وليس نأخذ بقول ابن بكير'
        ' فان الرواية إذا كان بينهما زوج.'
    ),
    "tahdhib-10258": (
        'الذي اجمع عليه في الطلاق ان يقول : انت طالق أو اعتدي ، وذكر انه قال لمحمد بن ابي حمزة : كيف '
        'يشهد على قوله اعتدي؟ قال : يقول اشهدوا اعتدي قال الحسن بن سماعة : هذا غلط ليس الطلاق الا كما '
        'روى بكير بن اعين ان يقول لها وهي طاهر من غير جماع انت طالق ويشهد شاهدين عدلين وكل ما سوى ذلك '
        'فهو ملغى. قال محمد بن الحسن ما تضمن هذه الاحاديث التي قدمناها من قولهم اعتدي يمكن حمله على وجه '
        'لا ينافي الصحيح على ما قال ابن سماعة ، لان قولهم اعتدي انما يكون به اعتبار إذا تقدمه قول الرجل '
        'انت طالق ثم يقول اعتدي ، لان قوله لها اعتدي ليس له معنى لان لها ان تقول من اي شئ اعتد؟ فلابد من'
        ' ان يقول لها اعتدي لاني قد طلقتك ، فالاعتبار بالطلاق لا بهذا القول الا ان يكون هذا القول '
        'كالكاشف لها عن انه لزمها حكم الطلاق وكالموجب عليها ذلك ، ولو تجرد ذلك من غير ان يتقدمه لفظ '
        'الطلاق لما كان به اعتبار على ما قاله ابن سماعة.'
    ),
    "tahdhib-12622": (
        'انه كان يورث المجوسي إذا تزوج بامه وابنته من وجهين من وجه انها امه ووجه انها زوجته. قال محمد بن'
        ' الحسن : قد اختلفت اصحابنا رحمهم\u200cالله في ميراث المجوسي إذا تزوج باحد المحرمات من جهة النسب في '
        'شريعة الاسلام. فقال يونس بن عبد الرحمان وكثير ممن تبعه من المتأخرين : انه لا يورث الا من جهة '
        'النسب والسبب الذين يجوزان في شريعة الاسلام فاما ما لا يجوز في شريعة الاسلام فانه لا يورث منه '
        'على حال وقال الفضل بن شاذان وقوم من المتأخرين ممن تبعوه على : انه يورث من جهة النسب على كل حال '
        'وان كان حاصلا عن سبب لا يجوز في شريعة الاسلام فاما السبب فلا يورث منه الا بما يجوز في شريعة '
        'الاسلام. والصحيح عندي انه يورث المجوسي من جهة النسب والسبب معا سواء كانا مما يجوز في شريعة '
        'الاسلام أو لا يجوز ، والذي يدل على ذلك الخبر الذي قدمناه عن السكوني ، وما ذكره اصحابنا من خلاف '
        'ذلك ليس به اثر عن الصادقين عليهم\u200cالسلام ، ولا عليه دليل من ظاهر القرآن بل انما قالوه لضرب من '
        'الاعتبار وذلك عندنا مطرح بالاجماع ، وايضا فان هذه الانساب والاسباب وان كانا غير جائزين شريعة '
        'الاسلام فهما جائزان عندهم ويعتقدون انه مما يستحل به الفروج ولا تستباح بغيره ، فجرى مجرى العقد '
        'في شريعة الاسلام الا ترى إلى ما.'
    ),
    "tahdhib-10268": (
        'لا تجوز الوكالة في الطلاق. فلا ينافي الاخبار الاولة لان هذا الخبر نحمله على الحال التي يكون '
        'الرجل فيها حاضرا غير غائب عن بلده وانه متى كان الامر على ما وصفناه فلاتجوز وكالته في الطلاق '
        'والاخبار الاولة في تجويز الوكالة مختصة بحال الغيبة ولا تنافي بين الاخبار ، وقال ابن سماعة : ان '
        'العمل على الخبر الذي ذكر فيه انه لا تجوز الوكالة في الطلاق ولم يفصل ، وينبغي ان يكون العمل على '
        'الاخبار كلها حسب ما قدمناه.'
    ),
    "tahdhib-24": (
        'إن التبسم في الصلاة لا ينقض الصلاة ولا ينقض الوضوء ، إنما يقطع الضحك الذي فيه القهقهة. قوله '
        'إنما يقطع الضحك الذي فيه القهقهة راجع إلى الصلاة دون الوضوء ألا ترى أنه قال : إنما يقطع الضحك '
        'الذي فيه القهقهة والقطع لا يقال إلا في الصلاة لانه لم تجر العادة بان يقال انقطع وضوئي وإنما '
        'يقال انقطعت صلاتي ويدل عليه ايضا.'
    ),
    "istibsar-273": (
        'إن التبسم في الصلاة لا ينقض الصلاة ولا ينقض الوضوء إنما يقطع الضحك الذي فيه القهقهة. قوله : '
        'عليه\u200cالسلام إنما يقطع الضحك الذي فيه القهقهة راجع إلى الصلاة دون الوضوء ألا ترى أنه قال : يقطع '
        'الضحك الذي فيه القهقهة والقطع لا يقال إلا في الصلاة لأنه لم تجر العادة أن يقال انقطع الوضوء '
        'وإنما يقال انقطعت الصلاة ، ويحتمل أن يكون الخبران وردا مورد التقية لأنهما موافقان لمذاهب بعض '
        'العامة.'
    ),
    "bihar-123": (
        'وقال 7 : من أعجب برأيه ضلّ ، ومن استغنى بعقله زلّ ، ومن تكبّر على الناس ذلّ. [١]بفتح الغين '
        'وكسرها وتشديد الياء المفتوحة : الضلال.'
    ),
    "tahdhib-5521": (
        'قلت لابي الحسن علي بن موسى عليهما\u200cالسلام ان ابن السراج روى عنك انه سألك عن الرجل يهل بالحج ثم '
        'يدخل مكة فطاف بالبيت سبعا وسعى بين الصفا والمروة فيفسخ ذلك ويجعلها متعة فقلت له : لا فقال : قد '
        'سألني عن ذلك فقلت له : لا وله ان يحل ويجعلها متعة ، وآخر عهدي بابي انه دخل على الفضل بن الربيع '
        'وعليه ثوبان وساج فقال الفضل بن الربيع : يا ابا الحسن ان لنا بك اسوة انت مفرد للحج وانا مفرد '
        'فقال له ابي : لا ما انا مفرد انا متمتع فقال له الفضل بن الربيع : فلي الآن ان اتمتع وقد طفت '
        'بالبيت؟ فقال له ابي : نعم فذهب بها محمد بن جعفر إلى سفيان بن عيينة واصحابه فقال لهم : ان موسى '
        'ابن جعفر عليه السلم قال للفضل بن الربيع كذا وكذا يشنع بها على ابي.'
    ),
}


def partition(raw, book="10083"):
    result = segment_hadith_discourse(book, raw)
    cursor = 0
    for leaf in result["leaf_spans"]:
        assert leaf["start_offset"] == cursor
        assert leaf["raw_slice"] == raw[cursor:leaf["end_offset"]]
        cursor = leaf["end_offset"]
    assert cursor == len(raw or "")
    turns = result["compiler_commentary"]
    assert turns == [x for x in result["leaf_spans"] if x["layer_type"] != "transmitted_matn"]
    assert [x["turn_index"] for x in turns] == list(range(len(turns)))
    return result["transmitted_matn_raw"], turns


def test_nested_jurists_and_resumption():
    matn, turns = partition(REPORTS["tahdhib-12622"])
    assert matn.endswith("زوجته.")
    assert [x["layer_type"] for x in turns] == [
        "kalam_al_musannif", "kalam_al_rawi", "kalam_al_rawi", "kalam_al_musannif",
    ]
    assert "يونس بن عبد الرحمان" in turns[1]["speaker_ar"]
    assert "الفضل بن شاذان" not in turns[1]["text_raw"]
    assert "الفضل بن شاذان" in turns[2]["speaker_ar"]
    assert all("والصحيح عندي" not in t["text_raw"] for t in turns[:3])
    assert turns[3]["text_raw"].startswith("والصحيح عندي")


def test_repeated_rawi_and_unpunctuated_correction():
    matn, turns = partition(REPORTS["tahdhib-10236"])
    assert matn.endswith("قال : نعم")
    assert len(turns) == 3
    assert all("ابن سماعة" in x["speaker_ar"] and x["layer_type"] == "kalam_al_rawi" for x in turns)
    matn, turns = partition(REPORTS["tahdhib-10258"])
    assert matn.endswith("اشهدوا اعتدي")
    assert [x["layer_type"] for x in turns] == ["kalam_al_rawi", "kalam_al_musannif"]
    assert turns[1]["text_raw"].startswith("قال محمد بن الحسن ما")
    _, turns = partition(REPORTS["tahdhib-10268"])
    assert turns[-1]["text_raw"].startswith("وينبغي ان يكون العمل")
    assert turns[-1]["attribution_confidence"] == "review_recommended"


@pytest.mark.parametrize("uid,book", [("tahdhib-24", "10083"), ("istibsar-273", "11002")])
def test_qawl(uid, book):
    matn, turns = partition(REPORTS[uid], book)
    assert "راجع إلى الصلاة" not in matn
    assert turns[0]["text_raw"].startswith("قوله")
    assert turns[0]["layer_type"] == "kalam_al_musannif"


@pytest.mark.parametrize("note", ["بفتح الغين", "بضم", "بكسر", "أي", "في بعض النسخ"])
def test_apparatus(note):
    matn, turns = partition(REPORTS["bihar-123"].replace("بفتح الغين", note), "71860")
    assert matn.endswith("ذلّ.")
    assert turns[0]["layer_type"] == "editorial_apparatus"


@pytest.mark.parametrize("raw", [None, "", "  ", "نعم", REPORTS["tahdhib-5521"]])
def test_no_commentary(raw):
    assert partition(raw) == ((raw or "").strip(), [])
    assert not segment_hadith_discourse("10083", raw)["has_inline_compiler_commentary"]


def test_anchor_near_header():
    matn, turns = partition("سألته فقال نعم ، [١]قال الحسن بن سماعة وبهذا الحديث نأخذ.")
    assert matn == "سألته فقال نعم"
    assert len(turns) == 1


@pytest.mark.parametrize("a,b,different,particle", [
    ("يجوز", "لا يجوز", True, True), ("ويجوز", "ولا يجوز", True, True),
    ("يجوز", "فلا يجوز", True, True), ("العدد ١٢", "العدد ١٣", True, False),
    ("العدد 12", "العدد 13", True, False), ("يحل إلا للصغير", "يحل للصغير", True, True),
    ("يجوز", "يجوز", False, False),
    ("العدد ۱۲ [١]", "العدد 12 [٣]", False, False),
    ("العدد 12", "العدد 12 ( ۳ )", True, False),
])
def test_comparator(a, b, different, particle):
    result = reasoning.compare_parallel_matns([("a", a), ("b", b)])
    assert result["has_matn_variants"] is different
    assert bool(result["polarity_or_negation_differences"]) is particle


@pytest.mark.parametrize("word", "ولا فلا ألا ولم فلم ألم ولن فلن وليس فليس وليست".split())
def test_particles(word):
    result = reasoning.compare_parallel_matns([("a", "يجوز"), ("b", word + " يجوز")])
    assert result["polarity_or_negation_differences"]


def test_pair_coverage_offsets_and_additions():
    witnesses = [(str(i), f"العدد [١] {i}") for i in range(14)]
    result = reasoning.compare_parallel_matns(witnesses[:6])
    assert result["comparison_scope"] == "all_pairs"
    assert len(result["pairwise_differences"]) == 15
    span = result["pairwise_differences"][0]["diff_spans"][0]
    assert witnesses[0][1][slice(*span["a_offsets"])] == "0"
    assert len(reasoning.compare_parallel_matns(witnesses[:7])["pairwise_differences"]) == 21
    assert len(reasoning.compare_parallel_matns(witnesses)["pairwise_differences"]) == 13
    result = reasoning.compare_parallel_matns([("a", "يجوز"), ("b", "يجوز عند ورود هذه الرواية المعتبرة الصحيحة عندهم")])
    assert result["substantial_addition_spans"]
    assert result["substantial_addition_spans"] == result["substantial_addition_or_interpolation_candidates"]
    assert "not proof" in result["interpretation_note"]


@pytest.fixture
def db(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(reasoning, "search_pages_fts", lambda *a, **kw: [])
    monkeypatch.setattr(reasoning, "search_hadiths_fts", lambda *a, **kw: [])
    with Session(engine) as session:
        yield session
    engine.dispose()


def witness(uid, *links, family="one", isnad=""):
    return dict(
        witness_uid=uid, source_book_id="11005", book_title_ar="الكافي", volume=1,
        page_start=1, source_url="", isnad_raw=isnad, matn_snippet="", family_id=family,
        non_masum_links=[
            dict(position=i, surface_form=name, cluster_root_person_id=pid)
            for i, (name, pid) in enumerate(links)
        ],
    )


@pytest.mark.parametrize("legacy", [True, False])
def test_anonymous_and_orthographic_alignment(legacy):
    links = [("سعد ابن عبد الله عمن" if legacy else "سعد ابن عبد الله", None)]
    if not legacy:
        links.append(("عمن حدثه", None))
    a = witness("a", *links, isnad="سعد ابن عبد الله عَمَّنْ حَدَّثَهُ عَنْ أَبِي عَبْدِ اللَّهِ")
    b = witness("b", ("سعد بن عبد الله", None))
    c = witness("c", ("سعد بن عبد الله", None))
    result = reasoning.align_parallel_isnads([a, b, c])
    assert result == reasoning.align_parallel_isnads([c, b, a])
    orth, anonymous = result["discrepancies"]
    assert orth["discrepancy_type"] == "orthographic_variant_only"
    assert orth["absent_in_witnesses"] == []
    assert anonymous["discrepancy_type"] == "anonymous_intermediary_present_vs_absent"
    assert anonymous["absent_in_witnesses"] == ["b", "c"]


def install_ledger(monkeypatch, records, texts=None):
    items = {
        w["witness_uid"]: SimpleNamespace(
            uid=w["witness_uid"], source_book_id="11005", isnad_raw="",
            matn_raw=(texts or {}).get(w["witness_uid"], "مات مولى لحمزة فدفع ميراثه إلى ابنة حمزة"),
        ) for w in records
    }
    monkeypatch.setattr(corpus_tools, "_load_item", lambda db, uid: items[uid])
    monkeypatch.setattr(reasoning, "compute_witness_ledger", lambda db, witness_ids, mode: {
        "status": "ok", "witnesses": [w for w in records if w["witness_uid"] in witness_ids],
    })
    return items


def test_mismatch_and_exploratory_override(db, monkeypatch):
    ids = ["alkafi-13581", "alkafi-105"]
    install_ledger(monkeypatch, [witness(ids[0], ("علي", 1), ("حميد", 2)), witness(ids[1], ("علي", 1))],
                   {ids[1]: "طلب العلم فريضة على كل مسلم"})
    result = reasoning.reconstruct_isnad_variants(db, witness_ids=ids)
    assert result == reasoning.reconstruct_isnad_variants(db, witness_ids=ids[::-1])
    assert result["status"] == "incompatible_witness_families"
    assert len(result["distinct_families"]) == 2
    override = reasoning.reconstruct_isnad_variants(db, witness_ids=ids, allow_exploratory_mismatch=True)
    assert override["exploratory_mismatch"]
    assert not override["competing_reconstructions"]


@pytest.mark.parametrize("previous,family,expected", [(None, "two", None), (1, "one", None), (1, "two", 1)])
def test_rank_and_permutation_invariance(db, monkeypatch, previous, family, expected):
    lead, mid = ("علي", previous), ("حميد", 2)
    items = install_ledger(monkeypatch, [
        witness("a", lead, mid), witness("b", lead, mid, family=family), witness("c", lead),
    ])
    result = reasoning.reconstruct_isnad_variants(db, witness_ids=list(items))
    for ids in permutations(items):
        assert reasoning.reconstruct_isnad_variants(db, witness_ids=ids) == result
    omission = result["competing_reconstructions"][0]
    assert omission["rank"] == expected
    if expected is None:
        assert omission["ranking_status"] == "unranked_insufficient_evidence"
    monkeypatch.setattr(reasoning, "find_parallels", lambda db, item: SimpleNamespace(
        primary_witnesses=list(reversed(items.values()))))
    assert reasoning.reconstruct_isnad_variants(db, seed_uid="a") == result
    assert reasoning.reconstruct_isnad_variants(db, witness_ids=["b"]) == result


def test_kin_is_not_missing(db, monkeypatch):
    items = install_ledger(monkeypatch, [witness(uid, ("علي", 1), ("أبيه", None)) for uid in "ab"])
    result = reasoning.reconstruct_isnad_variants(db, witness_ids=list(items))
    assert result["kinship_identification_analysis"]
    assert not result["competing_reconstructions"]


def person(pid, name):
    return Person(id=pid, canonical_name_ar=name, canonical_name_norm=norm(name), kind="individual")


def test_homonyms(db):
    db.add_all([person(i, f"أبان بن زيد {i}") for i in range(1, 25)])
    result = reasoning.test_rijal_principle(db, subject="أبان")
    assert result["status"] == "ambiguous_subject"
    assert result["candidate_count"] == 24


def test_surface_fallback_and_no_transmissions(db):
    db.add_all([person(1, "محمد بن أبي عمير"), person(2, "محمد بن زيد")])
    db.add(Book(id=1, source_book_id="11005", title_original="الكافي", title_normalised="کافی", source_url=""))
    for shared, surface in enumerate(["ابن أبي عمير", "محمد بن أبي عمير"], 1):
        db.add(PersonSurfaceForm(person_id=1, form_raw=surface, form_norm=norm(surface),
                                 derivation="ibn_form", shared_count=shared))
    for i, (surface, pid) in enumerate([
        ("ابن أبي عمير", None), ("ابن أبي عمير", 2), ("محمد بن أبي عمير", None), ("محمد بن أبي عمير", 1),
    ], 1):
        db.add(Hadith(id=i, public_id=str(i), book_id=1, sequence_in_book=i, sequence_in_page=i,
                      page_start=1, page_end=1, full_text_raw="", full_text_normalised="",
                      matn_raw="", matn_normalised="", source_url=""))
        db.add(Chain(id=i, hadith_id=i, raw_isnad=surface))
        for pos, token in enumerate([surface, "رجل"]):
            db.add(ChainNode(id=2*i+pos, chain_id=i, position=pos, raw_token=token,
                             token_normalised=norm(token), node_type="unknown_person" if pos else "named_narrator"))
        if pid:
            db.add(MentionResolution(chain_node_id=2*i, person_id=pid, rank=1, status="resolved",
                                     resolver_version=reasoning.PERSON_RESOLVER_VERSION))
    for proposition in ("لم يرو عن أحد قط", "لا يروي عن أحد"):
        result = reasoning.test_rijal_principle(db, subject="محمد بن أبي عمير", proposition=proposition)
        evaluation = result["proposition_evaluation"]
        assert evaluation["is_empirically_refuted"]
        assert evaluation["refuting_evidence_count"] == 2


@pytest.mark.parametrize("claim,count", [
    ("لا يروي ولا يرسل إلا عن ثقة", 2), ("لا يروي إلا عن ثقة", 2), ("لا يرسل إلا عن ثقة", 0),
])
def test_predicate_scope(claim, count):
    assert reasoning._evaluate_principle(claim, 10, 2)["refuting_evidence_count"] == count
    custom = reasoning._evaluate_principle("دعوى أخرى", 10, 2)
    assert custom["proposition_kind"] == "unparsed_custom_proposition_census_only"
    assert custom["is_empirically_refuted"] is None


def test_mujam_page_scope_and_edge_support(db, monkeypatch):
    lead = ("علي", 1)
    items = install_ledger(monkeypatch, [witness("a", lead, ("حميد", 2)), witness("b", lead)])
    for i, text in enumerate(["اختلاف الكتب علي حميد", "اختلاف الكتب لحمزة ميراثه"], 1):
        db.add(Page(id=i, book_id=2, page_number=i, text_raw=text, source_url="", checksum=str(i)))
    monkeypatch.setattr(reasoning, "search_pages_fts", lambda *a, **kw: [1, 2])
    db.add(Book(id=1, source_book_id="11005", title_original="الكافي", title_normalised="کافی", source_url=""))
    db.add(Book(id=2, source_book_id="14036", title_original="المعجم", title_normalised="المعجم", source_url=""))
    db.add(Hadith(id=1, public_id="ext-corroboration-1", book_id=1, sequence_in_book=1, sequence_in_page=1,
                  page_start=1, page_end=1, full_text_raw="", full_text_normalised="",
                  matn_raw="", matn_normalised="", source_url=""))
    db.add(Chain(id=1, hadith_id=1, raw_isnad="علي عن حميد"))
    for pid, name in enumerate(["علي", "حميد"], 1):
        db.add(person(pid, name))
        db.add(ChainNode(id=pid, chain_id=1, position=pid-1, raw_token=name,
                         token_normalised=norm(name), node_type="named_narrator"))
        db.add(MentionResolution(chain_node_id=pid, person_id=pid, rank=1, status="resolved",
                                 resolver_version=reasoning.PERSON_RESOLVER_VERSION))
    result = reasoning.reconstruct_isnad_variants(db, witness_ids=list(items))
    assert {x["page"]: x["match_scope"] for x in result["scholarly_ikhtilaf_discussions"]} == {
        1: "contextual_narrator_pair_only", 2: "same_report",
    }
    omission = result["competing_reconstructions"][0]
    assert omission["pair_edge_count"] == 1 and omission["rank"] == 1


def test_longer_upper_route_cannot_hide_terminal_anonymous_link():
    longer = witness("a", ("الحسن", 1), ("صفوان", 2), ("حميد", 3))
    shorter = witness("b", ("حميد", 3), ("عمن حدثه", None))
    result = reasoning.align_parallel_isnads([longer, shorter])
    gap = result["discrepancies"][-1]
    assert gap["discrepancy_type"] == "anonymous_intermediary_present_vs_absent"
    assert gap["absent_in_witnesses"] == ["a"]


def test_homonym_collision_never_auto_collapses_by_frequency(db):
    name = "محمد بن أبي عمير"
    db.add_all([person(1, name), person(2, name)])
    assert reasoning.test_rijal_principle(db, subject=name)["status"] == "ambiguous_subject"
    for i in range(12):
        db.add(MentionResolution(chain_node_id=i, person_id=2, rank=1, status="resolved",
                                 resolver_version=reasoning.PERSON_RESOLVER_VERSION))
    assert reasoning.test_rijal_principle(db, subject=name)["status"] == "ambiguous_subject"
