"""Unit tests for Phase 0 quarantine guards, Phase 2 Stage 2 extraction, and Phase 3 forensic sweep."""

from __future__ import annotations

from pathlib import Path
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from eshia_research.corpus import (
    BIHAR_DAR_IHYA_SOURCE_BOOK_ID,
    HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS,
    SPRINT3_TIER1B_SOURCE_BOOK_IDS,
    STAGE2_CHAINED_SOURCE_BOOK_IDS,
)
from eshia_research.db import Base
from eshia_research.forensic_sweep import (
    render_sweep_markdown,
    run_forensic_sweep,
    write_sweep_outputs,
)
from eshia_research.fts import rebuild_fts_indexes, rebuild_staged_reports_fts
from eshia_research.mcp import server as mcp_server
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    Hadith,
    MentionResolution,
    Page,
    Person,
    PersonSurfaceForm,
    StagedChain,
    StagedChainNode,
    StagedReport,
    Volume,
)
from eshia_research.normalise import normalise_arabic_persian
from eshia_research.stage2_extract import extract_stage2_corpus


def _make_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return Session(engine)


def _add_book_page(
    db: Session,
    *,
    source_book_id: str,
    title_ar: str,
    volume: int,
    page: int,
    text_raw: str,
    metadata_json: dict | None = None,
) -> tuple[Book, Page]:
    book = db.scalar(select(Book).where(Book.source_book_id == source_book_id))
    if book is None:
        book = Book(
            source_book_id=source_book_id,
            title_original=title_ar,
            title_normalised=normalise_arabic_persian(title_ar),
            source_url=f"https://lib.eshia.ir/{source_book_id}",
            volume_count=1,
            metadata_json=metadata_json,
        )
        db.add(book)
        db.flush()
    vol = db.scalar(
        select(Volume).where(Volume.book_id == book.id, Volume.volume_number == volume)
    )
    if vol is None:
        vol = Volume(
            book_id=book.id,
            volume_number=volume,
            source_url=f"https://lib.eshia.ir/{source_book_id}/{volume}/1",
        )
        db.add(vol)
        db.flush()
    pg = Page(
        book_id=book.id,
        volume_id=vol.id,
        volume_number=volume,
        page_number=page,
        text_raw=text_raw,
        text_normalised=normalise_arabic_persian(text_raw),
        html_raw="<td class='book-page-show'>"
        + "".join(f"<p>{line}</p>" for line in text_raw.split("\n"))
        + "</td>",
        source_url=f"https://lib.eshia.ir/{source_book_id}/{volume}/{page}",
        checksum=f"{source_book_id}-{volume}-{page}",
    )
    db.add(pg)
    db.flush()
    return book, pg


def _seed_person(
    db: Session,
    name_ar: str,
    *,
    kind: str = "person",
    forms: list[tuple[str, str, int]] | None = None,
) -> Person:
    p = Person(
        canonical_name_ar=name_ar,
        canonical_name_norm=normalise_arabic_persian(name_ar),
        kind=kind,
        origin="mujam",
    )
    db.add(p)
    db.flush()
    for f_raw, deriv, shared in (forms or [(name_ar, "full", 1)]):
        db.add(
            PersonSurfaceForm(
                person_id=p.id,
                form_raw=f_raw,
                form_norm=normalise_arabic_persian(f_raw),
                derivation=deriv,
                shared_count=shared,
            )
        )
    db.flush()
    return p


def test_sprint3_books_hidden_from_public_and_ayyashi_excluded_from_stage2():
    from eshia_research.corpus import ALL_SEGMENTED_HADITH_SOURCE_BOOK_IDS

    assert len(SPRINT3_TIER1B_SOURCE_BOOK_IDS) == 21
    assert len(STAGE2_CHAINED_SOURCE_BOOK_IDS) == 45
    assert "12013" not in STAGE2_CHAINED_SOURCE_BOOK_IDS
    assert len(ALL_SEGMENTED_HADITH_SOURCE_BOOK_IDS) == 107
    for sid in SPRINT3_TIER1B_SOURCE_BOOK_IDS:
        assert sid in ALL_SEGMENTED_HADITH_SOURCE_BOOK_IDS
        assert sid not in HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS


