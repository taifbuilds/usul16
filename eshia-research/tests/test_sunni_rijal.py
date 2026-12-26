from types import SimpleNamespace

from eshia_research.normalise import normalise_arabic_persian as n
from eshia_research.rijal.sunni_rijal import name_from_entry, parse_volume


def page(text: str, number: int = 1):
    return SimpleNamespace(id=number, volume_number=1, page_number=number, text_raw=text, source_url=None)


def entries(first: int, count: int) -> str:
    return " ".join(f"{n} - حصين بن زيد روى عن أنس (1) مات سنة 250 -" for n in range(first, first + count))


def test_entry_numbers_count_upwards_and_footnotes_or_years_do_not():
    parsed = parse_volume([page(entries(868, 30)), page("898 - حكيم بن أفلح روى عن عائشة", 2)])
    assert [e.number for e in parsed] == list(range(868, 899))
    assert (parsed[-1].name, parsed[-1].page) == (n("حكيم بن أفلح"), 2)


def test_a_volume_may_start_its_numbers_again_but_a_short_list_is_no_run():
    parsed = parse_volume([page(entries(500, 40)), page(entries(1, 25), 2), page("1 - زيد 2 - عمرو", 3)])
    assert len({e.number for e in parsed}) == len(parsed) >= 64


def test_sigla_are_dropped_but_a_name_is_kept():
    assert name_from_entry('"خ ت– ثابت" بن محمد العابد روى عن مسعر') == n("ثابت بن محمد العابد")
    assert name_from_entry('"ثابت" بن ميمون. يأتي') == n("ثابت بن ميمون")
