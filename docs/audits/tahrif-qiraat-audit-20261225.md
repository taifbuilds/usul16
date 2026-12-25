# Pillar 2 forensic audit: taḥrīf, variant wording and preservation reports

**Date:** 25 December 2026 · **Database/sweeps:** commit `3c83243` · **Engine:** `usul16-audit-engine` (read-only)
**Scope of the verdicts:** this report asks what early Imāmī transmitters *reported*. It does not decide whether the Qur'an actually lost or gained text; no hadith chain in this corpus could establish that by itself.

---

## 0. Headline findings

1. **The sweeps' own best-chain results are wrong in both directions.** T1 reports 2 "unbroken" families. Neither is about taḥrīf. The strongest genuine alteration and omission reports were either left `conditional_only` or never matched by any sweep query.
2. **Four explicit alteration, omission or non-ʿUthmānic-wording reports have every named link covered by an early explicit reliability statement**, once homonyms are fixed from retrieved routes: Q 5:95 "the scribes erred" (`alkafi-7443`), 17,000 verses (`alkafi-3591`, printed reading), Q 9:40 (`alkafi-15329`) and the stoning verse (`tahdhib-10831`). Two rest on a Faṭaḥī (*muwaththaq*) transmitter, one on a disputed manuscript reading, and one on a contested book-route. This is my hand adjudication, not a machine bucket.
3. **The famous "revealed thus … concerning ʿAlī" cluster is much weaker.** Twelve witnesses reduce to 5 route components and lean on M. b. Sinān, Munakhkhal, Muʿallā, Aḥmad b. Mihrān and Sahl.
4. **One counter-report also passes strictly:** `alkafi-753` says the Qur'an does *not* name ʿAlī. It contradicts the "concerning ʿAlī" class directly. It says nothing on the four reports in finding 2.
5. **No retrieved early Imāmī report states that the ʿUthmānic codex is complete.** "Recite as the people recite" (`alkafi-3586`) is explicitly *interim*: until the Qāʾim brings out ʿAlī's codex.
6. **Al-Khūʾī's thesis holds for the naming and gloss reports, and fails as a total explanation.** The indexed *al-Bayān* text has no retrieved discussion of `3591`, the Q 5:95 cluster, Q 9:40, Q 3:110 or the second half of `3586`. His statement that the stoning verse was transmitted by ʿUmar alone is contradicted by three Imāmī collections.
7. **Cross-pillar:** on chain quality, Pillar 2's best reports are **strictly stronger** than Pillar 1's twelve-count and named-list evidence, which has 0 genuine unbroken families. The "concerning ʿAlī" cluster on its own is not.

---

## 1. Method, provenance and limits

- **Retrieval.** All Arabic below comes from `usul16-audit-engine` tool responses, called directly and through a scripted client of the same server. Some record ids were located by read-only database lookup. Vocalisation is removed; consonants are unchanged; `…` marks an omission. Bracketed footnote numbers are dropped. English translations are mine.
- **Two separate tests are used, and never merged:**
  - **Strict-early:** every named transmitter has an explicit reliability statement in Najāshī or Ṭūsī.
  - **Al-Khūʾī's own rijāl:** as above, plus identifications and verdicts he reaches in *Muʿjam rijāl al-ḥadīth*.
- **Three columns are kept apart** for each transmitter: transmission verdict, doctrinal label, book/route rating.
- **Later gradings** (Majlisī, *Mirʾāt*, 12th c. AH) are reported as reception, not proof.

### 1.1 Source caveats that apply throughout

| eshia_id | Work | Engine flag | Consequence here |
|---|---|---|---|
| `12010` | *al-Bayān* (al-Khūʾī) | `digital_warning: uncorrected` | "No discussion found" means not found in this text. It is not proof of silence in print. |
| `14028` | *Rijāl al-Najāshī* | `digital_warning: uncorrected` | Verdicts need a scan check before publication. |
| `27444` | *al-Ḍuʿafāʾ* (Ibn al-Ghaḍāʾirī) | disputed attribution; engine status `attributed_excerpt`; trap: "Reconstruction … Exclude as direct testimony by default." | Shown, never decisive. |
| `12013` | *Tafsīr al-ʿAyyāshī* | `action: QUARANTINE`; trap: "Surviving abridgement strips chains." | Not counted as an independent chain witness. |
| `71860` | *Biḥār al-anwār* | `action: QUARANTINE` | Same. |
| `12015` | *Tafsīr al-Qummī* | `action: STAGE_ONLY`; trap: "Segment Abū al-Jārūd, ʿAlī, wrapper and unknown. Reset at رجع. No global preface endorsement." | Every citation below names its stratum. |
| `15136` | *Baṣāʾir al-darajāt* | `STAGE_ONLY`; trap notes Ibn al-Walīd's route exclusion and "Route exclusion is not a judgement of forgery." | Parallel only. |
| `27170` | *Tafsīr Furāt* | `STAGE_ONLY`; trap: "معنعنا can conceal names. Keep that path incomplete." | Always an incomplete chain. |
| `71470` | *al-Iʿtiqādāt* (Ṣadūq) | trap: "Identify speaker and exact chapter. Do not infer Qum consensus." | Ṣadūq's voice only. |
| `41855` / `41882` / `41895` | Ibn Mujāhid / Ibn Jinnī / al-Dānī | "Seven-reader scope. Absence here cannot establish interpolation." / "Separate attestation from grammatical defence." / "No inferred lost verse." | A blank control result is not evidence of forgery. |

### 1.2 Corrections to the brief

| Brief | What the record says |
|---|---|
| `alkafi-3590` / `3591` are both the 17,000 report | Only `3591` is. `3590` concerns Ibn Masʿūd's and Ubayy's readings. |
| `alkafi-636` says "not a single letter of your Qur'an in it" | That sentence is in `alkafi-632`. `636` describes Fāṭima's muṣḥaf as Gabriel's consolation to her. |
| `alkafi-9815` is a T2 wording witness | It is a marriage ruling. It matched only because the narrator says "then he recited this verse". |
| *Taṣḥīḥ al-Iʿtiqād* (`15141`) on the codex | `NOT_RETRIEVED`: three queries returned nothing. Al-Mufīd's position is taken from *Awāʾil al-maqālāt* alone. |

---

## 2. Census: raw machine counts against audited counts

### 2.1 Raw sweep output

| Sweep | Reports | Chains | Books | Families | ≤300 | 301–350 | 351–400 | 401–460 | Unbroken / conditional / broken by rijāl / gap | Near misses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| **T1** explicit taḥrīf | 162 | 215 | 27 | 155 | 28 | 63 | 45 | 26 | 2 / 113 / 6 / 94 | 28 |
| **T2** hakadhā / qirāʾāt | 75 | 106 | 18 | 72 | 10 | 43 | 14 | 8 | 0 / 50 / 5 / 51 | 8 |
| **T3** counter-preservation | 58 | 64 | 22 | 49 | 12 | 14 | 13 | 19 | 0 / 37 / 2 / 25 | 6 |
| *Pillar 1:* **Claim A** count of twelve | 198 | 230 | 17 | – | 5 | 10 | 151 | 32 | 0 / 155 / 26 / 49 | 18 |
| *Pillar 1:* **Claim B** named lists | 310 | 475 | 33 | – | 32 | 57 | 125 | 96 | 5 / 286 / 47 / 137 | 67 |

Quarantined hits held outside the totals: *Biḥār* 516 / 883 / 446 and ʿAyyāshī 25 / 85 / 25 pages for T1 / T2 / T3.

### 2.2 After reading the texts

| Sweep | Raw unbroken | Genuine after audit | Why |
|---|---:|---:|---|
| T1 | 2 | **0** | `alkafi-636` is Fāṭima's non-Qur'anic muṣḥaf. *Qummī* 2:22 is "the day We call every people by their Imam". |
| T2 | 0 | **0** | – |
| T3 | 0 | **0** | – |
| Claim A | 0 | **0** | – |
| Claim B | 5 | **0** complete lists of twelve names | `tahdhib-7040` (Ghadīr day), `alkafi-1325` (ʿUbayd Allāh b. Khāqān), *Kamāl* 2:503 (Zaynab of Ābah), *Qummī* 2:22, *Amālī al-Mufīd* 1:96 (Shaddād b. Aws). |

**Precision is poor.** The Markdown sweeps display 60 of 155 T1 families, 60 of 72 T2 and all 49 T3. Among those displayed:

- **T1:** only 2 of 60 concern completeness or quantity (`alkafi-605`, `alkafi-3591`). Three are thematic partitions of the Qur'an (`3565`–`3567`), about seven are Fāṭima's muṣḥaf, and one is distortion of meaning (`14767`). Most of the rest are off-topic, including rulings on Ramaḍān's length, prayer, marriage and inheritance.
- **T2:** about 21 of 60 carry a genuine variant wording. The phrase for "recited this verse" matches any citation, and the string for "ʿAlī's reading" also matches «قراءة عليه» ("read to him").
- **T3:** most hits are divorce and stipulation rulings. The codex-relevant items are `3575`, `3576`, `3578` and `3586`, plus the Qur'an-as-criterion family.

