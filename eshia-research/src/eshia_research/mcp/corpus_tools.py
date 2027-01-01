"""Corpus directory, single-report inspection and chain-name lookup.

What an outside client cannot get without SQL: which books are held, any one
report by whatever id another tool printed, and any name that stands in a chain.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, selectinload

from eshia_research.corpus import (
    BIHAR_DAR_IHYA_SOURCE_BOOK_ID,
    CANONICAL_FOUR_BOOK_SOURCE_IDS,
    STAGED_AUDIT_SOURCE_BOOK_IDS,
    SUNNI_RIJAL_SOURCE_BOOK_IDS,
    book_slug,
)
from eshia_research.effective_reports import is_retired_hadith, resolve_retired_uid_redirect
from eshia_research.mcp.audit import (
    _attribution_metadata,
    _get_manifest_index,
    _manifest_for_book,
    _sqlite_db_cache_key,
    get_hadith_dossier,
    quarantined_source_book_ids,
)
from eshia_research.models import (
    Book,
    BookAuthor,
    Chain,
    ChainName,
    Hadith,
    HadithSplitReview,
    Page,
    Person,
    StagedChain,
    StagedReport,
)
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.report_groups import (
    COLLECTION_DEATH_AH,
    ReportItem,
    classify_book_stratum,
    find_parallels,
    load_report_items,
)
from eshia_research.report_identity import format_staged_uid
from eshia_research.rijal.chain_register import register_keys
from eshia_research.stage2_extract import COMPILER_DEATH_AH
from eshia_research.topic_census import (
    _REJECTED_HADITH_STATUS,
    compute_corpus_coverage_summary,
    infer_attributed_speaker,
)

MUJAM_SOURCE_BOOK_ID = "14036"

# The ids an outside client needs most, under the names it will know them by.
KEY_BOOKS: dict[str, str] = {
    "11005": "al-Kafi",
    "11021": "Man la yahduruhu al-Faqih",
    "10083": "Tahdhib al-Ahkam",
    "11002": "al-Istibsar",
    "11025": "Wasa'il al-Shi'a",
    "11015": "Mustadrak al-Wasa'il",
    "10565": "Jami' Ahadith al-Shi'a",
    "71660": "al-Wafi",
    "71860": "Bihar al-Anwar",
    "71664": "al-Burhan",
    "12024": "Nur al-Thaqalayn",
    "71405": "Ithbat al-Hudat",
    "27045": "Kamal al-Din",
    "15084": "al-Ghayba (al-Tusi)",
    "15220": "al-Ghayba (al-Nu'mani)",
    "15136": "Basa'ir al-Darajat",
    "86022": "al-Usul al-Sittat 'Ashar",
    "14032": "'Uyun Akhbar al-Rida",
    "15046": "al-Tawhid (al-Saduq)",
    "10419": "Nahj al-Balagha",
    "15224": "Kitab Sulaym b. Qays",
    "10412": "al-Ihtijaj",
    "12013": "Tafsir al-'Ayyashi",
    "14028": "Rijal al-Najashi",
    "12146": "Rijal al-Tusi",
    "14010": "al-Fihrist (al-Tusi)",
    "10241": "Ikhtiyar Ma'rifat al-Rijal (al-Kashshi)",
    "14022": "Khulasat al-Aqwal (al-Hilli)",
    "14036": "Mu'jam Rijal al-Hadith (al-Khu'i)",
    "12156": "Mustadrakat 'Ilm Rijal al-Hadith (al-Namazi)",
}

_DIRECTORY_CACHE: dict[tuple[str, int, int], dict[str, Any]] = {}


def _latin(text: str | None) -> str:
    """Latin letters only, so that «Baṣāʾir», "Basa'ir" and "basair" compare equal."""
    return re.sub(r"[^a-z0-9 ]", "", unicodedata.normalize("NFD", text or "").lower())


def _book_notes(book: Book) -> dict[str, Any]:
    """Whose book it is and how far its text and attribution can be relied on."""
    sbid = book.source_book_id
    manifest = _manifest_for_book(book)
    notes = _attribution_metadata(sbid, manifest) if manifest else {}
    return {
        "source_book_id": sbid,
        "title_ar": manifest.get("title_ar") or book.title_original,
        "title_latin": KEY_BOOKS.get(sbid),
        "title_en": manifest.get("title_en"),
        "author_ar": ", ".join(author.name_original for author in book.authors) or None,
        "author_and_death": manifest.get("author_ah"),
        "compiler_death_ah": COMPILER_DEATH_AH.get(sbid) or COLLECTION_DEATH_AH.get(sbid),
        "action": "QUARANTINE" if sbid in quarantined_source_book_ids() else manifest.get("action"),
        "digital_warning": manifest.get("digital_warning"),
        "attribution_status": notes.get("attribution_status"),
        "trap": manifest.get("trap"),
        "source_url": book.source_url,
    }


def _build_directory(db: Session) -> dict[str, Any]:
    def counts(stmt) -> dict[str, int]:
        return {str(key): int(count) for key, count in db.execute(stmt)}

    kept = func.coalesce(Hadith.review_status, "") != _REJECTED_HADITH_STATUS
    hadiths = counts(
        select(Book.source_book_id, func.count(Hadith.id)).join(Hadith, Hadith.book_id == Book.id).where(kept).group_by(Book.id)
    )
    hadith_chains = counts(
        select(Book.source_book_id, func.count(Chain.id))
        .join(Hadith, Hadith.book_id == Book.id)
        .join(Chain, Chain.hadith_id == Hadith.id)
        .where(kept)
        .group_by(Book.id)
    )
    staged: dict[str, int] = {}
    tiers: dict[str, str] = {}
    for sbid, tier, count in db.execute(
        select(StagedReport.source_book_id, StagedReport.tier, func.count()).group_by(
            StagedReport.source_book_id, StagedReport.tier
        )
    ):
        staged[sbid] = staged.get(sbid, 0) + count
        tiers[sbid] = tier
    staged_chains = counts(
        select(StagedReport.source_book_id, func.count(StagedChain.id))
        .join(StagedChain, StagedChain.staged_report_id == StagedReport.id)
        .group_by(StagedReport.source_book_id)
    )
    pages = {int(key): int(count) for key, count in db.execute(select(Page.book_id, func.count()).group_by(Page.book_id))}

    reports = {**staged, **hadiths}
    chains = {**staged_chains, **hadith_chains}
    reference = {*STAGED_AUDIT_SOURCE_BOOK_IDS, *_get_manifest_index(), MUJAM_SOURCE_BOOK_ID, *SUNNI_RIJAL_SOURCE_BOOK_IDS}
    books: list[dict[str, Any]] = []
    for book in db.scalars(
        select(Book).options(selectinload(Book.author_links).joinedload(BookAuthor.author)).where(Book.source_book_id.in_(reference | set(reports)))
    ):
        sbid = book.source_book_id
        split = sbid in reports
        if not split and book.id not in pages:
            continue
        if sbid in CANONICAL_FOUR_BOOK_SOURCE_IDS:
            tier = "four_books"
        elif sbid == BIHAR_DAR_IHYA_SOURCE_BOOK_ID:
            tier = "collection"
        elif sbid in SUNNI_RIJAL_SOURCE_BOOK_IDS:
            tier = "sunni_rijal"
        elif sbid == MUJAM_SOURCE_BOOK_ID:
            tier = "1A"
        else:
            tier = tiers.get(sbid) or _manifest_for_book(book).get("tier")
        books.append(
            {
                **_book_notes(book),
                "tier": tier,
                "stratum": classify_book_stratum(sbid, tier) if split else "reference",
                "report_count": reports.get(sbid, 0),
                "chain_count": chains.get(sbid, 0),
                "page_count": pages.get(book.id, 0),
            }
        )
    order = {"four_books": 0, "stage2_primary": 1, "secondary_collection": 2, "reference": 3}
    books.sort(key=lambda b: (order.get(b["stratum"], 4), b["compiler_death_ah"] or 9999, b["source_book_id"]))
    coverage = compute_corpus_coverage_summary(db)
    rejected = int(db.scalar(select(func.count(Hadith.id)).where(~kept)) or 0)
    summary = {
        "split_hadith_books": coverage["total_split_hadith_books"],
        "split_reports": coverage["total_split_reports"] + rejected,
        "rejected_fragments": rejected,
        "searchable_reports": coverage["total_split_reports"],
        "strata": {
            key: coverage[key]
            for key in ("four_books", "stage2_early_primary", "bihar_al_anwar", "other_split_collections")
        },
        "parsed_chains": sum(chains.values()),
        "pages": sum(pages.values()),
        "books_with_pages": len(pages),
        "registered_chain_names": int(db.scalar(select(func.count(ChainName.id))) or 0),
        "persons": int(db.scalar(select(func.count(Person.id))) or 0),
    }
    return {"summary": summary, "books": books}


def _directory(db: Session) -> dict[str, Any]:
    key = _sqlite_db_cache_key(db)
    if key is None:
        return _build_directory(db)
    if key not in _DIRECTORY_CACHE:
        built = _build_directory(db)
        _DIRECTORY_CACHE.clear()
        _DIRECTORY_CACHE[key] = built
    return _DIRECTORY_CACHE[key]


def list_corpus_books(
    db: Session,
    *,
    tier: str | None = None,
    query: str | None = None,
    split_only: bool = False,
    include_quarantined: bool = True,
) -> dict[str, Any]:
    """The whole-corpus totals, and every held book that passes the filters."""
    directory = _directory(db)
    wanted_tier = re.sub(r"^tier\s*", "", (tier or "").strip().lower())
    known = {str(book[key]).lower() for book in directory["books"] for key in ("tier", "stratum")}
    if wanted_tier and wanted_tier not in known:
        return {"status": "error", "error": f"Unknown tier {tier!r}. Use one of: {', '.join(sorted(known))}."}
    arabic, latin = normalise_arabic_persian(query or ""), _latin(query).strip()

    def matches(book: dict[str, Any]) -> bool:
        if wanted_tier and wanted_tier not in (str(book["tier"]).lower(), book["stratum"]):
            return False
        if (split_only and book["stratum"] == "reference") or (
            not include_quarantined and book["action"] == "QUARANTINE"
        ):
            return False
        if not arabic:
            return True
        return (
            arabic == book["source_book_id"]
            or arabic in normalise_arabic_persian(f"{book['title_ar']} {book['author_ar'] or ''}")
            or bool(latin and any(latin in _latin(book[key]) for key in ("title_latin", "title_en", "author_and_death")))
        )

    books = [book for book in directory["books"] if matches(book)]
    return {"status": "ok", "corpus_summary": directory["summary"], "count": len(books), "books": books}


# --- One report -----------------------------------------------------------------------

_SHORT_PREFIX = {"K": "11005", "F": "11021", "T": "10083", "I": "11002", "B": BIHAR_DAR_IHYA_SOURCE_BOOK_ID}
_STAGED_UID_RE = re.compile(r"(?:staged|collection)[:-](?:([^:]+(?::[^:]+)?):\d+:\d+:)?(\d+)", re.I)


def _load_item(db: Session, uid: str) -> ReportItem | None:
    """The report any tool's id points to: a public id, a staged uid, or their short forms."""
    uid = uid.strip()
    if match := _STAGED_UID_RE.fullmatch(uid):
        items = load_report_items(db, staged_report_ids=[int(match[2])])
        # A wrong book with a right number is a garbled id, not this report.
        return next((item for item in items if match[1] in (None, item.source_book_id)), None)
    if match := re.fullmatch(r"[Ss]?(\d+)", uid):
        return next(iter(load_report_items(db, staged_report_ids=[int(match[1])])), None)
    if match := re.fullmatch(r"([KFTIBkftib])(\d+)", uid):
        uid = f"{book_slug(_SHORT_PREFIX[match[1].upper()])}-{match[2]}"
    hadith_id = db.scalar(select(Hadith.id).where(Hadith.public_id == uid.lower()))
    return next(iter(load_report_items(db, hadith_ids=[hadith_id])), None) if hadith_id else None


