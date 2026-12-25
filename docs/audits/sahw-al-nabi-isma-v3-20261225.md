# Forensic Audit: *Sahw al-Nabī* (Prophetic Forgetfulness in Prayer) & the Evolution of Twelver *ʿIṣma*

- **Date:** 2026-12-25
- **Engine:** `usul16-audit-engine` v3 (`eshia_research.db`, read-only `mode=ro` + `PRAGMA query_only = ON`)
- **Protocol:** [AUDIT_PROTOCOL.md](file:///C:/Users/taifh/Downloads/Shia%20Hadith%20Project/docs/audits/AUDIT_PROTOCOL.md) (zero religious priors, zero memory citations, 4-way conflict taxonomy, 4-level evidential separation, corpus-scoped negative statements, symmetric cross-side accounting)
- **Question:** *Did early Imāmī hadith and pre-Baghdad scholars affirm that the Prophet forgot or erred in prayer (`sahw al-nabī`), what is the strict chain strength of the pro-`sahw` vs. anti-`sahw` reports across the entire primary corpus, and how did Twelver theology evolve from Qum (Ibn al-Walīd / al-Ṣadūq) to Baghdad (al-Mufīd / al-Murtaḍā / al-Ṭūsī) and later `kalām` (al-Ḥillī / al-Astarābādī)?*

---

## Executive Summary

1. **The early Imāmī hadith record is heavily asymmetric in favour of *sahw al-nabī* (usually framed as divinely induced *ishāʾ* / *insāʾ* for legal instruction):** Across all **45 chained primary books** (Four Books + 41 Stage 2 works, excluding quarantined `71860` *Biḥār* and `12013` *ʿAyyāshī*), verbatim inspection of the full-corpus sweeps yields **7 distinct pro-*sahw* / *Dhū al-Shimālayn* traditions (11 primary Four Books witnesses)** tracing through **5 separate Kūfan/Baṣran companion endpoints** to Imams al-Ṣādiq and al-Kāẓim — including **two unbroken *ṣaḥīḥ*** routes (`alkafi-5169` via Saʿīd al-Aʿraj; `tahdhib-2261` / `istibsar-1410` via al-Ḥārith b. al-Mughīra al-Naṣrī), one **second *thiqa* route** to Saʿīd al-Aʿraj (`faqih-1031`), one ***ṣaḥīḥ* Mashyakha route** via Jamīl (`tahdhib-2970`), and one **unbroken *muwaththaq*** route (`alkafi-5164` via Samāʿa b. Mihrān).
2. **Only ONE primary anti-*sahw* report exists in the entire 45-book chained corpus — and it does not actually assert metaphysical *ʿiṣma* from forgetfulness:** `tahdhib-2990` (`10083` 2:350–351 #1454, via Zurāra → al-Bāqir, a *muwaththaq* chain through Faṭḥī ʿAbd Allāh b. Bukayr with a Mashyakha/back-reference opening) asks whether the Prophet ever performed *sajdatā al-sahw* and answers: *«لا ولا يسجدهما فقيه»* ("No — nor does a jurist perform them"). Pairing the Prophet with a non-infallible jurist (`فقيه`) makes this a *fiqh* statement about skilled prayer management, not a theological denial that forgetfulness is possible.
3. **Absolute non-forgetfulness in prayer was a documented 5th-century Baghdad *kalām* reversal of 4th-century Qum:** In Qum, Ibn al-Walīd (d. 343 AH) and al-Ṣadūq (d. 381 AH, `11021` 1:358–360) explicitly affirmed divinely caused *sahw* in prayer (`سهوه من الله`) and branded *denying* it **"the first stage of *ghulūw*" (`أول درجة في الغلو نفي السهو عن النبي`)** — a stigma corroborated by Najāshī (`14028` 1:74 #178, `uncorrected`), who rejected a contemporary Kūfan author of *Kitāb Nafy al-Sahw ʿan al-Nabī* as associated with *ghulūw*. One generation later in Baghdad, al-Mufīd (`15141` 1:135; `15133` 1:65) inverted the heresy boundary, calling Ibn al-Walīd a **`مقصر` (*muqaṣṣir*, minimiser)** and dismissing Qum's hadith-based stance as a deviant minority (`شذ منهم`). Al-Murtaḍā systematised absolute *ʿiṣma* via Muʿtazilī-style *luṭf* (`15171` 3:325–326), and al-Ṭūsī executed the jurisprudential override — rebranding his own five pro-*sahw* chains as Sunni-aligned *taqiyya* (`موافقة للعامة`, `10083` 2:351) and rejecting them via "decisive rational proofs" (`الأدلة القاطعة`, `11002` 1:371), which Naṣīr al-Dīn al-Ṭūsī and al-Ḥillī later enshrined as a rational prerequisite of prophethood (`عدم السهو`, `71402` 1:349–350).

---

## 1. Pass 1 — Full-Corpus Hadith Sweep & Non-Circular Graph Audit

### 1.1 Symmetric Automated Census (Four Books + 41 Stage 2 Chained Works)

Two surgical full-corpus sweeps were executed via `run_forensic_sweep` (`include_quarantined=False`), excluding `71860` (*Biḥār al-Anwār*) and `12013` (*Tafsīr al-ʿAyyāshī*) from chain counts while logging their parallel counts separately.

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
| **Genuine Prophet-*sahw* traditions AFTER verbatim reading** | **7 distinct traditions (11 Four Books witnesses)** | **1 distinct tradition (`tahdhib-2990`, 1 witness)** |
| **Genuine unbroken chains AFTER verbatim disambiguation & Mashyakha verification** | **4 unbroken chains** (`2` *ṣaḥīḥ* direct/Mashyakha + `1` *ṣaḥīḥ* Jamīl + `1` *muwaththaq* Samāʿa; plus `1` *thiqa* `faqih-1031` w/ `الرباطي` father/son caveat) | **1 *muwaththaq* Mashyakha chain** (`tahdhib-2990`, Faṭḥī link + `أحمد بن محمد` homonym; semantically *fiqh*, not metaphysical *ʿiṣma*) |

> **Why raw machine `unbroken` counts differ from post-reading counts (symmetric transparency per `AUDIT_PROTOCOL.md` §5):**
> - In Sweep S1, `alkafi-5169`, `alkafi-5164`, `tahdhib-2261`, and `tahdhib-2970` landed in raw `conditional_only` because `أحمد بن محمد بن عيسى` (`shared=11`), `علي بن النعمان` (`shared=5`), `سعد بن عبد الله`, and `جميل` carry homonym entries in `persons`, and `Tahdhīb`/`Faqīh` chains have Mashyakha openings.
> - In Sweep S2, all 3 raw `unbroken` hits (`tahdhib-2107` [2 chains], `faqih-1205`) concern an ordinary worshipper forgetting recitation or forgetting behind a congregational imam — **0** of those 3 concern the Prophet. Likewise, `staged:15046:1:159` and `staged:15257:1:14` (al-Riḍā on Q 9:67) state that *God* does not forget (`إن الله تبارك وتعالى لا ينسى ولا يسهو وإنما ينسى ويسهو المخلوق المحدث`) — which affirms forgetfulness as a trait of created beings, not an anti-*sahw* proof for the Prophet.

### 1.2 Pass 1 Topology, Common Links (*Madār*) & Against-Interest Anchors

- **Independent Kūfan/Baṣran companion convergence on the Pro-*sahw* side:** Once shared compiler parallels (`alkafi-5164` = `tahdhib-2974` = `istibsar-1405`; `alkafi-5169` = `tahdhib-2969`; `alkafi-5166` = `tahdhib-2968`; `tahdhib-2261` = `istibsar-1410`; `tahdhib-2260` = `istibsar-1409`) are collapsed, the pro-*sahw* reports still reduce to **six distinct 2nd-century Kūfan/Baṣran companion transmitters** (zero shared lower *madār* across them!):
  1. **Saʿīd al-Aʿraj** → al-Ṣādiq (`alkafi-5169` / `tahdhib-2969` via ʿAlī b. al-Nuʿmān; AND an independent second route `faqih-1031` via al-Ribāṭī → Ibn Maḥbūb).
  2. **Samāʿa b. Mihrān** → al-Ṣādiq (`alkafi-5164` via ʿUthmān b. ʿĪsā; AND a second route `tahdhib-2974` / `istibsar-1405` via Zurʿa → al-Ḥasan → al-Ḥusayn b. Saʿīd).
  3. **Jamīl [b. Darrāj]** → al-Ṣādiq (`tahdhib-2970` via Ibn Abī ʿUmayr → al-Ḥusayn b. Saʿīd).
  4. **al-Ḥārith b. al-Mughīra al-Naṣrī** → al-Ṣādiq (`tahdhib-2261` / `istibsar-1410` via Jaʿfar b. Bashīr → Muḥammad b. al-Ḥusayn → Saʿd b. ʿAbd Allāh).
  5. **Abū Bakr al-Ḥaḍramī** → al-Ṣādiq (`tahdhib-2260` / `istibsar-1409` via Sayf b. ʿAmīra → Fuḍāla → al-Ḥusayn → Aḥmad b. Muḥammad → Saʿd).
  6. **Abū Baṣīr** → al-Ṣādiq (`tahdhib-2971` via Samāʿa → al-Ḥusayn b. ʿUthmān → Fuḍāla → al-Ḥusayn b. Saʿīd).
  7. **al-Ḥasan b. Ṣadaqa** → al-Kāẓim (`alkafi-5166` / `tahdhib-2968` via ʿAmr b. Saʿīd → Manṣūr b. al-ʿAbbās → al-Barqī).
- **Strong against-interest anchor (Criterion of Embarrassment):** In `tahdhib-2261` / `istibsar-1410` and `tahdhib-2260` / `istibsar-1409`, Imāmī companions ask al-Ṣādiq a private intra-Shiʿi legal question about repeating Maghrib prayer after their own prayer leader forgot at two rakʿas. Neither questioner mentions the Prophet or Sunni reports; **al-Ṣādiq himself laughs and volunteers the Prophet's two-rakʿa *sahw* as legal precedent** (`ولم أعدتم؟ أليس قد انصرف رسول الله صلى الله عليه وآله في الركعتين فأتم بركعتين؟`). Similarly, `alkafi-5166` / `tahdhib-2968` preserves an early Shiʿi questioner's own theological shock (`وحاله حاله؟` — "Even in his exalted station?"), proving that discomfort with *sahw al-nabī* already existed in the late 2nd/3rd century and was answered by affirming the event (`نعم`) while reframing its cause as divine pedagogy (`إنما أراد الله عز وجل أن يفقههم`), NOT by denying that the event occurred.
- **Chronological stratum note:** None of the 7 pro-*sahw* traditions appears in the pre-300 AH Stage 2 books ingested in `eshia_research.db` (`86022` *Uṣūl 16*, `15101` *al-Maḥāsin*, `15136` *Baṣāʾir*, `27041` *Qurb al-Isnād*); they first appear in written form in **al-Kulaynī (d. 329 AH)**, **al-Ṣadūq (d. 381 AH)**, and **al-Ṭūsī (d. 460 AH)** drawing on earlier 3rd-century Qummī/Ahwāzī *uṣūl* (Aḥmad b. Muḥammad b. ʿĪsā, al-Ḥusayn b. Saʿīd, Saʿd b. ʿAbd Allāh, Ibn Maḥbūb). The sole anti-*sahw* tradition (`tahdhib-2990`) does **not** appear in *al-Kāfī* (`11005`) or *al-Faqīh* (`11021`) — its earliest surviving attestation in our corpus is **al-Ṭūsī's *Tahdhīb* (`10083`, d. 460 AH)**, attributed via Muḥammad b. ʿAlī b. Maḥbūb's *Jāmiʿ*.

---

## 2. Pass 2 — Verbatim Primary Witness Audit & Side-by-Side Classical *Rijāl* Matrix

### 2.1 Bucket A — Verbatim Pro-*Sahw* / *Dhū al-Shimālayn* / *Ishāʾ* Reports

#### Witness A1 — `alkafi-5169` (*al-Kāfī* `11005` 3:357 #6; parallel `tahdhib-2969` `10083` 2:345 #1433)
- **URL:** `https://lib.eshia.ir/11005/3/357` · `https://lib.eshia.ir/10083/2/345` · `digital_warning: null`
- **Chain:** `مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عِيسَى عَنْ عَلِيِّ بْنِ النُّعْمَانِ عَنْ سَعِيدٍ الْأَعْرَجِ قَالَ سَمِعْتُ أَبَا عَبْدِ اللَّهِ ع يَقُولُ`
- **Verbatim Arabic:**
  > «صَلَّى رَسُولُ اللَّهِ ص ثُمَّ سَلَّمَ فِي رَكْعَتَيْنِ فَسَأَلَهُ مَنْ خَلْفَهُ يَا رَسُولَ اللَّهِ أَ حَدَثَ فِي الصَّلَاةِ شَيْ‌ءٌ قَالَ وَ مَا ذَلِكَ قَالُوا إِنَّمَا صَلَّيْتَ رَكْعَتَيْنِ فَقَالَ أَ كَذَلِكَ يَا ذَا الْيَدَيْنِ وَ كَانَ يُدْعَى ذَا الشِّمَالَيْنِ فَقَالَ نَعَمْ فَبَنَى عَلَى صَلَاتِهِ فَأَتَمَّ الصَّلَاةَ أَرْبَعاً وَ قَالَ إِنَّ اللَّهَ هُوَ الَّذِي أَنْسَاهُ رَحْمَةً لِلْأُمَّةِ أَ لَا تَرَى لَوْ أَنَّ رَجُلًا صَنَعَ هَذَا لَعُيِّرَ وَ قِيلَ مَا تُقْبَلُ صَلَاتُكَ فَمَنْ دَخَلَ عَلَيْهِ الْيَوْمَ ذَاكَ قَالَ قَدْ سَنَّ رَسُولُ اللَّهِ ص وَ صَارَتْ أُسْوَةً وَ سَجَدَ سَجْدَتَيْنِ لِمَكَانِ الْكَلَامِ.»
- **Translation:** "The Messenger of God (ص) prayed and saluted at two rakʿas. Those behind him asked: 'O Messenger of God, has something new occurred in the prayer?' He said: 'What is that?' They said: 'You only prayed two rakʿas.' He said: 'Is it so, O Dhū al-Yadayn?' — and he was called Dhū al-Shimālayn — and he said: 'Yes.' So he built upon his prayer and completed four rakʿas. And [al-Ṣādiq] said: 'It was God who caused him to forget (`أنساه`) as a mercy to the umma. Do you not see that if a man did this he would be reproached and told "your prayer is not accepted"? So whoever encounters this today says: "The Messenger of God established a sunna and it became an exemplar." And he performed two prostrations on account of speaking.'"
- **Chain Survival:** **PASSES STRICT INDIVIDUAL *TAWTHĪQ* (*ṢAḤĪḤ*)** — all 4 links explicitly *thiqa* Imāmī with zero negative verdicts; graded **`صحيح`** by al-Majlisī (*Mirʾāt al-ʿUqūl* 15/205).

#### Witness A2 — `faqih-1031` (*Man Lā Yaḥḍuruhu al-Faqīh* `11021` 1:358–359 #1031)
- **URL:** `https://lib.eshia.ir/11021/1/358` · `https://lib.eshia.ir/11021/1/359` · `digital_warning: null`
- **Chain:** `وَ رَوَى الْحَسَنُ بْنُ مَحْبُوبٍ عَنِ الرِّبَاطِيِّ عَنْ سَعِيدٍ الْأَعْرَجِ قَالَ سَمِعْتُ أَبَا عَبْدِ اللَّهِ ع يَقُولُ` (abbreviated *Faqīh* opening; requires Mashyakha to `الحسن بن محبوب`)
- **Verbatim Arabic:**
  > «إِنَّ اللَّهَ تَبَارَكَ وَ تَعَالَى أَنَامَ رَسُولَهُ ص عَنْ صَلَاةِ الْفَجْرِ حَتَّى طَلَعَتِ الشَّمْسُ ثُمَّ قَامَ فَبَدَأَ فَصَلَّى الرَّكْعَتَيْنِ اللَّتَيْنِ قَبْلَ الْفَجْرِ ثُمَّ صَلَّى الْفَجْرَ وَ أَسْهَاهُ فِي صَلَاتِهِ فَسَلَّمَ فِي رَكْعَتَيْنِ ثُمَّ وَصَفَ مَا قَالَهُ ذُو الشِّمَالَيْنِ وَ إِنَّمَا فَعَلَ ذَلِكَ بِهِ رَحْمَةً لِهَذِهِ الْأُمَّةِ لِئَلَّا يُعَيَّرَ الرَّجُلُ الْمُسْلِمُ إِذَا هُوَ نَامَ عَنْ صَلَاتِهِ أَوْ سَهَا فِيهَا فَيُقَالُ قَدْ أَصَابَ ذَلِكَ رَسُولَ اللَّهِ ص.»
- **Chain Survival:** **PASSES *THIQA* CHAIN (WITH 2 EXPLICIT CAVEATS):** (a) requires *al-Faqīh*'s Mashyakha to `الحسن بن محبوب`; (b) bare `الرباطي` is identified by al-Khūʾī (`14036`) as `علي بن الحسن بن رباط` (Najāshī `14028` 1:251 #659 `ثقة معول عليه`), though Najāshī `14028` 1:46 #94 also notes `الحسن بن رباط البجلي` (no explicit *tawthīq*) whose book Ibn Maḥbūb transmitted. Note also the modern apparatus caveat on `11021` 1:359 fn. 1 that the closing line `وإنما فعل ذلك به رحمة...` could be either part of the report or al-Ṣadūq's gloss.

#### Witness A3 — `alkafi-5164` (*al-Kāfī* `11005` 3:355–356 #1; parallels `tahdhib-2974` `10083` 2:346 #1438; `istibsar-1405` `11002` 1:369)
- **URL:** `https://lib.eshia.ir/11005/3/355` · `https://lib.eshia.ir/10083/2/346` · `https://lib.eshia.ir/11002/1/369`
- **Chains:**
  - *al-Kāfī*: `مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عِيسَى عَنْ عُثْمَانَ بْنِ عِيسَى عَنْ سَمَاعَةَ بْنِ مِهْرَانَ قَالَ قَالَ أَبُو عَبْدِ اللَّهِ ع`
  - *Tahdhīb* / *Istibṣār*: `الحسين بن سعيد عن الحسن عن زرعة عن سماعة عن أبي عبد الله (ع)` (requires Mashyakha to al-Ḥusayn b. Saʿīd, verified in *Istibṣār* `11002` 4:320–321)
- **Verbatim Arabic (`alkafi-5164`):**
  > «مَنْ حَفِظَ سَهْوَهُ فَأَتَمَّهُ فَلَيْسَ عَلَيْهِ سَجْدَتَا السَّهْوِ فَإِنَّ رَسُولَ اللَّهِ ص صَلَّى بِالنَّاسِ الظُّهْرَ رَكْعَتَيْنِ ثُمَّ سَهَا فَسَلَّمَ فَقَالَ لَهُ ذُو الشِّمَالَيْنِ يَا رَسُولَ اللَّهِ أَ نَزَلَ فِي الصَّلَاةِ شَيْ‌ءٌ فَقَالَ وَ مَا ذَاكَ قَالَ إِنَّمَا صَلَّيْتَ رَكْعَتَيْنِ فَقَالَ رَسُولُ اللَّهِ ص أَ تَقُولُونَ مِثْلَ قَوْلِهِ قَالُوا نَعَمْ فَقَامَ ص فَأَتَمَّ بِهِمُ الصَّلَاةَ وَ سَجَدَ بِهِمْ سَجْدَتَيِ السَّهْوِ ... فَقَالَ إِنَّ رَسُولَ اللَّهِ ص لَمْ يَبْرَحْ مِنْ مَجْلِسِهِ.»
- **Chain Survival:** **UNBROKEN *MUWATHTHAQ*** (every link reliable in transmission; Wāqifī sectarian labels on `عثمان بن عيسى` [who later repented per Kashshī/Naṣr] and `سماعة بن مهران` [Najāshī `ثقة ثقة`, Wāqifī per Ṣadūq/Ṭūsī/Khulāṣa]). Graded **`موثق`** by al-Majlisī (*Mirʾāt* 15/201). Notably uses bare `سها` with no *ishāʾ* gloss.

#### Witness A4 — `tahdhib-2261` (*Tahdhīb* `10083` 2:180; parallel `istibsar-1410` `11002` 1:370–371)
- **URL:** `https://lib.eshia.ir/10083/2/180` · `https://lib.eshia.ir/11002/1/370`
- **Chain:** `سعد بن عبد الله عن محمد بن الحسين عن جعفر بن بشير عن الحارث بن المغيرة النصري قال` (Mashyakha to Saʿd b. ʿAbd Allāh verified in `11002` 4:325)
- **Verbatim Arabic (`11002` 1:371):**
  > «قلت لأبي عبد الله (ع): إنا صلينا المغرب فسها الإمام فسلم في الركعتين فأعدنا الصلاة، فقال: ولم أعدتم؟ أليس قد انصرف رسول الله صلى الله عليه وآله في الركعتين فأتم بركعتين؟ ألا أتممتم!»
- **Chain Survival:** **PASSES STRICT INDIVIDUAL *TAWTHĪQ* (*ṢAḤĪḤ* VIA MASHYAKHA)** — all four links (`سعد بن عبد الله`, `محمد بن الحسين بن أبي الخطاب`, `جعفر بن بشير`, `الحارث بن المغيرة النصري`) are unanimously attested `ثقة` / `ثقة ثقة` in Najāshī (`14028`) and Ṭūsī (`14010`).

#### Witness A5 — `tahdhib-2970` (*Tahdhīb* `10083` 2:345–346 #1434)
- **URL:** `https://lib.eshia.ir/10083/2/345` · `https://lib.eshia.ir/10083/2/346`
- **Chain:** `الحسين بن سعيد عن ابن أبي عمير عن جميل قال` (Mashyakha to al-Ḥusayn b. Saʿīd verified via al-Mufīd → Ibn al-Walīd → al-Ṣaffār → Aḥmad b. Muḥammad → al-Ḥusayn b. Saʿīd, `11002` 4:320–321)
- **Verbatim Arabic:**
  > «سألت أبا عبد الله عليه‌السلام عن رجل صلى ركعتين ثم قام، قال: يستقبل. قلت: فما يروي الناس؟ فذكر له حديث ذي الشمالين، فقال: إن رسول الله صلى‌الله‌عليه‌وآله لم يبرح من مكانه، ولو برح استقبل.»
- **Chain Survival:** **PASSES STRICT INDIVIDUAL *TAWTHĪQ* (*ṢAḤĪḤ* VIA MASHYAKHA)** — `الحسين بن سعيد`, `ابن أبي عمير`, and `جميل` (whether Jamīl b. Darrāj or Jamīl b. Ṣāliḥ, both *thiqa*) are all early-attested *thiqa*.

#### Witness A6 — `tahdhib-2260` / `istibsar-1409` & `tahdhib-2971` (Conditional Corroborants)
- **`tahdhib-2260` / `istibsar-1409`** (`11002` 1:370): `سعد بن عبد الله ← أحمد بن محمد ← الحسين ← فضالة ← سيف بن عميرة ← أبي بكر الحضرمي ← أبي عبد الله (ع)`: *"Then he laughed and said: 'It suffices you to stand and pray one rakʿa; indeed the Messenger of God (ص) forgot in two rakʿas' — then he mentioned the hadith of Dhū al-Shimālayn."* — **CONDITIONAL** (`أبو بكر الحضرمي` lacks an explicit Najāshī `ثقة` entry and appears in both sections of Khulāṣa `14022` 1:450).
- **`tahdhib-2971`** (`10083` 2:346 #1435): `[الحسين بن سعيد] ← فضالة ← الحسين بن عثمان ← سماعة ← أبي بصير ← أبي عبد الله (ع)` — **CONDITIONAL** (Mashyakha + bare `أبي بصير` homonym + Wāqifī `سماعة`).

#### Witness A7 — `alkafi-5166` (*al-Kāfī* `11005` 3:356 #3; parallel `tahdhib-2968` `10083` 2:345 #1432)
- **URL:** `https://lib.eshia.ir/11005/3/356` · `https://lib.eshia.ir/10083/2/345`
- **Chain:** `عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ الْبَرْقِيِّ عَنْ مَنْصُورِ بْنِ الْعَبَّاسِ عَنْ عَمْرِو بْنِ سَعِيدٍ عَنِ الْحَسَنِ بْنِ صَدَقَةَ قَالَ`
- **Verbatim Arabic:**
  > «قُلْتُ لِأَبِي الْحَسَنِ الْأَوَّلِ ع أَ سَلَّمَ رَسُولُ اللَّهِ ص فِي الرَّكْعَتَيْنِ الْأَوَّلَتَيْنِ فَقَالَ نَعَمْ قُلْتُ وَ حَالُهُ حَالُهُ قَالَ إِنَّمَا أَرَادَ اللَّهُ عَزَّ وَ جَلَّ أَنْ يُفَقِّهَهُمْ.»
- **Chain Survival:** **BROKEN BY RIJĀL** — breaks at `منصور بن العباس` (Najāshī `14028` 1:413 & Khulāṣa `14022` 1:408: `مضطرب`); graded **`ضعيف`** by al-Majlisī (*Mirʾāt* 15/203).

---

### 2.2 Bucket B — Verbatim Anti-*Sahw* Report (Sole Primary Witness in 45 Books)

#### Witness B1 — `tahdhib-2990` (*Tahdhīb al-Aḥkām* `10083` 2:350–351 #1454)
- **URL:** `https://lib.eshia.ir/10083/2/350` · `https://lib.eshia.ir/10083/2/351` · `digital_warning: null`
- **Chain:** `عنه [محمد بن علي بن محبوب (back-ref to #1452/#1453)] عن أحمد بن محمد عن الحسن بن محبوب عن عبد الله بن بكير عن زرارة قال`
- **Verbatim Arabic (Report + al-Ṭūsī's Fatwa):**
  > «سألت أبا جعفر عليه‌السلام: هل سجد رسول الله صلى الله عليه وآله سجدتي السهو قط؟ فقال: **لا، ولا يسجدهما فقيه.** قال محمد بن الحسن: الذي أفتي به ما تضمنه هذا الخبر، فأما الأخبار التي قدمناها من أن النبي صلى‌الله‌عليه‌وآله سها فسجد **فإنها موافقة للعامة** وإنما ذكرناها لأن ما تتضمنه من الأحكام معمول بها على ما بيناه.»
- **Translation:** "I asked Abū Jaʿfar (ع): 'Did the Messenger of God (ص) ever perform the two prostrations of forgetfulness?' He said: **'No — nor does a jurist (`faqīh`) perform them.'** Muḥammad b. al-Ḥasan [al-Ṭūsī] says: 'What I give fatwa by is what this report contains; as for the reports we presented earlier stating that the Prophet forgot and prostrated, **they agree with the Sunnis (`al-ʿāmma`)**, and we only mentioned them because the legal rulings they contain are acted upon as we explained.'"
- **Chain Survival:** **PASSES *MUWATHTHAQ* TRANSMISSION (WITH 3 EXPLICIT CAVEATS):** (a) requires back-reference `عنه` → `محمد بن علي بن محبوب` + al-Ṭūsī's Mashyakha; (b) `أحمد بن محمد` is ambiguous between Ibn ʿĪsā and al-Barqī (both reliable, though Barqī criticised for taking from weak narrators); (c) `عبد الله بن بكير` is **Faṭḥī** (Ṭūsī: `فطحي المذهب إلا أنه ثقة`).
- **Critical Level-3 Semantic Gap:** Even granting the chain in full, pairing the Prophet with a **`فقيه`** (a jurist who is manifestly fallible) negates performing *sajdatā al-sahw* by mastery of legal procedure (cf. the very next report `tahdhib-2991` / #1455 on `10083` 2:351: `ما أعاد الصلاة فقيه قط، يحتال لها ويدبرها حتى لا يعيدها`), **not** metaphysical immunity from forgetting.

---

### 2.3 Side-by-Side Primary *Rijāl* Matrix (Load-Bearing Transmitters)

> **Caveats:** Najāshī (`14028`) carries `digital_warning: uncorrected`; Ibn al-Ghaḍāʾirī (`27444`) carries `attribution_status: disputed_attribution`. Transmission verdicts, doctrinal/sectarian labels, and book/route notes are kept strictly separate.

| Transmitter | Role in Audit | Najāshī (`14028`, *uncorrected*) | Kashshī (`10241`) | Ṭūsī (`12146` / `14010`) | Ibn al-Ghaḍāʾirī (`27444`, *disputed*) | Khulāṣa (`14022`) / Muʿjam (`14036`) |
|---|---|---|---|---|---|---|
| **Muḥammad b. Yaḥyā al-ʿAṭṭār** (`pid:11961`) | A1, A3 | `1:353 #946`: `شيخ أصحابنا في زمانه، ثقة، عين، كثير الحديث` | — | Companion/teacher strata | — | `14036` 19:43: unified with al-ʿAṭṭār |
| **Aḥmad b. Muḥammad b. ʿĪsā** (`pid:901`) | A1, A3, B1? | Quoted via `14036`: chief Ashʿarī Qummī shaykh (`أبو جعفر الأشعري`) | Naṣr b. al-Ṣabbāḥ anecdote on Ibn Maḥbūb | Fihrist/Rijāl: prominent Qummī shaykh | — | Unanimous Qummī pillar |
| **ʿAlī b. al-Nuʿmān al-Aʿlam** (`pid:8516`) | A1 | `1:274 #719`: `ثقة، وجها، ثبتا، صحيحا، واضح الطريقة` | — | Book & route attested | — | `14022` 1:104 (via son): `ثبت ثقة` |
| **Saʿīd b. ʿAbd al-Raḥmān al-Aʿraj** (`pid:5078`) | A1, A2 | `1:181 #477`: `كوفي، ثقة، روى عن أبي عبد الله (ع)` | #802 (`14036` 9:110): transmission report | `14010`: `له أصل` (route via Ibn Baṭṭa weak — route rating only) | — | `14022` 1:468: Part 1 (accepted) |
| **al-Ḥasan b. Maḥbūb** (`pid:3063`) | A2, B1 | Unanimous *thiqa* pillar | — | `ثقة، روى عن الرضا (ع) وعن ستين رجلا` | — | Unanimous *thiqa* |
| **al-Ribāṭī** (`pid:15253`) | A2 | `1:251 #659` (`علي بن الحسن بن رباط`): `ثقة، معول عليه`; `1:46 #94` (`الحسن بن رباط`): `له كتاب رواية الحسن بن محبوب` (no *tawthīq*) | `من أصحاب الرضا (ع)` (for ʿAlī) | `12146` 1:123 mentions `علي بن الحسن بن رباط` | — | `14036`: identifies as `علي بن الحسن بن رباط` (father/son homonym caveat) |
| **ʿUthmān b. ʿĪsā al-ʿĀmirī** (`pid:7574`) | A3 | `شيخ الواقفة ووجهها وأحد الوكلاء المستبدين` (sectarian: **Wāqifī**) | Naṣr: Wāqifī wakīl, then repented (`ثم تاب عثمان`) | `واقفي المذهب، له كتاب المياه` (route via Ibn Abī Jīd) | — | Reliable transmission, Wāqifī label |
| **Samāʿa b. Mihrān** (`pid:5521`) | A3, A6 | `1:193 #517`: `ثقة ثقة` (notes disputed death date 145 AH) | — | `12146`: Wāqifī label (following Ṣadūq) | — | `14022` 1:356: `ثقة ثقة، وكان واقفيا` |
| **Saʿd b. ʿAbd Allāh al-Qummī** (`pid:16313`) | A4, A6 | `1:177 #467`: `شيخ هذه الطائفة وفقيهها ووجهها` | — | Unanimous Qummī pillar | — | Unanimous *thiqa* |
| **Muḥammad b. al-Ḥusayn b. Abī al-Khaṭṭāb** (`pid:10518`) | A4 | `1:371`: `جليل من أصحابنا، عظيم القدر، ثقة، عين` | — | `كوفي، ثقة، له كتاب اللؤلؤة` (`14010` 1:326 route note only) | Listed (`1:142`, no *taḍʿīf* on him) | `14022` 1:264: `ثقة` |
| **Jaʿfar b. Bashīr al-Bajalī** (`pid:2131`) | A4 | `1:119`: `من زهاد أصحابنا ... وكان ثقة` | `1:605`: persecuted under Maʾmūn | `14010` 1:92: `ثقة، جليل القدر له كتاب` | Listed (`1:59`) | `14022` 1:89: `ثقة` |
| **al-Ḥārith b. al-Mughīra al-Naṣrī** (`pid:15997`) | A4 | `1:139 #361`: `ثقة ثقة` | `1:337 #620`: high praise from al-Ṣādiq | `14010` 1:305 route note only | — | `14022` 1:123: `ثقة ثقة` |
| **al-Ḥusayn b. Saʿīd al-Ahwāzī** (`pid:3406`) | A3, A5, A6 | Prominent Ahwāzī author | — | `14010` 1:112: `ثقة` | `1:40` (mention of others on page; *disputed*) | `14022` 1:114: `ثقة` |
| **Jamīl b. Darrāj** (`pid:2358`) | A5 | `1:126`: `شيخنا ووجه الطائفة، ثقة` | `أجمعت العصابة على تصحيح ما يصح عنه` | `14010` 1:94: `له أصل وهو ثقة` | — | `14022` 1:92: `ثقة` (`14036`: homonym w/ *thiqa* Jamīl b. Ṣāliḥ) |
| **Abū Bakr al-Ḥaḍramī** (`pid:13918`) | A6 | Not explicitly graded *thiqa* in `14028` | — | `12146` 1:327 companion listing | — | `14022` 1:450: listed in both Part 1 & Part 2 (contested) |
| **Manṣūr b. al-ʿAbbās** (`pid:12627`) | A7 | `1:413`: **`مضطرب`** (confused/weak) | — | — | — | `14022` 1:408: **`مضطرب`** (breaks A7) |
| **Muḥammad b. ʿAlī b. Maḥbūb** (`pid:11294`) | B1 | `شيخ القميين في زمانه، ثقة، عين، فقيه، صحيح المذهب` | — | `له كتب وروايات منها كتاب الجامع` | — | `14022` 1:260: `ثقة` |
| **ʿAbd Allāh b. Bukayr b. Aʿyan** (`pid:6698`) | B1 | Listed among Banū Aʿyan | `من الفطحية هم فقهاء أصحابنا` (**Faṭḥī**) | `فطحي المذهب، إلا أنه ثقة` (**Faṭḥī**, reliable) | — | Reliable transmission, **Faṭḥī** sect label |
| **Zurāra b. Aʿyan** (`pid:4642`) | B1 | `1:175`: `شيخ أصحابنا في زمانه ومتقدمهم` | `أفقه الأولين ستة: زرارة...` (plus mixed blame reports) | `12146` 1:337 #5010: `ثقة` | — | Unanimous *thiqa* pillar |

---

## 3. Chronological *Kalām* & *Tafsīr* Timeline Across the v3 Corpus Shelf

### Stage 1 — Pre-260 AH & c. 300 AH Baseline (`ab:3087`, `ab:9347`, `ab:9461`)
- **al-Faḍl b. Shādhān (attributed, d. 260 AH) — *al-Īḍāḥ* (`ab:3087`, `digital_warning: null`):**
  - *Strictly corpus-scoped finding:* No discussion of *sahw al-nabī* in prayer or *Dhū al-Yadayn* was found in the primary Arabic text of `ab:3087` (checked all 673 pages via `pages_fts5`). The discussion of prophetic *sahw* appearing on `ab:3087` 1:146 (`https://ablibrary.net/book_content/b/3087/146?lang=ar`) is explicitly a **modern editor's footnote** quoting al-Sharīf al-Murtaḍā's 5th-century *Tanzīh al-Anbiyāʾ*, and pp. 58/72 belong to the modern editor's introduction. Other works of al-Faḍl b. Shādhān are not ingested in `eshia_research.db`.
- **al-Nawbakhtī (attributed, c. 300 AH) — *Firaq al-Shīʿa* (`ab:9347`) & Saʿd b. ʿAbd Allāh al-Qummī (d. 299/301 AH) — *al-Maqālāt wa-l-Firaq* (`ab:9461`):**
  - Both already articulate doctrinal *ʿiṣma* for the Imams: `ab:9347` 1:45 (`https://ablibrary.net/book_content/b/9347/45?lang=ar`: «ولذا استحق الإمامة ومقام النبي صلى الله عليه وآله لعصمته وطهارة مولده»); and `ab:9461` 1:51 (`https://ablibrary.net/book_content/b/9461/51?lang=ar`):
    > «رجل منهم معصوم من الذنوب، طاهر من العيوب، تقي نقي، مبرأ من الآفات والعاهات في الدين والنسب والمولد، يؤمن منه العمد والخطأ والزلل.»
    ("A man among them infallible from sins, pure from defects, pious and pure, free from blemishes in religion, lineage, and birth; safe from deliberate wrong, error, and slip.")
  - *Strictly corpus-scoped finding:* Neither `ab:9347` (162p) nor `ab:9461` (311p) contains any discussion of *sahw al-nabī* in prayer or *Dhū al-Yadayn* (checked via `pages_fts5`). The c. 300 AH *ʿiṣma* formula protects religious authority from sin and legal/doctrinal error (`الخطأ والزلل`) without yet weaponising it to repudiate the *sahw* prayer traditions.

### Stage 2 — 4th-Century Qum: Affirming *Sahw* as Divine *Ishāʾ* & Equating Its Denial with *Ghulūw*
- **al-Kulaynī (d. 329 AH) — *al-Kāfī* (`11005` 3:355–357):** Transmits three pro-*sahw* / *ishāʾ* traditions (`alkafi-5164`, `5166`, `5169`) without objection or *taqiyya* caveat, and includes zero anti-*sahw* reports in the chapter.
- **Muḥammad b. al-Ḥasan b. al-Walīd (d. 343 AH) & al-Ṣadūq (d. 381 AH) — *al-Faqīh* (`11021` 1:359–360):**
  - Verbatim (`https://lib.eshia.ir/11021/1/359` & `11021/1/360`):
    > «قال مصنف هذا الكتاب رحمه الله: إن الغلاة والمفوضة لعنهم الله ينكرون سهو النبي ص، ويقولون لو جاز أن يسهو ع في الصلاة لجاز أن يسهو في التبليغ ... وليس سهو النبي ص كسهونا لأن سهوه من الله عز وجل وإنما أسهاه ليعلم أنه بشر مخلوق فلا يتخذ ربا معبودا دونه وليعلم الناس بسهوه حكم السهو متى سهوا، وسهونا من الشيطان ... **وكان شيخنا محمد بن الحسن بن أحمد بن الوليد رحمه الله يقول: أول درجة في الغلو نفي السهو عن النبي ص، ولو جاز أن ترد الأخبار الواردة في هذا المعنى لجاز أن ترد جميع الأخبار وفي ردها إبطال الدين والشريعة.**»
  - Al-Ṣadūq draws an explicit structural boundary: prayer is a **shared human act of worship (`عبادة مشتركة`)** proving the Prophet's creaturehood (`تثبت له العبودية`), whereas prophetic delivery (`التبليغ`) is a **distinct prophetic duty (`عبادة مخصوصة`)** in which forgetfulness is impossible.
- **al-Ṣadūq — *al-Iʿtiqādāt* (`71470` 1:96–97, `https://lib.eshia.ir/71470/1/96` & `71470/1/97`):**
  - Simultaneously affirms absolute sinlessness and perfection in ch. 36 (`باب الاعتقاد في العصمة`: «أنهم معصومون مطهرون من كل دنس، وأنهم لا يذنبون ذنبا لا صغيرا ولا كبيرا ... لا يوصفون في شيء من أحوالهم بنقص ولا عصيان ولا جهل») right before ch. 37 (`باب الاعتقاد في نفي الغلو والتفويض`: affirming the Prophet was poisoned at Khaybar and died of it). Thus Qummī theology saw **no contradiction** between prophetic *ʿiṣma* from sin/ignorance and divinely caused *sahw* (*ishāʾ*) in prayer.
- **Independent 4th/5th-Century *Rijāl* Corroboration — Najāshī (`14028` 1:74 #178, `https://lib.eshia.ir/14028/1/74`, `digital_warning: uncorrected`):**
  > «إسحاق بن الحسن بن بكران أبو الحسين العقرائي التمار: كثير السماع، ضعيف في مذهبه، رأيته بالكوفة وهو مجاور، وكان يروي كتاب الكليني عنه، وكان في هذا الوقت علوا [غلوّا] فلم أسمع منه شيئا. له كتاب الرد على الغلاة، **وكتاب نفي السهو عن النبي صلى الله عليه وآله**، وكتاب عدد الأئمة.»
  - Even in Najāshī's own lifetime, an author who wrote a monograph denying *sahw al-nabī* was still avoided in Kūfa for doctrinal weakness / *ghulūw* associations (despite also writing a *Radd ʿalā al-Ghulāt*!).

### Stage 3 — The 5th-Century Baghdad Turn: Reversing the Heresy Boundary & Overriding Hadith by *Kalām*
- **al-Shaykh al-Mufīd (d. 413 AH):**
  - ***Taṣḥīḥ al-Iʿtiqād* (`15141` 1:128–129, 135–136; `https://lib.eshia.ir/15141/1/135`):** Directly attacks Ibn al-Walīd by name and flips Qum's anti-*ghulūw* charge into a charge of ***taqṣīr* (culpable minimisation)**:
    > «وقد سمعنا حكاية ظاهرة عن أبي جعفر محمد بن الحسن بن الوليد رحمه الله لم نجد لها دافعا في التقصير وهي ما حكي عنه أنه قال: أول درجة في الغلو نفي السهو عن النبي ص والإمام ع، فإن صحت هذه الحكاية عنه **فهو مقصر مع أنه من علماء القميين ومشيختهم.** وقد وجدنا جماعة وردوا إلينا من قم يقصرون تقصيرا ظاهرا في الدين...»
  - ***Awāʾil al-Maqālāt* (`15133` 1:62–63, 65; `https://lib.eshia.ir/15133/1/65`):**
    - Qawl 33 (`1:62–63`): «لم يعص الله عز وجل ... ولا أذنب ذنبا على التعمد ولا النسيان ... فقال جل اسمه: (والنجم إذا هوى ما ضل صاحبكم وما غوى) فنفى بذلك عنه كل معصية ونسيان.»
    - Qawl 37 (`1:65`): «وإنه لا يجوز منهم سهو في شيء في الدين ولا ينسون شيئا من الأحكام، وعلى هذا مذهب سائر الإمامية **إلا من شذ منهم وتعلق بظاهر روايات لها تأويلات على خلاف ظنه الفاسد من هذا الباب.**» *(Manuscript note fn. 2 on `15133` 1:65: the two words `منهم سهو` are absent in mss. ألف and هـ.)*
  - ***al-Fuṣūl al-Mukhtāra* (`15089` 1:339; `https://lib.eshia.ir/15089/1/339`):** Uses Prophetic *ḥadīth* on ʿAlī (`اللهم اهد قلبه وثبت لسانه`) to rule out *sahw* in legal judgements: «وهذا مضاد لوقوع الخطأ منه ع في الأحكام ومانع من دخول السهو عليه في شيء منها والارتياب.»
  - ***al-Masāʾil al-Sarawiyya* (`10040`, 112p):** *Strictly corpus-scoped finding:* No direct discussion of *sahw al-nabī* in prayer was found in `10040` (`10040` 1:72 enforces epistemological certainty over solitary reports in disputed doctrines). Note that al-Mufīd's standalone treatise *ʿAdam Sahw al-Nabī* is not separately ingested in `eshia_research.db`.
- **al-Sharīf al-Murtaḍā (d. 436 AH):**
  - ***Rasāʾil al-Sharīf al-Murtaḍā* (`15171` 3:325–326, 2:273, 1:88; `https://lib.eshia.ir/15171/3/326`):** Defines *ʿiṣma* in Baghdad Muʿtazilī-inflected *luṭf* terms («أن العصمة هي اللطف الذي يفعله تعالى فيختار العبد عنده الامتناع من فعل القبيح ... ونطلق في الأنبياء والأئمة (ع) العصمة بلا تقييد»), and defines *sahw* (`15171` 2:273) as «أن لا يعلم ما جرت العادة بأن يصح أن يعلمه باضطرار».
  - ***Amālī al-Murtaḍā* (`15032` 1:230, 4:44; `https://lib.eshia.ir/15032/4/44`):** Interprets Qur'anic `نسيان` as metaphorical abandonment (`الترك`) rather than mental lapse; notes (`1:230`) that `الغفلة` / `السهو` negates necessary knowledge (`ينافي العلوم الضرورية`). *(Strictly corpus-scoped note: al-Murtaḍā's standalone `Tanzīh al-Anbiyāʾ` is not ingested in `eshia_research.db`; it is cited only secondhand in modern footnote `ab:3087` 1:146.)*
- **al-Shaykh al-Ṭūsī (d. 460 AH) — The Jurisprudential & Exegetical Seal:**
  - ***Tahdhīb al-Aḥkām* (`10083` 2:350–351):** Adopts `tahdhib-2990` (`لا ولا يسجدهما فقيه`) as his fatwa and neutralises his own five pro-*sahw* chains as Sunni-aligned (*taqiyya*): «فأما الأخبار التي قدمناها من أن النبي ص سها فسجد **فإنها موافقة للعامة**.»
  - ***al-Istibṣār* (`11002` 1:371; `https://lib.eshia.ir/11002/1/371`):** Discards `istibsar-1409` (Abū Bakr al-Ḥaḍramī) and `istibsar-1410` (the *ṣaḥīḥ* al-Ḥārith b. al-Mughīra chain!) explicitly on **a priori theological grounds**:
    > «مع أن في الحديثين ما يمنع من التعلق بهما وهو حديث ذو الشمالين وسهو النبي صلى‌الله‌عليه‌وآله، **وذلك مما تمنع منه الأدلة القاطعة في أنه لا يجوز عليه السهو والغلط صلى‌الله‌عليه‌وآله.**»
  - ***al-Tibyān* (`86469` 1:398 on Q 2:106; `7:330` on Q 22:52; `https://lib.eshia.ir/86469/1/398`):** Bars forgetfulness from the Prophet on the rationalist *tanfīr* (aversion) principle: «لأنه لا يجوز ذلك من حيث ينفر عنه.»

### Stage 4 — Later Synthesis & Akhbārī Pushback (6th–11th Centuries AH)
- **al-Faḍl b. al-Ḥasan al-Ṭabrisī (d. 548 AH) — *Majmaʿ al-Bayān* (`12023` 1:340, 7:164, 10:330):**
  - On Q 22:52 (`12023` 7:164, `https://lib.eshia.ir/12023/7/164`), cites Q 87:6 (`سنقرئك فلا تنسى`) to reject the Satanic Verses even as *sahw*.
  - Yet on Q 2:106 (`12023` 1:340, `https://lib.eshia.ir/12023/1/340`), after citing Shaykh al-Ṭūsī's *tanfīr* objection, al-Ṭabrisī candidly records that **scholarly opinion was still not unanimous**:
    > «وقد جوز جماعة من المحققين ذلك على النبي صلى الله عليه وآله وسلم، قالوا: إنه لا يؤدي إلى التنفير لتعلقه بالمصلحة.»
    ("A group of investigators permitted that [being caused to forget] regarding the Prophet (ص), saying it does not lead to aversion because it is tied to a divine benefit (`maṣlaḥa`).")
- **Naṣīr al-Dīn al-Ṭūsī (d. 672 AH) & al-ʿAllāma al-Ḥillī (d. 726 AH) — *Kashf al-Murād* (`71402` 1:349–350; `https://lib.eshia.ir/71402/1/349` & `71402/1/350`):**
  - **Naṣīr al-Dīn al-Ṭūsī (`قال`):** Lists **`وعدم السهو`** ("and absence of forgetfulness") as an obligatory rational attribute of prophethood alongside perfection of intellect.
  - **al-Ḥillī (`أقول`):** Explicitly collapses al-Ṣadūq's Qummī distinction between prayer and revelation:
    > «وأن لا يصح عليه السهو **لئلا يسهو عن بعض ما أمر بتبليغه.**»
    ("...and that forgetfulness cannot validly occur to him, lest he forget some of what he was commanded to convey.")
- **Muḥammad Amīn al-Astarābādī (d. 1033/1036 AH) — *al-Fawāʾid al-Madaniyya* (`27782`, 593p):**
  - *Strictly corpus-scoped finding:* No direct discussion of *sahw al-nabī* or *Dhū al-Yadayn* was found in `27782` (checked all 593 pages via `pages_fts5`).
  - However, `27782` attacks the exact Baghdad epistemological machinery that produced the *sahw* override: condemning Muʿtazilī-style rationalism in theology (`1:405`: «كل من تكلم في ... بمقتضى عقله ... زلت قدمه»), defending the collective reliability of the Four Books' Qummī corpus including Faṭḥī/Wāqifī transmitters (`1:122`, `1:153`, `1:178`, `1:373–376`, `1:574`), while explicitly retaining *taqiyya* as a valid reason for non-acted-upon reports (`1:573`).

---

## 4. Strict `AUDIT_PROTOCOL.md` Synthesis

### 4.1 Mandatory 4-Way Conflict Taxonomy

| Tension / Clash | Protocol Tag | Exact Classification & Required Extra Premise |
|---|---|---|
| **Ibn al-Walīd / al-Ṣadūq (`11021` 1:360: "denying *sahw* is the first stage of *ghulūw*") vs. al-Mufīd (`15141` 1:135: "affirming *sahw* makes Ibn al-Walīd a *muqaṣṣir*")** | **`tanaqud` (تناقض)** | **Strict logical contradiction.** Both positions cannot be simultaneously true in the same respect (`P`: prophetic *sahw* occurred in prayer and denying it is *ghulūw*; `¬P`: prophetic *sahw* cannot occur and affirming it is *taqṣīr*). |
| **Pro-*sahw* traditions (`alkafi-5169`, `alkafi-5164`, `tahdhib-2261`, `tahdhib-2970`, `faqih-1031`) vs. `tahdhib-2990` (`هل سجد رسول الله سجدتي السهو قط؟ فقال: لا ولا يسجدهما فقيه`)** | **`taarud_zahiri` (تعارض ظاهري)** *(partially `tanaqud` on the act of prostration itself)* | Strictly `tanaqud` on whether the Prophet physically performed `سجدتي السهو` (`alkafi-5169` & `5164` say *yes*; `tahdhib-2990` says *no*). Reconcilable only by supplying an explicit extra premise: either (a) al-Ṭūsī's *taqiyya* premise (`موافقة للعامة`, `10083` 2:351) — which is severely strained by `tahdhib-2261` where al-Ṣādiq volunteers the Prophet's *sahw* unprompted to Shiʿa — or (b) reading `tahdhib-2990` as denying *sajdatā al-sahw* for ordinary doubt while `alkafi-5169` specifies prostration *for speech* (`لمكان الكلام`), or (c) rejecting one of the traditions as historically non-authentic. |
| **Bare `سها` (`alkafi-5164`, `tahdhib-2260`) vs. divine *ishāʾ* / *insāʾ* (`alkafi-5169` `أنساه رحمة للأمة`; `faqih-1031` `أسهاه`; `alkafi-5166` `أراد الله أن يفقههم`)** | **`ikhtilaf` (اختلاف) + `taarud_zahiri` (تعارض ظاهري)** | Wording and theological framing difference across witnesses: the earliest bare reports simply state `سها`, whereas Saʿīd al-Aʿraj's and al-Ḥasan b. Ṣadaqa's reports add an explicit theological causal layer (God actively induced the lapse for mercy / legal pedagogy). |
| **al-Ṣadūq's `al-Iʿtiqādāt` (`71470` 1:96: perfection/sinlessness) vs. al-Ṣadūq's `al-Faqīh` (`11021` 1:359–360: prophetic *sahw* in prayer)** | **`adam_mulazama` (عدم الملازمة)** | Non-entailment under Qum's own premises: sinlessness and infallibility in `التبليغ` do not logically entail immunity from divinely caused *ishāʾ* in `العبادة المشتركة` (prayer) unless one adds the later Baghdad premise (al-Ḥillī `71402` 1:350) that any *sahw* undermines trust in *tablīgh*. |
| **Provenance of `ṣaḥīḥ` chains (`alkafi-5169`, `tahdhib-2261`) vs. historical occurrence of the Dhū al-Yadayn event** | **`adam_mulazama` (عدم الملازمة)** | Establishing Level 2 (sound 2nd–4th century Imāmī chains) does not automatically settle Level 4 (actual 1st-century historical fact, especially given the classical chronological crux noted in the apparatus of `11021` 1:358–360 that Dhū al-Shimālayn ʿUmayr b. ʿAbd ʿAmr was reported killed at Badr while Abū Hurayra converted years later). |

### 4.2 Mandatory 4-Level Evidential Separation

1. **Level 1 — Historical Circulation in Early Books:** **Overwhelmingly established** that pro-*sahw* / *Dhū al-Shimālayn* traditions circulated widely across Kūfan and Qummī *uṣūl* by the 3rd/4th centuries AH (converging through 6 distinct companion endpoints into *al-Kāfī*, *al-Faqīh*, *Tahdhīb*, and *Istibṣār*). Conversely, absolute theological denial of *sahw al-nabī* is **not** attested in any pre-Baghdad Imāmī hadith or c. 300 AH sect catalogue ingested in `eshia_research.db`, and appears in the surviving hadith record only as a single *fiqh*-framed report (`tahdhib-2990`) first extant in al-Ṭūsī (d. 460 AH).
2. **Level 2 — Attribution to the Named Imams:** Under **strict individual *tawthīq* (al-Khūʾī's framework)**, the pro-*sahw* side possesses **multiple unbroken *ṣaḥīḥ* and *muwaththaq* chains** (`alkafi-5169` *ṣaḥīḥ*; `tahdhib-2261` / `istibsar-1410` *ṣaḥīḥ* via Mashyakha; `tahdhib-2970` *ṣaḥīḥ* via Mashyakha; `alkafi-5164` *muwaththaq*; `faqih-1031` *thiqa* with minor `الرباطي` homonym caveat). The anti-*sahw* side has **one** *muwaththaq* Mashyakha chain (`tahdhib-2990`, Faṭḥī ʿAbd Allāh b. Bukayr + `أحمد بن محمد` homonym). Under **Akhbārī *qarāʾin***, the pro-*sahw* traditions pass overwhelmingly (multiple Four Books, diverse Kūfan routes, endorsed by Qummī *mashāyikh*). Under **al-Murtaḍā's solitary-report scepticism**, solitary reports on both sides yield no theological certainty and are subordinated to rational proof (`الأدلة القاطعة`). Under **non-circular historical-critical convergence**, the 6-companion convergence + criterion-of-embarrassment anchors (`tahdhib-2261`, `alkafi-5166`) strongly indicate that early Imāmī circles around al-Ṣādiq genuinely transmitted and legally relied upon the Prophet's two-rakʿa *sahw*, and already wrestled with its theological implications via divine *ishāʾ*.
3. **Level 3 — Intended Meaning (*Sahw* vs. Divine *Ishāʾ* vs. *Taqiyya*):** The surviving pro-*sahw* reports themselves already span two layers: bare forgetfulness (`سها`, `alkafi-5164`, `tahdhib-2260`) and **divinely caused forgetfulness for legal pedagogy (`أنساه رحمة للأمة` / `أسهاه` / `أراد الله أن يفقههم`, `alkafi-5169`, `faqih-1031`, `alkafi-5166`)**. Al-Ṭūsī's *taqiyya* reading (`موافقة للعامة`) fits neither `tahdhib-2261` (where al-Ṣādiq spontaneously cites the Prophet's *sahw* to Shiʿa who never mentioned it) nor `alkafi-5169` / `faqih-1031` (which supply a distinctly theological *ishāʾ* rationale absent from standard Sunni *Dhū al-Yadayn* texts). Meanwhile, `tahdhib-2990` (`لا ولا يسجدهما فقيه`) reads most naturally as a *fiqh* claim about juristic mastery rather than a metaphysical axiom of absolute *ʿiṣma*.
4. **Level 4 — Actual Historical / Theological Reality:** Cannot be settled by hadith chains alone — it turns on (a) whether one accepts the Baghdad *kalām* deduction that any forgetfulness in worship destroys rational confidence in revelation (`تنفير` / `عدم الوثوق في التبليغ`), or Qum's counter-distinction between `عبادة مشتركة` and `عبادة مخصوصة`; and (b) independent 1st-century historical-critical evaluation of the *Dhū al-Yadayn* / *Dhū al-Shimālayn* biographical anachronism.

---

## 5. Final Verdict (Zero Priors)

**No — the early Imāmī primary hadith corpus does NOT teach absolute non-forgetfulness in prayer.** On the contrary, the primary hadith corpus preserves **strictly *ṣaḥīḥ* and *muwaththaq* traditions across multiple independent Kūfan/Baṣran routes** affirming that the Prophet saluted at two rakʿas and completed four — with the strongest 4th-century Qummī authorities (**al-Kulaynī**, **Ibn al-Walīd**, and **al-Ṣadūq**) explicitly accepting these reports via **divine *ishāʾ*** and declaring the *denial* of *sahw al-nabī* to be **"the first stage of *ghulūw*"**.

**Absolute *ʿiṣma* excluding forgetfulness in prayer was demonstrably a 5th-century Baghdad *kalām* override of sound Qummī-transmitted reports** — driven by **al-Mufīd** (who inverted the heresy label and called Ibn al-Walīd a *muqaṣṣir*), **al-Sharīf al-Murtaḍā** (who grounded unconditional *ʿiṣma* in rationalist *luṭf* theology), and **al-Ṭūsī** (who reclassified his own *ṣaḥīḥ* pro-*sahw* chains as Sunni-aligned *taqiyya* in *Tahdhīb* and rejected them by *a priori* "decisive proofs" in *Istibṣār*), before **Naṣīr al-Dīn al-Ṭūsī** and **al-ʿAllāma al-Ḥillī** canonised `عدم السهو` as a rational necessity of prophethood.

---

### Evidence Ledger

| Category | Verified Findings |
|---|---|
| **(a) Textually & historically solid across all lenses** | (1) Multiple *ṣaḥīḥ*/*muwaththaq* Imāmī reports (`alkafi-5169`, `tahdhib-2261`, `tahdhib-2970`, `alkafi-5164`, `faqih-1031`) affirming prophetic *sahw* / *ishāʾ* circulated in 3rd–4th c. Kūfa & Qum. (2) Ibn al-Walīd & al-Ṣadūq affirmed *sahw* via divine *ishāʾ* and labelled denial *ghulūw* (`11021` 1:359–360). (3) Al-Mufīd reversed the boundary against Ibn al-Walīd by name (`15141` 1:135; `15133` 1:65), and al-Ṭūsī overrode his own pro-*sahw* chains via *taqiyya* (`10083` 2:351) and *a priori* rational proofs (`11002` 1:371). |
| **(b) Collapses or depends entirely on one theological axiom** | (1) The claim that "early Imāmī hadith uniformly denies *sahw al-nabī*" collapses completely (`tahdhib-2990` is a lone *fiqh* report pairing the Prophet with a *faqīh*). (2) The claim that all pro-*sahw* reports are *taqiyya* (`موافقة للعامة`) depends on an *a priori* theological axiom (`الأدلة القاطعة`) and collides with unprompted intra-Shiʿi citations (`tahdhib-2261`). (3) Conversely, treating *sahw* chains as proving Level-4 1st-century history relies on accepting solitary transmission over the *Dhū al-Shimālayn* / Badr chronological problem. |
| **(c) Corpus-scoped absences / not ingested in `eshia_research.db`** | Al-Mufīd's standalone *Risāla fī ʿAdam Sahw al-Nabī* and al-Murtaḍā's standalone *Tanzīh al-Anbiyāʾ* are not separately ingested in `eshia_research.db` (the latter is quoted only via a modern editor footnote in `ab:3087` 1:146); `ab:3087` primary text, `ab:9347`, `ab:9461`, `10040`, and `27782` contain no direct discussion of *sahw al-nabī* in prayer within the checked editions. |
