"""The public tools, written once and served three ways.

Each function below is a tool: its signature is the parameter schema, its
docstring the description. MCP (stdio, Streamable HTTP, SSE) and the REST
actions are all generated from `TOOLS`, so they cannot drift apart.
"""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import json
import logging
import sys
import threading
import time
import zlib
from collections import OrderedDict
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field

from eshia_research.config import get_settings
from eshia_research.forensic_sweep import SWEEP_PRESETS
from eshia_research.mcp import server
from eshia_research.mcp.corpus_tools import KEY_BOOKS, report_links

logger = logging.getLogger(__name__)


def _books(*ids: str) -> str:
    return ", ".join(f"{sbid} {KEY_BOOKS[sbid]}" for sbid in ids)


_FOUR_BOOKS = _books("11005", "11021", "10083", "11002")
_COMPENDIA = _books("11025", "11015", "10565", "71660", "71860", "71664", "12024", "71405")
_EARLY = _books("27045", "15084", "15220", "15136", "86022")
_RIJAL = _books("14028", "12146", "14010", "10241", "14022", "14036")

Text = Annotated[str, BeforeValidator(lambda value: str(value) if isinstance(value, int) else value)]
_Id = Annotated[Text, Field(max_length=64)]
_Phrase = Annotated[str, Field(min_length=1, max_length=300)]

SourceBookIds = Annotated[
    list[_Id] | None,
    Field(
        max_length=200,
        description=(
            "Restrict to these eShia `source_book_id`s; omit to search everything the tool covers. "
            f"Key ids: {_FOUR_BOOKS}; {_COMPENDIA}. `list_corpus_books` gives the rest."
        ),
    ),
]
IncludeQuarantined = Annotated[
    bool,
    Field(
        description=(
            "Include Bihar al-Anwar (71860) and the works marked action=QUARANTINE (stripped chains or disputed "
            "attribution). Useful for finding text; never count them as independent chain witnesses."
        )
    ),
]
SourceBookId = Annotated[
    _Id | None, Field(description=f"eShia id of the book, as printed in every citation, e.g. {_books('11005', '14028')}.")
]
InternalBookId = Annotated[
    int | None, Field(description="Internal numeric book id. Prefer `source_book_id`; an eShia id is accepted here too.")
]


def query_topic_hadiths(
    queries: Annotated[
        list[_Phrase],
        Field(
            min_length=1,
            max_length=24,
            description=(
                "Arabic words or short phrases, searched separately and pooled. Matching is on the printed word form, "
                "so pass several: nouns and verbs, with and without ال or و/ف. Two or more words are matched as an "
                'exact phrase. Examples: ["توقيع", "فوقع", "رقعة", "الناحية"] or ["البداء", "بدا لله"]. Vowel marks '
                "and alif/ya variants do not matter. Avoid one very common word alone (الصلاة): it is slow and drowns "
                "the topic."
            ),
        ),
    ],
    chapter_cues: Annotated[
        list[_Phrase] | None,
        Field(
            max_length=24,
            description=(
                "Words from chapter (bab) headings, e.g. [\"البداء\"] or [\"المتعة\"]. Every report under a matching "
                "heading is added even when its own wording lacks your queries, which is how reports on a topic that "
                "never name it are found. Defaults to `queries`; set it explicitly for full recall."
            ),
        ),
    ] = None,
    source_book_ids: SourceBookIds = None,
    include_collections: Annotated[
        bool,
        Field(
            description=(
                "Also search Bihar and the quarantined collections. False keeps the Four Books, the early primary "
                "books and the non-quarantined works."
            )
        ),
    ] = True,
    include_supplemental_layers: Annotated[
        bool,
        Field(
            description=(
                "Also return compilers' own commentary and text no report claims (`unmarked_text`, "
                "`author_commentary`, `editorial_supplement`). Set True when asking what a compiler such as al-Saduq "
                "says himself; it is not hadith evidence."
            )
        ),
    ] = False,
    verify_orphans: Annotated[
        bool,
        Field(
            description="Look for an earlier original of every report found only in a late compendium. Skipped above 1,200 matches."
        ),
    ] = True,
    evaluate_primary_chains: Annotated[
        bool,
        Field(
            description="Score the primary chains (gaps, weakened narrators, separate routes). False is about twice as fast."
        ),
    ] = True,
    group_offset: Annotated[
        int,
        Field(ge=0, description="Skip this many groups. For the next page, pass the `rank` of the last group you received."),
    ] = 0,
    max_groups_returned: Annotated[
        int,
        Field(
            ge=1,
            le=200,
            description="Groups on this page, strongest primary evidence first. The totals always describe the whole result.",
        ),
    ] = 20,
) -> dict[str, Any]:
    """START HERE for any belief (aqida) or ruling (fiqh) question. Searches all 107 split Shia hadith books (351,596 reports: the Four Books, 45 early primary books, Bihar, and 57 compendia and monographs) and groups repeats of one report under its earliest surviving witness, so a hadith quoted in ten books counts once.

    Reading the answer:
    - `coverage_ledger`: exactly how many books and reports were searched, raw matches, unique groups, and re-quotes collapsed. Quote it when you say something was not found.
    - `evidence_overview`: summary tier, attributed speakers, the witness ledger, and the chain sweep over the primary books.
    - `hadith_groups[]`: `canonical_head` holds the verbatim isnad and matn with volume, page and source_url; `primary_witnesses` are the early copies with `chain_evaluation`; `secondary_citations` are later re-quotes and never extra evidence.
    - `origin_class`: `early_primary` (stands in the Four Books or an early chained book), `unchained_monograph` (earliest copy is an old work without chains), `late_compendium_orphan` (found only in a late compendium; see `cited_sources_in_compendia`).

    Also search for the counter-position before concluding. A new topic can take a minute or more; a repeated call is instant."""
    raise NotImplementedError  # served by `_topic_page` over the cached full result