def _person_line(person: Person) -> dict[str, Any]:
    return {
        "person_id": person.id,
        "canonical_name_ar": person.canonical_name_ar,
        "kind": person.kind,
        "origin": person.origin,
    }


def _persons(db: Session, ids: set[int]) -> dict[int, dict[str, Any]]:
    return {person.id: _person_line(person) for person in db.scalars(select(Person).where(Person.id.in_(ids)))}


def _staged_chains(db: Session, staged_report_id: int) -> list[dict[str, Any]]:
    chains = list(
        db.scalars(
            select(StagedChain)
            .options(selectinload(StagedChain.nodes))
            .where(StagedChain.staged_report_id == staged_report_id)
            .order_by(StagedChain.chain_index)
        )
    )
    nodes = [node for chain in chains for node in chain.nodes]
    keys = {node.id: register_keys(node.surface_norm) for node in nodes if not node.is_gap}
    names = {
        row.name_norm: row
        for row in db.scalars(select(ChainName).where(ChainName.name_norm.in_({k for ks in keys.values() for k in ks})))
    }
    registered = {at: next((names[key] for key in ks if key in names), None) for at, ks in keys.items()}
    persons = _persons(
        db,
        {node.resolved_person_id for node in nodes if node.resolved_person_id}
        | {row.person_id for row in registered.values() if row and row.person_id},
    )

    def link(node) -> dict[str, Any]:
        row = registered.get(node.id)
        return {
            "position": node.position,
            "surface_form": node.surface_form,
            "transmission_mode": node.transmission_mode,
            "is_gap": node.is_gap,
            "gap_kind": node.gap_kind,
            "resolution_status": node.resolution_status,
            "resolved_person": persons.get(node.resolved_person_id),
            "candidate_person_ids": node.candidate_person_ids_json or [],
            "name_register": {
                "name_norm": row.name_norm,
                "status": row.status,
                "person": persons.get(row.person_id),
                "candidate_person_ids": row.candidate_person_ids_json or [],
            }
            if row
            else None,
        }

    return [
        {
            "chain_index": chain.chain_index,
            "isnad_raw": chain.isnad_raw,
            "opening_type": chain.opening_type,
            "has_explicit_gap": chain.has_explicit_gap,
            "gap_markers": chain.gap_markers_json or [],
            "nodes": [link(node) for node in sorted(chain.nodes, key=lambda node: node.position)],
        }
        for chain in chains
    ]


