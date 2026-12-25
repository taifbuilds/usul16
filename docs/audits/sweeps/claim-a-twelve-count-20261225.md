# Claim A Forensic Sweep: The Number Twelve (41 Chained Books)

- **Generated:** 2026-12-25T01:12:06.085819+00:00
- **Queries (20):** `اثنا عشر اماما`, `اثني عشر اماما`, `اثنا عشر اميرا`, `اثنا عشر خليفة`, `اثنا عشر مهديا`, `اثنا عشر محدثا`, `اثنا عشر نقيبا`, `اثني عشر نقيبا`, `اثنا عشر وصيا`, `اثنا عشر من اهل بيتي`, `اثنا عشر من قريش`, `الاثنا عشر الائمة`, `احد عشر من ولده`, `احد عشر من صلبي`, `احد عشر مهديا`, `احد عشر نقيبا`, `تسعة ائمة بعد الحسين`, `تسعة من ولد الحسين`, `تسعة من صلب الحسين`, `سبعة اوصياء`
- **Quarantined works included:** `False` (excluded parallels: Biḥār `71860` = **316** hadiths; ʿAyyāshī `12013` = **6** pages)

## 1. Corpus Census Totals

| Metric | Count |
|---|---:|
| Total primary matching reports (Four Books + Stage 2) | **198** |
| Four Books reports | 11 |
| Stage 2 staged primary reports | 187 |
| Total parsed chains | **230** |
| Distinct primary books represented | 17 |
| Collapsed unique narrative families (Tier 1: 3-gram) | **160** |
| Merged paraphrase clusters (Tier 2: TF-IDF ≥ 0.55) | **150** (9 multi-family merges) |
| Families flagged `high_textual_coupling` | **10** |
| Unique resolved non-Maʿṣūm narrators audited in Rijāl join | **176** |

## 2. Chronological Stratification (Primary Layers Only)

| Compiler Stratum | Primary Reports | Unique Families (by Earliest Stratum) |
|---|---:|---:|
| <=300 AH | 5 | 5 |
| 301-350 AH | 10 | 8 |
| 351-400 AH | 151 | 119 |
| 401-460 AH | 32 | 28 |
| >460 AH | 0 | 0 |
| unknown | 0 | 0 |

**Excluded non-primary layers (`modern_mustadrak` / `editorial_supplement` / `author_commentary`):**
- `27045:editorial_supplement`: 4
- `16063:editorial_supplement`: 2
- `15084:editorial_supplement`: 2
- `70349:modern_mustadrak`: 1
- `27045:author_commentary`: 1
- `27047:modern_mustadrak`: 1
- `86698:editorial_supplement`: 1
- `27035:editorial_supplement`: 1

## 3. Split Gap Taxonomy

| Category | Chains | Details |
|---|---:|---|
| `textual_irsal_gaps` | **48** | pronoun_unresolved=68, compressed_muanan=24, irsal_raf=6, mursal_opening=5 |
| `defined_collective_rosters` | **1** | 1 nodes |
| `ambiguous_homonyms` | **127** | 215 nodes |
| `mashyakha_or_inherited_openings` | **9** | abbreviated / inherited openings |

**Top Unresolved / Ambiguous Surface Bottlenecks:**

| Surface Form (Normalised) | Occurrences |
|---|---:|
| `ابی بصیر` | 12 |
| `مسروق` | 10 |
| `زیاد بن علاقة` | 9 |
| `علی بن الحسین` | 9 |
| `علی بن الجعد` | 8 |
| `عمی ابراهیم بن محمد` | 8 |
| `سلیم بن قیس الهلالی` | 7 |
| `فی غایة المرام` | 7 |
| `محمد بن علی ماجیلویه` | 7 |
| `یحیی بن یحیی` | 7 |
| `ابائه ع` | 6 |
| `جعفر بن محمد` | 6 |
| `ابو القاسم هارون بن اسحاق یعنی الهمدانی` | 6 |
| `هشام` | 6 |
| `اعلام الوری` | 6 |

## 4. Sensitivity Analysis & Vertex-Disjoint Independent Paths

| Mode | Resolved Chains | All Chains w/ Narrators | Unique Signatures | Route Components | Per-Chain Vertex-Disjoint | Family-Capped (Tier 1, cap 1/fam) | Family-Capped (Tier 2) | All-Chains Upper Bound |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `conservative` | 174 | 229 | 229 | 73 | **62** | **62** | **61** | 101 |
| `most_probable` | 174 | 229 | 229 | 71 | **61** | **61** | **60** | 99 |
| `max_dependence` | 174 | 229 | 215 | 32 | **47** | **47** | **47** | 70 |

### Top *Madār* / Bottleneck Concentrations (`conservative`)

