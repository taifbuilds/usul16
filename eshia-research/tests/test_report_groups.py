"""Grouping repeats of one hadith across the books, and tracing late reports to their source."""

from __future__ import annotations

import random
from itertools import count

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from eshia_research.db import Base
from eshia_research.fts import rebuild_fts_indexes
from eshia_research.models import Book, Hadith, StagedReport
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.report_groups import (
    EARLY_PRIMARY,
    EDITORIAL,
    FOUR_BOOKS,
    LATE_ORPHAN,
    SECONDARY,
    STAGE2_PRIMARY,
    UNCHAINED_MONOGRAPH,
    ReportGroup,
    ReportItem,
    classify_book_stratum,
    core_matn_for_matching,
    extract_cited_sources,
    group_reports,
    is_derivative_compendium,
)

KAFI, TAHDHIB, FAQIH = "11005", "10083", "11021"
WASAIL, WAFI, JAMI, BIHAR, MUSTADRAK, BURHAN, NUR = "11025", "71660", "10565", "71860", "11015", "71664", "12024"
MAHASIN, SULAYM, MAKARIM = "15101", "15224", "27049"

CHAIN = "علي بن إبراهيم عن أبيه عن ابن أبي عمير عن حماد عن الحلبي عن أبي عبد الله عليه السلام قال:"
SHAKK = (
    "إذا شككت فلم تدر أثلاثا صليت أم أربعا ولم يذهب وهمك إلى شيء فسلم ثم صل ركعتين وأنت جالس "
    "تقرأ فيهما بأم الكتاب فإن كنت صليت ثلاثا كانت هاتان تمام الأربع"
)
SERMON = (
    "أيها الناس إن الدنيا دار فناء والآخرة دار بقاء فخذوا من ممركم لمقركم ولا تهتكوا أستاركم عند من يعلم أسراركم. "
    "وأخرجوا من الدنيا قلوبكم قبل أن تخرج منها أبدانكم ففيها اختبرتم ولغيرها خلقتم. "
    "إن المرء إذا هلك قال الناس ما ترك وقالت الملائكة ما قدم. "
    "من صام يوما في الحر فأصابه ظمأ وكل الله به ألف ملك يمسحون وجهه ويبشرونه. "
    "ومن أفطر متعمدا في شهر رمضان فعليه عتق رقبة أو صيام شهرين متتابعين أو إطعام ستين مسكينا. "
    "وإن الصدقة تدفع ميتة السوء وتزيد في العمر وتنفي الفقر. "
    "وصلة الأرحام تزكي الأعمال وتنمي الأموال وتيسر الحساب. "
    "وحسن الخلق يذيب الخطيئة كما تذيب الشمس الجليد. "
    "والحياء والإيمان مقرونان في قرن فإذا ذهب أحدهما تبعه صاحبه. "
    "وكفى بالموت واعظا وكفى بالتقى غنى وكفى بالعبادة شغلا."
)
KAFFARA = "ومن أفطر متعمدا في شهر رمضان فعليه عتق رقبة أو صيام شهرين متتابعين أو إطعام ستين مسكينا."

_uids = count(1)


def report(book: str, matn: str, isnad: str | None = CHAIN, **more: object) -> ReportItem:
    layer = more.get("layer")
    return ReportItem(
        uid=f"{book}-{next(_uids)}",
        source_book_id=book,
        stratum=classify_book_stratum(book, None, layer),  # type: ignore[arg-type]
        isnad_raw=isnad,
        matn_raw=matn,
        **more,  # type: ignore[arg-type]
    )


def books(items: list[ReportItem]) -> list[str]:
    return sorted(item.source_book_id for item in items)


def shape(groups: list[ReportGroup]) -> list[tuple[object, ...]]:
    return [
        (
            g.group_id,
            g.origin_class,
            g.canonical_head.uid,
            [i.uid for i in g.primary_witnesses],
            [i.uid for i in g.secondary_citations],
            g.cited_sources,
            g.match_methods,
        )
        for g in groups
    ]


