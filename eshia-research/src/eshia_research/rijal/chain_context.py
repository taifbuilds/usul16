"""Match a name no book lists to a known one standing in the same chains.

A misspelt, shortened or lengthened name («عمر بن اذنية», «ابن مقبرة») is
matched only when two things agree: its words fit the known name, and the men
before and after it in the chain are the known man's own neighbours, in order.
Rare neighbours count for more than common ones: evidence is measured in bits.
Fed the neighbours of some other name instead, it matches 24 names of 12,906
where the real neighbours match 2,614.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from collections.abc import Hashable, Iterable
from dataclasses import dataclass
from functools import lru_cache

from eshia_research.normalise import normalise_arabic_persian as _n

MIN_BITS, MIN_BITS_MISSPELT, MARGIN = 15, 20, 5
# An author naming the neighbour is firmer than a like chain, so fewer bits do;
# but the more men of that name the book has, the more it takes (log2 of them).
MIN_BITS_BIOGRAPHY = 5
_ESTABLISHED = 20  # catalogued names
_REACH = 3  # neighbours compared on each side
_BIN, _IBN, _AL, _ABD = _n("بن"), _n("ابن"), _n("ال"), {_n("عبد"), _n("عبید")}
_ABU, _WA = _n("ابو"), _n("و")
_KUNYA = {_ABU, _n("ابی"), _n("ابا")}
OLD_SPELLINGS = {
    _n(old): _n(new)
    for old, new in {
        "الحرث": "الحارث", "اسحق": "اسحاق", "ابرهيم": "ابراهيم", "داوود": "داود", "الرحمان": "الرحمن",
    }.items()
}
# Letters that differ only by dots, which copyists and scanners confuse.
_DOTLESS = str.maketrans(
    {_n(a): _n(b) for a, b in zip("تثنيئجخذزشضظغق", "بببببححدرسصطعف", strict=True)}
)


@lru_cache(maxsize=None)
def fold(word: str) -> str:
    return OLD_SPELLINGS.get(word, word).removeprefix(_AL).replace("ة", "ه").replace("ء", "")


def text_words(text: str) -> list[str]:
    """Folded words without «بن»; «عبد الله» is one word."""
    words: list[str] = []
    for raw in text.split():
        if words and words[-1].removeprefix(_WA) in _ABD:
            words[-1] += fold(raw)
        elif raw != _BIN and (word := _ABU if raw in _KUNYA else fold(raw)):
            words.append(word)
    return words


def name_words(name: str) -> list[str]:
    """`text_words` of a name, without a kunya that has the name after it."""
    words = text_words(name)
    return words[2:] if len(words) >= 4 and words[0] == _ABU else words


def _one_letter_apart(a: str, b: str) -> bool:
    if len(a) == len(b):
        d = [i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]
        return len(d) == 1 or (
            len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]]
        )
    short, long = sorted((a, b), key=len)
    return len(long) == len(short) + 1 and any(long[:i] + long[i + 1 :] == short for i in range(len(long)))


def established_words(names: Iterable[str]) -> frozenset[str]:
    """Words so many names have that one is no slip for another: «أحمد» and
    «محمد» are a letter apart and two men."""
    count = Counter(word for name in names for word in set(text_words(name)))
    return frozenset(word for word, n in count.items() if n >= _ESTABLISHED)


def _same_word(a: str, b: str, established: frozenset[str]) -> int | None:
    """0 the same, 1 a likely slip of the pen, None another word."""
    if a == b:
        return 0
    if a in established and b in established:
        return None
    slip = a.translate(_DOTLESS) == b.translate(_DOTLESS) or (min(len(a), len(b)) >= 4 and _one_letter_apart(a, b))
    return 1 if slip else None


def fits(
    left: list[str], right: list[str], established: frozenset[str] = frozenset()
) -> tuple[int, int] | None:
    """(words left out inside, slips) if the shorter name can be the longer."""
    short, long = sorted((left, right), key=len)
    if len(short) < 2:
        return None
    slips, gaps, j = 0, 0, 0
    for i, word in enumerate(short):
        while j < len(long) and (same := _same_word(word, long[j], established)) is None:
            if i == 0:
                return None  # the man's own name must be there
            gaps, j = gaps + 1, j + 1
        if j == len(long):
            return None
        slips, j = slips + same, j + 1
    return (gaps, slips) if slips <= 1 else None


def _title(name: str) -> str | None:
    """The word a bare «السكري» or «ابن مقبرة» is known by."""
    words = name.split()
    if len(words) == 1 and words[0].startswith(_AL):
        return fold(words[0])
    return fold(words[1]) if len(words) == 2 and words[0] == _IBN else None


@dataclass(frozen=True)
class Match:
    bearer: Hashable
    name: str
    bits: float


class ChainContext:
    """`chains` are lists of positions, each holding the names read there;
    `bearer` maps a name to the person it was identified as, if any."""

    def __init__(
        self, chains: Iterable[list[list[str]]], bearer: dict[str, int], established: frozenset[str]
    ):
        self.bearer, self.established = bearer, established
        count: Counter[Hashable] = Counter()
        seen: defaultdict[str, set] = defaultdict(set)
        for chain in chains:
            keys = [frozenset(self._key(name) for name in names) for names in chain]
            for at in keys:
                count.update(at)
            for i, names in enumerate(chain):
                sides = tuple(keys[max(0, i - _REACH) : i][::-1]), tuple(keys[i + 1 : i + 1 + _REACH])
                for name in names:
                    seen[name].add(sides)
        total = count.total()
        self.bits = {key: math.log2(total / n) for key, n in count.items()}
        self.seen = dict(seen)
        self.names: defaultdict[Hashable, set[str]] = defaultdict(set)
        self.by_first: defaultdict[str, set[tuple[Hashable, str]]] = defaultdict(set)
        self.by_word: defaultdict[str, set[tuple[Hashable, str]]] = defaultdict(set)
        self.words: dict[str, list[str]] = {}
        self._beside: dict[Hashable, defaultdict] = {}

    def _key(self, name: str) -> Hashable:
        return self.bearer.get(name) or " ".join(name_words(name))

    def add(self, bearer: Hashable, name: str) -> None:
        """Offer `name` as one the bearer is known by."""
        if name in self.seen:
            self.names[bearer].add(name)
        words = self.words[name] = name_words(name)
        if len(words) >= 2:
            self.by_first[words[0].translate(_DOTLESS)].add((bearer, name))
            for word in words[1:]:
                self.by_word[word].add((bearer, name))

    def _candidates(self, name: str) -> dict[Hashable, tuple[tuple[int, int], str]]:
        found: dict[Hashable, tuple[tuple[int, int], str]] = {}
        title = _title(name)
        if title:
            for bearer, known in self.by_word.get(title, ()):
                found[bearer] = ((0, 0), known)
        words = name_words(name)
        for bearer, known in self.by_first.get(words[0].translate(_DOTLESS), ()) if len(words) >= 2 else ():
            fit = fits(words, self.words[known], self.established) if known != name else None
            if fit and (bearer not in found or sum(fit) < sum(found[bearer][0])):
                found[bearer] = (fit, known)
        return found

    def _neighbours(self, bearer: Hashable) -> defaultdict:
        if bearer not in self._beside:
            beside = self._beside[bearer] = defaultdict(set)
            for name in self.names[bearer]:
                for sides in self.seen[name]:
                    for side in (0, 1):
                        for key in sides[side][0] if sides[side] else ():
                            beside[side, key].add((name, sides))
        return self._beside[bearer]

    def _shared(self, one: tuple[frozenset, ...], other: tuple[frozenset, ...]) -> float:
        bits = 0.0
        for a, b in zip(one, other, strict=False):
            if not a & b:
                break
            bits += max(self.bits[key] for key in a & b)
        return bits

    def evidence(self, name: str, bearer: Hashable) -> float:
        beside = self._neighbours(bearer)
        return max(
            (
                self._shared(sides[0], theirs[0]) + self._shared(sides[1], theirs[1])
                for sides in self.seen.get(name, ())
                for known, theirs in set().union(
                    *(beside.get((side, key), ()) for side in (0, 1) for key in (sides[side][0] if sides[side] else ()))
                )
                if known != name
            ),
            default=0.0,
        )

    def match(self, name: str) -> Match | None:
        """The one bearer whose chains these are; a catalogued man (an int key)
        is preferred to another unlisted spelling with like evidence."""
        scored = sorted(
            ((self.evidence(name, b), b, known, fit[1]) for b, (fit, known) in self._candidates(name).items()),
            key=lambda row: -row[0],
        )
        catalogued = [row for row in scored if isinstance(row[1], int)]
        for pool in (catalogued, scored):
            if not pool or pool[0][0] < scored[0][0] - MARGIN:
                continue
            bits, bearer, known, slips = pool[0]
            clear = len(pool) == 1 or pool[1][0] < bits - MARGIN
            if clear and bits >= (MIN_BITS_MISSPELT if slips else MIN_BITS):
                return Match(bearer, known, bits)
        return None


class BiographyIndex:
    """Entries of biographical books, searched for a man whose name fits and
    whose teachers or students in the chains the author names too."""

    _HEAD_WORDS = 14

    def __init__(
        self, entries: Iterable[tuple[int, int, str, str]], neighbours: Iterable[str], established: frozenset[str]
    ):
        """`entries`: (entry id, book id, name, text); `neighbours`: every name
        that will be looked for in the texts."""
        self.established = established
        needles = {needle for name in neighbours if (needle := self._needle(name))}
        lengths: defaultdict[str, set[int]] = defaultdict(set)
        for needle in needles:
            lengths[needle[0]].add(len(needle))
        self.entries: dict[int, tuple[int, list[str], str]] = {}
        self.naming: defaultdict[tuple[str, ...], set[int]] = defaultdict(set)
        self.by_ends: defaultdict[tuple[str, str], list[int]] = defaultdict(list)
        self._namesakes: dict[str, dict[int, list[int]]] = {}
        for entry_id, book_id, name, text in entries:
            head = name_words(name)[: self._HEAD_WORDS]
            if len(head) < 2:
                continue
            self.entries[entry_id] = (book_id, head, name)
            for word in set(head[1:]):
                self.by_ends[head[0], word].append(entry_id)
            words = text_words(re.sub(r"[^\w\s]|\d", " ", text))
            for i, word in enumerate(words):
                bare = fold(word[1:]) if word[:1] == _WA else word  # «وشعبة»
                for start in {word, bare}:
                    for length in lengths.get(start, ()):
                        if (needle := (start, *words[i + 1 : i + length])) in needles:
                            self.naming[needle].add(entry_id)

    @staticmethod
    def _needle(name: str) -> tuple[str, ...]:
        words = name_words(name)
        return tuple(words[1:] if words[:1] == [_IBN] else words)

    def namesakes(self, name: str) -> dict[int, list[int]]:
        """book id -> its entries that the name, as written, could mean."""
        if name in self._namesakes:
            return self._namesakes[name]
        words = name_words(name)
        found = self._namesakes[name] = defaultdict(list)
        for entry_id in self.by_ends.get((words[0], words[-1]), ()) if len(words) >= 2 else ():
            book_id, head, _known = self.entries[entry_id]
            if len(head) >= len(words) and (fit := fits(words, head)) and fit == (min(fit[0], 1), 0):
                found[book_id].append(entry_id)
        return found

    def only_namesakes(self, name: str) -> list[int]:
        """Entries of that very name, if no book has more than one: a pointer
        to who he may be, not evidence that he is."""
        found = self.namesakes(name).values()
        return [rows[0] for rows in found] if all(len(rows) == 1 for rows in found) else []

    def match(self, name: str, neighbours: Iterable[str]) -> list[Match]:
        """The best entry of each book, where one book does not offer two."""
        words, title = name_words(name), _title(name)
        bits: Counter[int] = Counter()
        for needle in {self._needle(other) for other in neighbours} - {self._needle(name)}:
            naming = self.naming.get(needle, ())
            for entry_id in naming:
                bits[entry_id] += math.log2(len(self.entries) / len(naming))
        namesakes = self.namesakes(name)
        scored: defaultdict[int, list[tuple[float, int]]] = defaultdict(list)
        for entry_id, shared in bits.items():
            if shared < MIN_BITS_BIOGRAPHY:
                continue
            book_id, head, known = self.entries[entry_id]
            if entry_id in namesakes.get(book_id, ()):
                needed = MIN_BITS_BIOGRAPHY + math.log2(len(namesakes[book_id]))
            elif shared < MIN_BITS:
                continue
            elif title in head[1:] or (fit := fits(words, head, self.established)) and fit[0] <= 1:
                # Misspelt, a bare title, or more than the entry says. «أحمد بن
                # محمد الصفدي» is no «أحمد بن محمد» where the book has several.
                if len(head) < len(words) and len(self.namesakes(known).get(book_id, ())) > 1:
                    continue
                needed = MIN_BITS
            else:
                continue
            if shared >= needed:
                scored[book_id].append((shared, entry_id))
        matches = []
        for rows in scored.values():
            rows.sort(reverse=True)
            if len(rows) == 1 or rows[1][0] < rows[0][0] - MARGIN:
                matches.append(Match(rows[0][1], self.entries[rows[0][1]][2], rows[0][0]))
        return sorted(matches, key=lambda match: -match.bits)