def test_quarantine_excluded_by_default_in_search_library_and_audit_cluster():
    db = _make_session()
    kafi, kafi_pg = _add_book_page(
        db,
        source_book_id="11005",
        title_ar="الكافي",
        volume=1,
        page=527,
        text_raw="عن أبي بصير عن أبي جعفر قال: الأئمة اثنا عشر إماما.",
    )
    bihar, bihar_pg = _add_book_page(
        db,
        source_book_id=BIHAR_DAR_IHYA_SOURCE_BOOK_ID,
        title_ar="بحار الأنوار",
        volume=36,
        page=100,
        text_raw="عن أبي بصير عن أبي جعفر قال: الأئمة اثنا عشر إماما في بحار.",
    )
    db.add_all(
        [
            Hadith(
                public_id="alkafi-test-1",
                book_id=kafi.id,
                sequence_in_book=1,
                sequence_in_page=1,
                volume_start=1,
                page_start=527,
                page_end=527,
                page_start_id=kafi_pg.id,
                isnad_raw="عن أبي بصير عن أبي جعفر",
                matn_raw="الأئمة اثنا عشر إماما.",
                matn_normalised=normalise_arabic_persian("الأئمة اثنا عشر إماما."),
                full_text_raw="عن أبي بصير عن أبي جعفر قال: الأئمة اثنا عشر إماما.",
                full_text_normalised=normalise_arabic_persian(
                    "عن أبي بصير عن أبي جعفر قال: الأئمة اثنا عشر إماما."
                ),
                source_url=kafi_pg.source_url,
            ),
            Hadith(
                public_id="bihar-test-1",
                book_id=bihar.id,
                sequence_in_book=1,
                sequence_in_page=1,
                volume_start=36,
                page_start=100,
                page_end=100,
                page_start_id=bihar_pg.id,
                isnad_raw="عن أبي بصير عن أبي جعفر",
                matn_raw="الأئمة اثنا عشر إماما في بحار.",
                matn_normalised=normalise_arabic_persian("الأئمة اثنا عشر إماما في بحار."),
                full_text_raw="عن أبي بصير عن أبي جعفر قال: الأئمة اثنا عشر إماما في بحار.",
                full_text_normalised=normalise_arabic_persian(
                    "عن أبي بصير عن أبي جعفر قال: الأئمة اثنا عشر إماما في بحار."
                ),
                source_url=bihar_pg.source_url,
            ),
        ]
    )
    db.commit()
    rebuild_fts_indexes(db)

    # Default search_library excludes Bihar 71860
    hits_default = mcp_server.search_library("اثنا عشر", db=db)
    assert all("بحار" not in h["citation"]["book_title"] for h in hits_default)

    # Explicit opt-in includes Bihar 71860
    hits_inc = mcp_server.search_library("اثنا عشر", include_quarantined=True, db=db)
    assert any("بحار" in h["citation"]["book_title"] for h in hits_inc)

    # Default audit_claim_cluster excludes Bihar 71860
    cl_default = mcp_server.audit_claim_cluster(query="اثنا عشر", db=db)
    assert [r["public_id"] for r in cl_default["reports"]] == ["alkafi-test-1"]

    cl_inc = mcp_server.audit_claim_cluster(
        query="اثنا عشر", include_quarantined=True, db=db
    )
    assert {r["public_id"] for r in cl_inc["reports"]} == {"alkafi-test-1", "bihar-test-1"}


