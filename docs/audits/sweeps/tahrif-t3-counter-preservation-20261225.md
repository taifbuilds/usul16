# Sweep T3 Forensic Sweep: Counter-Evidence — Preservation, Recitation-as-Circulated & Qur'an Criterion (41 Chained Books)

- **Generated:** 2026-12-25T01:49:54.135727+00:00
- **Queries (16):** `اقرا كما يقرا الناس`, `اقرءوا كما علمتم`, `كما يقرا الناس`, `وافق كتاب الله`, `خالف كتاب الله`, `ما وافق كتاب الله`, `فخذوا بما وافق كتاب الله`, `اعرضوه على كتاب الله`, `اعرضوه على القران`, `القران واحد`, `نزل القران على حرف`, `كذبوا اعداء الله`, `لا ياتيه الباطل`, `ما بين الدفتين`, `بين اللوحين`, `كتاب الله بين اظهركم`
- **Quarantined works included:** `False` (excluded parallels: Biḥār `71860` = **446** hadiths; ʿAyyāshī `12013` = **25** pages)

## 1. Corpus Census Totals

| Metric | Count |
|---|---:|
| Total primary matching reports (Four Books + Stage 2) | **58** |
| Four Books reports | 28 |
| Stage 2 staged primary reports | 30 |
| Total parsed chains | **64** |
| Distinct primary books represented | 22 |
| Collapsed unique narrative families (Tier 1: 3-gram) | **49** |
| Merged paraphrase clusters (Tier 2: TF-IDF ≥ 0.55) | **42** (5 multi-family merges) |
| Families flagged `high_textual_coupling` | **4** |
| Unique resolved non-Maʿṣūm narrators audited in Rijāl join | **68** |

## 2. Chronological Stratification (Primary Layers Only)

| Compiler Stratum | Primary Reports | Unique Families (by Earliest Stratum) |
|---|---:|---:|
| <=300 AH | 12 | 11 |
| 301-350 AH | 14 | 12 |
| 351-400 AH | 13 | 13 |
| 401-460 AH | 19 | 13 |
| >460 AH | 0 | 0 |
| unknown | 0 | 0 |

**Excluded non-primary layers (`modern_mustadrak` / `editorial_supplement` / `author_commentary`):**
- `27045:editorial_supplement`: 3
- `15084:editorial_supplement`: 2
- `27047:modern_mustadrak`: 2
- `86698:editorial_supplement`: 2
- `15220:editorial_supplement`: 1
- `15046:author_commentary`: 1
- `15339:editorial_supplement`: 1
- `15035:editorial_supplement`: 1
- `27035:editorial_supplement`: 1

## 3. Split Gap Taxonomy

| Category | Chains | Details |
|---|---:|---|
| `textual_irsal_gaps` | **25** | pronoun_unresolved=44, anonymous_rajul=6, mursal_opening=3 |
| `defined_collective_rosters` | **4** | 4 nodes |
| `ambiguous_homonyms` | **34** | 44 nodes |
| `mashyakha_or_inherited_openings` | **2** | abbreviated / inherited openings |

**Top Unresolved / Ambiguous Surface Bottlenecks:**

| Surface Form (Normalised) | Occurrences |
|---|---:|
| `وما` | 4 |
| `منصور بن حازم` | 4 |
| `حماد` | 4 |
| `محمد بن عبد الله بن جعفر الحمیری` | 4 |
| `عما اخبرت به الرسل` | 3 |
| `وسالته` | 3 |
| `سهل بن زیاد` | 2 |
| `عبد الله بن سنان` | 2 |
| `محمد بن اسماعیل` | 2 |
| `ابی بصیر` | 2 |
| `ابن ابی عمیر` | 2 |
| `محمد بن الحسین` | 2 |
| `الحسن بن سعید` | 2 |
| `محمد بن اسماعیل القرشی عمن` | 2 |
| `ابیه ابی رافع` | 2 |

## 4. Sensitivity Analysis & Vertex-Disjoint Independent Paths (Stratified by Survival)

