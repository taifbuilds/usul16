from eshia_research.normalise import normalise_arabic_persian as n
from eshia_research.rijal.chain_context import BiographyIndex, ChainContext, fits, name_words


def words(name: str) -> list[str]:
    return name_words(n(name))


def test_a_name_may_be_shortened_or_misspelt_once_but_not_made_another():
    assert fits(words("عمر بن اذنية"), words("عمر بن أذينة")) == (0, 1)
    assert fits(words("أحمد بن عقدة"), words("أحمد بن محمد بن سعيد بن عقدة")) == (2, 0)
    assert fits(words("نضر بن سعيد"), words("نصر بن سعد")) is None  # two slips
    known = frozenset(words("أحمد بن محمد"))
    assert fits(words("محمد بن عقدة"), words("أحمد بن محمد بن عقدة"), known) is None  # his father
    assert fits(words("عبد الرحمن بن علي"), words("عبد الله بن علي")) is None


def chains(name: str, *, teacher: str, student: str) -> list[list[list[str]]]:
    return [[[n(student)], [n(name)], [n(teacher)]]]


OTHERS = [[[n(f"راو{i}")], [n(f"شيخ{i}")]] for i in range(3000)]


def context(extra) -> ChainContext:
    known = n("علي بن الحزور")
    built = ChainContext(
        [*chains(known, teacher="الأصبغ", student="صالح بن الأسود"), *extra, *OTHERS], {known: 7}, frozenset()
    )
    built.add(7, known)
    return built


def test_the_same_neighbours_identify_a_misspelt_name():
    built = context(chains(n("علي بن الخرور"), teacher="الأصبغ", student="صالح بن الأسود"))
    match = built.match(n("علي بن الخرور"))
    assert match and match.bearer == 7


def test_a_like_name_among_other_men_is_left_alone():
    built = context(chains(n("علي بن الخرور"), teacher="شعبة", student="يزيد"))
    assert built.match(n("علي بن الخرور")) is None


def test_a_biography_counts_only_when_it_names_his_neighbours():
    filler = [(i, 1, f"{n('زيد')} {i}", n("شيخ من أهل البصرة")) for i in range(10, 1000)]
    entry = (1, 1, n("عدي بن ثابت الأنصاري"), n("عدي بن ثابت الأنصاري روى عن البراء وزر بن حبيش"))
    index = BiographyIndex([entry, *filler], [n("زر بن حبيش"), n("شعبة")], frozenset())
    assert [m.bearer for m in index.match(n("عدي بن ثابت"), [n("زر بن حبيش")])] == [1]
    assert index.match(n("عدي بن ثابت"), [n("شعبة")]) == []


def test_the_more_men_share_a_name_the_more_evidence_it_takes():
    filler = [(i, 1, n(f"زيد بن بكر رقم{i}"), n("روى عن شعبة" if i % 50 == 0 else "شيخ")) for i in range(10, 1000)]
    common = [(i, 1, n("أحمد بن محمد"), n("شيخ")) for i in range(2000, 2100)]
    rare = (1, 1, n("نهشل بن سعيد"), n("روى عن شعبة"))
    known = (2, 1, n("أحمد بن محمد الوراق"), n("روى عن شعبة"))
    index = BiographyIndex([rare, known, *common, *filler], [n("شعبة")], frozenset())
    assert [m.bearer for m in index.match(n("نهشل بن سعيد"), [n("شعبة")])] == [1]
    assert index.match(n("أحمد بن محمد"), [n("شعبة")]) == []
    assert index.only_namesakes(n("نهشل بن سعيد")) == [1]
    assert index.only_namesakes(n("أحمد بن محمد")) == []
