"""al-Namazi's Mustadrakat ʿIlm Rijal al-Hadith: the men other books omit.

He numbers every narrator he met in a chain, marks those his predecessors
passed over («لم يذكروه») and says where each one narrates. Entries are linked
to people already catalogued; anyone left over becomes a person known only by
the full name al-Namazi gives him, so he never competes for a shorter name in
the Four Books, whose narrators al-Khoei already catalogued.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from eshia_research.models import (
    Book,
    ChainName,
    Page,
    Person,
    PersonEntryLink,
    PersonSurfaceForm,
    RijalEntry,
)
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.rijal.mujam_parser import (
    MujamPage,
    compact_text,
    iter_header_candidates,
    select_main_headers,
)
from eshia_research.rijal.name_grammar import parse_name

NAMAZI_SOURCE_BOOK_ID = "12156"
NAMAZI_ENTRY_KIND = "mustadrakat_numbered_entry"
NAMAZI_ORIGIN = "namazi_entry"
NAMAZI_ENTRY_START = (1, 77)
NAMAZI_PARSER_VERSION = "namazi_v1"
LINK_SUBJECT = "namazi_subject"
LINK_CANDIDATE = "namazi_candidate"

_TITLE = r"((?:[^\n:0-9]{1,130}\n){0,2}[^\n:0-9]{1,130})"
_HEADER_RE = re.compile(rf"(?m)^[ \t]*([0-9]{{1,5}})[ \t]*-[ \t]*\n?{_TITLE}:")
# Men added after volume 1 was numbered share its last number: «657/ 2021- name:».
_ADDED_RE = re.compile(rf"(?m)^[ \t]*([0-9]{{1,3}})/\s*([0-9]{{1,5}})[ \t]*-[ \t]*\n?{_TITLE}:")
# The contents page prints every heading of the work as «58\n- name:\npage».
_CONTENTS_RE = re.compile(r"(?m)^([0-9]{1,5})\n- ([^\n]+(?:\n[^\n:0-9]+)*)")
_MAX_NUMBER = 18189
_UNLISTED_RE = re.compile(r"لم\s*يذكر")
_VARIANT_RE = re.compile(r"\([^()]*\)|\[[^\[\]]*\]|\bخ\s*ل\b")
# Where the name stops and a remark, honorific or second name starts.
_REMARK_RE = re.compile(
    r"[،؛,.]|\s*-|\s(?:و|أو|بفتح|بضم|بكسر|بالحاء|بالخاء|بالجيم|رحمه|رضي|رضوان|صلوات|صلى|صلّى|عليه|عليها|عليهم|عليهما)(?=\s|$)"
)


@dataclass(frozen=True)
class NamaziEntry:
    number: int
    title: str
    name: str
    text: str
    unlisted: bool
    first_page: MujamPage
    last_page: MujamPage


def name_from_title(title: str) -> str:
    """The man's name without variant readings, honorifics or remarks."""
    title = re.sub(r"[ً-ْ]", "", re.sub(r"\((مول[^()]*)\)", r"\1", title))
    return compact_text(_REMARK_RE.split(_VARIANT_RE.sub(" ", title))[0])