def _full_topic(**arguments: Any) -> dict[str, Any]:
    return server.query_topic_hadiths(**arguments, max_groups_returned=sys.maxsize)


def _topic_page(result: dict[str, Any], *, group_offset: int, max_groups_returned: int) -> dict[str, Any]:
    if result.get("status") != "ok":
        return result
    all_groups = result["hadith_groups"]
    page = list(all_groups[group_offset : group_offset + max_groups_returned])
    next_offset = (
        group_offset + len(page)
        if (group_offset + len(page)) < len(all_groups)
        else None
    )
    dedup = {
        **result["coverage_ledger"]["deduplication"],
        "group_offset": group_offset,
        "groups_returned": len(page),
        "next_group_offset": next_offset,
    }
    return {
        **result,
        "coverage_ledger": {**result["coverage_ledger"], "deduplication": dedup},
        "hadith_groups": page,
    }


def list_corpus_books(
    tier: Annotated[
        Text | None,
        Field(
            max_length=40,
            description=(
                "Keep one tier or stratum: `four_books`; `1B` (early primary hadith), `1C` (early tafsir and qira'at); "
                "`collection` (compendia, monographs, Bihar); `1A` (rijal dictionaries); `1D` (kalam and usul); "
                "`sunni_rijal`; or a stratum: `stage2_primary`, `secondary_collection`, `reference`."
            ),
        ),
    ] = None,
    query: Annotated[
        Text | None,
        Field(max_length=120, description="Part of a title or author in Arabic, a key title in Latin letters (`Kamal al-Din`), or an exact id."),
    ] = None,
    split_only: Annotated[
        bool, Field(description="True lists only the 107 hadith books split into single reports; False adds the reference shelf searched by page.")
    ] = False,
    include_quarantined: Annotated[
        bool, Field(description="False leaves out Bihar and the works marked action=QUARANTINE.")
    ] = True,
) -> dict[str, Any]:
    """List what the corpus holds, to find a `source_book_id` or to state the scope of a search. Returns the totals (split books and reports, chains, pages, registered chain names, persons) and, for each book: id, title, author, compiler's death year, tier, stratum, report, chain and page counts, and its warnings: `action` (QUARANTINE), `digital_warning`, `attribution_status`, `trap`. The unfiltered list is long: filter by `tier` or `query` when you can."""
    return server.list_corpus_books(tier=tier, query=query, split_only=split_only, include_quarantined=include_quarantined)


def get_report_detail(
    uid: Annotated[
        Text,
        Field(
            min_length=1,
            max_length=80,
            description=(
                "Any report id another tool returned: `alkafi-858`, `faqih-5400`, `tahdhib-2990`, `istibsar-1065`, "
                "`bihar-123`, `staged:27045:2:516:106253`, `collection:11025:21:5:159204`; or a short form: "
                "`S106253` or `106253` (staged row), `K858`, `F5400`, `T2990`, `I1065`, `B123`."
            ),
        ),
    ],
    find_parallels: Annotated[
        bool,
        Field(description="Also find the same report in the other 106 books: early witnesses apart from later re-quotes."),
    ] = True,
) -> dict[str, Any]:
    """Open any one of the 351,596 reports by id. Use it to read a report in full before quoting it, and to trace where else it stands. Returns the verbatim isnad and matn with volume, page and source_url, the book's warnings, every parsed chain with each narrator's identification, and `parallels`. Four Books and Bihar reports come as a full `dossier` (gradings, translation, Mir'at al-'Uqul commentary, topics). `attributed_speaker` is guessed from the wording: confirm it from the isnad."""
    return server.get_report_detail(uid, find_parallels)


