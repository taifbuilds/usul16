from __future__ import annotations

import pytest
from sqlalchemy import create_engine

from eshia_research.corpus import (
    ALL_SEGMENTED_HADITH_SOURCE_BOOK_IDS,
    HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS,
    NON_PUBLIC_STAGED_REFERENCE_SOURCE_BOOK_IDS,
    SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS,
)
from eshia_research.models import (
    Base,
    ReportContextAssertion,
    ReportLineageLink,
    ReportRegistry,
    StagedChainProvenance,
)
from eshia_research.report_identity import (
    format_person_profile_id,
    format_staged_uid,
    parse_narrator_or_person_route,
    parse_report_uid,
)
from eshia_research.witness_eligibility import (
    classify_witness_role,
    is_derivative_compendium_book,
    is_primary_witness_eligible,
)


def test_v6_segmented_catalog_allowlist_and_reference_isolation() -> None:
    assert len(SEGMENTED_STAGED_HADITH_SOURCE_BOOK_IDS) == 102
    assert len(ALL_SEGMENTED_HADITH_SOURCE_BOOK_IDS) == 107
    for sid in ALL_SEGMENTED_HADITH_SOURCE_BOOK_IDS:
        assert sid not in HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS
    # Non-hadith reference & kalam treatises stay strictly hidden
    for ref_sid in ("14028", "14010", "27444", "10431", "15202", "27311", "40341"):
        assert ref_sid in HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS
    assert set(NON_PUBLIC_STAGED_REFERENCE_SOURCE_BOOK_IDS).isdisjoint(
        ALL_SEGMENTED_HADITH_SOURCE_BOOK_IDS
    )


def test_v6_report_and_profile_identity_parser() -> None:
    assert parse_report_uid("alkafi-4").canonical_uid == "alkafi-4"
    assert parse_report_uid("alkafi-4961a").store == "hadith"
    assert parse_report_uid("bihar-106").slug == "bihar"

    for alias in (
        "staged-378248",
        "STAGED-378248",
        "S378248",
        "staged:14032:378248",
        "staged:ab:4860:378248",
        "collection:11025:378248",
    ):
        parsed = parse_report_uid(alias)
        assert parsed.store == "staged"
        assert parsed.record_id == 378248
        assert parsed.canonical_uid == format_staged_uid(378248)

    with pytest.raises(ValueError):
        parse_report_uid("staged-0")
    with pytest.raises(ValueError):
        parse_report_uid("staged:11025:notanumber")

    assert format_person_profile_id(11938) == "p-11938"
    assert parse_narrator_or_person_route("p-11938") == ("person", 11938)
    assert parse_narrator_or_person_route("1234") == ("narrator", 1234)


def test_v6_witness_eligibility_fence() -> None:
    # Four Books -> primary eligible
    assert is_primary_witness_eligible(source_book_id="11005", store="hadith") is True
    assert is_primary_witness_eligible(
        source_book_id="11005", store="hadith", is_retired=True
    ) is False

    # Bihar & late compendia -> NEVER primary eligible, even with layer='primary_text'!
    assert is_derivative_compendium_book("71860") is True
    assert is_derivative_compendium_book("11025") is True
    assert (
        is_primary_witness_eligible(
            source_book_id="71860", store="hadith", layer="primary_text"
        )
        is False
    )
    assert (
        is_primary_witness_eligible(
            source_book_id="11025",
            store="staged",
            tier="collection",
            layer="primary_text",
        )
        is False
    )
    assert (
        classify_witness_role(
            source_book_id="11025",
            store="staged",
            tier="collection",
            layer="primary_text",
        )
        == "derivative_compendium"
    )

    # Stage-2 1B/1C primary works -> primary eligible ONLY on primary_text / embedded_letter
    assert (
        is_primary_witness_eligible(
            source_book_id="27045",
            store="staged",
            tier="1B",
            layer="primary_text",
        )
        is True
    )
    assert (
        is_primary_witness_eligible(
            source_book_id="27045",
            store="staged",
            tier="1B",
            layer="unmarked_text",
        )
        is False
    )
    # Quarantined Tafsir al-'Ayyashi 12013 -> never primary eligible
    assert (
        is_primary_witness_eligible(
            source_book_id="12013",
            store="staged",
            tier="1C",
            layer="primary_text",
        )
        is False
    )


def test_v6_additive_orm_tables_create_cleanly() -> None:
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    names = set(Base.metadata.tables.keys())
    assert {
        ReportRegistry.__tablename__,
        ReportContextAssertion.__tablename__,
        ReportLineageLink.__tablename__,
        StagedChainProvenance.__tablename__,
    }.issubset(names)
