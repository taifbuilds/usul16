import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from eshia_research.db import Base, make_engine
from eshia_research.models import Book, Person, RijalEntry
from eshia_research.normalise import normalise_arabic_persian as n
from eshia_research.rijal.mujam_parser import MujamPage
from eshia_research.rijal.namazi import (
    link_namazi_entries,
    name_from_title,
    parse_namazi_entries,
)
from eshia_research.rijal.person_builder import build_person_layer
from eshia_research.rijal.person_resolver import build_person_lookup


def test_entries_supplement_and_contents_are_told_apart():
    contents = "".join(f"{i}\n- رجل:\n9\n" for i in range(1, 30))
    pages = [
        MujamPage(1, 1, 77, "1-\nآدم بن حماد:\nلم\nيذكروه. عنه، ح 5- 6.\n2-\nآدم بن علي:\nثقة."),
        MujamPage(2, 1, 78, "1/\n2- أيوب بن يونس:\nلم\nيذكروه."),
        MujamPage(3, 1, 79, contents),
    ]
    entries, listed = parse_namazi_entries(pages)
    assert [(e.number, e.name, e.unlisted) for e in entries] == [
        (1, "آدم بن حماد", True), (2, "آدم بن علي", False), (2001, "أيوب بن يونس", True),
    ]
    assert len(listed) == 29
    assert "رجل" not in entries[-1].text


def test_name_drops_remarks_but_keeps_the_nasab():
    assert name_from_title("أبان بن تغلب بن رباح (رياح) أبو سعيد") == "أبان بن تغلب بن رباح أبو سعيد"
    assert name_from_title("أنس مولى رسول اللّه صلّى اللّه عليه") == "أنس مولى رسول الله"
    assert name_from_title("بدر (مولى الرضا)") == "بدر مولى الرضا"


@pytest.fixture()
def db():
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    with sessionmaker(bind=engine)() as session:
        yield session


def add(db, source_id, kind, number, name, flags=None):
    book = db.scalars(select(Book).where(Book.source_book_id == source_id)).first()
    if book is None:
        book = Book(source_book_id=source_id, title_original="b", title_normalised="b", source_url=source_id)
        db.add(book)
        db.flush()
    db.add(
        RijalEntry(
            book_id=book.id, entry_kind=kind, entry_number=number, title_raw=name,
            title_normalised=n(name), canonical_name_raw=name, canonical_name_normalised=n(name),
            text_raw=name, text_normalised=n(name), flags=flags,
        )
    )
    db.flush()


def test_omitted_man_is_added_without_displacing_a_catalogued_one(db):
    add(db, "14036", "mujam_numbered_entry", 1, "أحمد بن علي بن حسان الكوفي")
    add(db, "12156", "mustadrakat_numbered_entry", 1, "أحمد بن علي بن حسان", "unlisted_by_predecessors")
    add(db, "12156", "mustadrakat_numbered_entry", 2, "أحمد بن علي بن حسان الكوفي")
    build_person_layer(db)

    added = db.scalars(select(Person).where(Person.origin == "namazi_entry")).all()
    assert [p.canonical_name_ar for p in added] == ["أحمد بن علي بن حسان"]
    ids = {p.id for p in added}
    assert ids.isdisjoint(p for p, *_ in build_person_lookup(db).candidates_for(n("أحمد بن علي بن حسان"))[0])
    build_person_layer(db)
    assert set(db.scalars(select(Person.id).where(Person.origin == "namazi_entry"))) == ids
    assert link_namazi_entries(db)["new_people"] == 1
