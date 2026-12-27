# Agent Handoff

Shared working note for Codex and Claude. **Read this before making project changes**, then
update it when you change the plan, database, scripts, or UI behaviour.

This file is a *durable reference*, not a diary. The blow-by-blow history of every past
operation (2026-07-06 → 2026-07-27) lives in this file's **git history** — use
`git log -p AGENT_HANDOFF.md` if you need to reconstruct why something was done.

**Last reconciled: 2026-10-05.** The canonical restart baseline and five-phase delivery
plan are in `docs/project-roadmap.md`. The live system and local checkout were healthy at
that review: 575 backend tests and the Next.js production build passed; the principal live
reader, search, narrator, graph and API routes returned HTTP 200. The compact 2026-08-24
production snapshot was opened read-only, passed `quick_check`, matched its recorded hash
and row counts, and is the verified local recovery artifact.

---

## 1. Production (LIVE)

**usul16.com** — Hetzner VPS (Ubuntu 24.04, 2 vCPU, 3.7 GB RAM, 2 GB swap, ~22 GB free).
Caddy → Next.js `:3000` + FastAPI `:8000`, both under systemd. SQLite on local disk.

Infrastructure is version-controlled in **`infra/`** (`deploy/deploy-usul16.sh`,
`systemd/usul16-{api,web}.service`, `caddy/Caddyfile`) — production is reproducible from Git.

### Code changes → automatic
```bash
git pull origin main   # develop from any machine
git add . && git commit -m "..." && git push origin main
```
Push to `main` → `.github/workflows/deploy.yml` → SSH to VPS → `/home/deploy/deploy-usul16.sh`
(`git reset --hard origin/main`, `pip install -e .`, `npm ci`, `npm run build`, restart both
services, check they are active). Deploys **queue** (`cancel-in-progress: false`).

The server's deploy key is **read-only** — it can `fetch`/`pull`, never `push`.
**Never edit files on the server.** All changes go through Git.

### Database changes → manual, separate
**The DB does not travel through Git** (`*.db` is gitignored; the deploy script only touches
code). None of the research work below reaches production by pushing to `main`.
Data ships by its own path: upload a verified snapshot, verify, swap, restart, rollback on
failure — use `infra/deploy/deploy-db.sh` (§7); it ships a public_id-keyed delta of the
commentary rows and never replaces the live database.

### Server-specific, never commit
`eshia-research/.env` · `eshia-research/eshia_research.db` · `eshia-research/.venv` ·
`web/.env.local`. These persist across deploys.

### Deployment philosophy (deliberate)
Usul16 is a content platform, not banking. Deployment is kept **simple on purpose**.
Atomic release directories, artifact publishing, R2 versioning and Postgres were all
considered and **intentionally postponed**. Do not propose enterprise infrastructure
without a concrete, present-tense justification.

---

## 2. Update Protocol

- Keep this file concise. Add durable status, decisions and next steps — not narration.
- Before DB edits: record intended scope + backup filename. After: record what changed,
  counts, and caveats.
- Never mark a corpus/book "clean" unless suspicious cases were audited **and** chain
  indexes rebuilt afterwards.
- If you discover a bad assumption, correct it here so the next agent doesn't repeat it.

---

## 3. Goal & current state of the corpus

Build a **Shia transmission graph and reading platform**, not a text index. Al-Kafi is the
gold-standard pilot; the pipeline learned there is then applied to the other books.

| Book | `source_book_id` | State |
|---|---|---|
| **Al-Kafi** | `11005` | ✅ Gold. 15,3xx hadiths, boundaries audited, chains + rijal resolved, topics, gradings, live English, on the graph. |
| **Man la yahduruhu al-Faqih** | `11021` | 🟢 Graph-ready. 5,940 source rows / 5,924 visible reports; 5,828 translated; 5,924 topic-tagged. Rebuilt to 4,399 chains / 9,020 nodes with only 3 review chains; 65.6% person-resolved, 0 reliable generation violations, on the graph. **Gaps:** 0 gradings and one actionable English boundary case (`faqih-5751`). |
| **Tahdhib al-Ahkam** | `10083` | 🟢 Graph-ready. 13,920 hadiths; 15,159 chains / 74,644 nodes; **47.5% person-resolved**, 26,555 ambiguous, 0 reliable generation violations, 79.9% repaired-ledger Mu'jam corroboration floor. The shared al-Tusi Mashyakha adds 5,337 source-preserved proposals and retains 15,185 candidates for review without rewriting printed isnads. On the graph. **Gaps:** translations, gradings, topics and verified structure. |
| **Al-Istibsar** | `11002` | 🟢 Graph-ready. 5,557 hadiths; 6,196 chains / 30,847 nodes; **49.5% person-resolved**, 11,131 ambiguous, 0 reliable generation violations, 77.2% repaired-ledger Mu'jam corroboration floor. The shared al-Tusi Mashyakha adds 2,510 source-preserved proposals and retains 7,027 candidates for review without rewriting printed isnads. On the graph. **Gaps:** translations, gradings, topics and verified structure. |
| **Bihar al-Anwar** | `71860` | 🔴 Extracted but unpolished. 49,629 hadiths; 38,641 have chains. No translations, gradings, topics or structure enrichment. |
| Mu'jam Rijal al-Hadith | `14036` | ✅ 15,593 entries — the rijal spine. |
| External rijāl witnesses | `ext-rijal-*` | ✅ 11,525 offline metadata witnesses from Najāshī, Kashshī, Ṭūsī, al-Fihrist and al-Ḥillī; hidden from the public book catalogue. |

**Faqih/Tahdhib/Istibsar use abbreviated isnads** (al-Saduq's / al-Tusi's *mashyakha* holds
the path to the first narrator). Faqih's source-preserved proposal layer currently has 387
paths, 2,799 mursal openings and 3,470 candidate rows: 1,868 proposed, 1,602 held for review,
and 373 openings with no witness. It never rewrites the printed isnad or silently adds graph
edges. Full counts and remaining publication work are in
`eshia-research/docs/faqih_completeness.md`.

**Four Books chain pass (2026-08-23).** Faqih, Tahdhib and Istibsar were rebuilt after
tokenizer coverage was extended for direct attribution, raised reports, co-narrators,
compiler/editorial wrappers and citation apparatus. Across the two al-Tusi books this produced
21,355 chains / 105,491 nodes with 434 review chains (98.0% clean), mostly genuine multi-route
material. Person resolution then wrote 306,580 ranked candidate rows; both books pass the
bare-form and reliable-generation gates. Faqih is now in `POLISHED_TRANSMISSION_BOOK_IDS`.

The identity-link builder also rejects explicitly negated same-person statements and removed
the stale linkage between Muhammad b. al-Hasan b. Shammun and Muhammad b. Sham'un. This is why
the al-Tusi reliable-generation gate is zero rather than accepting a source statement that
explicitly says the identification is impossible.

Backups: `eshia_research.before-faqih-chain-completion.20260823.db` and
`eshia_research.before-tusi-resolution.20260823.db`. Verification: 569 backend tests, Next.js
production build, SQLite `quick_check=ok`, no dangling resolution or chain nodes. These local
DB changes were deployed in the 2026-08-24 full-corpus refresh described below.

**Al-Tusi context pass (2026-08-24).** The Phase-D resolver now admits independent Mu'jam
teacher/student evidence even before a corpus edge exists, adds a narrow position-zero
al-Tusi source-opening prior, and can propagate only a unanimous full-form opening convention
backed by either 20 occurrences across five teachers or 100 repeated occurrences. Context and
consensus winners are graph output but never evidence for another automatic winner, making the
pass idempotent. Applied result: **6,531 ambiguities resolved** — 4,094 ordinary context, 232
direct source openings and 2,205 repeated source-opening consensus cases. A rerun resolves 0.

The same audit found 23 Mu'jam occurrence ledgers with obvious page overruns (1,200-2,600 rows
each versus a next-highest clean ledger of 24); those ledgers are excluded from resolution and
corroboration until their boundaries are repaired. Two further rejected identity pairs were
removed because their own source notes say the union has no witness / is historically unlikely.
Potential graph delta before public enablement: Tahdhib +42 people / +265 unique pairs / +4,621
edge occurrences; Istibsar +45 / +222 / +2,201. Rollback snapshot:
`eshia_research.before-tusi-context.20260824.db`, SHA-256
`39A4F0180D9EF0808A0F4BDB5488A1383A5ED719A9CE305119206C7DD697CA9C`.
Verification: 574 tests, SQLite `quick_check=ok`, zero dangling rows, zero bare-form leaks and
zero reliable generation violations. Deployed in the 2026-08-24 full-corpus refresh.

Main DB: `eshia-research/eshia_research.db` (~6.7 GB, 42 tables, 154 indexes,
`journal_mode=delete`). Most of it is **derived and regenerable** (chain nodes, candidates,
resolutions, topics); source text is only ~0.55 GB.

**Production refresh (2026-08-24).** Code commit `838a73c` and a compact full-corpus snapshot
(3,290,370,048 bytes, SHA-256
`BA7CB26E7C77CDE819B6E3ECFE057B6F71B92F37ADA6B76F31A0ED7AFAD9F587`) are live. The
snapshot contains 90,407 hadiths, 89,536 chains, 11,525 external rijal witnesses and 18,637
commentary rows at Alembic head `a7c3e5b91d24`. Remote `quick_check=ok`; public HTTPS checks
confirmed Faqih graph data, external rijal entries, both commentary sources and reader pages.
Production retains the newest three explicit rollback files.

**Mu'jam volume-boundary repair (complete, 2026-10-05).** Parser `mujam_v2` now stops the
last numbered biography in volumes 1–23 before each volume's `تفصيل طبقات الرواة` appendix,
while preserving genuine continuation pages. The repair was rehearsed on
`eshia_research.phase2-mujam-disposable.20261005.db`, then the Mu'jam, person, resolution,
tabaqat and prior layers were rebuilt on the main local DB in dependency order. Occurrence
rows fell from 53,745 to 12,807; 23 boundary flags remain for audit, the largest ledger is 24,
and no ledger exceeds 200. The scoped al-Tusi context pass resolved 6,566 cases and its
immediate rerun resolved 0. All four books have zero bare-form leaks and zero reliable
generation violations. `quick_check=ok`, foreign-key and dangling-row checks are clear, and
all 119,133 crawled `pages` rows are unchanged. Verification: 578 backend tests and the
Next.js production build pass. Full ledger and collection metrics:
`docs/mujam-volume-boundary-repair-20261005.md`.

Rollback file: `eshia-research.before-mujam-boundary-repair.20261005.db`, 6,671,761,408
bytes, SHA-256 `072AC2E2B50550357EDB08E618626E43CB57E78D07333E763F17E797744168BD`.
The repaired research DB and rollback remain local; production data has not been replaced.

**Four Books transmission completion (complete, 2026-10-05).** The source-preserved shared
al-Tusi Mashyakha was extracted from al-Istibsar 4:304–343 as 46 cited paths covering 37
target forms. Separate fail-closed proposal layers now hold 20,522 Tahdhib candidates (5,337
single-witness proposals; 15,185 review) and 9,537 Istibsar candidates (2,510 proposals;
7,027 review). These virtual prefaces never rewrite a printed isnad or create graph edges.
All 56 suspicious-token chains and 381 multi-route chains have an explicit, reproducible
disposition; every unsafe or structurally plural case remains review-only. Both books now
pass the independent graph publication gate and appear in the public graph selector.

After the main-DB write, all dependent identity, resolution, tabaqat and prior layers were
rebuilt in order. The scoped context rerun resolved 0 additional rows. SQLite
`quick_check=ok`; foreign-key, dangling-row, source-page and literal-chain comparisons are
clear. Verification: 585 backend tests and the Next.js 16.2.9 production build. Full evidence:
`docs/four-books-transmission-phase3-20261005.md`; exhaustive review:
`docs/tusi-chain-review-20261005.json` and `.md`. Rollback:
`eshia-research.before-phase3-transmission.20261005.db`, 6,671,761,408 bytes, SHA-256
`BF11C0CC9C0BD41EFCAD490E09DD726460843821D22F8CCC26995F5D733ACF72`.
The rebuilt research DB remains local; production data has not been replaced.

