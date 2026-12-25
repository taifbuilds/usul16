"""Manifest-driven verbatim staging crawler for Usul16 audit corpora.

Strictly enforces the Usul16 Blueprint & Manifest engineering rules:
- Loads `docs/corpus/Usul16-Manifest.json` and rejects `HARD_SKIP` / `HOLD`
  records from body fetching.
- Never constructs page 1 by string substitution: starts from `catalogue_url`
  and `observed_url`, enumerates all host units **including unit 0** (e.g.
  `10241/0/2`), and follows actual `next_page_url` links within each unit.
- Detects and rejects silent redirects to a different eShia book ID.
- Trusts manifest metadata (`title_ar`, `author_ah`, `role`, `action`,
  `digital_warning`, `graph_partition`, `trap`, `edition_note`) over eShia
  HTML bylines (preventing host misattributions such as `86765`).
- Enforces `chain_nodes_allowed_at_ingest: false`: writes ONLY to `books`,
  `volumes`, `pages`, and `crawl_logs` — zero writes to `hadiths`, `chains`,
  `chain_nodes`, `mention_resolutions`, or `persons`.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import re
import threading
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session

from eshia_research.config import Settings, get_settings
from eshia_research.crawler.client import AdaptiveThrottle, CrawlError, PoliteClient
from eshia_research.crawler.parser import (
    BOOK_ID_RE,
    extract_book_id,
    last_page_number,
    parse_page,
)
from eshia_research.models import Book, CrawlLog, Page, Volume
from eshia_research.normalise import normalise_arabic_persian

DEFAULT_MANIFEST_PATH = (
    Path(__file__).resolve().parents[3] / "docs" / "corpus" / "Usul16-Manifest.json"
)
_DISALLOWED_ACTIONS = frozenset({"HARD_SKIP", "HOLD"})


@dataclass
class BookStageReport:
    eshia_id: str
    title_ar: str
    units_discovered: list[int] = field(default_factory=list)
    pages_existing: int = 0
    pages_fetched: int = 0
    pages_updated: int = 0
    pages_image_only: int = 0
    redirect_rejections: int = 0
    errors: list[str] = field(default_factory=list)


def load_manifest(manifest_path: str | Path | None = None) -> dict[str, Any]:
    path = Path(manifest_path) if manifest_path else DEFAULT_MANIFEST_PATH
    return json.loads(path.read_text(encoding="utf-8"))


def load_manifest_records_by_eshia_id(
    manifest_path: str | Path | None = None,
) -> dict[str, dict[str, Any]]:
    path = Path(manifest_path) if manifest_path else DEFAULT_MANIFEST_PATH
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, dict[str, Any]] = {}
    for rec in data.get("records", []):
        eid = rec.get("eshia_id")
        if eid:
            out[str(eid)] = rec
        sbid = rec.get("source_book_id")
        if sbid:
            out[str(sbid)] = rec
        rid = rec.get("id")
        if rid and (str(rid).startswith("ab:") or str(rid).startswith("sayyari:")):
            out[str(rid)] = rec
    return out


def select_manifest_records(
    manifest: dict[str, Any],
    *,
    sprint: int | None = None,
    eshia_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    wanted_ids = set(eshia_ids) if eshia_ids else None
    out: list[dict[str, Any]] = []
    for rec in manifest.get("records", []):
        if sprint is not None and rec.get("sprint") != sprint:
            continue
        eid = rec.get("eshia_id")
        if wanted_ids is not None and str(eid) not in wanted_ids:
            continue
        if not eid:
            continue
        if rec.get("action") in _DISALLOWED_ACTIONS:
            continue
        if rec.get("fetch_scope") == "none":
            continue
        out.append(rec)
    return out


def discover_host_units(
    html: str, page_url: str, expected_eshia_id: str
) -> dict[int, list[tuple[int, str]]]:
    """Enumerate all host units (including unit 0) from volume selector & links."""
    soup = BeautifulSoup(html, "lxml")
    units: dict[int, list[tuple[int, str]]] = {}

    # 1. Inspect explicit volume selector options (captures unit 0, 1, 2, ...)
    sel = soup.find("select", id=re.compile("vol", re.I)) or soup.find(
        "select", attrs={"name": re.compile("vol", re.I)}
    )
    if sel is not None:
        for opt in sel.find_all("option"):
            val = (opt.get("value") or "").strip()
            if val.isdigit():
                units.setdefault(int(val), [])

    # 2. Inspect actual /<id>/<unit>/<page> links on the page
    for a in soup.find_all("a", href=True):
        m = BOOK_ID_RE.search(a["href"])
        if m and m.group(1) == expected_eshia_id and m.group(2) is not None and m.group(3) is not None:
            u = int(m.group(2))
            p = int(m.group(3))
            units.setdefault(u, []).append((p, urljoin(page_url, a["href"])))

    # 3. Record the current URL's own unit/page
    m_cur = BOOK_ID_RE.search(page_url)
    if m_cur and m_cur.group(1) == expected_eshia_id and m_cur.group(2) is not None and m_cur.group(3) is not None:
        units.setdefault(int(m_cur.group(2)), []).append((int(m_cur.group(3)), page_url))

    return units


def _build_manifest_metadata(rec: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": rec.get("id"),
        "eshia_id": rec.get("eshia_id"),
        "tier": rec.get("tier"),
        "sprint": rec.get("sprint"),
        "priority": rec.get("priority"),
        "title_ar": rec.get("title_ar"),
        "title_en": rec.get("title_en"),
        "author_ah": rec.get("author_ah"),
        "edition_note": rec.get("edition_note"),
        "printed_volumes": rec.get("printed_volumes"),
        "host_units": rec.get("host_units"),
        "catalogue_url": rec.get("catalogue_url"),
        "observed_url": rec.get("observed_url"),
        "comparison_url": rec.get("comparison_url"),
        "digital_warning": rec.get("digital_warning"),
        "role": rec.get("role"),
        "action": rec.get("action"),
        "fetch_scope": rec.get("fetch_scope"),
        "graph_partition": rec.get("graph_partition"),
        "chain_nodes_allowed_at_ingest": False,
        "eligible_after_review": bool(rec.get("eligible_after_review", False)),
        "trap": rec.get("trap"),
        "signal": rec.get("signal"),
        "review_required": bool(rec.get("review_required", True)),
    }


def _upsert_book_from_manifest(db: Session, rec: dict[str, Any]) -> Book:
    """Create or update Book row trusting manifest metadata over HTML bylines."""
    eid = str(rec["eshia_id"])
    title_ar = str(rec["title_ar"]).strip()
    meta_block = _build_manifest_metadata(rec)

    book = db.scalar(select(Book).where(Book.source_book_id == eid))
    if book is None:
        book = Book(
            source_book_id=eid,
            title_original=title_ar,
            title_normalised=normalise_arabic_persian(title_ar),
            source_url=rec["catalogue_url"],
            volume_count=rec.get("host_units"),
            metadata_json={"usul16_manifest": meta_block},
        )
        db.add(book)
        db.flush()
    else:
        existing_meta = dict(book.metadata_json or {})
        existing_meta["usul16_manifest"] = meta_block
        book.metadata_json = existing_meta
        # Trust manifest title over noisy catalogue/HTML title
        book.title_original = title_ar
        book.title_normalised = normalise_arabic_persian(title_ar)
        if rec.get("host_units") is not None:
            book.volume_count = rec.get("host_units")
        db.flush()
    return book


def _get_or_create_volume(db: Session, book: Book, unit: int, source_url: str) -> Volume:
    vol = db.scalar(
        select(Volume).where(Volume.book_id == book.id, Volume.volume_number == unit)
    )
    if vol is None:
        vol = Volume(book_id=book.id, volume_number=unit, source_url=source_url)
        db.add(vol)
        db.flush()
    return vol


def _verify_same_book_id(final_url: str, expected_eshia_id: str) -> bool:
    actual = extract_book_id(final_url)
    return actual == expected_eshia_id


def _upsert_page(
    db: Session,
    *,
    book: Book,
    vol: Volume,
    unit: int,
    page_num: int,
    text_raw: str | None,
    html_raw: str,
    source_url: str,
) -> str:
    """Insert or update one verbatim Page row. Returns 'inserted' or 'updated'."""
    checksum = hashlib.sha256((text_raw or html_raw).encode("utf-8")).hexdigest()
    text_norm = normalise_arabic_persian(text_raw) if text_raw else None

    existing = db.scalar(
        select(Page).where(
            Page.book_id == book.id,
            Page.volume_number == unit,
            Page.page_number == page_num,
        )
    )
    if existing is None:
        db.add(
            Page(
                book_id=book.id,
                volume_id=vol.id,
                volume_number=unit,
                page_number=page_num,
                text_raw=text_raw,
                text_normalised=text_norm,
                html_raw=html_raw,
                source_url=source_url,
                checksum=checksum,
            )
        )
        return "inserted"
    else:
        existing.volume_id = vol.id
        existing.text_raw = text_raw
        existing.text_normalised = text_norm
        existing.html_raw = html_raw
        existing.source_url = source_url
        existing.checksum = checksum
        return "updated"


def stage_manifest_book(
    db: Session,
    rec: dict[str, Any],
    client: PoliteClient,
    *,
    commit_every: int = 50,
    max_pages_per_unit: int = 2000,
    refetch_existing: bool = False,
    db_lock: threading.Lock | None = None,
) -> BookStageReport:
    """Discover all units (including unit 0) and stage verbatim pages for one book.

    Never writes to `hadiths`, `chains`, `chain_nodes`, or `mention_resolutions`.
    """
    eid = str(rec["eshia_id"])
    if rec.get("chain_nodes_allowed_at_ingest", False):
        raise ValueError(f"Refusing book {eid}: chain_nodes_allowed_at_ingest must be false")
    if rec.get("action") in _DISALLOWED_ACTIONS:
        raise ValueError(f"Refusing book {eid}: action={rec.get('action')} is disallowed")

    def _with_lock(fn):
        if db_lock is None:
            return fn()
        with db_lock:
            return fn()

    report = BookStageReport(eshia_id=eid, title_ar=str(rec["title_ar"]))
    book_id = _with_lock(lambda: (_upsert_book_from_manifest(db, rec).id))
    _with_lock(db.commit)

    # Check which (unit, page) pairs already have usable text_raw in DB
    existing_pages: dict[tuple[int, int], bool] = _with_lock(
        lambda: {
            (int(u), int(p)): bool(t and t.strip())
            for u, p, t in db.execute(
                select(Page.volume_number, Page.page_number, Page.text_raw).where(
                    Page.book_id == book_id, Page.volume_number.isnot(None)
                )
            )
        }
    )

    # 1. Start from catalogue_url AND observed_url (never fabricate /1/1)
    discovered_units: dict[int, list[tuple[int, str]]] = {}
    for entry_url in dict.fromkeys([rec["catalogue_url"], rec["observed_url"]]):
        try:
            resp = client.get(entry_url)
        except CrawlError as exc:
            report.errors.append(f"Entry fetch failed ({entry_url}): {exc}")
            continue
        final_url = str(resp.url)
        if not _verify_same_book_id(final_url, eid):
            report.redirect_rejections += 1
            report.errors.append(
                f"Silent redirect rejected: {entry_url} -> {final_url} (expected {eid})"
            )
            def _log_redir(u=entry_url, sc=resp.status_code, fu=final_url):
                db.add(
                    CrawlLog(
                        url=u,
                        status="redirect_rejected",
                        http_status=sc,
                        error=f"Redirected to {fu}",
                    )
                )
                db.commit()
            _with_lock(_log_redir)
            continue
        if resp.status_code != 200:
            report.errors.append(f"HTTP {resp.status_code} on {entry_url}")
            continue

        unit_map = discover_host_units(resp.text, final_url, eid)
        for u, links in unit_map.items():
            discovered_units.setdefault(u, []).extend(links)

    report.units_discovered = sorted(discovered_units.keys())
    if not report.units_discovered:
        report.errors.append(f"No host units discovered for {eid}")
        return report

    # 2. Walk every discovered unit (including unit 0!)
    pending_writes: list[tuple[int, int, str | None, str, str]] = []

    def _flush_pending(vol_id: int) -> None:
        if not pending_writes:
            return
        batch = list(pending_writes)
        pending_writes.clear()

        def _write_batch() -> None:
            book_obj = db.get(Book, book_id)
            vol_obj = db.get(Volume, vol_id)
            assert book_obj is not None and vol_obj is not None
            for u, pn, traw, hraw, surl in batch:
                act = _upsert_page(
                    db,
                    book=book_obj,
                    vol=vol_obj,
                    unit=u,
                    page_num=pn,
                    text_raw=traw,
                    html_raw=hraw,
                    source_url=surl,
                )
                if act == "inserted":
                    report.pages_fetched += 1
                else:
                    report.pages_updated += 1
            db.commit()

        _with_lock(_write_batch)

    for unit in report.units_discovered:
        candidates = discovered_units.get(unit, [])
        if candidates:
            obs_match = [url for _, url in candidates if url == rec["observed_url"]]
            start_url = obs_match[0] if obs_match else min(candidates, key=lambda item: item[0])[1]
        else:
            start_url = f"https://lib.eshia.ir/{eid}/{unit}/0"

        try:
            first_resp = client.get(start_url)
        except CrawlError as exc:
            report.errors.append(f"Unit {unit} entry failed ({start_url}): {exc}")
            continue
        first_final = str(first_resp.url)
        if not _verify_same_book_id(first_final, eid):
            report.redirect_rejections += 1
            report.errors.append(
                f"Unit {unit} redirect rejected: {start_url} -> {first_final}"
            )
            continue
        if first_resp.status_code != 200:
            report.errors.append(f"Unit {unit} HTTP {first_resp.status_code} on {start_url}")
            continue

        first_parsed = parse_page(first_resp.text, first_final)

        def _ensure_vol(u=unit, fu=first_final) -> int:
            b = db.get(Book, book_id)
            assert b is not None
            v = _get_or_create_volume(db, b, u, fu)
            db.commit()
            return v.id

        vol_id = _with_lock(_ensure_vol)
        lp = last_page_number(first_parsed)
        first_page_num = first_parsed.page_number if first_parsed.page_number is not None else 0

        if not refetch_existing and lp is not None and lp >= first_page_num:
            expected_range = range(first_page_num, lp + 1)
            missing_nums = [
                p for p in expected_range if not existing_pages.get((unit, p), False)
            ]
            if not missing_nums:
                report.pages_existing += len(expected_range)
                continue

        visited_urls: set[str] = set()
        current_url: str | None = first_final
        current_resp = first_resp
        steps = 0

        while current_url and steps < max_pages_per_unit:
            if current_url in visited_urls:
                break
            visited_urls.add(current_url)
            steps += 1

            if current_resp is None:
                try:
                    current_resp = client.get(current_url)
                except CrawlError as exc:
                    report.errors.append(f"Page fetch failed ({current_url}): {exc}")
                    break
                final_url = str(current_resp.url)
                if not _verify_same_book_id(final_url, eid):
                    report.redirect_rejections += 1
                    report.errors.append(
                        f"Page redirect rejected: {current_url} -> {final_url}"
                    )
                    break
                if current_resp.status_code != 200:
                    report.errors.append(
                        f"HTTP {current_resp.status_code} on {current_url}"
                    )
                    break
                current_url = final_url

            parsed = parse_page(current_resp.text, current_url)
            p_unit = parsed.volume_number if parsed.volume_number is not None else unit
            p_num = parsed.page_number
            if p_unit != unit or p_num is None:
                break

            if parsed.is_image_only:
                report.pages_image_only += 1

            already_has_text = existing_pages.get((unit, p_num), False)
            if refetch_existing or not already_has_text:
                pending_writes.append(
                    (unit, p_num, parsed.text, current_resp.text, current_url)
                )
                existing_pages[(unit, p_num)] = bool(parsed.text and parsed.text.strip())
                if len(pending_writes) >= commit_every:
                    _flush_pending(vol_id)
            else:
                report.pages_existing += 1

            next_url = parsed.next_page_url
            if not next_url:
                break
            m_next = BOOK_ID_RE.search(next_url)
            if (
                not m_next
                or m_next.group(1) != eid
                or m_next.group(2) is None
                or int(m_next.group(2)) != unit
            ):
                break
            next_page_num = int(m_next.group(3)) if m_next.group(3) is not None else None
            if (
                not refetch_existing
                and lp is not None
                and next_page_num is not None
                and existing_pages.get((unit, next_page_num), False)
            ):
                jump_to = next(
                    (
                        p
                        for p in range(next_page_num, lp + 1)
                        if not existing_pages.get((unit, p), False)
                    ),
                    None,
                )
                if jump_to is None:
                    report.pages_existing += max(0, lp - next_page_num + 1)
                    break
                report.pages_existing += jump_to - next_page_num
                current_url = f"https://lib.eshia.ir/{eid}/{unit}/{jump_to}"
                current_resp = None
                continue

            current_url = next_url
            current_resp = None

        _flush_pending(vol_id)

    return report


def stage_sprint(
    db: Session,
    *,
    sprint: int = 1,
    eshia_ids: list[str] | None = None,
    manifest_path: str | Path | None = None,
    delay_seconds: float = 0.2,
    concurrency: int = 3,
    refetch_existing: bool = False,
) -> list[BookStageReport]:
    """Run manifest-governed verbatim staging for all eligible books in `sprint`."""
    from eshia_research.db import SessionLocal

    manifest = load_manifest(manifest_path)
    records = select_manifest_records(manifest, sprint=sprint, eshia_ids=eshia_ids)
    base = get_settings()
    crawl_settings = Settings(
        **{
            **base.model_dump(),
            "crawl_delay_seconds": delay_seconds,
        }
    )
    throttle = AdaptiveThrottle(
        window=crawl_settings.crawl_throttle_window,
        error_threshold=crawl_settings.crawl_throttle_error_rate,
        cooldown_seconds=crawl_settings.crawl_throttle_cooldown_seconds,
    )
    if concurrency <= 1 or len(records) <= 1:
        reports: list[BookStageReport] = []
        with PoliteClient(settings=crawl_settings, throttle=throttle) as client:
            for rec in records:
                reports.append(
                    stage_manifest_book(
                        db, rec, client, refetch_existing=refetch_existing
                    )
                )
        return reports

    db_lock = threading.Lock()
    results_by_id: dict[str, BookStageReport] = {}

    def _run_one(rec: dict[str, Any]) -> BookStageReport:
        local_db = SessionLocal()
        try:
            with PoliteClient(settings=crawl_settings, throttle=throttle) as client:
                return stage_manifest_book(
                    local_db,
                    rec,
                    client,
                    refetch_existing=refetch_existing,
                    db_lock=db_lock,
                )
        finally:
            local_db.close()

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futs = {pool.submit(_run_one, rec): str(rec["eshia_id"]) for rec in records}
        for fut in as_completed(futs):
            eid = futs[fut]
            results_by_id[eid] = fut.result()

    return [results_by_id[str(rec["eshia_id"])] for rec in records]