def _parallels(db: Session, item: ReportItem) -> dict[str, Any]:
    group = find_parallels(db, item)

    def line(other: ReportItem) -> dict[str, Any]:
        return {
            "uid": other.uid,
            "source_book_id": other.source_book_id,
            "book_title_ar": other.book_title_ar,
            "compiler_death_ah": other.compiler_death_ah,
            "volume": other.volume,
            "page": other.page,
            "report_number": other.report_number,
            "chapter": other.chapter,
            "source_url": other.source_url,
        }

    primary = [
        {**line(other), "isnad_raw": other.isnad_raw, "matn_raw": other.matn_raw}
        for other in group.primary_witnesses
        if other.uid != item.uid
    ]
    requotes = [line(other) for other in group.secondary_citations if other.uid != item.uid]

    variant_alignment: dict[str, Any] | None = None
    if len(group.primary_witnesses) >= 2:
        from eshia_research.scholarly_reasoning import align_parallel_isnads
        from eshia_research.witness_ledger import compute_witness_ledger

        all_p_uids = [pw.uid for pw in group.primary_witnesses[:12]]
        led_cons = compute_witness_ledger(db, witness_ids=all_p_uids, mode="conservative")
        led_mp = compute_witness_ledger(db, witness_ids=all_p_uids, mode="most_probable")
        if led_cons.get("status") == "ok":
            mp_map = {w["witness_uid"]: w for w in led_mp.get("witnesses", [])}
            enriched = []
            for w in led_cons.get("witnesses", []):
                w_mp = mp_map.get(w["witness_uid"], w)
                mp_links = w_mp.get("non_masum_links") or []
                m_links = [
                    {
                        **lnk,
                        "cluster_root_person_id": lnk.get("cluster_root_person_id")
                        or (mp_links[idx].get("cluster_root_person_id") if idx < len(mp_links) else None),
                        "canonical_name_ar": lnk.get("canonical_name_ar")
                        or (mp_links[idx].get("canonical_name_ar") if idx < len(mp_links) else None),
                    }
                    for idx, lnk in enumerate(w.get("non_masum_links") or [])
                ]
                enriched.append({**w, "non_masum_links": m_links})
            variant_alignment = align_parallel_isnads(enriched)

    return {
        "origin_class": group.origin_class,
        "earliest_witness_uid": group.canonical_head.uid,
        "all_primary_witness_uids": [pw.uid for pw in group.primary_witnesses],
        "other_primary_witness_count": len(primary),
        "other_primary_witnesses": primary,
        "isnad_variant_alignment": variant_alignment,
        "secondary_requote_count": len(requotes),
        "secondary_requotes": requotes,
        "sources_cited_by_compendia": group.cited_sources,
        "match_methods": group.match_methods,
        "caveat": (
            "Matched on wording. Shared wording does not make two reports independent, and "
            "secondary re-quotes are never additional witnesses."
        ),
    }