The undisplayed families (95 T1, 12 T2) were not read, so no audited total is claimed for them.

**Recall is also poor, and this matters more.** I tested every T1, T2 and T3 query phrase against the following texts. No phrase matches any of them, and none appears in the sweep JSON:

> `alkafi-7443`, `7441`, `15001` (Q 5:95) · `tahdhib-10831`, `faqih-4991`, `alkafi-13608` (stoning verse) · `alkafi-15329` (Q 9:40) · `alkafi-3579` · `alkafi-9888` · `alkafi-15326`, `15327` · `alkafi-14762`, `14961` · `alkafi-753` (the main counter-report)

**Density by date.** 91 of 162 raw T1 reports (56%) and 53 of 75 raw T2 reports (71%) sit in books compiled by 350 AH. The same share is 26 of 58 (45%) for T3, 15 of 198 (8%) for Claim A and 89 of 310 (29%) for Claim B. These are keyword counts, so they show where the vocabulary clusters. They do not show how many genuine reports exist.

---

## 3. Witness ledger

Status terms: **PASSES** = every named link meets that test. **CONDITIONAL** = one named condition remains. **FAILS** = a link has a negative or missing verdict, or a gap.

### 3.1 The four strongest alteration and omission reports

#### W1. Q 5:95: "this is one of the things in which the scribes erred"

