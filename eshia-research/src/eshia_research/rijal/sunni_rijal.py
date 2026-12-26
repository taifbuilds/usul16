"""Sunni biographical dictionaries: the men Shiʿi rijal books do not cover.

Many names in Bihar and al-Saduq's chains are Sunni transmitters (al-Bukhari,
ʿAli b. al-Jaʿd). Each entry is stored as its author's own witness. Entries do
not become persons: `chain_register` points a chain's name at them when the
entry also names the men beside him in the chain.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from eshia_research.corpus import SUNNI_RIJAL_SOURCE_BOOK_IDS
from eshia_research.models import Book, Page, RijalEntry
from eshia_research.normalise import normalise_arabic_persian as _n

SUNNI_ENTRY_KIND = "sunni_numbered_entry"
SUNNI_PARSER_VERSION = "sunni_v1"
_RUN = 100_000  # entry_number = (volume * 100 + run) * _RUN + printed number
_MIN_RUN = 20
_MAX_STEP = 5
_NUMBER_RE = re.compile(r"(?<![\d/.])(?:\((\d{1,5})\)|\[(\d{1,5})\]|(\d{1,5})\s*[-–ـ])(?=[\s\"«]*[^\W\d])")
# Tahdhib opens with the sigla of the books that cite the man: «ع - حميد».
_SIGLA_RE = re.compile(r"^[\s\"«*]*(?:(?:[^\W\d]{1,3}|تمييز|4)(?:[\s،,]+|(?=[-–ـ]))){1,9}[-–ـ]\s*")
_NAME_END = frozenset(
    _n(
        "روى يروي يروى روت عن سمع سمعت من كان له هو مات ولد حدث قال ذكره قدم رأى راى ادرك وقال وكان وهو روي "
        "لا يعرف مجهول ثقة صاحب ويقال يقال ثم ذكر في انه احد نزيل سكن وقيل اخو اخي والد جد بغدادي كوفي بصري"
    ).split()
)
_MAX_NAME_WORDS = 14


@dataclass(frozen=True)
class SunniEntry:
    number: int
    name: str
    text: str
    page_id: int
    volume: int
    page: int
    url: str | None


def _numbered_run(candidates: list[tuple[int, int, int]]) -> list[tuple[int, int, int]]:
    """The longest run of (start, end, number) that counts upwards in small
    steps: entry numbers do, footnote marks and years do not."""
    best: dict[int, tuple[int, int]] = {}  # number -> (run length, index)
    back: list[int | None] = []
    lengths: list[int] = []
    for i, (_start, _end, number) in enumerate(candidates):
        length, previous = max((best.get(number - step, (0, -1)) for step in range(1, _MAX_STEP + 1)))
        back.append(previous if length else None)
        lengths.append(length + 1)
        if length + 1 >= best.get(number, (0, -1))[0]:
            best[number] = (length + 1, i)
    run: list[tuple[int, int, int]] = []
    at = max(range(len(candidates)), key=lengths.__getitem__) if candidates else None
    while at is not None:
        run.append(candidates[at])
        at = back[at]
    return run[::-1]


def _numbered_runs(candidates: list[tuple[int, int, int]]) -> list[list[tuple[int, int, int]]]:
    """Every run in reading order: some volumes start again at each letter."""
    run = _numbered_run(candidates)
    if len(run) < _MIN_RUN:
        return []
    first, last = candidates.index(run[0]), candidates.index(run[-1])
    return [*_numbered_runs(candidates[:first]), run, *_numbered_runs(candidates[last + 1 :])]


def name_from_entry(text: str) -> str:
    """The words before the author starts to describe him."""
    text = re.sub(r"\([^()]*\)|\[[^\[\]]*\]", " ", _SIGLA_RE.sub("", text[:400]))
    words: list[str] = []
    for word in re.findall(r"\w+|[.:؛]", _n(text)):
        if word in _NAME_END or not word[0].isalpha() or len(words) == _MAX_NAME_WORDS:
            break
        words.append(word)
    return " ".join(words)


def parse_volume(pages: Iterable[Page]) -> list[SunniEntry]:
    pages = sorted(pages, key=lambda page: page.page_number)
    starts, total = [], 0
    for page in pages:
        starts.append(total)
        total += len(page.text_raw or "") + 1
    text = "\n".join(page.text_raw or "" for page in pages)
    runs = _numbered_runs(
        [(m.start(), m.end(), int(m[1] or m[2] or m[3])) for m in _NUMBER_RE.finditer(text)]
    )
    headings = [(start, end, i * _RUN + number) for i, run in enumerate(runs) for start, end, number in run]
    entries = []
    for i, (start, end, number) in enumerate(headings):
        body = text[end : headings[i + 1][0] if i + 1 < len(headings) else total].strip()
        name = name_from_entry(body)
        # A contents page gives the name and a page number, nothing about him.
        if name and len(re.findall(r"[^\W\d]+", body)) > len(name.split()):
            page = pages[bisect_right(starts, start) - 1]
            entries.append(
                SunniEntry(number, name, body, page.id, page.volume_number, page.page_number, page.source_url)
            )
    return entries


def import_sunni_rijal(db: Session) -> Counter:
    """Replace the stored entries of every dictionary whose pages we hold."""
    stats: Counter = Counter()
    for source_id in SUNNI_RIJAL_SOURCE_BOOK_IDS:
        book_id = db.scalar(select(Book.id).where(Book.source_book_id == source_id))
        # A register's links to these entries are rebuilt after them.
        volumes = sorted(set(db.scalars(select(Page.volume_number).where(Page.book_id == book_id))))
        db.execute(
            delete(RijalEntry).where(RijalEntry.book_id == book_id, RijalEntry.entry_kind == SUNNI_ENTRY_KIND)
        )
        for volume in volumes:
            entries = parse_volume(
                db.execute(
                    select(Page.id, Page.volume_number, Page.page_number, Page.text_raw, Page.source_url)
                    .where(Page.book_id == book_id, Page.volume_number == volume)
                ).all()
            )
            db.bulk_insert_mappings(
                RijalEntry,
                [
                    {
                        "book_id": book_id,
                        "entry_kind": SUNNI_ENTRY_KIND,
                        "entry_number": volume * 100 * _RUN + entry.number,
                        "title_raw": entry.name,
                        "title_normalised": entry.name,
                        "canonical_name_raw": entry.name,
                        "canonical_name_normalised": entry.name,
                        "text_raw": entry.text,
                        "text_normalised": _n(entry.text),
                        "page_start_id": entry.page_id,
                        "volume_start": entry.volume,
                        "page_start": entry.page,
                        "source_url": entry.url,
                        "parser_version": SUNNI_PARSER_VERSION,
                    }
                    for entry in entries
                ],
            )
            stats[source_id] += len(entries)
    db.flush()
    return stats