def get_hadith_dossier(
    public_id: Annotated[
        str,
        Field(min_length=1, max_length=80, description="Public id of a Four Books or Bihar report, e.g. `alkafi-858`. For any other id use `get_report_detail`."),
    ],
    include_unmatched_commentaries: Annotated[
        bool, Field(description="Also return commentary passages that could not be aligned to this report with confidence.")
    ] = False,
) -> dict[str, Any]:
    """Full dossier of one Four Books or Bihar report: raw and effective isnad and matn, chain nodes with ranked narrator identifications and their reasons, Mashyakha routes (how al-Saduq and al-Tusi complete shortened chains), gradings, topics, translations, and aligned commentary (Mir'at al-'Uqul, al-Mazandarani). Gradings are later scholars' judgements: name whose they are."""
    dossier = server.get_hadith_dossier(public_id, include_unmatched_commentaries)
    if not dossier:
        return {"status": "not_found", "public_id": public_id}
    with server.readonly_session() as session:
        return dossier | report_links(session, public_id.strip())


def compute_witness_ledger(
    witness_ids: Annotated[
        list[_Id],
        Field(
            min_length=1,
            max_length=400,
            description=(
                "Report ids to count, after you have read each one and kept those that really attest the claim: "
                "`alkafi-*`, `faqih-*`, `tahdhib-*`, `istibsar-*`, `staged:*`. Late re-quotes do not belong here."
            ),
        ),
    ],
    mode: Annotated[
        Literal["most_probable", "conservative"],
        Field(description="`most_probable` settles ambiguous names by compiler and teacher-student habit, and says where; `conservative` uses only certain identifications."),
    ] = "most_probable",
    proposition_queries: Annotated[
        list[_Phrase] | None,
        Field(
            max_length=20,
            description=(
                "Optional Arabic phrase(s) stating the specific claim you are counting witnesses for, e.g. "
                '["العمري وابنه ثقتان"]. Verifies which part of each report (`main_matn`, `embedded_sub_narration`, '
                "or `appended_tail_note`) actually carries the claim and counts verified independent witnesses."
            ),
        ),
    ] = None,
) -> dict[str, Any]:
    """Count witnesses and detect transmission dependencies exactly. Returns raw and independent witness totals (collapsing later books that explicitly transmit through an earlier held compiler such as al-Kulayni or al-Saduq, embedded sub-chains, and same-book repeats), per-book counts, distinct and independent companion endpoints, narrators shared between chains, narrator profiles, embedded sub-narrations, optional `proposition_verification`, and a verbatim snippet with hash for each witness. Copy every number you state from here or from `run_forensic_sweep`; never count by hand."""
    return server.compute_witness_ledger(
        witness_ids, mode=mode, proposition_queries=proposition_queries
    )


def run_forensic_sweep(
    queries: Annotated[
        list[_Phrase] | None,
        Field(max_length=40, description='Arabic phrases, as in `query_topic_hadiths`, e.g. ["سهو النبي", "سها في صلاته"]. Give this or `topic_preset`.'),
    ] = None,
    topic_preset: Annotated[
        Text | None,
        Field(max_length=60, description=f"A tested query pack instead of `queries`: {', '.join(f'`{name}`' for name in SWEEP_PRESETS)}."),
    ] = None,
    source_book_ids: SourceBookIds = None,
    tiers: Annotated[
        list[_Id] | None, Field(max_length=10, description="Restrict the early primary books to tiers, e.g. [\"1B\"] or [\"1C\"].")
    ] = None,
    include_quarantined: IncludeQuarantined = False,
    include_supplemental_layers: Annotated[
        bool, Field(description="Also sweep compilers' commentary and unclaimed text, which is not hadith evidence.")
    ] = False,
    include_full_rijal_matrix: Annotated[
        bool, Field(description="Return the rijal record of every narrator instead of the first 60. Very large.")
    ] = False,
) -> dict[str, Any]:
    """Analyse the chains behind a topic across the Four Books and the 45 early chained books. Returns census totals, families of near-identical texts, kinds of chain gaps, the number of truly separate routes under three strictness settings, chronological strata, and which chains survive the classical narrator criticism, with the narrators that break the others. Use it after `query_topic_hadiths`, when the question is how strong the transmission is."""
    return server.run_forensic_sweep(
        queries=queries,
        topic_preset=topic_preset,
        source_book_ids=source_book_ids,
        tiers=tiers,
        include_quarantined=include_quarantined,
        include_supplemental_layers=include_supplemental_layers,
        include_full_rijal_matrix=include_full_rijal_matrix,
    )


