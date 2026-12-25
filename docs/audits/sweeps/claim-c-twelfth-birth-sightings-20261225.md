# Claim C Forensic Sweep: Birth, Sightings & Concealment of al-Askari's Son (41 Chained Books)

- **Generated:** 2026-12-25T01:13:46.834815+00:00
- **Queries (24):** `ولد لابي محمد`, `اراني ابو محمد ابنه`, `ولد لنا مولود`, `مولد القائم`, `مولد صاحب الزمان`, `رايت صاحب الزمان`, `رايت القائم`, `الخلف الصالح`, `صاحب هذا الامر لا يسميه`, `لا يسميه باسمه`, `مضى ولم يخلف`, `لم يخلف ولدا`, `لا ولد له`, `مات ولم يخلف`, `لا خلف له`, `قبل الحيرة`, `الغيبة التامة`, `الغيبة الطويلة`, `له غيبتان`, `قلت للعمري`, `عثمان بن سعيد العمري`, `محمد بن عثمان العمري`, `ابو عمرو العمري`, `سمي رسول الله`
- **Quarantined works included:** `False` (excluded parallels: Biḥār `71860` = **1394** hadiths; ʿAyyāshī `12013` = **59** pages)

## 1. Corpus Census Totals

| Metric | Count |
|---|---:|
| Total primary matching reports (Four Books + Stage 2) | **101** |
| Four Books reports | 23 |
| Stage 2 staged primary reports | 78 |
| Total parsed chains | **159** |
| Distinct primary books represented | 19 |
| Collapsed unique narrative families (Tier 1: 3-gram) | **85** |
| Merged paraphrase clusters (Tier 2: TF-IDF ≥ 0.55) | **80** (5 multi-family merges) |
| Families flagged `high_textual_coupling` | **10** |
| Unique resolved non-Maʿṣūm narrators audited in Rijāl join | **96** |

## 2. Chronological Stratification (Primary Layers Only)

| Compiler Stratum | Primary Reports | Unique Families (by Earliest Stratum) |
|---|---:|---:|
| <=300 AH | 3 | 3 |
| 301-350 AH | 19 | 18 |
| 351-400 AH | 38 | 30 |
| 401-460 AH | 41 | 34 |
| >460 AH | 0 | 0 |
| unknown | 0 | 0 |

**Excluded non-primary layers (`modern_mustadrak` / `editorial_supplement` / `author_commentary`):**
- `15084:editorial_supplement`: 12
- `27047:modern_mustadrak`: 11
- `27045:editorial_supplement`: 7
- `27045:author_commentary`: 4
- `70349:modern_mustadrak`: 3
- `86022:editorial_supplement`: 3
- `15046:author_commentary`: 3
- `16063:editorial_supplement`: 2
- `27041:editorial_supplement`: 2
- `15257:editorial_supplement`: 2
- `15339:editorial_supplement`: 2
- `15151:editorial_supplement`: 2
- `15035:editorial_supplement`: 2
- `27725:editorial_supplement`: 2
- `27035:editorial_supplement`: 2
- `15165:editorial_supplement`: 2
- `70349:editorial_supplement`: 1
- `15220:editorial_supplement`: 1
- `15046:editorial_supplement`: 1
- `27170:editorial_supplement`: 1
- `86698:editorial_supplement`: 1
- `15257:author_commentary`: 1
- `15339:author_commentary`: 1

## 3. Split Gap Taxonomy

| Category | Chains | Details |
|---|---:|---|
| `textual_irsal_gaps` | **52** | mursal_opening=29, pronoun_unresolved=27, compressed_muanan=25, anonymous_rajul=2 |
| `defined_collective_rosters` | **3** | 3 nodes |
| `ambiguous_homonyms` | **75** | 99 nodes |
| `mashyakha_or_inherited_openings` | **19** | abbreviated / inherited openings |

**Top Unresolved / Ambiguous Surface Bottlenecks:**