| Narrator | Distinct Reports | Distinct Chains | Distinct Books |
|---|---:|---:|---:|
| جابر بن سمرة (`p:2010`) | 18 | 31 | 7 |
| أحمد بن الحسن القطان (`p:511`) | 10 | 22 | 4 |
| محمد بن یعقوب الکلینی (`p:16355`) | 9 | 12 | 4 |
| أحمد بن علي بن إبراهيم بن هاشم (`p:680`) | 9 | 10 | 6 |
| الشعبي (`p:15291`) | 7 | 12 | 5 |
| أبان بن أبي عياش فيروز (`p:22`) | 7 | 12 | 4 |
| محمد بن أبي عمير (`p:9983`) | 7 | 10 | 4 |
| سعيد بن غزوان (`p:5141`) | 6 | 9 | 5 |
| سعد بن عبد الله بن ابی خلف الاشعری القمی (`p:15659`) | 6 | 7 | 4 |
| محمد بن الحسين بن أبي الخطاب (`p:10518`) | 6 | 6 | 5 |
| عبد الملك بن عمير (`p:7273`) | 6 | 6 | 5 |
| زهير بن معاوية (`p:4731`) | 5 | 10 | 3 |
| عمر بن أذينة (`p:8659`) | 5 | 9 | 3 |
| محمد بن يحيى أبو جعفر العطار (`p:11938`) | 5 | 7 | 1 |
| محمد بن يحيى العطار (`p:11961`) | 5 | 7 | 3 |

## 5. Programmatic Rijāl Survival Classification (100% of Chains)

| Structural Bucket | Chain Count |
|---|---:|
| `unbroken_individually_attested` | **0** |
| `conditional_only` | **166** |
| `broken_by_rijal` | **15** |
| `broken_by_gap` | **49** |

### `conditional_only` Breakdown (chains may carry >1 condition)

| Condition Category | Chains Affected |
|---|---:|
| `unresolved_surface` | 141 |
| `unmentioned_or_late_only_tawthiq` | 107 |
| `ambiguous_homonym` | 89 |
| `disputed_27444_criticism` | 24 |
| `compiler_father_or_qummi_prior` | 15 |
| `mashyakha_or_inherited_opening` | 3 |
| `collective_iddah` | 2 |

### Top Rijāl Chain-Breaking Transmitters

| Narrator & Early Verdict | Chains Broken |
|---|---:|
| حصين بن عبد الرحمن (early_tadif=14028) | 4 |
| سهل بن زياد (conflicting_early: taw=14028 vs tad=14028,14010) | 3 |
| الحسين بن أحمد المنقري (conflicting_early: taw=14028 vs tad=14028) | 2 |
| عبد الرحمن بن أبي هاشم (conflicting_early: taw=12146 vs tad=14028) | 1 |
| عبد الرحمن بن أبي حماد (conflicting_early: taw=12146 vs tad=14028) | 1 |
| أبو عبد الله العاصمي (conflicting_early: taw=12146 vs tad=14028) | 1 |
| حمزة بن القاسم العلوی (early_tadif=14028) | 1 |
| أبو الجارود (early_tadif=10241) | 1 |
| موسى بن سعدان (early_tadif=14028) | 1 |

### Complete Verbatim List of `unbroken_individually_attested` Chains (0)

_None._

## 6. Top Narrative Families & Documentary Coupling