# --- Strata --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("book", "tier", "layer", "stratum"),
    [
        (KAFI, None, None, FOUR_BOOKS),
        ("11002", "FOUR_BOOKS", None, FOUR_BOOKS),
        (MAHASIN, "1B", "primary_text", STAGE2_PRIMARY),
        (MAHASIN, None, "embedded_letter", STAGE2_PRIMARY),
        (MAHASIN, "1B", "modern_mustadrak", EDITORIAL),
        (MAHASIN, "1B", "editorial_supplement", EDITORIAL),
        (MAHASIN, "1B", "author_commentary", EDITORIAL),
        (MAHASIN, "1B", "unmarked_text", EDITORIAL),
        (BIHAR, "2/3", None, SECONDARY),
        (WASAIL, "collection", "primary_text", SECONDARY),
        (MAKARIM, "collection", "unmarked_text", SECONDARY),
        (SULAYM, "1B", "primary_text", SECONDARY),  # quarantined: its attribution is disputed
    ],
)
def test_stratum_of_a_book(book: str, tier: str | None, layer: str | None, stratum: str) -> None:
    assert classify_book_stratum(book, tier, layer) == stratum


def test_only_works_that_requote_others_are_derivative() -> None:
    assert all(map(is_derivative_compendium, (WASAIL, WAFI, JAMI, BIHAR, MUSTADRAK, BURHAN, NUR)))
    assert not any(map(is_derivative_compendium, (KAFI, MAHASIN, MAKARIM, SULAYM)))


# --- Cited sources ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("book", "isnad", "matn", "sources"),
    [
        (WASAIL, "محمد بن يعقوب، عن علي بن إبراهيم، عن أبيه، عن أبي عبد الله عليه السلام", "قال: كذا", [KAFI]),
        (WASAIL, "محمد بن الحسن بإسناده عن الحسين بن سعيد", "قال: كذا", [TAHDHIB, "11002"]),
        (WASAIL, "محمد بن علي بن الحسين بإسناده عن زرارة", "قال: كذا", [FAQIH]),
        (WAFI, "الكافي، 3/ 351/ 3/ 1 علي عن أبيه عن ابن أبي عمير", "قال كذا", [KAFI]),
        (JAMI, None, "كا 405 ج 1 - علي بن إبراهيم عن أبيه عن ابن أبي عمير قال كذا", [KAFI]),
        (JAMI, None, "ك 405 ج 1 - فقه الرضا عليه السلام قال كذا", [MUSTADRAK]),
        (BIHAR, None, "يد: ابن الوليد، عن الصفار، عن البرقي قال: كذا", ["15046"]),
        (BIHAR, None, "ك: ابن الوليد، عن الصفار، عن البرقي قال: كذا", ["27045"]),
        (BIHAR, None, "ثواب الأعمال: عن محمد بن موسى بن المتوكل قال: كذا", ["15151"]),
        (NUR, None, "في كتاب الخصال عن أبي عبد الله عليه السلام قال: كذا", ["15339"]),
        (MUSTADRAK, "فقه الرضا عليه السلام", ": كذا وكذا", ["10112"]),
        (MUSTADRAK, "كتاب زيد النرسي", ": عن أبي عبد الله عليه السلام قال: كذا", ["86022", "كتاب زيد النرسي"]),
        (MUSTADRAK, "القطب الراوندي في لب اللباب", ": عن النبي صلى الله عليه وآله قال: كذا", ["لب اللباب"]),
    ],
)
def test_source_a_compendium_cites(book: str, isnad: str | None, matn: str, sources: list[str]) -> None:
    assert extract_cited_sources(isnad, matn, book) == sources


@pytest.mark.parametrize(
    ("book", "isnad", "matn"),
    [
        (WASAIL, "وعنه، عن أبيه، عن ابن أبي عمير", "قال: كذا"),  # carries on from the entry before
        (WASAIL, "وبإسناده عن الحسين بن سعيد", "قال: كذا"),
        (BIHAR, None, "ومنه: عن أبيه، عن سعد قال: كذا"),
        (KAFI, "محمد بن يعقوب، عن علي بن إبراهيم", "قال: كذا"),  # not a book that re-quotes
    ],
)
def test_no_source_where_none_is_named(book: str, isnad: str | None, matn: str) -> None:
    assert extract_cited_sources(isnad, matn, book) == []


