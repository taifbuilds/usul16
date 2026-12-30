"""Canonical report & narrator/person public identity parser for Usul16 v6.

Unifies Stage-1 `hadiths` (`alkafi-4`, `faqih-1`, `tahdhib-143`, `istibsar-159`,
`bihar-11`, `alkafi-4961a`) and Stage-2 `staged_reports` (`staged-378248`, plus
legacy MCP aliases `staged:<book_id>:<id>`, `collection:<book_id>:<id>`, `S<id>`)
behind one deterministic parser, alongside `/narrators/{narrator_id}` and
`/narrators/p-{person_id}` profile routing.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal

ReportStore = Literal["hadith", "staged"]
ProfileKind = Literal["person", "narrator"]

_HADITH_PUBLIC_ID_RE = re.compile(r"^([a-z][a-z0-9_]*)-([0-9]+[a-z]?)$")
_STAGED_CANONICAL_RE = re.compile(r"^staged-([1-9][0-9]*)$", re.IGNORECASE)
_STAGED_SHORTHAND_RE = re.compile(r"^S([1-9][0-9]*)$")
_PERSON_PROFILE_RE = re.compile(r"^p-([1-9][0-9]*)$", re.IGNORECASE)
_NARRATOR_PROFILE_RE = re.compile(r"^([1-9][0-9]*)$")


@dataclass(frozen=True)
class ParsedReportUid:
    canonical_uid: str
    store: ReportStore
    record_id: int | None
    slug: str
    source_book_hint: str | None = None


def format_staged_uid(staged_report_id: int) -> str:
    rid = int(staged_report_id)
    if rid <= 0:
        raise ValueError(f"Invalid staged_report_id: {staged_report_id!r}")
    return f"staged-{rid}"


def parse_report_uid(raw_uid: str) -> ParsedReportUid:
    """Parse any supported report public ID or MCP alias into a canonical `ParsedReportUid`."""
    s = (raw_uid or "").strip()
    if not s:
        raise ValueError("Empty report UID")

    m_st = _STAGED_CANONICAL_RE.match(s)
    if m_st:
        rid = int(m_st.group(1))
        return ParsedReportUid(
            canonical_uid=f"staged-{rid}",
            store="staged",
            record_id=rid,
            slug="staged",
            source_book_hint=None,
        )

    m_sh = _STAGED_SHORTHAND_RE.match(s)
    if m_sh:
        rid = int(m_sh.group(1))
        return ParsedReportUid(
            canonical_uid=f"staged-{rid}",
            store="staged",
            record_id=rid,
            slug="staged",
            source_book_hint=None,
        )

    low = s.lower()
    if low.startswith("staged:") or low.startswith("collection:"):
        # Handle colons inside source_book_id such as `staged:ab:4860:12345`
        # or `staged:sayyari:qiraat:999` by splitting from the right once!
        prefix, _, tail = s.partition(":")
        if ":" in tail:
            book_part, _, id_part = tail.rpartition(":")
            book_hint = book_part.strip() or None
        else:
            book_hint = None
            id_part = tail.strip()
        if not id_part.isdigit() or int(id_part) <= 0:
            raise ValueError(f"Invalid staged report alias: {raw_uid!r}")
        rid = int(id_part)
        return ParsedReportUid(
            canonical_uid=f"staged-{rid}",
            store="staged",
            record_id=rid,
            slug=prefix.lower(),
            source_book_hint=book_hint,
        )

    m_h = _HADITH_PUBLIC_ID_RE.match(low)
    if m_h and m_h.group(1) != "staged":
        return ParsedReportUid(
            canonical_uid=low,
            store="hadith",
            record_id=None,
            slug=m_h.group(1),
            source_book_hint=None,
        )

    raise ValueError(f"Unrecognized report UID format: {raw_uid!r}")


def format_person_profile_id(person_id: int) -> str:
    pid = int(person_id)
    if pid <= 0:
        raise ValueError(f"Invalid person_id: {person_id!r}")
    return f"p-{pid}"


def parse_narrator_or_person_route(raw_route_id: str) -> tuple[ProfileKind, int]:
    """Parse `/narrators/{raw_route_id}` into `('person', person_id)` or `('narrator', narrator_id)`."""
    s = (raw_route_id or "").strip()
    m_p = _PERSON_PROFILE_RE.match(s)
    if m_p:
        return ("person", int(m_p.group(1)))
    m_n = _NARRATOR_PROFILE_RE.match(s)
    if m_n:
        return ("narrator", int(m_n.group(1)))
    raise ValueError(f"Invalid narrator/person profile identifier: {raw_route_id!r}")
