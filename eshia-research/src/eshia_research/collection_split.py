"""Split whole hadith books into single reports, from the page HTML.

Where the editor numbered the hadiths, the count is followed: numbers rise by
one, so a skipped number is a hadith the page lost or the marker missed, and
years, verses and list items fall outside the count. Elsewhere a report starts
at a paragraph that opens the way the book opens its reports.

The reports go to `staged_reports` without chains: most of these books quote
other books, so they must never add witnesses to an audit.
"""

from __future__ import annotations

import os
import re
from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from eshia_research.crawler.parser import page_paragraphs
from eshia_research.models import Book, Page, StagedChain, StagedReport
from eshia_research.normalise import normalise_arabic_persian, strip_diacritics

_WESTERN = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "0123456789" * 2)
_MARKS = r"[\u064b-\u0652\u0670\u200c\u200d]*"
_SPELLINGS = dict.fromkeys("اأإآ", "[اأإآٱ]") | dict.fromkeys("يى", "[يىی]")
_DASH = r"[-ـ–—]"


def _word(word: str) -> str:
    """The word however an edition spells it: vowel signs, hamzas, final ya."""
    return "".join(_SPELLINGS.get(letter, re.escape(letter)) + _MARKS for letter in word)


def _any(words: str) -> str:
    """Any of the phrases, as whole words: «فصل» is not «فصلّى»."""
    return "(?:" + "|".join(r"\s+".join(map(_word, p.split())) for p in words.split("|")) + r")(?![\w\u064b-\u0652\u0670])"