| Survival Tier | Mode | Resolved Chains | Per-Chain Disjoint | Tier 1 Family-Capped | Tier 2 Family-Capped | All-Chains Upper Bound |
|---|---|---:|---:|---:|---:|---:|
| `unbroken_individually_attested` | `conservative` | 0 | **0** | **0** | **0** | 0 |
| `unbroken_individually_attested` | `most_probable` | 0 | **0** | **0** | **0** | 0 |
| `unbroken_individually_attested` | `max_dependence` | 0 | **0** | **0** | **0** | 0 |
| `non_broken` (unbroken + conditional) | `conservative` | 28 | **14** | **14** | **13** | 23 |
| `non_broken` (unbroken + conditional) | `most_probable` | 28 | **14** | **14** | **13** | 23 |
| `non_broken` (unbroken + conditional) | `max_dependence` | 28 | **14** | **14** | **13** | 19 |
| `all_resolved_chains` | `conservative` | 51 | **28** | **28** | **25** | 41 |
| `all_resolved_chains` | `most_probable` | 51 | **27** | **27** | **25** | 40 |
| `all_resolved_chains` | `max_dependence` | 51 | **26** | **26** | **24** | 33 |

### Top *Madār* / Bottleneck Concentrations (`conservative`, all chains)

| Narrator | Distinct Reports | Distinct Chains | Distinct Books |
|---|---:|---:|---:|
| إبراهيم بن هاشم أبو إسحاق القمي (`p:332`) | 5 | 5 | 1 |
| علي بن إبراهيم بن هاشم (`p:7781`) | 5 | 5 | 1 |
| أحمد بن محمد بن أبي نصر (`p:803`) | 5 | 5 | 3 |
| الحلبي (`p:15224`) | 4 | 4 | 3 |
| الحسين بن سعيد الأهوازي (`p:3406`) | 4 | 4 | 2 |
| صفوان الجمال (`p:5896`) | 4 | 4 | 2 |
| محمد بن أبي عمير زياد (`p:9985`) | 4 | 4 | 1 |
| عبد الله بن مسكان (`p:7126`) | 3 | 3 | 3 |
| محمد بن أبي عمير (`p:9983`) | 3 | 3 | 3 |
| أبو علي الأشعري (`p:14496`) | 2 | 4 | 2 |
| محمد بن یعقوب الکلینی (`p:16355`) | 2 | 4 | 2 |
| الريان بن الصلت (`p:4619`) | 2 | 4 | 2 |
| صفوان بن يحيى (`p:5894`) | 2 | 4 | 2 |
| الفضل بن شاذان (`p:9317`) | 2 | 4 | 2 |
| محمد بن عبد الجبار (`p:10985`) | 2 | 2 | 2 |

## 5. Programmatic Rijāl Survival Classification (100% of Chains)

| Structural Bucket | Chain Count |
|---|---:|
| `unbroken_individually_attested` | **0** |
| `conditional_only` | **37** |
| `broken_by_rijal` | **2** |
| `broken_by_gap` | **25** |

### `conditional_only` Breakdown (chains may carry >1 condition)

| Condition Category | Chains Affected |
|---|---:|
| `unmentioned_or_late_only_tawthiq` | 24 |
| `ambiguous_homonym` | 20 |
| `unresolved_surface` | 20 |
| `disputed_27444_criticism` | 4 |
| `compiler_father_or_qummi_prior` | 3 |
| `collective_iddah` | 1 |
| `mashyakha_or_inherited_opening` | 1 |

### Top Rijāl Chain-Breaking Transmitters

| Narrator & Early Verdict | Chains Broken |
|---|---:|
| سهل بن زياد (conflicting_early: taw=14028,10241,12146 vs tad=14028,14010) | 2 |

### Complete Verbatim List of `unbroken_individually_attested` Chains (0)

_None._

### Top Near-Miss `conditional_only` Chains Failing on Exactly ONE Condition (showing 6 of 6)

