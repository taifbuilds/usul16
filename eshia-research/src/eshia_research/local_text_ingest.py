"""Reusable external/local text importer for authorized scholarly works (HTML/TXT/EPUB/DOCX/PDF).

Primarily built for ingesting al-Sayyari's *Kitab al-Qira'at* (`sayyari:qiraat`)
and any future locally supplied critical editions into `books`/`volumes`/`pages`
with strict provenance, OCR/digital warnings, and clean separation of Arabic
primary text from English introductions, commentary, or apparatus.

Enforces `chain_nodes_allowed_at_ingest: false`: writes ONLY to `books`,
`volumes`, and `pages` — never touches production `hadiths`/`chains`/`chain_nodes`.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
from typing import Any
import zipfile

from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session

from eshia_research.corpus_ingest import (
    DEFAULT_MANIFEST_PATH,
    _build_manifest_metadata,
    load_manifest,
)
from eshia_research.models import Book, Page, Volume
from eshia_research.normalise import normalise_arabic_persian

_ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06ff]")
_LATIN_CHAR_RE = re.compile(r"[A-Za-z]")
_EPUB_PAGE_NUM_RE = re.compile(r"page[_-]?(\d+)", re.I)


@dataclass
class LocalIngestReport:
    source_book_id: str
    title_ar: str
    source_path: str
    source_url: str
    pages_total: int = 0
    pages_arabic_primary: int = 0
    pages_editorial_or_non_arabic: int = 0
    digital_warning: str | None = None


def _is_arabic_primary_page(text: str) -> bool:
    ar = len(_ARABIC_CHAR_RE.findall(text))
    lat = len(_LATIN_CHAR_RE.findall(text))
    return ar >= 60 and ar >= lat * 1.5


def _extract_pages_from_epub(path: Path) -> list[tuple[int, str, str]]:
    """Extract ordered `(page_number, clean_text, raw_html)` tuples from an EPUB."""
    pages: list[tuple[int, str, str]] = []
    with zipfile.ZipFile(path) as zf:
        html_names = [
            n
            for n in zf.namelist()
            if n.lower().endswith((".xhtml", ".html", ".htm"))
            and not n.lower().endswith(("nav.xhtml", "toc.xhtml", "notice.html"))
        ]

        def _sort_key(name: str) -> tuple[int, str]:
            m = _EPUB_PAGE_NUM_RE.search(name)
            return (int(m.group(1)) if m else 10**9, name)

        html_names.sort(key=_sort_key)
        for idx, name in enumerate(html_names, start=1):
            raw_html = zf.read(name).decode("utf-8", errors="ignore")
            soup = BeautifulSoup(raw_html, "html.parser")
            for tag in soup(["script", "style"]):
                tag.decompose()
            text = soup.get_text("\n", strip=True)
            # Strip synthetic "Page 10" running header added by Archive.org EPUB builder
            text = re.sub(r"^\s*Page\s+\d+\s*\n?", "", text, flags=re.I).strip()
            m = _EPUB_PAGE_NUM_RE.search(name)
            pnum = int(m.group(1)) if m and int(m.group(1)) > 0 else idx
            pages.append((pnum, text, raw_html))
    return pages


def _extract_pages_from_pdf(path: Path) -> list[tuple[int, str, str]]:
    try:
        import fitz  # PyMuPDF

        doc = fitz.open(str(path))
        return [
            (i + 1, doc[i].get_text("text").strip(), "")
            for i in range(len(doc))
        ]
    except ImportError:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        return [
            (i + 1, (pg.extract_text() or "").strip(), "")
            for i, pg in enumerate(reader.pages)
        ]


def _extract_pages_from_txt(path: Path) -> list[tuple[int, str, str]]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    # Split on form feed or explicit page markers; fallback to ~2500-char chunks
    if "\f" in raw:
        chunks = [c.strip() for c in raw.split("\f") if c.strip()]
    else:
        chunks = [raw[i : i + 2500].strip() for i in range(0, len(raw), 2500) if raw[i : i + 2500].strip()]
    return [(i + 1, c, "") for i, c in enumerate(chunks)]


def _extract_pages_from_html(path: Path) -> list[tuple[int, str, str]]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text("\n", strip=True)
    return [(1, text, raw)]


def _extract_pages_from_docx(path: Path) -> list[tuple[int, str, str]]:
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml").decode("utf-8", errors="ignore")
    soup = BeautifulSoup(xml, "xml")
    paras = [p.get_text("", strip=True) for p in soup.find_all("w:p")]
    joined = "\n".join(p for p in paras if p)
    chunks = [joined[i : i + 2500].strip() for i in range(0, len(joined), 2500) if joined[i : i + 2500].strip()]
    return [(i + 1, c, "") for i, c in enumerate(chunks)]


def extract_local_file_pages(path: Path) -> list[tuple[int, str, str]]:
    ext = path.suffix.lower()
    if ext == ".epub":
        return _extract_pages_from_epub(path)
    if ext == ".pdf":
        return _extract_pages_from_pdf(path)
    if ext in (".txt", ".md"):
        return _extract_pages_from_txt(path)
    if ext in (".html", ".htm", ".xhtml"):
        return _extract_pages_from_html(path)
    if ext == ".docx":
        return _extract_pages_from_docx(path)
    raise ValueError(f"Unsupported local text format: {ext!r}")


def ingest_local_book(
    db: Session,
    *,
    source_book_id: str,
    file_path: str | Path,
    source_url: str,
    title_ar: str | None = None,
    digital_warning: str | None = None,
    manifest_record_id: str | None = None,
    manifest_path: str | Path | None = None,
    arabic_only_primary: bool = True,
) -> LocalIngestReport:
    """Ingest a local/downloaded EPUB/PDF/HTML/TXT/DOCX work verbatim into `pages`.

    When `arabic_only_primary=True`, non-Arabic / English introduction or commentary
    pages are placed in `volume_number=0` (automatically classified as
    `layer="editorial_supplement"` by Stage 2) while Arabic primary text pages are
    stored in `volume_number=1`.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Local source file not found: {path}")

    manifest = load_manifest(manifest_path or DEFAULT_MANIFEST_PATH)
    rec: dict[str, Any] | None = None
    target_id = manifest_record_id or source_book_id
    for r in manifest.get("records", []):
        if str(r.get("id") or "") in (target_id, source_book_id, "hold:sayyari"):
            if source_book_id == "sayyari:qiraat" or str(r.get("id")) == target_id:
                rec = r
                break

    effective_title = title_ar or (rec.get("title_ar") if rec else None) or source_book_id
    meta_block = _build_manifest_metadata(rec) if rec else {
        "id": source_book_id,
        "tier": "1C",
        "action": "STAGE_ONLY",
        "graph_partition": "reports",
        "chain_nodes_allowed_at_ingest": False,
    }
    meta_block["source_book_id"] = source_book_id
    meta_block["source_url"] = source_url
    meta_block["ingested_file"] = path.name
    if digital_warning is not None:
        meta_block["digital_warning"] = digital_warning

    book = db.scalar(select(Book).where(Book.source_book_id == source_book_id))
    if book is None:
        book = Book(
            source_book_id=source_book_id,
            title_original=effective_title,
            title_normalised=normalise_arabic_persian(effective_title),
            source_url=source_url,
            volume_count=1,
            metadata_json={"usul16_manifest": meta_block},
        )
        db.add(book)
        db.flush()
    else:
        existing_meta = dict(book.metadata_json or {})
        existing_meta["usul16_manifest"] = meta_block
        book.metadata_json = existing_meta
        book.title_original = effective_title
        book.title_normalised = normalise_arabic_persian(effective_title)
        book.source_url = source_url
        db.flush()

    vols: dict[int, Volume] = {}
    for vnum in (0, 1):
        v = db.scalar(
            select(Volume).where(Volume.book_id == book.id, Volume.volume_number == vnum)
        )
        if v is None:
            v = Volume(book_id=book.id, volume_number=vnum, source_url=source_url)
            db.add(v)
            db.flush()
        vols[vnum] = v

    raw_pages = extract_local_file_pages(path)
    report = LocalIngestReport(
        source_book_id=source_book_id,
        title_ar=effective_title,
        source_path=str(path),
        source_url=source_url,
        digital_warning=digital_warning,
    )

    seen_keys: set[tuple[int, int]] = set()
    for seq_idx, (pnum, text, html_raw) in enumerate(raw_pages, start=1):
        if not text:
            continue
        is_ar_primary = _is_arabic_primary_page(text) if arabic_only_primary else True
        vnum = 1 if is_ar_primary else 0
        # Guarantee unique (vnum, page_number) even if source has duplicate numbers
        effective_pnum = pnum
        while (vnum, effective_pnum) in seen_keys:
            effective_pnum += 1
        seen_keys.add((vnum, effective_pnum))

        page_url = f"{source_url}#page={effective_pnum}"
        checksum = hashlib.sha256(text.encode("utf-8")).hexdigest()
        text_norm = normalise_arabic_persian(text)

        existing = db.scalar(
            select(Page).where(
                Page.book_id == book.id,
                Page.volume_number == vnum,
                Page.page_number == effective_pnum,
            )
        )
        if existing is None:
            db.add(
                Page(
                    book_id=book.id,
                    volume_id=vols[vnum].id,
                    volume_number=vnum,
                    page_number=effective_pnum,
                    text_raw=text,
                    text_normalised=text_norm,
                    html_raw=html_raw or None,
                    source_url=page_url,
                    checksum=checksum,
                )
            )
        else:
            existing.volume_id = vols[vnum].id
            existing.text_raw = text
            existing.text_normalised = text_norm
            existing.html_raw = html_raw or None
            existing.source_url = page_url
            existing.checksum = checksum

        report.pages_total += 1
        if is_ar_primary:
            report.pages_arabic_primary += 1
        else:
            report.pages_editorial_or_non_arabic += 1

    db.commit()
    return report