_HEADING = re.compile(
    rf"^\W*(?:\d+\W*)?(?!{_any('فصل على')}){_any('باب|أبواب|فصل|الباب|الفصل')}.{{0,350}}$"
    # These also open sentences («كتاب الغارات: …»), so only a short line counts.
    rf"|^\W*(?:\d+\W*)?{_any('كتاب|سورة|من سورة|المجلس|النوع|الجزء|المنقبة|الحديث')}[^:]{{0,50}}:?\W*$"
    rf"|^\[\d+\]\s*{_any('مجلس')}.{{0,90}}$"
    r"|^\[[^\[\]\d]{3,80}\]\W*$"  # the editor's own headings
)
_VERSE = re.compile(rf"^\W*{_any('قوله تعالى')}\W*$")  # a tafsir moves on to the next verse
_BACK_MATTER = re.compile(rf"^\W*{_any('فهرس|فهرست|الفهرس|الفهرست|الفهارس|المصادر|مصادر|فهارس')}.{{0,60}}$")
_NOT_HEADING = rf"(?!\s*\W?\s*{_any('باب|أبواب|فصل')})"
_OPENING = _any(
    "حدثنا|حدثني|حدثونا|أخبرنا|أخبرني|أنبأنا|أنبأني|روي|روى|روينا|رووا|عن|عنه|بإسناده|بالإسناد|بهذا الإسناد|بحذف الإسناد|بإسناد|بإسنادي|بهذا عن|به عن|ما روي|ما رواه|"
    "فحدثنا|فحدثني|فأخبرنا|فأخبرني|فأنبأنا|فروى|فروي|وقد روى|وقد روي|نا|"
    "قال رسول الله|قال النبي|قال أمير المؤمنين|قال أبو عبد الله|قال أبو جعفر|قال الصادق|قال الباقر|قال الرضا|"
    "قال العالم|قال علي|قال الحسن|قال الحسين|قال الإمام|سئل|من خطبة|من كلام|من كتاب|من وصية"
)
# Dialogue, vocative, embedded past-perfect citations (`وقد أخبرنا/أخبرني`),
# imperative `أخبرنا/أخبرني` ("inform us!"), and quoted al-Kulayni tail notes
# that appear mid-hadith and must NEVER split an unnumbered report in half.
_EMBEDDED_OR_DIALOGUE_GUARD = (
    rf"(?!\s*(?:"
    rf"(?:{_word('و')}\s*)?{_word('قد')}\s+{_any('أخبرنا|أخبرني|حدثنا|حدثني|وردت')}|"
    rf"{_word('فقد')}\s+{_word('وردت')}|"
    rf"{_word('قال')}\s+(?:{_any('الكليني|أبو جعفر الكليني|محمد بن يعقوب الكليني')})\s*(?:{_word('رحمه')}\s+{_word('الله')}\s*)?(?:{_word('و')}\s*)?{_any('حدثني|حدثنا|روى')}|"
    rf"{_any('يا|فقال|فقالت|فقلت|قلت|قلنا|ثم|فيا|ألا ترى|ما جئت|وهذا من|عليه وآله|عليه و آله|صلى الله|أما رواة')}\b"
    rf"))"
    rf"(?!.{{0,55}}?(?:{_any('قلت|فقال|فقالت|نقول|سل')})\s*(?:{_any('له|لها|لهم')}\s*)?[:،!]?\s*{_any('أخبرنا|أخبرني')})"
)
_NARRATOR_CHAIN_CUE = _any("بن|ابن|أبي|أبو|أبا|عبد|حدثنا|حدثني|حدثونا|أخبرنا|أخبرني|روى|روي|عنه|جماعة|عدة|بعض")
# Names handing the report on: «محمد بن الحسن عن أحمد عن أبيه».
_CHAIN = (
    rf"{_EMBEDDED_OR_DIALOGUE_GUARD}"
    rf"(?=.{{0,90}}?\s{_any('حدثنا|حدثني|حدثونا|أخبرنا|أخبرني|أنبأنا')}"
    rf"|(?=.{{0,140}}?\b{_NARRATOR_CHAIN_CUE}\b).{{3,70}}?\s{_word('عن')}\s.{{3,70}}?\s{_word('عن')}\s)"
)
_REPORT = rf"{_EMBEDDED_OR_DIALOGUE_GUARD}(?:{_word('و')}\s*)?(?:{_OPENING}|{_CHAIN})"
_SAYING = rf"{_word('و')}(?:{_any('قال|سئل|قيل|سأله|سألته|كتب|روي|كان|عزى|دخل|أوصى')})"
# How each edition prints the number; group 1 is the one that is followed.
MARKERS = {
    # Also "[59] 20 -": some volumes of one set print it each way.
    "59 / 20 -": re.compile(rf"^\W*?(\d{{1,5}})\s*[/\])]\s*\d{{1,4}}\s*(?:\]|{_DASH}|\.|(?=[^\W\d]))", re.M),
    "20 -": re.compile(
        rf"^\W*?(\d{{1,5}})\s*(?:[\])]|{_DASH}|[./](?!\s*\d)|\s(?=\s*[^\W\dـ])){_NOT_HEADING}", re.M
    ),
    "59- 20 الكافي": re.compile(r"^\W*?(\d{1,5})\s*[-/]\s*\d{1,3}\s+(?=\W?[^\W\d])", re.M),
    "59 (20)": re.compile(rf"(?:^|\s)(\d{{1,5}})\s*{_DASH}?\s*\(\s*\d{{1,3}}\s*\)", re.M),
    # The count within a chapter; its first hadith shares the heading's line, after «^».
    "^ (20)": re.compile(
        rf"(?:^\W*?|\^\s*)(?:\d{{1,5}}\s*(?=\())?\(?\s*(\d{{1,3}})\s*(?:\)|{_DASH}|\s(?=\s*[^\W\dـ])){_NOT_HEADING}", re.M
    ),
    "99-/20 -": re.compile(rf"(?:^|\s)(?:99\W*)?/\s*(\d{{1,5}})\s*{_DASH}", re.M),
    # Editions whose pages have no paragraphs, so the number sits mid-line.
    "… 20 -": re.compile(rf"(?:^|\s)(\d{{1,5}})\s*{_DASH}\s*(?=\W*[^\W\d]){_NOT_HEADING}", re.M),
    "… 20 - حدثنا": re.compile(rf"(?:^|\s)(\d{{1,5}})\s*{_DASH}{_NOT_HEADING}\s*(?=\W*{_REPORT})", re.M),
    "… (20) حدثنا": re.compile(rf"\(\s*(\d{{1,5}})\s*\)\s*(?=\W*{_REPORT})"),
    "… 20 .": re.compile(r"(?:^|\s)(\d{1,5})\s\.\s*(?=\W*[^\W\d])", re.M),
    "… (20)": re.compile(r"[(*]\s*(\d{1,5})\s*[*)](?=\s*[^\W\d])"),
}
_REPORT_START = re.compile(rf"^\W*{_REPORT}")
_COMPILER = re.compile(rf"^\W*{_any('أقول|ورواه|ورواها|ورواهما|وتقدم|ويأتي|قال مصنف هذا الكتاب|قال محمد بن علي مؤلف هذا الكتاب')}|^\W*{_any('بيان')}\W*$")
_PERSIAN = re.compile(r"(?:[پچژگ][^پچژگ]{0,80}){3}")  # a translation or a modern note
_BLANK_PAGE = re.compile(r"این\s+صفحه|به\s+صفحه|هذه\s+الصفحة\s+فارغة")
_UNFINISHED = re.compile(
    rf"\s{_any('قال|قالت|فقال|فقال له|عن|أن|بن|ابن|أبي|أبو|عبد|يقول|صلى الله')}\W*$"
)  # the report goes on in the next paragraph
_EMBEDDED_PAST_CITATION = re.compile(
    rf"^\W*(?:{_word('و')}\s*)?{_word('قد')}\s+{_any('أخبرنا|أخبرني|حدثنا|حدثني')}\b"
)
_EMBEDDED_FOLLOWUP = re.compile(
    rf"^\W*{_word('و')}\s*{_any('أخبرني|أخبرنا|حدثني|حدثنا')}\s+.{{2,55}}?\s{_any('أنه سأل|أنها سألت|عن مثل ذلك')}"
)
_ISNAD_STUB_SIGNAL = re.compile(
    rf"\b{_any('حدثنا|حدثني|حدثونا|أخبرنا|أخبرني|أنبأنا|روى|روي|عن|في رواية')}\b"
)
_EXPLICIT_NEW_REPORT_RESET = re.compile(
    rf"^\W*(?:{_any('وروى|و روى|وأخبرنا|و أخبرنا|وأخبرني|و أخبرني|وحدثنا|و حدثنا|وحدثني|و حدثني|فروى|فأخبرنا|فأخبرني|فحدثنا|فحدثني|وقد روى|و قد روى|فرات قال')}\b|\[\s*\(?\s*\d+|\d+\s*[-.)])"
)
_TERMINAL_PUNCT_RE = re.compile(r"[.؟!»*]\W*$")
_NEXT_NUMBER = re.compile(r"\n\W*\d+\s*[]/-]\W*$")  # «475-» or «[12]» on its own line above «12- أخبرنا»
_MAX_STEP = 20  # numbers a count may pass over; where chapters restart it,
_MAX_STEP_IN_CHAPTER = 5  # a long jump is more likely a stray number
_SKIP_COST = 0.05  # for each number passed over
_RESTART_COST = 0.6  # a new chapter counts from 1 again; so does a stray list
_BREAK_COST = 3  # taking the count up again where a stretch of numbers is lost
_MIN_LETTERS = 15
_MIN_LETTERS_NUMBERED = 5  # «العقل زين» is a whole saying
_PASSAGE = 200  # letters