def _resolve_retired_hadith_lookup(db: Session, uid: str) -> Hadith | None:
    cand = uid.strip()
    if match := re.fullmatch(r"([KFTIBkftib])(\d+)", cand):
        cand = f"{book_slug(_SHORT_PREFIX[match[1].upper()])}-{match[2]}"
    h = db.scalar(select(Hadith).where(Hadith.public_id == cand.lower()))
    if h is None:
        return None
    sr = db.scalar(select(HadithSplitReview).where(HadithSplitReview.hadith_id == h.id))
    return h if is_retired_hadith(h, sr) else None


def report_links(db: Session, public_id: str) -> dict[str, Any]:
    """`lineage_summary` and `context_assertions` of a report, each only where rows exist."""
    # The API module imports this package, so it is loaded on use.
    from eshia_research.api.routes_books import (
        _context_assertions,
        _lineage_peers,
        _lineage_summary,
    )

    links: dict[str, Any] = {}
    if peers := _lineage_peers(db, [public_id]).get(public_id):
        links["lineage_summary"] = _lineage_summary(peers, []).model_dump(mode="json")
    if assertions := _context_assertions(db, public_id):
        links["context_assertions"] = [
            {"chain_number": chain_number, **assertion.model_dump(mode="json")}
            for chain_number, assertion in assertions
        ]
    return links


