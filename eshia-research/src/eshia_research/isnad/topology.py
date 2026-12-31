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

from eshia_research.isnad.tokenizer import (
    COMPRESSED_ISNAD_CORE_PATTERN,
    IMAM,
    PRONOUN,
    UNKNOWN,
    pronoun_relation_kind,
    split_gap_marker,
)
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


_PUNCT_SEP_RE = re.compile(r"[()\[\]«»،,.:؛;\-–—/*\"'“”‘’]+")
_ARABIC_LETTER_RE = re.compile(r"[\u0621-\u064A\u0671-\u06D3]")


def _norm(text: str | None) -> str:
    return " ".join(_PUNCT_SEP_RE.sub(" ", _n(text or "")).split())


def _punct_norm(text: str | None) -> str:
    return " ".join(_PUNCT_SEP_RE.sub(" ", _n(text or "")).split())


_YUQALU_LAHU_NAMED_RE = re.compile(_n(r"\b(?:يقال\s+له|يقال\s+لها|اسمه|اسمها)\s+\S"))
_ANONYMOUS_RE = re.compile(
    "^(?!.*" + _n(r"\b(?:يقال\s+له|يقال\s+لها|اسمه|اسمها)\s+\S") + ")"
    + _n(
        r"(?:رجل(?!\s+صالح\b)(?: .+)?|رجلين(?: .+)?|رجلان(?: .+)?|رجال\s+شتى(?: .+)?"
        r"|شيخ(?:\s+(?!بن\b|ابن\b|الطائفة\b|الطایفة\b|السنة\b)\S+(?:\s+من\s+.+)?)?"
        r"|امراة(?:\s+(?:من|مؤمنة|صالحة|عنه|له)\b.*)?|امراتين(?: .+)?"
        r"|(?:غير\s*واحد|غيرو\s+احد|بعض من|فلان)(?: .+)?"
        r"|بعض(?:\s+(?!الائمة\b|الصادقين\b)\S+(?: .+)?)?"
        r"|ثقة(?:\s+(?!الاسلام\b).*)?|الثقة(?:\s+من\b.*)?"
        r"|مولى\s+ل\S+(?: .+)?|(?:اخ|صاحب|مولى|صديق)\s+له(?: .+)?"
        r"|(?:رجاله|رجالهم|رجالهما|مشايخه|مشيخته|شيوخه|اصحابه)(?: .+)?"
        r"|بعضهم|غيره|خاله|خالته|عمه|عمته)$"
    )
)
_DISJUNCTIVE_ANON_RE = re.compile(
    _n(r"(?:^|\s)او\s+(?:غيره|بعض\s+(?!الائمة\b|الصادقين\b)\S+|رجل)(?=\s|$)")
)
_BACKREF_PRONOUN_RE = re.compile(
    _n(
        r"^(?:و?\s*(?:عنه|عنها|عنهما|عنهم)(?:[\s؛،.:]+.+|[؛،.:]*)"
        rf"|(?:و?\s*(?:منه\s+|عنه\s+|ايضا\s+)?)?{COMPRESSED_ISNAD_CORE_PATTERN}(?=\s|[،.:؛]|$).*"
        r"|و?\s*(?:ال)?(?:اسناد|اسانيد|سند))$"
    )
)
_EMBEDDED_COMPRESSED_ISNAD_RE = re.compile(
    _n(
        rf"(?:(?:^|[\s،.:؛()\[\]«»\-–—/])و?{COMPRESSED_ISNAD_CORE_PATTERN}(?=$|[\s،.:؛()\[\]«»\-–—/])"
        r"|(?:لم\s+يحفظ|لم\s+يحضرني)(?:\s+\S+){0,3}\s+(?:ال)?اسناد(?:ه)?"
        r"|بما\s+سياتي\s+من\s+اسناده"
        r"|(?:^|[\s،.:؛()\[\]«»\-–—/])من\s+المراسيل(?=$|[\s،.:؛()\[\]«»\-–—/]))"
    )
)
_IMAM_EMBEDDED_ANON_RE = re.compile(
    "^(?!.*" + _n(r"\b(?:يقال\s+له|يقال\s+لها|اسمه|اسمها)\s+\S") + ")"
    + _n(
        r"(?:رجل(?!\s+صالح\b)(?:\s+.+)?|رجلين(?:\s+.+)?|رجلان(?:\s+.+)?"
        r"|(?:امراة|شيخ)\s+(?:من|عن|سال|سالت|روى|روت|كان|كانت)\b.*"
        r"|مولى\s+ل\S+.*"
        r"|(?:من|ممن)\s+(?:سمع|راى|حضر|شهد)\b.*"
        r"|بعض\s+(?!الائمة\b|الصادقين\b)\S+.*"
        r"|الثقة(?:\s+من\b.*)?|ثقة(?!\s+الاسلام\b).*"
        r"|(?:غير\s*واحد|غيرو\s+احد)\b.*)$"
    )
)
_RAW_UNNAMED_NARRATOR_RE = re.compile(_n(r"(?:^|\s)لم\s+يحفظ\s+اسمه(?=\s|$)"))
_RAW_OMITTED_LINK_RE = re.compile(
    _n(
        r"(?:^|[\s،.:؛()\[\]«»\-–—/])"
        r"(?:في\s+(?:اسناد|سند)|و?(?:باسناده?|باسانيده?|بسنده?))\s+له"
        r"(?=$|[\s،.:؛()\[\]«»\-–—/])"
    )
)
_NODE_GAP_CLAUSE_RE = re.compile(
    _n(
        r"(?:^|\s)(?:"
        r"(?:يرفع(?:ان|ون)?|رفع(?:ا|وا)?|يسند(?:ان|ون)?)\s+(?:(?:ال)?(?:حديث|خبر|اسناد|سند)|ذلك|الي)"
        r"|(?:في\s+(?:اسناد|سند)|و?(?:باسناده?|باسانيده?|بسنده?))\s+له"
        r"|(?:حذف|محذوف)\s+(?:ال)?(?:اسناد|سند)"
        r"|(?:في|من)\s+المراسيل"
        r"|(?:من|ممن)\s+(?:اثق\s+به|يوثق\s+به|يثق\s+به|لا\s+اتهم|سمع|سمعه|راى|حضر|شهد)"
        r"|(?<!نبي\s)(?<!رسول\s)مرسلا?"
        r"|مرفوعا?|رفعاه|يرفعانه|يرفعونه|رفعوه|يرفعه|رفعه(?!\s+الله\b)|مقطوعا?|معلقا|بلاغا|معنعنا"
        r")(?=\s|$)"
    )
)
_RAW_PREMATN_CUT_RE = re.compile(
    _n(
        r"\s(?:في\s+قوله|انه\s+دخل|فقال|سمعت\s+\S+\s+يقول"
        r"|(?:قال|قالت|قالا)(?!\s*(?:حدثن|اخبرن|روى|روي|رايت\s+في\s+بعض)))\b"
    )
)
_QURB_AL_ISNAD_HEADER_RE = re.compile(_n(r"(?:^|\s)قرب\s+الاسناد(?=\s|:|$)"))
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
    effective = _get(node, "effective_resolution", "person_resolution")
    return (
        _get(
            effective if effective is not None else node,
            "status",
            "effective_status",
            "resolution_status",
            "review_status",
        )
        or _get(node, "status", "effective_status", "resolution_status", "review_status")
    )