@dataclass(frozen=True)
class Rule:
    marker: str | None = None
    restarts: bool = False  # the count begins again at each chapter
    opening: str | None = None  # paragraphs that open a report
    sentences: bool = False  # pages without paragraphs: the opening may follow any full stop
    plain: bool = False  # not from eShia: text_raw is the page, one paragraph a line
    notes: str | None = None  # where the footnotes start, on pages that do not tag them
    prose: bool = False  # running text that quotes as it goes: cut into passages
    # volume -> first and last page of the book itself, without the modern
    # introduction and indexes; None = to the end
    pages: dict[int, tuple[int, int | None]] = field(default_factory=dict)
    volumes: dict[int, Rule] = field(default_factory=dict)  # volumes printed another way


def follow(numbers: list[int], restarts: bool) -> list[int]:
    """Indices of the markers that make up the count."""
    score: list[float] = []
    back: list[int | None] = []
    last: dict[int, int] = {}  # number -> best marker so far that carries it
    top: int | None = None
    for i, number in enumerate(numbers):
        best, previous = 1.0, None
        if restarts and top is not None:
            best, previous = score[top] + 1 - (_RESTART_COST if number <= 2 else _BREAK_COST), top
        for step in range(1, (_MAX_STEP_IN_CHAPTER if restarts else _MAX_STEP) + 1):
            j = last.get(number - step)
            if j is not None and score[j] + 1 - _SKIP_COST * (step - 1) > best:
                best, previous = score[j] + 1 - _SKIP_COST * (step - 1), j
        score.append(best)
        back.append(previous)
        if number not in last or best >= score[last[number]]:
            last[number] = i
        if top is None or best >= score[top]:
            top = i
    path: list[int] = []
    at = top
    while at is not None:
        path.append(at)
        at = back[at]
    return path[::-1]