def audit_claim_cluster(
    query: Annotated[
        str | None, Field(max_length=300, description="Arabic or English words the reports share. Give this, `public_ids`, or both.")
    ] = None,
    public_ids: Annotated[
        list[_Id] | None, Field(max_length=100, description='Reports to compare, e.g. ["alkafi-858", "tahdhib-2990"]. Four Books and Bihar ids only.')
    ] = None,
    source_book_ids: SourceBookIds = None,
    limit: Annotated[int, Field(ge=1, le=100, description="Most reports to take from `query`.")] = 25,
    include_uncertain: Annotated[
        bool, Field(description="Also link chains through uncertain narrator identifications; more links, some of them wrong.")
    ] = False,
    include_quarantined: IncludeQuarantined = False,
) -> dict[str, Any]:
    """Find the common links (madar) of a set of Four Books reports: the narrators through whom the chains pass, how widely they fan out, which routes are connected, and which chains are the same. Use it to test whether several reports are really one man's report. Unresolved names and Mashyakha routes are listed as caveats."""
    return server.audit_claim_cluster(
        query=query,
        public_ids=public_ids,
        source_book_ids=source_book_ids,
        limit=limit,
        include_uncertain=include_uncertain,
        include_quarantined=include_quarantined,
    )


def lookup_chain_name(
    name: Annotated[
        str,
        Field(
            min_length=2,
            max_length=200,
            description="The narrator's name in Arabic as the chain prints it, e.g. `أبي بصير`, `محمد بن سنان`, `زرارة بن أعين`. Part of a name also matches.",
        ),
    ],
    limit: Annotated[int, Field(ge=1, le=50, description="Most names to return; exact matches come first, then the most frequent.")] = 15,
) -> dict[str, Any]:
    """Find out who a name in a chain is. Searches the register of all 36,565 names that stand in the chains of the Four Books, Bihar and the 45 early books, matched against al-Khu'i's Mu'jam, al-Namazi (12156) and six Sunni biographical dictionaries. Returns `status` (`identified`, `shared` = several men bear it, `imam`, `possible_match`, `unlisted`, `sunni_books`...), the person or the candidates, how often the name occurs, and `profile`: whom he narrates from, who narrates from him, and where. Pass the `person_id` to `get_narrator_dossier`."""
    return server.lookup_chain_name(name, limit)


def get_narrator_dossier(
    person_id: Annotated[
        int | None, Field(description="Person id from `lookup_chain_name` or any chain node. Exact, so prefer it to `name`.")
    ] = None,
    name: Annotated[
        str | None,
        Field(max_length=200, description="Full Arabic name, e.g. `زرارة بن أعين`. An ambiguous name returns candidates instead of a guess."),
    ] = None,
    max_matches: Annotated[int, Field(ge=1, le=25, description="Most candidates when the name is ambiguous.")] = 10,
    include_occurrences_limit: Annotated[
        int, Field(ge=0, le=100, description="How many of his places in the chains to list.")
    ] = 15,
    statement_offset: Annotated[
        int, Field(ge=0, description="Zero-based offset into `statements_side_by_side` for paging large dossiers.")
    ] = 0,
    statement_limit: Annotated[
        int, Field(ge=1, le=200, description="Maximum `statements_side_by_side` rows returned on this page.")
    ] = 60,
    verbose: Annotated[bool, Field(description="Longer Mu'jam text and every external witness. Several times larger.")] = False,
) -> dict[str, Any]:
    """Everything the rijal books say of one narrator, side by side and verbatim: al-Najashi, al-Tusi (Rijal and Fihrist), al-Kashshi, Ibn al-Ghada'iri (disputed attribution), al-'Allama al-Hilli and al-Khu'i's Mu'jam, with his generation, other names, kin and places in the chains. Report conflicting verdicts as conflicting. An absent verdict means only that these books hold none."""
    return server.get_narrator_dossier(
        person_id=person_id,
        name=name,
        max_matches=max_matches,
        include_occurrences_limit=include_occurrences_limit,
        statement_offset=statement_offset,
        statement_limit=statement_limit,
        verbose=verbose,
    )