# --- The statement itself --------------------------------------------------------


def test_core_is_the_same_under_each_books_frame() -> None:
    core = core_matn_for_matching(CHAIN, SHAKK, KAFI)
    assert core.split()[0] == normalise_arabic_persian("إذا")
    assert core == core_matn_for_matching("الكافي، 3/ 351/ 3/ 1 علي عن أبيه عن ابن أبي عمير عن أبي عبد الله ع", f"قال {SHAKK}", WAFI)
    assert core == core_matn_for_matching(None, f"كا: علي، عن أبيه، عن ابن أبي عمير، عن أبي عبد الله عليه السلام قال: {SHAKK}", BIHAR)
    assert core == core_matn_for_matching(CHAIN, f"{SHAKK}.\nأقول: ويأتي ما يدل على ذلك.", WASAIL)


def test_cross_reference_has_no_text_of_its_own() -> None:
    chain = "وعنه، عن أحمد بن محمد، عن ابن محبوب، عن أبي عبد الله عليه السلام"
    assert core_matn_for_matching(chain, "مثله.", WASAIL) == ""
    assert core_matn_for_matching(chain, "قال: لا بأس به.", WASAIL) != ""


# --- Grouping --------------------------------------------------------------------


def test_repeats_across_the_books_make_one_early_group() -> None:
    kafi = report(KAFI, SHAKK, compiler_death_ah=329)
    tahdhib = report(TAHDHIB, SHAKK.replace("أثلاثا", "ثلاثا").replace("وأنت جالس", "من جلوس"), compiler_death_ah=460)
    late = [
        report(WASAIL, f"{SHAKK}.\nورواه الشيخ بإسناده عن محمد بن يعقوب.", f"محمد بن يعقوب، عن {CHAIN}"),
        report(WAFI, f"قال {SHAKK}", "الكافي، 3/ 351/ 3/ 1 علي عن أبيه عن ابن أبي عمير عن أبي عبد الله ع"),
        report(JAMI, f"كا 351 ج 3 - {CHAIN} {SHAKK}", None),
        report(BIHAR, f"كا: علي، عن أبيه، عن ابن أبي عمير، عن أبي عبد الله عليه السلام قال: {SHAKK}", None),
    ]
    editorial = report(MAHASIN, SHAKK, layer="modern_mustadrak")
    unrelated = report(KAFI, "الصلاة عمود الدين مثلها كمثل عمود الفسطاط إذا ثبت العمود ثبتت الأوتاد والأطناب")

    [group, other] = group_reports([*late, editorial, tahdhib, unrelated, kafi])

    assert group.origin_class == EARLY_PRIMARY
    assert group.canonical_head is kafi
    assert group.primary_witnesses == [kafi, tahdhib]
    assert books(group.secondary_citations) == sorted([WASAIL, WAFI, JAMI, BIHAR, MAHASIN])
    assert group.cited_sources == [KAFI, TAHDHIB, "11002"]  # Wasa'il adds «ورواه الشيخ»
    assert {"exact_core", "near_match"} <= set(group.match_methods)
    assert other.primary_witnesses == [unrelated]


def test_order_of_the_items_makes_no_difference() -> None:
    items = [
        report(KAFI, SERMON),
        report(WASAIL, KAFFARA),
        report(BIHAR, SERMON),
        report(KAFI, SHAKK),
        report(TAHDHIB, SHAKK),
        report(JAMI, SHAKK),
        report(WASAIL, "لا بأس"),
    ]
    expected = shape(group_reports(items))
    for seed in range(5):
        assert shape(group_reports(random.Random(seed).sample(items, len(items)))) == expected