*al-Kāfī* `11005`, `alkafi-7443`, [11005 4:397](https://lib.eshia.ir/11005/4/397) (no. 5)

> **Chain:** «محمد بن يحيى عن أحمد بن محمد عن ابن فضال عن ابن بكير عن زرارة»
> **Text:** «سألت أبا جعفر ع عن قول الله عز و جل- يحكم به ذوا عدل منكم قال العدل رسول الله ص و الإمام من بعده ثم قال هذا مما أخطأت به الكتاب»
> "I asked Abū Jaʿfar about God's words 'two just men among you shall judge it.' He said: 'The just one is the Messenger of God, and the Imam after him.' Then he said: 'This is one of the things in which the scribes erred.'"

| Link | Early explicit verdict | Doctrine (kept separate) |
|---|---|---|
| M. b. Yaḥyā al-ʿAṭṭār | «شيخ أصحابنا في زمانه ، ثقة ، عين» [14028 1:353](https://lib.eshia.ir/14028/1/353) | – |
| Aḥmad b. M. b. ʿĪsā | «ثقة، له كتب» [12146 1:351](https://lib.eshia.ir/12146/1/351) | – |
| al-Ḥasan b. ʿAlī b. Faḍḍāl | «كوفي، ثقة» [12146 1:354](https://lib.eshia.ir/12146/1/354); *Fihrist* [14010 1:97](https://lib.eshia.ir/14010/1/97) | Faṭaḥī, reported to have returned |
| ʿAbd Allāh b. Bukayr | «فطحي المذهب، الا انه ثقة» [14010 1:173](https://lib.eshia.ir/14010/1/173); Najāshī [14028 1:222](https://lib.eshia.ir/14028/1/222) gives no reliability statement | Faṭaḥī |
| Zurāra | «ثقة» [12146 1:337](https://lib.eshia.ir/12146/1/337); «صادقا فيما يرويه» [14028 1:175](https://lib.eshia.ir/14028/1/175) | – |

- **Parallels:** `alkafi-7441` [11005 4:396](https://lib.eshia.ir/11005/4/396) (ʿAlī b. Ibrāhīm ← father ← Ḥammād b. ʿĪsā ← Ibrāhīm b. ʿUmar al-Yamānī) and `alkafi-15001` [11005 8:205](https://lib.eshia.ir/11005/8/205) (ʿAlī ← father ← Ibn Abī ʿUmayr ← Ḥammād b. ʿUthmān). In the latter the Imam corrects a reciter: «فقال ذو عدل منكم هذا مما أخطأت فيه الكتاب» ("He said: '*a* just man among you'; this is one of the things in which the scribes erred").
- **Independence:** 3 reports, but only **2 route components**. Ibrāhīm b. Hāshim is common to two of the three.
- **Reception:** Majlisī grades `7443` *muwaththaq ka-l-ṣaḥīḥ* ([71429 17:395](https://lib.eshia.ir/71429/17/395)) and the two parallels *ḥasan* ([71429 17:393](https://lib.eshia.ir/71429/17/393), [71429 26:118](https://lib.eshia.ir/71429/26/118)).
- **Defence, stated fairly:** the editor cites Rafīʿ: «لعل المراد بالكتاب المفسرون» ("perhaps 'scribes' means the exegetes"). He also cites Fayḍ, who does not soften it: the alif is «من تصرف النساخ و الصواب محوها» ("from the copyists' handling, and the right course is to erase it").
- **Status:** strict-early **PASSES** (*muwaththaq*). Al-Khūʾī's rijāl **PASSES**.
- **Machine status:** missed by all sweeps. The engine marks Aḥmad b. M. and M. b. Yaḥyā as ambiguous; I resolved them from the route at [14028 1:83](https://lib.eshia.ir/14028/1/83).

#### W2. Seventeen thousand verses

*al-Kāfī* `11005`, `alkafi-3591`, [11005 2:634](https://lib.eshia.ir/11005/2/634) (no. 28)

> **Printed chain:** «علي بن الحكم عن هشام بن سالم عن أبي عبد الله ع»
> **Text:** «إن القرآن الذي جاء به جبرئيل ع إلى محمد ص سبعة عشر ألف آية»
> "The Qur'an that Gabriel brought to Muḥammad is seventeen thousand verses."

- **Taʿlīq.** The chain opens mid-way and is completed from no. 27 (`alkafi-3590`) directly above it: M. b. Yaḥyā ← Aḥmad b. M. ← ʿAlī b. al-Ḥakam ← Hishām b. Sālim ← al-Ṣādiq.
- **ʿAlī b. al-Ḥakam.** *Fihrist*: «علي بن الحكم الكوفي، ثقة، جليل القدر» [14010 1:151](https://lib.eshia.ir/14010/1/151), with a route from Aḥmad b. M. that matches this chain. Kashshī mentions an ʿAlī b. al-Ḥakam who was «تلميذ ابن أبي عمير» [10241 1:570](https://lib.eshia.ir/10241/1/570). Al-Khūʾī merges the entries: «هو متحد مع من بعده» [14036 12:425](https://lib.eshia.ir/14036/12/425).
- **Hishām b. Sālim.** «ثقة ثقة» [14028 1:434](https://lib.eshia.ir/14028/1/434).
- **Manuscript problem.** Majlisī's base text read *Hārūn b. Muslim* here. Hārūn is reliable ([14028 1:438](https://lib.eshia.ir/14028/1/438)) but met the tenth and eleventh Imams, so he could not have heard al-Ṣādiq directly. Under that reading the chain has a gap.
- **Majlisī's verdict**, [71429 12:525](https://lib.eshia.ir/71429/12/525):

> «موثق. وفي بعض النسخ عن هشام بن سالم موضع هارون بن مسلم ، فالخبر صحيح ولا يخفى أن هذا الخبر وكثير من الأخبار الصحيحة صريحة في نقص القرآن وتغييره ، وعندي أن الأخبار في هذا الباب متواترة معنى ، وطرح جميعها يوجب رفع الاعتماد عن الأخبار رأسا بل ظني أن الأخبار في هذا الباب لا يقصر عن أخبار الإمامة فكيف يثبتونها بالخبر»
> "*Muwaththaq*. Some copies have Hishām b. Sālim in place of Hārūn b. Muslim, in which case the report is *ṣaḥīḥ*. It is plain that this report and many of the *ṣaḥīḥ* reports are explicit on the Qur'an's diminution and alteration. In my view the reports on this subject are *mutawātir* in meaning, and discarding them all means abandoning reliance on reports altogether. Indeed I think the reports on this subject are no fewer than those on the Imamate; how then do they establish *that* by report?"

- He adds that the Imams' permission to recite the present Qur'an is itself known by *tawātur*, so he does not draw a practical conclusion against using it.
- Māzandarānī agrees on the omission: «وإسقاط بعض القرآن وتحريفه ثبت من طرقنا بالتواتر معنى» ("the dropping and altering of part of the Qur'an is established through our routes by *tawātur* in meaning") [13033 11:87](https://lib.eshia.ir/13033/11/87).
- **Limit:** this is a single report, and the number itself has no second independent chain in the retrieved material.
- **Status:** printed reading **PASSES** both tests. Hārūn reading **FAILS** by gap.

#### W3. Q 9:40: "upon His Messenger"

*al-Kāfī* `11005`, `alkafi-15329`, [11005 8:378](https://lib.eshia.ir/11005/8/378) (no. 571)

> «محمد عن أحمد عن ابن فضال عن الرضا ع فأنزل الله سكينته على رسوله و أيده بجنود لم تروها قلت هكذا قال هكذا نقرؤها و هكذا تنزيلها»
> "Muḥammad ← Aḥmad ← Ibn Faḍḍāl ← al-Riḍā: 'So God sent down His tranquillity **upon His Messenger** and supported him with hosts you did not see.' I said: 'Like that?' He said: 'Like that we recite it, and like that is its sending-down.'"

- The received text, as quoted by the editor, reads «فأنزل الله سكينته عليه و أيده» ("upon him").
- **Reception.** Māzandarānī: «دل على أن هذا سقط من الآية» ("this indicates that this dropped out of the verse") [13033 12:542](https://lib.eshia.ir/13033/12/542). The modern editor disagrees: «هذا اختلاف القراءة فقط» ("this is only a difference of reading").
- **Database defect.** The engine's Majlisī grade field says *ḍaʿīf*. *Mirʾāt* [71429 26:566](https://lib.eshia.ir/71429/26/566) grades no. 571 *muwaththaq*; the *ḍaʿīf* belongs to no. 570. The field is misaligned.
- **Status:** strict-early **PASSES** (*muwaththaq*, through Ibn Faḍḍāl), provided "Muḥammad ← Aḥmad" is al-ʿAṭṭār ← Ibn ʿĪsā, the normal expansion. The difference changes the wording, not the doctrine.

#### W4. The stoning verse: "it was in the Qur'an"

*Tahdhīb al-aḥkām* `10083`, `tahdhib-10831`, [10083 8:195](https://lib.eshia.ir/10083/8/195)

> «الحسين بن سعيد عن ابن ابي عمير عن حماد عن الحلبي عن ابي عبد الله» … «كانت آية الرجم في القرآن (والشيخ والشيخة فارجموهما البتة بما قضيا الشهوة)»
> "The stoning verse was in the Qur'an: 'and the elder man and the elder woman, stone them outright for the desire they satisfied.'"

- **Printed chain:** al-Ḥusayn b. Saʿīd «ثقة» [12146 1:355](https://lib.eshia.ir/12146/1/355); Ibn Abī ʿUmayr [14010 1:218](https://lib.eshia.ir/14010/1/218), [14028 1:326](https://lib.eshia.ir/14028/1/326); Ḥammād b. ʿUthmān «ثقة، جليل القدر» [14010 1:115](https://lib.eshia.ir/14010/1/115); the Ḥalabī family «وكانوا جميعهم ثقات مرجوعا إلى ما يقولون» [14028 1:231](https://lib.eshia.ir/14028/1/231).
- **Route:** Ṭūsī takes this from al-Ḥusayn's book and gives two routes to it ([14010 1:113](https://lib.eshia.ir/14010/1/113)): one through Ibn Abī Jayd ← M. b. al-Ḥasan [Ibn al-Walīd] ← al-Ḥusayn b. al-Ḥasan b. Abān, the other through an unnamed group ← Ibn Bābawayh and on to Aḥmad b. M. b. ʿĪsā. The modern editor's appendix marks the entry «ضعيف» without a stated reason [14010 1:303](https://lib.eshia.ir/14010/1/303). This is a **book-route** objection, separate from the narrators.
- **Parallels:**
  - `faqih-4991` [11021 4:26](https://lib.eshia.ir/11021/4/26), Hishām b. Sālim ← Sulaymān b. Khālid: «في القرآن رجم قال نعم قلت كيف قال الشيخ و الشيخة فارجموهما البتة فإنهما قضيا الشهوة» ("'Is there stoning in the Qur'an?' He said: 'Yes.' 'How?' He said: 'The elder man and the elder woman, stone them outright, for they satisfied desire.'"). Najāshī calls Sulaymān «كان قارئا فقيها وجها» [14028 1:183](https://lib.eshia.ir/14028/1/183), which is praise, not an explicit *thiqa*.
  - `alkafi-13608` [11005 7:177](https://lib.eshia.ir/11005/7/177), Yūnus ← ʿAbd Allāh b. Sinān: «الرجم في القرآن قول الله عز و جل إذا زنى الشيخ و الشيخة فارجموهما البتة فإنهما قضيا الشهوة». Majlisī: «صحيح . وعدت هذه الآية مما نسخت تلاوتها دون حكمها» ("*Ṣaḥīḥ*. This verse was counted among those whose recitation was abrogated but not their ruling") [71429 23:267](https://lib.eshia.ir/71429/23/267). The route depends on M. b. ʿĪsā b. ʿUbayd, on whom the verdicts conflict (section 4).
  - *Tafsīr al-Qummī*, **ʿAlī b. Ibrāhīm stratum**, [12015 2:95](https://lib.eshia.ir/12015/2/95): «و كانت آية الرجم نزلت: الشيخ و الشيخة إذا زنيا فارجموهما البتة- فإنهما قضيا الشهوة نكالا من الله- و الله عليم حكيم».
- **Independence:** 4 reports and **4 route components** with no common link found by the engine, although 3 of 4 have ambiguous links. This is the best-spread cluster in the whole pillar.
- **Defence, stated fairly:** later Imāmīs, including Ṭūsī ([13087 2:516](https://lib.eshia.ir/13087/2/516)), treat it as abrogated in recitation. No retrieved early report uses that term, and al-Khūʾī himself rejects the category (section 6).
- **Status:** printed chain **PASSES** strict-early; the book-route is **CONDITIONAL**.

### 3.2 The collection and "ʿAlī's codex" reports

**W5. `alkafi-605`**, [11005 1:228](https://lib.eshia.ir/11005/1/228)

> «محمد بن يحيى عن أحمد بن محمد عن ابن محبوب عن عمرو بن أبي المقدام عن جابر» … «ما ادعى أحد من الناس أنه جمع القرآن كله كما أنزل إلا كذاب و ما جمعه و حفظه كما نزله الله تعالى إلا علي بن أبي طالب ع و الأئمة من بعده ع»
> "No one has claimed to have gathered the whole Qur'an as it was sent down except a liar. None gathered and preserved it as God sent it down except ʿAlī b. Abī Ṭālib and the Imams after him."

- **FAILS** strict-early. ʿAmr has no reliability statement ([14028 1:290](https://lib.eshia.ir/14028/1/290)). Najāshī says of Jābir «وكان في نفسه مختلطا» ("he was himself confused") [14028 1:128](https://lib.eshia.ir/14028/1/128).
- A parallel stands in *Baṣāʾir* [15136 1:213](https://lib.eshia.ir/15136/1/213), compiled by 290 AH.
- `alkafi-606`, same page, restricts the claim to «ظاهره و باطنه» ("its outward and its inward"), which supports a meaning-based reading. That chain runs through M. b. Sinān and Munakhkhal and is weaker still.

**W6. `alkafi-3586`: the two-sided report**, [11005 2:633](https://lib.eshia.ir/11005/2/633)

> «محمد بن يحيى عن محمد بن الحسين عن عبد الرحمن بن أبي هاشم عن سالم بن سلمة قال»
> «قرأ رجل على أبي عبد الله ع و أنا أستمع حروفا من القرآن ليس على ما يقرأها الناس فقال أبو عبد الله ع كف عن هذه القراءة اقرأ كما يقرأ الناس حتى يقوم القائم ع فإذا قام القائم ع قرأ كتاب الله عز و جل على حده و أخرج المصحف الذي كتبه علي ع»
> «هذا كتاب الله عز و جل كما أنزله الله على محمد ص و قد جمعته من اللوحين فقالوا هو ذا عندنا مصحف جامع فيه القرآن لا حاجة لنا فيه فقال أما و الله ما ترونه بعد يومكم هذا أبدا»
> "A man recited to Abū ʿAbd Allāh, while I listened, letters of the Qur'an not as the people recite them. He said: '**Stop this recitation. Recite as the people recite, until the Qāʾim rises.** When the Qāʾim rises he will recite God's Book as it should be, **and he will bring out the codex that ʿAlī wrote**.' [ʿAlī had said:] 'This is God's Book as God sent it down to Muḥammad; I have gathered it from the two tablets.' They said: 'We have here a codex containing the Qur'an; we have no need of it.' He said: 'By God, you will never see it after this day.'"

- **The tension is inside one report.** It orders use of the public text *and* says a different, fuller-authority codex is withheld. Quoting only the first half reverses its force.
- **Chain.** Everything turns on "Sālim b. Salama". Ṭūsī lists two men side by side, both called Abū Khadīja: Sālim b. Mukram, and «سالم بن سلمة، أبو خديجة الرواجني الكوفي» [12146 1:217](https://lib.eshia.ir/12146/1/217). He gives neither a verdict there. Al-Khūʾī treats the name in this chain as a copying error: «و لا يبعد وقوع التحريف في الكل، و الصحيح سالم أبو سلمة، بقرينة الراوي و المروي عنه» ("corruption in all the copies is not unlikely; the correct form is Sālim Abū Salama, by the evidence of who narrates from him and from whom he narrates") [14036 9:22](https://lib.eshia.ir/14036/9/22). That man is Sālim b. Mukram, Abū Khadīja: «ثقه ثقة» in Najāshī [14028 1:188](https://lib.eshia.ir/14028/1/188), but «ضعيف» in the *Fihrist* [14010 1:141](https://lib.eshia.ir/14010/1/141). Al-Khūʾī dismisses the latter as a mistaken identity ([14036 9:28](https://lib.eshia.ir/14036/9/28)). The *Fihrist*'s own route to him repeats this chain exactly ([14010 1:142](https://lib.eshia.ir/14010/1/142)).
- **Status:** strict-early **CONDITIONAL** on identity and on a Najāshī/Ṭūsī conflict. Al-Khūʾī's own rijāl **PASSES**. Majlisī: *ḍaʿīf* [71429 12:523](https://lib.eshia.ir/71429/12/523).

**W7. `alkafi-3579`** ([11005 2:631](https://lib.eshia.ir/11005/2/631), chainless) and *Ghaybat al-Nuʿmānī* [15220 1:318](https://lib.eshia.ir/15220/1/318): «لا محي منه سبعون من قريش بأسمائهم و أسماء آبائهم» ("No: seventy of Quraysh were erased from it, by their names and their fathers' names"). Both **FAIL**.

### 3.3 Fāṭima's muṣḥaf: not taḥrīf evidence, with one internal contradiction

- **`alkafi-636`**, [11005 1:241](https://lib.eshia.ir/11005/1/241), M. b. Yaḥyā ← Aḥmad b. M. ← Ibn Maḥbūb ← Ibn Riʾāb ← Abū ʿUbayda: «و كان جبرئيل ع يأتيها فيحسن عزاءها على أبيها … و كان علي ع يكتب ذلك فهذا مصحف فاطمة ع» ("Gabriel used to come and console her for her father … and ʿAlī would write that down. This is Fāṭima's muṣḥaf"). Chain sound; content non-Qur'anic.
- **`alkafi-632`**, [11005 1:238](https://lib.eshia.ir/11005/1/238): «مصحف فيه مثل قرآنكم هذا ثلاث مرات و الله ما فيه من قرآنكم حرف واحد» ("a muṣḥaf containing three times the like of this Qur'an of yours; by God, there is not one letter of your Qur'an in it"). Majlisī: *ṣaḥīḥ* [71429 3:54](https://lib.eshia.ir/71429/3/54).
- **`alkafi-634`**, [11005 1:240](https://lib.eshia.ir/11005/1/240): «و مصحف فاطمة ما أزعم أن فيه قرآنا» ("and Fāṭima's muṣḥaf; I do not claim there is Qur'an in it"). `635` is broken and `633` graded weak.
- **Contradiction:** `alkafi-14769`, [11005 8:57](https://lib.eshia.ir/11005/8/57) to [11005 8:58](https://lib.eshia.ir/11005/8/58), places the variant of Q 70:1–2 in that same muṣḥaf: «مثبت في مصحف فاطمة ع» ("recorded in Fāṭima's muṣḥaf"). Its chain is weak, but the two descriptions cannot both be right.

### 3.4 Thematic partition: `alkafi-3565`, `3566`, `3567`

- `3565` [11005 2:627](https://lib.eshia.ir/11005/2/627): «نزل القرآن أثلاثا ثلث فينا و في عدونا و ثلث سنن و أمثال و ثلث فرائض و أحكام» ("The Qur'an came down in thirds: a third about us and our enemy, a third norms and parables, a third duties and rulings").
- `3567` [11005 2:628](https://lib.eshia.ir/11005/2/628): «نزل القرآن أربعة أرباع ربع فينا و ربع في عدونا و ربع سنن و أمثال و ربع فرائض و أحكام» (the same in quarters).
- These classify content. **They assert no omission.** Majlisī grades them unknown, broken and *muwaththaq* respectively. `3566` gives a different set of quarters and does not mention the Imams.

### 3.5 The "revealed thus" cluster in *al-Kāfī*

| Witness | Verse | Wording reported (addition in context) | Load-bearing weak link |
|---|---|---|---|
| `1106` [11005 1:417](https://lib.eshia.ir/11005/1/417) | 2:90 | «أن يكفروا بما أنزل الله في علي بغيا» "…what God sent down **concerning ʿAlī**" | M. b. Sinān, Munakhkhal |
| `1107` [11005 1:417](https://lib.eshia.ir/11005/1/417) | 2:23 | «و إن كنتم في ريب مما نزلنا على عبدنا في علي» | M. b. Sinān, Munakhkhal |
| `1108` [11005 1:417](https://lib.eshia.ir/11005/1/417) | 4:47 | «آمنوا بما نزلنا في علي نورا مبينا» | M. b. Sinān, Munakhkhal |
| `1114` [11005 1:418](https://lib.eshia.ir/11005/1/418) | 42:13 | «كبر على المشركين بولاية علي … هكذا في الكتاب مخطوطة» "**…written thus in the Book**" | Muʿallā, M. b. Sinān |
| `1129` [11005 1:422](https://lib.eshia.ir/11005/1/422) | 70:1–2 | «للكافرين بولاية علي ليس له دافع» "…to deniers **of ʿAlī's walāya**" | M. b. Sulaymān and father |
| `1104` [11005 1:416](https://lib.eshia.ir/11005/1/416) | 20:115 | «و لقد عهدنا إلى آدم من قبل كلمات في محمد و علي و فاطمة و الحسن و الحسين و الأئمة ع من ذريتهم فنسي» | Muʿallā, M. b. Sulaymān |
| `1089` [11005 1:414](https://lib.eshia.ir/11005/1/414) | 33:71 | «و من يطع الله و رسوله في ولاية علي و ولاية الأئمة من بعده» | Muʿallā |
| `1140` [11005 1:423](https://lib.eshia.ir/11005/1/423) | 2:59 | «فبدل الذين ظلموا آل محمد حقهم» "those who wronged **Muḥammad's family of their right**" | Aḥmad b. Mihrān, M. b. al-Fuḍayl |
| `1141` [11005 1:424](https://lib.eshia.ir/11005/1/424) | 4:168–170 | «ظلموا آل محمد حقهم لم يكن الله ليغفر لهم» | same |
| `1142` [11005 1:424](https://lib.eshia.ir/11005/1/424) | 4:66 | «و لو أنهم فعلوا ما يوعظون به- في علي لكان خيرا لهم» | Ibn Mihrān, Bakkār |
| `1146` [11005 1:424](https://lib.eshia.ir/11005/1/424) | 17:89; 18:29 | «فأبى أكثر الناس بولاية علي إلا كفورا»; «و قل الحق من ربكم في ولاية علي» | Ibn Mihrān, M. b. al-Fuḍayl |
| `15328` [11005 8:378](https://lib.eshia.ir/11005/8/378) | 9:128 | «لقد جاءنا رسول من أنفسنا عزيز عليه ما عنتنا حريص علينا» (first person for second) | Sahl b. Ziyād |

- **Cluster result:** 12 chains, all with unresolved gaps, **5 route components, 6 common links**. M. b. Sinān carries four. Twelve witnesses are therefore not twelve testimonies.
- **All FAIL strict-early.**
- **But the language is not that of glossing.** Majlisī on `1104`: reading "revealed thus" as interpretation is «في غاية البعد» ("extremely far-fetched") [71429 5:26](https://lib.eshia.ir/71429/5/26). On `1114`: «وهو صريح في التنزيل» ("this is explicit about the sending-down") [71429 5:32](https://lib.eshia.ir/71429/5/32). Weak chains and explicit content are two separate findings.

### 3.6 *Tafsīr al-Qummī* (`12015`), by stratum

All of the following are in the **ʿAlī b. Ibrāhīm stratum**. No Abū al-Jārūd segment I opened contains a "revealed thus" variant; at 2:95 and 2:125 the Abū al-Jārūd material begins *after* the variant. I did not read every such segment in the book.

- **Preface**, [12015 1:5](https://lib.eshia.ir/12015/1/5): the Qur'an includes «و منه حرف مكان حرف، و منه على خلاف ما أنزل الله» ("some of it letter in place of letter, and **some contrary to what God sent down**").
- **Worked examples**, [12015 1:10](https://lib.eshia.ir/12015/1/10): «و أما ما هو كان على خلاف ما أنزل الله فهو قوله» followed by Q 3:110, where the Imam says «إنما نزلت «كنتم خير أئمة أخرجت للناس»» ("it was only sent down '*You are the best Imams*'"). Then: «و أما ما هو محرف منه فهو قوله «لكن الله يشهد بما أنزل إليك في علي»» ("as for **what has been altered in it**, that is…").
- **Chained reports**, each ʿAlī ← father ← Ibn Abī ʿUmayr:
  - [12015 1:142](https://lib.eshia.ir/12015/1/142), ← Ibn Udhayna ← Zurāra ← al-Bāqir, Q 4:64: «إذ ظلموا أنفسهم جاؤك يا علي … هكذا نزلت» ("had come to you, **O ʿAlī** … thus it was sent down").
  - [12015 1:110](https://lib.eshia.ir/12015/1/110), ← Ibn Sinān, Q 3:110: «كنتم خير أئمة أخرجت للناس».
  - [12015 1:159](https://lib.eshia.ir/12015/1/159), ← Abū Baṣīr, Q 4:166: «إنما أنزلت «لكن الله يشهد بما أنزل إليك في علي أنزله بعلمه»». Whether Ibn Abī ʿUmayr heard Abū Baṣīr directly was not verified.
- **Status:** strict-early **CONDITIONAL** on Ibrāhīm b. Hāshim. On al-Khūʾī's own verdict that he is reliable, the 1:142 chain **PASSES** link by link. The book's composite transmission remains a separate, unresolved route problem.

**One chain, three incompatible outputs.** ʿAlī b. Ibrāhīm ← father ← Ibn Abī ʿUmayr ← Ibn Udhayna transmits all of these:

| Source | Final transmitter | Content |
|---|---|---|
| `alkafi-3576` [11005 2:630](https://lib.eshia.ir/11005/2/630) | al-Fuḍayl | The Qur'an came down on **one** letter; the "seven" claim is a lie. |
| `alkafi-14965` [11005 8:184](https://lib.eshia.ir/11005/8/184) | Burayd | Q 4:59 recited as «فإن خفتم تنازعا في الأمر فأرجعوه إلى الله و إلى الرسول و إلى أولي الأمر منكم» |
| *Qummī* [12015 1:142](https://lib.eshia.ir/12015/1/142) | Zurāra | Q 4:64 was sent down with "O ʿAlī". |

A method that accepts the first because of the chain cannot reject the third because of the chain.

### 3.7 Counter-preservation witnesses

| Witness | Text | What it proves | Strict-early | Al-Khūʾī |
|---|---|---|---|---|
| **`alkafi-753`** [11005 1:286](https://lib.eshia.ir/11005/1/286) | «فما له لم يسم عليا و أهل بيته ع في كتاب الله عز و جل» … «نزلت عليه الصلاة و لم يسم الله لهم ثلاثا و لا أربعا» ("Why did He not name ʿAlī and his family in God's Book?" … "Prayer was sent down to him, and God did not specify three or four for them") | ʿAlī is **not named** in the Qur'an, and the questioner's premise is accepted. | **PASSES** by the second chain | PASSES |
| `alkafi-3576` [11005 2:630](https://lib.eshia.ir/11005/2/630) | «كذبوا أعداء الله و لكنه نزل على حرف واحد من عند الواحد» ("They lied, the enemies of God. It came down on one letter from the One") | Rejects seven *aḥruf*. Says nothing on the codex. | CONDITIONAL (Ibrāhīm b. Hāshim) | PASSES |
| `alkafi-3575` [11005 2:630](https://lib.eshia.ir/11005/2/630) | «إن القرآن واحد نزل من عند واحد و لكن الاختلاف يجيء من قبل الرواة» ("The Qur'an is one, from One; difference comes from the transmitters") | One original, **and** corruption in transmission | CONDITIONAL (ʿAlī b. Muḥammad is ambiguous); Majlisī *ḍaʿīf* [71429 12:520](https://lib.eshia.ir/71429/12/520) | – |
| `alkafi-3578` [11005 2:631](https://lib.eshia.ir/11005/2/631) | «اقرءوا كما علمتم» ("Recite as you were taught") | Practical instruction | FAILS (Sahl) | FAILS |
| `alkafi-3586` | See W6 | Interim instruction, other codex withheld | CONDITIONAL | PASSES |
| `alkafi-200` [11005 1:69](https://lib.eshia.ir/11005/1/69) | «فما وافق كتاب الله فخذوه و ما خالف كتاب الله فدعوه» ("Take what agrees with God's Book and leave what opposes it") | The Qur'an is usable as a criterion | FAILS (Nawfalī/Sakūnī) | – |
| *Maḥāsin* `15101` [15101 1:221](https://lib.eshia.ir/15101/1/221) no. 129 | «ما أتاكم عنا من حديث لا يصدقه كتاب الله فهو باطل» ("Any hadith from us that God's Book does not confirm is void") | Same | CONDITIONAL. The elder Barqī is in conflict: «ثقة» [12146 1:363](https://lib.eshia.ir/12146/1/363) against «ضعيفا في الحديث» [14028 1:335](https://lib.eshia.ir/14028/1/335) | – |
| *Tahdhīb* `10083` [10083 7:275](https://lib.eshia.ir/10083/7/275) | «إذا جاءكم منا حديث فاعرضوه على كتاب الله فما وافق كتاب الله فخذوه وما خالفه فاطرحوه أو ردوه علينا» | Same; quoted by Ṭūsī without a chain | FAILS as a chain | – |

**Second chain of `753`:** M. b. Yaḥyā ← Aḥmad b. M. b. ʿĪsā ← M. b. Khālid *and* al-Ḥusayn b. Saʿīd ← al-Naḍr b. Suwayd ← Yaḥyā b. ʿImrān al-Ḥalabī ← Ayyūb b. al-Ḥurr *and* ʿImrān al-Ḥalabī ← Abū Baṣīr. Al-Naḍr: «ثقة ، صحيح الحديث» [14028 1:427](https://lib.eshia.ir/14028/1/427). Yaḥyā: «ثقة ثقة ، صحيح الحديث» [14028 1:444](https://lib.eshia.ir/14028/1/444). Ayyūb: «ثقة» [14028 1:103](https://lib.eshia.ir/14028/1/103). Abū Baṣīr al-Asadī: «ثقة ، وجيه» [14028 1:441](https://lib.eshia.ir/14028/1/441). Majlisī: «صحيح بسنديه» ("sound by both its chains") [71429 3:213](https://lib.eshia.ir/71429/3/213).

**This is the best single chain in the counter-evidence, and T3 missed it.** It refutes the claim that ʿAlī's name was in the revealed text. It does not address the verse count, Q 5:95, Q 9:40, the stoning verse or ʿAlī's codex.

**`alkafi-3590`**, [11005 2:634](https://lib.eshia.ir/11005/2/634): «إن كان ابن مسعود لا يقرأ على قراءتنا فهو ضال» … «أما نحن فنقرأ على قراءة أبي» ("If Ibn Masʿūd does not recite according to our recitation, he is astray … As for us, we recite according to Ubayy's reading"). It shows readings as a live dispute. Majlisī grades it unknown and suggests *taqiyya* [71429 12:524](https://lib.eshia.ir/71429/12/524).

---

## 4. Rijāl matrix for the load-bearing transmitters

No row is reduced to a single verdict. `27444` is disputed and shown only for completeness.

| Transmitter | Transmission verdict | Doctrinal label | Book / route rating | Carries |
|---|---|---|---|---|
| **Aḥmad b. Mihrān** | No early entry. `27444`: «ضعيف» [27444 1:42](https://lib.eshia.ir/27444/1/42) | – | – | 1140–1142, 1146 |
| **M. b. al-Fuḍayl** | 12-way homonym. Najāshī gives no verdict on the Ṣayrafī [14028 1:367](https://lib.eshia.ir/14028/1/367) | «يرمى بالغلو» [12146 1:365](https://lib.eshia.ir/12146/1/365) | «له كتاب ومسائل» | 1140, 1141, 1146 |
| **al-Sayyārī** | «ضعيف الحديث … مجفو الرواية ، كثير المراسيل» [14028 1:80](https://lib.eshia.ir/14028/1/80) | «فاسد المذهب»; `27444`: «قال بالتناسخ» [27444 1:40](https://lib.eshia.ir/27444/1/40) | *Kitāb al-Qirāʾāt* listed; text `NOT_RETRIEVED` | None of the witnesses in section 3 |
| **Abū al-Jārūd** | Najāshī: no reliability statement. Kashshī: «من الكذّابين المكذّبين الكفّار» [10241 2:123](https://lib.eshia.ir/10241/2/123) | «وتغير لما خرج زيد» [14028 1:170](https://lib.eshia.ir/14028/1/170) | `27444` distinguishes routes: M. b. Bakr's is relied on, M. b. Sinān's is disliked [27444 1:61](https://lib.eshia.ir/27444/1/61) | None of the variants cited here |
| **Sahl b. Ziyād** | **Conflict.** «كان ضعيفا في الحديث ، غير معتمد فيه» [14028 1:185](https://lib.eshia.ir/14028/1/185); «ضعيف» [14010 1:142](https://lib.eshia.ir/14010/1/142); but «ثقة، رازي» [12146 1:387](https://lib.eshia.ir/12146/1/387) | Accused of *ghulūw* | – | 15328, 3578, 14762 |
| **ʿAmr b. Shimr** | «ضعيف جدا» [14028 1:287](https://lib.eshia.ir/14028/1/287) | – | «زيد أحاديث في كتب جابر الجعفي ينسب بعضها إليه» (additions to Jābir's books) | Jābir corpus generally |
| **ʿAlī b. al-Ḥakam** | «ثقة، جليل القدر» [14010 1:151](https://lib.eshia.ir/14010/1/151) | – | Homonyms merged by al-Khūʾī | **3591**, 3590 |
| **Hishām b. Sālim** | «ثقة ثقة» [14028 1:434](https://lib.eshia.ir/14028/1/434) | – | – | **3591**, faqih-4991 |
| **M. b. Sinān** | «وهو رجل ضعيف جدا لا يعول عليه ولا يلتفت إلى ما تفرد به» [14028 1:328](https://lib.eshia.ir/14028/1/328) | `27444`: «ضعيف غال» [27444 1:92](https://lib.eshia.ir/27444/1/92) | «له كتب، وقد طعن عليه وضعف» [14010 1:219](https://lib.eshia.ir/14010/1/219) | 1106–1108, 1114 |
| **Munakhkhal** | «ضعيف ، فاسد الرواية» [14028 1:421](https://lib.eshia.ir/14028/1/421); «هو لا شيء» [10241 1:368](https://lib.eshia.ir/10241/1/368) | «متهم بالغلو» | – | 1106–1108 |
| **Muʿallā b. M.** | «مضطرب الحديث» [14028 1:418](https://lib.eshia.ir/14028/1/418) | «والمذهب» (also unsteady in doctrine) | «وكتبه قريبة» (books near acceptable) | 1089, 1104, 1114 |
| **Ibrāhīm b. Hāshim** | **No early explicit statement**: «أول من نشر حديث الكوفيين بقم هو» [14028 1:16](https://lib.eshia.ir/14028/1/16). Al-Khūʾī: «لا ينبغي الشك في وثاقة إبراهيم بن هاشم» [14036 1:291](https://lib.eshia.ir/14036/1/291) | – | – | 3576, 7441, 15001, *Qummī* 1:110, 1:142, 1:159 |
| **ʿAbd al-Raḥmān b. Abī Hāshim** | «جليل من أصحابنا ، ثقة ثقة» [14028 1:236](https://lib.eshia.ir/14028/1/236) | – | – | 3586 |
| **Sālim b. Salama / b. Mukram** | As named: a listing only. As Abū Khadīja: «ثقه ثقة» against «ضعيف» | – | *Fihrist* route matches 3586 | 3586 |
| **M. b. ʿĪsā b. ʿUbayd** | **Conflict.** «ثقة ، عين» [14028 1:333](https://lib.eshia.ir/14028/1/333); «ضعيف» [12146 1:391](https://lib.eshia.ir/12146/1/391) | – | Ibn al-Walīd: «ما تفرد به محمد بن عيسى من كتب يونس وحديثه لا يعتمد عليه» | 13608 **and** 753's first chain |

**A circularity in al-Khūʾī's rijāl that bears directly on this pillar.** His first proof that Ibrāhīm b. Hāshim is reliable is his son's *Tafsīr*: «و قد التزم في أول كتابه بأن ما يذكره فيه قد انتهى إليه بواسطة الثقات» ("he undertook at the start of his book that what he mentions in it reached him through reliable men") [14036 1:291](https://lib.eshia.ir/14036/1/291). **The same preface asserts that part of the Qur'an is "contrary to what God sent down".** If the preface certifies its transmitters, it also supports the chains of its own alteration reports. He offers two further arguments, so Ibrāhīm's reliability does not collapse. The first cannot be used selectively.

---

## 5. Variant classification table

**(a)** attested canonical or *shādhdh* reading compatible with the ʿUthmānic skeleton · **(b)** exegetical gloss or occasion · **(c)** consonantal addition, omission or substitution incompatible with the skeleton.

The class describes the **wording as the report presents it**. Where a report says "sent down thus", calling it (b) is a later reinterpretation, so those rows show both. "–" means no hit; it is not evidence of invention.

| # | Verse | Reported wording | Witness | `41855` *Sabʿa* | `41882` *Muḥtasab* | `41895` *Muqniʿ* | Class |
|---:|---|---|---|---|---|---|---|
| 1 | 3:110 | «كنتم خير أئمة» for *umma* | *Qummī* 1:10, 1:110 | – | – | – | **(c)**, minimal: *hamza* seat/ductus |
| 2 | 2:90 | + «في علي» | 1106 | – | – | spelling only [41895 1:79](https://lib.eshia.ir/41895/1/79) | **(c)** as worded; (b) if reinterpreted |
| 3 | 2:23 | + «في علي» | 1107 | – | – | – | **(c)** / (b) |
| 4 | 4:47 | «نزلنا في علي نورا مبينا» | 1108 | – | – | – | **(c)** |
| 5 | 42:13 | + «بولاية علي» | 1114 | – | – | – | **(c)**: "written thus in the Book" |
| 6 | 70:1–2 | + «بولاية علي» | 1129, 14769 | first word only [41855 1:650](https://lib.eshia.ir/41855/1/650) | first words only [41882 2:330](https://lib.eshia.ir/41882/2/330) | – | **(c)** |
| 7 | 20:115 | + «في محمد و علي و فاطمة …» | 1104 | – | vowel of one verb only | – | **(c)** / (b) |
| 8 | 2:59 | + «آل محمد حقهم» | 1140 | – | – | – | **(c)** / (b) |
| 9 | 4:168 | + «آل محمد حقهم» | 1141, *Qummī* 1:159 | – | – | – | **(c)** / (b) |
| 10 | 26:227 | + «آل محمد حقهم» | *Qummī* [12015 2:125](https://lib.eshia.ir/12015/2/125) | – | – | – | **(c)** / (b) |
| 11 | 33:71 | + «في ولاية علي و ولاية الأئمة من بعده» | 1089 | – | – | – | **(c)** / (b) |
| 12 | 4:64 | + «يا علي» | *Qummī* 1:142 | – | – | – | **(c)** |
| 13 | 4:66 | + «في علي» | 1142 | another word [41855 1:235](https://lib.eshia.ir/41855/1/235) | – | same [41895 1:107](https://lib.eshia.ir/41895/1/107) | **(c)** / (b) |
| 14 | 5:67 | + «في علي» | *Qummī* 1:10 (no chain) | another word [41855 1:246](https://lib.eshia.ir/41855/1/246) | – | – | **(c)** / (b) |
| 15 | 50:24 | «ألقيا في جهنم كل كفار عنيد يا محمد يا علي» | *Furāt* [27170 1:439](https://lib.eshia.ir/27170/1/439) | – | verb form only [41882 2:284](https://lib.eshia.ir/41882/2/284) | – | **(b)**: vocative names the dual addressees. *Qummī* [12015 2:324](https://lib.eshia.ir/12015/2/324) treats it as address, «مخاطبة للنبي ص و علي ع» |
| 16 | **5:95** | «ذو عدل» for *dhawā ʿadl* | 7443, 7441, 15001 | – | **Hit** [41882 1:219](https://lib.eshia.ir/41882/1/219): «ومن ذلك قراءة محمد بن علي وجعفر بن محمد» | comparable *dhā/dhū* variants elsewhere [41895 1:112](https://lib.eshia.ir/41895/1/112) | **(a)** as a *shādhdh* reading, **but** one letter off the skeleton, and the reports allege scribal **error** |
| 17 | **9:40** | «على رسوله» for *ʿalayhi* | 15329 | – | – | – | **(c)** |
| 18 | **stoning** | whole verse absent from the codex | tahdhib-10831, faqih-4991, 13608, *Qummī* 2:95 | – | – | – | **(c)** |
| 19 | 9:118 | «خالفوا» for *khullifū* | 15326 [11005 8:377](https://lib.eshia.ir/11005/8/377) | – | **Hit** [41882 1:305](https://lib.eshia.ir/41882/1/305) | – | **(a)** |
| 20 | 9:112 | «التائبين العابدين» for nominative | 15327 [11005 8:377](https://lib.eshia.ir/11005/8/377) | – | **Hit** [41882 1:304](https://lib.eshia.ir/41882/1/304) | – | **(a)** *shādhdh*; letters differ (*yāʾ* for *wāw*) |
| 21 | 4:24 | + «إلى أجل مسمى» | 9888 [11005 5:449](https://lib.eshia.ir/11005/5/449); `86022` [86022 1:151](https://lib.eshia.ir/86022/1/151) | – | – | – | **(c)** in skeleton; the editor cites *Majmaʿ* for Ubayy, Ibn ʿAbbās and Ibn Masʿūd |
| 22 | 9:128 | first person for second | 15328 | – | a different vowel only [41882 1:306](https://lib.eshia.ir/41882/1/306) | verse noted, no variant [41895 1:15](https://lib.eshia.ir/41895/1/15) | **(c)** |
| 23 | 13:11 | «له معقبات من خلفه و رقيب من بين يديه- يحفظونه بأمر الله» | *Qummī* 1:10 | – | **Partial** [41882 1:355](https://lib.eshia.ir/41882/1/355): «يحفظونه بأمر الله» attested; *raqīb* not | – | mixed **(a)** + **(c)** |
| 24 | 25:74 | «و اجعل لنا من المتقين إماما» | *Qummī* 1:10 | – | verse discussed, no variant [41882 2:317](https://lib.eshia.ir/41882/2/317) | – | **(c)** |
| 25 | 38:39 | «فامنن أو أعط بغير حساب» for *amsik* | 1186 | – | – | – | **(c)** as worded; the report itself ascribes it to "ʿAlī's reading" |

**Result.** Of the 25 loci checked against the controls, **3 have a full match (rows 16, 19, 20) and 1 a partial match (row 23)**. One is a plain gloss (row 15). The other 20 have no matching reading in the three controls. Because the controls cover seven readers, a selection of *shādhdh* readings and orthography only, this refutes "all of these are known readings *in these sources*". It does not show that the wordings were invented.

**Sunnī parallel, for symmetry.** Al-Dānī transmits comparable statements about the same codex: ʿĀʾisha's «هذا عمل الكتاب اخطئوا في الكتابة» ("this is the scribes' doing; they erred in the writing") and ʿUthmān's «في القرآن لحن تقيمها العرب بألسنتها» ("in the Qur'an there is faulty usage that the Arabs will set right with their tongues") [41895 1:121](https://lib.eshia.ir/41895/1/121). He then explains the first away. Scribal-error reports are not an Imāmī peculiarity.

---

## 6. Theologians cross-examined

### 6.1 Al-Khūʾī, *al-Bayān* (`12010`, **uncorrected** digital text)

**What he concedes:**

- Taḥrīf by deficiency was a real dispute: «هو الذي وقع فيه الخلاف فأثبته قوم ونفاه آخرون» ("this is where disagreement occurred; some affirmed it and others denied it") [12010 1:200](https://lib.eshia.ir/12010/1/200).
- «نعم ذهب جماعة من المحدثين من الشيعة ، وجمع من علماء أهل السنة إلى وقوع التحريف» ("Yes, a group of Shīʿī traditionists, and a number of Sunnī scholars, held that taḥrīf occurred") [12010 1:201](https://lib.eshia.ir/12010/1/201).
- After noting that a number of reports come from al-Sayyārī and from ʿAlī b. Aḥmad al-Kūfī: «إلا أن كثرة الروايات تورث القطع بصدور بعضها عن المعصومين … وفيها ما روي بطريق معتبر» ("yet the sheer number of reports yields certainty that some of them issued from the Infallibles … **and among them are some transmitted by a creditable route**") [12010 1:226](https://lib.eshia.ir/12010/1/226).

**So "the chains are all weak" is not al-Khūʾī's own position.** His argument is about meaning, and then about rejection for conflict with the Qur'an.

**His method:**

- Additions in ʿAlī's codex are interpretation or non-Qur'anic revelation: «فليس كل ما نزل من الله وحيا يلزم أن يكون من القرآن» ("not everything that came down from God as revelation must be part of the Qur'an") [12010 1:225](https://lib.eshia.ir/12010/1/225).
- `alkafi-753` governs the rest: «فتكون هذه الصحيحة حاكمة على جميع تلك الروايات» ("this *ṣaḥīḥ* report is therefore decisive over all those reports") [12010 1:232](https://lib.eshia.ir/12010/1/232).
- On deficiency reports: «لا بد من حملها على ما تقدم في معنى الزيادات في مصحف أمير المؤمنين … وإن لم يمكن ذلك الحمل في جملة منها فلا بد من طرحها لانها مخالفة للكتاب والسنة» ("they must be read in line with what was said on the additions in ʿAlī's codex … **and where that is not possible for a number of them, they must be discarded, because they contradict the Book and the Sunna**") [12010 1:233](https://lib.eshia.ir/12010/1/233).
- He mentions a further, perhaps better, explanation and withholds it: «أعرضنا عن ذكره هنا حذرا من الاطالة» ("we have refrained from mentioning it here to avoid length") [12010 1:233](https://lib.eshia.ir/12010/1/233).

**Test against the data:**

| Evidence | Does the thesis hold? | Finding |
|---|---|---|
| "Concerning ʿAlī" cluster | **Largely yes** | `753` passes strictly and the cluster fails strictly. The meaning-based reading still strains the words "sent down thus" and "written thus in the Book". |
| `alkafi-606` | **Yes** | "Its outward and its inward" supports it. |
| `alkafi-605` | **Partly** | He quotes and reinterprets it. The words are "gathered … as it was sent down". |
| `3565`–`3567` | **Yes** | Never omission claims. |
| `alkafi-3586` | **No** | At [12010 1:167](https://lib.eshia.ir/12010/1/167) he quotes only «إقرأ كما يقرأ الناس» as approval of the readings. "Until the Qāʾim rises" and ʿAlī's codex are not mentioned there, although his own rijāl makes the chain reliable. |
| `alkafi-3591` | **Not addressed** | Searches for the number found no discussion in the indexed text. |
| Q 5:95 cluster | **Not addressed** | A claim of scribal error is not a gloss, and `753` has no bearing on it. |
| Q 9:40 | **Not addressed** | No discussion found. |
| Stoning verse | **Contradicted on a fact** | He says «نقل هذه الاية كان منحصرا به» ("the transmission of this verse was confined to him [ʿUmar]") [12010 1:285](https://lib.eshia.ir/12010/1/285). `tahdhib-10831`, `faqih-4991` and `alkafi-13608` transmit it from al-Ṣādiq. |

**His own logic makes the stoning reports taḥrīf reports.** He refuses the usual escape: «القول بنسخ التلاوة هو نفس القول بالتحريف» ("the doctrine of abrogated recitation **is** the doctrine of taḥrīf") [12010 1:285](https://lib.eshia.ir/12010/1/285). And: «فلو صحت الرواية فقد سقطت آية من القرآن لا محالة» ("if the report were sound, then a verse has inevitably dropped from the Qur'an") [12010 1:202](https://lib.eshia.ir/12010/1/202). He says this of the Sunnī report. The same reasoning applies to the Imāmī ones, and he does not raise them there.

His conclusion, «حديث تحريف القرآن حديث خرافة وخيال» ("talk of the Qur'an's taḥrīf is superstition and fancy") [12010 1:259](https://lib.eshia.ir/12010/1/259), is a judgement on the **event**. It is not an accurate description of the **reports**, some of which he has just called creditable.

### 6.2 Al-Ṣadūq, *al-Iʿtiqādāt* (`71470`)

- «اعتقادنا أن القرآن الذي أنزله الله تعالى على نبيه محمد … هو ما بين الدفتين، و هو ما في أيدي الناس، ليس بأكثر من ذلك … و من نسب إلينا أنا نقول إنه أكثر من ذلك فهو كاذب» ("Our belief is that the Qur'an God sent down to His Prophet Muḥammad … is what is between the two covers, which is in people's hands, no more than that … whoever ascribes to us that it is more is a liar") [71470 1:84](https://lib.eshia.ir/71470/1/84).
- He knows the 17,000 figure and reassigns the surplus to non-Qur'anic revelation, which if added to the Qur'an would bring it to «مبلغه مقدار سبعة عشر ألف آية» ("a total of about seventeen thousand verses") [71470 1:85](https://lib.eshia.ir/71470/1/85). The test is «كله وحي ليس بقرآن، و لو كان قرآنا لكان مقرونا به» ("all of it is revelation, not Qur'an; had it been Qur'an it would have been joined to it") [71470 1:86](https://lib.eshia.ir/71470/1/86).
- **Two problems.** `alkafi-3591` says "the **Qur'an** that Gabriel brought", not "revelation"; Majlisī rejects this type of explanation as strained ([71429 12:525](https://lib.eshia.ir/71429/12/525)). And Ṣadūq's own *Faqīh* transmits the stoning verse as being "in the Qur'an" (`faqih-4991`).

This is the earliest explicit Imāmī statement of codex completeness retrieved here, and it is a **theologian's creed, not a transmitted report**.

### 6.3 Al-Mufīd, *Awāʾil al-maqālāt* (`15133`)

- Imāmīs «واتفقوا على أن أئمة الضلال خالفوا في كثير من تأليف القرآن» ("agreed that the leaders of error departed from much of the Qur'an's **arrangement**") [15133 1:46](https://lib.eshia.ir/15133/1/46).
- «إن الأخبار قد جاءت مستفيضة عن أئمة الهدى من آل محمد (ص)، باختلاف القرآن وما أحدثه بعض الظالمين فيه من الحذف … والنقصان» ("**Reports have come in abundance** from the Imams of guidance … on the Qur'an's variance and the **omission and diminution** that certain wrongdoers introduced into it") [15133 1:80](https://lib.eshia.ir/15133/1/80), continuing on [15133 1:81](https://lib.eshia.ir/15133/1/81).
- «وأما النقصان فإن العقول لا تحيله ولا تمنع من وقوعه … فلم اظفر منهم بحجة اعتمدها في فساده» ("As for diminution, reason does not make it impossible … and I obtained from them no argument I could rely on to refute it") [15133 1:81](https://lib.eshia.ir/15133/1/81).
- He then reports that a group of Imāmīs held that not a word, verse or sūra was lost, only ʿAlī's interpretive material, and says «وإليه أميل» ("**and to this I incline**") [15133 1:81](https://lib.eshia.ir/15133/1/81).
- He reports a contrary view from the Nawbakhtīs, of both addition and diminution: «وهذا المذهب بخلاف ما سمعناه عن بني نوبخت - رحمهم الله - من الزيادة في القرآن والنقصان فيه» [15133 1:82](https://lib.eshia.ir/15133/1/82). The next clause, "and a group of Imāmī theologians and jurists have adopted it", has an ambiguous pronoun: it may mean Mufīd's view or theirs. I do not count it for either side.

Al-Mufīd therefore concedes abundant reports and a live internal dispute, and offers an *inclination*. *Taṣḥīḥ al-Iʿtiqād* (`15141`): `NOT_RETRIEVED`.

### 6.4 Al-Murtaḍā and al-Ṭūsī

- **Murtaḍā**, *al-Dharīʿa* (`13072`): «خبر الواحد لا يوجب علما» ("a solitary report does not yield knowledge") [13072 2:517](https://lib.eshia.ir/13072/2/517), and proving the Qur'an by a solitary report «لا يجوز» ("is not permissible") [13072 2:527](https://lib.eshia.ir/13072/2/527). By this rule W1–W4 cannot establish a lost verse, and **equally** `753` and `3586` cannot establish completeness. His positive case for the codex is available here only through al-Khūʾī's citation; his own text is `NOT_RETRIEVED`.
- **Ṭūsī** accepts the stoning verse as abrogated in recitation in *al-ʿUdda* (`13087`) [13087 2:516](https://lib.eshia.ir/13087/2/516). That is the category al-Khūʾī equates with taḥrīf.

---

## 7. Cross-pillar comparison

| Measure | Pillar 1: count of twelve (A) | Pillar 1: named lists (B) | Pillar 2: explicit alteration/omission | Pillar 2: "concerning ʿAlī" cluster |
|---|---|---|---|---|
| Raw unbroken families | 0 | 5 | 2 | 0 (T2) |
| **Genuine after reading** | **0** | **0** complete lists | **0** of the 2 | **0** |
| Raw near misses | 18 | 67 | 28 | 8 (T2) |
| **Hand-adjudicated strict-early passes** | none identified | none identified | **4** (W1–W4, with stated conditions) | **0** |
| Best independence | – | – | Stoning verse: 4 route components. Q 5:95: 2 | 12 witnesses → 5 components |
| Raw share in books ≤350 AH | 8% | 29% | 56% | 71% (T2) |

**Verdict: strictly stronger, for the explicit class.** At least one report (`alkafi-7443`) runs with no printed gap from al-Kulaynī to al-Bāqir through men whom Najāshī or Ṭūsī explicitly calls reliable, and three more do so with one stated reservation. Pillar 1 has no equivalent for a list of twelve names or for the number twelve.

**Limits on that verdict:**

1. The hand adjudication went beyond the sweep's buckets here. Pillar 1's near misses had their own verbatim audit, but I did not repeat this exact homonym-fixing exercise on all 67. The comparison is between the best evidence identified in each pillar.
2. The four reports make **four different claims**. They do not corroborate one another on any single lost text, except within the stoning and Q 5:95 clusters.
3. "Stronger chain" does not mean "true". It means a method that accepts chains of this grade must explain why it stops here.

Majlisī saw the same problem, and says so in the passage quoted at W2.

**The consistency test.** Someone who affirms the named list of twelve from contextual corroboration must either accept the taḥrīf reports on the same basis or reject both on a chain standard. Rejecting only the second needs a separate principle. Al-Khūʾī supplies one (conflict with the Qur'an and consensus), but it is **theological, not isnād-based**, and should be labelled so.

---

## 8. Scoreboard: 5 propositions × 4 methods

| Proposition | Strict al-Khūʾī (individual tawthīq) | Akhbārī (corroboration) | Al-Murtaḍā (solitary reports give no knowledge) | Non-circular historical-critical |
|---|---|---|---|---|
| **P1.** Transmitters before 350 AH circulated reports of omission, alteration or non-ʿUthmānic wording | **ACCEPTED.** He says some issued from the Infallibles. | **ACCEPTED** | **ACCEPTED as to circulation**; content not established | **ACCEPTED, high confidence.** Several books and routes; Mufīd independently calls the reports abundant. |
| **P2.** They reduce *exclusively* to interpretation or skeleton-compatible readings | **REJECTED as an exclusive claim.** He himself says a number cannot be so read and must be discarded. | **REJECTED.** Majlisī calls such readings strained. | **NOT ESTABLISHED.** Nothing is owed to the reports' content. | **REJECTED.** The stoning verse, 17,000, Q 9:40 and "the scribes erred" do not reduce. Many others may. |
| **P3.** Explicit claims survive strict individual tawthīq with unbroken chains | **Chain: YES** (W1, W3; W2 on the printed reading; W4 subject to route). **Content: rejected** by a separate rule. | **YES**, and beyond it: *tawātur* in meaning | **Irrelevant.** A sound solitary chain still gives no knowledge. | **YES as a statement about chains.** It shows early Kufan circulation, not that text was lost. |
| **P4.** Counter-reports *endorsing the circulating codex* survive likewise | **PARTLY.** `753`, `3576` and `3586` pass on his rijāl. None says the codex is complete, and `3586` says a better one is withheld. | **PARTLY.** Reciting the public text is accepted as an interim duty. | **NOT BY REPORTS.** His case for the codex rests on other grounds. | **NOT MET as phrased.** `753` passes but answers a narrower question. |
| **P5.** The early corpus supports one unified, contradiction-free doctrine before the Buyid turn | **REJECTED.** He must discard some reports to reach unity. | **REJECTED.** Unity is reached by affirming omission, against `753`'s class. | **REJECTED.** Unity comes from reason and consensus. | **REJECTED.** See below. |

**Contradictions behind P5:**

| Claim | Against |
|---|---|
| ʿAlī was named in the revealed text (`1106`–`1146`, *Qummī* 1:142) | God did not name him (`753`) |
| Fāṭima's muṣḥaf has not one letter of Qur'an (`632`) | It records a Qur'anic variant (`14769`) |
| Recite as the people do (`3578`, `3586`) | "Thus we recite it, and thus it was sent down" (`15329`) |
| ʿAlī's codex simply contains the Qur'an, no more and no less (Ṣadūq) | 17,000 verses (`3591`); only the Imams have it whole (`605`) |
| Nothing was lost (Ṣadūq; Mufīd's inclination) | Addition and diminution (the Nawbakhtīs, via Mufīd); "contrary to what God sent down" (*Qummī*'s preface) |

The clear completeness doctrine appears in this corpus with Ṣadūq and Mufīd, as a resolution of these reports. It is not a summary of them.

---

## 9. What would change these findings

- **W1** weakens if "Aḥmad b. Muḥammad" is not Ibn ʿĪsā, or if Ibn Bukayr is rejected for his doctrine.
- **W2** fails if manuscripts confirm *Hārūn b. Muslim*. A collation of *al-Kāfī* 2:634 is the most valuable next check in this pillar.
- **W3** weakens if the bare "Muḥammad ← Aḥmad" is a different pair.
- **W4** weakens if both *Fihrist* routes to al-Ḥusayn b. Saʿīd are rejected.
- **Section 6.1** must be rechecked against a corrected printing of *al-Bayān*. Five "not addressed" findings depend on an uncorrected text.
- **Sweep repairs indicated** (not made; this task was read-only): add queries for scribal error, the stoning verse and `753`; normalise spaced «و الله»; stop «قراءة عليه» matching "ʿAlī's reading"; restrict "recited this verse" hits to those with a wording difference; realign the `alkafi-15329` grade.

## 10. `NOT_RETRIEVED`

| Item | Status |
|---|---|
| Mufīd, *Taṣḥīḥ al-Iʿtiqād* `15141`, on the codex | 3 queries, 0 hits |
| Mufīd, *al-Masāʾil al-Sarawiyya* `10040` | Title page only |
| Ṭūsī, *al-Tibyān* `12011`; Ṭabrisī, *Majmaʿ al-bayān* `12023` / `86854` | Not available as pages; cited only where another retrieved source quotes them |
| *Rasāʾil al-Murtaḍā* `15171` (his direct argument on the codex) | Not available |
| Al-Sayyārī, *Kitāb al-Qirāʾāt* | Not in the corpus |
| The report «لولا أنه زيد في كتاب الله ونقص منه» | Found only in the quarantined ʿAyyāshī [12013 1:13](https://lib.eshia.ir/12013/1/13); no independent chained source returned. Not used as evidence. |
| Any early report stating outright that the ʿUthmānic codex is complete | None found |

---

*Read-only audit. No code, database or sweep file was changed.*