**Audit Engine v1 — FTS5 + Sprint 1 Tier 1A/1D Staging (complete, 2026-12-24).**
- **Pre-write backup:** `eshia-research/eshia_research.before-audit-engine-fts5-sprint1.20261224.db` (6,671,761,408 bytes).
- **FTS5 indexes built (122.0s):** `hadiths_fts` = 90,366 rows; `commentaries_fts` = 18,637 rows; `pages_fts` = 120,539 rows (`tokenize='unicode61 remove_diacritics 2'` over normalised Arabic text). Wired into `search.py`, `audit_claim_cluster`, `get_narrator_dossier`, and `search_reference_texts` while keeping `mcp/server.py` strictly read-only (`mode=ro` + `PRAGMA query_only = ON`).
- **Sprint 1 verbatim staging (13 books from `docs/corpus/Usul16-Manifest.json`, 0 errors, 0 redirect rejections, +2,400 new pages -> `pages` 119,133 → 121,533):**
  - Tier 1A: `14028` (491p), `10241` (units `[0, 1, 2]`, 997p including 36 unit-0 pages), `12146` (597p), `14010` (345p), `86758` (68p), `86765` (356p, manifest metadata overrides unsafe host byline), `27444` (207p, flagged `attributed_excerpt` / disputed attribution), `14005` (679p), `14022` (494p), `27181` (317p, 2 image-only, flagged `digital_warning: uncorrected`).
  - Tier 1D: `71470` (128p), `15141` (159p), `13004` (21p, pages 25–45).
- **Strict isolation & invariants verified:** All 13 books added to `HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS` (excluded from `public_catalog_filters()` and public `/search`). `PRAGMA quick_check = ok`. Zero writes to graph/resolution tables (`hadiths=90,407`, `chains=89,536`, `chain_nodes=405,799`, `mention_resolutions=605,900`, `persons=16,991` — byte-identical to pre-write backup). Both live read-only MCP acceptance checks (`المفضل بن عمر` and `الصفار` / `بصائر الدرجات`) pass; 596 backend tests pass. Local research DB only; production data unchanged.

**Audit Engine v1 — Sprint 2 Tier 1A–1D Verbatim Staging + FTS5 Refresh (complete, 2026-12-24).**
- **Pre-write backup:** `eshia-research/eshia_research.before-sprint2-audit-staging.20261224.db` (6,671,761,408 bytes). Older backups retained untouched (17 `.db*` files / 80.73 GB total in `eshia-research/`, 487.5 GB free on `C:`).
- **Sprint 2 verbatim staging (28 verified `lib.eshia.ir` works, 16m 50s, 0 errors, 0 redirect rejections, +14,710 new pages -> `pages` 121,533 → 136,243):**
  - Tier 1A (2): `86879` (155p), `10888` (units `[0, 1]`, 473p).
  - Tier 1B (13): `70349` (units `[0, 1]`, 204p), `15220` (337p), `16054` (313p), `16063` (units `[0, 1]`, 75p), `15084` (units `[0, 1]`, 601p), `27045` (units `[0, 1, 2]`, 719p), `86022` (370p), `27041` (units `[0, 1]`, 578p), `27047` (459p), `15136` (558p), `15101` (units `[1, 2]`, 655p), `15046` (572p), `86827` (units `[0, 1, 2]`, 373p).
  - Tier 1C (8): `12015` (units `[1, 2]`, 853p), `27170` (716p), `86698` (689p), `12013` (units `[0, 1, 2]`, 779p, `action=QUARANTINE`, `graph_partition=none`), `41855` (662p), `41882` (units `[1, 2]`, 824p), `41895` (117p), `12010` (559p, `digital_warning=uncorrected`).
  - Tier 1D (5): `15133` (410p), `13072` (units `[1, 2, 3]`, 1,504p), `13087` (units `[0, 1, 2]`, 931p), `27101` (97p), `71825` (141p).
  - Explicitly excluded: AB-only (`ab:9347`, `ab:9461`), `hold:sayyari`, `REDIRECT_ALIAS` (`86543`, `10890`, `12021`), and all `COLLATION_ONLY` alternates.
- **`pages_fts` rebuilt (90.6s):** `135,196` indexed pages (`hadiths_fts`=90,366, `commentaries_fts`=18,637 unchanged).
- **Strict isolation & invariants verified:** All 28 books added to `HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS` (`public_catalog_filters()` and public `search_library` untouched). `PRAGMA quick_check = ok`. Zero writes to graph/resolution tables (`hadiths=90,407`, `chains=89,536`, `chain_nodes=405,799`, `mention_resolutions=605,900`, `persons=16,991` — identical to pre-Sprint-2 backup). Enhanced `search_reference_texts` with `tiers`/`sprints`/`actions` filters and mandatory `action`, `graph_partition`, `digital_warning`, and `trap` metadata. All 4 live read-only MCP acceptance checks pass; **597 backend tests pass**. Local research DB only; production data unchanged.

**Audit Engine v2 — Phase 0 Override Fix, Sprint 3 Tier 1B Staging, Stage 2 Isolated Extraction & Full-Corpus Sweep (complete, 2026-12-25).**
- **Pre-write backup:** `eshia-research/eshia_research.before-sprint3-stage2-sweep.20261224.db` (6,671,761,408 bytes).
- **Phase 0 (Hygiene, Override Fix & Quarantine Guard):**
  - Committed Pass 2 Twelve-Imam audit report (`cfef134`: `docs/audits/twelve-imams-pass2-20261224.md`).
  - Fixed `alkafi-1391` (`person_resolution_decisions.id=180085`, `chain_node_id=613497`, `ابن محبوب`) from `person:705` (`أحمد بن علي بن محبوب`) to `person:3063` (`الحسن بن محبوب`) per explicit full-name parallels in `faqih-5400` and *Kamāl al-Dīn* 1:311/313.
  - Read-only override collision sweep of all 3,953 `approve_external_override` rows logged in `eshia-research/scratch_audit/override_collisions_20261224.json` (NOT bulk-mutated): **41 total overrides** mapped `ابن محبوب` to `person:705` (16 directly colliding with explicit `الحسن بن محبوب` identical-neighbor parallels); **3 overrides** mapped `أبي حمزة الثمالي` to `person:3317` (`الحسين ابن بنت أبي حمزة الثمالي`); **33 overrides** mapped bare `أحمد بن محمد` to `person:901` (`الأشعري`) against explicit `person:860` (`أحمد بن محمد بن خالد`) parallels.
  - Default-excluded `71860` (Biḥār) and all manifest `action == "QUARANTINE"` books (including `12013` ʿAyyāshī) from MCP `search_library`, `audit_claim_cluster`, and `run_forensic_sweep` (requiring explicit `include_quarantined=True`).
- **Phase 1 (Sprint 3 Tier 1B — 21 eShia Books):**
  - Crawled all **21/21** books (`14032`, `15257`, `10107`, `15339`, `15151`, `15033`, `15035`, `27725`, `10414`, `27013`, `15126`, `27036`, `27040`, `15197`, `15213`, `15254`, `27035`, `15165`, `16013`, `15235`, `15107`) in 13m 27s: **+8,682 new pages**, 0 errors, 0 redirect rejections, including `unit=0` pages; all 21 added to `HIDDEN_FROM_PUBLIC_SOURCE_BOOK_IDS`. Rebuilt `pages_fts` (`143,824` indexed pages; total `pages = 144,925`).
- **Phase 2 (Stage 2 Isolated Offline Parsing — 37 Chained Books):**
  - Added Alembic migration `b2f7c8d9e104` (`staged_reports`, `staged_chains`, `staged_chain_nodes`) + `staged_reports_fts` + `src/eshia_research/stage2_extract.py` (`extract-stage2`).
  - Strictly excluded `12013` (`0` rows in `staged_reports`). Extracted **25,578 reports**, **25,005 chains**, **108,511 chain nodes**, **0 orphans**, **25,578** indexed in `staged_reports_fts`.
  - **Zero production graph mutations verified:** `PRAGMA quick_check = ok`, `hadiths = 90,407`, `chains = 89,536`, `chain_nodes = 405,799`, `mention_resolutions = 605,900`, `persons = 16,991` (byte-identical to pre-write baseline).
- **Phases 3–4 (Deterministic Full-Corpus Forensic Sweep Engine & Benchmark):**
  - Implemented `src/eshia_research/forensic_sweep.py`, CLI `sweep`, and read-only MCP tool `run_forensic_sweep`.
  - Ran 100% benchmark sweep (`twelve_imams_ghayba`) across all 41 chained books -> `docs/audits/sweeps/twelve-imams-ghayba-20261225.{json,md}`: **795** primary matching reports (**101** Four Books, **694** Stage 2), **1,120** chains, **783** unique families (**3** `high_textual_coupling`), **544** unique narrators joined against 6 primary rijāl books + Muʿjam; monotonic vertex-disjoint independent paths (`conservative=219`, `most_probable=216`, `max_dependence=151`); chain buckets (`unbroken_individually_attested=5`, `conditional_only=695`, `broken_by_rijal=103`, `broken_by_gap=317`); **603 backend tests pass**.

**Audit Engine v2 — Sweep Calibration v2 (complete, 2026-12-25).**
- **Pre-write backup:** `eshia-research/eshia_research.before-sweep-calibration-v2.20261225.db` (6,671,761,408 bytes). Older backups retained untouched.
- **Confirmed `person_resolution_decisions` override fixes:** Fixed **16/16** colliding `ابن محبوب` → `person:705` overrides to `person:3063` (`الحسن بن محبوب`) and **37/37** literal `أبي حمزة الثمالي` (without `بنت`) overrides wrongly mapped to `person:3317` to `person:1952` (`ثابت بن دينار`). Bare `أحمد بن محمد` left untouched.
- **Stage 2 offline re-extraction (`stage2_extract.py`, all 37 chained books; `12013` excluded):** Added divider-less footnote & apparatus filters (`15084:251` stray footnote chains = **0**) and `Stage2PillarContext` (Maʿṣūm kunya endpoints, unanimous pillars, Qummī compiler pillar, and speaker-scoped `أبي`/`أبيه` tagged `compiler_father_scope` for sensitivity toggling). Result: **25,559** `staged_reports`, **24,068** `staged_chains`, **105,920** `staged_chain_nodes`, **25,559** `staged_reports_fts`, **0 orphans**. `PRAGMA quick_check = ok`; production tables untouched (`hadiths = 90,407`, `chains = 89,536`, `chain_nodes = 405,799`, `mention_resolutions = 605,900`, `persons = 16,991`).
- **Sweep calibration & 3 surgical claim sweeps (`forensic_sweep.py`):**
  - Isolated all *Fihrist* (`14010`) route-rating clauses and tabular route-appendix pages (`p. >= 285`) strictly under `book_route_ratings` (verified `سعيد بن غزوان` and `الفضل بن شاذان` no longer show `early_tadif=14010`).
  - Upgraded matn clustering to honorific/wrapper-stripped two-tier clustering (Tier 1 3-gram Jaccard/containment + Tier 2 TF-IDF cosine `>= 0.55` paraphrase clusters) and added family-capped (max 1/family) vertex-disjoint path packing across `conservative` / `most_probable` / `max_dependence`, plus split `conditional_reason_breakdown`.
  - **Claim A (`docs/audits/sweeps/claim-a-twelve-count-20261225.{md,json}`):** 198 reports, 230 chains, 160 Tier 1 → 150 Tier 2 families; resolved family-capped disjoint paths `62 / 61 / 47` (Tier 2: `61 / 60 / 47`); buckets: `unbroken=0`, `conditional=166`, `broken_by_rijal=15`, `broken_by_gap=49`.
  - **Claim B (`docs/audits/sweeps/claim-b-twelve-named-list-20261225.{md,json}`):** 311 reports, 476 chains, 293 Tier 1 → 278 Tier 2 families; resolved family-capped disjoint paths `111 / 104 / 90` (Tier 2: `109 / 103 / 88`); buckets: `unbroken=5` (0 actual 12-Imam named-list reports on verbatim audit), `conditional=313`, `broken_by_rijal=21`, `broken_by_gap=137`.
  - **Claim C (`docs/audits/sweeps/claim-c-twelfth-birth-sightings-20261225.{md,json}`):** 101 reports, 159 chains, 85 Tier 1 → 80 Tier 2 families; resolved family-capped disjoint paths `39 / 36 / 35` (Tier 2: `39 / 36 / 35`); buckets: `unbroken=2` (0 actual birth/sighting reports on verbatim audit), `conditional=93`, `broken_by_rijal=10`, `broken_by_gap=54`.

