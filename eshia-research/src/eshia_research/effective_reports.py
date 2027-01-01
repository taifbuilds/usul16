"""Centralized report eligibility, effective text, tombstones, and cross-page continuation reconciliation.

Single source of truth consumed by dossier lookup, FTS5 indexing, chain indexing,
witness ledger, forensic sweep, report grouping, and benchmark evaluation so:
1. Rejected phantom records (`review_status == 'rejected_non_hadith_fragment'`,
   e.g. `alkafi-580` spawned from footnote verse 106) NEVER receive witness credit,
   positive chain connectivity, or search hits, while direct UID lookup returns an
   explicit tombstone with `redirect_uid` (`alkafi-580 -> alkafi-579`).
2. Approved `HadithSplitReview` revisions (`approved_isnad_raw`, `approved_matn_raw`)
   govern EVERY tool and index identically, while `Page.text_raw` and
   `Hadith.full_text_raw` remain 100% immutable.
3. Cross-page continuations truncated by page-bottom `takhrīj` / volume footers
   (e.g. `tahdhib-12512` 9:329->330, `tahdhib-4103` 3:313->314, `tahdhib-2383`
   2:215->216) are reconciled corpus-wide with exact half-open `[start, end)`
   character offsets into `Page.text_raw` without shifting `Hadith.id` or `public_id`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import datetime as dt
import hashlib
import json
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from eshia_research.corpus import CANONICAL_FOUR_BOOK_SOURCE_IDS
from eshia_research.hadith_extractor import (
    BARE_SERIAL_RE,
    BRACKET_DASH_SEQ_START_RE,
    BRACKET_FOOTNOTE_RE,
    BRACKET_SEQ_START_RE,
    DASH_FOOTNOTE_RE,
    HADITH_START_RE,
    PAREN_FOOTNOTE_RE,
    _is_editorial_commentary_body,
    _is_heading,
    _strip_takhrij,
)
from eshia_research.hadith_split_repair import propose_missing_isnad_split
from eshia_research.manual_boundaries import reviewed_split
from eshia_research.models import Book, Hadith, HadithSplitReview, Page
from eshia_research.normalise import normalise_arabic_persian, strip_diacritics

REJECTED_FRAGMENT_STATUS = "rejected_non_hadith_fragment"
CONTINUATION_SPLIT_VERSION = "page_continuation_v5"

_DANGLING_TAIL_CLEAN_RE = re.compile(r"(?:\[\s*[0-9٠-٩۰-۹]+\s*\]|\(\s*[0-9٠-٩۰-۹]+\s*\)|\s)+$")
_SENTENCE_END_CHARS = frozenset(".؟!»")
_PLAIN_SERIAL_LINE_RE = re.compile(
    r"^(?:[\[(]?\s*[0-9٠-٩۰-۹]+\s*[\])]?\s*)?[0-9٠-٩۰-۹]+(?:\s*/\s*[0-9٠-٩۰-۹]+)?\s*[\u0640\-–—.]\s*(?:\S|$)|"
    r"^[0-9٠-٩۰-۹]+\s*[\u0640\-–—]\s*$"
)
_STANDALONE_COMPILER_SECTION_RE = re.compile(
    normalise_arabic_persian(
        r"^(?:قال\s+(?:الشيخ|محمد\s+بن\s+الحسن|ابو\s+جعفر(?:\s+بن\s+بابويه)?|مصنف\s+هذا\s+الكتاب|الكليني)\b|"
        r"ثم\s+قال(?:\s+ايده\s+الله|\s*:)|"
        r"(?:ف|و)?الوجه\s+في\s|"
        r"وجه\s+الجمع\b|"
        r"والذي\s+يدل\s+علي\b|"
        r"(?:ف|و)?اما\s+ما\s+رواه\b|"
        r"(?:ف|و)?هذا\s+الخبر\b|"
        r"(?:ف|و)?هذه\s+الاخبار\b|"
        r"(?:ف)?لا\s+ينافي\b|"
        r"وسيجيء\s+شرح\b|"
        r"بسم\s+الله\s+الرحمن\s+الرحيم\W*$|"
        r"باب\s|كتاب\s|ابواب\s)"
    )
)
_FOOTNOTE_OR_FOOTER_START_RE = re.compile(
    r"^(?:\*\s*[\[(]|\(\(\s*[0-9٠-٩۰-۹]+\s*\)|\[\s*[0-9٠-٩۰-۹]+\s*\]\s*(?:سورة|الكافي|التهذيب|الاستبصار|الفقيه|بفتح|بضم|بكسر|في\s+نسخة|أي\b|يعني\b)|"
    r"\(\s*[0-9٠-٩۰-۹]+\s*\)\s*(?:الاستبصار|الكافي|الفقيه|التهذيب|الوسائل|وسائل|صدر\s+الحديث|ج\s*[0-9٠-٩۰-۹]+))"
)
_TRAILING_INLINE_APPARATUS_RE = re.compile(
    r"(?:\s|^)(?:\*\s*)?\(\s*[0-9٠-٩۰-۹]+\s*\)\s*(?:الاستبصار|الكافي|الفقيه|التهذيب|الوسائل|وسائل|صدر\s+الحديث)[^\n]*$"
)


def _strip_trailing_page_apparatus(text: str | None) -> str:
    """Strip bottom-of-page editorial cross-reference / takhrīj lines clung to page-end text."""
    if not text:
        return ""
    lines = text.splitlines()
    while lines:
        last_stripped = lines[-1].strip()
        if not last_stripped:
            lines.pop()
            continue
        plain_ln = strip_diacritics(last_stripped).replace("\u200c", " ").strip()
        if (
            _FOOTNOTE_OR_FOOTER_START_RE.match(plain_ln)
            or BRACKET_FOOTNOTE_RE.match(plain_ln)
            or PAREN_FOOTNOTE_RE.match(plain_ln)
            or DASH_FOOTNOTE_RE.match(plain_ln)
        ):
            lines.pop()
            continue
        break
    joined = "\n".join(lines).strip()
    # Also strip inline trailing `(1698) الاستبصار ج صدر الحديث في ص 245 وذيله في ص 246` when hadith_extractor flattened `\n` to space
    while True:
        m_tail = _TRAILING_INLINE_APPARATUS_RE.search(strip_diacritics(joined).replace("\u200c", " "))
        if not m_tail:
            break
        # Locate the matching `(` near the tail of `joined`
        paren_idx = joined.rfind("(")
        if paren_idx == -1:
            break
        joined = joined[:paren_idx].strip()
    cleaned, _ = _strip_takhrij(joined)
    return cleaned.strip()
_FAQIH_INDEPENDENT_PROSE_START_RE = re.compile(
    normalise_arabic_persian(
        r"^(?:و\s*)?(?:قال\s+(?:عليه\s+السلام|ابو\s+جعفر|ابو\s+عبد\s+الله|الصادق|الباقر|امير\s+المؤمنين|رسول\s+الله|النبي)|"
        r"روي\s+عن|سال\s+|سئل\s+)"
    )
)


def is_retired_hadith(hadith: Hadith | None, split_review: HadithSplitReview | None = None) -> bool:
    if hadith is None:
        return True
    if (hadith.review_status or "") == REJECTED_FRAGMENT_STATUS:
        return True
    if split_review is not None and (split_review.review_status or "") == "rejected":
        return True
    return False


def get_effective_hadith_text(
    hadith: Hadith,
    split_review: HadithSplitReview | None = None,
) -> tuple[str | None, str, bool]:
    """Return `(effective_isnad_raw, effective_matn_raw, used_approved_review)`."""
    use_approved = split_review is not None and split_review.review_status == "approved"
    eff_isnad = split_review.approved_isnad_raw if use_approved else hadith.isnad_raw
    eff_matn = (
        (split_review.approved_matn_raw if split_review.approved_matn_raw is not None else hadith.matn_raw)
        if use_approved
        else hadith.matn_raw
    ) or ""
    if split_review is None:
        eff_isnad, eff_matn = reviewed_split(hadith.public_id, eff_isnad, eff_matn)
    return eff_isnad, eff_matn, use_approved


def resolve_retired_uid_redirect(
    db: Session,
    hadith: Hadith,
    split_review: HadithSplitReview | None = None,
) -> dict[str, Any]:
    """Locate the surviving neighbour report if `hadith` is a retired footnote/continuation phantom."""
    prev_h = db.scalar(
        select(Hadith).where(
            Hadith.book_id == hadith.book_id,
            Hadith.volume_start == hadith.volume_start,
            Hadith.sequence_in_book < hadith.sequence_in_book,
            Hadith.sequence_in_book >= hadith.sequence_in_book - 3,
            Hadith.review_status != REJECTED_FRAGMENT_STATUS,
        ).order_by(Hadith.sequence_in_book.desc())
    )
    redirect_uid: str | None = None
    reason = "Adjudicated non-hadith editorial/footnote fragment; carries zero witness credit."
    if split_review is not None and split_review.notes:
        reason = f"{reason} ({split_review.notes[:240]})"
    if prev_h is not None:
        prev_sr = db.scalar(select(HadithSplitReview).where(HadithSplitReview.hadith_id == prev_h.id))
        _, prev_matn, _ = get_effective_hadith_text(prev_h, prev_sr)
        cand_matn_norm = normalise_arabic_persian(strip_diacritics(hadith.matn_raw or ""))
        prev_matn_norm = normalise_arabic_persian(strip_diacritics(prev_matn or ""))
        probe = " ".join(cand_matn_norm.split()[:8])
        if (probe and len(probe) >= 12 and probe in prev_matn_norm) or (
            prev_h.page_start <= hadith.page_start <= (prev_h.page_end or prev_h.page_start) + 1
        ):
            redirect_uid = prev_h.public_id
    return {
        "is_retired_fragment": True,
        "retired_uid": hadith.public_id,
        "redirect_uid": redirect_uid,
        "witness_credit": 0,
        "reason": reason,
    }


@dataclass
class ContinuationProposal:
    hadith_id: int
    public_id: str
    source_book_id: str
    volume: int
    prev_page: int
    next_page: int
    added_raw: str
    next_page_span: tuple[int, int]
    next_page_sha256: str
    new_isnad_raw: str | None
    new_matn_raw: str


@dataclass
class ContinuationReconcileStats:
    scanned_books: int = 0
    proposals_by_book: dict[str, int] = field(default_factory=dict)
    applied_count: int = 0
    sample_uids: list[str] = field(default_factory=list)


def _extract_unowned_page_prefix(
    next_page_raw: str,
) -> tuple[str, tuple[int, int]] | None:
    """Extract leading continuation prose from `next_page_raw` before any new report, heading, or apparatus.

    Returns `(continuation_raw, (start_char_offset, end_char_offset))` against
    immutable `next_page_raw`, or `None` if page `P+1` starts with a new unit.
    """
    if not next_page_raw or not next_page_raw.strip():
        return None

    kept_lines: list[tuple[int, int, str]] = []
    cursor = 0
    for raw_line in next_page_raw.splitlines(keepends=True):
        line_start = cursor
        cursor += len(raw_line)
        stripped = raw_line.strip()
        if not stripped:
            continue
        plain = strip_diacritics(stripped).replace("\u200c", " ").strip()
        norm_ln = normalise_arabic_persian(plain)

        # Stop immediately at any new report number, chapter heading, standalone compiler header, or apparatus footer
        if (
            _is_heading(stripped)
            or HADITH_START_RE.match(plain)
            or BARE_SERIAL_RE.match(plain)
            or BRACKET_SEQ_START_RE.match(plain)
            or BRACKET_DASH_SEQ_START_RE.match(plain)
            or _PLAIN_SERIAL_LINE_RE.match(plain)
            or _STANDALONE_COMPILER_SECTION_RE.match(norm_ln)
            or _FOOTNOTE_OR_FOOTER_START_RE.match(plain)
            or BRACKET_FOOTNOTE_RE.match(plain)
            or PAREN_FOOTNOTE_RE.match(plain)
            or DASH_FOOTNOTE_RE.match(plain)
        ):
            break

        # Also check if a new numbered report starts mid-line after a sentence closer
        m_mid = re.search(
            r"(?<=[.؟!»])\s+(?=(?:\([0-9٠-٩۰-۹]+\)\s*)?[0-9٠-٩۰-۹]+\s*[\u0640\-–—]\s)",
            plain,
        )
        if m_mid:
            # Map plain prefix length conservatively to raw_line
            prefix_plain = plain[: m_mid.start()].strip()
            if prefix_plain:
                # Find last word of prefix_plain in raw_line
                raw_cut = len(raw_line.rstrip())
                m_raw_num = re.search(
                    r"(?<=[.؟!»])\s+(?=(?:\([0-9٠-٩۰-۹]+\)\s*)?[0-9٠-٩۰-۹]+\s*[\u0640\-–—]\s)",
                    raw_line,
                )
                if m_raw_num:
                    raw_cut = m_raw_num.start()
                slice_raw = raw_line[:raw_cut].strip()
                if slice_raw:
                    s_off = line_start + raw_line.find(slice_raw)
                    kept_lines.append((s_off, s_off + len(slice_raw), slice_raw))
            break

        s_off = line_start + raw_line.find(stripped)
        kept_lines.append((s_off, s_off + len(stripped), stripped))

    if not kept_lines:
        return None

    span_start = kept_lines[0][0]
    span_end = kept_lines[-1][1]
    joined = "\n".join(part for _, _, part in kept_lines).strip()
    # Strip any inline `* (N)` takhrij tail if it clung to the last kept line
    clean_joined, _ = _strip_takhrij(joined)
    clean_joined = clean_joined.strip()
    if len(strip_diacritics(clean_joined)) < 4:
        return None
    if _is_editorial_commentary_body(clean_joined):
        return None
    return clean_joined, (span_start, span_end)


def reconcile_four_books_page_continuations(
    db: Session,
    *,
    source_book_ids: tuple[str, ...] = CANONICAL_FOUR_BOOK_SOURCE_IDS,
    apply: bool = False,
    commit: bool = True,
) -> tuple[ContinuationReconcileStats, list[ContinuationProposal]]:
    """Scan Four Books volumes for lost page-top continuations and optionally persist approved `HadithSplitReview` revisions."""
    stats = ContinuationReconcileStats()
    proposals: list[ContinuationProposal] = []
    now = dt.datetime.now(dt.timezone.utc)

    for sbid in source_book_ids:
        book = db.scalar(select(Book).where(Book.source_book_id == sbid))
        if book is None:
            continue
        stats.scanned_books += 1
        book_props = 0

        pages = db.execute(
            select(Page.id, Page.volume_number, Page.page_number, Page.text_raw)
            .where(Page.book_id == book.id)
            .order_by(Page.volume_number, Page.page_number)
        ).all()
        pg_by_vp = {(int(v or 0), int(p)): (int(pid), txt or "") for pid, v, p, txt in pages}

        h_rows = db.execute(
            select(Hadith, HadithSplitReview)
            .outerjoin(HadithSplitReview, HadithSplitReview.hadith_id == Hadith.id)
            .where(
                Hadith.book_id == book.id,
                Hadith.review_status != REJECTED_FRAGMENT_STATUS,
            )
            .order_by(Hadith.sequence_in_book)
        ).all()

        # Group hadiths by volume, tracking last hadith ending on page P and whether any hadith already spans P->P+1
        spanning_into: set[tuple[int, int]] = set()
        last_ending_on: dict[tuple[int, int], tuple[Hadith, HadithSplitReview | None]] = {}
        first_starting_on: dict[tuple[int, int], tuple[Hadith, HadithSplitReview | None]] = {}

        for h, sr in h_rows:
            if is_retired_hadith(h, sr):
                continue
            v = int(h.volume_start or 0)
            ps = int(h.page_start)
            pe = int(h.page_end or h.page_start)
            last_ending_on[(v, pe)] = (h, sr)
            first_starting_on.setdefault((v, ps), (h, sr))
            if pe > ps:
                for cp in range(ps + 1, pe + 1):
                    spanning_into.add((v, cp))

        for (v, p), (prev_h, prev_sr) in sorted(last_ending_on.items()):
            # Never overwrite an existing human/curated split review from another pass.
            if prev_sr is not None and prev_sr.split_version != CONTINUATION_SPLIT_VERSION:
                continue
            nxt_key = (v, p + 1)
            if nxt_key not in pg_by_vp or nxt_key in spanning_into:
                continue
            nxt_pid, nxt_raw = pg_by_vp[nxt_key]
            extracted = _extract_unowned_page_prefix(nxt_raw)
            if extracted is None:
                continue
            cont_raw, (s_off, e_off) = extracted

            # Read raw page-P base text when re-evaluating an existing `page_continuation_v5` row
            # so re-runs stay 100% idempotent and clean any trailing page-P footnote apparatus.
            base_isnad = prev_h.isnad_raw
            base_matn = prev_h.matn_raw or ""
            eff_isnad = _strip_trailing_page_apparatus(base_isnad) or None if base_isnad else None
            eff_matn = _strip_trailing_page_apparatus(base_matn)
            prev_combined_norm = normalise_arabic_persian(
                strip_diacritics(f"{eff_isnad or ''} {eff_matn}")
            )
            cont_norm = normalise_arabic_persian(strip_diacritics(cont_raw))
            probe = " ".join(cont_norm.split()[:6])
            if probe and probe in prev_combined_norm:
                continue

            # Ensure next page's first recorded hadith didn't already capture this prefix
            if nxt_key in first_starting_on:
                nh, nsr = first_starting_on[nxt_key]
                n_isn, n_matn, _ = get_effective_hadith_text(nh, nsr)
                next_combined_norm = normalise_arabic_persian(
                    strip_diacritics(f"{n_isn or ''} {n_matn}")
                )
                if probe and probe in next_combined_norm:
                    continue

            # Require the preceding report on page P to end without sentence-closing
            # punctuation so completed reports never absorb unnumbered compiler
            # commentary, Muqni'a quotations, or section headers on page P+1.
            trimmed_tail = _DANGLING_TAIL_CLEAN_RE.sub("", (eff_matn or eff_isnad or "").strip())
            ended_dangling = not trimmed_tail or trimmed_tail[-1] not in _SENTENCE_END_CHARS
            if not ended_dangling:
                continue
            if sbid == "11021" and _FAQIH_INDEPENDENT_PROSE_START_RE.match(cont_norm):
                continue

            # Assemble updated effective isnad/matn:
            # If `prev_h` had an incomplete isnad (no matn or split stopped inside isnad), re-propose split over combined text.
            if not eff_isnad:
                combined_full = f"{eff_matn.rstrip()}\n{cont_raw}".strip()
                prop, _ = propose_missing_isnad_split(combined_full)
                if prop is not None:
                    new_isnad = prop.isnad_raw
                    new_matn = prop.matn_raw
                else:
                    new_isnad = eff_isnad
                    new_matn = combined_full
            elif not eff_matn.strip():
                combined_full = f"{eff_isnad.rstrip()} {cont_raw}".strip()
                prop, _ = propose_missing_isnad_split(combined_full)
                if prop is not None:
                    new_isnad = prop.isnad_raw
                    new_matn = prop.matn_raw
                else:
                    new_isnad = eff_isnad
                    new_matn = cont_raw
            else:
                new_isnad = eff_isnad
                new_matn = f"{eff_matn.rstrip()}\n{cont_raw}".strip()

            nxt_sha = hashlib.sha256(nxt_raw.encode("utf-8")).hexdigest()
            proposal = ContinuationProposal(
                hadith_id=prev_h.id,
                public_id=prev_h.public_id,
                source_book_id=sbid,
                volume=v,
                prev_page=p,
                next_page=p + 1,
                added_raw=cont_raw,
                next_page_span=(s_off, e_off),
                next_page_sha256=nxt_sha,
                new_isnad_raw=new_isnad,
                new_matn_raw=new_matn,
            )
            proposals.append(proposal)
            book_props += 1
            if len(stats.sample_uids) < 25:
                stats.sample_uids.append(prev_h.public_id)

            if apply:
                provenance_note = json.dumps(
                    {
                        "repair": CONTINUATION_SPLIT_VERSION,
                        "continued_onto_page_id": nxt_pid,
                        "volume": v,
                        "prev_page": p,
                        "next_page": p + 1,
                        "next_page_char_span": [s_off, e_off],
                        "next_page_sha256": nxt_sha[:16],
                        "prior_review_status": prev_sr.review_status if prev_sr else None,
                    },
                    ensure_ascii=False,
                )
                if prev_sr is None:
                    db.add(
                        HadithSplitReview(
                            hadith_id=prev_h.id,
                            approved_isnad_raw=new_isnad,
                            approved_matn_raw=new_matn,
                            review_status="approved",
                            reviewer="page-continuation-reconciler-v5",
                            notes=provenance_note,
                            split_version=CONTINUATION_SPLIT_VERSION,
                            created_at=now,
                            updated_at=now,
                        )
                    )
                else:
                    prev_sr.approved_isnad_raw = new_isnad
                    prev_sr.approved_matn_raw = new_matn
                    prev_sr.review_status = "approved"
                    prev_sr.reviewer = "page-continuation-reconciler-v5"
                    prev_sr.notes = provenance_note
                    prev_sr.split_version = CONTINUATION_SPLIT_VERSION
                    prev_sr.updated_at = now
                stats.applied_count += 1

        stats.proposals_by_book[sbid] = book_props

    if apply and stats.applied_count > 0:
        db.flush()
        if commit:
            db.commit()
    return stats, proposals