def test_legal_excerpt_goes_under_the_long_report_it_was_cut_from() -> None:
    parent = report(KAFI, SERMON)
    excerpt = report(WASAIL, f"في حديث قال: {KAFFARA} وإن الصدقة تدفع ميتة السوء وتزيد في العمر وتنفي الفقر.")
    [group] = group_reports([excerpt, parent])
    assert (group.primary_witnesses, group.secondary_citations) == ([parent], [excerpt])
    assert group.match_methods == ["excerpt"]


def test_an_excerpt_does_not_join_two_reports_that_share_it() -> None:
    first = report(KAFI, SERMON)
    second = report(
        MAHASIN,
        "كتب إليه رجل يسأله عن مسائل فأجابه إن الوضوء مرة مرة والغسل من الجنابة فريضة والزكاة في تسعة أشياء. "
        f"{KAFFARA} والحج واجب على من استطاع إليه سبيلا والعمرة مثله والجهاد على الكفاية مع إمام عادل.",
    )
    excerpt = report(WASAIL, KAFFARA)
    groups = group_reports([first, second, excerpt])
    assert len(groups) == 2
    assert sum(excerpt in g.secondary_citations for g in groups) == 1


def test_bare_answers_to_different_questions_stay_apart() -> None:
    chain = "محمد بن يحيى عن أحمد بن محمد عن ابن محبوب عن أبي عبد الله عليه السلام"
    bare = [report(KAFI, "قال: لا بأس.", chain), report(WASAIL, "قال: لا بأس.", chain)]
    asked = [
        report(KAFI, "سألته عن الرجل يصلي وفي ثوبه دم البراغيث فقال: لا بأس.", chain),
        report(WASAIL, "سألته عن بيع الثمرة قبل بدو صلاحها سنتين فقال: لا بأس.", chain),
    ]
    groups = group_reports([*bare, *asked])
    assert len(groups) == 4
    assert [g.match_methods for g in groups if g.canonical_head in bare] == [["too_short_to_match"]] * 2


def test_same_question_with_the_opposite_answer_is_another_report() -> None:
    question = "سألته عن الرجل يحتجم وهو صائم في شهر رمضان ويخاف على نفسه الضعف"
    kafi = report(KAFI, f"{question} فقال: لا بأس بذلك إذا لم يخف ضعفا شديدا")
    same = report(WASAIL, f"{question}، قال: لا بأس بذلك إذا لم يخف ضعفا شديدا.")
    opposite = report(TAHDHIB, f"{question} فقال: لا يجوز ذلك وعليه القضاء والكفارة")
    groups = group_reports([kafi, same, opposite])
    assert sorted(books([*g.primary_witnesses, *g.secondary_citations]) for g in groups) == [
        [TAHDHIB],
        [KAFI, WASAIL],
    ]


def test_late_text_around_a_primary_sentence_is_not_attested_by_it() -> None:
    sentence = report(KAFI, KAFFARA)
    late = report(BIHAR, SERMON, None)
    assert [g.origin_class for g in group_reports([sentence, late])] == [EARLY_PRIMARY, LATE_ORPHAN]
    # Unless it cites that book, opens with the report and only runs on.
    quoted = report(WASAIL, f"{KAFFARA} {SERMON[:180]}", f"محمد بن يعقوب، عن {CHAIN}")
    [group] = group_reports([sentence, quoted])
    assert (group.origin_class, group.match_methods) == (EARLY_PRIMARY, ["opens_with_cited"])


def test_late_report_with_no_early_witness_names_the_source_it_cites() -> None:
    riza = report(MUSTADRAK, f": {SHAKK}", "فقه الرضا عليه السلام")
    lost = report(MUSTADRAK, f": عن أبي عبد الله عليه السلام قال: {KAFFARA}", "كتاب زيد النرسي")
    alone = report(MAKARIM, "من غسل يده قبل الطعام وبعده عاش في سعة وعوفي من بلوى جسده", None)
    by_head = {g.canonical_head.uid: g for g in group_reports([riza, lost, alone])}

    assert by_head[riza.uid].origin_class == by_head[lost.uid].origin_class == LATE_ORPHAN
    assert by_head[riza.uid].primary_witnesses == []
    assert by_head[riza.uid].cited_sources == ["10112"]
    assert "كتاب زيد النرسي" in by_head[lost.uid].cited_sources
    # A standalone work without chains quotes nobody: it may itself be the source.
    assert by_head[alone.uid].origin_class == UNCHAINED_MONOGRAPH