**Audit Engine v2 — Sweep Calibration v2.1 (complete, 2026-12-25).**
- **Early-rijāl kunya/laqab lookup fix (`forensic_sweep.py`):** Combined `person_id`-linked `RijalStatement` quotes (`najashi`, `kashshi`, `tusi`, `ibn_al_ghadairi`, `allama_hilli`) with homonym-grandfather guard, stripped `ism + nasab` keys + `PersonSurfaceForm` aliases + per-book `ext-rijal-*` headings, per-book exact-phrase `pages_fts` queries excluding back-of-book index pages (`14028>462`, `12146>452`, `14010>284`, `27444>126`, `14022>446`), and next-entry boundary slicing. Verified all major pillars (`محمد بن يحيى العطار`, `محمد بن الحسين بن أبي الخطاب`, `علي بن إبراهيم بن هاشم`, `محمد بن أبي عمير`, `الحسن بن محبوب`, `سعيد بن غزوان`, `علي بن رئاب`) hit their true early `14028`/`14010`/`12146` entries cleanly and `alkafi-881` lands in `unbroken_individually_attested`.
- **Stratified sensitivity + near-miss + noise cleanup (`forensic_sweep.py`, `stage2_extract.py`):** Added 3-tier `stratified_sensitivity` (`unbroken_individually_attested`, `non_broken`, `all_resolved_chains`), `near_miss_single_condition_chains`, inline `* (هامش)` footnote stripping, and explicit list/succession-cue gating on Claim B multi-Imam regex. **604 backend tests pass** (no DB mutation; read-only sweep refresh).
- **Updated Claim A / B / C counts (41 chained books, Biḥār & ʿAyyāshī excluded):**
  - **Claim A (`twelve-count`):** 198 reports, 230 chains, 160 T1 → 150 T2 families; buckets `unbroken=0`, `conditional=155` (`near_miss=18`), `broken_by_rijal=26`, `broken_by_gap=49`; stratified T1 family-capped disjoint (`cons/mp/max`): unbroken `0/0/0`, non_broken `43/41/35`, all `62/61/47`.
  - **Claim B (`twelve-named-list`):** 310 reports, 475 chains, 292 T1 → 278 T2 families; buckets `unbroken=5` (0 actual named 12-Imam lists on verbatim audit), `conditional=286` (`near_miss=67`), `broken_by_rijal=47`, `broken_by_gap=137`; stratified T1 family-capped disjoint: unbroken `5/5/5`, non_broken `73/67/59`, all `110/103/89`.
  - **Claim C (`twelfth-birth-sightings`):** 99 reports, 157 chains, 83 T1 → 79 T2 families; buckets `unbroken=4` (`alkafi-881` naming prohibition + `27045` 2:440/441 al-Ḥimyarī→al-ʿAmrī reports [note: 2:440 upper shaykh `محمد بن موسى بن المتوكل` is unattested; 2:441 + near-miss `alkafi-863` share the single Ḥimyarī→al-ʿAmrī bottleneck] + off-topic `istibsar-1065`), `conditional=88` (`near_miss=19`), `broken_by_rijal=12`, `broken_by_gap=53`; stratified T1 family-capped disjoint: unbroken `3/3/3`, non_broken `21/19/19`, all `38/35/34`.

**Audit Engine v2 — Pillar 2 Full Audit (Taḥrīf, Qirāʾāt & Preservation, Steps 1–3 complete, 2026-12-25).**
- **Rijāl bio-page bounds & phrase fixes (`forensic_sweep.py`):** Added min/max bio-page bounds (`14010` 34–284, `12146` 21–452, `14022` 47–446, `27444` 36–126), inline `12146` entry-boundary splitting, and negated/non-pejorative guards (`عن ضعيف`, `مختلطة`, `وثقتهم`, `أوثق أهل زمانه`), eliminating false *taḍʿīf* on `صفوان بن يحيى`, `علي بن الحسن بن فضال`, `محمد بن مسلم الثقفي`, and `عبد الرحمن بن الحجاج`.
- **Three surgical Pillar 2 sweeps across all 41 chained primary books (`Biḥār 71860` & `ʿAyyāshī 12013` excluded from chain counts):**
  - **T1 (`docs/audits/sweeps/tahrif-t1-explicit-20261225.{md,json}`):** 162 reports (32 4B, 130 S2; 516 Biḥār / 25 ʿAyyāshī excluded), 215 chains, 155 T1 → 146 T2 families (5 coupled); buckets `unbroken=2` (`0` genuine taḥrīf after audit), `conditional=113` (`near_miss=28`, including `alkafi-3591` 17,000 verses), `broken_by_rijal=6`, `broken_by_gap=94`; T1 family-capped disjoint: unbroken `1/1/1`, non_broken `45/36/35`, all `67/57/50`.
  - **T2 (`docs/audits/sweeps/tahrif-t2-hakadha-qiraat-20261225.{md,json}`):** 75 reports (25 4B, 50 S2; 883 Biḥār / 85 ʿAyyāshī excluded), 106 chains, 72 T1 → 70 T2 families (2 coupled); buckets `unbroken=0`, `conditional=50` (`near_miss=8`), `broken_by_rijal=5`, `broken_by_gap=51`; T1 family-capped disjoint: unbroken `0/0/0`, non_broken `22/18/18`, all `32/29/27`.
  - **T3 (`docs/audits/sweeps/tahrif-t3-counter-preservation-20261225.{md,json}`):** 58 reports (28 4B, 30 S2; 446 Biḥār / 25 ʿAyyāshī excluded), 64 chains, 49 T1 → 42 T2 families (4 coupled); buckets `unbroken=0`, `conditional=37` (`near_miss=6`, including `alkafi-3576` one-ḥarf), `broken_by_rijal=2`, `broken_by_gap=25`; T1 family-capped disjoint: unbroken `0/0/0`, non_broken `14/14/14`, all `28/27/26`.