def missing_numbers(numbers: list[int]) -> list[int]:
    """Numbers the count skips, leaving out where it starts again or a longer stretch is lost."""
    return [n for a, b in zip(numbers, numbers[1:], strict=False) if a < b <= a + _MAX_STEP for n in range(a + 1, b)]


@dataclass
class Piece:
    text: str
    number: int | None
    start_page: int
    end_page: int
    chapter: str | None = None
    note: str | None = None  # the compiler's remark after the hadith
    marked: bool = True  # False: text no number or opening claims, kept so that nothing is lost


def split_volume(pages: Iterable[tuple[int, list[str]]], rule: Rule) -> list[Piece]:
    """`pages`: (page number, paragraphs) in order."""
    paragraphs: list[str] = []
    page_of: list[int] = []
    for number, page in pages:
        if rule.notes:
            page = re.split(rule.notes, "\n".join(page), maxsplit=1)[0].split("\n")
        for paragraph in page:
            if not _BLANK_PAGE.search(paragraph) and not _PERSIAN.search(paragraph):
                paragraphs.append(paragraph)
                page_of.append(number)
    if rule.sentences:
        cut = re.compile(rf"(?<=[.؟!)])\s*(?=\W*{rule.opening})")
        parts = [(part, page) for p, page in zip(paragraphs, page_of, strict=True) for part in cut.split(p) if part]
        paragraphs, page_of = [part for part, _ in parts], [page for _, page in parts]
    offsets, total = [], 0
    for paragraph in paragraphs:
        offsets.append(total)
        total += len(paragraph) + 1
    text = "\n".join(paragraphs)
    starts: dict[int, int | None] = {}
    if rule.opening:
        from eshia_research.stage2_extract import _split_isnad_and_matn

        opening = re.compile(rf"^\W*{rule.opening}")
        last_start_idx: int | None = None
        in_embedded_citation = False
        for idx, (at, p) in enumerate(zip(offsets, paragraphs, strict=True)):
            last = paragraphs[idx - 1] if idx > 0 else ""
            if _HEADING.match(p):
                last_start_idx = None
                in_embedded_citation = False
                continue
            if _EMBEDDED_PAST_CITATION.match(p):
                in_embedded_citation = True
                continue
            if in_embedded_citation and _EMBEDDED_FOLLOWUP.match(p):
                continue
            if not opening.match(p) or _UNFINISHED.search(last):
                in_embedded_citation = False
                continue
            # Preserve cross-page isnads broken across a page turn before any matn begins
            if (
                rule.marker is None
                and not rule.sentences
                and idx > 0
                and page_of[idx] > page_of[idx - 1]
                and last_start_idx is not None
                and not _EXPLICIT_NEW_REPORT_RESET.match(p)
            ):
                prev_chunk = "\n".join(paragraphs[last_start_idx:idx]).strip()
                if (
                    0 < len(prev_chunk) < 520
                    and not _TERMINAL_PUNCT_RE.search(prev_chunk)
                    and _ISNAD_STUB_SIGNAL.search(prev_chunk)
                    and _split_isnad_and_matn(prev_chunk)[0] is None
                ):
                    continue
            starts[at] = None
            last_start_idx = idx
            in_embedded_citation = False
    cuts: set[int] = {at for at, p in zip(offsets, paragraphs, strict=True) if _VERSE.match(p)}
    if rule.prose:
        length = _PASSAGE
        for at, p, last in zip(offsets, paragraphs, ["", *paragraphs], strict=False):
            if length >= _PASSAGE and (length >= 8 * _PASSAGE or re.search(r"[.؟!»)]\W*$", last) or not last):
                cuts.add(at)
                length = 0
            length += len(p)
    if rule.marker:
        view = text.translate(_WESTERN)
        found = [(m.end() - len(m[0].lstrip()), int(m[1])) for m in MARKERS[rule.marker].finditer(view)]
        count = [found[i] for i in follow([n for _, n in found], rule.restarts)]
        if len(count) > len(starts) / 2:  # else stray numbers in an unnumbered volume
            starts |= count
    chapters_only = rule == Rule(pages=rule.pages)
    # Leave out the indexes. A list of contents can also stand mid-volume, so
    # where one count runs through the volume it must have ended.
    late = page_of[0] + (page_of[-1] - page_of[0]) * 0.75 if page_of else 0
    if rule.marker and not rule.restarts and starts:
        late = max(late, page_of[bisect_right(offsets, max(starts)) - 1] - 1)
    total = next(
        (at for at, p, page in zip(offsets, paragraphs, page_of, strict=True) if page > late and _BACK_MATTER.match(p)),
        total,
    )
    starts = {at: number for at, number in starts.items() if at < total}
    headings: dict[int, str] = {}
    ordered = [*sorted(starts), total]
    for at, p in zip(offsets, paragraphs, strict=True):
        p = p[: ordered[min(bisect_left(ordered, at), len(starts))] - at]  # a report can begin on the heading's line
        if at < total and _HEADING.match(p):
            headings[at] = p
    pieces: list[Piece] = []
    chapter: str | None = None
    marks = sorted({0, *starts, *headings, *(at for at in cuts if at < total), total})
    for at, end in zip(marks, marks[1:], strict=False):
        if at in headings:
            chapter = headings[at]
            at = min(at + len(chapter) + 1, end)
        body, note = _without_note(_NEXT_NUMBER.sub("", text[at:end].strip()))
        if len(re.findall(r"[^\W\d_]", strip_diacritics(body))) < (_MIN_LETTERS_NUMBERED if starts.get(at) else _MIN_LETTERS):
            continue
        pieces.append(
            Piece(
                body, starts.get(at), page_of[bisect_right(offsets, at) - 1], page_of[bisect_right(offsets, end - 2) - 1],
                chapter, note, at in starts or (chapters_only and chapter is not None) or bool(_REPORT_START.match(body)),
            )
        )
    return pieces