def parse_namazi_entries(pages: list[MujamPage]) -> tuple[list[NamaziEntry], dict[int, str]]:
    """Entries of the body, and the printed contents (number -> title)."""
    body: list[MujamPage] = []
    contents: dict[int, str] = {}
    for page in sorted(pages, key=lambda page: (page.volume_number, page.page_number)):
        listed = _CONTENTS_RE.findall(page.text_raw or "")
        if len(listed) > 20:
            contents.update((int(number), compact_text(title).rstrip(":")) for number, title in listed)
        else:
            body.append(page)

    main, _stats = select_main_headers(
        iter_header_candidates(body, _HEADER_RE, NAMAZI_ENTRY_START), _MAX_NUMBER
    )
    page_starts, total = [], 0
    for page in body:
        page_starts.append(total)
        total += len(page.text_raw or "") + 2
    text = "\n\n".join(page.text_raw or "" for page in body)

    # (start, end of heading, number, title), in reading order
    found = [(h.global_start, h.match_end, h.entry_number, h.title_raw) for h in main]
    main_starts = [h.global_start for h in main]
    for match in _ADDED_RE.finditer(text):
        position = bisect_right(main_starts, match.start()) - 1
        if position >= 0 and main[position].entry_number == int(match[2]):
            number = int(match[2]) * 1000 + int(match[1])
            found.append((match.start(), match.end(), number, compact_text(match[3])))
    # A heading the contents list but the pattern missed (a digit or a colon out
    # of place): take the man's name from the contents, between his neighbours.
    for before, after in zip(main, main[1:]):
        for number in range(before.entry_number + 1, after.entry_number):
            heading = re.compile(rf"(?m)^[ \t]*{number}[ \t]*-").search(
                text, before.match_end, after.global_start
            )
            if heading and contents.get(number, "0")[0].isalpha():
                found.append((heading.start(), heading.end(), number, contents[number]))
    found.sort()

    entries = []
    for position, (start, heading_end, number, title) in enumerate(found):
        end = found[position + 1][0] if position + 1 < len(found) else total
        entries.append(
            NamaziEntry(
                number=number,
                title=title,
                name=name_from_title(title),
                text=text[start:end].strip(),
                unlisted=bool(_UNLISTED_RE.search(text, heading_end, min(end, heading_end + 40))),
                first_page=body[bisect_right(page_starts, start) - 1],
                last_page=body[bisect_right(page_starts, max(start, end - 3)) - 1],
            )
        )
    return entries, contents


def import_namazi(db: Session) -> Counter:
    """Upsert the entries by number, then link them to people."""
    book = db.execute(select(Book).where(Book.source_book_id == NAMAZI_SOURCE_BOOK_ID)).scalar_one()
    pages = [
        MujamPage(*row)
        for row in db.execute(
            select(Page.id, Page.volume_number, Page.page_number, Page.text_raw, Page.source_url)
            .where(Page.book_id == book.id, Page.text_raw.isnot(None))
        )
    ]
    parsed, contents = parse_namazi_entries(pages)
    rows = {
        row.entry_number: row
        for row in db.scalars(select(RijalEntry).where(RijalEntry.book_id == book.id))
    }
    for entry in parsed:
        row = rows.get(entry.number)
        if row is None:
            row = RijalEntry(book_id=book.id, entry_kind=NAMAZI_ENTRY_KIND, entry_number=entry.number)
            db.add(row)
        row.title_raw, row.title_normalised = entry.title, normalise_arabic_persian(entry.title)[:512]
        row.canonical_name_raw = entry.name
        row.canonical_name_normalised = normalise_arabic_persian(entry.name)[:512]
        row.text_raw, row.text_normalised = entry.text, normalise_arabic_persian(entry.text)
        row.page_start_id, row.page_end_id = entry.first_page.id, entry.last_page.id
        row.volume_start, row.page_start = entry.first_page.volume_number, entry.first_page.page_number
        row.volume_end, row.page_end = entry.last_page.volume_number, entry.last_page.page_number
        row.source_url = entry.first_page.source_url
        row.parser_version = NAMAZI_PARSER_VERSION
        row.flags = "unlisted_by_predecessors" if entry.unlisted else None
        row.review_status = "pending"
    db.flush()
    known_ids = _remove_namazi_people(db)
    numbers = {entry.number for entry in parsed}
    stale = [row.id for number, row in rows.items() if number not in numbers]
    db.execute(delete(RijalEntry).where(RijalEntry.id.in_(stale)))
    stats = link_namazi_entries(db, known_ids)
    stats["entries"] = len(parsed)
    stats["in_printed_contents"] = len(contents)
    stats["in_contents_but_missing"] = len(set(contents) - numbers)
    return stats