- **Step 3 MCP Cross-Examination (`docs/audits/tahrif-qiraat-audit-20261225.md`, `claudeAgent/claude-opus-5-6`, 189/189 Arabic quotes verified, 155/155 pages retrieved):**
  - Identified 4 explicit alteration/omission/scribe-error chains surviving strict per-transmitter checking (`alkafi-7443` Q 5:95 scribe error; `alkafi-3591` 17,000 verses [printed reading vs Majlisī's Hārūn b. Muslim variant]; `alkafi-15329` Q 9:40; `tahdhib-10831` stoning verse) plus 1 strict counter-report (`alkafi-753` 1:286, God did not name ʿAlī in the Qur'an), while confirming the "concerning ʿAlī" *hakadhā* cluster is weak (12 witnesses → 5 components, 0 passing strictly) and no early report asserts the ʿUthmānic codex is complete (`alkafi-3586` is interim until the Qāʾim brings out ʿAlī's codex).
  - Control audit across `41855` / `41882` / `41895` (25 passages): 3 full qirāʾāt matches, 1 partial, 1 gloss, 20 with no matching control reading. Cross-checked `12010` (*al-Bayān*, `uncorrected`), `71470` (*Iʿtiqādāt*), and `15133` (*Awāʾil*). Cross-pillar verdict: Pillar 2's explicit alteration/omission reports have **strictly stronger** surviving chains than Pillar 1's twelve-count and named lists.

**Audit Engine v3 — Engine Completion & Accuracy Seal (COMPLETE, 2026-12-25).**
- **Pre-write backup:** `eshia-research/eshia_research.before-engine-completion-v3.20261225.db` (`6.21 GB`; all older backups retained untouched; current live DB `eshia_research.db` = `8.57 GB`).
- **Locked pre-write baseline (604/604 pytest):** `books=7,654`, `pages=144,925`, `hadiths=90,407`, `chains=89,536`, `chain_nodes=405,799`, `mention_resolutions=605,900`, `persons=16,991`, `staged_reports=25,559`, `staged_chains=24,068`, `staged_chain_nodes=105,920`.
- **Verified post-seal counts (607/607 pytest, `alembic check` clean, `PRAGMA quick_check: ok`):**
  - Production tables **100% immutable**: `hadiths=90,407`, `chains=89,536`, `chain_nodes=405,799`, `mention_resolutions=605,900`, `persons=16,991`.
  - Corpus shelf expanded to `books=7,663`, `pages=205,473` (`+60,548` verbatim Arabic pages; `pages_fts=204,071`), including all **8** AB Library works (`ab:9347` Nawbakhtī, `ab:9461` Saʿd, `ab:3087` al-Faḍl b. Shādhān *al-Īḍāḥ*, `ab:4860`, `ab:2820`, `ab:6590`, plus QUARANTINE `ab:13367` & `ab:2975` — `3,189/3,189` pages, `0` errors), all **49** remaining `lib.eshia.ir` manifest works (`0` errors — including `10040` *al-Masāʾil al-Sarawiyya*, `15171` *Rasāʾil al-Murtaḍā*, `86469` *al-Tibyān*, `12023` *Majmaʿ al-Bayān*, `71402`, `27005`, `27782`, `13031`, `13056`, `27004`, `15089`, `15176`, `41851`, `86666`, all 8 remaining Tier 1A rijāl encyclopedias, 7 remaining Tier 1B books, and 20 Tier 2/3 QUARANTINE books), and al-Sayyārī's *Kitāb al-Qirāʾāt* (`sayyari:qiraat`, `200` pages from Archive.org EPUB, flagged `digital_warning="ocr_uncorrected"`). All new IDs hidden from `public_catalog_filters()` (`0` leaks).
  - Stage 2 isolated tables: `staged_reports=27,263` (`staged_reports_fts=27,263`), `staged_chains=25,711`, `staged_chain_nodes=113,502`, `0` orphans, `0` quarantined books in `staged_reports`.
  - Phase 2–3 engine upgrades: trailing cross-ref suffix stripping + re-resolution (`مثله`/`مثله سواء`/`نحوه` fixing `alkafi-1384`), preceding-matn inheritance (`alkafi-1383` → `alkafi-1384`), reversible upper-chain `taʿlīq`/`وبهذا الإسناد` inheritance (`alkafi-3590` → `alkafi-3591`), hybrid Chapter/Bāb + FTS5 sweeps, spaced-conjunction normalisation (`و الله` → `والله`), Pillar 2 precision/recall fixes, and reversible `teacher_student_route_prior` (`most_probable_unbroken` reported alongside `conservative`).
  - Phase 4 repairs (audit ledger in `eshia-research/scratch_audit/miraat_alignment_audit_20261225.json`): repaired `62` Vol 1–7 + `27` anchored Vol 8 *al-Rawḍa* *Mirʾāt al-ʿUqūl* off-by-one grade shifts (total `89`, verifying `alkafi-15329` #571 → `موثق` on `26/566`) and fixed all `24` remaining `ابن محبوب` → `person:3063` overrides (`0` rows left pointing to `person:705`).
  - Phase 5–6: locked permanent epistemic guardrails in `docs/audits/AUDIT_PROTOCOL.md` + MCP server instructions + sweep metadata; re-ran all 6 symmetric v3 sweeps (`docs/audits/sweeps/*-v3-20261225.{json,md}`), passing 10/10 mandatory v3 automated checklist items and 11/11 live read-only MCP `search_reference_texts` smoke tests.

**Audit Engine v3.1 — Judge-Mode & Witness-Ledger Patch (COMPLETE, 2026-12-25).**
- **Deterministic Witness Ledger:** Added read-only `src/eshia_research/witness_ledger.py` + MCP tool `compute_witness_ledger(witness_ids, mode)` + `tests/test_witness_ledger.py` (**609/609** backend tests pass; `alembic check` clean). Eliminates hand-counted witness tallies and detects dual-role lower transmitters (`dual_role: true`), per-book counts, distinct endpoints, orthographic canonical matches (`most_probable` vs. `conservative`), and per-witness `matn_sha256_short` hashes.
- **Protocol v3.1 (Judge Mode):** Upgraded `docs/audits/AUDIT_PROTOCOL.md` and synced `MCPServer(instructions=...)` in `src/eshia_research/mcp/server.py` (deterministic counts only, neutral judicial register, strict witness & causal hygiene, mandatory Logical Reduction stage).
- **2-Monograph Micro-Pull (`graph_partition="none"`, zero chain/Stage 2 writes):** Ingested verbatim from `lib.eshia.ir` and indexed in `pages_fts`: `10431` (al-Sharīf al-Murtaḍā, *Tanzīh al-Anbiyāʾ*, `188` pages including page `0`, `187` FTS rows; `15145` logged `COLLATION_ONLY`) and `15202` (al-Shaykh al-Mufīd, *ʿAdam Sahw al-Nabī*, `32` pages, `32` FTS rows). Both registered in `SPRINT34_KALAM_USUL_SOURCE_BOOK_IDS` (hidden from `public_catalog_filters()`, `0` leaks) and `docs/corpus/Usul16-Manifest.json`. Production & Stage 2 counts strictly unchanged (`PRAGMA quick_check = ok`, `hadiths=90,407`, `chains=89,536`, `chain_nodes=405,799`, `mention_resolutions=605,900`, `persons=16,991`, `staged_reports=27,263`).
- **Re-sealed *Sahw al-Nabī* Audit (v3.1):** Saved at `docs/audits/sahw-al-nabi-isma-v3.1-20261225.md` using exact `compute_witness_ledger` JSON (`14` Four Books pro-*sahw* witnesses across `7` endpoints / `6` disjoint from dual-role `person:5521` Samāʿa b. Mihrān vs. `1` anti-*sahw* witness `tahdhib-2990`), verbatim rational proofs from `15202` & `10431`, strict witness/causal hygiene, and 3-model Logical Reduction.

**Narrator identification from al-Khūʾī's own title verdicts (COMPLETE locally, 2026-12-25; production unchanged).**
- **Root cause:** al-Khūʾī says who most bare titles are ("X هذا هو Y", "متحد مع من بعده", "مشترك بين…"), but the resolver discarded those entries, cut candidates to six, and let a lone first name pick a nisba-only entry. `rijal/title_verdicts.py` now reads the verdicts; `rijal/name_context.py` (`refine-name-context`) identifies further titles from written-out names between the same neighbours, only where a hidden-name test on the other compilers' books reaches 95%.
- **Changed:** `mention_resolutions` 605,900 → 380,453 rows (same 200,134 mentions; the rest were losing candidates), `person_generations` 6,524 → 6,638, `persons` 16,991 → 16,994 (latent). Chains, chain nodes, hadith text, reviewed decisions and Stage 2 compared identical.
- **Named mentions identified, Four Books:** 87,684 → 125,280 of 157,673 (55.6% → 79.5%; Kāfī 79.5, Faqīh 79.0, Tahdhīb 78.8, Istibṣār 81.1). Chains with every man identified: 6,224 → 14,048 of 43,051.
- **Corrected "confident" errors:** 3,674 identities changed and 1,219 withdrawn to ambiguous, chiefly صفوان (al-Jammāl → Ibn Yaḥyā, 1,616) and جميل (no longer al-Rawāsī).
- **Checks:** parallel copies agree 135/140 (was 53/82); hidden-name test 22,370/22,876; links running backwards on one fitted timeline 1.06% → 1.12% while links doubled (excluding ʿAlī b. Ibrāhīm from his father); 0 bare-form leaks; 0 reliable generation violations; 619 tests, `alembic check`, `quick_check` pass.
- **Caveats:** the generation gate now covers fewer links (Kāfī 2,495 → 1,061 checkable) because the lattice marks a well-attested man `conflict` after one odd link. `eval-resolution` corroboration uses truncated occurrence lists, so its fall in Tahdhīb (79.9% → 54.2%) is not an error rate; against al-Khūʾī's full lists it rose 84.1% → 94.0%, though that check shares its source with the verdicts. 32,393 named mentions remain unidentified, led by أحمد بن محمد, أبو بصير and محمد بن يحيى. Stage 2 works have not been re-resolved.
- **Rollback:** the untouched original, `eshia-research/eshia_research.before-title-verdicts.20261225.db`.

**Narrator register: every name in every parsed chain recorded (local only, 2026-12-25; production unchanged).**
- **Scope:** rebuilt Muʿjam parse + person layer + resolution pipeline, added al-Namāzī's *Mustadrakāt* (`12156`, hidden from the catalogue), added table `chain_names` (migration `c3a8d9e0f215`). Rollback: `eshia-research/eshia_research.before-narrator-register.20261225.db`.
- **Muʿjam (`mujam_v3`):** 108 of 113 missing entries recovered (their text had been glued to the previous man) and names cut at a lost closing bracket repaired. Still missing: 1901, 8471, 9032, 13107, 14438. Person ids now survive rebuilds, so reviewed decisions keep their man.
- **Namāzī:** 18,793 entries, 8 of 18,120 contents headings missing; 9,991 marked "not mentioned by earlier authors". 11,442 became new persons (`namazi_entry`); some may be catalogued men under a variant name. They never compete in Four Books resolution. Persons 16,994 → 28,560, every one except the 14 maʿṣūmūn and 17 latent fathers with a biography entry.
- **`chain_names`** (one row per *name*, not per proven person; 28,109 names after 9,952 non-names):

| Status | Names | Mentions | Meaning |
|---|---|---|---|
| identified | 11,943 | 241,018 | one catalogued man |
| imam | 1,178 | 11,176 | |
| shared | 2,082 | 112,586 | several known men answer to it |
| possible_match | 5,048 | 9,838 | like a catalogued man, but his biography does not give the extra words |
| probable_spelling_variant | 219 | 315 | one letter from a catalogued name |
| unlisted | 7,639 | 15,372 | in no biographical book held; profile built from his chains |
| not_a_name | 9,952 | 48,150 | "his father", book titles, report text; kept visible |

- **Unchanged:** hadiths, chains, chain nodes, Stage 2 tables and external reviews compared identical. Four Books named mentions identified 126,889 → 126,881 (all node types).
- **Caveats:** covers the Four Books, Biḥār and the 45 staged works; *Wasāʾil* and the rest have no parsed chains. Fragments and spelling variants remain among `unlisted`. The register's identity is by name alone; `mention_resolutions` remains the authority for a given chain. One reliable generation violation: `alkafi-442`, «محمد بن عمارة» read as al-Dhuhlī; the rule behind it is right for 3,000+ other mentions, so it stands.

**Unlisted names matched to known men (local only, 2026-12-25; production unchanged).**
- **Scope:** rebuild `chain_names` only, plus six Sunni dictionaries as reference (`import-sunni-rijal`: `40205` al-Jarḥ wa-l-taʿdīl, `40341` Tahdhīb al-tahdhīb, `22013` Tārīkh Baghdād, `40424` Lisān al-mīzān, `40200` Thiqāt Ibn Ḥibbān, `40173` al-Iṣāba; 75,111 entries, 28,268 pages). Rollback: `eshia-research/eshia_research.before-name-matching.20261225.db`.
- **Sunni entries identify, never grade:** no person, no narrator id, no `pages_fts` rows, hidden from the public catalogue, not audit sources. A later `rebuild-fts` would index their pages.
- **How** (`rijal/chain_context.py`): a name is matched when its words fit a known name *and* (a) the same rare neighbours stand beside both in the chains, or (b) the entry names his chain neighbours, with more evidence required the more namesakes the book has.
- **Result** (names / mentions): identified 11,943 → 14,838 / 249,737; possible_match 5,048 → 4,376 / 7,274; unlisted 7,639 → 4,621 / 7,652; spelling 219 → 141 / 195. New: `variant` 578 / 880 (another spelling of a commoner unlisted name) and `sunni_books` 295 / 805 (biography only in a Sunni dictionary). `shared`, `imam` and `not_a_name` unchanged.
- **The original 7,639 unlisted:** 1,541 identified, 390 variants, 244 Sunni books, 843 possible (`profile_json.same_name_in`: a sole namesake exists but nothing confirms him), 4,621 left (3,449 occur once).
- **Checks:** given another name's neighbours, (a) matches 24 of 12,906 names against 2,614 with the right ones, and (b) 26 of 5,000 against 825. All other tables lost or changed no row.
- **Caveats:** some of the 4,621 are not men (book titles, text fragments). A few well-known men known by title remain (الحبري, أبو الصلت الهروي, أبو جعفر الطوسي). Khūʾī and Namāzī list some men twice, so persons are over-counted. `mention_resolutions` was not changed.

**All surviving Shiʿi hadith books: download, split, repeat grouping & full-shelf topic census (COMPLETE locally, 2026-12-26; production unchanged).**
- **Rollback:** `eshia-research/eshia_research.before-hadith-books.20261226.db` (`9,311.9 MB`); active local DB `eshia-research/eshia_research.db` (`14,048.6 MB`).
- **Crawler & HTML footnote fix (`crawler/jobs.py`, `crawler/parser.py`):** preserved `response.url` on redirect so out-of-range volume/page requests no longer duplicate title pages (cleaned 171 existing duplicate cover rows), preserved HTML footnote dividers before text extraction, replaced Persian *Ṣaḥīfa al-Sajjādiyya* with an Arabic edition, and crawled all 34 missing hadith works + *Wasāʾil* HTML (`pages` `205,473` → `308,950`; `0` lost/changed rows across all 40+ untouched tables; `PRAGMA quick_check = ok`, `foreign_key_check = []`).
- **107-book split hadith shelf (`collection_split.py`, `stage2_extract.py` — `351,903` split reports total):**
  - **Core canon & *Biḥār* (`5` books in `hadiths`):** **`90,407` reports** (`chains=89,536`, `chain_nodes=405,799`, `mention_resolutions=380,589`, `persons=28,560` — production reader/graph tables 100% immutable).
  - **Re-split 45 early primary chained books (`tiers 1B + 1C` in `staged_reports`):** **`28,639` reports** (`25,673` `primary_text`, `2,431` `unmarked_text`, `514` `modern_mustadrak`, `21` `editorial_supplement`), **`24,580` `staged_chains`**, **`126,600` `staged_chain_nodes`**. Repaired under-split works (*Baṣāʾir* `397` → `1,440+`, *ʿIlal* `954` → `1,447`) and over-split works (*Amālī al-Ṭūsī* `2,401` → `~1,550`), eliminated `2,000+` false chains from follow-up questions (`«وسألته عن…»` in *Qurb al-Isnād* / *Masāʾil ʿAlī b. Jaʿfar*), tagged modern editors' additions as `modern_mustadrak`, separated misattributed *Uṣūl 16* sub-notebooks, and corrected *Tafsīr al-Qummī* Abū al-Jārūd scope (`909` → `198`). Note: earlier v2/v3 sweep counts over Stage 2 reflect the prior split until re-swept.
  - **57 collection / unchained works (`tier="collection"` in `staged_reports`, `0` chains so secondary re-quotes never add witnesses):** **`232,857` reports** (`221,621` `primary_text`, `11,236` `unmarked_text`), including *Jāmiʿ Aḥādīth al-Shīʿa* (`43,976`), *Wasāʾil al-Shīʿa* (`35,943`), *al-Wāfī* (`25,670`), *Mustadrak al-Wasāʾil* (`23,209`), *Nūr al-Thaqalayn* (`13,406`), *al-Burhān* (`12,117`), *Ghurar al-Ḥikam* (`11,821`), *Ithbāt al-Hudāt* (`8,669`), *Mustadrak al-ʿAwālim* (`7,924`), *ʿAwālī al-Laʾālī* (`4,923`), *Daʿāʾim al-Islām* (`3,505`), *Makārim al-Akhlāq*, *Ḥilyat al-Abrār*, *Nahj al-Balāgha*, *al-Ṣaḥīfa al-Sajjādiyya*, *Kitāb Sulaym*, *al-Iḥtijāj*, *Tuḥaf al-ʿUqūl*, and *Tafsīr al-ʿAyyāshī*.
  - **Indexes rebuilt:** `staged_reports_fts = 261,496` rows (`102` `staged_reports` books); `chain_names = 36,713` rows (`identified=15,152`, `imam=1,145`, `shared=2,089`, `possible_match=4,197`, `unlisted=4,504`, `variant=686`, `sunni_books=304`, `probable_spelling_variant=137`, `not_a_name=8,499`).
- **Cross-compendium repeat grouping & orphan engine (`report_groups.py`):** strips chains, compiler sigla (*Biḥār*, *Wasāʾil*, *Jāmiʿ*, *Mustadrak*), honorifics and trailing remarks (`بيان:`/`أقول:`), matches both full copies and *taqṭīʿ* legal excerpts with a rare-word floor, collapses derivative compendia under `secondary_citations` (`0` witness weight) beneath the earliest surviving primary witness (`early_primary` / `unchained_monograph`), verifies candidate `late_compendium_orphan` items via FTS across all early books, and parses the late compiler's cited source.
- **Full-shelf topic census & blind recall benchmark (`topic_census.py`, CLI `topic-census` / `benchmark-recall`, read-only MCP `query_topic_hadiths` / `measure_topic_recall`):** multi-channel FTS5 + chapter/bāb retrieval (`hadiths.section_title`, `topics`, `thaqalayn_structure_maps`, `staged_reports.metadata_json $.chapter`) + ditto-matn (`مثله`/`نحوه`) resolution, Imam speaker attribution, primary chain scoring (`compute_witness_ledger` + `run_forensic_sweep`), and explicit coverage ledger. On the 5-chapter / 189-report blind recall benchmark (*Uṣūl al-Kāfī*, *Furūʿ al-Kāfī*, *Wasāʾil*), text-only + parallel grouping with target headings masked recovers **`92 / 189` (`48.7%`)** while hybrid chapter + text retrieval recovers **`189 / 189` (`100.0%`)**.
- **Caveats:** where an online OCR edition misprints or drops a printed hadith number (*Wasāʾil* ~281, *Mustadrak* ~148, *al-Wāfī* ~182, *ʿAwālī* ~452+), the hadith's text stays joined to the preceding entry rather than vanishing; prose-heavy treatises without printed report numbers (*al-Ṭarāʾif*, *Saʿd al-Suʿūd*, *Kashf al-Maḥajja*) split at passage openings. **711 backend tests** and `alembic check` pass.

**Public Remote MCP, OpenAPI REST Tools, `/mcp` Setup Hub & 107-Book Production Deployment (COMPLETE, 2026-12-27).**
- **External Zero-Auth Multi-Transport Tools (`mcp/tools.py`, `mcp/corpus_tools.py`, `mcp/guides.py`, `mcp/http_mount.py`, `api/main.py`):** expanded the read-only MCP engine (`mode=ro` + `PRAGMA query_only = ON`) to **14 tools** (adding `list_corpus_books`, universal `get_report_detail` across all `351,903` canonical/staged/collection UIDs with cross-compendium parallel lookup, and `lookup_chain_name` over the `36,713`-row narrator register), MCP Resources, MCP Prompts, background `status="running"` continuation for long sweeps, and 4.4× faster FTS/sweep execution (`151s → 34s`). Mounted with open CORS (`*`) and `enable_dns_rebinding_protection=False` at:
  - **Streamable HTTP MCP:** `https://usul16.com/api/mcp` and `https://usul16.com/mcp` (via `web/src/proxy.ts` content-negotiated proxy; browsers receive the `/mcp` setup guide)
  - **Legacy SSE MCP:** `https://usul16.com/api/mcp-sse/sse` (and `/mcp-sse/sse`)
  - **OpenAPI 3.1 REST Tools:** `https://usul16.com/api/tools/<tool_name>` + `https://usul16.com/api/tools/openapi.json`
- **Public Setup Guide (`web/src/app/mcp/`, `SiteHeader.tsx`, `SiteFooter.tsx`, `dictionaries.ts`, `sitemap.ts`):** bilingual (`en`/`ar`), light/dark copy-paste setup guide for Claude, Claude Code, ChatGPT, Codex, Gemini, Antigravity, Cursor, Windsurf, VS Code, and REST/cURL.
- **Production Database Refresh (`usul16.com`):** deployed compact 107-book (`351,903`-report) snapshot (`5,950.0 MB` after stripping crawl-only `pages.html_raw` + `VACUUM`; SHA-256 `2127c610b377c294025cd3e0d8fad6ca5cb080f158176435ef98eccc232b70e9`; `PRAGMA quick_check = ok`), preserving the prior `3.1 GB` DB as rollback backup on the VPS (`~9.8 GB` free disk remaining). **743 backend tests** and Next.js production build pass.

---

## 4. Rijal / Tamyiz engine (person identity)

Three distinct objects: chain-node **mention** → Mu'jam **entry** (evidence) → **person**
(historical individual). `chain_nodes.canonical_narrator_id` means "entry citation";
person identity is a separate claim in `mention_resolutions`, each with a rendered *dalil*.

Phases (all shippable independently): **A** person ontology + name grammar · **B** reference
calculus (أبيه/عنه/بهذا الإسناد, 'iddah rosters) · **C** tabaqat lattice (generation
intervals) · **D** global/context resolution + compiler & kunya priors · **E** tashif/saqt
criticism (annotate only, never edit text).

**Re-run order matters** — changing Mu'jam or the person layer invalidates everything
downstream. The order is in §10. Repeat the final command to prove it resolves and expands
zero additional rows.

**Measured state:** see the 2026-12-25 narrator-identification entry in §3.

**DONE definition (standing):** every node is either resolved-with-dalil, ranked-ambiguous
with candidates shown, or flagged. The current plateau is the *honest* answer —
**do not chase 100%.**

### Offline external rijāl witnesses (2026-08-23)

The site owner gave the project owner permission to use/scrape the source content. The
pipeline in `rijal/shiaresearch.py` keeps acquisition separate from the product runtime:
`crawl-external-rijal` writes a resumable local snapshot, `import-external-rijal` defaults to
rollback-only, and `audit-external-rijal` is read-only. Imported books use local URNs,
`rijal_entries.source_url` is NULL, and all six possible `ext-rijal-*` containers are hidden
from public catalogue/book/search surfaces. Internal source key, work slug, UID, citation,
retrieval time and snapshot hash remain available for auditability.

Current committed main-DB state from snapshot SHA-256
`f3600991c8c80e27c466a7e8fc0ad12dbdb91393b7e06405bb015737761f346c`:

- 11,525 title-level (`metadata_only`) witnesses: Najāshī 1,267; Kashshī 1,151;
  Ṭūsī 6,465; al-Fihrist 908; al-Ḥillī 1,734.
- **9,962 single-person witnesses resolved**: 5,155 exact, 175 full-form, 2,946
  deterministic name-variant, 132 same-person-equivalent, 15 Fihrist source-number,
  20 locally quoted text-witness, and 1,519 attached to external-origin identities.
  There are **0 fuzzy links and 0 unmatched person records**.
- 1,096 genuinely ambiguous homonym/vague-name records retain 11,516 candidate links;
  152 records are non-person headings and 315 are multi-person headings. Of the latter,
  184 already carry 290 typed person links without forcing a single `narrator_id`.
- **1,325 externally evidenced identities** were created with `origin=external_rijal`,
  bringing the person count from 15,644 to **16,969**. Re-running the import creates
  zero more identities. `build-person-layer` reads only source book `14036` /
  `mujam_numbered_entry`, then rehydrates and relinks external identities after a rebuild.
- Public payloads exposed catalogue metadata but not biography bodies, so do not describe
  these rows as full biographies. Al-Khūʾī was not re-imported: it is already the local
  identity spine, and the source rate-limited the optional cross-check.
- Full-file rollback backup:
  `eshia-research/eshia_research.before-external-rijal.20260823.db`, SHA-256
  `A506CEF2022950A6EF1E1944825C10C9C0C22006BC87E9F4B98225F874C5424C`.
- Pre-aggressive-import rollback backup:
  `eshia-research/eshia_research.before-aggressive-external-rijal.20260823.db`, SHA-256
  `7FA60946BDAC784FFC93C39059D830F69D519D732A873E17826EE012FE22DD6E`.
- Verification: six clean disposable-copy rehearsals, an identical second import with
  zero new identities, SQLite `quick_check=ok`, 0 dangling links, 0 external source URLs,
  and 0 external books visible in catalogue; backend **550 passed** and the Next.js
  16.2.9 production build passed. Deployed in the 2026-08-24 full-corpus refresh.

---

## 5. Standing cautions (hard-won — do not relearn these)

- **Uncertainty is displayed, never hidden.** Ranked candidates with reasons; never force a winner.
- Don't resolve ambiguous names by string match alone. A new narrator requires an explicit
  single-person source heading and must remain labelled `origin=external_rijal`.
- Don't use page breaks as hadith boundaries; don't treat every `قال`/`في`/`أن` as a safe split;
  don't use "matn contains عن/قال" as a split error (valid matns quote dialogue).
- Rejected footnote/commentary fragments must never render as hadith cards.
- After any split repair, **derived chains/resolver output are stale until rebuilt.**
- `refine-collective-context` is now deliberately idempotent: context/consensus winners cannot
  seed another automatic winner. An immediate rerun should resolve 0; do not weaken that guard
  to chase convergence (the old rounds 2–3 degraded corroboration).
- Only **anchor-derived** generations (`imam_fixed`/`ashab_anchor`/`anchor_and_propagated`)
  are hard chronology evidence; propagated ones are advisory. Fixed-Imam layers are ground
  truth and are never demoted to `conflict`.
- Translations: never join editions by number alone (this corrupted 62 rows once). Public
  English requires positive human-source provenance **or** the clearly-labelled AI tier.
- SQLite: a crawl + an indexing job writing concurrently caused "database is locked"
  (`timeout=60` + chunked commits fixed it). Don't run heavy writers against the served DB.

---

## 6. Known defects / open risks

- **Resolved (2026-08-10): Alembic schema baseline.** Migration `fa7e9c2d4b51` captures the
  nine person-resolution tables that had previously been created by
  `Base.metadata.create_all()`. It creates them on a fresh database and preserves an existing
  deployment's tables while recording the revision. `tests/test_migration_baseline.py` verifies
  both a clean `alembic upgrade head` and a legacy upgrade, then uses `alembic check` to catch
  future model/migration drift.
- Deploy verifies `systemctl is-active` only — a unit can be "active" while serving 500s.
- Local and production DBs are separate copies; confirm `sha256sum` before shipping either way.
- Backups: keep at least one copy **off** the server, and actually open/query it — a copy
  that has never been restored is not a backup.

---

## 7. `infra/deploy/deploy-db.sh` — SHIPPED (2026-07-31)

Code deploys itself when `main` is pushed; the database does not, and this is the missing
half. **It never replaces the production database** — it ships only the commentary rows that
differ.

```bash
./infra/deploy/deploy-db.sh mirat-al-uqul            # publish
./infra/deploy/deploy-db.sh sharh-al-mazandarani --dry-run
```

**Rows travel keyed by `public_id`, never `hadith_id`.** Production is a *separate copy* of
the corpus and nothing guarantees its `hadiths.id` sequence matches the local one; a row
carrying `hadith_id=19479` would silently attach a commentary to whatever hadith holds that
id there. Rehearsed against the real corpus with production's ids deliberately shifted by
4,000,000: **400 sampled links, 0 mismatches.**

**It is a delta on the wire, not a dump that is diffed on arrival.** Step 1 pulls a
fingerprint manifest back from production, so only changed rows are ever uploaded:

| | |
|---|---|
| full DB | 2.97 GB (research copy is now 6.67 GB after the Mazandarani crawl) |
| first publish of Mir'at | **11.6 MB** — 256× smaller |
| first publish of Mazandarani | 7.6 MB |
| nothing changed | **323 bytes**, and the script exits early |

Eight steps, ordered so everything that can fail without touching production happens first:

1. **Fingerprint production** (`commentary-manifest`) — small, and what makes this a delta.
2. **Export only what differs** (`export-commentary-delta --manifest`), including a list of
   `source_sequence`s that no longer exist so removals propagate.
3. **Upload** to `~/incoming`, never over the live file.
4. **`alembic upgrade head`** — `hadith_commentaries` and the person-resolution baseline may
   not exist there yet. The migrations apply forward safely to an established corpus.
5. **Back up** the live DB, timestamped, *before* any write.
6. **Validate then import** (`import-commentary-delta`): every `public_id` must resolve
   before a single row is written, then the whole delta applies in **one transaction**. A
   delta built against a different corpus aborts with production untouched.
7. **Restart** the API.
8. **Verify over HTTP** — `/health` *and* a real data endpoint returning a `commentaries`
   field, because `systemctl is-active` reports a unit that starts and then 500s as healthy.

Prints the exact rollback command on success and on every failure path.

The importer also creates the commentary's `books` row from the exported metadata if the
target has never seen that work, so a first deployment is self-contained; and it detaches an
incumbent row when a re-index moves a passage onto a hadith another passage held, which
`uq_hadith_commentaries_source_hadith` would otherwise reject.

Covered by `tests/test_commentary_transfer.py` (11 tests), including the id-mismatch case,
partial-failure atomicity, dry-run, deletions, and idempotence.

**Still true of a full-file swap**, if one is ever needed: `journal_mode=delete` means a
single file with no `-wal`/`-shm` sidecars to ship; copy to the same filesystem and `mv -f`
so the rename is atomic; readers keep the old inode until restart.

---

## 8. Suggested deploy-script improvements (high value, low complexity only)

The current script is already safe in one important way: `set -euo pipefail` with the build
*before* the restart means a failed build aborts and **leaves the old services running**.
Worth adding, in priority order:

1. **HTTP health check instead of `systemctl is-active`** (~6 lines): after restart, poll
   `curl -fsS localhost:8000/health` and `localhost:3000` for ~30 s. This is the single
   highest-value change — it converts "the unit started" into "the site actually works",
   and makes the GitHub Actions run go red when it doesn't.
2. **Echo the deployed SHA** at start and end (1 line) — makes debugging and rollback obvious.
3. **Print the rollback command on failure** rather than auto-rolling-back (auto-rollback
   needs a full rebuild, which can also fail; a loud red deploy + a copy-paste command is
   simpler and safer at this scale).
4. *(Optional)* `flock` on a lockfile so a manual run can't overlap a CI run.
5. *(Optional)* Skip `npm ci` when `web/package-lock.json` is unchanged — saves the slowest step.

Deliberately **not** recommended now: release directories + symlink swaps, artifact
publishing, blue/green, containerisation. They solve problems Usul16 does not have yet.

---

## 9. Open work queue

**Phase 4 — reader completeness** (highest leverage first):

1. Decide the actionable `faqih-5751` English boundary case.
2. Review Faqih's 2026-08-23 website route migration before replacing the old manifest.
3. Build and verify Tahdhib and Istibsar section/chapter structure against source pages.
4. Add reproducible topic coverage to both al-Tusi books.
5. Add attributable English text with explicit provenance and coverage reporting.
6. Add an attributable report-level grading layer; preserve source disagreements.

**Faqih residuals:** decide the `faqih-5751` boundary; obtain an attributable report-level
grading source; review the 2026-08-23 website route migration before replacing the old manifest;
then use contextual evidence on the 1,602 Mashyakha candidates and 2,415 ambiguous people.
Do not guess the 373 openings for which al-Saduq supplied no witness.

**Product:** both commentary sources, multi-source rendering, narrator pages, search and the
graph are live. Remaining product work is targeted commentary-link review, search/OCR and
performance—not initial integration. The detailed commentary narrative below is a historical
development record; status statements inside it describe the dated checkpoint unless the
2026-08-24 production refresh above says otherwise.

**Mir'at al-'Uqul ingestion (2026-07-28):** eShia book `71429` is fully crawled
with every source page's HTML retained: 10,914 pages across 26 volumes. Backup before
the local migration/crawl: `eshia-research/eshia_research.before-mirat-al-uqul.20260728.db`
(2,559,860,736 bytes, `quick_check=ok`). Migration `e4c91f7b2d68` is applied locally.

The `hadith_commentaries` ledger, parser and lazy public API/UI are implemented.
The reader disclosure is labelled exactly `شرح مرآة العقول`, sized as apparatus (a step
quieter than the matn, honouring the Arabic text-size control via `.reader-sharh`), and
states its own evidence basis. Only rows with `match_status='matched'` render publicly;
`needs_review`, `unmatched` and `malformed` rows remain internal evidence.

> **Mir'at is parked here (2026-07-29) at 13,561 / 15,336 = 88.4%, ≈97.5% of what the
> source actually contains.** See "Coverage was a parser bug" below for the full account.
> Remaining: 353 duplicate_candidate, 194 section_number_only, 124 text_only, 58 unmatched,
> 10 malformed. Next effort goes to **Sharh al-Mazandarani** instead, because the residual
> Mir'at gap is mostly reports al-Majlisi never commented on — a second sharh reaches them,
> more parser work does not.

Historical v3 index (superseded): 12,302 commentary blocks; 5,240 copied report anchors; 548 verified
public links; 5,235 review-only candidates; 6,509 unlinked; 10 malformed. Focused
`tests/test_mirat_al_uqul.py`: 6 passed (parser, API visibility, duplicate protection,
heading recovery and number-shift realignment). This is **not production-deployed**:
the code is uncommitted/unpushed and the production DB has not been shipped.

For the local reader only, the 12,302 indexed rows were copied from the main research DB
into `eshia-research/eshia_research.local-server.db` after confirming stable book/hadith
IDs. FastAPI is running on `127.0.0.1:8000` against that clone; use the stable Next server
at `http://127.0.0.1:3001` (`:3000` is a frozen dev server). Confirmed examples:
`/hadith/alkafi-6`, `/hadith/alkafi-17`, `/hadith/alkafi-24`, `/hadith/alkafi-28`.

**CORS, not missing data (2026-07-28).** The reader showed `تعذر تحميل الشرح.` for every
hadith while the API returned the passage correctly. Cause: `api_allowed_origins` listed
only port **3000**, but the stable reader is served on **3001**, so the browser dropped the
client-side response. Any panel that fetches from the browser (commentary *and* the
clickable narrator chain) breaks the same way on a non-allowlisted port — server-rendered
text keeps working, which is what makes it look like a data bug. The default in
`config.py` / `.env.example` now allows 3000 **and** 3001. Production is unaffected: it
sets `API_ALLOWED_ORIGINS` explicitly to the HTTPS origin in its systemd unit.

The reader disclosure was also rescaled: it was `text-lg`/`sm:text-xl` inside a 2 px gold
border with a tinted panel, which read nearly as loud as the matn (`text-2xl`). It is now
`text-base`/`sm:text-lg` in a 1 px bordered panel matching the translation disclosure —
commentary is apparatus and must stay a step quieter than the hadith. The label is still
exactly `شرح مرآة العقول`, the printed lead-in (`الحديث السادس`) is picked out in gold,
and there is now an explicit empty state instead of a silently blank panel.

**Coverage was a parser bug, not a threshold problem (2026-07-29, matcher `v4`).**
The 548-link plateau was never about strictness. Four defects in the *extractor* were
starving the matcher of usable evidence; all four are fixed and covered by tests:

1. **Reports were keyed by chapter title alone.** Titles are not unique across 26 volumes —
   «باب نادر» recurs dozens of times — so every recurrence concatenated into one blob.
   One "report" reached **67,601 chars and was shared by 284 passages**. Reports are now
   keyed by *which run* of a title they belong to (`report_key(title, occurrence, number)`).
2. **Most chapter headings were never detected.** eShia typesets a title across several
   centred elements — `<h2>باب</h2>` then `<h2>الجبر والقدر…</h2>` — and neither fragment
   is a chapter title on its own. Volume 2 detected 26 of 89 headings. A *run* of
   consecutive heading elements is now joined into one title before testing.
3. **Later volumes bracket each title line** — `(باب)` `(فضل البنات)`. Volume 21 accepted
   26 of 296. Each fragment is now unwrapped before joining.
4. **A repeated report number inside one run glued two reports together.** That now opens
   a new chapter run (an unmarked chapter change) instead of concatenating.

**The scorer was also measuring typesetting, not identity.** Mir'at spells out honorifics
(«عليه‌السلام») where al-Kafi prints «ع», attaches the conjunction («وعدوه» vs «وَ عَدُوُّهُ»),
and carries the printed report number. Correct matches were scoring 0.61–0.89 purely from
these artefacts. `_comparable_tokens` now strips all three **from both sides**, and a quote
whose opening reproduces the hadith's opening verbatim with ≥97% word coverage counts as
identification however early al-Majlisi stopped copying (`_incipit_aligned`).
**Public thresholds were not relaxed** — 0.94 / 0.985 and the runner-up gap are unchanged.

**Measured result of the first v4 run:** matched **548 → 4,181** (27.3% of al-Kafi's 15,336),
unmatched 6,509 → 1,155, distinct reports 5,240 → 10,269, extracted 12,302 (unchanged —
parser stability). Precision audit over **all 4,181** published links: 96.9% reproduce the
hadith's opening word-for-word with ≥90% coverage, 1.7% incipit-verbatim at lower coverage,
0.6% coverage-only, **0.8% (35 rows) worth human eyes**. Fixes 3 and 4 landed after that run.

**Re-runs are expensive** (~45 min; page parsing dominates). `_hadith_token_cache` removed
the quadratic re-tokenisation — clear it at the start of each run. The indexer commits once
at the end, so a killed run rolls back cleanly (verified: `quick_check=ok` after one).

### The commentary system (2026-07-29)

Built to take one commentary to full coverage and to accept the next one as a
**descriptor plus a crawl, not a second pipeline**.

- **`commentary/sources.py`** — `CommentarySource` descriptors. `MIRAT_AL_UQUL` is live;
  `SHARH_AL_MAZANDARANI` is filled in except for its eShia book id (not yet crawled) and
  carries `covers_whole_target=False`, so a commentary on the Usul alone is never scored
  as having failed on volumes it never addressed.
- **`commentary/alignment.py`** — generic, source-agnostic chapter-sequence alignment.
  Knows nothing about Mir'at, al-Kafi or eShia markup; it aligns two ordered sequences of
  numbered chapter runs given trusted anchor pairs.
- **`commentary/mirat_al_uqul.py`** — the Mir'at extractor plus the two-pass indexer:
  text matching first, then alignment over what text could not reach.

**Why alignment exists.** Al-Majlisi frequently writes «الحديث الرابع» and comments
*without reprinting the report*. Those passages contain no quotable text, so no scoring
will ever place them. What they carry is position, and both works walk the same chapters
in the same order, numbering from one inside each.

**The rule it rests on is measured, not assumed.** Inside an aligned chapter, passage *k*
explains hadith *k*. That was validated against the 7,779 links placed by text alone —
position never consulted — and it holds for **7,705 of 7,779 (99.05%)**.

**The 74 exceptions are the reason it is not naive.** Whole chapters are offset:
al-Kafi's «باب البداء» runs one behind the sharh throughout, so a zero-offset assumption
would land every positional placement on the neighbouring report. Each chapter's
`ordinal_delta` is therefore *learned from its own text-verified anchors*; a chapter whose
anchors disagree (<80% agreement) is left unfilled rather than guessed.

Other guards: anchors must form a monotonic sequence (chapter order is shared, so a
backwards anchor is a mis-anchor, dropped by weighted LIS); interpolated chapters need
title agreement ≥0.6; a hadith is never double-claimed; and where the report *was*
reprinted, an outright text contradiction (<0.35) outranks position and forces review.

**Positional links are labelled, never disguised.** `match_method='chapter_sequence_aligned'`
surfaces as `evidence: "position"` on the API, and the reader states plainly that the
commentator did not reprint the text and the link rests on its place in the chapter.

**The footnote area lags the main text by up to a page** — eShia prints al-Kafi at the head
of the page and the sharh at its foot, so the commentary below a new chapter heading is
still finishing the *previous* chapter. A run therefore reads «التاسع، الأول، الثاني …».
Left alone, that trailing passage is filed under the new chapter, takes the new chapter's
report for its ordinal, and beats the real passage to the claim on iteration order — so
**729 hadiths were showing the previous chapter's sharh** while the correct passage was
discarded as a duplicate. This was a precision bug found only by chasing the coverage
deficit; `_reassign_carryover_passages` hands those passages back to the chapter that
ended. A run whose numbering simply starts late is *not* treated as carry-over (tested).

**Coverage progression** (al-Kafi = 15,336 hadiths): 548 → 4,181 (report keying + heading
runs) → 7,779 (bracketed headings, repeat-number split) → 10,649 (alignment layer) →
12,499 (mid-span header detection) → **13,561 of which 3,532 positional** (carry-over fix).

**Final measured state:** 13,561 / 15,336 = **88.4%** of al-Kafi; 13,561 / 14,300 = 94.8% of
extracted passages placed. Remaining unplaced: 353 duplicate_candidate, 194
section_number_only, 124 text_only, 58 unmatched, 10 malformed. Ordinal rule re-validated
on 10,029 text-verified links: **99.14%** agreement.

**Do not chase 100% — the source does not contain it.** A full scan of all 10,914 pages
split the 2,715 unexplained reports by cause: **1,423 (52.4%) are never mentioned in the
sharh at all** — al-Majlisi passed over them, so no parser change can recover them — and
1,292 were extraction headroom (mostly the carry-over case, now fixed). The honest ceiling
for this source is ≈13,913 (**90.7%**), and 13,561 is **97.5% of what Mir'at actually
contains**. Closing the rest needs a *second* commentary, which is what the source system
is for.

**Extraction, not matching, was the ceiling.** Reports extract at 15,338 — against 15,336
hadiths, effectively exact — but passages stalled at 12,302. Cause: `الحديث ...` headers were
only recognised at a span start or after `.!؟`, and eShia runs the chapter title straight
into the header («…والسبيل فيهم مقيم الحديث الأول : ضعيف»), so those passages were swallowed
as continuations. Headers are now also recognised mid-span when followed by a readable
ordinal **and** a colon — the printed header form — which does not capture al-Majlisi
referring back to «الحديث الأول» in his own prose (both cases tested). Passages: 12,302 → 14,300.

**Mir'at residual work.** Deferred, in priority order if it is picked up again:
eyeball a sample of positional links; check whether the 353 remaining `duplicate_candidate`
rows are further carry-over at a page boundary I did not model. The code and database state
described by the later production refresh are already live. A full re-index is ~45 min and dominated by
page parsing, so **batch parser changes before running**. **Do not lower the text
thresholds** — every gain came from making the evidence comparable or adding independent
evidence, never from lowering the bar.

**Local reader:** after an index run the rows must be copied into
`eshia_research.local-server.db` (the served clone) — the research DB is not served. Copy
only after checking that hadith/book ids still denote the same rows in both files.

---

### Sharh al-Mazandarani (current focus, 2026-07-29)

**Identified: eShia book `13033`, 12 volumes, local `books.id=1241`.** Confirmed from its
own title page, not guessed:

> «شرح الكافي الجامع **للمولى محمد صالح المازندراني** المتوفى 1081 ه‌
>  مع تعاليق الميرزا أبو الحسن الشعراني»

Do not confuse it with the neighbours in the catalogue: `12823` is Mulla Sadra's
*Sharh Usul al-Kafi*, `27312` al-Shafi, `27289` al-Kashf al-Wafi. All are commentaries on
the Usul; only `13033` is al-Mazandarani's.

**Two facts from that title page that shape the work:**

1. It covers the **Usul (and Rawda), not the whole Kafi** — hence `covers_whole_target=False`
   on the descriptor. Coverage must be reported against the covered part, or the number
   will look like failure on volumes the work never addressed.
2. The edition **interleaves al-Sha'rani's glosses** («تعاليق») with al-Mazandarani's
   commentary. Extraction must keep the two apart: attributing a Sha'rani gloss to
   al-Mazandarani is a **false attribution**, not a formatting slip. Establish how the
   markup distinguishes them *before* indexing anything.

**State:** catalogued with 2 probe pages only; the 12 volumes are **not yet crawled**.
`crawl-commentary <source-key>` is generic over the descriptor (volume range, raw-HTML
guard, checkpointed and resumable), so no bespoke crawler is needed:

```powershell
python -m eshia_research.cli crawl-commentary sharh-al-mazandarani --start-volume 1 --end-volume 1
```

**Sequence:** crawl one volume → inspect its markup for the Mazandarani/Sha'rani
distinction and the copied-report layer → only then write the extraction profile → crawl
the rest → index. The Mir'at lesson is that **extraction defects, not thresholds, cost the
coverage**, and every one of them was visible in a single volume's HTML.

#### Format (reverse-engineered from volume 2, 362 pages)

**Nothing about the Mir'at extractor applies here — do not try to reuse it.** eShia 13033
has *no* `<p>` or `span.FootNote` structure at all: the content cell holds bare text nodes
separated by `<br>`. This is *sharh mazji*, interwoven commentary, and it has three layers
in one text stream:

```
باب صفة العلم                       ← running page header (repeats the title)
باب صفة العلم وفضله وفضل العلماء    ← the real chapter title
* الأصل: 1 - محمد بن الحسن … قال …  ← al-Kafi base text, numbered within the باب
  الشرح: … (وجاهل مدع للعلم) من المفتريات …   ← al-Mazandarani, quoting lemmata in ()
  … كما في (1) …        1 - كأنه أراد بالعلماء …  ← numbered gloss = al-Sha'rani
```

The decisive find is the literal marker **`الأصل:`** — the base text *is* separated after
all, and each occurrence is followed by `N -` where **N is the hadith's number within its
باب**. That is the same ordinal al-Kafi's `printed_number` carries, so **the existing
`alignment.py` applies unchanged** (chapter runs, learned `ordinal_delta`, monotonic
anchors). Only the extractor is new.

Volume-2 measurements: 2,550 parenthesised lemmata (median 16 chars — lemma-by-lemma, so a
lemma alone is far too short to match a hadith); 73 isnad-shaped lemmata; 23 chapter-heading
lines; **0** lines beginning with a bare number (so Mir'at's `_NUMBERED_REPORT_RE` finds
nothing here).

**The Sha'rani hazard is real, confirmed, and has NO markup delimiter.** Glosses are not
labelled «الشعراني» in the body — that word appears twice in 120 pages. They are numbered
footnotes: `(1)` inside the commentary, resolved by `1 - …` appended at the foot of the page.
Verified on v2 p26: the body breaks off mid-sentence («… كان نورا على نور كما في») and the
gloss follows immediately — **no `<br>`, no `<hr>`, no element boundary**; splitting on `<br>`
returns body+gloss as one 2,068-char blob, and the only `hr` tags on the page are outside the
content cell. So unlike Mir'at's `span.FootNote`, there is **nothing in the markup to trust**.

The only available signal is the convention: a `N -` run at the end of a page whose numbers
match the `(N)` references appearing earlier in that page. That is a heuristic over prose,
not a structural guarantee, so the posture must be:

* detect the gloss run by resolving `(N)` references to `N -` markers **in ascending order,
  searching only after the last reference** (searching from the start finds digit-dash pairs
  inside the body);
* store the gloss text **separately**, never concatenated into `commentary_raw`;
* when references exist but do not resolve in order, treat the unit as **uncertain and
  withhold it from publication** rather than risk printing al-Sha'rani under
  al-Mazandarani's name. A false attribution of religious scholarship is worse than a gap.

**Crawl:** `STORE_RAW_HTML_R2=true` in `.env` (deliberate, for the big library crawl) sends
HTML to R2 instead of the `html_raw` column, and the commentary parser needs the column.
Override per run — do not edit `.env`:
`$env:STORE_RAW_HTML='true'; $env:STORE_RAW_HTML_R2='false'`.

#### Built so far

**Crawl DONE: all 12 volumes, 4,831 pages** (~16 min; vols 336/361/303/297/357/438/425/416/
437/370/489/590). `crawl-commentary sharh-al-mazandarani` is checkpointed and re-runnable.

**`commentary/mazandarani.py`** reads the edition into `(report, commentary, gloss)` units,
with `tests/test_mazandarani.py` (10 tests). Measured on the real volume 2: **178 units, 168
publishable, 22 chapter runs** (matching its ~23 printed headings), commentary median 1,983
chars, report median 247, and **156 KB of al-Sha'rani gloss separated out** rather than
attributed to al-Mazandarani. Ordinals come out as clean per-run sequences (1,2,3…), which
is exactly what `alignment.py` consumes.

**The chapter-detection trap, already paid for once:** «باب» and «كتاب» are ordinary words
in al-Mazandarani's prose («كتاب والسنة، إذ بهما يتوصل …»). Scanning the text for them
invented chapters out of sentences and fragmented volume 2 into **111** runs. A heading is
therefore trusted **only at the head of a page**, which is where this edition prints it —
that alone took 111 → 22. `opening_chapter_title` also drops the truncated running header in
favour of the full title and caps a title at 200 chars.

Known rough edges in the extractor, all tolerable for alignment (which leans on anchors plus
title similarity, not exact titles): one run title bleeds into commentary where a page opens
with a heading and no `الأصل:` marker; occasional merged runs where a heading was missed
(ordinals read `1..6,1..5`); a few units with no readable ordinal.

#### Indexed (first run, 2026-07-30)

`index-sharh-al-mazandarani`: pages 4,831 · units 3,059 · publishable 2,529 ·
**matched 1,999** (1,096 of them by chapter position) · needs_review 996 · unmatched 64 ·
**withheld for attribution 63**. Coverage of the part it addresses: **1,999/4,384 = 45.6%**.

Scope is enforced in code: `MAZANDARANI_TARGET_VOLUMES = (1, 2, 8)` — al-Kafi's Usul is
volumes 1–2 (3,787 hadiths) and the Rawda is volume 8 (597), measured, not assumed. Reporting
against all 15,336 would read as failure on five volumes the work never addresses.

**The shared matching layer now lives in `commentary/matching.py`** (`comparable_tokens`,
`score_report_text`, `best_text_candidate`, the hadith token cache). Both sources import it;
`mirat_al_uqul` keeps private aliases so its call sites and tests are untouched. Thresholds
stay with each caller, which is where they have to be justified.

### Combined coverage — the multi-source thesis, confirmed

| | hadiths | of |
|---|---|---|
| Mir'at al-'Uqul alone | 13,561 | 88.4% of 15,336 |
| **at least one sharh** | **13,998** | **91.3% of 15,336** |
| both sharhs on the same hadith | 1,562 | — |
| Mazandarani adds where Mir'at had none | 437 | — |
| **Usul + Rawda (where both works overlap)** | **4,285 / 4,384** | **97.7%** |

That 97.7% is the point: where two commentaries cover the same ground, coverage is close to
complete. The residual gap is concentrated in the **Furu' (volumes 3–7, 10,952 hadiths)**,
which only Mir'at addresses — so the way to lift the corpus number further is a *third*
commentary on the Furu', not more parser work on the two we have.

#### Multi-source reader — DONE

`_commentary_summary` now reads labels from `COMMENTARY_SOURCES`, so adding a commentary is
a descriptor entry rather than another branch. `CommentaryDisclosure` (renamed from
`MiratAlUqulDisclosure`) renders **every** commentary the API returns, in the order it
returns them, and the label comes from `disclosure_label_ar` on the descriptor —
«شرح مرآة العقول» and «شرح أصول الكافي» — because a full printed title is too long for a
collapsed row. Verified end-to-end on `alkafi-2`, which carries both.

**Watch this when syncing:** the local-server copy script was per-source-key and silently
left Mazandarani out of the reader. Copy **all** of `hadith_commentaries`, not one key.

#### Ordinal fill

Volumes 7, 10 and 12 print «الأصل: - علي بن إبراهيم …» — the dash but **no number** — for
~263 reports. `fill_missing_ordinals` interpolates a gap only when the numbered neighbours
bracket it exactly (between 4 and 6 the missing one is 5); consecutive gaps are left
unnumbered rather than guessed. Honest result: **+12 links (1,999 → 2,011)**, because most
gaps are consecutive and therefore unresolvable this way. Low yield, correctly refused.

#### All 12 volumes now extract — three marker bugs, not three missing volumes

An earlier note here claimed volumes 8 and 9 were unusable. **That was wrong**, and the
error was mine in both cases: the edition varies its punctuation between volumes and the
markers were written too strictly.

| vol | pages | units before | units now |
|---|---|---|---|
| **8** | 417 | **0** | **437** |
| **9** | 438 | **4** | **595** |
| 1–7, 10–12 | 3,976 | 3,055 | 3,283 |
| **total** | 4,831 | 3,059 | **4,315** |

1. **Volume 9 opens a report with a bare number, not «الأصل»** — «… 30 - محمد بن يحيى، عن
   أحمد … * الشرح: قوله …». It marks `الشرح` 608 times and `الأصل` 4 times, which is why
   keying on `الأصل` found 4 units in 438 pages. `unit_starts` is now a three-marker state
   machine: a unit opens at `الأصل`, **or** at a numbered report encountered while already
   inside a commentary. The commentary-state requirement matters — a numbered run inside a
   *report* belongs to that report — and an isnad hint («عن»/«قال» within 90 chars) guards it.
2. **Volume 8 omits the colon entirely** — «* الأصل 1 - علي بن إبراهيم …», «* الشرح قوله …».
   The markers now accept asterisk **or** colon. Not both optional: «الأصل» and «الشرح» are
   ordinary words in his prose («قدم الايمان لأنه الأصل والأهم»), and a bare occurrence must
   never open a unit. Both cases are tested.
   *The earlier claim that volume 8 was OCR-corrupted junk was overstated* — it does carry
   some OCR noise, but it is fully structured and now yields 437 units, 361 publishable.
3. **Chapter titles swallowed commentary.** Where a chapter opens with no `الأصل` on the same
   page, the sharh runs straight on from the heading — «كتاب فرض العلم (ووجوب طلبه) العطف
   للتفسير …». The title now ends at the first parenthesised lemma (cap 120 chars). This is
   worth more than it looks: a title carrying commentary destroys the title agreement the
   alignment layer needs, so fixing it moved **+160 links and +160 positional placements**.

Also: volumes 7/10/12 print «الأصل: - …» with the dash but no number for ~263 reports.
`fill_missing_ordinals` interpolates only where numbered neighbours bracket the gap exactly;
consecutive gaps are left unnumbered rather than guessed. Honest yield: +12 links.

#### Mazandarani progression

| step | matched | of 4,384 |
|---|---|---|
| first index | 1,999 | 45.6% |
| ordinal fill | 2,011 | 45.9% |
| volume 9 state machine | 2,327 | 53.1% |
| volume 8 colon-optional markers | 2,437 | 55.6% |
| chapter-title trimming | **2,597** | **59.2%** |

**Corpus-wide: 14,006 / 15,336 = 91.3%** with at least one sharh; **Usul+Rawda 4,293 / 4,384
= 97.9%**; **2,152** hadiths now carry both commentaries (was 1,562).

#### He comments on groups — do not read those units as missing coverage

A report with no sharh after it is **not** a parser failure. Verified on the raw page
(v7 p133–134), al-Mazandarani prints several reports in a row and then explains once:

```
* الأصل: - محمد بن يحيى …    (report, no sharh)
* الأصل: - محمد بن يحيى …    (report, no sharh)
* الأصل: - محمد، عن أحمد …   (report, no sharh)
* الأصل: - الحسين بن محمد …  (report)
* الشرح: قوله (فمن عرفه كان مؤمنا) …   ← one commentary, after four reports
```

**428 units are reports he passed over** (0 of a 335-unit sample contained «الشرح», and each
ends cleanly at its matn). They are recorded as `no_commentary_in_source`, deliberately
distinct from `withheld_attribution`, because the two mean opposite things: an attribution we
could not establish is a defect to chase; a report the commentator ignored will never yield a
link. Note these stretches also drop the report numbering («* الأصل: - » with no digit), which
is why volume 7 shows so many unreadable ordinals — also not a defect.

**So report two rates, not one:**

* **66.8% (2,597 / 3,887)** — units *carrying commentary* that were placed. This is the
  number that measures the pipeline.
* **59.2% (2,597 / 4,384)** — hadiths of the Usul+Rawda reached. This is bounded by what he
  chose to comment on and can never reach 100%.

#### Source runs must split on an ordinal restart, like the target side

Chapter alignment itself is healthy — **341 of 349 source chapters paired (98%)**, 263
anchored and 78 interpolated — so unpaired chapters were never the problem. The blocker was
that `build_source_runs` grouped by heading **only**, while `build_target_runs` had always
split on "heading changes **or** numbering restarts". Where the edition failed to mark a
heading, two chapters merged into one run reading `1..6,1..5`, and `setdefault` silently
dropped every unit whose ordinal was already taken — **664 units fell out of the runs
entirely**, leaving them with no position at all. Position is the only thing that can place
a report al-Kafi prints more than once, so those were unplaceable by construction.

Making the two sides symmetric was worth **+189 links and +189 positional placements**
(2,597 → 2,786). If a third commentary is added, give its `build_source_runs` the same rule.

#### Mazandarani progression (final for this session)

| step | matched | of units carrying commentary |
|---|---|---|
| first index | 1,999 | — |
| ordinal fill | 2,011 | — |
| volume 9 state machine | 2,327 | — |
| volume 8 colon-optional markers | 2,437 | — |
| chapter-title trimming | 2,597 | 66.8% |
| **source-run splitting** | **2,786** | **71.7%** |

**Corpus-wide: 14,004 / 15,336 = 91.3%** with at least one sharh · **Usul+Rawda 4,291 / 4,384
= 97.9%** · **2,343** hadiths carry both commentaries (was 1,562 at the start of the session).

**Next, in priority order:**

#### Two decisive fixes (2026-07-30) — superseding the numbers above

**1. The tokenizer was deleting narrator names, in *both* commentaries.**
`normalise_arabic_persian` maps Arabic yeh (ي U+064A) → Persian yeh (ی U+06CC) and kaf
(ك U+0643) → Persian kaf (ک U+06A9), but `ARABIC_WORD_RE` was `[ء-ي]`, which **ends at
U+064A**. Every normalised word was cut at its first yeh or kaf — «التوحيد» tokenised as
«التوح», and **«يحيى» and «عيسى» produced no token at all**, two of the commonest names in
an al-Kafi isnad, silently removed from every comparison. It matched anyway because the
damage was symmetric, but on badly degraded signal. Range widened to `[ء-يٮ-ۓٰ]`.
Mir'at 13,561 → **13,590**. (The diacritics theory in the old note above was **wrong** —
diacritics were always stripped correctly. This was the real cause.)

**2. Ordinal corroboration — the biggest single win.** The 0.985 text bar exists to separate
near-ties. Where a **second independent witness** agrees — the identified hadith carries the
same number inside its chapter as the unit does — that ambiguity is absent, so ≥0.90 suffices.
Same two-evidence rule Mir'at already uses for `section_number_and_text`; **not** a relaxed
threshold. New method `text_and_ordinal`. Mazandarani 2,875 → **3,225**, and positional
placements fell 1,454 → 523 as direct text evidence replaced inference.

Also: `publishable` no longer requires a printed number — an ordinal places a unit *by
position*, it is not needed to identify one *by text*. That gate had excluded 263 units that
carried both a commentary and a usable report.

**Volume 1 is NOT under-extracted** (checked): 44 markers for كتاب العقل والجهل's ~34 hadiths
is correct; pages 150/250 are continuous commentary — he simply writes at length.

| | | |
|---|---|---|
| Mazandarani placed | 3,225 / 3,887 units carrying commentary | **83.0%** |
| Usul+Rawda he reaches | 3,225 / 4,384 | 73.6% |
| **both sharhs** | **2,784 / 4,384** | **63.5%** (was 53.6%) |
| at least one sharh | 4,308 / 4,384 | 98.3% |
| corpus-wide | 14,031 / 15,336 | 91.5% |

**Next, in priority order:**

1. **662 units carrying commentary remain unplaced** — the live headroom. The ceiling for
   "both" is ~88.7%, so ~25 points are still available.
2. **Audit `text_and_ordinal` and the 523 positional links by eye.** The corroboration rule
   is new and has never been checked against the printed page. Do this before shipping.
3. Volume 9's isnad-onset splitter (438 pages). Volume 8 needs re-sourcing, not a parser.
4. At this dated checkpoint nothing was committed or deployed; the later 2026-08-24 refresh
   superseded that deployment status.

**Reader-layer revision (implemented 2026-08-09, deployed 2026-08-24):** English, commentary and footnotes read as three explicit, progressively disclosed layers. Commentaries use one disclosure with a source selector rather than one near-identical panel per sharh; footnotes have a stronger dotted rule and larger reading size. The printed-page route links to the verified Thaqalayn kitab/chapter context attached to the hadiths actually on that page (possibly more than one), rather than guessing from page numbers. `_attach_reader_extras` attaches that structure to all reader-list responses; regression coverage is in `tests/test_api_books.py`.

**Graph (shipped):** whole confident Al-Kafi network (~2,000 narrators / 5,370 edges,
Barnes–Hut), all 15,593 narrators searchable via the directory, "show uncertain" tier,
and path-finding (`/transmission-graph/paths`). Deferred: reliability dossier, layperson
onboarding mode.

---

## 10. Useful commands

```powershell
# from eshia-research/, venv active; PYTHONIOENCODING=utf-8 for Arabic output
python -m eshia_research.cli --help

# rijal pipeline (ORDER MATTERS); FB = all four --source-book-id 11005 11021 10083 11002
... build-person-layer
... materialize-same-person-links
... resolve-persons
... refine-name-context
... build-tabaqat FB
... refine-tabaqat FB
... refine-compiler-priors    --source-book-id 11005
... refine-imam-priors FB                              # kunya priors (أبو عبد الله → al-Sadiq)
... refine-collective-context --source-book-id 11005   # round 1 ONLY
... refine-collective-context --source-book-id 11021
... refine-collective-context --source-book-id 10083 --source-book-id 11002  # idempotent
... import-namazi            # pages of 12156 must be crawled first
... import-sunni-rijal       # pages of the six dictionaries must be crawled first
... build-chain-register     # after both imports; replaces chain_names; ~3 min

# stage 2 & full-shelf collection split / topic census
... extract-stage2           # re-splits & chain-extracts the 45 primary audited books
... split-collections        # splits the 57 unchained/collection books + rebuilds staged_reports_fts
... topic-census -q "البداء" -c "باب البداء"   # full-shelf 107-book grouped census (read-only)
... benchmark-recall         # 5-chapter blind vs hybrid recall benchmark (read-only)

# audits / measurement (read-only)
... eval-resolution   --source-book-id 11005
... audit-generations --source-book-id 11005
... audit-hadith-splits --source-book-id 11005 --include-chain-index

# tests
pytest -q        # 743 passing
```
Frontend: `npm run lint && npm run build` in `web/`.
Local dev: API `127.0.0.1:8000`, web `127.0.0.1:3000` (backend takes ~60–90 s to boot —
it loads the 2.5 GB DB).