def test_stage2_extraction_traps_and_zero_production_mutation():
    db = _make_session()
    _seed_person(db, "محمد بن يحيى العطار")
    _seed_person(db, "زرارة بن أعين")
    _seed_person(db, "أحمد بن محمد بن عيسى", forms=[("أحمد بن محمد", "nasab_truncation", 2)])
    _seed_person(db, "أحمد بن محمد بن خالد", forms=[("أحمد بن محمد", "nasab_truncation", 2)])
    _seed_person(db, "جعفر بن محمد الصادق عليه السلام", kind="masum")

    # 70349: primary page 95 vs modern_mustadrak page 97
    _add_book_page(
        db,
        source_book_id="70349",
        title_ar="الإمامة والتبصرة",
        volume=1,
        page=95,
        text_raw="1 - حدثنا محمد بن يحيى العطار عن زرارة بن أعين عن الصادق عليه السلام قال: الأئمة اثنا عشر.",
    )
    _add_book_page(
        db,
        source_book_id="70349",
        title_ar="الإمامة والتبصرة",
        volume=1,
        page=97,
        text_raw="المستدرك\n1 - حدثنا أحمد بن محمد عن رجل عن الصادق عليه السلام قال: الغيبة طويلة.",
    )
    # 86022: sub-book route + (مج) apparatus marker
    _add_book_page(
        db,
        source_book_id="86022",
        title_ar="الأصول الستة عشر",
        volume=1,
        page=138,
        text_raw=(
            "كتاب أبي سعيد عباد العصفري\n"
            "1 . حدثنا محمد بن يحيى العطار عن زرارة بن أعين عن الصادق عليه السلام قال: اثنا عشر إماما (مج).\n"
            "2 . عن زرارة بن أعين رفعه إلى الصادق عليه السلام قال: أحد عشر من ولده."
        ),
    )
    # 27041: Qurb block header inheritance
    _add_book_page(
        db,
        source_book_id="27041",
        title_ar="قرب الإسناد",
        volume=1,
        page=20,
        text_raw=(
            "1 - حدثنا محمد بن يحيى العطار عن زرارة بن أعين عن الصادق عليه السلام قال: الخير كثير.\n"
            "2 - وعنه عن زرارة بن أعين عن الصادق عليه السلام قال: العلم نور."
        ),
    )
    # 12015: Abu al-Jarud vs Ali b. Ibrahim stratum
    _add_book_page(
        db,
        source_book_id="12015",
        title_ar="تفسير القمي",
        volume=1,
        page=30,
        text_raw=(
            "في رواية أبي الجارود\n"
            "1 - حدثنا محمد بن يحيى العطار عن زرارة بن أعين قال: نزلت هذه الآية في الأئمة.\n"
            "رجع إلى رواية علي بن إبراهيم\n"
            "2 - حدثنا محمد بن يحيى العطار عن زرارة بن أعين قال: رجعت الرواية الأولى."
        ),
    )
    # 15046: Author commentary split
    _add_book_page(
        db,
        source_book_id="15046",
        title_ar="التوحيد",
        volume=1,
        page=50,
        text_raw="قال مصنف هذا الكتاب رضي الله عنه: معنى هذا الخبر واضح لا لبس فيه.",
    )
    # 15220: Fully vocalised Arabic (tashkil) report + multi-step `قال: حدثنا`
    _add_book_page(
        db,
        source_book_id="15220",
        title_ar="الغيبة",
        volume=1,
        page=62,
        text_raw=(
            "5- وَ حَدَّثَنِي مُحَمَّدُ بْنُ يَحْيَى الْعَطَّارُ قَالَ: حَدَّثَنَا زُرَارَةُ بْنُ أَعْيَنَ "
            "عَنِ الصَّادِقِ عَلَيْهِ السَّلَامُ قَالَ: الْأَئِمَّةُ اثْنَا عَشَرَ إِمَاماً."
        ),
    )
    # 15084: Divider-less footnote line must NOT enter staged_chains
    _add_book_page(
        db,
        source_book_id="15084",
        title_ar="الغيبة",
        volume=1,
        page=251,
        text_raw=(
            "2 عن الفقيه و الكمال. و في حلية الأبرار 2/ 607 و تبصرة الولي ح 37.\n"
            "1 - حدثنا محمد بن يحيى العطار عن أبي عبد الله عليه السلام قال: الغيبة طويلة."
        ),
    )
    db.commit()

    # Refuses 12013 QUARANTINE
    with pytest.raises(ValueError, match="quarantined"):
        extract_stage2_corpus(db, source_book_ids=["12013"])

    stats = extract_stage2_corpus(
        db, source_book_ids=["70349", "86022", "27041", "12015", "15046", "15220", "15084"]
    )
    assert stats.books_processed == 7
    assert stats.total_reports >= 9
    assert stats.fts_indexed >= 9

    # Verify divider-less footnote line did NOT produce a chain on 15084:251
    chains_15084 = list(
        db.scalars(
            select(StagedChain)
            .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
            .where(StagedReport.source_book_id == "15084")
        )
    )
    assert all("عن الفقيه" not in c.isnad_raw for c in chains_15084)
    assert len(chains_15084) == 1

    # Verify vocalised 15220 report did NOT split prematurely at `قَالَ: حَدَّثَنَا`
    r_15220 = list(
        db.scalars(select(StagedReport).where(StagedReport.source_book_id == "15220"))
    )
    assert len(r_15220) == 1
    assert r_15220[0].isnad_raw is not None
    assert "زُرَارَةُ" in r_15220[0].isnad_raw
    assert len(r_15220[0].chains) == 1
    assert len(r_15220[0].chains[0].nodes) >= 3

    # Zero writes to production tables
    assert db.query(Hadith).count() == 0
    assert db.query(Chain).count() == 0
    assert db.query(ChainNode).count() == 0
    assert db.query(MentionResolution).count() == 0

    # Verify 70349 mustadrak separation
    r_70349 = list(
        db.scalars(select(StagedReport).where(StagedReport.source_book_id == "70349"))
    )
    layers_70349 = {r.start_page: r.layer for r in r_70349}
    assert layers_70349[95] == "primary_text"
    assert layers_70349[97] == "modern_mustadrak"

    # Verify 86022 sub-book metadata & (مج) marker + gap classification
    r_86022 = list(
        db.scalars(select(StagedReport).where(StagedReport.source_book_id == "86022"))
    )
    assert any(
        (r.metadata_json or {}).get("apparatus_markers") == ["(مج)"] for r in r_86022
    )
    assert any("عباد" in ((r.metadata_json or {}).get("sub_book_title") or "") for r in r_86022)
    chains_86022 = list(
        db.scalars(
            select(StagedChain).where(
                StagedChain.staged_report_id.in_([r.id for r in r_86022])
            )
        )
    )
    assert any(c.has_explicit_gap for c in chains_86022)

    # Verify 27041 block header inheritance
    chains_27041 = list(
        db.scalars(
            select(StagedChain)
            .join(StagedReport, StagedReport.id == StagedChain.staged_report_id)
            .where(StagedReport.source_book_id == "27041")
        )
    )
    assert any(c.opening_type == "block_header_inherited" for c in chains_27041)

    # Verify 12015 strata toggle
    r_12015 = list(
        db.scalars(select(StagedReport).where(StagedReport.source_book_id == "12015"))
    )
    strata = {(r.metadata_json or {}).get("stratum") for r in r_12015}
    assert "abu_al_jarud" in strata and "ali_ibn_ibrahim" in strata

    # Verify 15046 author commentary layer
    r_15046 = list(
        db.scalars(select(StagedReport).where(StagedReport.source_book_id == "15046"))
    )
    assert all(r.layer == "author_commentary" for r in r_15046)

    # Verify ambiguous homonym was NOT silently collapsed
    ambig_nodes = list(
        db.scalars(
            select(StagedChainNode).where(
                StagedChainNode.resolution_status == "ambiguous"
            )
        )
    )
    assert len(ambig_nodes) >= 1
    assert len(ambig_nodes[0].candidate_person_ids_json or []) == 2


