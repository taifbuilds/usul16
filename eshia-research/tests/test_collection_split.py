"""Each boundary of the splitter: one case that must cut and a look-alike that must not."""

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from eshia_research.collection_split import _REPORT, Rule, follow, missing_numbers, split_book, split_volume
from eshia_research.db import Base
from eshia_research.models import Book, Page, StagedChain, StagedReport
from eshia_research.stage2_extract import _split_isnad_and_matn

HADITH = "حدثنا أحمد بن محمد عن أبيه عن الصادق قال الصلاة عمود الدين"


def numbers(paragraphs: list[str], rule: Rule) -> list[int | None]:
    return [piece.number for piece in split_volume([(1, paragraphs)], rule)]


def test_the_count_is_followed_past_a_lost_number_but_not_to_a_year():
    paragraphs = [f"{n} - {HADITH}" for n in (1, 2, 4)]
    paragraphs.insert(2, f"260 - {HADITH}")
    assert numbers(paragraphs, Rule("20 -")) == [1, 2, 4]
    assert missing_numbers([1, 2, 4]) == [3]


def test_the_count_restarts_only_where_the_book_does():
    seen = [1, 2, 3, 1, 2, 3]
    assert [seen[i] for i in follow(seen, restarts=True)] == seen
    assert len(follow(seen, restarts=False)) == 3


def test_the_count_survives_a_lost_stretch_but_not_a_stray_number():
    seen = [1, 2, 3, 4, 30, 31, 32, 33, 34, 900, 35]
    assert [seen[i] for i in follow(seen, restarts=True)] == [n for n in seen if n != 900]


def test_a_heading_names_the_chapter_but_a_sentence_like_one_does_not():
    pieces = split_volume([(1, ["باب فضل الصلاة", f"1 - {HADITH}", f"2 - {HADITH}", "فصلّى ركعتين ثم انصرف إلى أهله", "فَصَلِّ على محمد وآله"])], Rule("20 -"))
    assert [p.chapter for p in pieces] == ["باب فضل الصلاة"] * 2
    assert pieces[1].text.endswith("وآله")


def test_running_prose_is_cut_into_passages_that_count_as_reports_only_when_they_open_like_one():
    prose = "ثم يصلي ركعتين ويدعو بما شاء من الدعاء " * 6 + "."
    pieces = split_volume([(1, [prose, f"{HADITH} " * 5 + ".", prose])], Rule(prose=True))
    assert [p.marked for p in pieces] == [False, True, False]


def test_the_next_verse_ends_a_report_but_a_verse_quoted_in_it_does_not():
    split = lambda line: split_volume([(1, [f"99-/1 - {HADITH}", line, "الحمد لله رب العالمين"])], Rule("99-/20 -"))  # noqa: E731
    assert [p.marked for p in split("قوله تعالى:")] == [True, False]
    assert len(split("قوله تعالى: الرحمن الرحيم")) == 1


def test_an_opening_starts_a_report_unless_the_last_one_is_unfinished():
    rule = Rule(opening=_REPORT)
    assert len(split_volume([(1, [f"{HADITH}.", HADITH])], rule)) == 2
    assert len(split_volume([(1, [f"{HADITH} ثم قال", HADITH])], rule)) == 1


def test_a_misprinted_number_still_starts_a_report_but_a_page_reference_does_not():
    rule = Rule("59 (20)", opening=r"\d+\s*\(\s*\d+\s*\)")
    paragraphs = [f"57 (18) {HADITH}", f"581 (19) {HADITH}", f"59 (20) {HADITH}", f"174 ج 3 {HADITH}"]
    assert numbers(paragraphs, rule) == [57, None, 59]


def test_text_nothing_claims_is_kept_and_marked_as_such():
    pieces = split_volume([(1, ["هذه مقدمة المؤلف في فضل العلم وأهله", f"1 - {HADITH}", f"2 - {HADITH}"])], Rule("20 -"))
    assert [p.marked for p in pieces] == [False, True, True]


def test_a_short_saying_counts_when_numbered_but_a_stray_scrap_does_not():
    assert numbers(["العقل زين", f"1 - {HADITH}", "2 - العقل زين", f"3 - {HADITH}"], Rule("20 -")) == [1, 2, 3]


def test_the_compilers_remark_is_set_apart_only_after_a_hadith():
    pieces = split_volume([(1, [f"1 - {HADITH}", "أقول: وتقدم ما يدل على ذلك"])], Rule("20 -"))
    assert (pieces[0].note or "").startswith("أقول")
    assert split_volume([(1, ["أقول: وتقدم ما يدل على ذلك"])], Rule("20 -"))[0].note is None


def test_an_index_ends_the_book_but_a_mid_volume_list_of_contents_does_not():
    page = lambda n, *extra: (n, [f"{n} - {HADITH}", *extra])  # noqa: E731
    contents = ["فهرس الأبواب", "باب فضل الصلاة وثوابها وما جاء فيها"]
    assert len(split_volume([*(page(n) for n in range(1, 10)), (10, contents)], Rule("20 -"))) == 9
    middle = [page(1), page(2, *contents), *(page(n) for n in range(3, 10))]
    assert [p.number for p in split_volume(middle, Rule("20 -")) if p.number] == list(range(1, 10))


def test_a_follow_up_question_has_no_chain_but_a_narrated_one_does():
    assert _split_isnad_and_matn("[٥٦] وسألته عن الدواء ، هل يصلح بالنبيذ؟ قال : لا")[0] is None
    assert _split_isnad_and_matn("علي بن جعفر عن أخيه موسى قال: سألته عن الدواء")[0]


def _book(html: str | None) -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = Session(engine)
    book = Book(source_book_id="1", title_original="كتاب", title_normalised="كتاب", source_url="u", volume_count=1)
    db.add(book)
    db.flush()
    db.add(Page(book_id=book.id, volume_number=1, page_number=1, source_url="u/1/1", checksum="c", text_raw=HADITH, html_raw=html))
    db.commit()
    return db


def test_a_book_is_stored_without_chains_and_never_twice():
    db = _book(f'<table><tr><td class="book-page-show"><p>1 - {HADITH}</p><p>2 - {HADITH}</p></td></tr></table>')
    for _ in range(2):
        assert split_book(db, "1", Rule("20 -")).reports == 2
    assert [(r.tier, r.report_number) for r in db.scalars(select(StagedReport))] == [("collection", "1"), ("collection", "2")]
    assert db.scalar(select(StagedChain)) is None


def test_a_page_without_html_stops_the_split():
    with pytest.raises(ValueError, match="no stored HTML"):
        split_book(_book(None), "1", Rule("20 -"))


def test_a_report_can_begin_on_the_line_of_its_heading():
    rule = Rule("^ (20)", restarts=True)
    pieces = split_volume([(1, [f"^ 2 - باب فضل العلم ^ 1106 (1) كا {HADITH}", f"(2) ك {HADITH}", f"3 يب {HADITH}"])], rule)
    assert [(p.number, p.chapter.strip()) for p in pieces] == [(n, "^ 2 - باب فضل العلم") for n in (1, 2, 3)]
    # A footnote mark inside a sentence is not a report.
    assert len(split_volume([(1, [f"(1) كا {HADITH}", f"قال (2) {HADITH}"])], rule)) == 1
