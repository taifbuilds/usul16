"""Al-Khoei's own answer to "who does this bare title mean?".

The Mu'jam catalogues the isnad occurrences of a title («وقع بهذا العنوان في
أسناد كثير من الروايات») and then closes the entry with a verdict: the title IS
a named man («محمد بن مسلم هذا، هو محمد بن مسلم بن رياح»), is the man of the
neighbouring entry («متحد مع من بعده»), or is shared («مشترك»). This module
reads those verdicts. It is pure text -> identity; it knows nothing of chains.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field

from eshia_research.normalise import normalise_arabic_persian


def title_key(name: str) -> str:
    """Fold spellings that differ only by case or orthography, never by person."""
    name = re.sub(r"^(?:ابی|ابا) ", "ابو ", normalise_arabic_persian(name))
    name = name.replace(" ابن ", " بن ").replace("الرحمان", "الرحمن")
    return re.sub(r"اء(?= |$)", "ا", name)


@dataclass(frozen=True)
class Entry:
    person_id: int
    number: int
    title: str  # normalised
    text: str  # normalised
    is_proxy: bool


@dataclass
class TitleVerdicts:
    # title -> the one person al-Khoei says its isnad occurrences denote
    referent: dict[str, int] = field(default_factory=dict)
    # title -> the sentence that says so
    basis: dict[str, str] = field(default_factory=dict)
    # titles he explicitly declares shared
    shared: set[str] = field(default_factory=set)
    # person -> representative of his same-man cluster
    representative: dict[int, int] = field(default_factory=dict)
    # person -> (person, quote): the verdict that linked them
    links: list[tuple[int, int, str]] = field(default_factory=list)


_SHARED = re.compile(r"مشترک|مردد بین|التمییز")
_UNKNOWN = re.compile(r"غیر معلوم|مجهول")
# The same declaration made mid-entry: «ثم ان جعفرا هذا مشترک بين جماعة».
_SHARED_ANYWHERE = re.compile(r"هذا،? مشترک|مشترک بین جماعة")
# A negated, hedged or merely reported union is not a verdict.
_NOT_A_VERDICT = re.compile(
    r"غیر|مغایر|لا یمکن|لم یثبت|لم تثبت|لا شاهد|لا دلیل|یبعد|بعید|لا وجه|خلاف|یحتمل|احتمل|احتمال|قیل|توهم|لو "
)
_SAME = re.compile(
    r"(?:متحد مع|اتحاده مع|متحد و|(?:هذا|الروایات|انه|ان هذا)\s*،?\s*هو|^هو|"
    r"ترجمته بعنوان|یاتی بعنوان|تقدم بعنوان|روایات(?:ه)? بعنوان)\s*\(?"
    # «محمد بن مسلم الثقفي هذا، محمد بن مسلم بن رياح المتقدم»
    r"|هذا\s*،\s*(?=[^.]{4,60} (?:الاتی|المتقدم))"
)
# «يكنى به جماعة», «يطلق على ...»: declared shared in the opening line.
_SHARED_OPENING = re.compile(r"^(?:یکنی به|یطلق علی)")
_BIN = ("بن", "ابن")
_NEXT = re.compile(r"^(?:من|ما) (?:بعده|یاتی بعده)|^لاحقه")
_PREVIOUS = re.compile(r"^(?:من|ما) (?:قبله|تقدمه)|^سابقه")
_LEDGER_HERE = re.compile(r"وقع (?:بهذا العنوان|فی اسناد (?:کثیر|جملة|عدة) من الروایات)")
_LEDGER_SECTION = "طبقته فی الحدیث"
# «وقع بعنوان زرارة في أسناد ...», «وقع أحمد بن محمد بن عيسى بهذا العنوان في
# أسناد ...», «وفي كثير منها علي بن إبراهيم، عن أبيه».
_LEDGER_NAMED = re.compile(
    r"وقع (?!بهذا|فی )(?:بعنوان )?([^.]{3,60}?)،?(?: بهذا العنوان)? فی (?:اسناد|کثیر|جملة|عدة)"
    r"|و فی کثیر منها ([^،.]{3,60})،"
)
_REMARK = "اقول"
_SEE_UNDER = re.compile(r"(?:تقدمت|تاتی) ترجمته بعنوان")
_SEE_SPAN = 160
_VERDICT_SPAN = 260
_CLOSING_SPAN = 400


def read_title_verdicts(entries: Iterable[Entry]) -> TitleVerdicts:
    entries = sorted(entries, key=lambda e: e.number)
    by_number = {e.number: e for e in entries}
    by_title: dict[str, list[Entry]] = defaultdict(list)
    for entry in entries:
        by_title[title_key(entry.title)].append(entry)

    def named_target(segment: str, source: Entry) -> Entry | None:
        """Longest entry title that opens the segment; nearest homonym wins
        only when the text says which side it is on («الآتي»/«المتقدم»)."""
        words = title_key(segment.strip(" (،:«")).split()
        words = [w.strip("،.:؛()«»") for w in words[:12]]
        for end in range(len(words), 0, -1):
            found = [e for e in by_title.get(" ".join(words[:end]), []) if e is not source]
            if not found:
                continue
            if words[end : end + 1] and words[end] in _BIN:
                return None  # the cited man has a longer nasab than any title here
            tail = " ".join(words[end : end + 2])
            if "الاتی" in tail:
                found = [e for e in found if e.number > source.number][:1]
            elif "المتقدم" in tail:
                found = [e for e in found if e.number < source.number][-1:]
            if len(found) > 1:
                # «له روايات بعنوان ابن أبي عمير»: the entry that lists them.
                found = [e for e in found if _LEDGER_HERE.search(e.text)]
            return found[0] if len(found) == 1 else None
        return None

    out = TitleVerdicts()
    ledgers: dict[str, list[Entry]] = defaultdict(list)
    shared_entries: set[int] = set()

    def link(source: Entry, target: Entry | None, quote: str) -> None:
        if target is not None and target is not source:
            out.links.append((source.person_id, target.person_id, quote))

    for entry in entries:
        text = " ".join(entry.text.split())
        if _LEDGER_HERE.search(text):
            ledgers[title_key(entry.title)].append(entry)
        named = {(m[1] or m[2]).strip("،: ") for m in _LEDGER_NAMED.finditer(text)}
        if _LEDGER_SECTION in text and not _LEDGER_HERE.search(text):
            named.add(entry.title)
        for title in named:
            ledgers[title_key(title)].append(entry)

        # Header alias: «5554- سماعة: سماعة بن مهران.»
        body = text.split(":", 1)[1].strip() if ":" in text else ""
        header = body.split(".", 1)[0].strip()
        if header.startswith("هو "):
            link(entry, named_target(header[3:], entry), header)
        elif header != entry.title and len(header) < 70:
            aliases = [e for e in by_title.get(title_key(header), []) if e is not entry]
            # An alias names the man more fully; a full name glossed by a bare
            # title («محمد بن يحيى بن الحسن: أبو جعفر») identifies nobody.
            if len(aliases) == 1 and not aliases[0].is_proxy:
                link(entry, aliases[0], header)

        # The closing remark carries the verdict; earlier remarks discuss
        # individual variant isnads and must not be read as identities.
        at = text.rfind(_REMARK)
        if at >= 0 and len(text) - at <= _CLOSING_SPAN:
            closing = text[at + len(_REMARK) :].strip(" :،")
        else:
            # Without a remark, only «تقدمت ترجمته بعنوان X» closes an entry.
            see = _SEE_UNDER.search(text, max(0, len(text) - _SEE_SPAN))
            closing = text[see.start() :] if see else ""
        if (
            _SHARED.search(closing or text[-120:])
            or _SHARED_OPENING.search(body)
            or _SHARED_ANYWHERE.search(text)
        ):
            shared_entries.add(entry.person_id)
            out.shared.add(title_key(entry.title))
            continue
        if _UNKNOWN.search(closing):
            continue
        match = _SAME.search(closing)
        if not match or _NOT_A_VERDICT.search(closing[: match.end() + 60]):
            continue
        # «X هذا» must be the entry's own man, not someone met in a variant.
        segment = closing[match.end() :][:_VERDICT_SPAN]
        if _NEXT.match(segment):
            target = by_number.get(entry.number + 1)
        elif _PREVIOUS.match(segment):
            target = by_number.get(entry.number - 1)
        else:
            target = named_target(segment, entry)
        link(entry, target, closing[:_VERDICT_SPAN])

    quote_of = {a: quote for a, _b, quote in out.links}
    parent = {e.person_id: e.person_id for e in entries}

    def find(pid: int) -> int:
        while parent[pid] != pid:
            parent[pid] = parent[parent[pid]]
            pid = parent[pid]
        return pid

    for a, b, _quote in out.links:
        # A shared title is nobody in particular: merging through it would
        # fuse the very men it is shared between.
        if a not in shared_entries and b not in shared_entries:
            parent[find(a)] = find(b)

    clusters: dict[int, list[Entry]] = defaultdict(list)
    for entry in entries:
        clusters[find(entry.person_id)].append(entry)
    representative: dict[int, int | None] = {}
    for root, members in clusters.items():
        people = [e for e in members if not e.is_proxy]
        # The fullest biography is the man's main entry.
        representative[root] = (
            max(people, key=lambda e: (len(e.text), -e.number)).person_id if people else None
        )
        for entry in members:
            if representative[root] is not None:
                out.representative[entry.person_id] = representative[root]

    # An entry he both titles T and identifies answers for T without a ledger.
    for title, titled in by_title.items():
        if title not in ledgers and all(e.person_id in quote_of for e in titled):
            ledgers[title] = titled

    for title, catalogued in ledgers.items():
        if title in out.shared or any(e.person_id in shared_entries for e in catalogued):
            out.shared.add(title)
            continue
        roots = {find(e.person_id) for e in catalogued}
        if len(roots) == 1 and (person := representative[roots.pop()]) is not None:
            out.referent[title] = person
            main = max(catalogued, key=lambda e: len(e.text))
            out.basis[title] = f"Mu'jam #{main.number}: " + quote_of.get(
                main.person_id, "occurrences catalogued under this man's own entry"
            )
    return out
