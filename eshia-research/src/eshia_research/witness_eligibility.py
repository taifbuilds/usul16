"""Single epistemic fence for primary witness eligibility in Usul16 v6.

Even though v6 chains and person-resolves ALL 107 segmented collections
(`351,596` reports — including Bihar al-Anwar, Wasa'il al-Shi'a, al-Wafi,
Jami' Ahadith al-Shi'a, and Mustadrak al-Wasa'il) so readers can click every
narrator and trace cross-book quotations, derivative compendia and quarantined
works MUST NEVER inflate primary witness counts, endpoint counts, vertex-disjoint
route packing, or primary resolution priors.
"""

from __future__ import annotations

from typing import Literal

from eshia_research.corpus import (
    BIHAR_DAR_IHYA_SOURCE_BOOK_ID,
    CANONICAL_FOUR_BOOK_SOURCE_IDS,
    QUARANTINED_SOURCE_BOOK_IDS,
    STAGE2_CHAINED_SOURCE_BOOK_IDS,
)

WitnessRole = Literal[
    "primary_witness",
    "derivative_compendium",
    "unchained_monograph",
    "editorial_or_quarantined",
]

FOUR_BOOK_SOURCE_ID_SET: frozenset[str] = frozenset(CANONICAL_FOUR_BOOK_SOURCE_IDS)
STAGE2_PRIMARY_CHAINED_ID_SET: frozenset[str] = frozenset(STAGE2_CHAINED_SOURCE_BOOK_IDS)
QUARANTINED_SOURCE_ID_SET: frozenset[str] = frozenset(QUARANTINED_SOURCE_BOOK_IDS)

DERIVATIVE_COMPENDIUM_SOURCE_BOOK_IDS: frozenset[str] = frozenset(
    {
        BIHAR_DAR_IHYA_SOURCE_BOOK_ID,  # 71860 Bihar al-Anwar
        "11025",  # Wasa'il al-Shi'a
        "11015",  # Mustadrak al-Wasa'il
        "10565",  # Jami' Ahadith al-Shi'a
        "71660",  # al-Wafi
        "71664",  # al-Burhan fi Tafsir al-Qur'an
        "12024",  # Tafsir Nur al-Thaqalayn
        "71405",  # Ithbat al-Hudat
        "86805",  # 'Awalim al-'Ulum
        "13244",  # Mustadrak 'Awalim al-'Ulum
        "16007",  # al-Jawahir al-Saniyya
        "27083",  # al-Iqaz min al-Haj'a
        "16028",  # Hilyat al-Abrar
        "86666",  # Ta'wil al-Ayat al-Zahira
    }
)

_PRIMARY_ELIGIBLE_LAYERS: frozenset[str | None] = frozenset(
    {None, "primary_text", "embedded_letter"}
)
_EDITORIAL_LAYERS: frozenset[str] = frozenset(
    {"modern_mustadrak", "editorial_supplement", "author_commentary", "unmarked_text"}
)


def is_derivative_compendium_book(source_book_id: str | None) -> bool:
    return bool(source_book_id and source_book_id in DERIVATIVE_COMPENDIUM_SOURCE_BOOK_IDS)


def is_primary_witness_eligible(
    *,
    source_book_id: str | None,
    store: str,
    tier: str | None = None,
    layer: str | None = None,
    is_retired: bool = False,
    is_quarantined: bool = False,
) -> bool:
    """Fail-closed predicate deciding whether a report may count as a primary witness."""
    if is_retired or is_quarantined or not source_book_id:
        return False
    if (
        source_book_id == BIHAR_DAR_IHYA_SOURCE_BOOK_ID
        or source_book_id in DERIVATIVE_COMPENDIUM_SOURCE_BOOK_IDS
        or source_book_id in QUARANTINED_SOURCE_ID_SET
        or tier == "collection"
    ):
        return False
    if store == "hadith":
        return source_book_id in FOUR_BOOK_SOURCE_ID_SET and (layer not in _EDITORIAL_LAYERS)
    if store == "staged":
        return (
            source_book_id in STAGE2_PRIMARY_CHAINED_ID_SET
            and tier in {"1B", "1C"}
            and layer in _PRIMARY_ELIGIBLE_LAYERS
        )
    return False


def classify_witness_role(
    *,
    source_book_id: str | None,
    store: str,
    tier: str | None = None,
    layer: str | None = None,
    is_retired: bool = False,
    is_quarantined: bool = False,
) -> WitnessRole:
    if is_retired or is_quarantined or not source_book_id or (layer in _EDITORIAL_LAYERS):
        return "editorial_or_quarantined"
    if is_primary_witness_eligible(
        source_book_id=source_book_id,
        store=store,
        tier=tier,
        layer=layer,
        is_retired=is_retired,
        is_quarantined=is_quarantined,
    ):
        return "primary_witness"
    if source_book_id in DERIVATIVE_COMPENDIUM_SOURCE_BOOK_IDS:
        return "derivative_compendium"
    if source_book_id in QUARANTINED_SOURCE_ID_SET:
        return "editorial_or_quarantined"
    return "unchained_monograph"