def search_reference_texts(
    query: Annotated[
        str, Field(min_length=1, max_length=300, description="Arabic words that must stand on the same page, e.g. `يونس بن ظبيان غال`. Set `phrase` for an exact phrase.")
    ],
    source_book_ids: Annotated[
        list[_Id] | None,
        Field(
            max_length=200,
            description=f"Restrict to these books. Rijal: {_RIJAL}. Early hadith books by page: {_EARLY}. Theology: 71470 al-I'tiqadat, 15141 Tashih al-I'tiqad, 15133 Awa'il al-Maqalat, 10431 Tanzih al-Anbiya'.",
        ),
    ] = None,
    tiers: Annotated[
        list[_Id] | None, Field(max_length=10, description="`1A` rijal, `1B` early hadith, `1C` tafsir and qira'at, `1D` kalam and usul, `2/3` quarantined works.")
    ] = None,
    sprints: Annotated[list[int] | None, Field(max_length=10, description="Ingestion batch numbers. Rarely useful; leave empty.")] = None,
    actions: Annotated[
        list[_Id] | None, Field(max_length=10, description="Manifest actions: `REFERENCE`, `CATALOGUE`, `STAGE_ONLY`, `QUARANTINE`.")
    ] = None,
    include_mujam: Annotated[
        bool, Field(description="Also search al-Khu'i's Mu'jam (14036), a modern synthesis that quotes the early books.")
    ] = False,
    phrase: Annotated[bool, Field(description="Match the words as one exact phrase.")] = False,
    limit: Annotated[int, Field(ge=1, le=100, description="Most passages to return.")] = 20,
) -> dict[str, Any]:
    """Search the pages of the reference shelf: rijal dictionaries, early hadith books, tafsir and qira'at, and the theology and usul works of al-Saduq, al-Mufid, al-Murtada, al-Tusi and later authors. Use it for what scholars say, for a narrator's verdict in its own words, or for text that no split report holds. Returns verbatim passages with volume, page, source_url and each book's warnings."""
    return server.search_reference_texts(
        query=query,
        source_book_ids=source_book_ids,
        tiers=tiers,
        sprints=sprints,
        actions=actions,
        include_mujam=include_mujam,
        phrase=phrase,
        limit=limit,
    )


def search_library(
    query: Annotated[str, Field(min_length=1, max_length=300, description="Arabic or English words, or a hadith number.")],
    limit: Annotated[int, Field(ge=1, le=100, description="Most hits to return.")] = 20,
    include_quarantined: IncludeQuarantined = False,
) -> dict[str, Any]:
    """Quick search of the whole public library for a phrase, including English translations. Returns short snippets with book, volume, page, source_url and the hadith id. Good for locating a half-remembered text; for a question about a topic use `query_topic_hadiths`, which is exhaustive and removes repeats."""
    hits = server.search_library(query, limit=limit, include_quarantined=include_quarantined)
    return {"status": "ok", "count": len(hits), "results": hits}


def get_page(
    page: Annotated[int, Field(ge=0, description="Printed page number.")],
    volume: Annotated[int, Field(ge=0, description="Volume number; 1 for a single-volume book.")] = 1,
    source_book_id: SourceBookId = None,
    book_id: InternalBookId = None,
) -> dict[str, Any]:
    """Read one printed page verbatim, with its citation and the book's warnings. Use it to check a quotation in context, and ask for the next page when the text runs on. Give `source_book_id` with `volume` and `page` exactly as the citation prints them."""
    return server.get_page(book_id=book_id, volume=volume, page=page, source_book_id=source_book_id) or {
        "status": "not_found",
        "source_book_id": source_book_id,
        "book_id": book_id,
        "volume": volume,
        "page": page,
    }


def get_book_metadata(source_book_id: SourceBookId = None, book_id: InternalBookId = None) -> dict[str, Any]:
    """Title, author, category, volume count, source link and editorial warnings of one book. Use it before judging a book's attribution; `list_corpus_books` finds the id."""
    return server.get_book_metadata(book_id=book_id, source_book_id=source_book_id) or {
        "status": "not_found",
        "source_book_id": source_book_id,
        "book_id": book_id,
    }


def measure_topic_recall() -> dict[str, Any]:
    """How complete is the topic search? Runs two benchmarks: (1) known topical chapters with their headings hidden (wording alone vs wording + cross-book grouping vs headings enabled), and (2) `scattered_cross_chapter_benchmark` over theological and legal reports buried inside unrelated chapters (inheritance, marriage, divorce, usury, slaughter, fasting, zakat, Nawadir and al-Rawda) where chapter titles give no clue. Takes no parameters and about a minute the first time. For judging the engine, not for answering religious questions."""
    return server.measure_topic_recall()


def reconstruct_isnad_variants(
    witness_ids: Annotated[
        list[_Id] | None,
        Field(
            max_length=30,
            description='Parallel report ids to align, e.g. ["alkafi-5780", "tahdhib-4195", "istibsar-1899"]. Optional if `seed_uid` is supplied.',
        ),
    ] = None,
    seed_uid: Annotated[
        _Id | None,
        Field(
            description="Any one report id (e.g. `istibsar-1899`); automatically discovers its parallel primary witnesses symmetrically.",
        ),
    ] = None,
) -> dict[str, Any]:
    """Compare and align parallel chains of the same report across books (`اختلاف الكتب وتعويض السقط بالقرائن`). Preserves every verbatim printed reading while marking each chain slot `explicit`, `pronominal` (`عن أبيه`), or `absent` (scribal drop), checks how often the missing edge recurs across the Four Books, retrieves al-Khu'i's `اختلاف الكتب` discussions from the Mu'jam (14036), and ranks competing reconstructions while distinguishing textual parallels from independent historical origins."""
    return server.reconstruct_isnad_variants(witness_ids=witness_ids, seed_uid=seed_uid)