def _without_note(text: str) -> tuple[str, str | None]:
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if i and _COMPILER.match(line):
            return "\n".join(lines[:i]), "\n".join(lines[i:])
    return text, None


_SAYINGS = rf"(?:{_REPORT}|{_SAYING})"
RULES: dict[str, Rule] = {
    "11025": Rule("59 / 20 -"),  # Wasa'il al-Shi'a
    "11015": Rule("59 / 20 -", pages={1: (59, None)}),  # Mustadrak al-Wasa'il
    "12024": Rule("20 -", restarts=True),  # Tafsir Nur al-thaqalayn
    "15253": Rule(opening=r"\(\)\s*-", sentences=True, pages={1: (27, None)}),  # Mishkat al-anwar
    "16007": Rule(opening=_SAYINGS, sentences=True, pages={1: (3, None)}),  # al-Jawahir al-saniyya
    "27186": Rule(opening=_REPORT, pages={1: (33, None), 2: (1, 312)}),  # I'lam al-wara
    "71423": Rule(opening=_REPORT, pages={1: (23, 516), 2: (1, 382), 3: (1, 370)}),  # al-Iqbal
    "71551": Rule(opening=_REPORT),  # Falah al-sa'il
    "71561": Rule(opening=_REPORT),  # Muhaj al-da'awat
    "71576": Rule(opening=_REPORT, pages={1: (11, None)}),  # 'Uddat al-da'i
    "71659": Rule(opening=_REPORT, pages={1: (1, 186)}),  # Jami' al-akhbar
    "86840": Rule(opening=_REPORT, pages={1: (27, None), 2: (617, 998)}),  # Kashf al-ghumma
    # Makarim al-akhlaq; «من الفردوس ، قال النبي» names the book quoted
    "27049": Rule(opening=rf"(?:{_SAYINGS}|{_word('من')}\s[^،,:]{{2,40}}[،,:])", pages={1: (8, 477)}),
    "86532": Rule(opening=rf"(?:\(\d+\)\W*)?{_any('و كان من دعائه')}", pages={1: (10, 262)}),  # al-Sahifa al-Sajjadiyya
    "86805": Rule("20 -", restarts=True, pages={1: (1, 346), 2: (35, 394)}),  # 'Awalim al-'ulum
    "11013": Rule("… (20)", restarts=True),  # 'Awali al-la'ali
    # Jami' ahadith al-Shi'a; the second number tells a report whose first is misprinted
    "10565": Rule(
        "59 (20)", opening=rf"\d+\s*{_DASH}?\s*\(\s*\d+\s*\)",
        volumes=dict.fromkeys(range(16, 20), Rule("^ (20)", restarts=True)),
    ),
    "71660": Rule("59- 20 الكافي"),  # al-Wafi
    "10050": Rule(opening=_SAYINGS, pages={1: (3, 548)}),  # al-Muqni'
    "15078": Rule(opening=_REPORT, pages={2: (308, 556)}),  # al-Tara'if
    "15102": Rule(opening=_SAYINGS, sentences=True, pages={1: (4, None)}),  # al-Muhtadar
    "15191": Rule(opening=_REPORT, pages={1: (1, 298)}),  # Sa'd al-su'ud
    "15226": Rule(opening=_SAYINGS, sentences=True, pages={1: (8, None)}),  # Kashf al-mahajja
    "15269": Rule("20 -", restarts=True, pages={1: (9, None)}),  # Nuzhat al-nazir
    "16028": Rule("20 -", restarts=True),  # Hilyat al-abrar
    "27033": Rule(opening=_SAYINGS, pages={1: (33, 468)}),  # A'lam al-din
    # al-Iqaz; «التاسع عشر : ما رواه الطبرسي»
    "27083": Rule(opening=rf"(?:{_REPORT}|[^:]{{3,30}}:\s*{_any('ما رواه|ما رووه|ما روي')})", pages={1: (8, 427)}),
    "71401": Rule("20 -", restarts=True, pages={1: (13, 836)}),  # Ghurar al-hikam
    "86593": Rule(opening=rf"(?:{_SAYINGS}|{_any('الباب')})", pages={1: (17, 217)}),  # al-Malahim wa-l-fitan
    "71405": Rule("20 -", restarts=True, pages={1: (27, None)}),  # Ithbat al-hudat
    "71664": Rule("99-/20 -", opening=r"99\W*-\s*-"),  # al-Burhan
    "11012": Rule(opening=_REPORT, pages={2: (256, 509)}),  # Rawdat al-wa'izin
    "12538": Rule(opening=_REPORT, pages={2: (205, 446)}),  # Irshad al-qulub
    # Mustadrak al-'awalim, by its printed volume numbers
    "13244": Rule(
        "20 -", restarts=True,
        pages={
            11: (15, 1190), 17: (3, 734), 18: (4, 340), 19: (5, 458),
            20: (5, 1174), 21: (8, 512), 22: (10, 553), 23: (5, 628),
        },
    ),
    "10112": Rule(prose=True, pages={1: (65, None)}),  # Fiqh al-Rida
    "10412": Rule(opening=_REPORT, pages={1: (13, 282), 2: (1, 509)}),  # al-Ihtijaj
    "10419": Rule("20 -", restarts=True, pages={1: (39, 560)}),  # Nahj al-balagha
    "11001": Rule(opening=_REPORT, pages={1: (1, 366)}),  # al-Ikhtisas
    "12008": Rule("… 20 -", pages={1: (9, None)}),  # Tafsir ascribed to al-'Askari
    "12013": Rule("20 -", restarts=True),  # Tafsir al-'Ayyashi
    "15047": Rule("59 / 20 -", pages={1: (31, 616)}),  # al-Thaqib fi al-manaqib
    "15052": Rule("20 -", restarts=True, pages={1: (17, None), 3: (972, 1178)}),  # al-Khara'ij
    "15056": Rule("20 -", restarts=True, pages={1: (15, None)}),  # al-Da'awat
    "15139": Rule(opening=_SAYINGS, sentences=True, pages={1: (11, None)}),  # Tuhaf al-'uqul
    "15224": Rule("… (20)", pages={1: (119, None)}),  # Kitab Sulaym
    "15249": Rule(opening=_SAYINGS, sentences=True, pages={1: (549, None)}),  # Mustatrafat al-Sara'ir
    "15255": Rule(pages={1: (5, None)}),  # Misbah al-shari'a: a chapter is a report
    "16045": Rule("20 -", pages={1: (80, None)}),  # Sharh al-akhbar
    "16066": Rule(prose=True),  # Manaqib Al Abi Talib
    "27046": Rule("59 / 20 -", pages={1: (45, None)}),  # Mukhtasar al-basa'ir
    "71404": Rule(prose=True, pages={1: (39, 183)}),  # Tawhid al-Mufaddal
    "71525": Rule(opening=_REPORT, pages={1: (11, None)}),  # al-Ja'fariyyat
    "71542": Rule("20 -", opening=_REPORT, pages={2: (11, None)}),  # Da'a'im al-Islam
    "71546": Rule("20 -", restarts=True, pages={1: (39, 94)}),  # Sahifat al-Rida
    "86423": Rule(prose=True, pages={1: (15, None)}),  # Ithbat al-wasiyya
    "86666": Rule(opening=_REPORT, pages={1: (20, None)}),  # Ta'wil al-ayat
    "86907": Rule(prose=True, pages={1: (37, None)}),  # Muntakhab al-anwar
    # Audited books, split here and given chains by stage2_extract.
    "10107": Rule("20 -", restarts=True),  # 'Ilal al-shara'i'
    "10267": Rule(prose=True),  # Misbah al-mutahajjid
    "10414": Rule("20 -"),  # al-Zuhd
    "12015": Rule(opening=rf"(?:{_REPORT}|{_word('و')}?\s*{_any('في رواية')})"),  # Tafsir al-Qummi
    "14032": Rule("… 20 - حدثنا", restarts=True),  # 'Uyun akhbar al-Rida
    "15015": Rule(pages={1: (17, None)}),  # al-Arba'un (Muntajab al-Din)
    "15032": Rule(opening=_REPORT),  # Amali al-Murtada
    "15033": Rule("… 20 - حدثنا", restarts=True, pages={1: (49, None)}),  # Amali al-Saduq
    "15035": Rule("20 -", restarts=True),  # Amali al-Mufid
    "15046": Rule("20 -", restarts=True, pages={1: (17, None)}),  # al-Tawhid
    "15084": Rule(opening=_REPORT),  # al-Ghayba (al-Tusi)
    "15101": Rule("20 -", restarts=True),  # al-Mahasin
    "15107": Rule("… 20 -", restarts=True),  # al-Mazar (al-Mufid)
    "15126": Rule("… 20 -", restarts=True, pages={1: (17, None)}),  # al-Nawadir
    "15136": Rule("… (20) حدثنا", restarts=True, pages={1: (20, None)}),  # Basa'ir al-darajat
    "15151": Rule(opening=_REPORT),  # Thawab al-a'mal
    "15165": Rule("59 / 20 -", pages={1: (65, None)}),  # Dala'il al-imama
    "15197": Rule(),  # Sifat al-Shi'a
    "15213": Rule(opening=r"الحديث\s+\d"),  # Fada'il al-Shi'a
    "15220": Rule("20 -", restarts=True, pages={1: (18, None)}),  # al-Ghayba (al-Nu'mani)
    "15235": Rule(pages={1: (17, None)}),  # Mi'at manqaba
    "15254": Rule("20 -", restarts=True),  # Musadaqat al-ikhwan
    "15257": Rule("20 -", restarts=True),  # Ma'ani al-akhbar
    "15339": Rule("20 -", restarts=True),  # al-Khisal
    "16013": Rule("20 -", pages={1: (101, None)}),  # al-Mustarshid
    "16054": Rule(opening=_REPORT),  # Kifayat al-athar
    "16063": Rule(opening=_REPORT),  # Muqtadab al-athar
    "27013": Rule("20 -"),  # al-Mu'min
    "27025": Rule("20 -", pages={1: (35, None)}),  # Qisas al-anbiya'
    "27035": Rule(opening=_REPORT, pages={2: (1, 387)}),  # al-Irshad
    "27036": Rule("20 -", pages={1: (29, None)}),  # al-Tamhis
    "27040": Rule("20 -", restarts=True, pages={1: (17, 154)}),  # Fada'il al-ashhur
    "27041": Rule("20 -", pages={1: (1, 396)}),  # Qurb al-isnad
    "27045": Rule("20 -", restarts=True),  # Kamal al-din
    "27047": Rule("20 -", pages={1: (103, 352)}),  # Masa'il 'Ali b. Ja'far
    "27170": Rule(opening=_REPORT, pages={1: (45, None)}),  # Tafsir Furat
    "27197": Rule("20 -", restarts=True),  # Bisharat al-Mustafa
    "27725": Rule("… 20 -", restarts=True),  # Amali al-Tusi
    "27788": Rule("20 -", restarts=True, pages={1: (25, None)}),  # al-Mazar al-kabir
    "70349": Rule("20 -"),  # al-Imama wa-l-tabsira
    "86022": Rule("… 20 .", restarts=True, pages={1: (121, None)}),  # al-Usul al-sittat 'ashar
    "86698": Rule(opening=_REPORT, pages={1: (232, 541)}),  # Tafsir al-Hibari
    "86827": Rule("20 -", restarts=True, pages={2: (1, 0)}),  # Kamil al-ziyarat; 2 is an index
    "ab:4860": Rule(
        opening=r"-\s[^\W\d]", sentences=True, plain=True, pages={1: (81, None)},
        notes=r"(?s)\(\s*1\s*\)\s*\.\s*(?![-\d])(?!.*\(\s*1\s*\)\s*\.)",
    ),  # Nawadir al-Rawandi
    "sayyari:qiraat": Rule(opening=_REPORT, plain=True),  # damaged scan: few reports can be told apart
}