def test_quarantined_and_editorial_texts_are_never_primary_witnesses() -> None:
    sulaym = report(SULAYM, SHAKK, None)
    [group] = group_reports([sulaym, report(BIHAR, SHAKK, None)])
    assert (group.origin_class, group.primary_witnesses) == (UNCHAINED_MONOGRAPH, [])
    assert group.canonical_head is sulaym
    [group] = group_reports([report(MAHASIN, SHAKK, layer="modern_mustadrak")])
    assert (group.origin_class, group.primary_witnesses) == (LATE_ORPHAN, [])


# --- Looking for the original --------------------------------------------------------


@pytest.fixture
def db() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = Session(engine)
    for number, (book_id, matn) in enumerate([(KAFI, SERMON), (KAFI, KAFFARA), (TAHDHIB, SHAKK)], start=1):
        book = session.query(Book).filter_by(source_book_id=book_id).one_or_none()
        if book is None:
            book = Book(source_book_id=book_id, title_original="الكافي", title_normalised="", source_url="u")
            session.add(book)
            session.flush()
        session.add(
            Hadith(
                public_id=f"h-{number}",
                book_id=book.id,
                sequence_in_book=number,
                sequence_in_page=1,
                volume_start=1,
                page_start=number,
                page_end=number,
                full_text_raw=matn,
                full_text_normalised=normalise_arabic_persian(matn),
                isnad_raw=CHAIN,
                matn_raw=matn,
                matn_normalised=normalise_arabic_persian(matn),
                source_url="u",
                review_status="rejected_non_hadith_fragment" if number == 2 else "pending",
            )
        )
    staged = [
        (MAHASIN, "1B", "primary_text", CHAIN, "من قرأ آية الكرسي عند منامه لم يخف الفالج ومن قرأها بعد كل فريضة لم يضره ذو حمة"),
        (MAHASIN, "1B", "modern_mustadrak", CHAIN, "من سرح لحيته سبعين مرة وعدها مرة مرة لم يقربه الشيطان أربعين يوما"),
        (WASAIL, "collection", "unmarked_text", "محمد بن يعقوب، عن علي بن إبراهيم", "قال: تقدم شرحه في موضعه"),
        (WASAIL, "collection", "unmarked_text", "وعنه، عن أبيه، عن ابن محبوب", "قال: من كنس مسجدا يوم الخميس فأخرج منه من التراب ما يذر في العين غفر له"),
    ]
    for page, (book_id, tier, layer, isnad, matn) in enumerate(staged, start=1):
        session.add(
            StagedReport(
                id=page,
                source_book_id=book_id,
                tier=tier,
                volume=1,
                start_page=page,
                end_page=page,
                layer=layer,
                isnad_raw=isnad,
                matn_raw=matn,
                matn_norm=normalise_arabic_persian(matn),
                source_url="u",
            )
        )
    session.commit()
    rebuild_fts_indexes(session, tables=("hadiths_fts", "staged_reports_fts"))
    return session


def test_probe_recovers_the_early_parent_of_a_late_quotation(db: Session) -> None:
    quote = report(WASAIL, f"في حديث قال: {KAFFARA}", f"محمد بن يعقوب، عن {CHAIN}")
    assert group_reports([quote])[0].origin_class == LATE_ORPHAN

    [group] = group_reports([quote], verify_orphans_in_db=db)

    assert group.origin_class == EARLY_PRIMARY
    assert [i.uid for i in group.primary_witnesses] == ["h-1"]  # not h-2, a rejected fragment
    assert group.canonical_head.source_book_id == KAFI
    assert group.canonical_head.extra["recovered_by_orphan_probe"] is True
    assert group.secondary_citations == [quote]
    assert "recovered_by_orphan_probe" not in quote.extra
    assert {"excerpt", "orphan_probe"} <= set(group.match_methods)