def test_rijal_principle(
    subject: Annotated[
        str,
        Field(
            min_length=1,
            max_length=200,
            description="Narrator Arabic name or numeric `person_id`, e.g. `محمد بن أبي عمير` or `صفوان بن يحيى`.",
        ),
    ],
    proposition: Annotated[
        str,
        Field(
            max_length=200,
            description="General rijal principle being tested, e.g. `لا يروي ولا يرسل إلا عن ثقة`.",
        ),
    ] = "لا يروي ولا يرسل إلا عن ثقة",
    max_examples_per_category: Annotated[
        int,
        Field(ge=3, le=30, description="Maximum sample counterexamples returned per category."),
    ] = 12,
) -> dict[str, Any]:
    """Empirically test a general methodological claim about a transmitter against the live corpus. Scans all outgoing chain edges (`subject -> teacher`) to separate: (1) explicitly weakened direct teachers (keeping evidence for the transmission edge separate from downstream chain gaps and chronological status), (2) unaccredited teachers, (3) anonymous intermediaries (`عن رجل`, `عن بعض أصحابنا`), (4) contrary applications where al-Tusi himself rejects the narrator's mursal in Tahdhib/Istibsar commentary, and (5) primary theoretical discussions in al-Khu'i's Mu'jam."""
    return server.test_rijal_principle(
        subject=subject,
        proposition=proposition,
        max_examples_per_category=max_examples_per_category,
    )


@dataclass(frozen=True)
class Tool:
    function: Callable[..., dict[str, Any]]
    title: str
    method: Literal["GET", "POST"]
    # OpenAPI clients such as ChatGPT allow an operation 300 characters.
    summary: str
    heavy: bool | Literal["benchmark"] = False
    # A paged tool computes and caches everything once, then shows a page of it.
    compute: Callable[..., dict[str, Any]] | None = None
    page: Callable[..., dict[str, Any]] | None = None
    page_arguments: tuple[str, ...] = ()

    @property
    def name(self) -> str:
        return self.function.__name__

    @property
    def description(self) -> str:
        return inspect.cleandoc(self.function.__doc__ or "")

    @property
    def signature(self) -> inspect.Signature:
        return inspect.signature(self.function, eval_str=True)


TOOLS: tuple[Tool, ...] = (
    Tool(
        query_topic_hadiths,
        "Search all 107 hadith books for a topic",
        "POST",
        "START HERE. Search all 107 split Shia hadith books for a belief or ruling with Arabic phrases. Groups repeats under the earliest witness, scores primary chains, and reports coverage. If status is `running`, repeat the same call.",
        heavy=True,
        compute=_full_topic,
        page=_topic_page,
        page_arguments=("group_offset", "max_groups_returned"),
    ),
    Tool(
        list_corpus_books,
        "List the books held",
        "GET",
        "Corpus totals and the directory of hadith books and reference works, with ids, counts and warnings. Filter by tier or title.",
    ),
    Tool(
        get_report_detail,
        "Open one report",
        "GET",
        "Open any report by id: verbatim isnad and matn, citation, chains with identified narrators, and the same report in other books.",
    ),
    Tool(
        get_hadith_dossier,
        "Open a Four Books dossier",
        "GET",
        "Full dossier of one Four Books or Bihar report: chains, identifications, gradings, translation, commentary.",
    ),
    Tool(
        compute_witness_ledger,
        "Count witnesses exactly",
        "POST",
        "Exact witness counts for a list of report ids: per book, distinct companion endpoints, narrators shared between chains. Copy numbers from here; never count by hand.",
        heavy=False,
    ),
    Tool(
        run_forensic_sweep,
        "Analyse the chains of a topic",
        "POST",
        "Chain analysis of a topic over the Four Books and 45 early books: gaps, separate routes, strata, and which chains survive narrator criticism. If status is `running`, repeat the same call.",
        heavy=True,
    ),
    Tool(
        audit_claim_cluster,
        "Find common links",
        "POST",
        "Find the common links (madar) of a set of Four Books reports: shared narrators, connected routes, identical chains.",
    ),
    Tool(
        reconstruct_isnad_variants,
        "Align parallel isnad variants",
        "POST",
        "Compare parallel chains of one report across books: marks explicit, pronominal and omitted links, checks corpus frequencies, and retrieves Mu'jam ikhtilaf discussions.",
    ),
    Tool(
        test_rijal_principle,
        "Test a general rijal principle",
        "POST",
        "Empirically test a general rijal rule (e.g. Ibn Abi 'Umayr only narrates from thiqat) against weakened teachers, anonymous links, and al-Tusi's own commentary.",
        heavy=True,
    ),
    Tool(
        lookup_chain_name,
        "Identify a name in a chain",
        "GET",
        "Who is this name in a chain? Searches 36,565 registered chain names and returns status, person or candidates, and whom he narrates from and to.",
    ),
    Tool(
        get_narrator_dossier,
        "Open a narrator's dossier",
        "GET",
        "What the classical rijal books say of one narrator, side by side and verbatim, by person_id or Arabic name.",
    ),
    Tool(
        search_reference_texts,
        "Search the reference shelf",
        "GET",
        "Search the pages of rijal dictionaries, early hadith books, tafsir and theology works for Arabic words. Returns verbatim passages with citations.",
    ),
    Tool(
        search_library,
        "Quick phrase search",
        "GET",
        "Quick Arabic or English phrase search of the public library, returning snippets with citations and hadith ids.",
    ),
    Tool(
        get_page,
        "Read one printed page",
        "GET",
        "Read one printed page verbatim by source_book_id, volume and page, to check a quotation in context.",
    ),
    Tool(
        get_book_metadata,
        "Describe one book",
        "GET",
        "Title, author, volumes, source link and editorial warnings of one book.",
    ),
    Tool(
        measure_topic_recall,
        "Measure search recall",
        "GET",
        "Benchmark of how complete the topic search is. Slow, and not needed to answer questions. If status is `running`, repeat the same call.",
        heavy="benchmark",
    ),
)


