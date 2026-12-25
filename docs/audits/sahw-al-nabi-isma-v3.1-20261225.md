# Forensic Audit (v3.1 — Judge Mode): *Sahw al-Nabī* (Prophetic Forgetfulness in Prayer) & the Evolution of Twelver *ʿIṣma*

- **Date:** 2026-12-25
- **Engine:** `usul16-audit-engine` v3.1 (`eshia_research.db`, strictly read-only `mode=ro` + `PRAGMA query_only = ON`)
- **Protocol:** [AUDIT_PROTOCOL.md](file:///C:/Users/taifh/Downloads/Shia%20Hadith%20Project/docs/audits/AUDIT_PROTOCOL.md) (**v3.1 — Judge Mode**: deterministic `compute_witness_ledger` accounting, neutral judicial register, strict witness & causal hygiene, mandatory Logical Reduction, 4-way conflict taxonomy, 4-level evidential separation, corpus-scoped negative statements)
- **Supersedes / Revises:** [sahw-al-nabi-isma-v3-20261225.md](file:///C:/Users/taifh/Downloads/Shia%20Hadith%20Project/docs/audits/sahw-al-nabi-isma-v3-20261225.md) (resolves the v3.0 hand-count discrepancy [11 vs. 14 witnesses], corrects `istibsar-*` DB ID vs. printed numbering, separates Abū Bakr al-Ḥaḍramī's laughter from al-Ḥārith b. al-Mughīra's narration, surfaces Samāʿa b. Mihrān's dual role deterministically, downgrades Najāshī `14028` 1:74 #178 to an inconclusive co-occurrence, corrects the historical origin thesis, and integrates verbatim primary proofs from newly ingested `15202` *ʿAdam Sahw al-Nabī* and `10431` *Tanzīh al-Anbiyāʾ*).
- **Question:** *What does the surviving Imāmī primary hadith corpus record regarding prophetic forgetfulness in prayer (`sahw al-nabī`), what are the deterministic witness counts and chain-survival profiles of both sides across the full 45-book chained shelf, how did early Imāmī theological factions (Qum vs. Baghdad and later `kalām`) argue the dispute, and what irreducible axioms divide the competing models?*

---

## Executive Summary

1. **Deterministic witness ledger (`compute_witness_ledger`, zero hand-counting):** Across the **45 chained primary books** (Four Books + 41 Stage 2 works, excluding quarantined `71860` *Biḥār* and `12013` *ʿAyyāshī*), verbatim verification of the full-corpus sweeps identifies **14 Four Books pro-*sahw* / *Dhū al-Shimālayn* witnesses** (`11005` *al-Kāfī*: **3**; `11021` *al-Faqīh*: **1**; `10083` *Tahdhīb*: **7**; `11002` *al-Istibṣār*: **3**) spanning **7 distinct immediate companion endpoints** (`mode="most_probable"`; `8` in `conservative` before merging the orthographic variant `الحرث بن المغيرة النصري` / `الحارث ابن المغيرة النضري`). Crucially, `compute_witness_ledger` exposes **1 dual-role lower link (`person:5521`, Samāʿa b. Mihrān)**: Samāʿa serves both as immediate endpoint in 3 witnesses (`alkafi-5164`, `tahdhib-2974`, `istibsar-1404`) and as intermediary for Abū Baṣīr in `tahdhib-2971` — leaving **6** immediate endpoints disjoint from Samāʿa at the companion tier. By contrast, the anti-*sahw* side has **1 Four Books witness** (`tahdhib-2990`, `10083` 2:350–351 #1454, **1** endpoint: `surface:زرارة`), which asks whether the Prophet performed *sajdatā al-sahw* and replies *«لا ولا يسجدهما فقيه»* ("No — nor does a jurist perform them").
2. **Chain survival vs. theological admissibility:** Under strict individual *tawthīq*, the pro-*sahw* corpus includes multiple unbroken *ṣaḥīḥ* and *muwaththaq* chains (`alkafi-5169` *ṣaḥīḥ* direct; `tahdhib-2261` / `istibsar-1409` *ṣaḥīḥ* via Mashyakha; `tahdhib-2970` *ṣaḥīḥ* via Mashyakha; `alkafi-5164` *muwaththaq* direct; plus `faqih-1031` *thiqa* with Mashyakha and `الرباطي` father/son caveat). The sole anti-*sahw* chain (`tahdhib-2990`) is *muwaththaq* via back-reference + Mashyakha (with Faṭḥī ʿAbd Allāh b. Bukayr and `أحمد بن محمد` homonym) and frames the negation legally alongside a non-infallible jurist (`فقيه`) rather than stating a metaphysical doctrine of *ʿiṣma*.
3. **Corrected historical trajectory (division already present in the early 4th century AH):** The denial of *sahw al-nabī* did **not** originate in 5th-century Baghdad. Early 4th-century Imāmīs were already divided: al-Ṣadūq (`11021` 1:359) explicitly quotes contemporary opponents advancing the *tablīgh* inference (*«لو جاز أن يسهو (ع) في الصلاة لجاز أن يسهو في التبليغ»*), while Qum's leading hadith authorities — Muḥammad b. al-Ḥasan b. al-Walīd (d. 343 AH) and al-Ṣadūq (d. 381 AH) — affirmed divinely induced *ishāʾ* in prayer and characterised denial as the first step toward *ghulūw*. In the 5th century AH, the Baghdad rationalist school — al-Shaykh al-Mufīd (`15202` *ʿAdam Sahw al-Nabī*, `15141`, `15133`), al-Sharīf al-Murtaḍā (`10431` *Tanzīh al-Anbiyāʾ*, `15171`), and al-Shaykh al-Ṭūsī (`10083`, `11002`, `86469`) — systematised the epistemic and rational arguments against *sahw* (solitary-report *ẓann* vs. *yaqīn*, the `قدوة` / `عبادة مشتركة` *reductio*, the `النوم` vs. `السهو` distinction, and *tanfīr* as diminished psychological serenity `سكون النفس`) and established non-forgetfulness as the dominant Twelver position, though al-Ṭabrisī (`12023` 1:340) still records a continuing scholarly minority (`جماعة من المحققين`) permitting divinely purposed forgetfulness in the 6th century AH.

---

## 1. Deterministic Witness Ledger (`compute_witness_ledger`)

All witness counts, book breakdowns, endpoint totals, shared-link overlaps, and `matn_sha256_short` hashes below are copied verbatim from `compute_witness_ledger(witness_ids, mode)` executed read-only against `eshia_research.db` on 2026-12-25.

> **DB `public_id` vs. Printed Numbering Note (`11002` *al-Istibṣār*):** In `eshia_research.db`, `istibsar-1404` corresponds to printed `[1405]` (`11002` 1:369), `istibsar-1408` to printed `[1409]` (`11002` 1:370, Abū Bakr al-Ḥaḍramī), and `istibsar-1409` to printed `[1410]` (`11002` 1:370–371, al-Ḥārith b. al-Mughīra). Both identifiers are preserved below to eliminate ambiguity.

### 1.1 Exact JSON Summary — Pro-*Sahw* Ledger (`mode="most_probable"` & `mode="conservative"`)

```json
{
  "mode": "most_probable",
  "total_witnesses": 14,
  "four_books_count": 14,
  "stage2_count": 0,
  "not_found_uids": [],
  "per_book_counts": {
    "11005": {
      "book_title_ar": "الكافي- ط الاسلامية",
      "count": 3,
      "witness_uids": ["alkafi-5164", "alkafi-5166", "alkafi-5169"]
    },
    "11021": {
      "book_title_ar": "من لا يحضره الفقيه",
      "count": 1,
      "witness_uids": ["faqih-1031"]
    },
    "10083": {
      "book_title_ar": "تهذيب الأحكام",
      "count": 7,
      "witness_uids": [
        "tahdhib-2260", "tahdhib-2261", "tahdhib-2968",
        "tahdhib-2969", "tahdhib-2970", "tahdhib-2971", "tahdhib-2974"
      ]
    },
    "11002": {
      "book_title_ar": "الإستبصار",
      "count": 3,
      "witness_uids": ["istibsar-1404", "istibsar-1408", "istibsar-1409"]
    }
  },
  "distinct_endpoint_count": 7,
  "distinct_endpoints": [
    {"endpoint_key": "person:5078", "canonical_name_ar": "سعيد الأعرج", "resolution_status": "resolved", "witness_uids": ["alkafi-5169", "faqih-1031", "tahdhib-2969"], "witness_count": 3},
    {"endpoint_key": "person:5521", "canonical_name_ar": "سماعة بن مهران", "resolution_status": "resolved", "witness_uids": ["alkafi-5164", "tahdhib-2974", "istibsar-1404"], "witness_count": 3},
    {"endpoint_key": "person:15997", "canonical_name_ar": "الحارث بن المغیرة النصری", "resolution_status": "prior_inferred", "witness_uids": ["tahdhib-2261", "istibsar-1409"], "witness_count": 2},
    {"endpoint_key": "person:2871", "canonical_name_ar": "الحسن بن صدقة", "resolution_status": "resolved", "witness_uids": ["alkafi-5166", "tahdhib-2968"], "witness_count": 2},
    {"endpoint_key": "surface:ابی بکر الحضرمی", "canonical_name_ar": "ابی بکر الحضرمی", "resolution_status": "ambiguous", "witness_uids": ["tahdhib-2260", "istibsar-1408"], "witness_count": 2},
    {"endpoint_key": "person:2368", "canonical_name_ar": "جميل الرواسي", "resolution_status": "resolved", "witness_uids": ["tahdhib-2970"], "witness_count": 1},
    {"endpoint_key": "surface:ابی بصیر", "canonical_name_ar": "ابی بصیر", "resolution_status": "ambiguous", "witness_uids": ["tahdhib-2971"], "witness_count": 1}
  ],
  "shared_lower_link_count": 19,
  "dual_role_links": [
    {
      "link_key": "person:5521",
      "cluster_root_person_id": 5521,
      "canonical_name_ar": "سماعة بن مهران",
      "as_endpoint_uids": ["alkafi-5164", "tahdhib-2974", "istibsar-1404"],
      "as_intermediary_uids": ["tahdhib-2971"],
      "all_witness_uids": ["alkafi-5164", "tahdhib-2971", "tahdhib-2974", "istibsar-1404"],
      "total_witness_count": 4,
      "dual_role": true
    }
  ]
}
```

- **Conservative mode sensitivity (`mode="conservative"`):** `total_witnesses: 14`, `distinct_endpoint_count: 8` (splitting `surface:الحرث بن المغیرة النصری` [`tahdhib-2261`] and `surface:الحارث ابن المغیرة النضری` [`istibsar-1409`] before `ortho_canonical_match` merges them into `person:15997`), and `dual_role_links: []` (because bare `سماعة` in `tahdhib-2971` stays `ambiguous` until `route_prior:samaa_b_mihran` resolves it to `person:5521`).
- **Stored DB resolution caveat on `tahdhib-2970`:** `compute_witness_ledger` faithfully reports the DB's existing `mention_resolutions` entry `person:2368` (`جميل الرواسي`) for bare `جميل` in `tahdhib-2970`. In classical rijāl (`14036` *Muʿjam*), bare `جميل` transmitted by `ابن أبي عمير` is identified as either `جميل بن دراج` or `جميل بن صالح` (both *thiqa*). No DB override was mutated during this audit.
- **Correction (2026-12-25, after narrator re-identification):** `person:2368` (`جميل الرواسي`) was a resolver error. Re-running `compute_witness_ledger` on the same 14 witnesses in `most_probable` mode still returns `distinct_endpoint_count: 7`; `tahdhib-2970` now ends at `surface:جمیل` (`ambiguous`), `tahdhib-2260` / `istibsar-1408` at `person:13918` (`أبو بكر الحضرمي`, `resolved`), and the anti-*sahw* witness `tahdhib-2990` at `person:4642` (`زرارة بن أعين`, `resolved`). The JSON above is the original output.

### 1.2 Exact JSON Summary — Anti-*Sahw* Ledger (`mode="most_probable"`)

```json
{
  "mode": "most_probable",
  "total_witnesses": 1,
  "four_books_count": 1,
  "stage2_count": 0,
  "not_found_uids": [],
  "per_book_counts": {
    "10083": {
      "book_title_ar": "تهذيب الأحكام",
      "count": 1,
      "witness_uids": ["tahdhib-2990"]
    }
  },
  "distinct_endpoint_count": 1,
  "distinct_endpoints": [
    {"endpoint_key": "surface:زرارة", "canonical_name_ar": "زرارة", "resolution_status": "ambiguous", "witness_uids": ["tahdhib-2990"], "witness_count": 1}
  ],
  "witness_hashes": {
    "tahdhib-2990": {"vol": 2, "page": 350, "sha": "f673fea26b79", "priors": ["route_prior:context_ahmad_b_isa:احمد بن محمد"]}
  }
}
```

### 1.3 Full Per-Witness Ledger & Higher-Tier Shared Links

| Witness UID | Book (`eshia_id`) | Vol:Page | Printed # | `matn_sha256_short` | Endpoint (`most_probable`) | Applied Reversible Priors |
|---|---|---|---:|---|---|---|
| `alkafi-5164` | *al-Kāfī* (`11005`) | 3:355 | #1 | `cd3d89c75e9e` | `سماعة بن مهران` (`person:5521`) | `route_prior:ahmad_b_isa` |
| `alkafi-5166` | *al-Kāfī* (`11005`) | 3:356 | #3 | `d672b7ced590` | `الحسن بن صدقة` (`person:2871`) | — |
| `alkafi-5169` | *al-Kāfī* (`11005`) | 3:357 | #6 | `b515c13ad16b` | `سعيد الأعرج` (`person:5078`) | `route_prior:ahmad_b_isa` |
| `faqih-1031` | *al-Faqīh* (`11021`) | 1:358–359 | #1031 | `78dd76727bf7` | `سعيد الأعرج` (`person:5078`) | — |
| `tahdhib-2260` | *Tahdhīb* (`10083`) | 2:180 | — | `8058b9c30c4f` | `ابی بکر الحضرمی` (`surface`) | `context_ahmad_b_isa`, `ahmad_to_husayn_b_said` |
| `tahdhib-2261` | *Tahdhīb* (`10083`) | 2:180 | — | `91e3bd9311f2` | `الحارث بن المغيرة النصري` (`person:15997`) | `ortho_canonical_match` |
| `tahdhib-2968` | *Tahdhīb* (`10083`) | 2:345 | #1432 | `c3a9ee35dc39` | `الحسن بن صدقة` (`person:2871`) | — |
| `tahdhib-2969` | *Tahdhīb* (`10083`) | 2:345 | #1433 | `100bba86094f` | `سعيد الأعرج` (`person:5078`) | `route_prior:ahmad_b_isa` |
| `tahdhib-2970` | *Tahdhīb* (`10083`) | 2:345–346 | #1434 | `60616199a05d` | `جميل الرواسي` (`person:2368`; see caveat) | `route_prior:ibn_abi_umayr` |
| `tahdhib-2971` | *Tahdhīb* (`10083`) | 2:346 | #1435 | `5031edc124f5` | `ابی بصیر` (`surface`) | `route_prior:samaa_b_mihran` |
| `tahdhib-2974` | *Tahdhīb* (`10083`) | 2:346 | #1438 | `549af527a3a7` | `سماعة بن مهران` (`person:5521`) | — |
| `istibsar-1404` | *al-Istibṣār* (`11002`) | 1:369 | `[1405]` | `e1aec9b1e269` | `سماعة بن مهران` (`person:5521`) | — |
| `istibsar-1408` | *al-Istibṣār* (`11002`) | 1:370 | `[1409]` | `93ddc57d1074` | `ابی بکر الحضرمی` (`surface`) | `context_ahmad_b_isa`, `ahmad_to_husayn_b_said` |
| `istibsar-1409` | *al-Istibṣār* (`11002`) | 1:370–371 | `[1410]` | `9c5085fab3b3` | `الحارث بن المغيرة النصري` (`person:15997`) | `ortho_canonical_match` |
| **`tahdhib-2990`** | *Tahdhīb* (`10083`) | 2:350–351 | #1454 | `f673fea26b79` | `زرارة` (`surface`, **anti-*sahw***) | `context_ahmad_b_isa` |

- **Top shared higher/lower transmitters across the 14 pro-*sahw* witnesses (`shared_lower_link_count = 19`):**
  - `person:3406` (`الحسين بن سعيد الأهوازي`): **5 witnesses** (`tahdhib-2260`, `tahdhib-2970`, `tahdhib-2974`, `istibsar-1404`, `istibsar-1408`; plus implicit via `عنه` in `tahdhib-2971`).
  - `person:899` (`أحمد بن محمد بن عيسى`): **5 witnesses** (`alkafi-5164`, `alkafi-5169`, `tahdhib-2260`, `tahdhib-2969`, `istibsar-1408`).
  - `person:5521` (`سماعة بن مهران`): **4 witnesses (`dual_role = true`)** — endpoint in `alkafi-5164`, `tahdhib-2974`, `istibsar-1404`; intermediary in `tahdhib-2971`.
  - `person:5078` (`سعيد الأعرج`): **3 witnesses** (`alkafi-5169`, `faqih-1031`, `tahdhib-2969`).
  - `surface:سعد بن عبد الله`: **3 explicit surface hits** (`tahdhib-2260`, `istibsar-1408`, `istibsar-1409`; plus bare `سعد` in `tahdhib-2261`).
  - `surface:فضالة`: **3 witnesses** (`tahdhib-2260`, `tahdhib-2971`, `istibsar-1408`).

---

## 2. Pass 1 — Full-Corpus Hadith Sweep & Non-Circular Graph Audit

### 2.1 Symmetric Automated Census (Four Books + 41 Stage 2 Chained Works)

Two surgical full-corpus sweeps were run via `run_forensic_sweep` (`include_quarantined=False`), excluding `71860` (*Biḥār al-Anwār*) and `12013` (*Tafsīr al-ʿAyyāshī*) from chain counts while logging quarantined parallel counts separately.

| Metric | Sweep S1 — Pro-*sahw* / *Dhū al-Yadayn* / *Ishāʾ* (17 queries) | Sweep S2 — Anti-*sahw* / Non-Forgetfulness / *Ishāʾ* / *Ghulūw* (16 queries) |
|---|---:|---:|
| **Raw matched primary reports (Four Books / Stage 2)** | **61** (`29` FB / `32` S2) | **74** (`39` FB / `35` S2) |
| **Total parsed chains** | **87** | **107** |
| **Collapsed Tier 1 families / Tier 2 paraphrase clusters** | **55** / **51** (`1` high-coupling) | **70** / **61** |
| **Quarantined parallels excluded (`71860` Biḥār / `12013` ʿAyyāshī)** | `105` hadiths / `2` pages | `61` hadiths / `0` pages |
| **Chronological strata (raw reports: `<=300` / `301–350` / `351–400` / `401–460` / `>460`)** | `7 / 7 / 15 / 31 / 1` | `5 / 10 / 21 / 37 / 1` |
| **Chronological strata (unique families by earliest stratum)** | `7 / 7 / 15 / 25 / 1` | `5 / 10 / 18 / 36 / 1` |
| **Raw machine buckets (`unbroken / conditional / broken_rijal / broken_gap`) — `conservative`** | `0 / 61 / 6 / 20` (`19` single-cond near-misses) | `3 / 57 / 9 / 33` |
| **Raw machine buckets (`most_probable` unbroken)** | `0` | `3` |
| **Stratified VDP (`unbroken`, fam1 / fam2: `cons` / `mp` / `max`)** | `0/0` · `0/0` · `0/0` | `2/2` · `2/2` · `2/2` *(all 3 off-topic ordinary-worshipper fiqh)* |
| **Stratified VDP (`non_broken`, fam1 / fam2: `cons` / `mp` / `max`)** | `21/21` · `21/21` · `20/20` | `22/22` · `21/21` · `18/18` |
| **Stratified VDP (`all_resolved`, fam1 / fam2: `cons` / `mp` / `max`)** | `29/29` · `28/28` · `27/27` | `31/31` · `30/29` · `28/27` |
| **Verified Prophet-*sahw* witnesses (`compute_witness_ledger`)** | **14 Four Books witnesses** (**7** distinct endpoints; **6** disjoint from Samāʿa) | **1 Four Books witness** (`tahdhib-2990`, **1** endpoint) |
| **Verified unbroken chains AFTER verbatim disambiguation & Mashyakha verification** | **4 unbroken chains** (`2` *ṣaḥīḥ* direct/Mashyakha + `1` *ṣaḥīḥ* Jamīl + `1` *muwaththaq* Samāʿa; plus `1` *thiqa* `faqih-1031` w/ `الرباطي` father/son caveat) | **1 *muwaththaq* Mashyakha chain** (`tahdhib-2990`, Faṭḥī link + `أحمد بن محمد` homonym; legal *fiqh* scope) |

> **Symmetric transparency on raw machine counts:**
> - In Sweep S1, `alkafi-5169`, `alkafi-5164`, `tahdhib-2261`, and `tahdhib-2970` fell into raw `conditional_only` because `أحمد بن محمد بن عيسى`, `علي بن النعمان`, `سعد بن عبد الله`, and `جميل` have multiple homonym entries in `persons`, and *Tahdhīb*/*Faqīh* chains require Mashyakha routes.
> - In Sweep S2, all 3 raw `unbroken` hits (`tahdhib-2107` [2 chains], `faqih-1205`) concern an ordinary worshipper forgetting recitation or following a congregational imam (**0** concern the Prophet). Likewise, `staged:15046:1:159` and `staged:15257:1:14` (al-Riḍā on Q 9:67) state that *God* does not forget (`إن الله تبارك وتعالى لا ينسى ولا يسهو وإنما ينسى ويسهو المخلوق المحدث`) — attributing forgetfulness to created beings generally rather than denying prophetic *sahw*.

### 2.2 Pass 1 Topology, Shared Dependencies & Against-Interest Anchors

- **Lower-tier topology (strictly constrained by `compute_witness_ledger`):** Collapsing compiler parallels (`alkafi-5164` = `tahdhib-2974` = `istibsar-1404`; `alkafi-5169` = `tahdhib-2969`; `alkafi-5166` = `tahdhib-2968`; `tahdhib-2261` = `istibsar-1409`; `tahdhib-2260` = `istibsar-1408`), the **14** pro-*sahw* witnesses reduce to **7 distinct immediate companion endpoints**: (1) Saʿīd al-Aʿraj (`alkafi-5169`/`tahdhib-2969` AND independent route `faqih-1031`), (2) Samāʿa b. Mihrān (`alkafi-5164` AND `tahdhib-2974`/`istibsar-1404`), (3) al-Ḥārith b. al-Mughīra al-Naṣrī (`tahdhib-2261`/`istibsar-1409`), (4) al-Ḥasan b. Ṣadaqa (`alkafi-5166`/`tahdhib-2968`), (5) Abū Bakr al-Ḥaḍramī (`tahdhib-2260`/`istibsar-1408`), (6) Jamīl (`tahdhib-2970`), and (7) Abū Baṣīr (`tahdhib-2971`). Because **Samāʿa b. Mihrān (`person:5521`)** transmits both directly from al-Ṣādiq (`alkafi-5164`/`tahdhib-2974`/`istibsar-1404`) and as intermediary for Abū Baṣīr (`tahdhib-2971`), those two branches are **not** completely disjoint at the lower tier; **6** of the 7 endpoints have no shared lower *madār* with Samāʿa.
- **Against-interest anchors (strictly separated per witness):**
  - **Abū Bakr al-Ḥaḍramī (`tahdhib-2260` / `istibsar-1408`, printed `[1409]`):** Abū Bakr al-Ḥaḍramī tells al-Ṣādiq he led his companions in Maghrib, saluted at two rakʿas, and repeated the prayer. Al-Ṣādiq asks *"Did you repeat it?"*, **laughs (`فضحك`)**, and cites the Prophet's two-rakʿa *sahw* (`إن رسول الله صلى الله عليه وآله سها في ركعتين ثم ذكر حديث ذي الشمالين`).
  - **al-Ḥārith b. al-Mughīra al-Naṣrī (`tahdhib-2261` / `istibsar-1409`, printed `[1410]`):** A separate, *ṣaḥīḥ*-chained report in which al-Ḥārith tells al-Ṣādiq his congregation repeated Maghrib after their imam saluted at two rakʿas. **This text contains no laughter (`فضحك` does NOT appear here)**; al-Ṣādiq unpromptedly asks: *«ولم أعدتم؟ أليس قد انصرف رسول الله صلى الله عليه وآله في الركعتين فأتم بركعتين؟ ألا أتممتم!»* Both witnesses independently depict al-Ṣādiq volunteering the Prophet's two-rakʿa *sahw* as legal precedent in a private intra-Shiʿi legal inquiry where the questioner never raised Sunni reports.
  - **al-Ḥasan b. Ṣadaqa (`alkafi-5166` / `tahdhib-2968`, weak chain via Manṣūr b. al-ʿAbbās):** Preserves an early Shiʿi questioner's surprise (*«وحاله حاله؟»* — "Even in his exalted station?"), answered by affirming the occurrence (*«نعم»*) and attributing it to divine legal instruction (*«إنما أراد الله عز وجل أن يفقههم»*).
- **Chronological stratum observation (strictly corpus-scoped):** None of the 14 pro-*sahw* witnesses appears in the ingested pre-300 AH Stage 2 works (`86022` *Uṣūl 16*, `15101` *al-Maḥāsin*, `15136` *Baṣāʾir*, `27041` *Qurb al-Isnād*). Their earliest surviving written attestations in `eshia_research.db` are **al-Kulaynī (d. 329 AH)**, **al-Ṣadūq (d. 381 AH)**, and **al-Ṭūsī (d. 460 AH)** transmitting from 3rd-century Qummī/Ahwāzī *uṣūl* (Aḥmad b. Muḥammad b. ʿĪsā, al-Ḥusayn b. Saʿīd, Saʿd b. ʿAbd Allāh, Ibn Maḥbūb). The sole anti-*sahw* witness (`tahdhib-2990`) is absent from *al-Kāfī* (`11005`) and *al-Faqīh* (`11021`); its earliest surviving attestation in `eshia_research.db` is **al-Ṭūsī's *Tahdhīb* (`10083`, d. 460 AH)**.

---

## 3. Pass 2 — Verbatim Primary Witnesses & Classical *Rijāl* Matrix

### 3.1 Bucket A — Verbatim Pro-*Sahw* / *Dhū al-Shimālayn* / *Ishāʾ* Reports (14 Witnesses)

#### Group A1 — Saʿīd al-Aʿraj (3 Witnesses: `alkafi-5169`, `tahdhib-2969`, `faqih-1031`)
- **`alkafi-5169`** (`11005` 3:357 #6, `https://lib.eshia.ir/11005/3/357`, `sha: b515c13ad16b`) & parallel **`tahdhib-2969`** (`10083` 2:345 #1433, `https://lib.eshia.ir/10083/2/345`, `sha: 100bba86094f`):
  - **Chain (`alkafi-5169`):** `مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عِيسَى عَنْ عَلِيِّ بْنِ النُّعْمَانِ عَنْ سَعِيدٍ الْأَعْرَجِ قَالَ سَمِعْتُ أَبَا عَبْدِ اللَّهِ ع يَقُولُ`
  - **Verbatim Arabic:**
    > «صَلَّى رَسُولُ اللَّهِ ص ثُمَّ سَلَّمَ فِي رَكْعَتَيْنِ فَسَأَلَهُ مَنْ خَلْفَهُ يَا رَسُولَ اللَّهِ أَ حَدَثَ فِي الصَّلَاةِ شَيْ‌ءٌ قَالَ وَ مَا ذَلِكَ قَالُوا إِنَّمَا صَلَّيْتَ رَكْعَتَيْنِ فَقَالَ أَ كَذَلِكَ يَا ذَا الْيَدَيْنِ وَ كَانَ يُدْعَى ذَا الشِّمَالَيْنِ فَقَالَ نَعَمْ فَبَنَى عَلَى صَلَاتِهِ فَأَتَمَّ الصَّلَاةَ أَرْبَعاً وَ قَالَ إِنَّ اللَّهَ هُوَ الَّذِي أَنْسَاهُ رَحْمَةً لِلْأُمَّةِ أَ لَا تَرَى لَوْ أَنَّ رَجُلًا صَنَعَ هَذَا لَعُيِّرَ وَ قِيلَ مَا تُقْبَلُ صَلَاتُكَ فَمَنْ دَخَلَ عَلَيْهِ الْيَوْمَ ذَاكَ قَالَ قَدْ سَنَّ رَسُولُ اللَّهِ ص وَ صَارَتْ أُسْوَةً وَ سَجَدَ سَجْدَتَيْنِ لِمَكَانِ الْكَلَامِ.»
  - **Chain survival:** **PASSES STRICT INDIVIDUAL *TAWTHĪQ* (*ṢAḤĪḤ*)** — all 4 transmitters are explicitly *thiqa* Imāmī with zero negative verdicts; graded `صحيح` by al-Majlisī (*Mirʾāt* 15/205).
- **`faqih-1031`** (`11021` 1:358–359 #1031, `https://lib.eshia.ir/11021/1/358`, `sha: 78dd76727bf7`):
  - **Chain:** `وَ رَوَى الْحَسَنُ بْنُ مَحْبُوبٍ عَنِ الرِّبَاطِيِّ عَنْ سَعِيدٍ الْأَعْرَجِ قَالَ سَمِعْتُ أَبَا عَبْدِ اللَّهِ ع يَقُولُ`
  - **Verbatim Arabic:**
    > «إِنَّ اللَّهَ تَبَارَكَ وَ تَعَالَى أَنَامَ رَسُولَهُ ص عَنْ صَلَاةِ الْفَجْرِ حَتَّى طَلَعَتِ الشَّمْسُ ثُمَّ قَامَ فَبَدَأَ فَصَلَّى الرَّكْعَتَيْنِ اللَّتَيْنِ قَبْلَ الْفَجْرِ ثُمَّ صَلَّى الْفَجْرَ وَ أَسْهَاهُ فِي صَلَاتِهِ فَسَلَّمَ فِي رَكْعَتَيْنِ ثُمَّ وَصَفَ مَا قَالَهُ ذُو الشِّمَالَيْنِ وَ إِنَّمَا فَعَلَ ذَلِكَ بِهِ رَحْمَةً لِهَذِهِ الْأُمَّةِ لِئَلَّا يُعَيَّرَ الرَّجُلُ الْمُسْلِمُ إِذَا هُوَ نَامَ عَنْ صَلَاتِهِ أَوْ سَهَا فِيهَا فَيُقَالُ قَدْ أَصَابَ ذَلِكَ رَسُولَ اللَّهِ ص.»
  - **Chain survival:** **PASSES *THIQA* CHAIN WITH 2 CAVEATS:** (a) requires *al-Faqīh* Mashyakha to `الحسن بن محبوب`; (b) bare `الرباطي` is identified in `14036` as `علي بن الحسن بن رباط` (Najāshī `14028` 1:251 #659: `ثقة معول عليه`), though `الحسن بن رباط البجلي` (`14028` 1:46 #94, no explicit *tawthīq*) also transmitted a book to Ibn Maḥbūb. Apparatus fn. 1 on `11021` 1:359 notes the closing `وإنما فعل ذلك...` may be either matn or al-Ṣadūq's gloss.

#### Group A2 — Samāʿa b. Mihrān as Endpoint (3 Witnesses: `alkafi-5164`, `tahdhib-2974`, `istibsar-1404`)
- **`alkafi-5164`** (`11005` 3:355–356 #1, `https://lib.eshia.ir/11005/3/355`, `sha: cd3d89c75e9e`), **`tahdhib-2974`** (`10083` 2:346 #1438, `https://lib.eshia.ir/10083/2/346`, `sha: 549af527a3a7`), **`istibsar-1404`** (printed `[1405]`, `11002` 1:369, `https://lib.eshia.ir/11002/1/369`, `sha: e1aec9b1e269`):
  - **Chains:** *al-Kāfī*: `محمد بن يحيى ← أحمد بن محمد بن عيسى ← عثمان بن عيسى ← سماعة بن مهران ← أبي عبد الله (ع)`. *Tahdhīb*/*Istibṣār*: `الحسين بن سعيد ← الحسن ← زرعة ← سماعة ← أبي عبد الله (ع)` (Mashyakha to al-Ḥusayn b. Saʿīd in `11002` 4:320–321).
  - **Verbatim Arabic (`alkafi-5164`):**
    > «مَنْ حَفِظَ سَهْوَهُ فَأَتَمَّهُ فَلَيْسَ عَلَيْهِ سَجْدَتَا السَّهْوِ فَإِنَّ رَسُولَ اللَّهِ ص صَلَّى بِالنَّاسِ الظُّهْرَ رَكْعَتَيْنِ ثُمَّ سَهَا فَسَلَّمَ فَقَالَ لَهُ ذُو الشِّمَالَيْنِ يَا رَسُولَ اللَّهِ أَ نَزَلَ فِي الصَّلَاةِ شَيْ‌ءٌ فَقَالَ وَ مَا ذَاكَ قَالَ إِنَّمَا صَلَّيْتَ رَكْعَتَيْنِ فَقَالَ رَسُولُ اللَّهِ ص أَ تَقُولُونَ مِثْلَ قَوْلِهِ قَالُوا نَعَمْ فَقَامَ ص فَأَتَمَّ بِهِمُ الصَّلَاةَ وَ سَجَدَ بِهِمْ سَجْدَتَيِ السَّهْوِ ... فَقَالَ إِنَّ رَسُولَ اللَّهِ ص لَمْ يَبْرَحْ مِنْ مَجْلِسِهِ.»
  - **Chain survival:** **UNBROKEN *MUWATHTHAQ*** — all transmitters reliable in transmission; Wāqifī sectarian labels on `عثمان بن عيسى` (repentance reported in Kashshī) and `سماعة بن مهران` (Najāshī `ثقة ثقة`, Wāqifī per Ṣadūq/Ṭūsī/Khulāṣa). Graded `موثق` by al-Majlisī (*Mirʾāt* 15/201). Uses bare `سها` with no *ishāʾ* gloss.

#### Group A3 — al-Ḥārith b. al-Mughīra al-Naṣrī (2 Witnesses: `tahdhib-2261`, `istibsar-1409` [printed `1410`])
- **`tahdhib-2261`** (`10083` 2:180, `https://lib.eshia.ir/10083/2/180`, `sha: 91e3bd9311f2`) & **`istibsar-1409`** (printed `[1410]`, `11002` 1:370–371, `https://lib.eshia.ir/11002/1/370`, `sha: 9c5085fab3b3`):
  - **Chain:** `سعد بن عبد الله ← محمد بن الحسين ← جعفر بن بشير ← الحارث بن المغيرة النصري ← أبي عبد الله (ع)` (Mashyakha to Saʿd b. ʿAbd Allāh in `11002` 4:325).
  - **Verbatim Arabic (`11002` 1:371):**
    > «قلت لأبي عبد الله (ع): إنا صلينا المغرب فسها الإمام فسلم في الركعتين فأعدنا الصلاة، فقال: ولم أعدتم؟ أليس قد انصرف رسول الله صلى الله عليه وآله في الركعتين فأتم بركعتين؟ ألا أتممتم!»
  - **Textual hygiene note:** Does **not** contain `فضحك` (laughter belongs strictly to Group A5 below).
  - **Chain survival:** **PASSES STRICT INDIVIDUAL *TAWTHĪQ* (*ṢAḤĪḤ* VIA MASHYAKHA)** — all four links (`سعد بن عبد الله`, `محمد بن الحسين بن أبي الخطاب`, `جعفر بن بشير`, `الحارث بن المغيرة النصري`) are unanimously attested *thiqa* in Najāshī (`14028`) and Ṭūsī (`14010`).

#### Group A4 — Jamīl (1 Witness: `tahdhib-2970`)
- **`tahdhib-2970`** (`10083` 2:345–346 #1434, `https://lib.eshia.ir/10083/2/345`, `sha: 60616199a05d`):
  - **Chain:** `الحسين بن سعيد ← ابن أبي عمير ← جميل ← أبي عبد الله (ع)` (Mashyakha to al-Ḥusayn b. Saʿīd in `11002` 4:320–321).
  - **Verbatim Arabic:**
    > «سألت أبا عبد الله عليه‌السلام عن رجل صلى ركعتين ثم قام، قال: يستقبل. قلت: فما يروي الناس؟ فذكر له حديث ذي الشمالين، فقال: إن رسول الله صلى‌الله‌عليه‌وآله لم يبرح من مكانه، ولو برح استقبل.»
  - **Chain survival:** **PASSES STRICT INDIVIDUAL *TAWTHĪQ* (*ṢAḤĪḤ* VIA MASHYAKHA)** — `الحسين بن سعيد`, `ابن أبي عمير`, and `جميل` (Jamīl b. Darrāj or Jamīl b. Ṣāliḥ, both *thiqa*; see DB `person:2368` caveat in §1.1).

#### Group A5 — Abū Bakr al-Ḥaḍramī (2 Witnesses: `tahdhib-2260`, `istibsar-1408` [printed `1409`])
- **`tahdhib-2260`** (`10083` 2:180, `https://lib.eshia.ir/10083/2/180`, `sha: 8058b9c30c4f`) & **`istibsar-1408`** (printed `[1409]`, `11002` 1:370, `https://lib.eshia.ir/11002/1/370`, `sha: 93ddc57d1074`):
  - **Chain:** `سعد بن عبد الله ← أحمد بن محمد ← الحسين ← فضالة ← سيف بن عميرة ← أبي بكر الحضرمي ← أبي عبد الله (ع)`.
  - **Verbatim Arabic (`istibsar-1408`, `11002` 1:370):**
    > «صليت بأصحابي المغرب فلما أن صليت ركعتين سلمت فقال بعضهم: إنما صليت ركعتين فأعدت، فأخبرت أبا عبد الله عليه السلام فقال: لعلك أعدت؟ فقلت: نعم، **فضحك** ثم قال: إنما يجزيك أن تقوم وتركع ركعة، إن رسول الله صلى‌الله‌عليه‌وآله سهى في ركعتين ثم ذكر حديث ذي الشمالين...»
  - **Chain survival:** **CONDITIONAL** — `أبو بكر الحضرمي` lacks an explicit *tawthīq* in Najāshī (`14028`) and is listed in both Part 1 and Part 2 of Khulāṣa (`14022` 1:450).

#### Group A6 — Abū Baṣīr via Samāʿa b. Mihrān (1 Witness: `tahdhib-2971`)
- **`tahdhib-2971`** (`10083` 2:346 #1435, `https://lib.eshia.ir/10083/2/346`, `sha: 5031edc124f5`):
  - **Chain:** `عنه [الحسين بن سعيد] ← فضالة ← الحسين بن عثمان ← سماعة ← أبي بصير ← أبي عبد الله (ع)`.
  - **Verbatim Arabic:**
    > «سألت أبا عبد الله عليه‌السلام عن رجل صلى ركعتين ثم قام فذهب في حاجته قال: يستقبل الصلاة، فقلت: ما بال رسول الله صلى‌الله‌عليه‌وآله لم يستقبل حين صلى ركعتين؟ فقال: إن رسول الله صلى‌الله‌عليه‌وآله لم ينفتل من موضعه.»
  - **Chain survival & topology:** **CONDITIONAL** (back-reference `عنه`, bare `أبي بصير` homonym, Wāqifī `سماعة`). Shares **Samāʿa b. Mihrān (`person:5521`, `dual_role=true`)** with Group A2.

#### Group A7 — al-Ḥasan b. Ṣadaqa (2 Witnesses: `alkafi-5166`, `tahdhib-2968`)
- **`alkafi-5166`** (`11005` 3:356 #3, `https://lib.eshia.ir/11005/3/356`, `sha: d672b7ced590`) & **`tahdhib-2968`** (`10083` 2:345 #1432, `https://lib.eshia.ir/10083/2/345`, `sha: c3a9ee35dc39`):
  - **Chain (`alkafi-5166`):** `عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ الْبَرْقِيِّ عَنْ مَنْصُورِ بْنِ الْعَبَّاسِ عَنْ عَمْرِو بْنِ سَعِيدٍ عَنِ الْحَسَنِ بْنِ صَدَقَةَ`
  - **Verbatim Arabic:**
    > «قُلْتُ لِأَبِي الْحَسَنِ الْأَوَّلِ ع أَ سَلَّمَ رَسُولُ اللَّهِ ص فِي الرَّكْعَتَيْنِ الْأَوَّلَتَيْنِ فَقَالَ نَعَمْ قُلْتُ وَ حَالُهُ حَالُهُ قَالَ إِنَّمَا أَرَادَ اللَّهُ عَزَّ وَ جَلَّ أَنْ يُفَقِّهَهُمْ.»
  - **Chain survival:** **BROKEN BY RIJĀL** — breaks at `منصور بن العباس` (Najāshī `14028` 1:413 & Khulāṣa `14022` 1:408: `مضطرب`); graded `ضعيف` by al-Majlisī (*Mirʾāt* 15/203).

---

### 3.2 Bucket B — Verbatim Anti-*Sahw* Report (Sole Primary Witness in 45 Books)

- **`tahdhib-2990`** (`10083` 2:350–351 #1454, `https://lib.eshia.ir/10083/2/350`, `sha: f673fea26b79`):
  - **Chain:** `عنه [محمد بن علي بن محبوب] ← أحمد بن محمد ← الحسن بن محبوب ← عبد الله بن بكير ← زرارة ← أبي جعفر (ع)`
  - **Verbatim Arabic (Report + al-Ṭūsī's Fatwa):**
    > «سألت أبا جعفر عليه‌السلام: هل سجد رسول الله صلى الله عليه وآله سجدتي السهو قط؟ فقال: **لا، ولا يسجدهما فقيه.** قال محمد بن الحسن: الذي أفتي به ما تضمنه هذا الخبر، فأما الأخبار التي قدمناها من أن النبي صلى‌الله‌عليه‌وآله سها فسجد **فإنها موافقة للعامة** وإنما ذكرناها لأن ما تتضمنه من الأحكام معمول بها على ما بيناه.»
  - **Chain survival:** **PASSES *MUWATHTHAQ* TRANSMISSION WITH 3 CAVEATS:** (a) back-reference `عنه` → `محمد بن علي بن محبوب` + Mashyakha; (b) `أحمد بن محمد` homonym (Ibn ʿĪsā vs. al-Barqī); (c) `عبد الله بن بكير` is **Faṭḥī** (`فطحي المذهب إلا أنه ثقة`).
  - **Semantic scope:** Pairing the Prophet with a **`فقيه`** (a non-infallible jurist; cf. `tahdhib-2991` / #1455 on `10083` 2:351: `ما أعاد الصلاة فقيه قط، يحتال لها ويدبرها حتى لا يعيدها`) addresses legal prayer-management mastery rather than stating a metaphysical doctrine of immunity from mental lapse.

---

### 3.3 Side-by-Side Classical *Rijāl* Matrix (Load-Bearing Transmitters)

> **Mandatory caveats:** Najāshī (`14028`) carries `digital_warning: uncorrected`; Ibn al-Ghaḍāʾirī (`27444`) carries `attribution_status: disputed_attribution`. Transmission reliability, doctrinal/sectarian labels, and book/route notes are kept strictly distinct.

| Transmitter | Group | Najāshī (`14028`, *uncorrected*) | Kashshī (`10241`) | Ṭūsī (`12146` / `14010`) | Ibn al-Ghaḍāʾirī (`27444`, *disputed*) | Khulāṣa (`14022`) / Muʿjam (`14036`) |
|---|---|---|---|---|---|---|
| **Muḥammad b. Yaḥyā al-ʿAṭṭār** (`pid:11938`) | A1, A2 | `1:353 #946`: `شيخ أصحابنا في زمانه، ثقة، عين، كثير الحديث` | — | Teacher/author strata | — | `14036` 19:43: unified with al-ʿAṭṭār |
| **Aḥmad b. Muḥammad b. ʿĪsā** (`pid:899`) | A1, A2, A5, B1? | Chief Ashʿarī Qummī shaykh (via `14036`) | Naṣr b. al-Ṣabbāḥ anecdote | `14010`: prominent Qummī shaykh | — | Unanimous Qummī pillar |
| **ʿAlī b. al-Nuʿmān al-Aʿlam** (`pid:8516`) | A1 | `1:274 #719`: `ثقة، وجها، ثبتا، صحيحا، واضح الطريقة` | — | Book & route attested | — | `14022` 1:104: `ثبت ثقة` |
| **Saʿīd b. ʿAbd al-Raḥmān al-Aʿraj** (`pid:5078`) | A1 | `1:181 #477`: `كوفي، ثقة، روى عن أبي عبد الله (ع)` | #802 (`14036` 9:110) | `14010`: `له أصل` (weak route via Ibn Baṭṭa — route only) | — | `14022` 1:468: Part 1 (accepted) |
| **al-Ḥasan b. Maḥbūb** (`pid:3063`) | A1, B1 | Unanimous *thiqa* | — | `ثقة، روى عن الرضا (ع)` | — | Unanimous *thiqa* |
| **al-Ribāṭī** (`pid:15253`) | A1 (`faqih-1031`) | `1:251 #659` (`علي بن الحسن بن رباط`): `ثقة، معول عليه`; `1:46 #94` (`الحسن بن رباط`): no explicit *tawthīq* | `من أصحاب الرضا (ع)` (ʿAlī) | `12146` 1:123 mentions ʿAlī | — | `14036`: identifies as ʿAlī (father/son homonym caveat) |
| **ʿUthmān b. ʿĪsā al-ʿĀmirī** (`pid:7574`) | A2 | `شيخ الواقفة ووجهها` (**Wāqifī**) | Naṣr: Wāqifī wakīl, `ثم تاب عثمان` | `واقفي المذهب، له كتاب المياه` | — | Reliable transmission, **Wāqifī** label |
| **Samāʿa b. Mihrān** (`pid:5521`) | A2 (ep), A6 (mid) | `1:193 #517`: `ثقة ثقة` | — | `12146`: **Wāqifī** label | — | `14022` 1:356: `ثقة ثقة، وكان واقفيا` |
| **Saʿd b. ʿAbd Allāh al-Qummī** (`pid:16313`) | A3, A5 | `1:177 #467`: `شيخ هذه الطائفة وفقيهها ووجهها` | — | Unanimous Qummī pillar | — | Unanimous *thiqa* |
| **Muḥammad b. al-Ḥusayn b. Abī al-Khaṭṭāb** (`pid:10518`) | A3 | `1:371`: `جليل من أصحابنا، عظيم القدر، ثقة، عين` | — | `كوفي، ثقة` (`14010` 1:326 route only) | Listed (`1:142`, no *taḍʿīf*) | `14022` 1:264: `ثقة` |
| **Jaʿfar b. Bashīr al-Bajalī** (`pid:2131`) | A3 | `1:119`: `من زهاد أصحابنا ... وكان ثقة` | `1:605`: persecuted under Maʾmūn | `14010` 1:92: `ثقة، جليل القدر` | Listed (`1:59`) | `14022` 1:89: `ثقة` |
| **al-Ḥārith b. al-Mughīra al-Naṣrī** (`pid:15997`) | A3 | `1:139 #361`: `ثقة ثقة` | `1:337 #620`: praise from al-Ṣādiq | `14010` 1:305 route note only | — | `14022` 1:123: `ثقة ثقة` |
| **al-Ḥusayn b. Saʿīd al-Ahwāzī** (`pid:3406`) | A2, A4, A5, A6 | Prominent Ahwāzī author | — | `14010` 1:112: `ثقة` | `1:40` (other names on page; *disputed*) | `14022` 1:114: `ثقة` |
| **Jamīl b. Darrāj** (`pid:2358`) | A4 (see caveat) | `1:126`: `شيخنا ووجه الطائفة، ثقة` | `أجمعت العصابة على تصحيح ما يصح عنه` | `14010` 1:94: `له أصل وهو ثقة` | — | `14022` 1:92: `ثقة` (DB maps bare `جميل` to `pid:2368`) |
| **Abū Bakr al-Ḥaḍramī** (`pid:13918`) | A5 | No explicit *tawthīq* in `14028` | — | `12146` 1:327 companion listing | — | `14022` 1:450: listed in both Parts 1 & 2 |
| **Manṣūr b. al-ʿAbbās** (`pid:12627`) | A7 | `1:413`: **`مضطرب`** | — | — | — | `14022` 1:408: **`مضطرب`** (breaks A7) |
| **Muḥammad b. ʿAlī b. Maḥbūb** (`pid:11294`) | B1 | `شيخ القميين في زمانه، ثقة، عين، فقيه، صحيح المذهب` | — | `له كتب وروايات منها كتاب الجامع` | — | `14022` 1:260: `ثقة` |
| **ʿAbd Allāh b. Bukayr b. Aʿyan** (`pid:6698`) | B1 | Listed among Banū Aʿyan | `من الفطحية هم فقهاء أصحابنا` (**Faṭḥī**) | `فطحي المذهب، إلا أنه ثقة` (**Faṭḥī**) | — | Reliable transmission, **Faṭḥī** sect label |
| **Zurāra b. Aʿyan** (`pid:4642`) | B1 | `1:175`: `شيخ أصحابنا في زمانه ومتقدمهم` | `أفقه الأولين ستة: زرارة...` (plus mixed reports) | `12146` 1:337 #5010: `ثقة` | — | Unanimous *thiqa* pillar |

---

## 4. Chronological *Kalām* & *Tafsīr* Record (Including `15202` & `10431`)

### Stage 1 — Pre-260 AH & c. 300 AH Baseline (`ab:3087`, `ab:9347`, `ab:9461`)
- **al-Faḍl b. Shādhān (attributed, d. 260 AH) — *al-Īḍāḥ* (`ab:3087`):** *Strictly corpus-scoped finding:* No discussion of *sahw al-nabī* in prayer or *Dhū al-Yadayn* was found in the primary Arabic text of `ab:3087` (673 pages checked via `pages_fts5`; `ab:3087` 1:146 is a modern editor's footnote quoting al-Murtaḍā's *Tanzīh al-Anbiyāʾ*).
- **al-Nawbakhtī (c. 300 AH) — *Firaq al-Shīʿa* (`ab:9347` 1:45) & Saʿd b. ʿAbd Allāh al-Qummī (d. 299/301 AH) — *al-Maqālāt wa-l-Firaq* (`ab:9461` 1:51):** Both articulate *ʿiṣma* from sins and doctrinal/legal error (`معصوم من الذنوب، طاهر من العيوب ... يؤمن منه العمد والخطأ والزلل`, `ab:9461` 1:51). *Strictly corpus-scoped finding:* Neither `ab:9347` (162p) nor `ab:9461` (311p) discusses *sahw al-nabī* in prayer or *Dhū al-Yadayn*.

### Stage 2 — Early 4th-Century Imāmī Division & the Qummī Position
- **Documented internal division already active before Baghdad:** The denial of *sahw al-nabī* did **not** originate with al-Mufīd in 5th-century Baghdad. In *al-Faqīh* (`11021` 1:359–360, `https://lib.eshia.ir/11021/1/359`), **al-Ṣadūq (d. 381 AH)** explicitly testifies that contemporary opponents were already rejecting *sahw al-nabī* on the exact epistemic-inference argument later refined in Baghdad:
  > «قال مصنف هذا الكتاب رحمه الله: إن الغلاة والمفوضة لعنهم الله ينكرون سهو النبي ص، **ويقولون لو جاز أن يسهو ع في الصلاة لجاز أن يسهو في التبليغ** ... وليس سهو النبي ص كسهونا لأن سهوه من الله عز وجل وإنما أسهاه ليعلم أنه بشر مخلوق فلا يتخذ ربا معبودا دونه وليعلم الناس بسهوه حكم السهو متى سهوا، وسهونا من الشيطان ... **وكان شيخنا محمد بن الحسن بن أحمد بن الوليد رحمه الله يقول: أول درجة في الغلو نفي السهو عن النبي ص، ولو جاز أن ترد الأخبار الواردة في هذا المعنى لجاز أن ترد جميع الأخبار وفي ردها إبطال الدين والشريعة.**»
  - Al-Ṣadūq distinguishes prayer as a **shared human act of worship (`عبادة مشتركة`)** manifesting creaturehood (`تثبت له العبودية`) from revelation delivery as a **prophetic-specific duty (`عبادة مخصوصة`)** immune from lapse.
  - Meanwhile, al-Ṣadūq's *al-Iʿtiqādāt* (`71470` 1:96–97) affirms total sinlessness (`لا يذنبون ذنبا لا صغيرا ولا كبيرا ... لا يوصفون في شيء من أحوالهم بنقص ولا عصيان ولا جهل`), showing that Qum's school held sinlessness and divinely caused *ishāʾ* in prayer to be compatible.
- **al-Kulaynī (d. 329 AH) — *al-Kāfī* (`11005` 3:355–357):** Transmits three pro-*sahw* / *ishāʾ* reports (`alkafi-5164`, `5166`, `5169`) without objection or *taqiyya* qualification, and transmits no anti-*sahw* report in that chapter.
- **Najāshī (`14028` 1:74 #178, `https://lib.eshia.ir/14028/1/74`, `digital_warning: uncorrected`) — Inconclusive Co-occurrence:**
  > «إسحاق بن الحسن بن بكران أبو الحسين العقرائي التمار: كثير السماع، ضعيف في مذهبه، رأيته بالكوفة وهو مجاور، وكان يروي كتاب الكليني عنه، وكان في هذا الوقت علوا [غلوّا] فلم أسمع منه شيئا. له كتاب الرد على الغلاة، وكتاب نفي السهو عن النبي صلى الله عليه وآله، وكتاب عدد الأئمة.»
  - **Causal hygiene (strictly downgraded from v3.0):** This entry is an **inconclusive co-occurrence**, not causal corroboration that Najāshī deemed *nafy al-sahw* itself to be *ghulūw*: (a) the digital edition carries `digital_warning: uncorrected` (`علوا` vs. editorial `غلوا`); (b) the same author also wrote *Kitāb al-Radd ʿalā al-Ghulāt*; and (c) Najāshī never states that the *nafy al-sahw* monograph was the reason he judged Isḥāq `ضعيف في مذهبه`.

### Stage 3 — 5th-Century Baghdad Systematisation (Verbatim Rational Proofs from `15202` & `10431`)

#### A. al-Shaykh al-Mufīd (d. 413 AH) — *ʿAdam Sahw al-Nabī* (`15202`), *Taṣḥīḥ* (`15141`), *Awāʾil* (`15133`)
In his dedicated monograph **`15202` (*ʿAdam Sahw al-Nabī* / *Jawāb Ahl al-Ḥāʾir*, primary text pp. 17–32)**, al-Mufīd quotes al-Ṣadūq's *al-Faqīh* 1:358–360 verbatim (`15202` 1:17–20) and mounts **six distinct rational, epistemic, and textual arguments**:

1. **Epistemic disqualification of solitary reports (`أخبار الآحاد`) in creed (`15202` 1:21–22, `https://lib.eshia.ir/15202/1/21`):**
   > «[من أخبار] الآحاد التي لا تثمر علما، ولا توجب عملا، ومن عمل على شيء منها فعلى الظن يعتمد في عمله بها دون اليقين، وقد نهى الله تعالى عن العمل على الظن في الدين... وإذا كان الخبر بأن النبي صلى الله عليه وآله سها من أخبار الآحاد التي من عمل عليها كان بالظن عاملا، حرم الاعتقاد بصحته، ولم يجز القطع به، ووجب العدول عنه إلى ما يقتضيه اليقين من كماله (عليه السلام) وعصمته.» (Citing Q 2:169, 43:86, 17:36, 10:36, 6:116.)
2. **Internal textual & *fiqh* contradictions within the *Dhū al-Yadayn* variants (`15202` 1:22–24, `https://lib.eshia.ir/15202/1/23`–`24`):**
   - Variation over whether the prayer was Ẓuhr or ʿIshāʾ (`1:22`).
   - In the variant where the Prophet answered *«كل ذلك لم يكن»* ("Neither [shortening nor forgetting] happened"), affirming *sahw* entails attributing falsehood (`كذب`) to the Prophet, and interpreting it as negating only the *conjunction* of both would make his reply non-responsive (`لغو`) and incompatible with asking the congregation for verification (`1:23–24`).
   - *Fiqh* collision (`1:24`): Shiʿa jurists agree that deliberate speech and turning away from the qibla require repeating the prayer (`توجب الإعادة`), yet the report depicts the Prophet building upon the two rakʿas (`بنى على ما مضى`).
3. **Consistency challenge via the Satanic Verses (`الغرانيق`) (`15202` 1:25–27, `https://lib.eshia.ir/15202/1/25`–`27`):**
   - Notes that reports of the Prophet slipping in Fajr recitation of *Sūrat al-Najm* also circulate across Sunni and Shiʿi routes; if rejecting solitary reports constitutes *ghulūw* or destroys the *sharīʿa*, al-Ṣadūq's principle would compel accepting those reports as well (`فإن دان بها خرج عن التوحيد والشرع، وإن ردها ناقض في اعتلاله`, `1:27`).
4. **Cognitive-trust distinction between sleep (`النوم`) and forgetfulness (`السهو`) (`15202` 1:28, `https://lib.eshia.ir/15202/1/28`):**
   > «ولسنا ننكر بأن يغلب النوم الأنبياء عليهم السلام في أوقات الصلوات حتى تخرج، فيقضوها بعد ذلك، وليس عليهم في ذلك عيب ولا نقص، لأنه ليس ينفك بشر من غلبة النوم... وليس كذلك السهو، لأنه نقص عن الكمال في الإنسان، وهو عيب يختص به من اعتراه... ولأنا وجدنا الحكماء يجتنبون أن يودعوا أموالهم وأسرارهم ذوي السهو والنسيان، ولا يمتنعون من إيداع ذلك من يغلبه النوم أحيانا... **ووجدنا الفقهاء يطرحون ما يرويه ذوو السهو من الحديث، إلا أن يشركهم فيه غيرهم من ذوي التيقظ، والفطنة، والذكاء، والحصافة.**»
   - Al-Mufīd concedes involuntary human sleep (`النوم`) while isolating *sahw* as a trust-eroding cognitive defect that even ordinary jurists disqualify in transmitters.
5. **The `قدوة` / `عبادة مشتركة` *reductio ad absurdum* (`15202` 1:29–30, `https://lib.eshia.ir/15202/1/29`–`30`):**
   > «ولو جاز أن يسهو النبي عليه السلام في صلاته **وهو قدوة فيها** حتى يسلم قبل تمامها وينصرف عنها قبل كمالها... لجاز أن يسهو في الصيام حتى يأكل ويشرب نهارا في رمضان... ويسهو في الزكاة... ويسهو في الحج... ولم ينكر أن يسهو عن تحريم الخمر فيشربها ناسيا أو يظنها شرابا حلالا... **وتكون العلة في جواز ذلك كله أنها عبادة مشتركة بينه وبين أمته، كما كانت الصلاة عبادة مشتركة بينهم، حسب اعتلال الرجل.**»
   - Directly challenges al-Ṣadūq's Q 16:99 rationale (`1:30`): if all non-prophetic *sahw* comes from Satan, and Satan has authority only over his allies (`الذين يتولونه`), then al-Ṣadūq's dichotomy would render every ordinary believer an ally of Satan (`فكلهم أولياء الشيطان وإنهم غاوون`).
6. **Historical-critical objection to Dhū al-Yadayn (`15202` 1:31–32, `https://lib.eshia.ir/15202/1/31`–`32`):**
   - Questions the identity and obscurity of Dhū al-Yadayn (`من ذو اليدين؟ ومن هو عمير؟`) and the historical implausibility that none of Banū Hāshim, the Muhājirūn, or the Anṣār noticed, leaving only an obscure figure to speak up and (in the Sunni version) Abū Bakr and ʿUmar to confirm.

- **Corresponding doctrinal polemic in al-Mufīd's other works:**
  - *Taṣḥīḥ al-Iʿtiqād* (`15141` 1:135): Calls Ibn al-Walīd a **`مقصر`** (*muqaṣṣir*, minimiser) if the *ghulūw* quotation is authentic (`فإن صحت هذه الحكاية عنه فهو مقصر مع أنه من علماء القميين ومشيختهم`).
  - *Awāʾil al-Maqālāt* (`15133` 1:65): States that Imāmī consensus bars forgetfulness in religious matters (`إلا من شذ منهم وتعلق بظاهر روايات لها تأويلات على خلاف ظنه الفاسد`; fn. 2 notes `منهم سهو` is absent in mss. ألف/هـ).
  - *al-Masāʾil al-Sarawiyya* (`10040`, 112p): *Strictly corpus-scoped finding:* No direct discussion of *sahw al-nabī* in prayer found in `10040`.

#### B. al-Sharīf al-Murtaḍā (d. 436 AH) — *Tanzīh al-Anbiyāʾ* (`10431`), *Rasāʾil* (`15171`), *Amālī* (`15032`)
In his newly ingested monograph **`10431` (*Tanzīh al-Anbiyāʾ*, 188 pages)**, al-Murtaḍā lays out the classical Baghdad rational proof for prophetic and Imāmī immunity:

- **Evidentiary function of the miracle (`دلالة العلم المعجز`) & exact definition of *tanfīr* (`10431` 1:4–6, `https://lib.eshia.ir/10431/1/4`–`6`):**
  > «إن جميع ما تنزه الأنبياء عليهم السلام عنه، ونمنع من وقوعه منهم يستند إلى دلالة العلم المعجز إما بنفسه أو بواسطة... فما قدح في الامتثال والقبول وأثر فيهما، يجب أن يمنع المعجز منه... **لأنا لم نرد بالتنفير ارتفاع التصديق، وأن لا يقع امتثال الأمر جملة. وإنما أردنا ما فسرناه من أن سكون النفس إلى قبول قول من يجوز ذلك عليه لا يكون على حد سكونها إلى من لا يجوز ذلك عليه، وإنا مع تجويز الكبائر نكون أبعد من قبول القول، كما إنا مع الأمان من الكبائر نكون أقرب إلى قبول القول.**»
  - Extending *tanfīr* to all minor defects (`1:6`) and to the Imams (`1:9`: `فكذلك يجب أن يكون الأئمة عليهم السلام منزهين عن الكبائر والصغائر قبل الإمامة وبعدها، لأن الحال واحدة`).
- **Survey of Muʿtazilī *sahw* views & scriptural controls (`10431` 1:3, 1:107–108):**
  - Records (`1:3`) that al-Naẓẓām and Jaʿfar b. Mubashshir attributed prophetic slips strictly to `السهو والغفلة`.
  - Cites Q 69:46 and Q 87:6 (`سنقرئك فلا تنسى`, `1:108`) and argues that even those who permit *sahw* must reject the Satanic Verses due to extreme *tanfīr* (`لما فيها من غاية التنفير`).
- *Strictly corpus-scoped finding:* A full-text search of `10431` (188 pages) returns **`0` occurrences** of `ذو اليدين` or `ذو الشمالين`; al-Murtaḍā treats *sahw* in `10431` primarily through the general *tanfīr* principle and the Satanic Verses (`1:107–109`), alongside his *luṭf* definition of *ʿiṣma* in `15171` 3:325–326 and *sahw* definition in `15171` 2:273.

#### C. al-Shaykh al-Ṭūsī (d. 460 AH) — Jurisprudential & Exegetical Adoption
- ***Tahdhīb* (`10083` 2:350–351):** Adopts `tahdhib-2990` as his fatwa and classifies the pro-*sahw* reports as Sunni-aligned (*taqiyya*: `فإنها موافقة للعامة`).
- ***al-Istibṣār* (`11002` 1:371):** Sets aside `istibsar-1408` and `istibsar-1409` on the ground of decisive rational proofs (`وذلك مما تمنع منه الأدلة القاطعة في أنه لا يجوز عليه السهو والغلط صلى الله عليه وآله`).
- ***al-Tibyān* (`86469` 1:398 on Q 2:106; `7:330` on Q 22:52):** Invokes *tanfīr* (`لأنه لا يجوز ذلك من حيث ينفر عنه`).

### Stage 4 — Later Synthesis & Continued Minority Dissent (6th–11th Centuries AH)
- **al-Ṭabrisī (d. 548 AH) — *Majmaʿ al-Bayān* (`12023` 1:340, `https://lib.eshia.ir/12023/1/340`):** After citing Shaykh al-Ṭūsī's *tanfīr* objection on Q 2:106, candidly records that scholarly consensus was still not absolute:
  > «وقد جوز جماعة من المحققين ذلك على النبي صلى الله عليه وآله وسلم، قالوا: إنه لا يؤدي إلى التنفير لتعلقه بالمصلحة.»
- **Naṣīr al-Dīn al-Ṭūsī (d. 672 AH) & al-ʿAllāma al-Ḥillī (d. 726 AH) — *Kashf al-Murād* (`71402` 1:349–350):** Lists `وعدم السهو` as a rational prerequisite of prophethood, with al-Ḥillī grounding it directly in *tablīgh*: `وأن لا يصح عليه السهو لئلا يسهو عن بعض ما أمر بتبليغه`.
- **al-Astarābādī (d. 1033/1036 AH) — *al-Fawāʾid al-Madaniyya* (`27782`, 593p):** *Strictly corpus-scoped finding:* No direct discussion of *sahw al-nabī* or *Dhū al-Yadayn* was found in `27782`, though it critiques Muʿtazilī-style rationalism (`1:405`), defends Four Books transmission reliability (`1:122`, `1:153`, `1:574`), and retains *taqiyya* as a valid interpretive category (`1:573`).

---

## 5. Logical Reduction (Mandatory v3.1 Stage)

To test the underlying doctrinal dispute independently of polemical rhetoric, the surviving primary arguments reduce to **three distinct theological models**, each steelmanned in its strongest form and stress-tested against its hardest counter-example.

### 5.1 Model 1 — Absolute Infallibility (Zero *Sahw* in Both *Tablīgh* and Ritual Action)
- **Primary exponents:** al-Mufīd (`15202`, `15133`), al-Murtaḍā (`10431`, `15171`), al-Ṭūsī (`10083`, `11002`), Naṣīr al-Dīn al-Ṭūsī & al-Ḥillī (`71402`).
- **Steelman (strongest rational case):**
  1. **Prophetic action = legislative communication (`قدوة`):** In Islamic jurisprudence, the Prophet's public performance of ritual prayer is not a private biographical act; it is a primary binding source of *sharīʿa* (`صلوا كما رأيتموني أصلي`). As al-Mufīd argues (`15202` 1:29), once forgetfulness is admitted in a public exemplar duty (`عبادة مشتركة ... وهو قدوة فيها`), no principled boundary stops the same rationale from permitting forgetfulness in fasting, zakāh, ḥajj, marriage, or drinking wine — undermining the legislative reliability of Prophetic sunna as a whole.
  2. **Asymmetric epistemic standard (*yaqīn* vs. *ẓann*):** Even well-chained solitary reports (`أخبار الآحاد`) yield at most probabilistic *ẓann*, whereas creed regarding prophetic reliability requires rational certainty (`15202` 1:21–22).
  3. **Diminished serenity (*tanfīr* as rational probability, not total disbelief):** Al-Murtaḍā's refined *tanfīr* (`10431` 1:5–6) does not claim that a single lapse destroys faith outright, only that rational agents experience less psychological serenity (`سكون النفس`) toward a fallible transmitter than an infallible one — matching al-Mufīd's observation (`15202` 1:28) that jurists themselves discount solitary hadith from forgetful narrators.
- **Stress-test (hardest objections):**
  1. **Severe *taqiyya* strain on intra-Shiʿi witnesses:** Al-Ṭūsī's *taqiyya* explanation (`موافقة للعامة`, `10083` 2:351) struggles against `tahdhib-2261` / `istibsar-1409` (*ṣaḥīḥ* via al-Ḥārith b. al-Mughīra) and `tahdhib-2260` / `istibsar-1408` (Abū Bakr al-Ḥaḍramī), where Shiʿi companions privately ask about Maghrib without mentioning the Prophet or Sunni reports and al-Ṣādiq volunteers the Prophet's *sahw* as legal precedent, as well as against `alkafi-5169` / `faqih-1031`, which articulate a distinctly theological *ishāʾ* rationale absent from standard Sunni *Dhū al-Yadayn* versions.
  2. **Near-empty primary hadith support:** In 45 chained books, only `tahdhib-2990` supports denial — and its text (`لا ولا يسجدهما فقيه`) places the Prophet in the same functional class as a fallible jurist (`فقيه`).
  3. **Boundary problem on *tanfīr*:** Once *tanfīr* relies on ordinary human custom (`العادات`, `10431` 1:4), critics note that al-Mufīd himself permits prophetic sleep past Fajr (`15202` 1:28), raising the question of whether *tanfīr* cleanly separates involuntary sleep from divinely orchestrated pedagogical *ishāʾ* (`12023` 1:340).

### 5.2 Model 2 — Corrective Infallibility (Momentary Lapse Permitted, Enduring Legal Error Prevented)
- **Conceptual position:** A momentary human lapse in non-revelatory ritual execution can occur, provided immediate divine or prophetic rectification occurs before the ritual concludes so no false ruling is ever enacted or left standing as permanent *sharīʿa*.
- **Steelman:** Preserves the plain *ṣaḥīḥ* reading of the Imāmī and Sunni *Dhū al-Yadayn* reports (`alkafi-5164`, `tahdhib-2261`, `tahdhib-2970`) without requiring a special miraculous intervention (`إسهاء`) or dismissing convergent chains as *taqiyya*, while still guaranteeing that the final binding *sharīʿa* remains error-free (matching the Prophet's immediate correction and completion to four rakʿas).
- **Stress-test:**
  1. **Epistemic undetectable-lapse problem:** In the *Dhū al-Yadayn* narrative, correction is triggered only because a bystander spoke up and the congregation corroborated him (`أتقولون مثل قوله؟ قالوا: نعم`). Critics ask: what guarantees that no lapse occurred in private or went unnoticed by bystanders?
  2. **Vulnerable to al-Murtaḍā's *tanfīr* (`10431` 1:5–6) & al-Mufīd's cognitive-defect critique (`15202` 1:28):** A natural human forgetfulness (`سهو`) that requires external bystander correction directly triggers the *tanfīr* objection regarding serenity in Prophetic cognitive precision, and lacks the divine-benefit (*maṣlaḥa*) defence cited by `جماعة من المحققين` (`12023` 1:340).

### 5.3 Model 3 — Divine *Ishāʾ* (Divinely Induced Pedagogical Forgetfulness in Shared Worship)
- **Primary exponents:** Ibn al-Walīd (d. 343 AH), al-Ṣadūq (`11021` 1:359–360), the `أنساه` / `أسهاه` hadith stratum (`alkafi-5169`, `faqih-1031`, `alkafi-5166`), and the 6th-century `جماعة من المحققين` recorded in al-Ṭabrisī (`12023` 1:340).
- **Steelman:**
  1. **Textual fidelity:** Accommodates the *ṣaḥīḥ* Imāmī chains (`alkafi-5169`, `tahdhib-2261`, `tahdhib-2970`, `alkafi-5164`) at face value without invoking strained *taqiyya* explanations on private Shiʿi inquiries.
  2. **Theological containment of *tanfīr*:** Because the event is attributed directly to an intentional divine act (`سهوه من الله ... رحمة للأمة`) serving two explicit *maṣāliḥ* — refuting *ghulūw* (showing creaturehood) and teaching the *umma* how to repair broken prayer without shame — `جماعة من المحققين` (`12023` 1:340) argue it produces no cognitive *tanfīr* and implies zero vulnerability to accidental lapse in revelation (`التبليغ`).
  3. **Canonical stability:** Preserves the authority of the core Imāmī hadith corpus against the risk al-Ṣadūq flags (`11021` 1:360): rejecting convergent *ṣaḥīḥ* reports on speculative *kalām* grounds threatens the broader jurisprudential canon.
- **Stress-test:**
  1. **Al-Mufīd's `عبادة مشتركة` *reductio* (`15202` 1:29):** If God may induce forgetfulness in a shared ritual act for creaturehood and legal pedagogy, the principle itself lacks an internal stop-rule excluding divinely induced forgetfulness in fasting, zakāh, ḥajj, or dietary prohibitions unless an *ad hoc* restriction is added.
  2. **Al-Mufīd's Q 16:99 critique (`15202` 1:30):** Al-Ṣadūq's secondary claim that ordinary human *sahw* comes from Satan (who has authority only over his allies) is over-broad and textually vulnerable under Q 16:99.
  3. **Internal textual tension within pro-*sahw* reports:** Only Group A1 (`alkafi-5169`, `faqih-1031`) and weak A7 (`alkafi-5166`) mention divine *ishāʾ*; Groups A2, A3, A4, A5, and A6 simply state `سها` / `انصرف`, raising the historical-critical question of whether *ishāʾ* is an early theological harmonisation layered onto an older bare-*sahw* tradition.

### 5.4 Irreducible Starting Axioms Table

| Irreducible Axis | Priority A — Rational-Epistemic *Kalām* Priority (Model 1) | Priority B — Hadith-Preservation & *Maṣlaḥa* Priority (Models 2–3) |
|---|---|---|
| **Epistemic threshold for creed** | Rational certainty (`يقين`) governs; solitary reports (`أخبار الآحاد`) yield only `ظن` and cannot establish a prophetic defect (`15202` 1:21–22). | Convergent *ṣaḥīḥ* chains across independent Kūfan companions constitute binding religious evidence (`11021` 1:360). |
| **Nature of public Prophetic ritual** | Inseparable from legislative communication (`قدوة`); any lapse in `عبادة مشتركة` threatens trust in *sharīʿa* (`15202` 1:29; `71402` 1:350). | Separable from `التبليغ` (`عبادة مشتركة` vs. `عبادة مخصوصة`); when immediately corrected or divinely purposed (`إسهاء`), it enacts rather than undermines *sharīʿa* (`11021` 1:359; `12023` 1:340). |
| **Scope of *tanfīr*** | Any cognitive lapse lowers `سكون النفس` below perfection (`10431` 1:5–6) and is excluded by the miracle's evidentiary purpose. | Divinely purposed pedagogical *ishāʾ* carries a compensating *maṣlaḥa* (refuting *ghulūw*, relieving communal distress) and therefore causes no net *tanfīr* (`12023` 1:340). |
| **Treatment of conflicting *ṣaḥīḥ* reports** | Subordinated via *taqiyya* (`10083` 2:351), internal-contradiction critique (`15202` 1:23–24), or rational exclusion (`11002` 1:371). | Preserved as normative historical/legal testimony; lone counter-report `tahdhib-2990` read narrowly as juristic prayer mastery (`فقيه`). |

---

## 6. Protocol Synthesis: Conflict Taxonomy & 4-Level Separation

### 6.1 Mandatory 4-Way Conflict Taxonomy

| Tension / Clash | Protocol Tag | Exact Classification & Required Extra Premise |
|---|---|---|
| **Ibn al-Walīd / al-Ṣadūq (`11021` 1:360: denying *sahw* is the first step of *ghulūw*) vs. al-Mufīd (`15141` 1:135; `15202` 1:30: affirming *sahw* is *taqṣīr* / error)** | **`tanaqud` (تناقض)** | Strict logical contradiction: `P` (prophetic *sahw* occurred in prayer and denying it is *ghulūw*) and `¬P` (prophetic *sahw* cannot occur and affirming it is *taqṣīr*) cannot both hold in the same respect. |
| **Pro-*sahw* traditions (`alkafi-5169`, `alkafi-5164`, `tahdhib-2261`, `tahdhib-2970`, `faqih-1031`) vs. `tahdhib-2990` (`هل سجد رسول الله سجدتي السهو قط؟ فقال: لا ولا يسجدهما فقيه`)** | **`taarud_zahiri` (تعارض ظاهري)** *(partially `tanaqud` on the act of prostration)* | Strictly `tanaqud` on whether the Prophet performed `سجدتي السهو` (`alkafi-5169` & `5164` affirm; `tahdhib-2990` denies). Reconcilable only via an explicit extra premise: (a) al-Ṭūsī's *taqiyya* premise (`10083` 2:351), (b) distinguishing `سجدتا السهو` for doubt vs. prostrations specifically for speech (`لمكان الكلام`, `alkafi-5169`), or (c) discounting one side's historical attribution. |
| **Bare `سها` (`alkafi-5164`, `tahdhib-2260`, `tahdhib-2261`) vs. divine *ishāʾ* (`alkafi-5169` `أنساه`; `faqih-1031` `أسهاه`; `alkafi-5166` `أراد الله أن يفقههم`)** | **`ikhtilaf` (اختلاف) + `taarud_zahiri` (تعارض ظاهري)** | Wording and theological-causality difference across witnesses: five companion groups transmit bare `سها` / `انصرف`, while Saʿīd al-Aʿraj and al-Ḥasan b. Ṣadaqa explicitly supply divine causality (`أنساه` / `أسهاه`). |
| **al-Ṣadūq's `al-Iʿtiqādāt` (`71470` 1:96: sinlessness/perfection) vs. al-Ṣadūq's `al-Faqīh` (`11021` 1:359–360: divine *ishāʾ* in prayer)** | **`adam_mulazama` (عدم الملازمة)** | Non-entailment under Qum's premises: sinlessness and infallibility in `التبليغ` do not logically preclude divinely caused *ishāʾ* in `عبادة مشتركة` unless one supplies the Baghdad premise that any ritual lapse undermines *tablīgh* or induces *tanfīr*. |
| **Sound 2nd–4th c. Imāmī chains (`alkafi-5169`, `tahdhib-2261`) vs. 1st-century historicity of the *Dhū al-Yadayn* episode** | **`adam_mulazama` (عدم الملازمة)** | Level 2 (sound Imāmī transmission) does not automatically settle Level 4 (1st-century historical fact), given the internal textual divergences noted by al-Mufīd (`15202` 1:22–24, 31–32) and the biographical crux over Dhū al-Shimālayn's death at Badr (`11021` 1:358–360 apparatus). |

### 6.2 Mandatory 4-Level Evidential Separation

1. **Level 1 — Historical Circulation in Early Books:** Clearly established that **14** Four Books pro-*sahw* witnesses across **7** immediate companion endpoints (**6** disjoint from Samāʿa) circulated in 3rd–4th century Kūfan/Qummī *uṣūl* entering *al-Kāfī*, *al-Faqīh*, *Tahdhīb*, and *Istibṣār*. Conversely, **1** anti-*sahw* witness (`tahdhib-2990`) survives in the 45 chained books (first extant in *Tahdhīb*, d. 460 AH). Simultaneously, al-Ṣadūq (`11021` 1:359) proves that theological denial of *sahw* already circulated among an Imāmī faction in the early 4th century AH prior to Baghdad's systematisation.
2. **Level 2 — Attribution to the Named Imams:**
   - *Strict al-Khūʾī individual tawthīq:* Pro-*sahw* holds multiple unbroken *ṣaḥīḥ*/*muwaththaq* routes (`alkafi-5169`, `tahdhib-2261`/`istibsar-1409`, `tahdhib-2970`, `alkafi-5164`, plus `faqih-1031` with `الرباطي` caveat). Anti-*sahw* holds **1** *muwaththaq* back-reference/Mashyakha route (`tahdhib-2990`, Faṭḥī `عبد الله بن بكير` + `أحمد بن محمد` homonym).
   - *Akhbārī qarāʾin:* Strongly favours pro-*sahw* circulation across all Four Books and multiple Kūfan transmitters.
   - *Baghdad solitary-report scepticism (`15202` 1:21–22; `10431`):* Disqualifies solitary reports on both sides from establishing creedal *yaqīn*.
   - *Non-circular historical-critical convergence:* **6** Samāʿa-disjoint companion endpoints + unprompted intra-Shiʿi legal citations (`tahdhib-2261`, `tahdhib-2260`) strongly indicate that 2nd-century Kūfan Imāmī circles around al-Ṣādiq transmitted and relied upon the Prophet's two-rakʿa *sahw* as legal precedent.
3. **Level 3 — Intended Meaning (*Sahw* vs. Divine *Ishāʾ* vs. *Taqiyya*):** Pro-*sahw* texts divide into bare *sahw* (`alkafi-5164`, `tahdhib-2260`, `tahdhib-2261`, `tahdhib-2970`, `tahdhib-2971`) and explicit divine *ishāʾ* (`alkafi-5169`, `faqih-1031`, `alkafi-5166`). Al-Ṭūsī's *taqiyya* reading fits neither unprompted private Shiʿi inquiries (`tahdhib-2261`) nor the *ishāʾ* theological rationale (`alkafi-5169`). Conversely, `tahdhib-2990` (`لا ولا يسجدهما فقيه`) reads most naturally as a legal statement about juristic prayer mastery rather than metaphysical *ʿiṣma*.
4. **Level 4 — Actual Historical / Theological Reality:** Not settled by chain verification alone; depends directly on the irreducible axioms in §5.4 (rational-epistemic *kalām* priority vs. hadith-preservation priority) and independent 1st-century historical evaluation of the *Dhū al-Yadayn* variants.

---

## 7. Evidence Ledger

| Category | Verified Findings (Tool-Grounded) |
|---|---|
| **(a) Textually & historically solid across all lenses** | (1) Exact deterministic ledger: **14** Four Books pro-*sahw* witnesses (**7** distinct endpoints; **6** disjoint from dual-role `person:5521` Samāʿa b. Mihrān) vs. **1** anti-*sahw* witness (`tahdhib-2990`, **1** endpoint `surface:زرارة`). (2) Multiple pro-*sahw* routes pass strict individual *tawthīq* (`alkafi-5169`, `tahdhib-2261`/`istibsar-1409`, `tahdhib-2970`, `alkafi-5164`). (3) Early 4th-century Imāmīs were already divided (`11021` 1:359): Ibn al-Walīd & al-Ṣadūq affirmed divine *ishāʾ* and labelled denial *ghulūw*; contemporary opponents already argued the *tablīgh* inference. (4) In the 5th century AH, al-Mufīd (`15202`, `15141`, `15133`), al-Murtaḍā (`10431`, `15171`), and al-Ṭūsī (`10083`, `11002`, `86469`) systematised the rationalist denial (solitary-report *ẓann*, `قدوة` / `عبادة مشتركة` *reductio*, `النوم` vs. `السهو`, *tanfīr* as diminished `سكون النفس`) and established it as dominant, while a minority (`جماعة من المحققين`, `12023` 1:340) persisted into the 6th century AH. |
| **(b) Collapses or depends entirely on one starting axiom** | (1) Any claim that "early Imāmī hadith uniformly denies *sahw al-nabī*" is refuted by the 14:1 Four Books ledger and the *faqīh* wording of `tahdhib-2990`. (2) Any claim that "Baghdad invented the denial of *sahw* out of thin air" is refuted by al-Ṣadūq's own report of pre-existing *tablīgh*-based deniers (`11021` 1:359). (3) Treating Najāshī `14028` 1:74 #178 as causal proof that Najāshī equated *nafy al-sahw* with *ghulūw* is unsupported (uncorrected text + co-occurrence only). (4) Choosing between Model 1 (Absolute Infallibility) and Model 3 (Divine *Ishāʾ*) cannot be resolved mechanically by chains alone; it reduces to the irreducible axioms in §5.4. |
| **(c) Strictly corpus-scoped absences** | Within the ingested editions in `eshia_research.db`: `10431` (*Tanzīh al-Anbiyāʾ*, 188p) has `0` hits for `ذو اليدين` / `ذو الشمالين`; `ab:3087` primary text (673p), `ab:9347` (162p), `ab:9461` (311p), `10040` (112p), and `27782` (593p) contain no direct discussion of *sahw al-nabī* in prayer. |