def test_forensic_sweep_end_to_end_clustering_sensitivity_rijal_and_outputs(tmp_path: Path):
    db = _make_session()
    p_attar = _seed_person(db, "محمد بن يحيى العطار")
    p_zurara = _seed_person(db, "زرارة بن أعين")
    p_weak = _seed_person(db, "بكر بن صالح الرازي")
    p_sadiq = _seed_person(db, "جعفر بن محمد الصادق عليه السلام", kind="masum")

    # Seed Sprint 1 primary rijal pages (14028 Najashi) for programmatic join
    _add_book_page(
        db,
        source_book_id="14028",
        title_ar="رجال النجاشي",
        volume=1,
        page=353,
        text_raw="محمد بن يحيى العطار القمي ثقة عين كثير الحديث.",
    )
    _add_book_page(
        db,
        source_book_id="14028",
        title_ar="رجال النجاشي",
        volume=1,
        page=175,
        text_raw="زرارة بن أعين شيخ أصحابنا في زمانه ثقة صادق فيما يرويه.",
    )
    _add_book_page(
        db,
        source_book_id="14028",
        title_ar="رجال النجاشي",
        volume=1,
        page=109,
        text_raw="بكر بن صالح الرازي ضعيف جدا كثير التفرد.",
    )
    # 14010 Fihrist route criticism (even with intervening words) must NOT blame the subject narrator
    _add_book_page(
        db,
        source_book_id="14010",
        title_ar="الفهرست",
        volume=1,
        page=309,
        text_raw="محمد بن يحيى العطار له كتاب، وطريقه إليه ضعيف بأبي المفضل وابن بطة.",
    )

    # Long identical matn across two different upper openings -> tests high_textual_coupling
    long_matn = (
        "إن الأئمة بعد رسول الله اثنا عشر إماما أولهم علي بن أبي طالب "
        "وآخرهم القائم المهدي من ولد الحسين بن علي يملأ الأرض قسطا وعدلا كما ملئت ظلما وجورا."
    )
    _add_book_page(
        db,
        source_book_id="15220",
        title_ar="الغيبة للنعماني",
        volume=1,
        page=62,
        text_raw=f"1 - حدثنا محمد بن يحيى العطار عن زرارة بن أعين عن الصادق عليه السلام قال: {long_matn}",
    )
    _add_book_page(
        db,
        source_book_id="27045",
        title_ar="كمال الدين",
        volume=1,
        page=308,
        text_raw=(
            f"1 - حدثنا بكر بن صالح الرازي عن الصادق عليه السلام قال: {long_matn}\n"
            "2 - عن رجل عن الصادق عليه السلام قال: الأئمة اثنا عشر من قريش."
        ),
    )
    # Modern mustadrak report must be excluded from early chronology by default
    _add_book_page(
        db,
        source_book_id="70349",
        title_ar="الإمامة والتبصرة",
        volume=1,
        page=98,
        text_raw="المستدرك\n1 - حدثنا محمد بن يحيى العطار عن الصادق عليه السلام قال: الأئمة اثنا عشر في المستدرك.",
    )
    db.commit()

    rebuild_fts_indexes(db)
    extract_stage2_corpus(db, source_book_ids=["15220", "27045", "70349"])

    res = run_forensic_sweep(db, queries=["اثنا عشر"])
    assert res["status"] == "ok"
    s = res["summary"]
    assert s["total_reports"] == 3  # 70349:98 modern_mustadrak excluded!
    assert "70349:modern_mustadrak" in res["chronology"]["excluded_non_primary_layers"]
    assert s["unique_narrative_families"] == 2
    assert s["high_textual_coupling_families"] == 1

    cc = s["chain_classification_counts"]
    assert cc["unbroken_individually_attested"] == 1
    assert cc["broken_by_rijal"] == 1
    assert cc["broken_by_gap"] == 1

    # Verify 14010 route rating stayed strictly in book_route_ratings, never explicit_tadif_sources
    attar_rm = next(r for r in res["rijal_matrix"] if "العطار" in r["canonical_name_ar"])
    assert "14010" not in attar_rm["explicit_tadif_sources"]
    assert "14010" in attar_rm["book_route_ratings"]

    # Monotonic sensitivity & family-capped vertex-disjoint packing
    s_cons = res["sensitivity"]["conservative"]
    s_mp = res["sensitivity"]["most_probable"]
    s_max = res["sensitivity"]["max_dependence"]
    assert s_cons["vertex_disjoint_independent_paths"] == 1
    assert (
        s_cons["vertex_disjoint_independent_paths"]
        >= s_mp["vertex_disjoint_independent_paths"]
        >= s_max["vertex_disjoint_independent_paths"]
    )
    assert (
        s_cons["family_capped_independent_paths"]
        >= s_mp["family_capped_independent_paths"]
        >= s_max["family_capped_independent_paths"]
    )
    assert "conditional_reason_breakdown" in res["summary"]
    assert set(res["stratified_sensitivity"].keys()) == {
        "unbroken_individually_attested",
        "non_broken",
        "all_resolved_chains",
    }
    assert (
        res["stratified_sensitivity"]["unbroken_individually_attested"]["conservative"][
            "vertex_disjoint_independent_paths"
        ]
        == 1
    )

    json_p, md_p = write_sweep_outputs(
        res, output_dir=tmp_path, topic_slug="test-sweep", date_tag="20261224"
    )
    assert json_p.exists() and md_p.exists()
    md_text = md_p.read_text(encoding="utf-8")
    assert "unbroken_individually_attested" in md_text
    assert "high_textual_coupling" in md_text
    assert "Stratified by Survival" in md_text
    assert "Near-Miss `conditional_only`" in md_text