def _remove_namazi_people(db: Session) -> dict[tuple, int]:
    """Clear what this module derived; returns the ids to give back."""
    ids = {
        (NAMAZI_ORIGIN, entry_id): person_id
        for person_id, entry_id in db.execute(
            select(Person.id, Person.primary_entry_id).where(Person.origin == NAMAZI_ORIGIN)
        )
    }
    people = select(Person.id).where(Person.origin == NAMAZI_ORIGIN)
    db.execute(update(ChainName).where(ChainName.person_id.in_(people)).values(person_id=None))
    db.execute(delete(PersonEntryLink).where(PersonEntryLink.link_type.in_((LINK_SUBJECT, LINK_CANDIDATE))))
    db.execute(delete(PersonSurfaceForm).where(PersonSurfaceForm.person_id.in_(people)))
    db.execute(delete(Person).where(Person.origin == NAMAZI_ORIGIN))
    db.flush()
    return ids


def link_namazi_entries(db: Session, known_ids: dict[tuple, int] | None = None) -> Counter:
    from eshia_research.rijal.shiaresearch import (
        _build_identity_index,
        _match_from_candidates,
        _match_identity,
        _refresh_surface_shared_counts,
    )

    entries = list(
        db.scalars(
            select(RijalEntry)
            .where(RijalEntry.entry_kind == NAMAZI_ENTRY_KIND)
            .order_by(RijalEntry.entry_number)
        )
    )
    stats: Counter = Counter()
    if not entries:
        return stats
    ids = {**(known_ids or {}), **_remove_namazi_people(db)}

    index = _build_identity_index(db)
    next_id = max([*ids.values(), *index.person_by_id, 0]) + 1
    links, people, forms = [], [], []
    for entry in entries:
        name = entry.canonical_name_normalised
        same_name = index.canonical.get(name, set()) | index.external_canonical.get(name, set())
        if same_name:
            match = _match_from_candidates(index, set(same_name), LINK_SUBJECT, 80)
        elif entry.flags:  # he says nobody lists this man, so a shorter form proves nothing
            match = None
        else:
            match = _match_identity(index, entry.canonical_name_raw)
        if match is None:
            person_id = ids.get((NAMAZI_ORIGIN, entry.id))
            if person_id is None:
                person_id, next_id = next_id, next_id + 1
            parsed = parse_name(entry.canonical_name_raw)
            people.append(
                {
                    "id": person_id,
                    "canonical_name_ar": entry.canonical_name_raw,
                    "canonical_name_norm": name,
                    "kunya": parsed.kunya,
                    "nisba": " ".join(parsed.nisba_parts) or None,
                    "father_name_norm": parsed.father_norm,
                    "kind": "individual",
                    "origin": NAMAZI_ORIGIN,
                    "primary_entry_id": entry.id,
                }
            )
            forms.append(
                {"person_id": person_id, "form_raw": name, "form_norm": name, "derivation": "entry_title"}
            )
            links.append((person_id, entry.id, LINK_SUBJECT, 90))
            stats["new_people"] += 1
        elif match.ambiguous:
            stats["could_be_several"] += 1
            links += [(pid, entry.id, LINK_CANDIDATE, 50) for pid in sorted(match.candidates)[:40]]
        else:
            stats["already_catalogued"] += 1
            links += [(pid, entry.id, LINK_SUBJECT, match.confidence) for pid in sorted(match.candidates)]
    shared: defaultdict[str, int] = defaultdict(int)
    for form in forms:
        shared[form["form_norm"]] += 1
    db.bulk_insert_mappings(Person, people)
    db.bulk_insert_mappings(PersonSurfaceForm, [{**f, "shared_count": shared[f["form_norm"]]} for f in forms])
    db.bulk_insert_mappings(
        PersonEntryLink,
        [dict(zip(("person_id", "entry_id", "link_type", "confidence"), link)) for link in links],
    )
    db.flush()
    _refresh_surface_shared_counts(db)
    db.flush()
    return stats
