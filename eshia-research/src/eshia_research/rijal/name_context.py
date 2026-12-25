"""Read a shared name by the company it keeps.

«حماد» between Ibn Abi Umayr and al-Halabi is Hammad b. Uthman, because where
that same pair surrounds a Hammad whose name is written out, he is Ibn Uthman.
This pass counts written-out names between the same neighbours and applies the
answer to the bare name.

Only literally written names are counted, never earlier inferences, and a text
repeated across books counts once. Each title must first earn its place: its
endings are hidden and predicted from the *other* compilers' books, and a title
that misses MIN_PRECISION is left ambiguous.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from eshia_research.corpus import CANONICAL_FOUR_BOOK_SOURCE_IDS
from eshia_research.models import Book, Chain, ChainNode, Hadith, MentionResolution
from eshia_research.rijal.person_resolver import (
    PERSON_RESOLVER_VERSION,
    REJECTED_HADITH_STATUS,
    build_person_lookup,
)
from eshia_research.rijal.title_verdicts import title_key

METHOD = "written_name_context"
MIN_SUPPORT = 5
MIN_PRECISION = 0.95
MIN_HIDDEN_TESTS = 20
SHARES = (0.9, 0.97)  # loosest share of the vote that passes the hidden test
# The two al-Tusi books repeat each other, so they are one witness.
_COMPILER = {"11005": "kulayni", "11021": "saduq", "10083": "tusi", "11002": "tusi"}
_LITERAL = ("surface_", "mujam_title_verdict")
_NOBODY = {"غیره", "رجل", "الشیخ"}

Reading = int | str  # a person, or the written name of someone unidentified


@dataclass(frozen=True)
class Mention:
    node_id: int
    compiler: str
    text: str
    title: str
    person: int | None
    left: Reading | None
    right: Reading | None
    clean: bool

    @property
    def reading(self) -> Reading:
        return self.person if self.person is not None else self.title


@dataclass(frozen=True)
class Vote:
    reading: Reading
    support: int
    total: int
    where: str
    split: bool

    def passes(self, share: float) -> bool:
        return not self.split and self.support >= MIN_SUPPORT and self.support >= share * self.total


@dataclass
class ContextStats:
    ambiguous: int = 0
    resolved: int = 0
    hidden_tests: int = 0
    hidden_correct: int = 0
    # title -> (share, correct, tested, resolved)
    titles: dict[str, list] = field(default_factory=dict)


def _contexts(m: Mention) -> Iterator[tuple]:
    if m.left is not None and m.right is not None:
        yield ("pair", m.left, m.right)
    if m.left is not None:
        yield ("student", m.left)
    if m.right is not None:
        yield ("teacher", m.right)


class NameContext:
    def __init__(self, mentions: Iterable[Mention], titles_of: dict[Reading, set[str]]):
        self.seen: dict = defaultdict(lambda: defaultdict(set))
        for m in mentions:
            if not m.clean:
                continue
            for title in titles_of.get(m.reading, ()):
                for context in _contexts(m):
                    self.seen[title, context][m.reading].add(m.text)

    def vote(self, title: str, m: Mention) -> Vote | None:
        votes = []
        for context in _contexts(m):
            counts = Counter(
                {
                    reading: len(texts) - (m.text in texts)
                    for reading, texts in self.seen.get((title, context), {}).items()
                }
            )
            counts = +counts
            if counts:
                reading, support = counts.most_common(1)[0]
                if support >= 2:
                    votes.append((context[0], reading, support, counts.total()))
        if not votes:
            return None
        best = max(
            [v for v in votes if v[0] == "pair"] or votes, key=lambda v: v[2] / (v[3] + 2)
        )
        split = any(v[1] != best[1] for v in votes)
        return Vote(best[1], best[2], best[3], best[0], split)


def titles_by_reading(
    mentions: list[Mention], forms: dict[str, set[int]], minimum: int = 8
) -> dict[Reading, set[str]]:
    """Which ambiguous titles could each reading have been shortened to?"""
    counts = Counter(m.title for m in mentions if m.person is None)
    ambiguous = {t for t, n in counts.items() if n >= minimum}
    out: dict[Reading, set[str]] = defaultdict(set)
    for title in ambiguous:
        for person in forms.get(title, ()):
            out[person].add(title)
    # Every fuller written name is a rival reading of its own opening words,
    # identified or not. Counting only identified namesakes would hand them
    # all the cases.
    for reading, written in {(m.reading, m.title) for m in mentions}:
        words = written.split()
        for end in range(1, len(words)):
            title = " ".join(words[:end])
            if title in ambiguous and (words[end] == "بن" or words[end].startswith("ال")):
                out[reading].add(title)
    return out


def hidden_name_test(
    mentions: list[Mention], titles_of: dict[Reading, set[str]]
) -> dict[str, dict[float, list[int]]]:
    """title -> share -> [correct, tested], each compiler read by the others."""
    results: dict = defaultdict(lambda: {share: [0, 0] for share in SHARES})
    for compiler in sorted({m.compiler for m in mentions}):
        hidden = [
            m for m in mentions if m.compiler == compiler and m.clean and m.reading in titles_of
        ]
        texts = {m.text for m in hidden}
        others = NameContext(
            (m for m in mentions if m.compiler != compiler and m.text not in texts), titles_of
        )
        done = set()
        for m in hidden:
            for title in titles_of[m.reading]:
                case = (m.text, title, m.reading, m.left, m.right)
                if title == m.title or case in done:
                    continue
                done.add(case)
                vote = others.vote(title, m)
                for share in SHARES:
                    if vote and vote.passes(share):
                        results[title][share][0] += vote.reading == m.reading
                        results[title][share][1] += 1
    return results


def _load_mentions(db: Session, source_book_ids) -> list[Mention]:
    rows = db.execute(
        select(
            Book.source_book_id,
            Hadith.public_id,
            Hadith.matn_normalised,
            Chain.id,
            Chain.flags,
            ChainNode.id,
            ChainNode.position,
            ChainNode.node_type,
            ChainNode.token_normalised,
            MentionResolution.status,
            MentionResolution.method,
            MentionResolution.person_id,
        )
        .join(Hadith, Hadith.book_id == Book.id)
        .join(Chain, Chain.hadith_id == Hadith.id)
        .join(ChainNode, ChainNode.chain_id == Chain.id)
        .join(
            MentionResolution,
            (MentionResolution.chain_node_id == ChainNode.id)
            & (MentionResolution.rank == 1)
            & (MentionResolution.resolver_version == PERSON_RESOLVER_VERSION),
        )
        .where(
            Book.source_book_id.in_(source_book_ids),
            Hadith.review_status != REJECTED_HADITH_STATUS,
        )
        .order_by(Chain.id, ChainNode.position)
    )
    chains: dict[int, list] = defaultdict(list)
    for row in rows:
        chains[row[3]].append(row)

    mentions = []
    for nodes in chains.values():
        source, public_id, matn, _, flags = nodes[0][:5]
        compiler = _COMPILER.get(source, source)
        text = re.sub(r"[\W_]+", "", matn or "")[:80] or public_id
        people = [
            r[11] if r[9] == "resolved" and (r[10] or "").startswith(_LITERAL) else None
            for r in nodes
        ]

        def neighbour(i: int, j: int) -> Reading | None:
            if not 0 <= j < len(nodes) or abs(nodes[j][6] - nodes[i][6]) != 1:
                return None
            kind, token = nodes[j][7], nodes[j][8]
            if kind == "named_narrator" and token not in _NOBODY:
                return people[j] if people[j] is not None else title_key(token)
            return None

        for i, r in enumerate(nodes):
            if r[7] == "named_narrator":
                mentions.append(
                    Mention(
                        r[5], compiler, text, title_key(r[8]), people[i],
                        neighbour(i, i - 1), neighbour(i, i + 1),
                        clean=(flags or "") in ("", "no_imam_terminal"),
                    )
                )
    return mentions


def refine_with_name_context(
    db: Session, *, source_book_ids=None, commit: bool = True
) -> ContextStats:
    """Resolve ambiguous names whose neighbours settle them. Run directly after
    ``resolve-persons``, before the generation and collective passes."""
    selected = tuple(source_book_ids or CANONICAL_FOUR_BOOK_SOURCE_IDS)
    lookup = build_person_lookup(db)
    forms: dict[str, set[int]] = defaultdict(set)
    for form, entries in lookup.form_index.items():
        for person_id, _derivation, _count in entries:
            if lookup.person_kind.get(person_id) not in ("bare_form_proxy", "masum"):
                forms[title_key(form)].add(
                    lookup.verdicts.representative.get(person_id, person_id)
                )

    mentions = _load_mentions(db, CANONICAL_FOUR_BOOK_SOURCE_IDS)
    titles_of = titles_by_reading(mentions, forms)
    passed: dict[str, float] = {}
    stats = ContextStats()
    for title, by_share in hidden_name_test(mentions, titles_of).items():
        for share in SHARES:
            correct, tested = by_share[share]
            if tested >= MIN_HIDDEN_TESTS and correct >= MIN_PRECISION * tested:
                passed[title] = share
                stats.titles[title] = [share, correct, tested, 0]
                stats.hidden_correct += correct
                stats.hidden_tests += tested
                break

    context = NameContext(mentions, titles_of)
    in_scope = set(
        db.scalars(
            select(ChainNode.id)
            .join(Chain, Chain.id == ChainNode.chain_id)
            .join(Hadith, Hadith.id == Chain.hadith_id)
            .join(Book, Book.id == Hadith.book_id)
            .where(Book.source_book_id.in_(selected))
        )
    )
    for m in mentions:
        if m.person is not None or m.node_id not in in_scope:
            continue
        stats.ambiguous += 1
        if m.title not in passed or not m.clean:
            continue
        vote = context.vote(m.title, m)
        if not vote or not vote.passes(passed[m.title]) or not isinstance(vote.reading, int):
            continue
        share, correct, tested, _ = stats.titles[m.title]
        stats.titles[m.title][3] += 1
        stats.resolved += 1
        rows = db.scalars(
            select(MentionResolution)
            .where(
                MentionResolution.chain_node_id == m.node_id,
                MentionResolution.resolver_version == PERSON_RESOLVER_VERSION,
            )
            .order_by(MentionResolution.rank)
        ).all()
        alternatives = [r.person_id for r in rows if r.person_id not in (None, vote.reading)]
        db.execute(
            delete(MentionResolution)
            .where(MentionResolution.id.in_([r.id for r in rows]))
            .execution_options(synchronize_session=False)
        )
        db.add(
            MentionResolution(
                chain_node_id=m.node_id,
                person_id=vote.reading,
                rank=1,
                status="resolved",
                method=METHOD,
                evidence_summary=(
                    f"«{m.title}» is {lookup.person_name_ar.get(vote.reading)}: with the same "
                    f"{'neighbours' if vote.where == 'pair' else vote.where} the name is written "
                    f"out {vote.total} times, {vote.support} of them as him. Hidden-name test "
                    f"for this title: {correct}/{tested}."
                ),
                evidence_json={
                    "title": m.title, "context": vote.where, "support": vote.support,
                    "total": vote.total, "min_share": share,
                    "hidden_correct": correct, "hidden_tests": tested,
                    "alternatives": alternatives,
                },
                resolver_version=PERSON_RESOLVER_VERSION,
            )
        )
    if commit:
        db.commit()
    else:
        db.flush()
    return stats
