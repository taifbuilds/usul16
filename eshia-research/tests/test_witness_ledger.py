"""Unit tests for v3.1 deterministic witness ledger (`witness_ledger.py`) & Judge Mode MCP."""

from __future__ import annotations

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from eshia_research.corpus import (
    HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS,
    STAGE2_CHAINED_SOURCE_BOOK_IDS,
)
from eshia_research.db import Base
from eshia_research.fts import rebuild_fts_indexes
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
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION
from eshia_research.witness_ledger import compute_witness_ledger


def _make_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return Session(engine)


def _seed_book_page(
    db: Session, *, sbid: str, title: str, vol: int, pg: int, text: str
) -> tuple[Book, Page]:
    book = db.scalar(select(Book).where(Book.source_book_id == sbid))
    if book is None:
        book = Book(
            source_book_id=sbid,
            title_original=title,
            title_normalised=normalise_arabic_persian(title),
            source_url=f"https://lib.eshia.ir/{sbid}",
            volume_count=1,
        )
        db.add(book)
        db.flush()
    v = db.scalar(select(Volume).where(Volume.book_id == book.id, Volume.volume_number == vol))
    if v is None:
        v = Volume(book_id=book.id, volume_number=vol, source_url=f"https://lib.eshia.ir/{sbid}/{vol}/1")
        db.add(v)
        db.flush()
    p = Page(
        book_id=book.id,
        volume_id=v.id,
        volume_number=vol,
        page_number=pg,
        text_raw=text,
        text_normalised=normalise_arabic_persian(text),
        html_raw=text,
        source_url=f"https://lib.eshia.ir/{sbid}/{vol}/{pg}",
        checksum=f"{sbid}-{vol}-{pg}",
    )
    db.add(p)
    db.flush()
    return book, p


def _seed_person(db: Session, name_ar: str, *, kind: str = "individual") -> Person:
    p = Person(
        canonical_name_ar=name_ar,
        canonical_name_norm=normalise_arabic_persian(name_ar),
        kind=kind,
        origin="mujam_entry",
    )
    db.add(p)
    db.flush()
    db.add(
        PersonSurfaceForm(
            person_id=p.id,
            form_raw=name_ar,
            form_norm=normalise_arabic_persian(name_ar),
            derivation="full",
            shared_count=1,
        )
    )
    db.flush()
    return p


