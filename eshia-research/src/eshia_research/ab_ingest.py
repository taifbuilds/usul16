"""Manifest-driven verbatim staging crawler for AB Library (`ablibrary.net`).

Mirrors `corpus_ingest.py` invariants:
- Loads `ab:*` records from `docs/corpus/Usul16-Manifest.json` and rejects
  `HARD_SKIP` / `HOLD` actions.
- Fetches `https://ablibrary.net/book_content/b/<ab_id>/<page>?lang=ar` with
  polite throttling and concurrent page workers, extracting clean Arabic text
  strictly from `#book-page-plain-text` (excluding site navigation chrome).
- Stores verbatim `Book`, `Volume`, and `Page` rows under `source_book_id="ab:<id>"`
  with full manifest provenance under `Book.metadata_json["usul16_manifest"]`.
- Enforces `chain_nodes_allowed_at_ingest: false`: zero writes to `hadiths`,
  `chains`, `chain_nodes`, `mention_resolutions`, or `persons`.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import re
import threading
import time
from typing import Any

from bs4 import BeautifulSoup
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from eshia_research.corpus_ingest import (
    DEFAULT_MANIFEST_PATH,
    _build_manifest_metadata,
    load_manifest,
)
from eshia_research.models import Book, Page, Volume
from eshia_research.normalise import normalise_arabic_persian

_DISALLOWED_ACTIONS = frozenset({"HARD_SKIP", "HOLD"})
_AB_ID_RE = re.compile(r"ab:(\d+)")
_AB_URL_ID_RE = re.compile(r"/book_content/b/(\d+)/(\d+)")
_AB_HEADERS = {
    "User-Agent": "Usul16Research/1.0 (+local-forensic-audit; polite-crawler)",
    "Accept-Language": "ar,en;q=0.5",
}


@dataclass
class AbBookStageReport:
    source_book_id: str
    ab_id: str
    title_ar: str
    max_page_discovered: int = 0
    pages_existing: int = 0
    pages_fetched: int = 0
    pages_updated: int = 0
    pages_empty: int = 0
    errors: list[str] = field(default_factory=list)


def select_ab_manifest_records(
    manifest: dict[str, Any],
    *,
    source_book_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    wanted = set(source_book_ids) if source_book_ids else None
    out: list[dict[str, Any]] = []
    for rec in manifest.get("records", []):
        rid = str(rec.get("id") or "")
        url = str(rec.get("catalogue_url") or rec.get("observed_url") or "")
        if not (rid.startswith("ab:") or "ablibrary.net" in url):
            continue
        if wanted is not None and rid not in wanted:
            continue
        if str(rec.get("action") or "").upper() in _DISALLOWED_ACTIONS:
            continue
        out.append(rec)
    return out


def extract_ab_book_id(rec: dict[str, Any]) -> str:
    rid = str(rec.get("id") or "")
    m = _AB_ID_RE.search(rid)
    if m:
        return m.group(1)
    for field_name in ("catalogue_url", "observed_url", "source_url"):
        m2 = _AB_URL_ID_RE.search(str(rec.get(field_name) or ""))
        if m2:
            return m2.group(1)
    raise ValueError(f"Could not extract numeric AB Library ID from manifest record: {rid!r}")


def parse_ab_page_html(html: str, ab_id: str) -> tuple[str, int]:
    """Extract clean Arabic body text and highest pagination link from an AB page."""
    soup = BeautifulSoup(html, "html.parser")
    nums = [int(x) for x in re.findall(rf"/book_content/b/{re.escape(ab_id)}/(\d+)", html)]
    max_page_link = max(nums) if nums else 0

    container = soup.find(id="book-page-plain-text")
    if container is None:
        container = soup.find("article") or soup.find("main")
    if container is None:
        return "", max_page_link

    # Clone/strip header elements inside #book-page-plain-text if they are pure nav/title
    lines: list[str] = []
    for el in container.find_all(["h1", "h2", "h3", "h4", "p", "li", "blockquote", "div"]):
        # Avoid double-counting nested divs that contain <p> children
        if el.name == "div" and el.find(["p", "div", "li", "blockquote"]):
            continue
        t = el.get_text(" ", strip=True)
        if not t:
            continue
        # Skip the repeated page-banner header like `فرق الشيعة — صفحة 1`
        if el.name == "h1" and "—" in t and "صفحة" in t:
            continue
        if not lines or lines[-1] != t:
            lines.append(t)

    text = "\n".join(lines).strip()
    if not text:
        text = container.get_text("\n", strip=True)
    return text, max_page_link


def _upsert_ab_book(db: Session, rec: dict[str, Any], ab_id: str) -> Book:
    sbid = f"ab:{ab_id}"
    title_ar = str(rec.get("title_ar") or sbid).strip()
    meta_block = _build_manifest_metadata(rec)
    meta_block["host"] = "ablibrary.net"
    meta_block["ab_id"] = ab_id
    source_url = f"https://ablibrary.net/book_content/b/{ab_id}/1?lang=ar"

    book = db.scalar(select(Book).where(Book.source_book_id == sbid))
    if book is None:
        book = Book(
            source_book_id=sbid,
            title_original=title_ar,
            title_normalised=normalise_arabic_persian(title_ar),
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
        book.title_original = title_ar
        book.title_normalised = normalise_arabic_persian(title_ar)
        book.source_url = source_url
        db.flush()
    return book


def stage_ab_book(
    db: Session,
    rec: dict[str, Any],
    *,
    workers: int = 6,
    delay_seconds: float = 0.08,
    commit_every: int = 50,
    refetch_existing: bool = False,
    db_lock: threading.Lock | None = None,
) -> AbBookStageReport:
    """Crawl and stage all pages for one AB Library book verbatim into `pages`."""
    if rec.get("chain_nodes_allowed_at_ingest", False):
        raise ValueError("Refusing AB book: chain_nodes_allowed_at_ingest must be false")
    if str(rec.get("action") or "").upper() in _DISALLOWED_ACTIONS:
        raise ValueError(f"Refusing AB book: action={rec.get('action')} is disallowed")

    ab_id = extract_ab_book_id(rec)
    sbid = f"ab:{ab_id}"
    report = AbBookStageReport(
        source_book_id=sbid,
        ab_id=ab_id,
        title_ar=str(rec.get("title_ar") or sbid),
    )

    def _with_lock(fn):
        if db_lock is None:
            return fn()
        with db_lock:
            return fn()

    def _init_book_and_vol() -> tuple[int, int, dict[int, bool]]:
        book = _upsert_ab_book(db, rec, ab_id)
        vol = db.scalar(
            select(Volume).where(Volume.book_id == book.id, Volume.volume_number == 1)
        )
        if vol is None:
            vol = Volume(
                book_id=book.id,
                volume_number=1,
                source_url=f"https://ablibrary.net/book_content/b/{ab_id}/1?lang=ar",
            )
            db.add(vol)
            db.flush()
        existing = {
            int(p): bool(t and t.strip())
            for p, t in db.execute(
                select(Page.page_number, Page.text_raw).where(
                    Page.book_id == book.id, Page.volume_number == 1
                )
            )
        }
        db.commit()
        return book.id, vol.id, existing

    book_id, vol_id, existing_pages = _with_lock(_init_book_and_vol)

    # 1. Fetch page 1 to discover total page count from pagination links
    url_p1 = f"https://ablibrary.net/book_content/b/{ab_id}/1?lang=ar"
    with httpx.Client(timeout=25.0, follow_redirects=True, headers=_AB_HEADERS) as cli:
        try:
            r1 = cli.get(url_p1)
        except Exception as exc:
            report.errors.append(f"Page 1 fetch failed: {exc}")
            return report
        if r1.status_code != 200:
            report.errors.append(f"HTTP {r1.status_code} on {url_p1}")
            return report
        text1, max_p = parse_ab_page_html(r1.text, ab_id)
        if max_p < 1:
            max_p = 1
        report.max_page_discovered = max_p

    # Upsert page 1 immediately if needed
    def _save_batch(batch: list[tuple[int, str, str, str]]) -> None:
        if not batch:
            return
        for pnum, txt, html, src_url in batch:
            checksum = hashlib.sha256((txt or html).encode("utf-8")).hexdigest()
            txt_norm = normalise_arabic_persian(txt) if txt else None
            row = db.scalar(
                select(Page).where(
                    Page.book_id == book_id,
                    Page.volume_number == 1,
                    Page.page_number == pnum,
                )
            )
            if row is None:
                db.add(
                    Page(
                        book_id=book_id,
                        volume_id=vol_id,
                        volume_number=1,
                        page_number=pnum,
                        text_raw=txt or None,
                        text_normalised=txt_norm,
                        html_raw=html,
                        source_url=src_url,
                        checksum=checksum,
                    )
                )
                report.pages_fetched += 1
            else:
                row.volume_id = vol_id
                row.text_raw = txt or None
                row.text_normalised = txt_norm
                row.html_raw = html
                row.source_url = src_url
                row.checksum = checksum
                report.pages_updated += 1
            if not txt:
                report.pages_empty += 1
        db.commit()

    if refetch_existing or not existing_pages.get(1, False):
        _with_lock(lambda: _save_batch([(1, text1, r1.text, url_p1)]))
    else:
        report.pages_existing += 1

    # 2. Fetch remaining pages concurrently with polite delay & retry
    todo = [
        p for p in range(2, report.max_page_discovered + 1)
        if refetch_existing or not existing_pages.get(p, False)
    ]
    report.pages_existing += (report.max_page_discovered - 1) - len(todo)

    if not todo:
        return report

    thread_local = threading.local()

    def _get_client() -> httpx.Client:
        cli = getattr(thread_local, "client", None)
        if cli is None:
            cli = httpx.Client(timeout=25.0, follow_redirects=True, headers=_AB_HEADERS)
            thread_local.client = cli
        return cli

    def _fetch_one(pnum: int) -> tuple[int, str | None, str | None, str, str | None]:
        url = f"https://ablibrary.net/book_content/b/{ab_id}/{pnum}?lang=ar"
        if delay_seconds > 0:
            time.sleep(delay_seconds)
        last_err: str | None = None
        for attempt in range(3):
            try:
                cli = _get_client()
                resp = cli.get(url)
                if resp.status_code == 200:
                    txt, _ = parse_ab_page_html(resp.text, ab_id)
                    return pnum, txt, resp.text, url, None
                if resp.status_code == 404:
                    return pnum, None, None, url, "HTTP 404"
                last_err = f"HTTP {resp.status_code}"
            except Exception as exc:
                last_err = str(exc)
                # Reset broken keep-alive client
                old = getattr(thread_local, "client", None)
                if old is not None:
                    try:
                        old.close()
                    except Exception:
                        pass
                    thread_local.client = None
            time.sleep(0.5 * (attempt + 1))
        return pnum, None, None, url, last_err

    pending: list[tuple[int, str, str, str]] = []
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = {pool.submit(_fetch_one, p): p for p in todo}
        for fut in as_completed(futures):
            pnum, txt, html, src_url, err = fut.result()
            if err is not None:
                report.errors.append(f"p{pnum}: {err}")
                continue
            pending.append((pnum, txt or "", html or "", src_url))
            if len(pending) >= commit_every:
                batch = pending[:]
                pending.clear()
                _with_lock(lambda b=batch: _save_batch(b))

    if pending:
        batch = pending[:]
        pending.clear()
        _with_lock(lambda b=batch: _save_batch(b))

    return report


def stage_ab_manifest_books(
    db: Session,
    *,
    manifest_path: str | Path | None = None,
    source_book_ids: list[str] | None = None,
    workers: int = 6,
    delay_seconds: float = 0.08,
    refetch_existing: bool = False,
) -> list[AbBookStageReport]:
    manifest = load_manifest(manifest_path or DEFAULT_MANIFEST_PATH)
    recs = select_ab_manifest_records(manifest, source_book_ids=source_book_ids)
    lock = threading.Lock()
    reports: list[AbBookStageReport] = []
    for rec in recs:
        rep = stage_ab_book(
            db,
            rec,
            workers=workers,
            delay_seconds=delay_seconds,
            refetch_existing=refetch_existing,
            db_lock=lock,
        )
        reports.append(rep)
    return reports