def test_calibration_v21_kunya_keys_hamish_and_claim_b_filter():
    from eshia_research.forensic_sweep import (
        _matches_preset_filter,
        _statement_matches_person,
        _strip_inline_hamish,
        _strip_kunya_and_laqab,
    )
    from eshia_research.stage2_extract import _strip_page_footnotes

    # 1. Stripped kunya / laqab keys for early-rijal lookup
    keys = _strip_kunya_and_laqab(normalise_arabic_persian("محمد بن يحيى أبو جعفر العطار"))
    assert normalise_arabic_persian("محمد بن يحيى العطار") in keys
    assert normalise_arabic_persian("محمد بن يحيى") in keys

    keys_umayr = _strip_kunya_and_laqab(normalise_arabic_persian("محمد بن أبي عمير زياد"))
    assert normalise_arabic_persian("محمد بن أبي عمير") in keys_umayr

    # 2. Homonym grandfather guard prevents cross-bleed in linked statements
    ali_keys = _strip_kunya_and_laqab(normalise_arabic_persian("علي بن إبراهيم بن هاشم"))
    assert _statement_matches_person(
        normalise_arabic_persian("علي بن إبراهيم بن هاشم أبو الحسن القمي ثقة في الحديث"),
        "",
        ali_keys,
        normalise_arabic_persian("هاشم"),
    )
    assert not _statement_matches_person(
        normalise_arabic_persian("علي بن إبراهيم بن أبي طالب الوراميني فاضل فقيه"),
        "",
        ali_keys,
        normalise_arabic_persian("هاشم"),
    )

    # 3. Inline * (هامش) stripping (e.g. al-Mazar 15107:1:152)
    sample = "قال: لا يخلو المؤمن من خمسة: مسواك وخاتم عقيق [3] . * (هامش) [1] المزار الكبير: علي بن موسى"
    assert "هامش" not in _strip_inline_hamish(sample)
    assert "علي بن موسى" not in _strip_inline_hamish(sample)
    assert "هامش" not in _strip_page_footnotes(sample)

    # 4. Claim B filter rejects unrelated khums / anti-Waqifi mentions without list cues
    anti_waqifi = normalise_arabic_persian(
        "قلت لعلي بن موسى الرضا إن عندنا رجلا يذكر أن أباك موسى بن جعفر حي"
    )
    assert not _matches_preset_filter("twelve-named-list", anti_waqifi)
    real_list = normalise_arabic_persian(
        "موسى بن جعفر ثم علي بن موسى ثم محمد بن علي ثم علي بن محمد ثم الحسن بن علي ثم القائم من الأئمة"
    )
    assert _matches_preset_filter("twelve-named-list", real_list)

    # 5. Pillar 2 (T1, T2, T3) preset precision filters
    assert _matches_preset_filter(
        "tahrif-explicit",
        normalise_arabic_persian("إن القرآن الذي جاء به جبرئيل إلى محمد سبعة عشر ألف آية"),
    )
    assert not _matches_preset_filter(
        "tahrif-explicit",
        normalise_arabic_persian("سقط عنه صوم شهر رمضان إذا كان مريضا"),
    )
    assert _matches_preset_filter(
        "tahrif-hakadha-qiraat",
        normalise_arabic_persian("هكذا نزلت يا أيها الرسول بلغ ما أنزل إليك في علي"),
    )
    assert not _matches_preset_filter(
        "tahrif-hakadha-qiraat",
        normalise_arabic_persian("إنما نزلت هذه الآية في أهل البيت تفسيرا"),
    )
    assert _matches_preset_filter(
        "tahrif-counter-preservation",
        normalise_arabic_persian("اقرأ كما يقرأ الناس وما وافق كتاب الله فخذوه"),
    )