def get_report_detail(db: Session, uid: str, *, find_parallel_reports: bool = True) -> dict[str, Any]:
    """Everything held on one report, whichever table and book it stands in."""
    item = _load_item(db, uid)
    if item is None:
        retired_h = _resolve_retired_hadith_lookup(db, uid)
        if retired_h is not None:
            sr = db.scalar(select(HadithSplitReview).where(HadithSplitReview.hadith_id == retired_h.id))
            tombstone = resolve_retired_uid_redirect(db, retired_h, sr)
            book = db.get(Book, retired_h.book_id)
            return {
                "status": "ok",
                "uid": retired_h.public_id,
                "is_retired_fragment": True,
                "redirect_uid": tombstone["redirect_uid"],
                "tombstone": tombstone,
                "stratum": "editorial_or_supplement",
                "attributed_speaker": "Not applicable (retired non-hadith fragment)",
                "book": _book_notes(book) if book else None,
                "dossier": get_hadith_dossier(db, retired_h.public_id),
                "parallels": None,
            }
        return {
            "status": "not_found",
            "uid": uid,
            "accepted_uid_forms": [
                "alkafi-858",
                "bihar-123",
                "staged:27045:2:516:106253",
                "collection:11025:21:5:159204",
                "S106253",
                "K858",
            ],
        }
    book = db.scalar(select(Book).where(Book.source_book_id == item.source_book_id))
    result: dict[str, Any] = {
        "status": "ok",
        "uid": item.uid,
        "stratum": item.stratum,
        "attributed_speaker": infer_attributed_speaker(item.isnad_raw, item.matn_raw)["speaker_label"],
        "book": _book_notes(book) if book else {"source_book_id": item.source_book_id},
    }
    staged_id = item.extra.get("staged_report_id")
    if staged_id is None:
        result["dossier"] = get_hadith_dossier(db, item.uid)
    else:
        from eshia_research.discourse_layers import segment_hadith_discourse

        report = db.get(StagedReport, staged_id)
        seg = segment_hadith_discourse(report.source_book_id, report.matn_raw or "")
        clean_matn = seg["transmitted_matn_raw"] if seg["has_inline_compiler_commentary"] else report.matn_raw
        rep_payload: dict[str, Any] = {
            "tier": report.tier,
            "layer": report.layer,
            "report_number": report.report_number,
            "chapter": item.chapter,
            "volume": report.volume,
            "start_page": report.start_page,
            "end_page": report.end_page,
            "source_url": report.source_url,
            "isnad_raw": report.isnad_raw,
            "matn_raw": clean_matn,
            "compiler_note": item.extra.get("compiler_note"),
            "parser_confidence": report.parser_confidence,
        }
        if seg["has_inline_compiler_commentary"]:
            rep_payload["printed_matn_with_compiler_raw"] = report.matn_raw
            rep_payload["compiler_commentary"] = seg["compiler_commentary"]
            rep_payload["discourse_spans"] = seg["leaf_spans"]
        if report.parser_confidence is not None and report.parser_confidence <= 0.35:
            rep_payload["low_parser_confidence_warning"] = (
                f"Low parser confidence ({report.parser_confidence:.2f}): unsplit or weakly bounded "
                "compendium entry; verify inline citations and text boundaries against the printed page."
            )
        result["report"] = rep_payload
        result["chains"] = _staged_chains(db, staged_id)
    result |= report_links(db, item.uid if staged_id is None else format_staged_uid(staged_id))
    if find_parallel_reports:
        result["parallels"] = _parallels(db, item)
    return result


