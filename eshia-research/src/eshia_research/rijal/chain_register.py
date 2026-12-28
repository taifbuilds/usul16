"""One record for every name that stands in a chain, known or not.

`persons` holds men some book describes. A name no book describes still
narrates, so it is registered here with what the chains themselves show: whom
he narrates from, who narrates from him, and where. A record is a *name*: two
unknown men who share one are one record, and one man spelled two ways is two.
Text that is not a name is kept as `not_a_name`, so nothing is dropped unseen.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from eshia_research.corpus import CANONICAL_FOUR_BOOK_SOURCE_IDS
from eshia_research.models import (
    Book,
    Chain,
    ChainName,
    ChainNode,
    Hadith,
    Person,
    PersonEntryLink,
    RijalEntry,
    StagedChain,
    StagedChainNode,
    StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian as _n
from eshia_research.rijal.chain_context import (
    OLD_SPELLINGS,
    BiographyIndex,
    ChainContext,
    established_words,
    fold,
    name_words,
)
from eshia_research.rijal.namazi import LINK_SUBJECT, NAMAZI_ORIGIN
from eshia_research.rijal.person_resolver import (
    PersonLookup,
    _explicit_masum_person,
    build_person_lookup,
)
from eshia_research.rijal.sunni_rijal import SUNNI_ENTRY_KIND

IDENTIFIED, POSSIBLE, SHARED = "identified", "possible_match", "shared"
SPELLING, UNLISTED, NOT_A_NAME = "probable_spelling_variant", "unlisted", "not_a_name"
IMAM, VARIANT, SUNNI = "imam", "variant", "sunni_books"
_UNRESOLVED = {POSSIBLE, SPELLING, UNLISTED}
_MAX_EXAMPLES = 5
_MAX_NEIGHBOURS = 12
_MAX_CANDIDATES = 40


def _words(text: str) -> frozenset[str]:
    return frozenset(_n(text).split())


_BIN = _n("بن")
_KUNYA = _words("ابو ابی ابا")
_HEADS = {_n("ابو"), _n("ابن"), _n("ام"), _n("بنت"), _n("عبد"), _n("عبید")}
_OPENERS = _words("عن قال حدثنا حدثنی حدثنيه اخبرنا اخبرنی فاخبرنی انبانا روی رواه ایضا الشیخ السید و ومنه عنه وعنه")
_KIN = _words("ابیه ابی جده عمه اخیه خاله امه عمی خالی جدی اخی ابوه ابنه عمته امی")
# How chains number the Imams who share a kunya.
_NUMBERED_IMAMS = {
    _n(name): _n(imam)
    for name, imam in {
        "ابو الحسن الاول": "موسى بن جعفر الكاظم",
        "ابو الحسن الثاني": "علي بن موسى الرضا",
        "ابو الحسن الثالث": "علي بن محمد الهادي",
        "ابو جعفر الثاني": "محمد بن علي الجواد",
    }.items()
}
# Books Bihar cites without the colon that would give them away.
_BOOKS = {
    _n(title)
    for title in ("كامل الزيارة", "جمال الأسبوع", "مجمع البيان", "جامع الأخبار", "المناقب لابن شهرآشوب", "شيخ الطائفة")
}
_GROUPS = _words("جماعة عدة العدة رهط اصحابنا")
# Words that end a name: from here on it is the report or an editor speaking.
_STOPS = _words(
    "قال قالت قلت یقول انه انها ان فی قوله رفعه یرفعه باسناده بسنده بالاسناد باسنادهما عمن عن مثله نحوه "
    "کلهم جمیعا جمیعهما ذکره یعنی الی عند کان وکان لما اذا عنهم عنهما عنه منهم غیره وغیره وغیرهم "
    "وغیرهما معا او مرسلا مرفوعا رفع یرفع باسانید باختلاف له سمعت سالت سالته وسالته الا لا ما من هو هذا رجل بعض رضی رحمه رحمة "
    "قدس صلوات صلی سنة معنعنا اجازة قراءة فیما"
)
_HONORIFIC_RE = re.compile(
    rf"\s(?:{_n('علیه')}|{_n('علیهما')}|{_n('علیهم')})\s+(?:{_n('السلام')}|{_n('السلم')})|\s(?:ع|ص|ره|رض|عج|قده)(?=\s|$)"
)
_PARENS_RE = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
_NOISE_RE = re.compile(r"[^\w\s:]|[\d_]")


def register_keys(name: str) -> list[str]:
    """How the register may spell a printed name: as it is, without honorifics, «أبي فلان» as «أبو فلان»."""
    printed = _n(name)
    words = _HONORIFIC_RE.sub(" ", f" {printed}").split()
    bare = " ".join(words)
    nominative = " ".join([_n("ابو"), *words[1:]]) if words and words[0] in _KUNYA else bare
    return list(dict.fromkeys(key for key in (printed, bare, nominative) if key))


@dataclass
class NameReader:
    """Turns a chain token into the names it holds. `known_first` are the first
    words of catalogued names; `titles` are book titles Bihar glues to a name."""

    known_first: set[str]
    known_names: set[str] | dict = field(default_factory=set)
    titles: list[str] = field(default_factory=list)

    def read(self, token: str) -> list[str]:
        text = _HONORIFIC_RE.sub(" ", " " + _PARENS_RE.sub(" ", token))
        head, _colon, rest = text.partition(":")
        # «الخصال: فلان» names the man after the colon, «فلان: قال كذا» before it.
        first = (head.split() or [""])[0]
        text = _NOISE_RE.sub(" ", head if first in self.known_first else rest or head)
        text = " ".join(text.split())
        for title in self.titles:
            if text == title:
                return []
            if text.startswith(title + " "):
                text = text[len(title) + 1 :]
                break
        names, current = [], []
        for word in self._split_words(text.split()):
            if word is None:
                names.append(current)
                current = []
            else:
                current.append(word)
        names.append(current)
        return [name for words in names if (name := self._name(words))]

    def _split_words(self, words: list[str]) -> Iterable[str | None]:
        """Words in catalogue spelling; None where «و» starts another man."""
        for position, word in enumerate(words):
            if word == "و":
                yield None
                continue
            if (
                word[:1] == "و"
                and word not in self.known_first
                and self._unglue(word[1:], 0)[0] in self.known_first | _HEADS | _KIN
                and (position == 0 or words[position - 1] != _BIN)
            ):
                yield None
                word = word[1:]
            after_bin = position > 0 and words[position - 1] in (_BIN, _n("ابن"))
            yield from self._unglue(word, position, after_bin)

    def _unglue(self, word: str, position: int, after_bin: bool = False) -> list[str]:
        if word in _KUNYA:
            return [_n("ابی") if after_bin else _n("ابو")]
        if len(word) > 4 and word.endswith(_BIN) and word[:-2] in self.known_first:
            return [word[:-2], _BIN]
        if word in (_n("ابن"), _n("ابنی"), _n("ابنا")) and position:
            return [_BIN]
        for head in (_n("عبد"), _n("عبید")):
            rest = word[len(head) :]
            if word.startswith(head) and rest.startswith(_n("ال")) and len(rest) > 3:
                return [head, rest]
        if word.startswith(_n("ابو")) and word not in self.known_first and len(word) > 5:
            return [_n("ابو"), word[3:]]
        return [word]

    def _name(self, words: list[str]) -> str | None:
        while words and (words[0] in _OPENERS or (words[0] in _KIN and len(words) > 1)):
            words = words[1:]
        kept: list[str] = []
        for word in words:
            if word in _STOPS:
                break
            kept.append(word)
        while kept and kept[-1] in {_BIN, *_HEADS}:
            kept.pop()
        name = " ".join(kept)
        if not kept or kept[0] in _KIN | _GROUPS or len(kept) > 16:
            return None
        by_nisba = len(kept) == 1 and re.fullmatch(_n("ال") + r"\w{2,}" + _n("ی"), name)
        starts_like_a_name = kept[0] in self.known_first | _HEADS or _BIN in kept[1:3]
        return name if starts_like_a_name or by_nisba or name in self.known_names else None


def _deletions(text: str) -> Iterable[str]:
    yield text
    for i in range(len(text)):
        yield text[:i] + text[i + 1 :]


class SpellingIndex:
    """Catalogued names one letter away, unless the letter makes a real name
    («الحسن» / «الحسين»), since then it is another man."""

    def __init__(self, names: Iterable[str]):
        self.words: set[str] = set()
        self.by_key: defaultdict[str, set[str]] = defaultdict(set)
        for name in names:
            self.words.update(name.split())
            if self._long_enough(name):
                for key in _deletions(name):
                    self.by_key[key].add(name)

    @staticmethod
    def _long_enough(name: str) -> bool:
        return len(name) >= 14 and name.count(" ") >= 2

    def nearest(self, name: str) -> str | None:
        if not self._long_enough(name):
            return None
        near = set().union(*(self.by_key.get(key, ()) for key in _deletions(name)))
        near = {c for c in near if c != name and self._same_but_misspelt(name, c)}
        return near.pop() if len(near) == 1 else None

    def _same_but_misspelt(self, name: str, catalogued: str) -> bool:
        left, right = name.split(), catalogued.split()
        if len(left) != len(right):
            return name.replace(" ", "") == catalogued.replace(" ", "")
        return all(a == b or a not in self.words for a, b in zip(left, right))


def _book_titles(tokens: Counter[str], known_first: set[str], known_names: dict) -> list[str]:
    """Bihar cites its source as «الخصال: فلان». What stands before a colon at
    least five times is a title, also where the colon was lost."""
    before: Counter[str] = Counter()
    for token, count in tokens.items():
        head, colon, _rest = token.partition(":")
        if colon and len(head.split()) <= 4:
            before[" ".join(_NOISE_RE.sub(" ", head).split())] += count
    found = {
        t for t, count in before.items()
        if t and count >= 5 and t not in known_names
        and t.split()[0] not in {*known_first, *_KUNYA, *_KIN}
    }
    return sorted(
        found | _BOOKS,
        key=len, reverse=True,
    )


def _chains(db: Session):
    """Yield (group, report reference, [(token, node_id), ...]) for every chain."""
    rows = db.execute(
        select(
            Chain.id, Book.source_book_id, Hadith.public_id, Hadith.source_url,
            ChainNode.token_normalised, ChainNode.node_type,
        )
        .join(ChainNode, ChainNode.chain_id == Chain.id)
        .join(Hadith, Hadith.id == Chain.hadith_id)
        .join(Book, Book.id == Hadith.book_id)
        .order_by(Chain.id, ChainNode.position)
    )
    yield from _group(
        (chain, "four_books" if book in CANONICAL_FOUR_BOOK_SOURCE_IDS else "bihar", public_id or url,
         token if kind == "named_narrator" else None)
        for chain, book, public_id, url, token, kind in rows
    )
    rows = db.execute(
        select(StagedChain.id, StagedReport.source_url, StagedChainNode.surface_norm, StagedChainNode.is_gap)
        .join(StagedChainNode, StagedChainNode.staged_chain_id == StagedChain.id)
        .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
        .order_by(StagedChain.id, StagedChainNode.position)
    )
    yield from _group((chain, "other_books", url, None if gap else token) for chain, url, token, gap in rows)


def _group(rows):
    current, tokens, head = None, [], None
    for chain, group, reference, token in rows:
        if chain != current:
            if tokens:
                yield (*head, tokens)
            current, tokens, head = chain, [], (group, reference)
        tokens.append(token)
    if tokens:
        yield (*head, tokens)


def _spellings(name: str) -> Iterable[str]:
    """The same name written otherwise: old spellings, «ه» for «ة», and the
    article chains drop or add («فضيل بن يسار» is «الفضيل بن يسار»)."""
    yield " ".join(OLD_SPELLINGS.get(word, word) for word in name.split())
    yield re.sub(r"(?<=\w{2})ه(?= |$)", "ة", name)
    words = name.split()
    for i, word in enumerate(words):
        if word in _HEADS or word == _BIN or (i and words[i - 1] in _HEADS):
            continue
        other = word[2:] if word.startswith(_AL) else _AL + word
        yield " ".join([*words[:i], other, *words[i + 1 :]])


_AL = _n("ال")
_NEAR = 12  # words around a man's name in his own biography


def _folded(text: str) -> list[str]:
    return [fold(word) for word in re.findall(r"\w+", text)]


def _unattested(name: str, form: str, biography: list[str]) -> bool:
    """Whether the name has words the matched form lacks and the man's own
    biography never puts beside that form: «محمد بن عمارة السكري» is not
    shown to be «محمد بن عمارة الذهلي»."""
    base = _folded(form)
    ignored = {*_folded(name)} - {*base} - _KUNYA
    if not ignored:
        return False
    if not ignored.issubset(biography):
        return True
    beside: set[str] = set()
    for i in range(len(biography) - len(base) + 1):
        if biography[i] == base[0] and biography[i : i + len(base)] == base:
            beside.update(biography[max(0, i - _NEAR) : i + len(base) + _NEAR])
    return not ignored <= beside


class QuotedNames:
    """The fuller name an early author opens with, under a shorter heading:
    «محمد بن الحسن بن أحمد: قال النجاشي: «محمد بن الحسن بن أحمد بن الوليد»."""

    _KEY = 5  # words, so a name and two forebears

    def __init__(self, biographies: Iterable[tuple[int, str]]):
        self.by_opening: defaultdict[tuple[str, ...], list[tuple[int, list[str]]]] = defaultdict(list)
        for person_id, text in biographies:
            _heading, quote, rest = text[:400].partition("«")
            words = _folded(rest)[:20] if quote else []
            self.by_opening[tuple(words[: self._KEY])].append((person_id, words))

    def find(self, name: str) -> list[int]:
        words = _folded(name)
        opening = self.by_opening.get(tuple(words[: self._KEY]), []) if len(words) >= self._KEY else []
        return [person_id for person_id, quoted in opening if quoted[: len(words)] == words]


def _without_nisbas(name: str) -> Iterable[str]:
    """«سعد بن سعد الأشعري القمي» → «سعد بن سعد الأشعري» → «سعد بن سعد»."""
    words = name.split()
    while len(words) > 3 and words[-1].startswith(_AL) and words[-2] not in {_BIN, *_HEADS, *_KUNYA}:
        words = words[:-1]
        yield " ".join(words)


def _identify(
    name: str,
    lookup: PersonLookup,
    spelling: SpellingIndex,
    quoted: QuotedNames,
    namazi_only: set[int],
    biographies: dict[int, list[str]],
):
    """(status, person_id, candidate ids)"""
    mapped_imam = _NUMBERED_IMAMS.get(name)
    masum = _explicit_masum_person(
        mapped_imam or name,
        lookup,
        strict_whole_name=(mapped_imam is None),
    )
    if masum is not None:
        return IMAM, masum, None
    ranked, form, shared = lookup.isnad_candidates(name)
    if not ranked and (men := {lookup.verdicts.representative.get(p, p) for p in quoted.find(name)}):
        return (IDENTIFIED, men.pop(), None) if len(men) == 1 else (SHARED, None, sorted(men))
    for variant in () if ranked else (*_spellings(name), *_without_nisbas(name)):
        ranked, form, shared = lookup.isnad_candidates(variant)
        if ranked:
            break
    candidates = [person_id for person_id, *_ in ranked]
    fitting = [c for c in candidates if not _unattested(name, form, biographies.get(c, []))]
    if len(fitting) == len(candidates):
        winner = None if shared else lookup.decisive(ranked, form)
        if winner in namazi_only and len(ranked) > 1:
            winner = None  # his exact title, but better-known men answer to it too
    else:  # the chain says more than the form: only a biography that knows it decides
        winner = fitting[0] if len(fitting) == 1 else None
    if winner is not None:
        return (IMAM if lookup.person_kind.get(winner) == "masum" else IDENTIFIED), winner, None
    if candidates:
        return (SHARED if fitting else POSSIBLE), None, (fitting or candidates)[:_MAX_CANDIDATES]
    near = spelling.nearest(name)
    if near:
        return SPELLING, None, sorted({pid for pid, *_ in lookup.form_index[near]})[:_MAX_CANDIDATES]
    return UNLISTED, None, None


def _match_by_context(
    chains: list[list[list[str]]], rows: dict[str, dict], lookup: PersonLookup,
    established: frozenset[str], unsettled: Iterable[str],
) -> None:
    """Second pass: names the books do not settle, by the company they keep."""
    named = {name: row["person_id"] for name, row in rows.items() if row["person_id"]}
    context = ChainContext(chains, named, established)
    for name, person_id in named.items():
        context.add(person_id, name)
    in_chains = set(named.values())
    for form, claims in lookup.form_index.items():
        # A short form several men claim says nothing about which one is meant.
        if len(name_words(form)) >= 2 and len({person_id for person_id, *_ in claims}) == 1:
            if claims[0][0] in in_chains:
                context.add(claims[0][0], form)
    unresolved = sorted(unsettled, key=lambda name: (-_total(rows[name]), name))
    for name in unresolved:
        context.add(name, name)
    for name in unresolved:
        match = context.match(name)
        if match is None:
            continue
        row = rows[name]
        if isinstance(match.bearer, int):
            row.update(status=IDENTIFIED, person_id=match.bearer, candidate_person_ids_json=None)
        elif (_total(rows[match.bearer]), match.bearer) > (_total(row), name):
            row.update(status=VARIANT)  # of the commoner spelling
        else:
            continue
        row["profile_json"]["same_as"] = {"name": match.name, "shared_chain_bits": round(match.bits)}


def _match_by_biography(
    db: Session, rows: dict[str, dict], established: frozenset[str], unsettled: list[str]
) -> None:
    """Third pass: names whose neighbours in the chains an author lists among
    a like-named man's teachers and students."""
    beside = {
        name: [other for key in ("narrates_from", "narrated_by") for other, _n in rows[name]["profile_json"][key]]
        for name in unsettled
    }
    person_of = {}
    entries = []
    for person_id, entry_id, book_id, name, text in db.execute(
        select(Person.id, RijalEntry.id, RijalEntry.book_id, RijalEntry.canonical_name_normalised,
               RijalEntry.text_normalised)
        .join(PersonEntryLink, PersonEntryLink.person_id == Person.id)
        .join(RijalEntry, RijalEntry.id == PersonEntryLink.entry_id)
        .where(or_(RijalEntry.id == Person.primary_entry_id, PersonEntryLink.link_type == LINK_SUBJECT))
    ):
        if entry_id in person_of:
            continue
        person_of[entry_id] = person_id
        entries.append((entry_id, book_id, name, text))
    entries += db.execute(
        select(RijalEntry.id, RijalEntry.book_id, RijalEntry.canonical_name_normalised, RijalEntry.text_normalised)
        .where(RijalEntry.entry_kind == SUNNI_ENTRY_KIND)
    ).all()
    index = BiographyIndex(entries, {other for others in beside.values() for other in others}, established)
    for name in unsettled:
        matches, row = index.match(name, beside[name]), rows[name]
        if not matches:
            namesakes = index.only_namesakes(name)
            if namesakes and row["status"] == UNLISTED:
                row["status"] = POSSIBLE
                row["candidate_person_ids_json"] = row["candidate_person_ids_json"] or sorted(
                    {person_of[entry_id] for entry_id in namesakes if entry_id in person_of}
                )
                row["profile_json"]["same_name_in"] = namesakes
            continue
        people = [person_of[match.bearer] for match in matches if match.bearer in person_of]
        if people:
            row.update(status=IDENTIFIED, person_id=people[0], candidate_person_ids_json=None)
        else:
            row.update(status=SUNNI, candidate_person_ids_json=None)
        row["profile_json"]["biographies"] = [
            {"entry_id": match.bearer, "name": match.name, "shared_chain_bits": round(match.bits)}
            for match in matches
        ]