# --- Running a tool -------------------------------------------------------------------

# Hosted clients give up after 45-60 seconds and cut answers near 100,000 characters.
REMOTE_LIMITS: dict[str, Any] = {"wait_seconds": 40, "max_chars": 90_000}

# Separate pools so heavy topic sweeps never queue fast lookups/ledgers, and
# `measure_topic_recall` benchmarks run in a dedicated 1-thread sandbox.
_HEAVY_WORKERS, _LIGHT_WORKERS, _BENCHMARK_WORKERS = 4, 8, 1
_POOLS: dict[Any, ThreadPoolExecutor] = {
    True: ThreadPoolExecutor(_HEAVY_WORKERS, thread_name_prefix="usul16-census"),
    False: ThreadPoolExecutor(_LIGHT_WORKERS, thread_name_prefix="usul16-lookup"),
    "benchmark": ThreadPoolExecutor(_BENCHMARK_WORKERS, thread_name_prefix="usul16-bench"),
}
_MAX_UNFINISHED: dict[Any, int] = {True: 24, False: 120, "benchmark": 4}
_MAX_CACHED = 64
_JOBS: OrderedDict[str, tuple[Any, Future[bytes], float, str]] = OrderedDict()
_JOBS_LOCK = threading.Lock()


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def _database_stamp() -> tuple[str, int, int]:
    path = server.resolve_database_path()
    if path is None or not path.exists():
        return (get_settings().database_url, 0, 0)
    stat = path.stat()
    return (str(path), stat.st_mtime_ns, stat.st_size)


def _submit(tool: Tool, arguments: dict[str, Any]) -> tuple[Future[bytes], float, str] | None:
    """The finished or running job for exactly this call, or a new one; None when too many wait."""
    key = _dump([_database_stamp(), tool.name, arguments])
    job_id = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
    with _JOBS_LOCK:
        if key in _JOBS:
            _JOBS.move_to_end(key)
            _, fut, started_at, jid = _JOBS[key]
            return fut, started_at, jid
        unfinished = sum(1 for pool_key, job, _, _ in _JOBS.values() if pool_key == tool.heavy and not job.done())
        if unfinished >= _MAX_UNFINISHED[tool.heavy]:
            return None
        function = tool.compute or tool.function
        started_at = time.monotonic()
        future = _POOLS[tool.heavy].submit(lambda: zlib.compress(_dump(function(**arguments)).encode(), 1))
        _JOBS[key] = (tool.heavy, future, started_at, job_id)
        for old in [k for k, (_, job, _, _) in _JOBS.items() if job.done()][: max(0, len(_JOBS) - _MAX_CACHED)]:
            del _JOBS[old]

    def forget_failure(job: Future[bytes]) -> None:
        if job.cancelled() or job.exception():
            with _JOBS_LOCK:
                _JOBS.pop(key, None)

    future.add_done_callback(forget_failure)
    return future, started_at, job_id


def cancel_waiting_jobs() -> None:
    """Drop the searches not yet begun, which would otherwise all run before the process can exit."""
    with _JOBS_LOCK:
        jobs = [job for _, job, _, _ in _JOBS.values()]
    for job in jobs:
        job.cancel()


