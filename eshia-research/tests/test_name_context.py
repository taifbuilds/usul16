from eshia_research.rijal.name_context import (
    Mention,
    NameContext,
    hidden_name_test,
    titles_by_reading,
)

UTHMAN, ISA, STUDENT, TEACHER = 1, 2, 10, 20
FORMS = {"حماد": {UTHMAN, ISA}}


def mention(node, title, person, *, text=None, compiler="kulayni", left=STUDENT, right=TEACHER):
    return Mention(node, compiler, text or f"t{node}", title, person, left, right, True)


def written(n, title="حماد بن عثمان", person=UTHMAN, start=100, **kw):
    return [mention(start + i, title, person, **kw) for i in range(n)]


def bare(n=8):
    return [mention(i, "حماد", None) for i in range(n)]


def vote(mentions):
    context = NameContext(mentions, titles_by_reading(mentions, FORMS))
    return context.vote("حماد", mentions[0])


def test_repeated_written_name_between_same_neighbours_decides():
    v = vote(bare() + written(6))
    assert v.reading == UTHMAN and v.passes(0.9)


def test_one_text_copied_many_times_is_one_witness():
    assert vote(bare() + written(6, text="same")) is None


def test_unidentified_fuller_namesake_still_competes():
    # Nobody has identified «حماد بن عيسى», yet he is written there as often.
    rival = written(6, title="حماد بن عيسى", person=None, start=300)
    assert not vote(bare() + written(6) + rival).passes(0.9)


def test_hidden_name_test_reads_one_compiler_by_the_others():
    mentions = bare() + written(6) + written(3, start=300, compiler="tusi")
    result = hidden_name_test(mentions, titles_by_reading(mentions, FORMS))
    assert result["حماد"][0.9] == [3, 3]
    # The same men in one compiler only: nothing independent to learn from.
    alone = bare() + written(9)
    assert hidden_name_test(alone, titles_by_reading(alone, FORMS))["حماد"][0.9] == [0, 0]