def test_probe_recovers_a_stage2_original_but_not_an_editors_addition(db: Session) -> None:
    kursi = report(BIHAR, "سن: من قرأ آية الكرسي عند منامه لم يخف الفالج ومن قرأها بعد كل فريضة لم يضره ذو حمة", None)
    beard = report(BIHAR, "من سرح لحيته سبعين مرة وعدها مرة مرة لم يقربه الشيطان أربعين يوما", None)
    by_origin = {g.origin_class: g for g in group_reports([kursi, beard], verify_orphans_in_db=db)}
    assert books(by_origin[EARLY_PRIMARY].primary_witnesses) == [MAHASIN]
    assert by_origin[LATE_ORPHAN].secondary_citations == [beard]


def test_probe_does_not_take_a_sentence_for_the_whole_text(db: Session) -> None:
    around = "وصية طويلة ذكر فيها آداب السفر ومعاشرة الإخوان وزيارة القبور وعيادة المرضى وتشييع الجنائز وإفشاء السلام"
    after = (
        "ثم أوصاه بمداراة الجيران ومواساة الفقراء وكتمان الأسرار ومحاسبة النفس والقناعة بالكفاف وترك المراء ولزوم "
        "الصمت ومجالسة العلماء والرفق بالخدم وحفظ الأمانة ووفاء العهد وصدق الحديث والإحسان إلى الأيتام"
    )
    late = report(BIHAR, f"{around} {SHAKK} {after}", None)
    [group] = group_reports([late], verify_orphans_in_db=db)
    assert (group.origin_class, group.primary_witnesses) == (LATE_ORPHAN, [])


def test_probe_joins_two_quotations_of_one_report(db: Session) -> None:
    first = report(WASAIL, KAFFARA)
    second = report(BIHAR, "وحسن الخلق يذيب الخطيئة كما تذيب الشمس الجليد والحياء والإيمان مقرونان في قرن", None)
    assert len(group_reports([first, second])) == 2
    [group] = group_reports([first, second], verify_orphans_in_db=db)
    assert [i.uid for i in group.primary_witnesses] == ["h-1"]
    assert books(group.secondary_citations) == [WASAIL, BIHAR]


def test_probe_leaves_a_true_orphan_and_a_bare_answer_alone(db: Session) -> None:
    orphan = report(MUSTADRAK, ": من زار أخاه المؤمن في منزله من غير حاجة كتب من زوار الرحمن", "كتاب زيد النرسي")
    bare = report(WASAIL, "قال: لا بأس.")
    groups = group_reports([orphan, bare], verify_orphans_in_db=db)
    assert [g.origin_class for g in groups] == [LATE_ORPHAN, LATE_ORPHAN]
    assert sorted(g.match_methods for g in groups) == [["single"], ["too_short_to_match"]]


def test_probe_reads_the_source_of_a_continuation_from_the_entry_before(db: Session) -> None:
    row = db.get(StagedReport, 4)
    item = report(WASAIL, row.matn_raw, row.isnad_raw, volume=1)
    item.uid = f"collection:{WASAIL}:1:4:4"
    [group] = group_reports([item], verify_orphans_in_db=db)
    assert (group.origin_class, group.cited_sources) == (LATE_ORPHAN, [KAFI])
    assert "source_from_entry_before" in group.match_methods


def test_thousands_of_reports_are_grouped_without_comparing_every_pair() -> None:
    words = [f"{a}{b}{c}" for a in "بتثجحخدذرز" for b in "سشصضطظعغفق" for c in "كلمنهي"]
    rng = random.Random(7)
    texts = [" ".join(rng.sample(words, 30)) for _ in range(1000)]
    items = [report(book, text) for text in texts for book in (KAFI, WASAIL, BIHAR)]
    groups = group_reports(items)
    assert len(groups) == 1000
    assert all(len(g.primary_witnesses) == 1 and len(g.secondary_citations) == 2 for g in groups)