| Surface Form (Normalised) | Occurrences |
|---|---:|
| `جماعة` | 25 |
| `ابیه المؤلف` | 9 |
| `الله عز وجل خص علیا علیه السلام` | 9 |
| `علی بن محمد` | 6 |
| `ابو علی` | 6 |
| `محمد بن علی بن الحسین` | 4 |
| `ابی غالب الزراری` | 4 |
| `ابی ومحمد بن الحسن بن احمد بن الولید ما` | 4 |
| `ابی هاشم داود بن القاسم الجعفری` | 4 |
| `احمد بن محمد` | 3 |
| `بعض جلاوزة السواد` | 3 |
| `سعد` | 3 |
| `ابیه بسنده` | 3 |
| `عنه فی البرهان` | 3 |
| `تاویل الایات` | 3 |

## 4. Sensitivity Analysis & Vertex-Disjoint Independent Paths

| Mode | Resolved Chains | All Chains w/ Narrators | Unique Signatures | Route Components | Per-Chain Vertex-Disjoint | Family-Capped (Tier 1, cap 1/fam) | Family-Capped (Tier 2) | All-Chains Upper Bound |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `conservative` | 101 | 154 | 152 | 73 | **43** | **39** | **39** | 94 |
| `most_probable` | 101 | 154 | 151 | 73 | **40** | **36** | **36** | 91 |
| `max_dependence` | 101 | 154 | 143 | 53 | **38** | **35** | **35** | 76 |

### Top *Madār* / Bottleneck Concentrations (`conservative`)

| Narrator | Distinct Reports | Distinct Chains | Distinct Books |
|---|---:|---:|---:|
| محمد بن یعقوب الکلینی (`p:16355`) | 11 | 22 | 5 |
| عبد الله بن جعفر الحميري (`p:6724`) | 7 | 14 | 4 |
| سعد بن عبد الله بن ابی خلف الاشعری القمی (`p:15659`) | 6 | 7 | 4 |
| جعفر بن محمد بن جعفر بن موسى (`p:2252`) | 4 | 5 | 1 |
| محمد بن علي الأسود (`p:11212`) | 4 | 4 | 2 |
| إسحاق بن يعقوب (`p:1199`) | 3 | 7 | 2 |
| الحسين بن سعيد الأهوازي (`p:3406`) | 3 | 4 | 3 |
| محمد بن الحسين بن أبي الخطاب (`p:10518`) | 3 | 3 | 3 |
| محمد بن علي بن الحسين بن بابويه (`p:11251`) | 3 | 3 | 2 |
| محمد بن يحيى أبو جعفر العطار (`p:11938`) | 3 | 3 | 1 |
| حريز بن عبد الله (`p:2632`) | 3 | 3 | 3 |
| حمدان القلانسي (`p:3994`) | 3 | 3 | 2 |
| زرارة بن أعين (`p:4642`) | 3 | 3 | 3 |
| علي بن رئاب (`p:8089`) | 3 | 3 | 3 |
| أحمد بن محمد بن عيسى الأشعري (`p:901`) | 2 | 10 | 2 |

## 5. Programmatic Rijāl Survival Classification (100% of Chains)

| Structural Bucket | Chain Count |
|---|---:|
| `unbroken_individually_attested` | **2** |
| `conditional_only` | **93** |
| `broken_by_rijal` | **10** |
| `broken_by_gap` | **54** |

### `conditional_only` Breakdown (chains may carry >1 condition)

| Condition Category | Chains Affected |
|---|---:|
| `unmentioned_or_late_only_tawthiq` | 53 |
| `unresolved_surface` | 50 |
| `ambiguous_homonym` | 46 |
| `compiler_father_or_qummi_prior` | 15 |
| `disputed_27444_criticism` | 9 |
| `mashyakha_or_inherited_opening` | 8 |
| `collective_iddah` | 4 |

### Top Rijāl Chain-Breaking Transmitters

| Narrator & Early Verdict | Chains Broken |
|---|---:|
| حمدان القلانسي (early_tadif=14028) | 3 |
| علي بن قيس (conflicting_early: taw=10241 vs tad=14028) | 3 |
| عبد الرحمن بن كثير (conflicting_early: taw=14028 vs tad=14028,12146) | 3 |
| عبد الرحمن بن أبي نجران (conflicting_early: taw=12146 vs tad=14028) | 1 |

### Complete Verbatim List of `unbroken_individually_attested` Chains (2)

