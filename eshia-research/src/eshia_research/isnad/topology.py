"""The one answer to «is this isnad formally connected?».

Every consumer (dossier, forensic sweep, witness ledger, variant
reconstruction) asks here, so a gap seen by one is seen by all.

Input is deliberately loose: a chain is anything with ``nodes``/``tokens`` and
``flags``; a node is a dict or object carrying a surface (``raw_token``,
``raw`` or ``surface_form``), ``node_type``, optionally its transmission
phrase and effective resolution status.

Formal connection says nothing about the reliability of anyone in the chain,
and a mursal premise is only ever reported, never used to change a state.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
import re
from typing import Any, Iterable

from eshia_research.isnad.tokenizer import IMAM, UNKNOWN, split_gap_marker
from eshia_research.normalise import normalise_arabic_persian, strip_diacritics

CONNECTED = "connected"
DISCONNECTED = "disconnected"
INDETERMINATE = "indeterminate"
NOT_APPLICABLE = "not_applicable"

_GAP_FLAGS = (
    "raf",
    "mursal_opening",
    "compressed_isnad",
    "disjunctive_gap_doubt",
    "no_parseable_chain",
    "matn_spill",
)
_EXPLICIT_MUNQATI_RAW_RE = re.compile(
    normalise_arabic_persian(r"\b(?:باسناد\s+منقطع|اسناد\s+منقطع|منقطعا)\b")
)


def _n(text: str) -> str:
    return normalise_arabic_persian(strip_diacritics(text))


def _norm(text: str | None) -> str:
    return " ".join(_n(text or "").split()).strip(" .،:")


_ANONYMOUS_RE = re.compile(
    _n(
        r"^(?:(?:رجل|امراة|غير واحد|بعض من|شيخ من)(?: .+)?"
        r"|بعض (?:اصحابنا|اصحابه|رجاله|اهلنا|اهله|ولده)(?: .+)?"
        r"|بعضهم|خاله|خالته|عمه|عمته)$"
    )
)
_GAP_PHRASE_RE = re.compile(
    r"(?:^| )(?:" + _n("رفعه|يرفعه|رفعوه|رفع الحديث|مرفوع|مرسل|مقطوع|بلغه")
    + r")" + _n("ا?") + r"(?= |$)"
)
# Companions of consensus whose mursal reports some jurists accept.
_ASHAB_AL_IJMA_MURSIL = frozenset(
    _n(name)
    for name in (
        "ابن أبي عمير",
        "محمد بن أبي عمير",
        "صفوان",
        "صفوان بن يحيى",
        "أحمد بن محمد بن أبي نصر",
        "أحمد بن محمد بن أبي نصر البزنطي",
        "البزنطي",
    )
)


@dataclass
class ChainGap:
    position: int | None  # node index; None when only a chain flag records it
    surface_form: str
    reason: str
    preceding_transmitter: str | None = None
    # Set only when the transmitter immediately before THIS gap is one of them.
    mursal_exception_narrator: str | None = None


@dataclass
class BranchAssessment:
    branch_index: int
    state: str
    gaps: list[ChainGap] = field(default_factory=list)
    reporter: str | None = None  # last non-Ma'sum reporter, anonymous or not
    authority: str | None = None  # terminal Ma'sum


@dataclass
class ChainTopologyAssessment:
    overall_state: str
    is_formally_connected: bool | None
    branch_assessments: list[BranchAssessment]

    @property
    def any_connected(self) -> bool:
        return any(b.state == CONNECTED for b in self.branch_assessments)

    @property
    def all_connected(self) -> bool:
        return bool(self.branch_assessments) and all(
            b.state == CONNECTED for b in self.branch_assessments
        )

    @property
    def state_counts(self) -> dict[str, int]:
        return dict(Counter(b.state for b in self.branch_assessments))

    @property
    def branch_endpoints(self) -> list[dict[str, Any]]:
        return [
            {
                "branch_index": b.branch_index,
                "state": b.state,
                "reporter": b.reporter,
                "authority": b.authority,
            }
            for b in self.branch_assessments
        ]


def _get(item: Any, *names: str) -> Any:
    for name in names:
        value = item.get(name) if isinstance(item, dict) else getattr(item, name, None)
        if value is not None:
            return value
    return None


def _flags(chain: Any) -> set[str]:
    flags = _get(chain, "flags") or ()
    if isinstance(flags, str):
        flags = flags.split(",")
    return {f.strip() for f in flags}


def _status(node: Any) -> str | None:
    effective = _get(node, "effective_resolution")
    return _get(effective if effective is not None else node, "status", "effective_status")


def _assess_branch(index: int, chain: Any) -> BranchAssessment:
    nodes = list(_get(chain, "nodes", "tokens") or ())
    flags = _flags(chain)
    if not nodes:
        return BranchAssessment(index, INDETERMINATE)

    branch = BranchAssessment(index, CONNECTED)
    previous: str | None = None  # surface of the transmitter just before
    previous_is_gap = False
    for position, node in enumerate(nodes):
        surface = _get(node, "raw_token", "raw", "surface_form") or ""
        norm = _norm(surface)
        node_type = _get(node, "node_type")
        name, marker = split_gap_marker(norm)
        phrase = _norm(_get(node, "transmission_phrase", "phrase"))

        def gap(reason: str, before: str | None) -> None:
            exception = before if _norm(before) in _ASHAB_AL_IJMA_MURSIL else None
            branch.gaps.append(ChainGap(position, surface, reason, before, exception))

        # The raising verb sits between the previous node and this one.
        if _GAP_PHRASE_RE.search(phrase) and not previous_is_gap:
            gap("raised_or_mursal_phrase", previous)

        is_gap = False
        if node_type != IMAM:
            if node_type == UNKNOWN or _ANONYMOUS_RE.match(name):
                gap("anonymous_person", previous)
                is_gap = True
            elif marker and not name:
                gap("omitted_or_anonymous_link", previous)
                is_gap = True
            elif marker:
                # Legacy row «X عمن»: the gap follows X, not X's predecessor.
                gap("embedded_gap_marker", name)
                is_gap = True
            elif _status(node) == "text_or_chain_issue":
                gap("text_or_chain_issue", previous)
                is_gap = True
        previous, previous_is_gap = surface, is_gap

        if node_type == IMAM or _get(node, "relation_kind") == "previous_hadith_imam":
            branch.authority = surface
        else:
            branch.reporter = surface

    raw_isnad_norm = _norm(_get(chain, "raw_isnad", "isnad_raw"))
    if raw_isnad_norm and _EXPLICIT_MUNQATI_RAW_RE.search(raw_isnad_norm):
        branch.gaps.append(ChainGap(None, "منقطع", "explicit_munqati_statement"))
    if branch.reporter is None:
        branch.gaps.append(
            ChainGap(0, branch.authority or "", "imam_only_suspended_citation")
        )
    elif branch.authority is None and len(nodes) < 2:
        branch.gaps.append(
            ChainGap(len(nodes) - 1, branch.reporter or "", "missing_terminal_authority")
        )

    if not branch.gaps:
        branch.gaps = [
            ChainGap(None, flag, f"flag:{flag}") for flag in _GAP_FLAGS if flag in flags
        ]
    if branch.gaps:
        branch.state = DISCONNECTED
    return branch


def assess_chain_topology(
    chains: Iterable[Any], *, is_retired_fragment: bool = False
) -> ChainTopologyAssessment:
    """Assess every printed branch and roll them up, never by empty iteration."""
    if is_retired_fragment:
        return ChainTopologyAssessment(
            NOT_APPLICABLE,
            None,
            [BranchAssessment(i, NOT_APPLICABLE) for i, _ in enumerate(chains)],
        )
    branches = [_assess_branch(i, chain) for i, chain in enumerate(chains)]
    states = {b.state for b in branches}
    if CONNECTED in states:
        return ChainTopologyAssessment(CONNECTED, True, branches)
    if states == {DISCONNECTED}:
        return ChainTopologyAssessment(DISCONNECTED, False, branches)
    return ChainTopologyAssessment(INDETERMINATE, None, branches)
