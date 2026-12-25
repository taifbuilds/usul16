from eshia_research.normalise import normalise_arabic_persian as n
from eshia_research.rijal.chain_register import NameReader, QuotedNames, SpellingIndex, _folded, _spellings, _unattested, _without_nisbas

FIRST = {n(w) for w in "محمد أحمد علي الحسن الحسين وهب عمير سلمان الخصال_".split()}


def read(token: str) -> list[str]:
    return NameReader(FIRST, {n("ابن عباس")}, [n("بصائر الدرجات")]).read(n(token))


def test_book_sigla_are_not_part_of_the_name():
    assert read("كا : محمد بن يحيى") == [n("محمد بن يحيى")]
    assert read("بصائر الدرجات أحمد بن محمد") == [n("أحمد بن محمد")]
    assert read("بصائر الدرجات") == []
    # here the man stands before the colon and his report after it
    assert read("سلمان الفارسي رض : ما من عبد") == [n("سلمان الفارسي")]


def test_joined_men_are_split_but_a_name_beginning_with_waw_is_not():
    assert read("محمد بن الحسين وعبدالله بن محمد") == [n("محمد بن الحسين"), n("عبد الله بن محمد")]
    assert read("وهب بن محمد") == [n("وهب بن محمد")]


def test_kunya_keeps_the_catalogue_spelling():
    assert read("أبي الطيب") == [n("ابو الطيب")]
    assert read("أحمد ابني الحسن") == [n("أحمد بن الحسن")]
    assert read("ابن أبي عمير") == [n("ابن أبي عمير")]


def test_report_text_is_not_a_name():
    assert read("لا ينجس الماء") == []
    assert read("أبيه") == []
    assert read("أبيه علي بن محمد") == [n("علي بن محمد")]


def test_one_wrong_letter_is_a_misspelling_unless_it_makes_another_name():
    index = SpellingIndex([n("علي بن الحسن الطاطري"), n("محمد بن الحسين")])
    assert index.nearest(n("علي بن الحسن الطاصري")) == n("علي بن الحسن الطاطري")
    assert index.nearest(n("علي بن الحسين الطاطري")) is None


def test_article_is_optional_on_a_first_name_only():
    variants = set(_spellings(n("فضيل بن يسار")))
    assert n("الفضيل بن يسار") in variants
    assert n("فضيل ال بن يسار") not in variants


def test_an_extra_nisba_counts_only_where_the_biography_gives_it_to_him():
    biography = _folded(n("محمد بن عمارة الذهلي الكوفي من أصحاب الصادق " + "كلمة " * 20 + "السكري"))
    form = n("محمد بن عمارة")
    assert not _unattested(n("محمد بن عمارة الكوفي"), form, biography)
    assert _unattested(n("محمد بن عمارة السكري"), form, biography)
    assert not _unattested(n("العلاء بن رزين"), n("علا بن رزين"), [])  # only spelt otherwise


def test_only_nisbas_are_dropped_never_a_father():
    assert list(_without_nisbas(n("سعد بن سعد الأشعري القمي"))) == [n("سعد بن سعد الأشعري"), n("سعد بن سعد")]
    assert list(_without_nisbas(n("محمد بن أحمد بن الوليد"))) == []


def test_the_fuller_name_an_author_quotes_is_his_but_a_different_forebear_is_not():
    names = QuotedNames([(7, n("محمد بن الحسن بن أحمد: قال النجاشي: «محمد بن الحسن بن أحمد بن الوليد أبو جعفر: ثقة»"))])
    assert names.find(n("محمد بن الحسن بن أحمد بن الوليد")) == [7]
    assert names.find(n("محمد بن الحسن بن أحمد بن داود")) == []