1. **`alkafi-10646:c1`** — 11005 (الكافي- ط الاسلامية) v6:p67 · AH≤329 · fam `3` · **Single condition:** `إبراهيم بن هاشم أبو إسحاق القمي:unmentioned_in_early_rijal` · [source](https://lib.eshia.ir/11005/6/67)
   - **Isnād:** عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ أَبِي نَصْرٍ قَالَ:
   - **Matn:** سَأَلْتُ أَبَا الْحَسَنِ ع عَنْ رَجُلٍ طَلَّقَ امْرَأَتَهُ بَعْدَ مَا غَشِيَهَا بِشَهَادَةِ عَدْلَيْنِ فَقَالَ لَيْسَ هَذَا بِطَلَاقٍ فَقُلْتُ جُعِلْتُ فِدَاكَ- كَيْفَ طَلَاقُ السُّنَّةِ فَقَالَ يُطَلِّقُهَا إِذَا طَهُرَتْ مِنْ حَيْضِهَا قَبْلَ أَنْ يَغْشَاهَا
2. **`alkafi-3576:c1`** — 11005 (الكافي- ط الاسلامية) v2:p630 · AH≤329 · fam `14` · **Single condition:** `إبراهيم بن هاشم أبو إسحاق القمي:unmentioned_in_early_rijal` · [source](https://lib.eshia.ir/11005/2/630)
   - **Isnād:** عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنِ ابْنِ أَبِي عُمَيْرٍ عَنْ عُمَرَ بْنِ أُذَيْنَةَ عَنِ الْفُضَيْلِ بْنِ يَسَارٍ قَالَ:
   - **Matn:** قُلْتُ لِأَبِي عَبْدِ اللَّهِ ع إِنَّ النَّاسَ يَقُولُونَ إِنَّ الْقُرْآنَ نَزَلَ عَلَى سَبْعَةِ أَحْرُفٍ فَقَالَ كَذَبُوا أَعْدَاءُ اللَّهِ وَ لَكِنَّهُ نَزَلَ عَلَى حَرْفٍ وَاحِدٍ مِنْ عِنْدِ الْوَاحِدِ[1].
3. **`staged:14032:1:129:88226:c0`** — 14032 (عيون أخبار الرضا) v1:p129 · AH≤381 · fam `34` · **Single condition:** `عبد الواحد بن محمد بن عبدوس النيسابوري:unmentioned_in_early_rijal` · [source](https://lib.eshia.ir/14032/1/129)
   - **Isnād:** حدثنا عبد الواحد بن محمد بن عبدوس النيسابوري العطار رضي الله عنه بنيسابور في شعبان سنة اثنين وخمسين وثلاثمأة
   - **Matn:** قال: علي بن محمد بن قتيبة النيسابوري عن الفضل شاذان قال: سئل المأمون علي بن موسى الرضا عليهما السلام أن يكتب له محض الاسلام على سبيل الايجاز والاختصار فكتب عليه السلام له أن محض الاسلام شهادة أن لا إله إلا الله وحده لا شريك له الها واحدا أحدا فردا صمدا، قيوما 
4. **`istibsar-4097:c1`** — 11002 (الإستبصار) v3:p288 · AH≤460 · fam `5` · **Single condition:** `عثمان بن عيسى:unmentioned_in_early_rijal` · [source](https://lib.eshia.ir/11002/3/288)
   - **Isnād:** ما رواه الحسين بن سعيد عن عثمان بن عيسى عن سماعة بن مهران قال :
   - **Matn:** سألته عن رجل طلق امرأته ثلاثا في مجلس واحد فقال : إن رسول الله صلى‌الله‌عليه‌وآله رد على عبد الله بن عمر امرأته طلقها ثلاثا وهي حائض فأبطل رسول الله صلى الله عليه وآله ذلك الطلاق وقال : كل شئ خالف كتاب الله والسنة رد إلى كتاب الله والسنة.
5. **`tahdhib-10326:c1`** — 10083 (تهذيب الأحكام) v8:p55 · AH≤460 · fam `5` · **Single condition:** `عثمان بن عيسى:unmentioned_in_early_rijal` · [source](https://lib.eshia.ir/10083/8/55)
   - **Isnād:** الحسين بن سعيد عن عثمان بن عيسى عن سماعة بن مهران قال :
   - **Matn:** سألته عن رجل طلق امراته ثلاثا في مجلس واحد فقال : ان رسول الله صلى‌الله‌عليه‌وآله رد على عبد الله بن عمر امرأته طلقها ثلاثا وهي حائض فابطل رسول الله صلى‌الله‌عليه‌وآله ذلك الطلاق وقال : كل شئ خالف كتاب الله والسنة رد إلى كتاب الله والسنة.
6. **`tahdhib-8278:c1`** — 10083 (تهذيب الأحكام) v7:p22 · AH≤460 · fam `8` · **Single condition:** `ambiguous_homonym:عبد الله بن سنان` · [source](https://lib.eshia.ir/10083/7/22)
   - **Isnād:** الحسن بن محبوب عن عبد الله بن سنان عن ابى عبد الله عليه‌السلام قال :
   - **Matn:** سمعته يقول : من اشترط شرطا مخالفا لكتاب الله عزوجل فلا يجوز له على الذي اشترط عليه ، والمسلمون عند شروطهم فيما وافق كتاب الله عزوجل ،

## 6. Top Narrative Families & Documentary Coupling

| Fam | Reports | Chains | Earliest Stratum | Coupled? | Books | Representative Snippet |
|---:|---:|---:|---|---|---|
| 0 | 3 | 3 | <=300 AH | YES | 11005,15101,86022 | قَالَ رَسُولُ اللَّهِ ص‌ إِنَّ عَلَى كُلِّ حَقٍّ حَقِيقَةً وَ عَلَى كُلِّ صَوَابٍ نُوراً ف |
| 1 | 2 | 2 | 401-460 AH | YES | 10083,11002 | من لم يكن معه هدي وافرد رغبة عن المتعة فقد رغب عن دين الله. فهذه الاخبار كلها تدل على ان ا |
| 2 | 2 | 2 | 351-400 AH | no | 10083,11021 | المسلمون عند شروطهم إلا كل شرط خالف كتاب الله عزوجل فلا يجوز. |
| 3 | 2 | 2 | 301-350 AH | YES | 10083,11005 | سألت ابا الحسن عليه‌السلام عن رجل طلق امرأته بعد ما غشيها بشهادة عدلين قال : ليس هذا طلاقا |
| 4 | 2 | 2 | 401-460 AH | no | 10083,11002 | من طلق ثلاثا في مجلس فليس بشئ ومن خالف كتاب الله رد إلى كتاب الله ، وذكر طلاق ابن عمر. فهذ |
| 5 | 2 | 2 | 401-460 AH | no | 10083,11002 | سألته عن رجل طلق امراته ثلاثا في مجلس واحد فقال : ان رسول الله صلى‌الله‌عليه‌وآله رد على ع |
| 6 | 2 | 2 | 401-460 AH | YES | 10083,11002 | من طلق امراته ثلاثا في مجلس وهي حائض فليس بشئ وقد رد رسول الله صلى‌الله‌عليه‌وآله طلاق عبد |
| 7 | 2 | 2 | 301-350 AH | no | 11005 | كُلُّ شَيْ‌ءٍ خَالَفَ كِتَابَ اللَّهِ عَزَّ وَ جَلَّ رُدَّ إِلَى كِتَابِ اللَّهِ عَزَّ وَ  |
| 8 | 1 | 1 | 401-460 AH | no | 10083 | سمعته يقول : من اشترط شرطا مخالفا لكتاب الله عزوجل فلا يجوز له على الذي اشترط عليه ، والمس |
| 9 | 1 | 2 | 401-460 AH | no | 10083 | كنت عند ابى عبد الله عليه‌السلام فأتاه رجل فسأله عن رجل تزوج امرأة فماتت قبل ان يدخل بها ا |
| 10 | 1 | 0 | 401-460 AH | no | 11002 | وقد روي عنهم عليهم‌السلام أنهم قالوا إذا جاءكم عنا حديثان فاعرضوهما على كتاب الله فما وافق |
| 11 | 1 | 2 | 401-460 AH | no | 11002 | كنت عند أبي عبد الله عليه‌السلام فأتاه رجل فسأله عن رجل تزوج امرأة فماتت قبل أن يدخل بها أ |
| 12 | 1 | 1 | 301-350 AH | no | 11005 | سَمِعْتُ أَبَا عَبْدِ اللَّهِ ع يَقُولُ‌ مَنْ خَالَفَ كِتَابَ اللَّهِ وَ سُنَّةَ مُحَمَّدٍ |
| 13 | 1 | 1 | 301-350 AH | no | 11005 | إِنَّ الْقُرْآنَ وَاحِدٌ نَزَلَ مِنْ عِنْدِ وَاحِدٍ وَ لَكِنَّ الِاخْتِلَافَ يَجِي‌ءُ مِنْ |
| 14 | 1 | 1 | 301-350 AH | no | 11005 | قُلْتُ لِأَبِي عَبْدِ اللَّهِ ع إِنَّ النَّاسَ يَقُولُونَ إِنَّ الْقُرْآنَ نَزَلَ عَلَى سَ |
| 15 | 1 | 1 | 301-350 AH | no | 11005 | سَأَلْتُ أَبَا عَبْدِ اللَّهِ ع- عَنْ تَنْزِيلِ الْقُرْآنِ قَالَ اقْرَءُوا كَمَا عُلِّمْتُ |
| 16 | 1 | 1 | 301-350 AH | no | 11005 | قَرَأَ رَجُلٌ عَلَى أَبِي عَبْدِ اللَّهِ ع وَ أَنَا أَسْتَمِعُ حُرُوفاً مِنَ الْقُرْآنِ لَ |
| 17 | 1 | 1 | 301-350 AH | no | 11005 | سَمِعْتُهُ يَقُولُ‌ مَنِ اشْتَرَطَ شَرْطاً مُخَالِفاً لِكِتَابِ اللَّهِ فَلَا يَجُوزُ لَهُ |
| 18 | 1 | 1 | 301-350 AH | no | 11005 | سَأَلْتُهُ عَنِ الشَّرْطِ فِي الْإِمَاءِ أَلَّا تُبَاعَ وَ لَا تُورَثَ وَ لَا تُوهَبَ فَقَ |
| 19 | 1 | 1 | 301-350 AH | no | 11005 | خَطَبَ أَمِيرُ الْمُؤْمِنِينَ ع [وَ رَوَاهَا غَيْرُهُ بِغَيْرِ هَذَا الْإِسْنَادِ وَ ذَكَر |
| 20 | 1 | 1 | 351-400 AH | no | 11021 | قَالَ أَبُو عَبْدِ اللَّهِ ع‌ لَا طَلَاقَ إِلَّا عَلَى السُّنَّةِ إِنَّ عَبْدَ اللَّهِ بْن |
| 21 | 1 | 2 | 351-400 AH | no | 27045 | قَالَ رَسُولُ اللَّهِ ص‌ إِنَّ جَبْرَئِيلَ ع نَزَلَ عَلَيَّ بِكِتَابٍ فِيهِ خَبَرُ الْمُلُ |
| 22 | 1 | 3 | <=300 AH | no | 86022 | قال : أ ما إنّي لا أقول لك : إنّه يفعل ، ولكن إن شاء فعل [5] . [515] 25 . حسين ، عمّن ذكره |
| 23 | 1 | 1 | <=300 AH | no | 27041 | قال : ( لا تَدري لَعَلَّ الله يحدِثُ بَعدَ ذلك أمراً ) [٥] ثم قال : كلما خَالف كتاب الله و |
| 24 | 1 | 1 | <=300 AH | no | 27041 | قال : قرأت في كتاب لعلي عليه‌السلام أن رسول الله صلى‌الله‌عليه‌وآله قال : « أنه. سيكذب علي |
