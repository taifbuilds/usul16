"""Server instructions, resources and prompts for clients that have no copy of the repository."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from eshia_research.mcp.corpus_tools import KEY_BOOKS

_PROTOCOL_PATH = Path(__file__).resolve().parents[4] / "docs" / "audits" / "AUDIT_PROTOCOL.md"

# Some clients cut instructions at about 2,000 characters.
INSTRUCTIONS = """\
Usul16: read-only research over 107 Shia hadith books (351,596 reports), their chains, 36,565 chain names and the classical rijal books, in Arabic with printed citations.

Workflow: (1) query_topic_hadiths with several Arabic phrases plus chapter_cues; (2) search the counter-position too; (3) get_report_detail on every report you rely on (separates transmitted matn from compiler commentary); (4) compute_witness_ledger for multi-level independence & anonymous-preserving endpoints; (5) run_forensic_sweep, reconstruct_isnad_variants, test_rijal_principle, lookup_chain_name and get_narrator_dossier for chains and narrators; (6) search_reference_texts for what scholars wrote. If a tool answers `running`, repeat the identical call.

Follow v3.1 Judge Mode:
- No prior religious commitment; the restraint of a judge, not an advocate.
- Copy every count from compute_witness_ledger or run_forensic_sweep; never count by hand. Secondary re-quotes are not witnesses.
- Never blend details of different reports or infer cause from co-occurrence.
- Name conflicts exactly: tanaqud (contradiction), taarud_zahiri (apparent tension), ikhtilaf (variant), adam_mulazama (non-entailment).
- "Not found" means not found in the books searched: give the scope, not "scholar X overlooked it".
- Keep apart: early circulation, attribution to the Imam, intended meaning, historical fact.
- Before concluding on a disputed point, add a Logical Reduction: each side's strongest case and the premise that divides them.
- Compare raw counts with raw, audited with audited.

Quote the Arabic verbatim and cite report id, volume, page and source_url. Pass on digital_warning, QUARANTINE, attribution_status and trap notes. Do not cite from memory. Resource usul16://protocol/judge-mode has the full AUDIT_PROTOCOL."""

QUICKSTART = """\
# Answering a question with Usul16

1. **Turn the question into Arabic.** List the words the reports themselves would use: nouns and verbs, singular and plural, and the technical term if there is one. For the Imam's written replies: توقيع, فوقع, رقعة, الناحية.
2. **Take the census.** `query_topic_hadiths(queries=[...], chapter_cues=[...])`. `chapter_cues` adds every report under a matching chapter heading, including those that never use your words. Read `coverage_ledger` first, then the groups. For more, pass the last `rank` as `group_offset`.
3. **Search the other side.** Run a second census with the words of the opposing position, and of any qualification (taqiyya, abrogation, a particular case). A one-sided search gives a one-sided answer.
4. **Read before you quote.** `get_report_detail(uid)` gives the full Arabic, the citation, the chain and its parallels. `get_page` shows the printed page around it.
5. **Count.** Keep the ids that really attest the claim and pass them to `compute_witness_ledger`. Report its totals, distinct endpoints and shared lower links word for word.
6. **Weigh the transmission.** `run_forensic_sweep` for gaps and separate routes, `audit_claim_cluster` for common links, `lookup_chain_name` then `get_narrator_dossier` for each narrator who decides the matter.
7. **Hear the scholars, apart.** `search_reference_texts` for al-Saduq, al-Mufid, al-Murtada, al-Tusi and the rijal books. Their views are not hadith evidence: present them under their own names.
8. **Answer.** What the reports say, in Arabic and translation, with id, volume, page and link; how strongly it is transmitted under strict and lenient standards; the counter-reports; what remains open; and the scope that was searched.

**When a tool answers `running`:** call it again with exactly the same arguments. The work continues and nothing is recomputed.
**When an answer has `shortened`:** some lists were cut to fit; ask for the next page or narrow the call.
"""

ARCHITECTURE = f"""\
# What the corpus holds

| Stratum | Books | How it counts |
|---|---|---|
| `four_books` | al-Kafi, al-Faqih, Tahdhib, Istibsar | Primary witnesses, with chains, identified narrators, gradings and commentary |
| `stage2_primary` (tiers 1B, 1C) | 45 early books with their own chains | Primary witnesses |
| `secondary_collection` (tier `collection`) | Bihar and 57 compendia and monographs | Finding text and later re-quotes; never extra witnesses |
| `reference` (tiers 1A, 1D and others) | Rijal dictionaries, theology, usul, tafsir | Searched by page with `search_reference_texts` |

Some works stand under `secondary_collection` with action `QUARANTINE`: their chains were stripped or their attribution is disputed. Say so whenever you cite one.

**Origin of a group.** `early_primary`: stands in the Four Books or an early chained book. `unchained_monograph`: the earliest copy is an old work without chains. `late_compendium_orphan`: found only in a late compendium, with the source it names. That source may be lost, or simply not held here.

**Layers.** `primary_text` is hadith. `author_commentary`, `editorial_supplement`, `modern_mustadrak` and `unmarked_text` are not, and are left out unless you ask.

**Report ids.** `alkafi-`, `faqih-`, `tahdhib-`, `istibsar-` and `bihar-` + number; `staged:book:volume:page:row` for the 45 early books; `collection:book:volume:page:row` for the compendia.

**Key books**

{chr(10).join(f"- `{sbid}` {title}" for sbid, title in KEY_BOOKS.items())}

`list_corpus_books` gives the full directory with counts and warnings.
"""