@dataclass
class SplitStats:
    source_book_id: str
    reports: int = 0
    numbered: int = 0
    unmarked: int = 0
    missing: dict[int, list[int]] = field(default_factory=dict)  # volume -> numbers skipped


def read_volumes(
    db: Session, book: Book, rule: Rule
) -> Iterator[tuple[int, dict[int, str], list[tuple[int, list[str]]]]]:
    """Each volume's number, page addresses and pages of paragraphs."""
    volumes = db.scalars(
        select(Page.volume_number)
        .where(Page.book_id == book.id, Page.volume_number > 0)  # 0 is the editor's introduction
        .distinct()
        .order_by(Page.volume_number)
    ).all()
    with ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool:  # starts workers only when used
        for volume in volumes:
            first, last = rule.pages.get(volume, (0, None))
            query = select(Page.page_number, Page.source_url, Page.html_raw).where(
                Page.book_id == book.id, Page.volume_number == volume, Page.page_number >= first
            )
            if last is not None:
                query = query.where(Page.page_number <= last)
            if rule.plain:
                query = query.with_only_columns(Page.page_number, Page.source_url, Page.text_raw)
            rows = db.execute(query.order_by(Page.page_number)).all()
            if bare := [number for number, _, html in rows if not html]:
                # Their text_raw has footnotes mixed in; splitting that would
                # pass an editor's words off as hadith.
                raise ValueError(f"{book.source_book_id} volume {volume}: no stored HTML for pages {bare[:5]}")
            pages = [html for _, _, html in rows]
            if rule.plain:
                paragraphs = map(str.splitlines, pages)
            elif len(rows) > 100:
                paragraphs = pool.map(page_paragraphs, pages, chunksize=25)
            else:
                paragraphs = map(page_paragraphs, pages)
            yield (
                volume,
                {number: url for number, url, _ in rows},
                list(zip([number for number, _, _ in rows], paragraphs, strict=True)),
            )