# --- Chain names ----------------------------------------------------------------------

NAME_STATUS_MEANINGS = {
    "identified": "One described narrator; see `person`.",
    "shared": "Several described narrators bear this name; the chain neighbours decide between `candidate_persons`.",
    "imam": "One of the Fourteen Infallibles.",
    "possible_match": "A likely but unproven narrator; see `candidate_persons`.",
    "probable_spelling_variant": "Probably a misspelling of the narrator in `candidate_persons`.",
    "variant": "Another form of a commoner name that no held dictionary describes.",
    "sunni_books": "Described only in the Sunni biographical dictionaries.",
    "unlisted": "Narrates in chains, but no held dictionary describes him.",
    "not_a_name": "Chain text that is not a full name.",
}
_PERSONS_SHOWN = 12


def lookup_chain_name(db: Session, name: str, *, limit: int = 15) -> dict[str, Any]:
    """Names of the chain register equal to `name`, then names that contain it."""
    keys = register_keys(name)
    if not keys:
        return {"status": "error", "error": "Provide a narrator name in Arabic script."}

    # Editions print the final ة also as ه.
    def folded(text: str) -> str:
        return text.replace("ة", "ه")

    column = func.replace(ChainName.name_norm, "ة", "ه")
    contains = column.contains(folded(keys[-1]), autoescape=True)
    mentions = ChainName.mentions_four_books + ChainName.mentions_bihar + ChainName.mentions_other_books
    found = ChainName.name_norm.in_(keys) | contains
    rank = case((ChainName.name_norm.in_(keys), 0), (column == folded(keys[-1]), 1), else_=2)
    rows = list(
        db.scalars(
            select(ChainName)
            .where(found)
            .order_by(rank, ChainName.status == "not_a_name", mentions.desc(), ChainName.id)
            .limit(max(1, min(limit, 50)))
        )
    )
    total = int(db.scalar(select(func.count(ChainName.id)).where(found)) or 0)
    shown = {row.id: (row.candidate_person_ids_json or [])[:_PERSONS_SHOWN] for row in rows}
    persons = _persons(db, {pid for ids in shown.values() for pid in ids} | {r.person_id for r in rows if r.person_id})
    return {
        "status": "ok" if rows else "not_found",
        "query": name,
        "query_normalised": keys[-1],
        "total_matches": total,
        "count": len(rows),
        "names": [
            {
                "name_norm": row.name_norm,
                "match": "exact" if folded(row.name_norm) in map(folded, keys) else "contains",
                "status": row.status,
                "person": persons.get(row.person_id),
                "candidate_person_count": len(row.candidate_person_ids_json or []),
                "candidate_persons": [persons[pid] for pid in shown[row.id] if pid in persons],
                "mentions_four_books": row.mentions_four_books,
                "mentions_bihar": row.mentions_bihar,
                "mentions_other_books": row.mentions_other_books,
                "profile": row.profile_json or {},
            }
            for row in rows
        ],
        "status_meanings": {s: m for s, m in NAME_STATUS_MEANINGS.items() if any(row.status == s for row in rows)},
    }
