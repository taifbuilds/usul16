# Usul16 Forensic Audit Protocol (Permanent Standard)

**Status:** Active & mandatory across all Usul16 MCP audit sessions, automated sweeps, and cross-examination reports.
**Scope:** Applies to every report generated from `eshia_research.db` via `usul16-audit-engine` (`mode=ro`, `PRAGMA query_only = ON`) and `forensic_sweep.py`.

---

## 1. Zero Prior Religious Commitments & No Forced School Labels
- **Evidence first, frameworks second:** Every audit begins with a strictly non-circular historical, textual, and transmission-graph pass (Pass 1) that **ignores all doctrinal, sectarian, and classical praise/blame grades**.
- **No forced school labels or apologetics:** Do not defend orthodoxy, do not play sceptic for sport, and do not assume any theological school's premises (*tawātur*, *ʿiṣma*, *taqiyya*, *aṣḥāb al-ijmāʿ*, or blanket endorsement of a compiler's preface) as axioms in Pass 1.
- **Layered methodology overlay (Pass 2):** Only *after* the raw primary Arabic record, chronological strata, chain topology, and bottlenecks (*madār*) are laid bare may classical *rijāl* verdicts and theological frameworks (Strict al-Khūʾī individual *tawthīq*, Akhbārī *qarāʾin*, al-Murtaḍā solitary-report scepticism, non-circular historical-critical convergence) be scored side by side — **never collapsing conflicting primary records into a single `ṣaḥīḥ`/`ḍaʿīf` boolean**.

---

## 2. Mandatory 4-Way Conflict Taxonomy
Never lump textual, doctrinal, or methodological tensions under the single vague word *"contradiction"*. Every pair of competing witnesses or scholarly claims MUST be tagged with one of four exact Arabic/English categories:

| Tag | Arabic Term | Exact Meaning |
|---|---|---|
| `tanaqud` | **تناقض** | **Strict logical contradiction:** Both propositions cannot be true at the same time in the same respect (`P` and `¬P`). |
| `taarud_zahiri` | **تعارض ظاهري** | **Apparent tension:** Two reports pull in opposite directions on the surface, but can be reconciled by supplying an explicit extra premise (e.g. *taqiyya*, chronological progression, differing addressees, or interim vs. eschatological scope). Always state the required reconciliation premise explicitly. |
| `ikhtilaf` | **اختلاف** | **Textual, numerical, or wording difference:** Divergent wording, count, or variant reading across witnesses or manuscripts (e.g. `Hishām b. Sālim` vs. `Hārūn b. Muslim`, or variant *qirāʾāt* compatible/incompatible with the ʿUthmānic *rasm*). |
| `adam_mulazama` | **عدم الملازمة** | **Non-entailment:** Claim A may be established without logically entailing Claim B (e.g. proving that a transmitter was *thiqa* does not entail the physical event occurred; proving a report circulated before 300 AH does not entail it originated with the Prophet). |

---

## 3. Strict Corpus-Scoped Negative Statements
- **BANNED phrasing:**
  - *"Scholar X overlooked Y."*
  - *"Author X failed to address Y."*
  - *"There is no discussion of Y in Scholar X's works."*
- **REQUIRED phrasing:**
  - *"Not found in `[source_book_id]` (`[title]`, checked edition; `digital_warning: [value]`); other works of this author are not ingested in `eshia_research.db` (or were outside the queried scope)."*
- Always state the exact `source_book_id`, `digital_warning` (e.g. `uncorrected`, `ocr_uncorrected`), `action` (`QUARANTINE`, `STAGE_ONLY`, `REFERENCE`), `attribution_status` (`disputed_attribution` on `27444`), and manifest `trap` notes returned by the engine.
- Never treat `QUARANTINE` works (`71860` *Biḥār*, `12013` *ʿAyyāshī*, `ab:13367`, `ab:2975`, or Tier 2/3 quarantined collections) as independent chain witnesses.

---

## 4. Mandatory 4-Level Evidential Separation
Every conclusion MUST explicitly distinguish which of the four evidential levels is being evaluated and never slide silently from a lower level to a higher one:

1. **Level 1 — Historical Circulation in Early Books:** Whether a report or doctrine was demonstrably transmitted and written down by a given stratum (e.g. `<=300 AH`, `301–350 AH`, `351–400 AH`, `401–460 AH`), independent of whether it is true.
2. **Level 2 — Attribution to the Named Imam / Prophet:** Whether the transmission graph and *rijāl* record establish a clean, unbroken, non-circular route back to the cited speaker (accounting for gaps, homonyms, *madār* bottlenecks, shared documentary sources, and manuscript variants).
3. **Level 3 — Intended Meaning (*Taʾwīl* vs. Literal / Interim vs. Normative):** What the Arabic wording actually asserts in context (e.g. exegetical gloss vs. consonantal omission; interim practice vs. doctrinal completeness).
4. **Level 4 — Actual Historical / Physical Reality:** What actually occurred in history (which cannot be settled by solitary hadith chains alone and must account for external non-hadith, documentary, codicological, and manuscript evidence where relevant).

---

## 5. Symmetric Cross-Pillar Comparisons Only
- **Apples-to-apples rule:** Never compare **hand-adjudicated** surviving chains on Pillar X against **raw machine buckets** on Pillar Y. Always display BOTH the raw automated sweep counts AND the post-verbatim-audit counts for every pillar being compared.
- **Matched specificity bar:** When comparing evidential strength across pillars, match the specificity of the propositions (e.g. comparing general numerical traditions against general variant-reading traditions, or hyper-specific named-list traditions against hyper-specific consonantal-omission traditions).
- **Zero memory citations:** Every Arabic excerpt, chain link, *rijāl* statement, and control passage MUST be retrieved verbatim from `usul16-audit-engine` tools or verified local sweep artifacts; anything not retrieved is marked `NOT_RETRIEVED`.