def split_book(db: Session, source_book_id: str, rule: Rule | None = None) -> SplitStats:
    from eshia_research.stage2_extract import _split_isnad_and_matn  # it splits by the rules above

    rule = rule or RULES[source_book_id]
    if db.scalar(
        select(func.count(StagedChain.id))
        .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
        .where(StagedReport.source_book_id == source_book_id)
    ):
        raise ValueError(f"{source_book_id} is an audited book with chains; use extract-stage2")
    book = db.scalar(select(Book).where(Book.source_book_id == source_book_id))
    if book is None:
        raise ValueError(f"unknown book {source_book_id}")
    db.execute(delete(StagedReport).where(StagedReport.source_book_id == source_book_id))
    stats = SplitStats(source_book_id)
    for volume, urls, pages in read_volumes(db, book, rule):
        pieces = split_volume(pages, rule.volumes.get(volume, rule))
        numbers = [piece.number for piece in pieces if piece.number is not None]
        stats.numbered += len(numbers)
        stats.unmarked += sum(not piece.marked for piece in pieces)
        if skipped := missing_numbers(numbers):
            stats.missing[volume] = skipped
        for piece in pieces:
            isnad, matn, confidence = _split_isnad_and_matn(piece.text)
            meta = {"chapter": piece.chapter, "compiler_note": piece.note}
            db.add(
                StagedReport(
                    source_book_id=source_book_id,
                    tier="collection",
                    volume=volume,
                    start_page=piece.start_page,
                    end_page=piece.end_page,
                    report_number=None if piece.number is None else str(piece.number),
                    layer="primary_text" if piece.marked else "unmarked_text",
                    isnad_raw=isnad,
                    matn_raw=matn,
                    matn_norm=normalise_arabic_persian(strip_diacritics(matn)),
                    source_url=urls[piece.start_page],
                    parser_confidence=confidence,
                    metadata_json={key: value for key, value in meta.items() if value} or None,
                )
            )
            stats.reports += 1
    db.commit()
    return stats