def register_guides(server: MCPServer) -> None:
    @server.resource("usul16://guide/quickstart", title="Quickstart", mime_type="text/markdown")
    def quickstart() -> str:
        """Step by step: answering an aqida or fiqh question rigorously across all 107 books."""
        return QUICKSTART

    @server.resource("usul16://protocol/judge-mode", title="Judge Mode v3.1 protocol", mime_type="text/markdown")
    def judge_mode() -> str:
        """The full evidence protocol: neutral register, exact counts, conflict taxonomy, evidential levels."""
        return _PROTOCOL_PATH.read_text(encoding="utf-8")

    @server.resource("usul16://corpus/architecture", title="Corpus architecture", mime_type="text/markdown")
    def architecture() -> str:
        """The four strata of the corpus, how each counts as evidence, and the key book ids."""
        return ARCHITECTURE

    @server.prompt(title="Audit a belief or ruling")
    def audit_belief_or_ruling(
        topic: Annotated[str, Field(description="The belief or ruling, in any language, e.g. `bada'` or `temporary marriage`.")],
    ) -> str:
        """Full 107-book census of a belief or ruling, with counter-reports, exact counts and narrator checks."""
        return f"""Audit this belief or ruling from the hadith themselves, using the Usul16 tools only: {topic}

1. List the Arabic words the reports would use, nouns and verbs, and the likely chapter headings.
2. Call query_topic_hadiths with them as `queries` and `chapter_cues`. Page with `group_offset` until you have seen every relevant `early_primary` group.
3. Do the same for the opposing position and for any qualification or exception.
4. Open each report you will rely on, on both sides, with get_report_detail. Quote the Arabic verbatim and translate it.
5. Pass the ids that really attest each position to compute_witness_ledger and copy its numbers. Then use run_forensic_sweep for gaps and separate routes.
6. For the narrators who decide the matter, call lookup_chain_name, then get_narrator_dossier.
7. Use search_reference_texts for how early scholars read these reports, and keep that apart from the hadith evidence.

Present: the scope searched (from coverage_ledger); each position's reports with id, volume, page and link; the counts; the result under a strict standard (every narrator individually vouched for), a lenient one (corroboration accepted) and a historical one (early circulation only), side by side; the conflicts, named exactly; a Logical Reduction with each side's strongest case and the premise that divides them; and what remains unproven."""

    @server.prompt(title="Trace a hadith and its chains")
    def trace_hadith_and_chains(
        text_or_uid: Annotated[str, Field(description="A report id such as `alkafi-858`, or a few distinctive Arabic words.")],
    ) -> str:
        """Trace one narration across all 107 books, collapse the copies, and weigh every primary chain."""
        return f"""Trace this narration through the Usul16 corpus: {text_or_uid}

1. If it is a report id, call get_report_detail with find_parallels. If it is text, find the report with query_topic_hadiths using its most distinctive phrases, then open it.
2. Separate the early primary witnesses from later re-quotes. If it stands only in late compendia, name the source they cite and say whether that source is held.
3. Open each primary witness and compare the wording. List real variants (ikhtilaf) and any difference in meaning.
4. Pass the primary witnesses to compute_witness_ledger, then give its distinct endpoints and shared lower links.
5. Go through each primary chain link by link: gaps, unnamed men, names shared by several narrators. Check the deciding ones with lookup_chain_name and get_narrator_dossier.

Present: the text in Arabic and translation; a table of primary witnesses with id, volume, page and link; the re-quotes in one line; each chain with its weak points under a strict and a lenient standard; and how far back the report can be shown to go."""

    @server.prompt(title="Investigate a narrator")
    def investigate_narrator(
        narrator_name: Annotated[str, Field(description="The narrator's name, preferably in Arabic, e.g. `محمد بن سنان`.")],
    ) -> str:
        """Cross-examine one narrator: who he is, what each rijal book says, and where he narrates."""
        return f"""Investigate this narrator with the Usul16 tools: {narrator_name}

1. Call lookup_chain_name with the Arabic name. If the status is `shared` or `possible_match`, set out the candidates and separate them by whom they narrate from and to. Do not merge them.
2. Call get_narrator_dossier with the person_id.
3. Call search_reference_texts with his name in al-Najashi (14028), Rijal al-Tusi (12146), al-Fihrist (14010), al-Kashshi (10241) and Khulasat al-Aqwal (14022) for anything the dossier lacks, and read the page with get_page before quoting.
4. Open two or three of his reports with get_report_detail to see what he transmits and through whom.

Present: identity, generation, teachers and students; each book's verdict verbatim in Arabic with translation, volume and page, oldest first; praise and blame side by side where they conflict; whether a verdict is the author's own or a report he quotes; the attribution warning on Ibn al-Ghada'iri; and what is simply not recorded."""