def test_witness_ledger_counts_endpoints_dual_role_links_and_hashes():
    db = _make_session()
    try:
        kafi, pg_k = _seed_book_page(db, sbid="11005", title="الكافي", vol=3, pg=355, text="سها")
        tahdhib, pg_t = _seed_book_page(db, sbid="10083", title="تهذيب الأحكام", vol=2, pg=346, text="سها")
        _seed_book_page(db, sbid="15101", title="المحاسن", vol=1, pg=50, text="سها")
        _seed_book_page(
            db,
            sbid="14028",
            title="رجال النجاشي",
            vol=1,
            pg=193,
            text="سماعة بن مهران الحضرمي ثقة ثقة.\nمحمد بن يحيى العطار ثقة.\nأبو بصير ثقة.\nسعيد الأعرج ثقة.\n",
        )

        p_attar = _seed_person(db, "محمد بن يحيى العطار")
        p_samaa = _seed_person(db, "سماعة بن مهران")
        p_basir = _seed_person(db, "أبو بصير")
        p_saeed = _seed_person(db, "سعيد الأعرج")
        p_sadiq = _seed_person(db, "جعفر بن محمد الصادق", kind="masum")

        def _add_fb(book: Book, pg: Page, pub: str, seq: int, matn: str, nodes: list[tuple[str, Person]]):
            h = Hadith(
                book_id=book.id,
                sequence_in_book=seq,
                sequence_in_page=1,
                volume_start=pg.volume_number,
                page_start=pg.page_number,
                page_end=pg.page_number,
                page_start_id=pg.id,
                public_id=pub,
                isnad_raw=" عن ".join(n[0] for n in nodes),
                matn_raw=matn,
                matn_normalised=normalise_arabic_persian(matn),
                full_text_raw=matn,
                full_text_normalised=normalise_arabic_persian(matn),
                source_url=pg.source_url,
            )
            db.add(h)
            db.flush()
            c = Chain(hadith_id=h.id, chain_number=1, raw_isnad=h.isnad_raw or "", node_count=len(nodes))
            db.add(c)
            db.flush()
            for idx, (surf, person) in enumerate(nodes):
                cn = ChainNode(
                    chain_id=c.id,
                    position=idx,
                    raw_token=surf,
                    token_normalised=normalise_arabic_persian(surf),
                    node_type="imam" if person.kind == "masum" else "named_narrator",
                )
                db.add(cn)
                db.flush()
                db.add(
                    MentionResolution(
                        chain_node_id=cn.id,
                        person_id=person.id,
                        rank=1,
                        status="resolved",
                        method="exact",
                        resolver_version=PERSON_RESOLVER_VERSION,
                    )
                )

        # Witness 1: Sama'a is DIRECT endpoint below al-Sadiq (no_imam_terminal style)
        _add_fb(
            kafi, pg_k, "alkafi-5164", 1,
            "صلى بالناس الظهر ركعتين ثم سها فسلم",
            [("محمد بن يحيى", p_attar), ("سماعة بن مهران", p_samaa)],
        )
        # Witness 2: Sama'a is INTERMEDIARY for Abu Basir -> al-Sadiq (DUAL ROLE!)
        _add_fb(
            tahdhib, pg_t, "tahdhib-2971", 2,
            "إن رسول الله لم ينفتل من موضعه",
            [("سماعة", p_samaa), ("أبي بصير", p_basir), ("أبي عبد الله", p_sadiq)],
        )
        # Witness 3: Stage 2 report with Sa'id al-A'raj as endpoint
        sr = StagedReport(
            source_book_id="15101",
            tier="1B",
            compiler_death_ah=274,
            volume=1,
            start_page=50,
            end_page=50,
            layer="primary_text",
            isnad_raw="عن سعيد الأعرج عن أبي عبد الله",
            matn_raw="إن الله هو الذي أنساه رحمة للأمة",
            matn_norm=normalise_arabic_persian("إن الله هو الذي أنساه رحمة للأمة"),
            source_url="https://lib.eshia.ir/15101/1/50",
        )
        db.add(sr)
        db.flush()
        sc = StagedChain(staged_report_id=sr.id, chain_index=0, isnad_raw=sr.isnad_raw)
        db.add(sc)
        db.flush()
        db.add_all([
            StagedChainNode(
                staged_chain_id=sc.id, position=0, surface_form="سعيد الأعرج",
                surface_norm=normalise_arabic_persian("سعيد الأعرج"),
                resolved_person_id=p_saeed.id, resolution_status="resolved",
            ),
            StagedChainNode(
                staged_chain_id=sc.id, position=1, surface_form="أبي عبد الله",
                surface_norm=normalise_arabic_persian("أبي عبد الله"),
                resolved_person_id=p_sadiq.id, resolution_status="resolved",
            ),
        ])
        db.commit()
        rebuild_fts_indexes(db)

        staged_uid = f"staged:15101:1:50:{sr.id}"
        res = mcp_server.compute_witness_ledger(
            ["alkafi-5164", "alkafi-5164", "tahdhib-2971", staged_uid, "alkafi-999999"],
            mode="most_probable",
            db=db,
        )
        assert res["status"] == "ok"
        assert res["total_witnesses"] == 3
        assert res["four_books_count"] == 2
        assert res["stage2_count"] == 1
        assert res["not_found_uids"] == ["alkafi-999999"]
        assert set(res["per_book_counts"].keys()) == {"11005", "10083", "15101"}

        # 3 distinct companion endpoints: Sama'a, Abu Basir, Sa'id al-A'raj
        assert res["distinct_endpoint_count"] == 3
        ep_names = {e["canonical_name_ar"] for e in res["distinct_endpoints"]}
        assert ep_names == {"سماعة بن مهران", "أبو بصير", "سعيد الأعرج"}

        # Dual-role detection: Sama'a appears as endpoint in alkafi-5164 AND intermediary in tahdhib-2971!
        assert res["shared_lower_link_count"] == 1
        sl = res["shared_lower_links"][0]
        assert sl["canonical_name_ar"] == "سماعة بن مهران"
        assert sl["dual_role"] is True
        assert sl["as_endpoint_uids"] == ["alkafi-5164"]
        assert sl["as_intermediary_uids"] == ["tahdhib-2971"]

        # Distinct verbatim snippet hashes prevent cross-witness blending
        hashes = {w["matn_sha256_short"] for w in res["witnesses"]}
        assert len(hashes) == 3

        # Invalid mode handled cleanly
        err = compute_witness_ledger(db, witness_ids=["alkafi-5164"], mode="bad_mode")
        assert err["status"] == "error"
    finally:
        db.close()


def test_v31_judge_mode_instructions_and_monograph_isolation():
    instr = mcp_server.build_mcp_server().instructions or ""
    assert "v3.1 Judge Mode" in instr
    assert "compute_witness_ledger" in instr
    assert "Logical Reduction" in instr
    # Newly registered monographs stay strictly out of public catalog and Stage 2 chains
    for eid in ("10431", "15202"):
        assert eid in HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS
        assert eid not in STAGE2_CHAINED_SOURCE_BOOK_IDS
