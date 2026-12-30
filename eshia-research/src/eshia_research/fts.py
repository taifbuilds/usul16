"""SQLite FTS5 indexing and query helpers over normalised Arabic text.

Provides three rebuildable virtual tables:
- `hadiths_fts`: non-rejected hadiths (`isnad_norm`, `matn_norm`, `section_norm`)
- `commentaries_fts`: all commentary passages (`report_norm`, `commentary_norm`)
- `pages_fts`: all pages with text (`text_norm`), covering both public works and
  staged audit/reference books (Sprint 1 Tier 1A/1D, Mu'jam, etc.)

All query helpers gracefully detect whether the FTS5 tables exist so in-memory
unit tests without FTS5 still work via SQL fallback, while the real research DB
executes instant indexed `MATCH` queries (including under strictly read-only
`mode=ro` + `PRAGMA query_only = ON` MCP sessions).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import itertools
import re

from sqlalchemy import text
from sqlalchemy.orm import Session

from eshia_research.normalise import normalise_arabic_persian

FTS_HADITHS_TABLE = "hadiths_fts"
FTS_COMMENTARIES_TABLE = "commentaries_fts"
FTS_PAGES_TABLE = "pages_fts"
FTS_STAGED_REPORTS_TABLE = "staged_reports_fts"
ALL_FTS_TABLES = (FTS_HADITHS_TABLE, FTS_COMMENTARIES_TABLE, FTS_PAGES_TABLE)

_TOKEN_RE = re.compile(r"[\w\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff]+", re.UNICODE)
_ARABIC_WORD_RE = re.compile(r"^[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff]+$")
_REJECTED_HADITH_STATUS = "rejected_non_hadith_fragment"
_MAX_PHRASE_WAW_BRANCHES = 4  # at most 2^4 = 16 exact FTS5 phrase branches
_HIGH_PRIORITY_WAW_PREFIXES = (
    "وال",
    "ولم",
    "ولا",
    "وما",
    "وقد",
    "وهو",
    "وهی",
    "وهم",
    "وان",
    "وقال",
    "وکان",
    "وفی",
    "ومن",
    "وعن",
    "وعلی",
)
_AL_FUNCTION_WORDS = frozenset(
    {
        "الله",
        "الذی",
        "التی",
        "الذین",
        "اللاتی",
        "اللائی",
        "اللذان",
        "اللتان",
        "الیوم",
        "الان",
    }
)


def _expand_definite_proclitics(tok: str) -> tuple[str, ...]:
    """Expand an Arabic `الـ` definite noun (`len >= 5`) across attached proclitics `و/ف/ب/ك/ل`.

    SQLite FTS5 `unicode61` indexes `بالبداء`, `والبداء`, `فالبداء`, `كالبداء`,
    and `للبداء` as distinct tokens from `البداء`. Used only for non-phrase
    keyword/topic queries (`phrase=False`) so verbatim `phrase=True` remains strict.
    """
    if not _ARABIC_WORD_RE.match(tok):
        return (tok,)
    base: str | None = None
    if len(tok) >= 5 and tok.startswith("ال") and tok not in _AL_FUNCTION_WORDS:
        base = tok
    elif (
        len(tok) >= 6
        and tok[0] in ("و", "ف", "ب", "ک")
        and tok[1:3] == "ال"
        and tok[1:] not in _AL_FUNCTION_WORDS
    ):
        base = tok[1:]
    elif len(tok) >= 5 and tok.startswith("لل") and ("ال" + tok[2:]) not in _AL_FUNCTION_WORDS:
        base = "ال" + tok[2:]

    if base is None:
        return (tok,)
    stem = base[2:]
    candidates = (base, f"و{base}", f"ف{base}", f"ب{base}", f"ک{base}", f"لل{stem}")
    return tuple(dict.fromkeys((tok, *candidates)))


@dataclass
class FtsBuildStats:
    hadiths_indexed: int = 0
    commentaries_indexed: int = 0
    pages_indexed: int = 0
    staged_reports_indexed: int = 0


def is_sqlite(db: Session) -> bool:
    bind = db.get_bind()
    return bind is not None and bind.dialect.name == "sqlite"


def fts_table_exists(db: Session, table_name: str) -> bool:
    if not is_sqlite(db):
        return False
    row = db.execute(
        text(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = :name LIMIT 1"
        ),
        {"name": table_name},
    ).first()
    return row is not None


def tokenize_fts_query(raw_query: str) -> list[str]:
    norm = normalise_arabic_persian(raw_query.strip())
    if not norm:
        return []
    return [tok for tok in _TOKEN_RE.findall(norm) if tok]


def _build_conjunction_units(safe_tokens: list[str]) -> list[tuple[tuple[str, ...], int]]:
    """Group query tokens into conjunction-invariant units `(variants, priority)`.

    Arabic editions split `و` inconsistently (`وَ ابْنُهُ` -> tokens `"و"`, `"ابنه"`
    vs `وابنه` -> token `"وابنه"`). Canonicalising both inputs to the exact same
    unit `("وابنه", "و ابنه")` guarantees identical FTS5 recall whether the caller
    or the edition wrote a space after `و`.
    """
    units: list[tuple[tuple[str, ...], int]] = []
    i = 0
    n = len(safe_tokens)
    while i < n:
        tok = safe_tokens[i]
        if (
            tok == "و"
            and i + 1 < n
            and len(safe_tokens[i + 1]) >= 2
            and safe_tokens[i + 1] != "و"
            and _ARABIC_WORD_RE.match(safe_tokens[i + 1])
        ):
            nxt = safe_tokens[i + 1]
            units.append(((f"و{nxt}", f"و {nxt}"), 0))
            i += 2
            continue
        if len(tok) >= 3 and tok.startswith("و") and _ARABIC_WORD_RE.match(tok):
            rest = tok[1:]
            prio = 1 if tok.startswith(_HIGH_PRIORITY_WAW_PREFIXES) else 2
            units.append(((tok, f"و {rest}"), prio))
            i += 1
            continue
        units.append(((tok,), 9))
        i += 1
    return units


def build_fts_match_expression(
    raw_query: str,
    *,
    phrase: bool = False,
    column: str | None = None,
) -> str:
    """Turn raw Arabic/mixed text into a safe, conjunction-invariant FTS5 MATCH expression."""
    tokens = tokenize_fts_query(raw_query)
    if not tokens:
        return ""
    safe_tokens = [tok.replace('"', "") for tok in tokens if tok.replace('"', "")]
    if not safe_tokens:
        return ""

    units_with_prio = _build_conjunction_units(safe_tokens)
    if not units_with_prio:
        return ""

    if not phrase:
        units_with_prio = [
            (_expand_definite_proclitics(variants[0]), prio)
            if len(variants) == 1
            else (variants, prio)
            for variants, prio in units_with_prio
        ]

    if len(units_with_prio) == 1:
        variants = units_with_prio[0][0]
        expr = (
            f'"{variants[0]}"'
            if len(variants) == 1
            else "(" + " OR ".join(f'"{v}"' for v in variants) + ")"
        )
    elif phrase:
        multi_indices = [
            idx for idx, (variants, _) in enumerate(units_with_prio) if len(variants) > 1
        ]
        if len(multi_indices) > _MAX_PHRASE_WAW_BRANCHES:
            # Keep the highest-priority conjunction positions bounded to 2^4 = 16 branches
            ranked = sorted(multi_indices, key=lambda idx: (units_with_prio[idx][1], idx))
            keep = set(ranked[:_MAX_PHRASE_WAW_BRANCHES])
            unit_variants = [
                variants if (idx in keep or len(variants) == 1) else (variants[0],)
                for idx, (variants, _) in enumerate(units_with_prio)
            ]
        else:
            unit_variants = [variants for variants, _ in units_with_prio]
        branches = [
            f'"{" ".join(combo)}"' for combo in itertools.product(*unit_variants)
        ]
        expr = branches[0] if len(branches) == 1 else " OR ".join(branches)
    else:
        parts = [
            f'"{variants[0]}"'
            if len(variants) == 1
            else "(" + " OR ".join(f'"{v}"' for v in variants) + ")"
            for variants, _ in units_with_prio
        ]
        expr = " AND ".join(parts)
    return f"{column} : ({expr})" if column else expr


def _register_sqlite_norm_udf(db: Session) -> bool:
    """Register `norm_ar` and discourse-layer UDFs on the underlying SQLite connection."""
    try:
        raw_conn = db.connection().connection.dbapi_connection
        if raw_conn is not None and hasattr(raw_conn, "create_function"):
            from eshia_research.discourse_layers import (
                extract_compiler_commentary_norm,
                extract_transmitted_matn_norm,
            )

            raw_conn.create_function(
                "norm_ar", 1, lambda s: normalise_arabic_persian(s or "")
            )
            raw_conn.create_function(
                "transmitted_matn_norm_ar",
                2,
                lambda sbid, m: extract_transmitted_matn_norm(str(sbid or ""), m),
            )
            raw_conn.create_function(
                "compiler_commentary_norm_ar",
                2,
                lambda sbid, m: extract_compiler_commentary_norm(str(sbid or ""), m),
            )
            return True
    except Exception:
        pass
    return False


def _hadiths_fts_has_compiler_col(db: Session) -> bool:
    if not is_sqlite(db):
        return False
    cols = [
        str(r[1])
        for r in db.execute(text(f"PRAGMA table_info({FTS_HADITHS_TABLE})")).fetchall()
    ]
    return "compiler_norm" in cols


def _recreate_hadiths_fts(db: Session, *, batch_size: int = 5000) -> int:
    has_udf = _register_sqlite_norm_udf(db)
    sec_expr = "norm_ar(COALESCE(h.section_title, ''))" if has_udf else "COALESCE(h.section_title, '')"
    eff_matn_raw_sql = (
        "CASE WHEN sr.review_status = 'approved' AND sr.approved_matn_raw IS NOT NULL "
        "THEN sr.approved_matn_raw ELSE COALESCE(h.matn_raw, h.full_text_raw, '') END"
    )
    eff_isnad_norm_sql = (
        "CASE WHEN sr.review_status = 'approved' "
        "THEN norm_ar(COALESCE(sr.approved_isnad_raw, '')) "
        "ELSE COALESCE(h.isnad_normalised, '') END"
        if has_udf
        else "CASE WHEN sr.review_status = 'approved' THEN COALESCE(sr.approved_isnad_raw, '') ELSE COALESCE(h.isnad_normalised, '') END"
    )
    matn_expr = (
        f"transmitted_matn_norm_ar(b.source_book_id, {eff_matn_raw_sql})"
        if has_udf
        else "COALESCE(h.matn_normalised, h.full_text_normalised, '')"
    )
    comp_expr = (
        f"compiler_commentary_norm_ar(b.source_book_id, {eff_matn_raw_sql})"
        if has_udf
        else "''"
    )
    shadow = f"{FTS_HADITHS_TABLE}__building"
    db.execute(text(f"DROP TABLE IF EXISTS {shadow}"))
    db.execute(
        text(
            f"""
            CREATE VIRTUAL TABLE {shadow} USING fts5(
                hadith_id UNINDEXED,
                public_id UNINDEXED,
                source_book_id UNINDEXED,
                isnad_norm,
                matn_norm,
                section_norm,
                compiler_norm,
                tokenize='unicode61 remove_diacritics 2'
            )
            """
        )
    )
    try:
        db.execute(
            text(
                f"""
                INSERT INTO {shadow} (
                    hadith_id, public_id, source_book_id, isnad_norm, matn_norm, section_norm, compiler_norm
                )
                SELECT
                    h.id,
                    h.public_id,
                    b.source_book_id,
                    {eff_isnad_norm_sql},
                    {matn_expr},
                    {sec_expr},
                    {comp_expr}
                FROM hadiths h
                JOIN books b ON b.id = h.book_id
                LEFT JOIN hadith_split_reviews sr ON sr.hadith_id = h.id
                WHERE COALESCE(h.review_status, '') != :rejected
                  AND COALESCE(sr.review_status, '') != 'rejected'
                """
            ),
            {"rejected": _REJECTED_HADITH_STATUS},
        )
        eligible_count = int(
            db.execute(
                text(
                    """
                    SELECT count(*)
                    FROM hadiths h
                    JOIN books b ON b.id = h.book_id
                    LEFT JOIN hadith_split_reviews sr ON sr.hadith_id = h.id
                    WHERE COALESCE(h.review_status, '') != :rejected
                      AND COALESCE(sr.review_status, '') != 'rejected'
                    """
                ),
                {"rejected": _REJECTED_HADITH_STATUS},
            ).scalar()
            or 0
        )
        count = int(
            db.execute(text(f"SELECT count(*) FROM {shadow}")).scalar() or 0
        )
        if (eligible_count > 0 and count <= 0) or count != eligible_count:
            raise RuntimeError(
                f"Shadow FTS rebuild row-count mismatch: shadow={count}, eligible={eligible_count}; aborting swap."
            )
        db.execute(text(f"DROP TABLE IF EXISTS {FTS_HADITHS_TABLE}"))
        db.execute(text(f"ALTER TABLE {shadow} RENAME TO {FTS_HADITHS_TABLE}"))
    except Exception:
        db.execute(text(f"DROP TABLE IF EXISTS {shadow}"))
        raise
    _ = batch_size
    return count


def _recreate_commentaries_fts(db: Session) -> int:
    db.execute(text(f"DROP TABLE IF EXISTS {FTS_COMMENTARIES_TABLE}"))
    db.execute(
        text(
            f"""
            CREATE VIRTUAL TABLE {FTS_COMMENTARIES_TABLE} USING fts5(
                commentary_id UNINDEXED,
                hadith_id UNINDEXED,
                source_key UNINDEXED,
                match_status UNINDEXED,
                report_norm,
                commentary_norm,
                tokenize='unicode61 remove_diacritics 2'
            )
            """
        )
    )
    db.execute(
        text(
            f"""
            INSERT INTO {FTS_COMMENTARIES_TABLE} (
                commentary_id, hadith_id, source_key, match_status, report_norm, commentary_norm
            )
            SELECT
                c.id,
                COALESCE(c.hadith_id, 0),
                c.source_key,
                c.match_status,
                COALESCE(c.report_normalised, ''),
                COALESCE(c.commentary_normalised, '')
            FROM hadith_commentaries c
            """
        )
    )
    return int(
        db.execute(text(f"SELECT count(*) FROM {FTS_COMMENTARIES_TABLE}")).scalar() or 0
    )


def _recreate_pages_fts(db: Session) -> int:
    db.execute(text(f"DROP TABLE IF EXISTS {FTS_PAGES_TABLE}"))
    db.execute(
        text(
            f"""
            CREATE VIRTUAL TABLE {FTS_PAGES_TABLE} USING fts5(
                page_id UNINDEXED,
                book_id UNINDEXED,
                source_book_id UNINDEXED,
                volume_number UNINDEXED,
                page_number UNINDEXED,
                text_norm,
                tokenize='unicode61 remove_diacritics 2'
            )
            """
        )
    )
    db.execute(
        text(
            f"""
            INSERT INTO {FTS_PAGES_TABLE} (
                page_id, book_id, source_book_id, volume_number, page_number, text_norm
            )
            SELECT
                p.id,
                p.book_id,
                b.source_book_id,
                COALESCE(p.volume_number, 0),
                p.page_number,
                p.text_normalised
            FROM pages p
            JOIN books b ON b.id = p.book_id
            WHERE p.text_normalised IS NOT NULL AND length(trim(p.text_normalised)) > 0
            """
        )
    )
    return int(db.execute(text(f"SELECT count(*) FROM {FTS_PAGES_TABLE}")).scalar() or 0)


def rebuild_fts_indexes(
    db: Session,
    *,
    tables: Sequence[str] = ALL_FTS_TABLES,
    commit: bool = True,
) -> FtsBuildStats:
    """Drop and rebuild the selected normalised-Arabic SQLite FTS5 tables."""
    if not is_sqlite(db):
        raise RuntimeError("FTS5 indexing is only supported on SQLite databases.")

    stats = FtsBuildStats()
    wanted = set(tables)
    if FTS_HADITHS_TABLE in wanted:
        stats.hadiths_indexed = _recreate_hadiths_fts(db)
    if FTS_COMMENTARIES_TABLE in wanted:
        stats.commentaries_indexed = _recreate_commentaries_fts(db)
    if FTS_PAGES_TABLE in wanted:
        stats.pages_indexed = _recreate_pages_fts(db)
    if FTS_STAGED_REPORTS_TABLE in wanted:
        stats.staged_reports_indexed = _recreate_staged_reports_fts(db)

    if commit:
        db.commit()
    else:
        db.flush()
    return stats


def search_hadiths_fts(
    db: Session,
    query: str,
    *,
    source_book_ids: Sequence[str] | None = None,
    exclude_source_book_ids: Sequence[str] | None = None,
    limit: int = 25,
    phrase: bool = False,
    include_compiler_commentary: bool = False,
    compiler_commentary_only: bool = False,
) -> list[int]:
    """Return `hadith_id`s ranked by BM25 from `hadiths_fts`.

    By default (`include_compiler_commentary=False`), searches ONLY transmitted
    hadith columns (`isnad_norm`, `matn_norm`, `section_norm`) so appended
    compiler reconciliations/objections (`compiler_norm`) never appear as speech
    of the Imam.
    """
    if not fts_table_exists(db, FTS_HADITHS_TABLE):
        return []
    has_comp = _hadiths_fts_has_compiler_col(db)
    col_scope: str | None = None
    if has_comp:
        if compiler_commentary_only:
            col_scope = "compiler_norm"
        elif not include_compiler_commentary:
            col_scope = "{isnad_norm matn_norm section_norm}"
    elif compiler_commentary_only:
        return []

    expr = build_fts_match_expression(query, phrase=phrase, column=col_scope)
    if not expr:
        return []

    params: dict[str, object] = {"match_expr": expr, "limit": max(1, limit)}
    where_parts = [f"{FTS_HADITHS_TABLE} MATCH :match_expr"]
    if source_book_ids:
        placeholders = []
        for idx, sid in enumerate(source_book_ids):
            key = f"sb_{idx}"
            placeholders.append(f":{key}")
            params[key] = sid
        where_parts.append(f"source_book_id IN ({', '.join(placeholders)})")
    if exclude_source_book_ids:
        placeholders = []
        for idx, sid in enumerate(exclude_source_book_ids):
            key = f"ex_{idx}"
            placeholders.append(f":{key}")
            params[key] = sid
        where_parts.append(f"source_book_id NOT IN ({', '.join(placeholders)})")

    bm25_weights = "1.0, 2.0, 0.5, 0.25" if has_comp else "1.0, 2.0, 0.5"
    sql = (
        f"SELECT hadith_id FROM {FTS_HADITHS_TABLE} "
        f"WHERE {' AND '.join(where_parts)} "
        f"ORDER BY bm25({FTS_HADITHS_TABLE}, {bm25_weights}) "
        f"LIMIT :limit"
    )
    rows = db.execute(text(sql), params).fetchall()
    return [int(r[0]) for r in rows]


def search_pages_fts(
    db: Session,
    query: str,
    *,
    source_book_ids: Sequence[str] | None = None,
    exclude_source_book_ids: Sequence[str] | None = None,
    limit: int = 20,
    offset: int = 0,
    phrase: bool = False,
    order_by_position: bool = False,
) -> list[int]:
    """Return `page_id`s matching `query` from `pages_fts`."""
    expr = build_fts_match_expression(query, phrase=phrase)
    if not expr or not fts_table_exists(db, FTS_PAGES_TABLE):
        return []

    params: dict[str, object] = {
        "match_expr": expr,
        "limit": max(1, limit),
        "offset": max(0, offset),
    }
    where_parts = [f"{FTS_PAGES_TABLE} MATCH :match_expr"]
    if source_book_ids:
        placeholders = []
        for idx, sid in enumerate(source_book_ids):
            key = f"in_{idx}"
            placeholders.append(f":{key}")
            params[key] = sid
        where_parts.append(f"source_book_id IN ({', '.join(placeholders)})")
    if exclude_source_book_ids:
        placeholders = []
        for idx, sid in enumerate(exclude_source_book_ids):
            key = f"ex_{idx}"
            placeholders.append(f":{key}")
            params[key] = sid
        where_parts.append(f"source_book_id NOT IN ({', '.join(placeholders)})")

    order_clause = (
        "ORDER BY book_id, volume_number, page_number"
        if order_by_position
        else f"ORDER BY bm25({FTS_PAGES_TABLE}), book_id, volume_number, page_number"
    )
    sql = (
        f"SELECT page_id FROM {FTS_PAGES_TABLE} "
        f"WHERE {' AND '.join(where_parts)} "
        f"{order_clause} "
        f"LIMIT :limit OFFSET :offset"
    )
    rows = db.execute(text(sql), params).fetchall()
    return [int(r[0]) for r in rows]


def search_pages_fts_by_book(
    db: Session,
    query: str,
    *,
    source_book_ids: Sequence[str],
    per_book_limit: int,
    phrase: bool = False,
) -> dict[str, list[int]]:
    """`search_pages_fts` for several books in one pass: each book's best `page_id`s.

    `source_book_id` is not indexed, so filtering to a single book still reads
    every match; asking once for all the books costs the same as asking for one.
    """
    ranked: dict[str, list[int]] = {sid: [] for sid in source_book_ids}
    expr = build_fts_match_expression(query, phrase=phrase)
    if not expr or not ranked or not fts_table_exists(db, FTS_PAGES_TABLE):
        return ranked
    names = {f"in_{idx}": sid for idx, sid in enumerate(ranked)}
    sql = (
        f"SELECT source_book_id, page_id FROM {FTS_PAGES_TABLE} "
        f"WHERE {FTS_PAGES_TABLE} MATCH :match_expr "
        f"AND source_book_id IN ({', '.join(f':{key}' for key in names)}) "
        f"ORDER BY bm25({FTS_PAGES_TABLE}), book_id, volume_number, page_number"
    )
    for sid, page_id in db.execute(text(sql), {"match_expr": expr, **names}):
        if len(ranked[str(sid)]) < per_book_limit:
            ranked[str(sid)].append(int(page_id))
    return ranked


def search_commentaries_fts(
    db: Session,
    query: str,
    *,
    source_keys: Sequence[str] | None = None,
    matched_only: bool = True,
    limit: int = 20,
    phrase: bool = False,
) -> list[int]:
    """Return `commentary_id`s ranked by BM25 from `commentaries_fts`."""
    expr = build_fts_match_expression(query, phrase=phrase)
    if not expr or not fts_table_exists(db, FTS_COMMENTARIES_TABLE):
        return []

    params: dict[str, object] = {"match_expr": expr, "limit": max(1, limit)}
    where_parts = [f"{FTS_COMMENTARIES_TABLE} MATCH :match_expr"]
    if matched_only:
        where_parts.append("match_status = 'matched'")
    if source_keys:
        placeholders = []
        for idx, sk in enumerate(source_keys):
            key = f"sk_{idx}"
            placeholders.append(f":{key}")
            params[key] = sk
        where_parts.append(f"source_key IN ({', '.join(placeholders)})")

    sql = (
        f"SELECT commentary_id FROM {FTS_COMMENTARIES_TABLE} "
        f"WHERE {' AND '.join(where_parts)} "
        f"ORDER BY bm25({FTS_COMMENTARIES_TABLE}) "
        f"LIMIT :limit"
    )
    rows = db.execute(text(sql), params).fetchall()
    return [int(r[0]) for r in rows]


def _recreate_staged_reports_fts(db: Session) -> int:
    has_udf = _register_sqlite_norm_udf(db)
    isnad_expr = "norm_ar(COALESCE(r.isnad_raw, ''))" if has_udf else "COALESCE(r.isnad_raw, '')"
    db.execute(text(f"DROP TABLE IF EXISTS {FTS_STAGED_REPORTS_TABLE}"))
    db.execute(
        text(
            f"""
            CREATE VIRTUAL TABLE {FTS_STAGED_REPORTS_TABLE} USING fts5(
                staged_report_id UNINDEXED,
                source_book_id UNINDEXED,
                layer UNINDEXED,
                isnad_norm,
                matn_norm,
                tokenize='unicode61 remove_diacritics 2'
            )
            """
        )
    )
    db.execute(
        text(
            f"""
            INSERT INTO {FTS_STAGED_REPORTS_TABLE} (
                staged_report_id, source_book_id, layer, isnad_norm, matn_norm
            )
            SELECT
                r.id,
                r.source_book_id,
                r.layer,
                {isnad_expr},
                COALESCE(r.matn_norm, '')
            FROM staged_reports r
            WHERE r.matn_norm IS NOT NULL AND length(trim(r.matn_norm)) > 0
            """
        )
    )
    return int(
        db.execute(text(f"SELECT count(*) FROM {FTS_STAGED_REPORTS_TABLE}")).scalar() or 0
    )


def rebuild_staged_reports_fts(db: Session, *, commit: bool = True) -> int:
    """Drop and rebuild `staged_reports_fts` over `staged_reports`."""
    if not is_sqlite(db):
        raise RuntimeError("FTS5 indexing is only supported on SQLite databases.")
    count = _recreate_staged_reports_fts(db)
    if commit:
        db.commit()
    else:
        db.flush()
    return count


def search_staged_reports_fts(
    db: Session,
    query: str,
    *,
    source_book_ids: Sequence[str] | None = None,
    exclude_source_book_ids: Sequence[str] | None = None,
    layers: Sequence[str] | None = None,
    limit: int = 10000,
    phrase: bool = False,
) -> list[int]:
    """Return `staged_report_id`s matching `query` from `staged_reports_fts`."""
    expr = build_fts_match_expression(query, phrase=phrase)
    if not expr or not fts_table_exists(db, FTS_STAGED_REPORTS_TABLE):
        return []

    params: dict[str, object] = {"match_expr": expr, "limit": max(1, limit)}
    where_parts = [f"{FTS_STAGED_REPORTS_TABLE} MATCH :match_expr"]
    if source_book_ids:
        placeholders = []
        for idx, sid in enumerate(source_book_ids):
            key = f"sb_{idx}"
            placeholders.append(f":{key}")
            params[key] = sid
        where_parts.append(f"source_book_id IN ({', '.join(placeholders)})")
    if exclude_source_book_ids:
        placeholders = []
        for idx, sid in enumerate(exclude_source_book_ids):
            key = f"ex_{idx}"
            placeholders.append(f":{key}")
            params[key] = sid
        where_parts.append(f"source_book_id NOT IN ({', '.join(placeholders)})")
    if layers:
        placeholders = []
        for idx, layer in enumerate(layers):
            key = f"ly_{idx}"
            placeholders.append(f":{key}")
            params[key] = layer
        where_parts.append(f"layer IN ({', '.join(placeholders)})")

    sql = (
        f"SELECT staged_report_id FROM {FTS_STAGED_REPORTS_TABLE} "
        f"WHERE {' AND '.join(where_parts)} "
        f"ORDER BY bm25({FTS_STAGED_REPORTS_TABLE}, 0.5, 2.0) "
        f"LIMIT :limit"
    )
    rows = db.execute(text(sql), params).fetchall()
    return [int(r[0]) for r in rows]