def _total(row: dict) -> int:
    return row["mentions_four_books"] + row["mentions_bihar"] + row["mentions_other_books"]


def compute_chain_register(db: Session) -> tuple[list[dict], dict[str, Counter]]:
    lookup = build_person_lookup(db, include_namazi=True)
    known_first = {name.split()[0] for name in lookup.form_index if name}
    chains = list(_chains(db))
    tokens = Counter(token for *_, chain in chains for token in chain if token)
    reader = NameReader(known_first, lookup.form_index, _book_titles(tokens, known_first, lookup.form_index))
    names_in = {token: reader.read(token) for token in tokens}

    mentions: defaultdict[str, Counter] = defaultdict(Counter)
    teachers: defaultdict[str, Counter] = defaultdict(Counter)
    students: defaultdict[str, Counter] = defaultdict(Counter)
    examples: defaultdict[str, dict[str, None]] = defaultdict(dict)
    for group, reference, chain in chains:
        read = [names_in[token] if token else [] for token in chain]
        for position, token in enumerate(chain):
            for name in read[position] or ([token] if token else []):
                mentions[name][group] += 1
                if reference and len(examples[name]) < _MAX_EXAMPLES:
                    examples[name].setdefault(reference)
                if read[position]:
                    if position + 1 < len(chain):
                        teachers[name].update(read[position + 1])
                    if position:
                        students[name].update(read[position - 1])

    real = {name for names in names_in.values() for name in names}
    spelling = SpellingIndex(lookup.form_index)
    namazi_only = set(db.scalars(select(Person.id).where(Person.origin == NAMAZI_ORIGIN)))
    entries = db.execute(
        select(Person.id, Person.canonical_name_norm, RijalEntry.text_normalised).join(
            RijalEntry, RijalEntry.id == Person.primary_entry_id
        )
    ).all()
    biographies = {person_id: _folded(f"{name} {text}") for person_id, name, text in entries}
    quoted = QuotedNames((person_id, text) for person_id, _name, text in entries)
    rows: dict[str, dict] = {}
    for name, counts in mentions.items():
        status, person_id, candidates = (
            _identify(name, lookup, spelling, quoted, namazi_only, biographies) if name in real else (NOT_A_NAME, None, None)
        )
        rows[name] = {
            "name_norm": name,
            "status": status,
            "person_id": person_id,
            "candidate_person_ids_json": candidates,
            "mentions_four_books": counts["four_books"],
            "mentions_bihar": counts["bihar"],
            "mentions_other_books": counts["other_books"],
            "profile_json": {
                "narrates_from": teachers[name].most_common(_MAX_NEIGHBOURS),
                "narrated_by": students[name].most_common(_MAX_NEIGHBOURS),
                "examples": list(examples[name]),
            },
        }
    established = established_words(lookup.form_index)
    _match_by_context(
        [[names_in[token] if token else [] for token in chain] for *_, chain in chains],
        rows, lookup, established, [name for name, row in rows.items() if row["status"] in _UNRESOLVED],
    )
    _match_by_biography(db, rows, established, [name for name, row in rows.items() if row["status"] in _UNRESOLVED])
    stats = {"names": Counter(), "mentions": Counter()}
    for row in rows.values():
        stats["names"][row["status"]] += 1
        stats["mentions"][row["status"]] += _total(row)
    return list(rows.values()), stats


def build_chain_register(db: Session) -> dict[str, Counter]:
    rows, stats = compute_chain_register(db)
    db.execute(delete(ChainName))
    db.bulk_insert_mappings(ChainName, rows)
    db.flush()
    return stats