| Fam | Reports | Chains | Earliest Stratum | Coupled? | Books | Representative Snippet |
|---:|---:|---:|---|---|---|
| 0 | 7 | 13 | 351-400 AH | YES | 14032,15033,15220,15339,16054 | قَالَ: كُنْتُ مَعَ أَبِي عِنْدَ رَسُولِ اللَّهِ ص فَقَالَ ع يَكُونُ بَعْدِي اثْنَا عَشَرَ  |
| 1 | 6 | 18 | 301-350 AH | YES | 11005,15084,15220,15339,16054 | بَيْنَا أَبِي جَالِسٌ وَ عِنْدَهُ نَفَرٌ إِذَا اسْتَضْحَكَ حَتَّى اغْرَوْرَقَتْ عَيْنَاهُ  |
| 2 | 4 | 3 | 301-350 AH | no | 11005,15220,15339 | يَكُونُ تِسْعَةُ أَئِمَّةٍ بَعْدَ الْحُسَيْنِ بْنِ عَلِيٍّ تَاسِعُهُمْ قَائِمُهُمْ. |
| 3 | 4 | 10 | 351-400 AH | YES | 15084,15220,15339 | أَنَّ رَسُولَ اللَّهِ ص قَالَ يَكُونُ بَعْدِي اثْنَا عَشَرَ خَلِيفَةً ثُمَّ تَكَلَّمَ بِشَ |
| 4 | 4 | 6 | 351-400 AH | YES | 15033,15220,15339,27045 | قَالَ: كُنْتُ عِنْدَ رَسُولِ اللَّهِ ص وَ هُوَ يَخْطُبُ وَ عَمِّي جَالِسٌ بَيْنَ يَدَيْهِ  |
| 5 | 3 | 5 | 301-350 AH | YES | 11005,15220,15339 | سَمِعْتُ عَبْدَ اللَّهِ بْنَ جَعْفَرٍ الطَّيَّارِ يَقُولُ‌ كُنَّا عِنْدَ مُعَاوِيَةَ أَنَا |
| 6 | 3 | 5 | 301-350 AH | YES | 11005,15339,27045 | كُنْتُ أَنَا وَ أَبُو بَصِيرٍ وَ مُحَمَّدُ بْنُ عِمْرَانَ مَوْلَى أَبِي جَعْفَرٍ ع فِي مَن |
| 7 | 3 | 5 | 351-400 AH | YES | 15339,16054,27045 | قال إنك محدث آنس و إن هذا شي‌ء ما سألني عنه أحد قبلك نعم عهد إلينا نبينا 6 أن يكون من بعده |
| 8 | 2 | 1 | 301-350 AH | no | 11005,15339 | سَمِعْتُ أَبَا جَعْفَرٍ ع يَقُولُ‌ نَحْنُ اثْنَا عَشَرَ إِمَاماً مِنْهُمْ حَسَنٌ وَ حُسَيْ |
| 9 | 2 | 2 | <=300 AH | YES | 11005,86022 | قَالَ رَسُولُ اللَّهِ ص‌ مِنْ وُلْدِيَ اثْنَا عَشَرَ نَقِيباً نُجَبَاءُ مُحَدَّثُونَ مُفَه |
| 10 | 2 | 3 | 301-350 AH | YES | 11005,15220 | حَلَفْتُ فِيمَا بَيْنِي وَ بَيْنَ نَفْسِي أَلَّا آكُلَ طَعَاماً بِنَهَارٍ أَبَداً حَتَّى ي |
| 11 | 2 | 0 | 351-400 AH | no | 15084,15220 | أَخْبَرَنَا مُحَمَّدُ بْنُ عُثْمَانَ قَالَ حَدَّثَنَا الْمُقَدَّمِيُ‌ [1] عَنْ عَاصِمِ بْن |
| 12 | 2 | 0 | 351-400 AH | no | 16054,27045 | حدثنا محمد بن علي قال حدثني علي بن عبد الله الوراق الرازي رضي الله عنه قال حدثنا سعد بن عب |
| 13 | 2 | 1 | 351-400 AH | no | 15339,16054 | قال‌ أتيت النبي 6 فسمعته يقول إن هذا الأمر لا ينقضي حتى يملك اثنا عشر خليفة و قال كلمة خفي |
| 14 | 2 | 0 | 351-400 AH | no | 16054,27045 | حدثني محمد بن علي رضي الله عنه قال حدثنا زياد بن جعفر الهمداني قال أخبرنا علي بن إبراهيم ب |
| 15 | 2 | 2 | 351-400 AH | no | 15339,27045 | قَالَ يَكُونُ بَعْدِي اثْنَا عَشَرَ خَلِيفَةً قَالَ مَكْحُولٌ نَعَمْ وَ ذَكَرَ لَفْظَةً أُ |
| 16 | 2 | 0 | 351-400 AH | no | 15339,27045 | حَدَّثَنَا عَبْدُ اللَّهِ بْنُ مُحَمَّدٍ الصَّائِغُ قَالَ حَدَّثَنِي أَبُو الْحُسَيْنِ أَح |
| 17 | 2 | 1 | 351-400 AH | no | 27035,27045 | قَالَ: يَكُونُ بَعْدَ الْحُسَيْنِ تِسْعَةُ أَئِمَّةٍ تَاسِعُهُمْ قَائِمُهُمْ. |
| 18 | 2 | 2 | 351-400 AH | YES | 15339,27045 | قَالَ: سَأَلْتُهُ عَنْ قَوْلِ اللَّهِ عَزَّ وَ جَلَ‌ وَ إِذِ ابْتَلى‌ إِبْراهِيمَ رَبُّهُ  |
| 19 | 2 | 1 | 351-400 AH | no | 14032,15339 | قال: سمعت أبا جعفر عليه السلام يقول: نحن اثنا عشر اماما من آل محمد كلهم محدثون بعد رسول ال |
| 20 | 1 | 1 | 401-460 AH | no | 10083 | خرج أمير المؤمنين عليه‌السلام إلى الحيرة فقال : لتصلن هذه بهذه وأومى بيده إلى الكوفة والحي |
| 21 | 1 | 1 | 301-350 AH | no | 11005 | سَمِعْتُ عَلِيَّ بْنَ الْحُسَيْنِ ع يَقُولُ‌ إِنَّ اللَّهَ‌ خَلَقَ مُحَمَّداً وَ عَلِيّاً  |
| 22 | 1 | 2 | 301-350 AH | no | 11005 | كُنْتُ حَاضِراً لَمَّا هَلَكَ أَبُو بَكْرٍ وَ اسْتَخْلَفَ عُمَرَ أَقْبَلَ يَهُودِيٌّ مِنْ  |
| 23 | 1 | 1 | 351-400 AH | no | 15220 | أَنَّهُ قَالَ: لَا تَسْتَوْحِشُوا فِي طَرِيقِ الْهُدَى لِقِلَّةِ أَهْلِهِ. وَ فِي‌ قَوْلِ  |
| 24 | 1 | 4 | 351-400 AH | no | 15220 | قَالَ رَسُولُ اللَّهِ ص‌ إِنَّ اللَّهَ عَزَّ وَ جَلَّ اخْتَارَ مِنْ كُلِّ شَيْ‌ءٍ شَيْئاً  |
