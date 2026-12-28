"""Parser for al-Khu'i's Mu'jam Rijal al-Hadith pages.

The important constraint is that a printed ``123- name:`` pattern is not
always a narrator entry. Mu'jam sometimes contains numbered lists inside a
long entry, and an eShia page can begin in the middle of that list. The parser
therefore follows the main entry-number sequence and ignores local numbered
lists that reset to small numbers.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from difflib import SequenceMatcher
import re

from eshia_research.normalise import normalise_arabic_persian

MUJAM_SOURCE_BOOK_ID = "14036"
MUJAM_ENTRY_START = (1, 107)
MUJAM_ENTRY_KIND = "mujam_numbered_entry"
MUJAM_PARSER_VERSION = "mujam_v3"
MAX_MAIN_ENTRY_NUMBER = 15800
MAX_ENTRY_NUMBER_GAP = 25


@dataclass(frozen=True)
class MujamPage:
    id: int
    volume_number: int
    page_number: int
    text_raw: str
    source_url: str | None = None


@dataclass(frozen=True)
class HeaderCandidate:
    entry_number: int
    title_raw: str
    page_id: int
    volume_number: int
    page_number: int
    source_url: str | None
    global_start: int
    match_end: int


@dataclass(frozen=True)
class ParsedStatement:
    source_name: str
    statement_type: str
    quote_raw: str
    evidence_text_raw: str | None = None
    metadata: dict | None = None
    confidence: int = 75


@dataclass(frozen=True)
class ParsedOccurrence:
    direction: str
    related_name_raw: str
    source_ref_raw: str | None
    evidence_text_raw: str
    metadata: dict | None = None
    confidence: int = 70


@dataclass(frozen=True)
class ParsedAlias:
    alias_raw: str
    alias_type: str
    source_note: str | None = None
    confidence: int = 80


@dataclass
class ParsedMujamEntry:
    entry_number: int
    title_raw: str
    canonical_name_raw: str
    page_start_id: int
    page_end_id: int
    volume_start: int
    page_start: int
    volume_end: int
    page_end: int
    source_url: str | None
    text_raw: str
    flags: set[str] = field(default_factory=set)
    aliases: list[ParsedAlias] = field(default_factory=list)
    statements: list[ParsedStatement] = field(default_factory=list)
    occurrences: list[ParsedOccurrence] = field(default_factory=list)

    @property
    def review_status(self) -> str:
        review_flags = {"short_entry", "title_unclosed_bracket"}
        return "needs_review" if self.flags & review_flags else "pending"


@dataclass(frozen=True)
class ParseStats:
    headers_seen: int
    headers_accepted: int
    headers_ignored: int
    sequence_gaps: int
    last_entry_number: int | None


_HEADER_RE = re.compile(r"(?m)^([0-9]{1,5})-\s+([^\n:]{1,180}):")
# A header the digitised text damaged: no dash, no colon, glued to the previous
# sentence, or broken by an honorific. Trusted only for a number the main
# sequence skips (see `recover_skipped_headers`).
_DAMAGED_HEADER = (
    r"(?:(?m:^)|(?<=[.»،] )){number}(?:-[ \t]*|[ \t]+)(?P<title>[^\n:0-9]{{2,180}})"
    r"(?:\n\([عص]+\))?\s*:?"
)
_OCCURRENCE_APPENDIX_RE = re.compile(r"(?m)^\s*تفصيل طبقات الرواة(?:\s|$)")
_WS_RE = re.compile(r"\s+")
_BRACKET_ALIAS_RE = re.compile(r"\[([^\[\]]{2,120})\]")
_SOURCE_REF_RE = re.compile(
    r"(?:الكافي|الفقيه|التهذيب|الإستبصار|الاستبصار):\s*[^.]{1,320}(?:\.|$)"
)
_IMAM_MARKER_RE = re.compile(r"\(\s*ع\s*\)")

_SOURCE_LABELS = {
    "الشيخ الحر": "hurr_al_amili",
    "ابن الغضائري": "ibn_al_ghadairi",
    "ابن داود": "ibn_dawud",
    "العلامة": "allama_hilli",
    "النجاشي": "najashi",
    "الشيخ": "tusi",
    "الكشي": "kashshi",
    "البرقي": "barqi",
    "الصدوق": "saduq",
}
_SOURCE_ALT = "|".join(re.escape(label) for label in sorted(_SOURCE_LABELS, key=len, reverse=True))
_QUOTED_STATEMENT_RE = re.compile(
    rf"(?P<verb>قال|ذكر|عده|روى)\s+(?P<label>{_SOURCE_ALT})"
    rf"(?P<prefix>(?:(?!(?:و\s*)?(?:قال|ذكر|عده|روى)\s+(?:{_SOURCE_ALT})\b)[^«»]){{0,180}}?)"
    r"[:،]?\s*«(?P<quote>[^»]{2,5000})»"
)
_COUNTED_COMPANION_RE = re.compile(
    r"(?P<verb>عده|ذكره)\s+(?P<label>البرقي|الشيخ)"
    r"(?P<body>[^.«»\n]{2,200}?من\s+أصحاب\s+[^.«»\n]{2,150})"
)
_REPORT_NUM_IN_PREFIX_RE = re.compile(r"\(\s*([0-9٠-٩]+)\s*\)")
_AQUL_RE = re.compile(r"أقول:\s*(?P<comment>.{20,1400}?)(?=(?:\n[0-9]{1,5}-\s)|$)", re.S)
_TABAQAH_RE = re.compile(
    r"(?P<quote>من أصحاب\s+(?P<imam>[^،.]{2,80})(?:\s*\(\s*ع\s*\))?[^.]{0,120}رجال الشيخ\s*\((?P<number>[0-9]+)\))"
)
_FROM_RE = re.compile(
    r"روى\s+عن\s+(?P<name>.{2,140}?)(?=،\s*و|\.|،\s*(?:الكافي|الفقيه|التهذيب|الإستبصار|الاستبصار):)",
    re.S,
)
_BY_RE = re.compile(
    r"روى\s+عنه\s+(?P<name>.{2,140}?)(?=،\s*و|\.|،\s*(?:الكافي|الفقيه|التهذيب|الإستبصار|الاستبصار):)",
    re.S,
)
_BY_COMPLEX_RE = re.compile(r"روى\s+(?P<name>.{2,140}?)\s+عنه(?=،\s*و|\.|،)", re.S)


_TWO_WORD_NAME_HEADS = {"عبد", "عبيد", "أبو", "أبي", "أبا"}


def _alike(left: str, right: str) -> float:
    return SequenceMatcher(None, left, right).ratio()


def compact_text(text: str) -> str:
    return _WS_RE.sub(" ", text).strip()


def canonical_name_from_title(title_raw: str) -> str:
    """The headword without its bracketed variant reading.

    eShia drops the closing bracket, so «أحمد [محمد بن إسحاق» is printed
    «أحمد [محمد] بن إسحاق»: the variant is one name and the rest is the man's
    own. After a dangling «بن» the bracketed name is the only reading there is.
    """
    base, bracket, tail = title_raw.replace("]", " ").partition("[")
    base = compact_text(base.rstrip(": "))
    words = tail.partition("[")[0].split()
    if not bracket or not words:
        return base
    if base.endswith(" بن"):
        return " ".join([base, *words])
    own = base.split()
    size = 2 if words[0] in _TWO_WORD_NAME_HEADS and own[-1:] != ["عبد"] else 1
    variant, kept = " ".join(words[:size]), words[size:]
    if len(own) > size and _alike(variant, own[0]) > _alike(variant, " ".join(own[-size:])):
        return base  # the bracket repeats the whole name, not its last part
    if not kept or not re.match(r"(?:بن|ابن|مولى|أخو)$|ال", kept[0]):
        return base
    return compact_text(" ".join([base, *kept]))


def aliases_from_title(title_raw: str, canonical_name: str) -> list[ParsedAlias]:
    aliases: list[ParsedAlias] = []
    seen = {normalise_arabic_persian(canonical_name)}
    title_norm = normalise_arabic_persian(compact_text(title_raw))
    if title_norm and title_norm not in seen:
        aliases.append(
            ParsedAlias(
                alias_raw=compact_text(title_raw),
                alias_type="entry_title",
                source_note="Mu'jam entry title",
                confidence=90,
            )
        )
        seen.add(title_norm)
    for match in _BRACKET_ALIAS_RE.finditer(title_raw):
        alias = compact_text(match.group(1))
        alias_norm = normalise_arabic_persian(alias)
        if alias_norm and alias_norm not in seen:
            aliases.append(
                ParsedAlias(
                    alias_raw=alias,
                    alias_type="bracket_variant",
                    source_note="Bracketed Mu'jam title variant",
                    confidence=70,
                )
            )
            seen.add(alias_norm)
    return aliases


def iter_header_candidates(
    pages: list[MujamPage],
    header_re: re.Pattern[str] = _HEADER_RE,
    entry_start: tuple[int, int] = MUJAM_ENTRY_START,
) -> list[HeaderCandidate]:
    candidates: list[HeaderCandidate] = []
    offset = 0
    for page in sorted(pages, key=lambda p: (p.volume_number, p.page_number)):
        page_text = page.text_raw or ""
        if (page.volume_number, page.page_number) < entry_start:
            offset += len(page_text) + 2
            continue
        for match in header_re.finditer(page_text):
            candidates.append(
                HeaderCandidate(
                    entry_number=int(match.group(1)),
                    title_raw=compact_text(match.group(2)),
                    page_id=page.id,
                    volume_number=page.volume_number,
                    page_number=page.page_number,
                    source_url=page.source_url,
                    global_start=offset + match.start(),
                    match_end=offset + match.end(),
                )
            )
        offset += len(page_text) + 2
    return candidates


def select_main_headers(
    candidates: list[HeaderCandidate], max_number: int = MAX_MAIN_ENTRY_NUMBER
) -> tuple[list[HeaderCandidate], ParseStats]:
    accepted: list[HeaderCandidate] = []
    previous = 0
    sequence_gaps = 0
    for candidate in candidates:
        number = candidate.entry_number
        if previous == 0:
            if number == 1:
                accepted.append(candidate)
                previous = number
            continue
        if number <= previous:
            continue
        if number > max_number:
            continue
        if number - previous > MAX_ENTRY_NUMBER_GAP:
            continue
        if number != previous + 1:
            sequence_gaps += 1
        accepted.append(candidate)
        previous = number

    return accepted, ParseStats(
        headers_seen=len(candidates),
        headers_accepted=len(accepted),
        headers_ignored=len(candidates) - len(accepted),
        sequence_gaps=sequence_gaps,
        last_entry_number=accepted[-1].entry_number if accepted else None,
    )


def recover_skipped_headers(
    headers: list[HeaderCandidate],
    full_text: str,
    starts: list[int],
    pages: list[MujamPage],
) -> list[HeaderCandidate]:
    """Fill numbers missing between two accepted headers from damaged ones."""
    recovered: list[HeaderCandidate] = []
    for current, following in zip(headers, headers[1:]):
        position = current.match_end
        for number in range(current.entry_number + 1, following.entry_number):
            pattern = re.compile(_DAMAGED_HEADER.format(number=number))
            matches = list(pattern.finditer(full_text, position, following.global_start))
            if len(matches) != 1:
                continue
            match = matches[0]
            page = _page_for_offset(match.start(), starts, pages)
            recovered.append(
                HeaderCandidate(
                    entry_number=number,
                    title_raw=compact_text(match.group("title")).rstrip(" ."),
                    page_id=page.id,
                    volume_number=page.volume_number,
                    page_number=page.page_number,
                    source_url=page.source_url,
                    global_start=match.start(),
                    match_end=match.end(),
                )
            )
            position = match.end()
    return sorted([*headers, *recovered], key=lambda header: header.entry_number)


def _page_spans(pages: list[MujamPage]) -> tuple[str, list[int], list[MujamPage]]:
    full_parts: list[str] = []
    starts: list[int] = []
    ordered = sorted(pages, key=lambda p: (p.volume_number, p.page_number))
    offset = 0
    for page in ordered:
        starts.append(offset)
        text = page.text_raw or ""
        full_parts.append(text)
        offset += len(text)
        full_parts.append("\n\n")
        offset += 2
    return "".join(full_parts), starts, ordered


def _page_for_offset(offset: int, starts: list[int], pages: list[MujamPage]) -> MujamPage:
    index = bisect_right(starts, offset) - 1
    return pages[max(0, min(index, len(pages) - 1))]


def _next_page_start(offset: int, starts: list[int], full_text_length: int) -> int:
    index = bisect_right(starts, offset) - 1
    if index + 1 < len(starts):
        return starts[index + 1]
    return full_text_length


def _is_blank_printed_page(text: str) -> bool:
    compact = compact_text(text)
    return not compact or compact == (
        "این صفحه در کتاب اصلی بدون متن است / هذه الصفحة فارغة في النسخة المطبوعة"
    )


def _volume_appendix_boundary(
    header: HeaderCandidate,
    next_header: HeaderCandidate,
    starts: list[int],
    pages: list[MujamPage],
) -> int | None:
    """Return the end of a volume's final biography before its occurrence appendix.

    Volumes 1–23 place ``تفصيل طبقات الرواة`` after their last numbered
    biography. The next numbered biography is at the start of the following
    volume, so treating that next header as the boundary swallows the entire
    appendix into the previous narrator's evidence ledger. Preserve genuine
    continuation pages, then trim only printed blank placeholders immediately
    before the appendix.
    """
    if next_header.volume_number == header.volume_number:
        return None

    header_page_index = bisect_right(starts, header.global_start) - 1
    next_page_index = bisect_right(starts, next_header.global_start) - 1
    appendix_index: int | None = None
    for page_index in range(header_page_index + 1, next_page_index):
        page = pages[page_index]
        if page.volume_number != header.volume_number:
            break
        if _OCCURRENCE_APPENDIX_RE.search(page.text_raw or ""):
            appendix_index = page_index
            break
    if appendix_index is None:
        return None

    boundary_index = appendix_index
    while (
        boundary_index > header_page_index + 1
        and _is_blank_printed_page(pages[boundary_index - 1].text_raw)
    ):
        boundary_index -= 1
    return starts[boundary_index]


_DIMENSION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "transmission_reliability",
        re.compile(
            normalise_arabic_persian(
                r"\b(?:ثقة|ضعيف|لا استحل ان اروي|لا يعتمد|لا يعمل|لا يلتفت|لا يعبا|صحيح الحديث|مطعون)\b"
            )
        ),
    ),
    (
        "memory_or_confusion",
        re.compile(
            normalise_arabic_persian(r"\b(?:تخليط|يخلط|مضطرب|يعرف وينكر|سهو|غلط)\b")
        ),
    ),
    (
        "fabrication_accusation",
        re.compile(
            normalise_arabic_persian(r"\b(?:يضع|وضاع|كذاب|يكذب|موضوع)\b")
        ),
    ),
    (
        "doctrinal_affiliation",
        re.compile(
            normalise_arabic_persian(
                r"\b(?:غال|غالي|غلو|واقفي|فطحي|زيدي|خطابي|ناووسي|مفوض|فاسد المذهب|مرتفع القول)\b"
            )
        ),
    ),
    (
        "moral_or_loyalty_praise",
        re.compile(
            normalise_arabic_persian(
                r"\b(?:ممدوح|خير|فاضل|صالح|وجه|جليل|ثابت|مخلص|دعا له|رضي عنه)\b"
            )
        ),
    ),
    (
        "book_or_route_specific",
        re.compile(
            normalise_arabic_persian(
                r"(?:له كتاب|له كتب|له اصل|كتب اشتريتها من السوق|طريقه|استثني)"
            )
        ),
    ),
    (
        "retraction_or_period_note",
        re.compile(
            normalise_arabic_persian(
                r"(?:عند موته|لا ترووا عني|رجع|استقام|في اخر عمره)"
            )
        ),
    ),
    (
        "tabaqah_companionship",
        re.compile(normalise_arabic_persian(r"من اصحاب")),
    ),
)

_INTERNAL_SPEAKER_RE = re.compile(
    r"(?:^|[.،؛:]\s*)(?:حدثني|حدثنا|قال|سمعت|أخبرني|أخبرنا|روى)\s+"
    r"(?P<speaker>[\u0600-\u06ff][^\n:،.()«»]{1,50}?)(?=\s*[:،.]|\s+قال\b|\s+يكتب\b|\s+كتب\b)"
)
_INTERNAL_AN_RE = re.compile(
    r"\bعن\s+(?P<authority>[\u0600-\u06ff][^\n:،.()«»]{2,50}?)(?=\s*[،.:]|\s+و\s*قال\b|\s+قال\b|$)"
)


def classify_rijal_evaluation_dimensions(quote_raw: str, statement_type: str = "") -> list[str]:
    norm_q = normalise_arabic_persian(quote_raw or "")
    dims: list[str] = []
    if statement_type == "tabaqah_membership":
        dims.append("tabaqah_companionship")
    for dim_name, rx in _DIMENSION_PATTERNS:
        if dim_name not in dims and rx.search(norm_q):
            dims.append(dim_name)
    return dims or ["biographical_or_general"]


def extract_nested_attribution_chain(
    *,
    source_name: str,
    label_raw: str | None,
    prefix: str | None,
    quote_raw: str,
    volume: int | None = None,
    page: int | None = None,
) -> list[dict]:
    """Build explicit nested quotation layers: al-Khu'i -> quoted rijal author -> internal reporters."""
    chain: list[dict] = [
        {
            "layer": 0,
            "role": "compiling_author",
            "speaker_ar": "السيد أبو القاسم الخوئي",
            "work_ar": "معجم رجال الحديث",
            "source_book_id": MUJAM_SOURCE_BOOK_ID,
            "volume": volume,
            "page": page,
            "source_url": (
                f"https://lib.eshia.ir/{MUJAM_SOURCE_BOOK_ID}/{volume}/{page}"
                if volume is not None and page is not None
                else None
            ),
        }
    ]
    if source_name == "khui":
        return chain

    rep_num = None
    if prefix:
        m_num = _REPORT_NUM_IN_PREFIX_RE.search(prefix)
        if m_num:
            rep_num = m_num.group(1)

    chain.append(
        {
            "layer": 1,
            "role": "quoted_rijal_source",
            "source_key": source_name,
            "speaker_ar": label_raw or source_name,
            "cited_entry_or_report_number": rep_num,
        }
    )

    seen_speakers: set[str] = set()
    head_window = (quote_raw or "")[:260]
    for m_sp in _INTERNAL_SPEAKER_RE.finditer(head_window):
        sp = compact_text(m_sp.group("speaker")).strip(" -،:")
        sp_norm = normalise_arabic_persian(sp)
        if (
            sp
            and len(sp_norm) >= 3
            and sp_norm not in seen_speakers
            and not sp_norm.startswith(("لا ", "ما ", "انه ", "ان "))
        ):
            seen_speakers.add(sp_norm)
            chain.append(
                {
                    "layer": len(chain),
                    "role": "internal_transmitter_or_speaker",
                    "speaker_ar": sp,
                }
            )
            if len(chain) >= 5:
                break

    for m_an in _INTERNAL_AN_RE.finditer(head_window):
        auth = compact_text(m_an.group("authority")).strip(" -،:")
        auth_norm = normalise_arabic_persian(auth)
        if (
            auth
            and len(auth_norm) >= 4
            and auth_norm not in seen_speakers
            and not auth_norm.startswith(("مما ", "شيئا", "احاديث"))
        ):
            seen_speakers.add(auth_norm)
            chain.append(
                {
                    "layer": len(chain),
                    "role": "cited_evaluating_authority",
                    "speaker_ar": auth,
                }
            )
            if len(chain) >= 6:
                break

    return chain


def extract_statements(
    text_raw: str,
    *,
    base_offset: int = 0,
    starts: list[int] | None = None,
    pages: list[MujamPage] | None = None,
) -> list[ParsedStatement]:
    def _loc_meta(local_offset: int) -> dict:
        if starts and pages:
            pg = _page_for_offset(base_offset + local_offset, starts, pages)
            return {
                "statement_volume": pg.volume_number,
                "statement_page": pg.page_number,
                "statement_source_url": f"https://lib.eshia.ir/{MUJAM_SOURCE_BOOK_ID}/{pg.volume_number}/{pg.page_number}",
            }
        return {}

    statements: list[ParsedStatement] = []
    quoted_spans: list[tuple[int, int]] = []
    for match in _QUOTED_STATEMENT_RE.finditer(text_raw):
        quoted_spans.append((match.start(), match.end()))
        label = match.group("label")
        src_key = _SOURCE_LABELS[label]
        prefix = match.group("prefix") or ""
        quote = compact_text(match.group("quote"))
        evidence = compact_text(match.group(0))
        loc = _loc_meta(match.start("quote"))
        meta = {
            "label_raw": label,
            "verb": match.group("verb"),
            **loc,
            "nested_attribution_chain": extract_nested_attribution_chain(
                source_name=src_key,
                label_raw=label,
                prefix=prefix,
                quote_raw=quote,
                volume=loc.get("statement_volume"),
                page=loc.get("statement_page"),
            ),
            "evaluation_dimensions": classify_rijal_evaluation_dimensions(
                quote, "quoted_statement"
            ),
        }
        statements.append(
            ParsedStatement(
                source_name=src_key,
                statement_type="quoted_statement",
                quote_raw=quote,
                evidence_text_raw=evidence,
                metadata=meta,
                confidence=85,
            )
        )

    for match in _COUNTED_COMPANION_RE.finditer(text_raw):
        if any(qs <= match.start() < qe for qs, qe in quoted_spans):
            continue
        label = match.group("label")
        src_key = "barqi" if label == "البرقي" else "tusi_rijal"
        quote = compact_text(match.group(0))
        loc = _loc_meta(match.start())
        statements.append(
            ParsedStatement(
                source_name=src_key,
                statement_type="tabaqah_membership",
                quote_raw=quote,
                evidence_text_raw=quote,
                metadata={
                    "label_raw": label,
                    "verb": match.group("verb"),
                    **loc,
                    "nested_attribution_chain": extract_nested_attribution_chain(
                        source_name=src_key,
                        label_raw=label,
                        prefix="",
                        quote_raw=quote,
                        volume=loc.get("statement_volume"),
                        page=loc.get("statement_page"),
                    ),
                    "evaluation_dimensions": ["tabaqah_companionship"],
                },
                confidence=82,
            )
        )

    for match in _TABAQAH_RE.finditer(text_raw):
        loc = _loc_meta(match.start())
        q_txt = compact_text(match.group("quote"))
        statements.append(
            ParsedStatement(
                source_name="tusi_rijal",
                statement_type="tabaqah_membership",
                quote_raw=q_txt,
                evidence_text_raw=compact_text(match.group(0)),
                metadata={
                    "imam_raw": compact_text(match.group("imam")),
                    "rijal_tusi_number": match.group("number"),
                    **loc,
                    "evaluation_dimensions": ["tabaqah_companionship"],
                },
                confidence=80,
            )
        )

    for match in _AQUL_RE.finditer(text_raw):
        loc = _loc_meta(match.start())
        c_txt = compact_text(match.group("comment"))
        statements.append(
            ParsedStatement(
                source_name="khui",
                statement_type="compiler_comment",
                quote_raw=c_txt,
                evidence_text_raw=compact_text(match.group(0)),
                metadata={
                    **loc,
                    "nested_attribution_chain": extract_nested_attribution_chain(
                        source_name="khui",
                        label_raw="السيد الخوئي",
                        prefix="",
                        quote_raw=c_txt,
                        volume=loc.get("statement_volume"),
                        page=loc.get("statement_page"),
                    ),
                    "evaluation_dimensions": classify_rijal_evaluation_dimensions(
                        c_txt, "compiler_comment"
                    ),
                },
                confidence=70,
            )
        )
    return statements


def _clean_related_name(raw: str) -> str:
    name = _IMAM_MARKER_RE.sub(" ", raw)
    name = name.strip(" .،:؛")
    return compact_text(name)


def _source_ref_after(text: str, start: int) -> str | None:
    window = text[start : start + 650]
    match = _SOURCE_REF_RE.search(window)
    if match and re.search(r"\.\s*(?:و\s*)?روى\s+عن", window[: match.start()]):
        return None
    return compact_text(match.group(0)) if match else None


def extract_occurrences(text_raw: str) -> list[ParsedOccurrence]:
    occurrences: list[ParsedOccurrence] = []
    seen: set[tuple[str, str, str | None]] = set()
    patterns = (
        ("narrates_from", _FROM_RE),
        ("narrated_by", _BY_RE),
        ("narrated_by", _BY_COMPLEX_RE),
    )
    for direction, pattern in patterns:
        for match in pattern.finditer(text_raw):
            related = _clean_related_name(match.group("name"))
            if not related or len(related) > 512:
                continue
            if any(source in related for source in ("الكافي", "الفقيه", "التهذيب", "الإستبصار", "الاستبصار")):
                continue
            source_ref = _source_ref_after(text_raw, match.end())
            if source_ref is None:
                continue
            key = (direction, normalise_arabic_persian(related), source_ref)
            if key in seen:
                continue
            seen.add(key)
            evidence = compact_text(text_raw[match.start() : min(len(text_raw), match.end() + 220)])
            occurrences.append(
                ParsedOccurrence(
                    direction=direction,
                    related_name_raw=related,
                    source_ref_raw=source_ref,
                    evidence_text_raw=evidence,
                    confidence=75 if source_ref else 60,
                )
            )
    return occurrences


def parse_mujam_entries(pages: list[MujamPage]) -> tuple[list[ParsedMujamEntry], ParseStats]:
    if not pages:
        return [], ParseStats(0, 0, 0, 0, None)

    full_text, starts, ordered_pages = _page_spans(pages)
    candidates = iter_header_candidates(pages)
    headers, stats = select_main_headers(candidates)
    headers = recover_skipped_headers(headers, full_text, starts, ordered_pages)
    entries: list[ParsedMujamEntry] = []

    for index, header in enumerate(headers):
        appendix_boundary = False
        if index + 1 < len(headers):
            next_header = headers[index + 1]
            volume_boundary = _volume_appendix_boundary(
                header, next_header, starts, ordered_pages
            )
            if volume_boundary is not None:
                next_start = volume_boundary
                appendix_boundary = True
            else:
                next_start = next_header.global_start
        else:
            # The printed Mu'jam entries end before volume 24's trailing
            # blank/index pages. With no next header, cap the final entry at
            # its start page instead of swallowing the rest of the volume.
            next_start = _next_page_start(header.global_start, starts, len(full_text))
        entry_text = full_text[header.global_start : next_start].strip()
        start_page = _page_for_offset(header.global_start, starts, ordered_pages)
        end_page = _page_for_offset(max(header.global_start, next_start - 1), starts, ordered_pages)
        canonical_name = canonical_name_from_title(header.title_raw)
        flags: set[str] = set()
        if appendix_boundary:
            flags.add("volume_appendix_boundary")
        if index and header.entry_number != headers[index - 1].entry_number + 1:
            flags.add("sequence_gap")
        if "[" in header.title_raw and "]" not in header.title_raw:
            flags.add("title_unclosed_bracket")
        if len(entry_text) < 25:
            flags.add("short_entry")

        entries.append(
            ParsedMujamEntry(
                entry_number=header.entry_number,
                title_raw=header.title_raw,
                canonical_name_raw=canonical_name,
                page_start_id=start_page.id,
                page_end_id=end_page.id,
                volume_start=start_page.volume_number,
                page_start=start_page.page_number,
                volume_end=end_page.volume_number,
                page_end=end_page.page_number,
                source_url=header.source_url,
                text_raw=entry_text,
                flags=flags,
                aliases=aliases_from_title(header.title_raw, canonical_name),
                statements=extract_statements(
                    entry_text,
                    base_offset=header.global_start,
                    starts=starts,
                    pages=ordered_pages,
                ),
                occurrences=extract_occurrences(entry_text),
            )
        )

    return entries, stats