def _has_backref_referent(node: Any) -> bool:
    if _get(node, "has_context_antecedent"):
        return True
    effective = _get(node, "effective_resolution", "person_resolution")
    if effective is not None:
        if _get(effective, "confident") and (
            _get(effective, "person") is not None or _get(effective, "person_id") is not None
        ):
            return True
        if _get(effective, "status") == "resolved" and _get(effective, "resolved_person") is not None:
            return True
    if _status(node) == "resolved" and (
        _get(node, "resolved_person", "resolved_person_id") is not None
        or effective is not None
    ):
        return True
    ranked = _get(node, "ranked_resolutions") or ()
    return any(
        (_get(r, "person") is not None or _get(r, "person_id") is not None)
        for r in ranked
    )


def _assess_branch(index: int, chain: Any) -> BranchAssessment:
    raw_nodes = list(_get(chain, "nodes", "tokens") or ())
    nodes = [
        nd
        for nd in raw_nodes
        if _ARABIC_LETTER_RE.search(_norm(_get(nd, "raw_token", "raw", "surface_form") or ""))
    ]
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
        # Embedded compressed/backreference isnad clauses (even inside IMAM-typed nodes or resolved
        # compound tokens like «الصدوق بإسناده» / «محمد بن جعفر الرزاز بالإسناد المتقدم ...») break
        # formal literal connectivity whenever no context antecedent resolves the omitted chain.
        is_standalone_pronoun = pronoun_relation_kind(norm) is not None
        if (
            (
                _EMBEDDED_COMPRESSED_ISNAD_RE.search(norm) is not None
                or (position == 0 and _EMBEDDED_COMPRESSED_ISNAD_RE.search(phrase) is not None)
                or (node_type == IMAM and not is_standalone_pronoun and _BACKREF_PRONOUN_RE.match(norm) is not None)
            )
            and not _get(node, "has_context_antecedent")
            and (
                not is_standalone_pronoun
                or node_type == IMAM
                or (_status(node) is not None and not _has_backref_referent(node))
            )
        ):
            gap("unresolved_pronoun_reference", previous)
            is_gap = True

        if node_type == IMAM and not is_gap and (
            _IMAM_EMBEDDED_ANON_RE.match(norm)
            or _DISJUNCTIVE_ANON_RE.search(norm)
            or _NODE_GAP_CLAUSE_RE.search(norm)
        ):
            gap("anonymous_person", previous)
            is_gap = True

        if node_type != IMAM and not is_gap:
            is_named_yuqalu = bool(_YUQALU_LAHU_NAMED_RE.search(norm))
            if (node_type == UNKNOWN and not is_named_yuqalu) or _ANONYMOUS_RE.match(name) or _DISJUNCTIVE_ANON_RE.search(norm):
                gap("anonymous_person", previous)
                is_gap = True
            elif marker and not name:
                gap("omitted_or_anonymous_link", previous)
                is_gap = True
            elif marker:
                # Legacy row «X عمن»: the gap follows X, not X's predecessor.
                gap("embedded_gap_marker", name)
                is_gap = True
            elif _NODE_GAP_CLAUSE_RE.search(norm):
                gap("omitted_or_anonymous_link", previous)
                is_gap = True
            elif _status(node) == "text_or_chain_issue":
                gap("text_or_chain_issue", previous)
                is_gap = True
            elif (
                (
                    (
                        position == 0
                        and (node_type == PRONOUN or pronoun_relation_kind(norm) is not None)
                    )
                    or (
                        node_type == PRONOUN
                        and _get(node, "relation_kind") in ("anaphora", "previous_hadith_narrator", "same_isnad")
                    )
                    or _BACKREF_PRONOUN_RE.match(norm) is not None
                    or _EMBEDDED_COMPRESSED_ISNAD_RE.search(norm) is not None
                )
                and _status(node) is not None
                and not _has_backref_referent(node)
            ):
                gap("unresolved_pronoun_reference", previous)
                is_gap = True
        previous, previous_is_gap = surface, is_gap

        if node_type == IMAM or _get(node, "relation_kind") == "previous_hadith_imam":
            branch.authority = surface
        else:
            branch.reporter = surface

    raw_isnad_raw = _get(chain, "raw_isnad", "isnad_raw")
    raw_isnad_norm = _norm(raw_isnad_raw)
    raw_isnad_punct = _punct_norm(raw_isnad_raw)
    if raw_isnad_punct and _EXPLICIT_MUNQATI_RAW_RE.search(raw_isnad_punct):
        branch.gaps.append(ChainGap(None, "منقطع", "explicit_munqati_statement"))
    is_single_route_raw = "expanded" not in flags and (
        "multi_route" not in flags
        or "suspicious_token" in flags
        or branch.authority is None
    )
    if (
        raw_isnad_punct
        and is_single_route_raw
        and _RAW_UNNAMED_NARRATOR_RE.search(raw_isnad_punct)
        and not any(g.reason == "anonymous_person" for g in branch.gaps)
    ):
        branch.gaps.append(ChainGap(None, "لم يحفظ اسمه", "anonymous_person", branch.reporter))
    if (
        raw_isnad_punct
        and is_single_route_raw
        and _RAW_OMITTED_LINK_RE.search(raw_isnad_punct)
        and not any(g.reason in ("omitted_or_anonymous_link", "embedded_gap_marker") for g in branch.gaps)
    ):
        exc = branch.reporter if _norm(branch.reporter) in _ASHAB_AL_IJMA_MURSIL else None
        branch.gaps.append(ChainGap(None, "بإسناد له", "omitted_or_anonymous_link", branch.reporter, exc))
    if not branch.gaps and raw_isnad_punct and is_single_route_raw:
        cleaned_raw = _QURB_AL_ISNAD_HEADER_RE.sub(" ", raw_isnad_punct)
        has_resolved_backref = any(
            _get(nd, "has_context_antecedent")
            or (
                pronoun_relation_kind(_norm(_get(nd, "raw_token", "raw", "surface_form") or ""))
                in ("same_isnad", "anaphora")
                and _has_backref_referent(nd)
            )
            for nd in nodes
        )
        if not has_resolved_backref and _EMBEDDED_COMPRESSED_ISNAD_RE.search(cleaned_raw):
            branch.gaps.append(ChainGap(None, "بإسناده", "unresolved_pronoun_reference"))
        else:
            cut_m = _RAW_PREMATN_CUT_RE.search(cleaned_raw)
            prematn_raw = cleaned_raw[: cut_m.start()] if cut_m else cleaned_raw
            if g_hit := _NODE_GAP_CLAUSE_RE.search(prematn_raw):
                exc = branch.reporter if _norm(branch.reporter) in _ASHAB_AL_IJMA_MURSIL else None
                branch.gaps.append(
                    ChainGap(None, g_hit.group(0).strip(), "omitted_or_anonymous_link", branch.reporter, exc)
                )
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