def test_v3_ab_parser_and_local_text_ingest(tmp_path):
    import zipfile
    from eshia_research.ab_ingest import parse_ab_page_html
    from eshia_research.local_text_ingest import extract_local_file_pages, ingest_local_book

    # 1. AB Library HTML parser strips banner h1 and extracts max pagination link
    html = """
    <html><body>
      <nav><a href="/book_content/b/9347/1?lang=ar">1</a><a href="/book_content/b/9347/162?lang=ar">162</a></nav>
      <div id="book-page-plain-text">
        <h1>فرق الشيعة — صفحة 12</h1>
        <p>وافترقت الشيعة بعد وفاة الحسن بن علي العسكري أربع عشرة فرقة.</p>
      </div>
    </body></html>
    """
    text, max_pg = parse_ab_page_html(html, "9347")
    assert max_pg == 162
    assert "صفحة 12" not in text
    assert "أربع عشرة فرقة" in text

    # 2. Local EPUB importer separates non-Arabic editorial matter (vol 0) from Arabic primary (vol 1)
    epub_path = tmp_path / "sample.epub"
    with zipfile.ZipFile(epub_path, "w") as zf:
        zf.writestr(
            "OEBPS/page_1.xhtml",
            "<html><body><p>Page 1</p><p>English editorial introduction discussing manuscript witnesses and critical apparatus.</p></body></html>",
        )
        zf.writestr(
            "OEBPS/page_2.xhtml",
            "<html><body><p>Page 2</p><p>حدثنا أحمد بن محمد السياري عن أبي عبد الله عليه السلام في قراءة هذه الآية الكريمة من كتاب الله تعالى بلفظ واضح متواتر.</p></body></html>",
        )
    extracted = extract_local_file_pages(epub_path)
    assert len(extracted) == 2
    assert extracted[0][0] == 1 and extracted[1][0] == 2

    db = _make_session()
    try:
        rep = ingest_local_book(
            db,
            source_book_id="sayyari:test",
            file_path=epub_path,
            source_url="https://archive.org/details/example",
            title_ar="كتاب القراءات",
            digital_warning="ocr_uncorrected",
            arabic_only_primary=True,
        )
        assert rep.pages_total == 2
        assert rep.pages_arabic_primary == 1
        assert rep.pages_editorial_or_non_arabic == 1
        vols = {p.volume_number for p in db.scalars(select(Page)).all()}
        assert vols == {0, 1}
    finally:
        db.close()


def test_v3_cross_ref_stripping_spaced_conj_and_p2_filters():
    from eshia_research.forensic_sweep import (
        AUDIT_PROTOCOL_SUMMARY,
        SWEEP_CHAPTER_SELECTORS,
        _matches_preset_filter,
        _normalise_spaced_conjunctions,
    )
    from eshia_research.stage2_extract import strip_cross_ref_suffix

    # 1. Cross-ref suffix stripping (alkafi-1384 bug fix)
    cleaned, cleaned_norm, suffix = strip_cross_ref_suffix(
        "أبي هاشم مثله سواء", normalise_arabic_persian("أبي هاشم مثله سواء")
    )
    assert cleaned == "أبي هاشم"
    assert suffix == "mithlahu_sawa"
    cleaned2, cleaned_norm2, suffix2 = strip_cross_ref_suffix(
        "أحمد بن محمد", normalise_arabic_persian("أحمد بن محمد")
    )
    assert cleaned2 == "أحمد بن محمد" and suffix2 is None

    # 2. Spaced conjunction normalisation (operates on normalised Arabic)
    assert "والله" in _normalise_spaced_conjunctions(normalise_arabic_persian("هكذا و الله نزلت"))
    assert "وال" in _normalise_spaced_conjunctions(normalise_arabic_persian("محمد و آل محمد"))
    assert "والقران" in _normalise_spaced_conjunctions(normalise_arabic_persian("الكتاب و القرآن"))

    # 3. Pillar 2 precision & recall fixes
    # qira'at 'alayh (false positive) rejected, qira'at 'Ali accepted
    assert not _matches_preset_filter(
        "tahrif-hakadha-qiraat",
        normalise_arabic_persian("في قراءة عليه السلام للسورة في الصلاة"),
    )
    assert _matches_preset_filter(
        "tahrif-hakadha-qiraat",
        normalise_arabic_persian("في قراءة علي عليه السلام هكذا نزلت"),
    )
    # T1 newly captured explicit patterns
    assert _matches_preset_filter(
        "tahrif-explicit",
        normalise_arabic_persian("قال أبو عبد الله عليه السلام هذا مما أخطأت به الكتاب"),
    )
    assert _matches_preset_filter(
        "tahrif-explicit",
        normalise_arabic_persian("آية الرجم الشيخ والشيخة فارجموهما البتة"),
    )
    # T3 newly captured alkafi-753 counter-pattern
    assert _matches_preset_filter(
        "tahrif-counter-preservation",
        normalise_arabic_persian("سمى الله الصلاة ولم يسم عليا في كتاب الله"),
    )
    # T2 recitation cue gating: plain liturgical reading rejected, variant reading accepted
    assert not _matches_preset_filter(
        "tahrif-hakadha-qiraat",
        normalise_arabic_persian("قرأ أبو عبد الله هذه الآية في صلاة الفجر ثم ركع"),
    )
    assert _matches_preset_filter(
        "tahrif-hakadha-qiraat",
        normalise_arabic_persian("قرأ أبو عبد الله هذه الآية في قراءة أبي وهكذا نقرؤها"),
    )

    # 4. Hybrid chapter selectors & audit protocol summary present
    assert "tahrif-explicit" in SWEEP_CHAPTER_SELECTORS
    assert "tahrif-counter-preservation" in SWEEP_CHAPTER_SELECTORS
    assert AUDIT_PROTOCOL_SUMMARY["protocol_doc"] == "docs/audits/AUDIT_PROTOCOL.md"
    assert "AUDIT_PROTOCOL" in (mcp_server.build_mcp_server().instructions or "")