1. **`istibsar-1065:c1`** — 11002 (الإستبصار) v1:p291 · AH≤460 · fam `1` · [source](https://lib.eshia.ir/11002/1/291)
   - **Isnād:** روى ذلك أبو جعفر محمد بن علي بن الحسين بن بابويه رحمه‌الله قال :
   - **Matn:** قال لي جماعة من مشايخنا عن أبي الحسين محمد بن جعفر الأسدي وورد عليه فيما ورد من جواب مسائله عن محمد بن عثمان العمري رحمه‌الله ، وأما ما سألت عنه من الصلاة عند طلوع الشمس وعند غروبها فإن كان كما يقول الناس ان الشمس تطلع بين قرني الشيطان وتغرب بين قرني الشيطان ف
2. **`staged:15107:1:152:102533:c0`** — 15107 (المزار) v1:p152 · AH≤413 · fam `84` · [source](https://lib.eshia.ir/15107/1/152)
   - **Isnād:** وروى عبيد
[2]
الله بن علي الحلبي، عن أبي الحسن موسى بن جعفر عليهما السلام
   - **Matn:** قال: لا يخلو المؤمن من خمسة: مسواك، ومشط، وسجادة ومسبحة فيها أربع وثلاثون حبة، وخاتم عقيق [3] . * (هامش) [1] المزار الكبير: 150 ح 212، عنه البحار: 101 / 134 ح 68. [2] في الاصل ومصباح المتهجد والمزار الكبير: عبد، وما أثبتناه هو الصحيح من كتب التراجم وهو عبيد ال

## 6. Top Narrative Families & Documentary Coupling

| Fam | Reports | Chains | Earliest Stratum | Coupled? | Books | Representative Snippet |
|---:|---:|---:|---|---|---|
| 0 | 3 | 5 | 351-400 AH | YES | 11021,15084,27045 | وَ اللَّهِ إِنَّ صَاحِبَ هَذَا الْأَمْرِ لَيَحْضُرُ الْمَوْسِمَ كُلَّ سَنَةٍ يَرَى النَّاس |
| 1 | 2 | 2 | 401-460 AH | YES | 10083,11002 | روى لي جماعة من مشايخنا عن أبى الحسن محمد بن جعفر الاسدي رضي الله عنه انه ورد عليه فيما ور |
| 2 | 2 | 3 | 301-350 AH | no | 11005,16054 | لَا فَقُلْتُ فَفِي أَخٍ قَالَ لَا قُلْتُ فَفِي مَنْ قَالَ فِي وَلَدِي وَ هُوَ يَوْمَئِذٍ ل |
| 3 | 2 | 2 | 301-350 AH | no | 11005 | قُلْتُ لِلْعَمْرِيِّ قَدْ مَضَى أَبُو مُحَمَّدٍ فَقَالَ لِي قَدْ مَضَى وَ لَكِنْ قَدْ خَلّ |
| 4 | 2 | 7 | 301-350 AH | YES | 11005,15084 | اجْتَمَعْتُ أَنَا وَ الشَّيْخُ أَبُو عَمْرٍو رَحِمَهُ اللَّهُ عِنْدَ أَحْمَدَ بْنِ إِسْحَا |
| 5 | 2 | 3 | 301-350 AH | YES | 11005,15084 | شَاهَدْتُ سِيمَاءَ[3] آنِفاً بِسُرَّ مَنْ رَأَى وَ قَدْ كَسَرَ بَابَ الدَّارِ فَخَرَجَ عَل |
| 6 | 2 | 2 | 301-350 AH | no | 11005,27045 | صَاحِبُ هَذَا الْأَمْرِ لَا يُسَمِّيهِ بِاسْمِهِ إِلَّا كَافِرٌ. |
| 7 | 2 | 2 | 301-350 AH | YES | 11005,11021 | سَمَّى رَسُولُ اللَّهِ ص قَوْماً صَامُوا حِينَ أَفْطَرَ وَ قَصَّرَ عُصَاةً وَ قَالَ هُمُ ا |
| 8 | 2 | 3 | 301-350 AH | YES | 11005,86827 | إِذَا أَتَيْتَ قَبْرَ الْحُسَيْنِ ع فَائْتِ الْفُرَاتَ وَ اغْتَسِلْ بِحِيَالِ قَبْرِهِ وَ  |
| 9 | 2 | 2 | 301-350 AH | YES | 10107,11005 | قَالَ أَمِيرُ الْمُؤْمِنِينَ ع‌ سَمُّوا أَوْلَادَكُمْ قَبْلَ أَنْ يُولَدُوا فَإِنْ لَمْ تَ |
| 10 | 2 | 0 | 351-400 AH | no | 16054,27045 | أخبرنا أبو المفضل رحمه الله قال حدثني أبو همام قال سمعت محمد بن عثمان العمري قدس الله روحه |
| 11 | 2 | 2 | 351-400 AH | YES | 15084,27045 | قَالَ: سَأَلَنِي عَلِيُّ بْنُ الْحُسَيْنِ بْنِ مُوسَى بْنِ بَابَوَيْهِ رَضِيَ اللَّهُ عَنْ |
| 12 | 2 | 2 | 351-400 AH | YES | 15084,27045 | قَالَ: كُنْتُ أَحْمِلُ الْأَمْوَالَ الَّتِي تَحْصُلُ فِي بَابِ الْوَقْفِ إِلَى أَبِي جَعْف |
| 13 | 2 | 2 | 351-400 AH | YES | 15084,27045 | قَالَ: لَمَّا حَضَرَتْ أَبَا جَعْفَرٍ مُحَمَّدَ بْنَ عُثْمَانَ الْعَمْرِيَّ رَضِيَ اللَّهُ |
| 14 | 2 | 1 | 301-350 AH | no | 27036,27045 | حَدَّثَنَا مُحَمَّدُ بْنُ إِبْرَاهِيمَ بْنِ إِسْحَاقَ الطَّالَقَانِيُّ رَضِيَ اللَّهُ عَنْ |
| 15 | 1 | 1 | 401-460 AH | no | 10083 | سمى رسول الله صلى‌الله‌عليه‌وآله قوما صاموا حين افطر وقصر عصاة فقال : هم العصاة الى يوم ال |
| 16 | 1 | 1 | 401-460 AH | no | 10083 | كنت انا ويونس بن ظبيان والمفضل بن عمر وابو سلمة السراج جلوسا عن ابي عبد الله عليه‌السلام ، |
| 17 | 1 | 1 | 401-460 AH | no | 10083 | بعث الي بهذه الوصية أبو ابراهيم عليه‌السلام (هذا ما أوصى به وقضى في ماله علي عبد الله ابتغ |
| 18 | 1 | 1 | 401-460 AH | no | 10083 | أن يحج عنه حجة الاسلام فلم يبلغ جميع ما ترك إلا خمسين درهما قال : يحج عنه من بعض الاوقات ا |
| 19 | 1 | 1 | 301-350 AH | no | 11005 | أَرَانِي أَبُو مُحَمَّدٍ ابْنَهُ وَ قَالَ هَذَا صَاحِبُكُمْ مِنْ بَعْدِي. |
| 20 | 1 | 1 | 301-350 AH | no | 11005 | مُحَمَّدُ بْنُ يَحْيَى فَقُلْتُ لِمُحَمَّدِ بْنِ الْحَسَنِ يَا أَبَا جَعْفَرٍ وَدِدْتُ أَن |
| 21 | 1 | 1 | 301-350 AH | no | 11005 | سَأَلَ رَجُلٌ رَسُولَ اللَّه ص- مَا حَقُّ الْوَالِدِ عَلَى وَلَدِهِ قَالَ لَا يُسَمِّيهِ ب |
| 22 | 1 | 1 | 301-350 AH | no | 11005 | سَمَّى رَسُولُ اللَّهِ ص- حَسَناً وَ حُسَيْناً ع يَوْمَ سَابِعِهِمَا وَ عَقَّ عَنْهُمَا شَ |
| 23 | 1 | 2 | 301-350 AH | no | 11005 | بَعَثَ إِلَيَّ أَبُو الْحَسَنِ مُوسَى ع بِوَصِيَّةِ أَمِيرِ الْمُؤْمِنِينَ ع وَ هِيَ‌ بِسْ |
| 24 | 1 | 1 | 351-400 AH | no | 11021 | مَنْ أَفْطَرَ يَوْماً مِنْ شَهْرِ رَمَضَانَ خَرَجَ رُوحُ الْإِيمَانِ مِنْهُ وَ مَنْ أَفْطَ |