def _lists(value: Any, path: str = ""):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _lists(child, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        yield path, value
        for at, child in enumerate(value):
            yield from _lists(child, f"{path}[{at}]")


def fit(result: dict[str, Any], max_chars: int) -> dict[str, Any]:
    """Shorten the longest lists from their end until the answer fits, and say what was left out.

    Text itself is never cut: a shortened quotation would read as the whole report.
    """
    size = len(_dump(result))
    if size <= max_chars:
        return result
    max_chars -= 2_000  # room for the notice
    shortened: dict[str, dict[str, int]] = {}
    while size > max_chars:
        sizes = [(len(_dump(items)), path, items) for path, items in _lists(result) if len(items) > 1]
        if not sizes:
            break
        length, path, items = max(sizes, key=lambda entry: entry[0])
        fits = int(len(items) * (length - (size - max_chars)) / length)
        # At most half at a time: the bulk may lie in one inner list, which is then the longest.
        keep = min(len(items) - 1, max(1, len(items) // 2, fits))
        shortened.setdefault(path, {"kept": 0, "of": len(items)})["kept"] = keep
        del items[keep:]
        size = len(_dump(result))

    # Synchronize pagination cursors whenever top-level paged lists are shortened
    # so advancing by `next_group_offset` / `next_statement_offset` never skips records.
    if "hadith_groups" in shortened and isinstance(result.get("coverage_ledger"), dict):
        dedup = result["coverage_ledger"].get("deduplication")
        if isinstance(dedup, dict):
            kept_cnt = len(result.get("hadith_groups") or [])
            cur_off = int(dedup.get("group_offset") or 0)
            total_u = int(dedup.get("unique_hadith_groups") or (cur_off + shortened["hadith_groups"]["of"]))
            dedup["groups_returned"] = kept_cnt
            dedup["next_group_offset"] = (
                cur_off + kept_cnt if (cur_off + kept_cnt) < total_u else None
            )
    if "statements_side_by_side" in shortened and isinstance(result.get("statements_pagination"), dict):
        spag = result["statements_pagination"]
        kept_st = len(result.get("statements_side_by_side") or [])
        st_off = int(spag.get("statement_offset") or 0)
        st_tot = int(spag.get("total_statements") or (st_off + shortened["statements_side_by_side"]["of"]))
        spag["returned_statements"] = kept_st
        spag["next_statement_offset"] = (
            st_off + kept_st if (st_off + kept_st) < st_tot else None
        )

    return {
        "shortened": {
            "note": (
                "The answer was too long for one message, so these lists were cut from the end. Counts elsewhere "
                "describe the full result, and pagination `next_*_offset` fields reflect what was actually returned."
            ),
            "lists": dict(sorted(shortened.items(), key=lambda entry: -entry[1]["of"])[:20]),
        },
        **result,
    }


async def call_tool(
    tool: Tool,
    arguments: dict[str, Any],
    *,
    wait_seconds: float | None = None,
    max_chars: int | None = None,
) -> str:
    """Run a tool in its pool and return the answer as JSON text.

    A call that outlasts `wait_seconds` answers `running` and carries on; the same
    call again picks the result up. Answers are kept until the database changes.
    """
    page = {key: arguments[key] for key in tool.page_arguments}
    submitted = _submit(tool, {key: value for key, value in arguments.items() if key not in page})
    if submitted is None:
        return _dump({"status": "busy", "message": "Too many searches are waiting. Try again in a minute."})
    job, started_at, job_id = submitted
    waiting = asyncio.wrap_future(job)
    done, _ = await asyncio.wait({waiting}, timeout=wait_seconds)
    if not done:
        return _dump(
            {
                "status": "running",
                "job_id": job_id,
                "elapsed_seconds": round(max(0.0, time.monotonic() - started_at), 1),
                "poll_after_seconds": 3,
                "message": (
                    f"`{tool.name}` is still working. Call it again now with exactly the same arguments to collect "
                    "the result; nothing is recomputed. Do not conclude anything yet."
                ),
            }
        )
    if waiting.cancelled():
        return _dump({"status": "busy", "message": "The server is restarting. Try again in a minute."})
    if error := waiting.exception():
        logger.error("Tool %s failed", tool.name, exc_info=error)
        # Only complaints about the input go out: other messages can quote file paths or SQL.
        reason = str(error) if isinstance(error, ValueError) else f"`{tool.name}` failed on the server."
        return _dump({"status": "error", "error": reason})
    packed = waiting.result()

    def render() -> str:
        text = zlib.decompress(packed).decode()
        if tool.page is None and (max_chars is None or len(text) <= max_chars):
            return text
        result = json.loads(text)
        if tool.page is not None:
            result = tool.page(result, **page)
        return _dump(result if max_chars is None else fit(result, max_chars))

    return await asyncio.to_thread(render)


def as_mcp_handler(tool: Tool, **limits: Any) -> Callable[..., Any]:
    """An async function with the tool's own signature, as the MCP SDK wants it."""

    async def handler(**arguments: Any) -> str:
        return await call_tool(tool, arguments, **limits)

    handler.__name__ = tool.name
    handler.__signature__ = tool.signature.replace(return_annotation=str)  # type: ignore[attr-defined]
    return handler