def test_v3_matn_inheritance_and_taliq_and_most_probable_unbroken():
    """Verify Phase 2B (mithlahu matn inheritance), Phase 2C (ta'liq chain inheritance),
    and Phase 3C (teacher_student_route_prior in most_probable vs conservative mode)."""
    db = _make_session()
    try:
        # Build minimal Kafi book + Najashi (14028) attesting all transmitters
        kafi, pg1 = _add_book_page(
            db,
            source_book_id="11005",
            title_ar="الكافي",
            volume=1,
            page=525,
            text_raw="باب ما جاء في الاثني عشر",
        )
        _add_book_page(
            db,
            source_book_id="14028",
            title_ar="رجال النجاشي",
            volume=1,
            page=10,
            text_raw=(
                "أحمد بن محمد بن خالد البرقي ثقة في الحديث.\n"
                "داود بن القاسم أبو هاشم الجعفري ثقة جليل القدر.\n"
                "الحسين بن محمد الأشعري ثقة.\n"
                "علي بن محمد بن إبراهيم ثقة.\n"
                "سعد بن عبد الله القمي ثقة جليل.\n"
                "هشام بن سالم الجواليقي ثقة ثقة.\n"
            ),
        )
        p_barqi = _seed_person(db, "أحمد بن محمد بن خالد البرقي", forms=[("أحمد بن محمد", "short", 3)])
        p_barqi2 = _seed_person(db, "أحمد بن محمد بن عيسى", forms=[("أحمد بن محمد", "short", 3)])
        p_hashim = _seed_person(db, "داود بن القاسم أبو هاشم الجعفري", forms=[("أبي هاشم", "kunya", 1)])
        p_hussain = _seed_person(db, "الحسين بن محمد الأشعري")
        p_ali_m = _seed_person(db, "علي بن محمد بن إبراهيم")
        p_hisham = _seed_person(db, "هشام بن سالم الجواليقي", forms=[("هشام بن سالم", "full", 1)])
        p_sadiq = _seed_person(db, "جعفر بن محمد الصادق", kind="masum", forms=[("أبي عبد الله", "kunya", 1)])

        # Hadith 1383 (full matn) -> Hadith 1384 (truncated matn + 'أبي هاشم مثله سواء' in chain)
        h1383 = Hadith(
            book_id=kafi.id,
            sequence_in_book=1383,
            sequence_in_page=1,
            volume_start=1,
            page_start=525,
            page_end=525,
            page_start_id=pg1.id,
            public_id="alkafi-1383",
            section_title="باب ما جاء في الاثني عشر",
            isnad_raw="أحمد بن محمد عن أبي هاشم عن أبي عبد الله",
            matn_raw="سمعت أبا عبد الله عليه السلام يذكر اللوح الذي فيه أسماء الأوصياء الاثني عشر والخضر.",
            matn_normalised=normalise_arabic_persian(
                "سمعت أبا عبد الله عليه السلام يذكر اللوح الذي فيه أسماء الأوصياء الاثني عشر والخضر."
            ),
            full_text_raw="full",
            full_text_normalised=normalise_arabic_persian("full"),
            source_url=pg1.source_url,
        )
        h1384 = Hadith(
            book_id=kafi.id,
            sequence_in_book=1384,
            sequence_in_page=2,
            volume_start=1,
            page_start=525,
            page_end=525,
            page_start_id=pg1.id,
            public_id="alkafi-1384",
            section_title="باب ما جاء في الاثني عشر",
            isnad_raw="الحسين بن محمد عن أبي هاشم مثله سواء",
            matn_raw="مثله سواء.",
            matn_normalised=normalise_arabic_persian("مثله سواء."),
            full_text_raw="short",
            full_text_normalised=normalise_arabic_persian("short"),
            source_url=pg1.source_url,
        )
        # Hadith 3590 (upper chain) -> Hadith 3591 (ta'liq 'عن هشام بن سالم' with 17,000 verses)
        h3590 = Hadith(
            book_id=kafi.id,
            sequence_in_book=3590,
            sequence_in_page=3,
            volume_start=2,
            page_start=634,
            page_end=634,
            page_start_id=pg1.id,
            public_id="alkafi-3590",
            section_title="باب النوادر",
            isnad_raw="علي بن محمد عن هشام بن سالم عن أبي عبد الله",
            matn_raw="قال أبو عبد الله عليه السلام اقرأ كما يقرأ الناس.",
            matn_normalised=normalise_arabic_persian("قال أبو عبد الله عليه السلام اقرأ كما يقرأ الناس."),
            full_text_raw="t3590",
            full_text_normalised=normalise_arabic_persian("t3590"),
            source_url=pg1.source_url,
        )
        h3591 = Hadith(
            book_id=kafi.id,
            sequence_in_book=3591,
            sequence_in_page=4,
            volume_start=2,
            page_start=634,
            page_end=634,
            page_start_id=pg1.id,
            public_id="alkafi-3591",
            section_title="باب النوادر",
            isnad_raw="عن هشام بن سالم عن أبي عبد الله",
            matn_raw="إن القرآن الذي جاء به جبرئيل إلى محمد سبعة عشر ألف آية.",
            matn_normalised=normalise_arabic_persian(
                "إن القرآن الذي جاء به جبرئيل إلى محمد سبعة عشر ألف آية."
            ),
            full_text_raw="t3591",
            full_text_normalised=normalise_arabic_persian("t3591"),
            source_url=pg1.source_url,
        )
        db.add_all([h1383, h1384, h3590, h3591])
        db.flush()

        from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION

        def _add_chain(h: Hadith, nodes: list[tuple[str, Person | None, list[Person] | None]]):
            c = Chain(
                hadith_id=h.id,
                chain_number=1,
                raw_isnad=h.isnad_raw or "",
                node_count=len(nodes),
            )
            db.add(c)
            db.flush()
            for pos, (surf, resolved, cands) in enumerate(nodes):
                cn = ChainNode(
                    chain_id=c.id,
                    position=pos,
                    raw_token=surf,
                    token_normalised=normalise_arabic_persian(surf),
                    node_type="imam" if (resolved and resolved.kind == "masum") else "named_narrator",
                )
                db.add(cn)
                db.flush()
                if resolved is not None:
                    db.add(
                        MentionResolution(
                            chain_node_id=cn.id,
                            person_id=resolved.id,
                            rank=1,
                            status="resolved",
                            method="exact",
                            resolver_version=PERSON_RESOLVER_VERSION,
                        )
                    )
                elif cands:
                    for rk, cp in enumerate(cands, start=1):
                        db.add(
                            MentionResolution(
                                chain_node_id=cn.id,
                                person_id=cp.id,
                                rank=rk,
                                status="ambiguous",
                                method="surface_ambiguous",
                                resolver_version=PERSON_RESOLVER_VERSION,
                            )
                        )

        _add_chain(
            h1383,
            [
                ("أحمد بن محمد", None, [p_barqi, p_barqi2]),
                ("أبي هاشم", p_hashim, None),
                ("أبي عبد الله", p_sadiq, None),
            ],
        )
        # Note the unstripped trailing 'مثله سواء' that previously left alkafi-1384 unresolved!
        _add_chain(
            h1384,
            [
                ("الحسين بن محمد", p_hussain, None),
                ("أبي هاشم مثله سواء", None, None),
            ],
        )
        _add_chain(
            h3590,
            [
                ("علي بن محمد", p_ali_m, None),
                ("هشام بن سالم", p_hisham, None),
                ("أبي عبد الله", p_sadiq, None),
            ],
        )
        _add_chain(
            h3591,
            [
                ("هشام بن سالم", p_hisham, None),
                ("أبي عبد الله", p_sadiq, None),
            ],
        )
        db.commit()
        rebuild_fts_indexes(db)

        # Test Pillar 1: alkafi-1384 inherited matn from alkafi-1383 + stripped 'مثله سواء'
        res_p1 = run_forensic_sweep(db, topic_preset="twelve-named-list")
        assert res_p1["status"] == "ok"
        assert res_p1["summary"]["inherited_matn_reports"] >= 1
        unbroken_uids_p1 = {
            c["report_uid"]
            for c in res_p1["chain_classification"]["unbroken_individually_attested"]
        }
        mp_uids_p1 = {
            c["report_uid"]
            for c in res_p1["chain_classification"]["most_probable_unbroken"]
        }
        assert "alkafi-1384" in unbroken_uids_p1 or "alkafi-1384" in mp_uids_p1
        c1384 = next(
            c
            for c in res_p1["chain_classification"]["most_probable_unbroken"]
            if c["report_uid"] == "alkafi-1384"
        )
        assert c1384["inherits_matn_from_uid"] == "alkafi-1383"

        # Test Pillar 2: alkafi-3591 inherits upper chain from alkafi-3590 in most_probable mode
        res_p2 = run_forensic_sweep(db, topic_preset="tahrif-explicit")
        assert res_p2["status"] == "ok"
        assert res_p2["summary"]["inherited_upper_chain_count"] >= 1
        mp_uids_p2 = {
            c["report_uid"]
            for c in res_p2["chain_classification"]["most_probable_unbroken"]
        }
        assert "alkafi-3591" in mp_uids_p2
        c3591 = next(
            c
            for c in res_p2["chain_classification"]["most_probable_unbroken"]
            if c["report_uid"] == "alkafi-3591"
        )
        assert c3591["inherits_upper_chain_from_uid"] == "alkafi-3590"
        md = render_sweep_markdown(res_p2)
        assert "most_probable" in md
    finally:
        db.close()
