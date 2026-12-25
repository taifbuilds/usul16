"""Each verdict formula is paired with a near-identical text that must not fire."""

from eshia_research.normalise import normalise_arabic_persian as n
from eshia_research.rijal.title_verdicts import Entry, read_title_verdicts, title_key

LEDGER = "وقع بهذا العنوان في أسناد كثير من الروايات تبلغ مائة مورد."


def read(*entries: tuple[int, str, str, bool]):
    return read_title_verdicts(
        Entry(number, number, n(title), n(f"{number}- {title}: {text}"), proxy)
        for number, title, text, proxy in entries
    )


def who(verdicts, title: str) -> int | None:
    return verdicts.referent.get(title_key(title))


def test_named_verdict_identifies_the_bare_title():
    v = read(
        (1, "محمد بن مسلم", LEDGER + " أقول: محمد بن مسلم هذا، هو محمد بن مسلم بن رياح.", True),
        (2, "محمد بن مسلم بن رياح", "ثقة.", False),
        (3, "محمد بن مسلم الحميري", "من أصحاب الصادق.", False),
    )
    assert who(v, "محمد بن مسلم") == 2


def test_shared_verdict_identifies_nobody_even_mid_entry():
    people = ((2, "جعفر بن سماعة", "ثقة.", False), (3, "جعفر بن بشير", "ثقة.", False))
    tail = " ثم روى الكليني حديثا آخر." * 30
    for text in (" أقول: جعفر هذا مشترك بين جماعة.", " ثم إن جعفرا هذا مشترك بين جماعة." + tail):
        v = read((1, "جعفر", LEDGER + text, True), *people)
        assert who(v, "جعفر") is None
        assert title_key("جعفر") in v.shared


def test_next_entry_verdict_but_not_when_hedged_or_denied():
    def verdict(remark):
        return who(
            read(
                (1, "موسى بن القاسم", f"{LEDGER} أقول: {remark}", True),
                (2, "موسى بن القاسم بن معاوية", "ثقة.", False),
            ),
            "موسى بن القاسم",
        )

    assert verdict("هذا متحد مع من بعده.") == 2
    assert verdict("يحتمل اتحاده مع من بعده.") is None
    assert verdict("لا يمكن اتحاده مع من بعده.") is None


def test_name_longer_than_any_entry_is_not_cut_down_to_a_bare_title():
    v = read(
        (1, "أبان", LEDGER, True),
        (2, "السندي بن محمد", "ثقة. أقول: تقدمت ترجمته بعنوان أبان بن محمد.", False),
    )
    assert who(v, "أبان") is None


def test_own_biography_counting_a_shorter_title():
    v = read(
        (1, "زرارة بن أعين", "ثقة. وقع بعنوان زرارة في أسناد كثير من الروايات.", False),
        (2, "زرارة بن أوفى", "من أصحاب رسول الله.", False),
    )
    assert who(v, "زرارة") == 1
    assert who(v, "زرارة بن أوفى") is None


def test_title_key_folds_case_but_not_people():
    assert title_key("أبي بصير") == title_key("أبو بصير")
    assert title_key("عبد الرحمان ابن الحجاج") == title_key("عبد الرحمن بن الحجاج")
    assert title_key("محمد بن مسلم") != title_key("مسلم بن محمد")
