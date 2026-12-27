# Twelve Imams, designation and succession in the rebuilt hadith shelf

**Research record for 26 December 2026 · v4 · Judge Mode 3.1**  
The jobs crossed midnight in London. The sweep files retain the requested date tag and their actual UTC generation times on 27 December. Local revision 7614b70. The database was opened with mode=ro and PRAGMA query_only = ON.

**Question.** Do the attributed utterances establish a sequence of twelve, fix the personal identity of each, show that the whole list was available before the succession crisis, and independently attest the birth and identity of the last? These are separately testable claims. A reader interested in the result can start with the four-level judgment and Logical Reduction near the end of the main text.

**Citation key.** K1391 means alkafi-1391, F5400 means faqih-5400. S plus a number denotes the local staged_reports.id, including text-only collections. Book numbers are source_book_id. Volume precedes the page or the inclusive span of the split record. A number in the middle of a long row can be an embedded report. Direct page citations take precedence over the chain parsed for that row. Arabic between guillemets comes from the stated row or page, preserving letters and vocalization with whitespace folded. Translations and summaries are mine. The schedules give edition warnings, chain checks, overlaps, and an inventory of unresolved textual matches. NOT_RETRIEVED means that the specific evidence was not recovered.

## Pass 1. The record before grading

### 1. Search, coverage and the unit of evidence

The stock presets are unchanged from v3. They search the Four Books and 45 staged chain-bearing works. They are precision filters. Their topic names do not certify the content of every hit. Separately, I ran query_topic_hadiths for count (A), names (B), birth, agents and concealment (C), appointment (N), and alternative counts and succession disputes (D). I retained both the standard result and the full retrieval channel before any biographical or grade filter. The searches overlap. None of their columns can be summed across claims.

The inventory is **107 books, 351,903 rows in the split tables and 308,950 library pages**. The page denominator includes reference works. There are 90,407 core/Biḥār rows, 28,639 staged rows from the chained shelf and 232,857 collection rows. The standard topic denominator is **351,862** because it omits 41 rejected fragments. A separate normalized pattern scan visited all 351,903 matns, including those fragments. This is full shelf coverage by search, not a claim of perfect semantic recall. Pages, footnotes, broken numerals, missing headings, inserted isnāds, and overlapping excerpts remain distinct risks. The scan produced the following candidates before textual adjudication.

| Channel | Whole-table pattern hits | Full working census hits in different books |
| --- | --- | --- |
| A | 2294 | 88 |
| B | 1022 | 93 |
| C | 1808 | 93 |
| N | 6617 | 87 |
| D | 3505 | 93 |

The API search includes headings, ditto text and phrase matches. Its default per-query limit is 5,000 per index. It also limits returned secondary members per group, skips automatic orphan probes above 1,200 hits and evaluates only a prefix of the primary ledger. I disabled the latter shortcuts for the audit by retrieving uncapped rows, using group_reports with the read-only database for origin probes, and scoring separate explicit sets. The API columns below give its original unprobed counts. The other columns give the final working census. A probe can add an earlier parallel or join previously separate groups.

| Search | API hits | API groups | Working hits | Final groups | Early | Monograph | Orphan | Derivative → early | Probe additions | Short orphans |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 4127 | 2049 | 4127 | 2039 | 834 | 541 | 664 | 1691 | 703 | 23 |
| Bf | 8222 | 6275 | 3727 | 2241 | 1046 | 559 | 636 | 1452 | 1141 | 32 |
| C | 2571 | 1432 | 2571 | 1422 | 695 | 326 | 401 | 821 | 345 | 11 |
| N | 4283 | 2278 | 4283 | 2257 | 1032 | 628 | 597 | 1588 | 748 | 33 |
| D | 3228 | 1731 | 3228 | 1717 | 995 | 351 | 371 | 1233 | 605 | 19 |

For B, uncapping returned 18,813 rows. The isolated four-letter query dominated the channel. Bf keeps every other cue, requires the spaced or zero-width-separated letters in the actual matn for a hit unique to that query, and adds the independent B pattern scan after excluding flagged supplements and rejected fragments. The result is a separately defined candidate universe. In particular, 8,222 → 6,275 and 3,727 → 2,241 are different runs. No claim of 2,241 complete lists follows. The raw API and uncapped B rows remain available. A, C, N and D retained their uncapped candidate sets. The early, monograph and orphan columns are the engine's early_primary, unchained_monograph and late_compendium_orphan. Some unmarked prose can receive the monograph label. An early origin means a matching text in an eligible book, even when the parser supplied no usable isnād. A short orphan lacks enough identifying words for a probe.

**Where the copies went.** Each cell gives raw collection rows attached to an early group / attached to a standalone monograph group / left in a candidate orphan group. A row can itself head its group. The API field secondary_requotes_collapsed also counts unattached secondary records. I counted actual placements using the full membership lists. Every derivative row has zero additional transmission weight.

| Collection | A | Bf | C | N | D |
| --- | --- | --- | --- | --- | --- |
| 71860 بحار الأنوار - ط دارالاحیاء التراث | 553/166/381 | 667/230/446 | 226/77/255 | 430/140/236 | 303/93/196 |
| 11025 وسائل الشيعة - ط آل البیت | 51/3/9 | 44/5/14 | 84/4/15 | 31/2/3 | 118/5/11 |
| 71660 الوافي | 75/0/0 | 45/0/5 | 114/0/18 | 160/0/2 | 324/0/39 |
| 10565 جامع أحاديث الشيعة | 62/17/31 | 180/33/48 | 164/26/54 | 74/11/15 | 142/34/34 |
| 71405 إثبات الهداة بالنصوص و المعجزات | 338/43/160 | 174/12/77 | 56/10/36 | 380/54/166 | 73/12/35 |
| 71664 البرهان في تفسير القرآن | 64/16/18 | 41/31/9 | 22/13/10 | 44/19/13 | 36/9/6 |
| 12024 تفسير نور الثقلين | 75/8/10 | 45/18/6 | 40/11/5 | 36/8/5 | 35/3/3 |
| 11015 مستدرك الوسائل | 13/12/16 | 24/22/23 | 19/25/20 | 8/4/7 | 23/22/16 |
| 13244 مستدرك عوالم العلوم و المعارف | 220/33/79 | 122/39/44 | 54/16/25 | 230/42/124 | 103/38/85 |
| 86805 عوالم العلوم و المعارف | 206/39/39 | 59/11/20 | 11/0/4 | 103/34/131 | 20/6/20 |
| 16007 الجواهر السنية | 5/0/4 | 12/0/5 | 1/1/4 | 0/0/1 | 1/0/0 |
| 27083 الإيقاظ من الهجعة بالبرهان على الرجعة | 4/2/7 | 3/1/5 | 0/0/2 | 2/0/0 | 1/1/4 |
| 16028 حلية الأبرار في أحوال محمد و آله الأطهار | 22/5/7 | 32/5/15 | 28/6/8 | 85/8/11 | 52/6/7 |
| 86666 تأويل الآيات الظاهرة | 3/1/9 | 4/1/7 | 2/2/3 | 5/2/12 | 2/0/3 |

The engine compares stripped text and rare-word overlaps, including excerpts. Its orphan search samples distinctive words and caps hits per lookup. A failed probe is a research lead. It does not establish a lost original or late composition. One counterexample is Bf group 199, which joins the long tablet K1385 to the short K1391 and F5400. The short report cannot supply the full wording. Conversely S311341 and S311641 in 71405, 2:239 and 2:307, are classed as orphans yet overlap the palace vision of S128581 below. They add no separate witness. The last schedule preserves the algorithm's output including such errors.

**Historical layers.** Below, each cell gives matching preset rows / T1 families placed at their earliest compiler stratum. A date is the engine's compiler proxy. A collection attributed to an early transmitter can survive only through a later recension. None of these dates is an authenticated manuscript date or an automatic terminus for the narrated event.

| Preset | ≤300 | 301–350 | 351–400 | 401–460 | >460 | Unknown |
| --- | --- | --- | --- | --- | --- | --- |
| A | 4 / 4 | 14 / 12 | 163 / 122 | 29 / 22 | 5 / 4 | 0 / 0 |
| B | 13 / 13 | 46 / 44 | 111 / 100 | 80 / 73 | 25 / 23 | 0 / 0 |
| C | 2 / 2 | 17 / 16 | 38 / 31 | 46 / 37 | 0 / 0 | 0 / 0 |

### 2. The numerical traditions

**Early attributed notebooks.** In the ʿAbbād material, the frame includes «حدّثني [4] محمّد بن عليّ بن إبراهيم الصيرفي أبو سمينة» (86022 1:138). S106395 has «وعليّاً وأحد عشر من ولده» (86022 1:139). K1388 likewise qualifies the eleven as descendants. The raised S106396 reads «مِن ولدي أحد عشر نقيباً» (86022 1:139). S106398 adds ʿAlī separately to the Prophet and eleven of his descendants. In the same textual neighbourhood a report can thus describe an inclusive roster or count only descendants. The frame and the individual report must both be transmitted. The notebook date 250 assigned by the engine cannot date the extant composite. The edition describes consultation of Biḥār at 86022 1:109. Dependence of a particular numeral on that consultation is NOT_RETRIEVED.

**Ṣaffār.** In 15136 1:339, within S110084, the transmission begins anew at «حدثنا أبو طالب عن عثمان بن عيسى» (15136 1:339). Muḥammad b. ʿImrān attributes «نحن اثنا عشر محدثا» (15136 1:339) to Abū ʿAbd Allāh. Abū Baṣīr presses him to confirm hearing it and separately refers to Abū Jaʿfar. K1402 puts Samāʿa after ʿUthmān b. ʿĪsā. S106036 names Abū Ṭālib as ʿAbd Allāh b. al-Ṣalt and includes Samāʿa but says «نَحْنُ اثْنَا عَشَرَ مَهْدِيّاً» (S106036 · 27045 2:335). The printed 339 segment cannot borrow Samāʿa from either parallel. S110085 at 1:340 embeds an opening within the matn, ending in Zurāra's report of twelve Imams described as recipients of communication. Compare K1389 and K1396. The wording concerning descendants needs separate adjudication below. On the compiler proxy, explicit numerical language is present at the Ṣaffār layer (290). Scope and exact wording vary.

**Imam-attributed formulations.** K1392 describes twelve legatees after Muḥammad. K1393 makes ʿAlī say «أَنَا وَ أَحَدَ عَشَرَ مِنْ صُلْبِي» (K1393 · 11005 1:532–533). K1394 and K1395 refer back to the preceding chain. K1397 has «يَكُونُ تِسْعَةُ أَئِمَّةٍ بَعْدَ الْحُسَيْنِ بْنِ عَلِيٍّ تَاسِعُهُمْ قَائِمُهُمْ.» (K1397 · 11005 1:533). K1398 says «نَحْنُ اثْنَا عَشَرَ إِمَاماً مِنْهُمْ حَسَنٌ وَ حُسَيْنٌ» (K1398 · 11005 1:533). K1401 places twelve legatees in a vision. S106000 explicitly begins with ʿAlī and ends with the ninth descendant of al-Ḥusayn. S106043 has six past and six remaining. Each formulation supplies a different degree of specificity. A muḥaddath, a guided one, a chief, a legatee, a ruler and a designated Imam are not interchangeable solely by arithmetic.

**Prophetic political-count routes inside these books.** In S121573 Jābir b. Samura hears «يَكُونُ بَعْدِي اثْنَا عَشَرَ أَمِيراً» (S121573 · 15339 2:469). His father supplies the quieter clause. S105948, S117734 and S123437 preserve the same question and answer through Ziyād b. ʿIlāqa and ʿAbd al-Malik b. ʿUmayr, with differences in the upper names. S104968 has a damaged junction. S104527 has «اثْنَا عَشَرَ خَلِيفَةً كُلُّهُمْ مِنْ قُرَيْشٍ» (S104527 · 15220 1:119–120). S105340 names al-Nuʿmānī in an embedded opening. The Ibn Masʿūd question represented in S121567 invokes the chiefs of Israel. These are public Prophetic succession traditions in Imami compilations. The companion endpoint and language distinguish them from K1397 and K1398. Neither a Qurashī restriction nor a parallel with Israel fixes the later names.

| Checked row | End of opening or embedded start | sunni_books | unlisted |
| --- | --- | --- | --- |
| S121573 · 15339 2:469 | دَّثَنِي عَمِّي إِبْرَاهِيمُ بْنُ مُحَمَّدٍ عَنْ زِيَادِ بْنِ عِلَاقَةَ وَ عَبْدِ الْمَلِكِ بْنِ عُمَيْرٍ عَنْ جَابِرِ بْنِ سَمُرَةَ | — | ابو بکر احمد بن محمد بن عبید النیسابوری |
| S105948 · 27045 1:272 | دَّثَنَا عَمِّي إِبْرَاهِيمُ بْنُ مُحَمَّدٍ عَنْ زِيَادِ بْنِ عِلَاقَةَ وَ عَبْدِ الْمَلِكِ بْنِ عُمَيْرٍ عَنْ جَابِرِ بْنِ سَمُرَةَ | — | — |
| S117734 · 14032 2:54 | ل: حدثنا أبو القاسم هارون اسحاق يعنى الهمداني قال: حدثني عمى إبراهيم بن محمد عن زياد بن علاقه وعبد الملك بن عمير عن جابر بن سمره (2) | — | — |
| S123437 · 15033 1:387 | نيسابوري، قال: حدثنا أبو القاسم هارون بن إسحاق، قال: حدثنا عمي إبراهيم بن محمد، عن زياد بن علاقة وعبد الملك بن عمير، عن جابر بن سمرة | — | ابو القاسم هارون بن اسحاق |
| S104968 · 16054 1:49–50 | وري قال حدثنا أبو القاسم هارون بن إسحاق يعني الهمداني قال حدثني إبراهيم بن محمد عن زياد بن علاقة و عبد الملك بن عمير بن جابر بن سمرة | — | — |
| S104527 · 15220 1:119–120 | مُعَاوِيَةَ قَالَ حَدَّثَنَا زِيَادُ بْنُ خَيْثَمَةَ عَنِ الْأَسْوَدِ بْنِ سَعِيدٍ الْهَمْدَانِيِّ عَنْ جَابِرِ بْنِ سَمُرَةَ قَالَ | — | عمرو بن خالد بن فروخ الحرانی |
| S105340 · 15084 1:127–128 | مَا أَخْبَرَنِي بِهِ أَبُو عَبْدِ اللَّهِ أَحْمَدُ بْنُ عُبْدُونٍ الْمَعْرُوفُ بِابْنِ الْحَاش… | — | — |
| S121567 · 15339 2:466–467 | قَ بْنِ رَاهَوَيْهِ قَالَ حَدَّثَنَا يَحْيَى بْنُ يَحْيَى‌ قَالَ حَدَّثَنَا هُشَيْمٌ عَنْ مُجَالِدٍ عَنِ الشَّعْبِيِّ عَنْ مَسْرُوقٍ | — | مجالد, هشیم |
| S104936 · 16054 1:24–25 | يد عن الشعبي عن مسروق قال‌ كنا عند عبد الله بن مسعود و نعرض مصاحفنا عليه إذ يقول له فتى شاب هل عهد إليكم نبيكم6كم يكون من بعده خليفة | — | — |
| S104529 · 15220 1:120–121 | عُثْمَانُ بْنُ أَبِي شَيْبَةَ قَالَ حَدَّثَنَا حَاتِمُ بْنُ إِسْمَاعِيلَ عَنْ مُهَاجِرِ بْنِ مِسْمَارٍ عَنْ عَامِرِ بْنِ سَعْدٍ | مهاجر بن مسمار | — |
| S104533 · 15220 1:122–123 | َزَّارِ قَالَ حَدَّثَنَا حَمَّادُ بْنُ زَيْدٍ عَنْ مُجَالِدِ بْنِ سَعِيدٍ عَنِ الشَّعْبِيِّ عَنْ جَابِرِ بْنِ سَمُرَةَ السُّوَائِيِّ | مجالد بن سعید | — |
| S105348 · 15084 1:133–134 | للَّهِ بْنُ جَعْفَرٍ الرَّقِّيُّ قَالَ حَدَّثَنَا عِيسَى بْنُ يُونُسَ‌ عَنْ مُجَالِدِ بْنِ سَعِيدٍ عَنِ الشَّعْبِيِّ عَنْ مَسْرُوقٍ‌ | مجالد بن سعید | — |
| S105955 · 27045 1:279 | الَ حَدَّثَنَا عَبْدُ الْعَزِيزِ بْنُ أَبَانٍ‌ قَالَ حَدَّثَنَا سُفْيَانُ الثَّوْرِيُّ عَنْ جَابِرٍ عَنِ الشَّعْبِيِّ عَنْ مَسْرُوقٍ | عبد العزیز بن ابان | — |
| S121580 · 15339 2:471 | كٌ عَنْ سِمَاكٍ وَ عَبْدِ اللَّهِ بْنِ عُمَيْرٍ وَ حُصَيْنِ بْنِ عَبْدِ الرَّحْمَنِ قَالُوا سَمِعْنَا جَابِرَ بْنَ سَمُرَةَ يَقُولُ‌ | العلاء بن سالم | — |
| S121585 · 15339 2:472 | ا سُفْيَانُ بْنُ حُسَيْنٍ عَنْ سَعِيدِ بْنِ عَمْرِو بْنِ أَشْوَعَ عَنْ عَامِرٍ الشَّعْبِيِّ عَنْ جَابِرِ بْنِ سَمُرَةَ السِّوَائِيِّ | سعید بن عمرو بن اشوع, مبشر بن عبد الله بن رزین | — |
| S121586 · 15339 2:472 | َزِينٍ قَالَ حَدَّثَنَا سُفْيَانُ بْنُ حُسَيْنٍ عَنْ سَعِيدِ بْنِ عَمْرِو بْنِ أَشْوَعَ عَنِ الشَّعْبِيِّ عَنْ جَابِرِ بْنِ سَمُرَةَ | سعید بن عمرو بن اشوع, عمر بن عبد الله بن رزین | — |
| S104943 · 16054 1:29 | يد الخدري قال سمعت رسول الله6يقول‌ أهل بيتي أمان لأهل الأرض كما أن النجوم أمان لأهل السماء قيل يا رسول الله فالأئمة بعدك من أهل بيتك | شقیق البلخی | القاضی ابو اسماعیل جعفر بن الحسین البلخی |

A register label sunni_books means that biographical identification used that dictionary channel. Unlisted denotes a name unresolved in that register. Neither label proves the bearer’s affiliation, grades his testimony, or demonstrates another independent recension. A Shīʿī compiler can transmit a public companion tradition, and a Sunni dictionary can identify a bearer of a lineage-specific report. S104943 is a useful control for the latter.

### 3. What counts as naming all twelve?

The narrow test requires each personal name, in order, for the line from ʿAlī to the last Muḥammad, within one continuous attributed account. It allows a spelled-out given name with a contextual family identification. A name merely said to have been uttered, a title, a name count or an eponym is separately recorded. A longer devotional list may include people outside the roster. Its genre and speaker remain material.

**Khiḍr.** K1383 attributes the narrative to Abū Jaʿfar II through Abū Hāshim. The testimony ends «عَلَى رَجُلٍ مِنْ وُلْدِ الْحَسَنِ لَا يُكَنَّى وَ لَا يُسَمَّى» (K1383 · 11005 1:525–526). K1384 says «مِثْلَهُ سَوَاءً» (K1384 · 11005 1:526–527) and preserves the reply «لَقَدْ حَدَّثَنِي- قَبْلَ الْحَيْرَةِ بِعَشْرِ سِنِينَ.» (K1384 · 11005 1:526–527). K1384 supplies a retrospective timing statement and a cross-reference, not another complete verbatim ending. If the perplexity means the crisis around 260, the report claims earlier transmission. The identification of the crisis, the accuracy of the interval and the transmission of exactly this ending are distinct assumptions. S104468 has «رَجُلٍ مِنْ وُلْدِ الْحُسَيْنِ لَا يُسَمَّى وَ لَا يُكَنَّى» (15220 1:60), a broader descent. S105996, S117757, S119240 and S128203 provide further controls. This is strong evidence for a literary tradition naming predecessors while withholding a final personal name.

**Different tablet accounts.** K1391 is a report of seeing a list. It says «فَعَدَدْتُ اثْنَيْ عَشَرَ آخِرُهُمُ الْقَائِمُ» (K1391 · 11005 1:532) and «ثَلَاثَةٌ مِنْهُمْ مُحَمَّدٌ وَ ثَلَاثَةٌ مِنْهُمْ عَلِيٌ‌[1].» (K1391 · 11005 1:532). F5400 says «أَحَدُهُمْ اَلْقَائِمُ» (F5400 · 11021 4:180) and gives four named ʿAlī. The short witnesses at 27045 1:311–313, including «ثَلَاثَةٌ مِنْهُمْ مُحَمَّدٌ وَ أَرْبَعَةٌ مِنْهُمْ عَلِيٌّ» (27045 1:312), have to be read inside S105995. They cannot all inherit its first parsed chain. The additional cross-reference on 1:312 reads «وَ ذَكَرَ حَدِيثَ اللَّوْحِ كَمَا ذَكَرْتُهُ فِي هَذَا الْبَابِ مِثْلَهُ سَوَاءً» (27045 1:312). It supplies no separate verbatim version of every name. S105942 and S117728–S117729 also attest the short form.

In the extended K1385 version Jābir describes copying and comparing a text. Its own recital uses «وَ فَضَّلْتُ وَصِيَّكَ عَلَى الْأَوْصِيَاءِ» (K1385 · 11005 1:527–528) for the first successor and ends «الْحَسَنَ وَ أُكْمِلُ ذَلِكَ بِابْنِهِ م‌ح‌م‌د» (K1385 · 11005 1:527–528). The identification is substantial, but a personal name for the first man in that recital would have to be supplied from context. S104471, S105995, S117724 and S105360 require comparison at the end. For example S105995 reads «الْحَسَنَ ثُمَّ أُكْمِلُ ذَلِكَ بِابْنِهِ رَحْمَةً لِلْعَالَمِينَ» (S105995 · 27045 1:308–313). The omitted name cannot be restored silently. The distinct S124967 wording has «وَ الْخَلَفُ مُحَمَّدٌ» (S124967 · 27725 1:291–292) and S131296 is a related transmission. Neither supplies a fresh verbatim transcript of K1385.

**A white sheet naming mothers.** S105994 describes al-Bāqir calling for Jābir during his final illness. In this account Jābir is allowed to look but handling is restricted. It includes «أَبُو الْقَاسِمِ مُحَمَّدُ بْنُ الْحَسَنِ هُوَ حُجَّةُ اللَّهِ» (27045 1:307). S117723 prints «أبو القاسم محمد الحسن هو حجه الله» (S117723 · 14032 2:47–48). The missing patronymic particle is retained. This is a separate form from K1385's comparison scene. Jābir’s availability at that bedside is an additional historical question. Independent dating of the encounter is NOT_RETRIEVED.

**Named primary selections.** The personal-name ledger contains the following positive textual cases. All are kept irrespective of later grading. Their physical routes are assessed below.

- S105927 and S105055 have the light vision with «الْحَسَنِ بْنِ عَلِيٍّ وَ م‌ح‌م‌د بْنِ الْحَسَنِ الْقَائِمِ» (27045 1:252) and «و محمد بن الحسن القائم» (16054 1:153). The parallel S117749 has «والحسن بن على والحجه بن الحسن القائم» (S117749 · 14032 2:60–61). The difference survives within a closely related transmission.
- S105994 and S117723 are the white-sheet versions just described. The engine places these and the Kamāl light vision in the 351–400 compiler band. This is direct evidence of named forms by that band on the supplied dating, independently of their claimed earlier settings.
- S105363 transmits a will that orders the succession to «ابْنِهِ مُحَمَّدٍ الْمُسْتَحْفَظِ مِنْ آلِ مُحَمَّدٍ» (S105363 · 15084 1:150–151). It continues with further Mahdīs. The continuation is evidence for the author's wording in this report and matters to the institutional interpretation.
- S128539 has Salmān hearing «ثُمَّ ابْنُهُ مُحَمَّدُ بْنُ الْحَسَنِ الْهَادِي الْمَهْدِيُّ» (15165 1:449). Contrast the related S105217 «فُلَانٌ سَمَّاهُ بِاسْمِهِ ابْنُ الْحَسَنِ الْمَهْدِىُّ،» (S105217 · 16063 1:6–8). S128581 separately names the line in the palace vision, ending «وَ لِشِيعَةِ ابْنِهِ مُحَمَّدٍ الْمَهْدِيِّ مِنْ بَعْدِهِ.» (15165 1:476). The two Dalāʾil routes and the speakers in their matns must be kept distinct.

The core ledger tests complete name sequences in attributed narratives, including embedded testimony. A more restrictive rule requiring the Prophet or Imam personally to recite the whole list would class the Jābir reading separately. S117742, 14032 2:57–59, gives «ثم الحسن بن على ثم محمد بن الحسن» (14032 2:58) in an answer transmitted from Ibn Abī al-Hudhayl. The attribution to Jaʿfar via al-Aʿmash is appended by equivalence. S106039 and S121606 give the son of al-Ḥasan at the corresponding point. I do not transfer the exact words of the first answer to the appended Imam attribution. S132165 is a visitation text. S117462 gives the final title. S105238 (16063 1:30–31) gives «الْحَسَنُ بْنُ عَلِيٍّ؛ وَ الْخَلَفُ مِنْهُمُ الْحُجَّةُ لِلَّهِ؛» (S105238 · 16063 1:30–31), and the close S104484 ends in a title. S104973 uses identity by namesake. These all matter to the reception of a fixed roster.

**Unchained and late witnesses.** Sulaym 15224 1:300 within S351718 has «ثم محمد بن الحسن مهدي الامة.» (15224 1:300). Iḥtijāj 10412 1:69 has «مَهْدِيُّ أُمَّتِي مُحَمَّدُ بْنُ الْحَسَنِ صَاحِبُ الزَّمَانِ» (10412 1:69). Manāqib 16066 1:268, S354639, names Muḥammad in a sequence of epithets. The Tuḥaf 15139 1:248 hit S351184 begins as a maxim about pursuing a goal through disobedience. It cannot be counted as an appointment. This check concerns that hit alone. S334831 in 13244 11:843 names ʿUyūn and Ikmāl, while S181104 in 11015 10:369 cites Ibn Ṭāwūs’s Iqbāl for a visitation. The name in a prayer and a statement of succession in a first-person encounter are different kinds of testimony. All collection rows, including Biḥār, carry zero independent chain weight.



### 4. The individual transitions

The appointment chapters of 11005, volume 1, run continuously from K760 to K862. All were retrieved via the chapter channel. The general texts K753–759 precede them. Witness to a book, a sign, a testament or funeral instructions must be distinguished from an express appointment. A five-word overlap scan against the full shelf supplied further leads for each chapter. The parallels below were checked in their own words. N.controls records their routes.

| Recipient | Evidence in the appointment chapters | Force of the statement and parallel control |
|---|---|---|
| ʿAlī | «سَلِّمُوا عَلَى عَلِيٍّ بِإِمْرَةِ الْمُؤْمِنِينَ» (K760 · 11005 1:292) | Title conferred. S115066, 12015 1:389, has a raised version. K764 concerns transmitted knowledge. |
| al-Ḥasan | «أَوْصَى إِلَى ابْنِهِ الْحَسَنِ» (K769 · 11005 1:297–298) | K769 reports books, weapon and further instructions. K771–772 use the deposit with Umm Salama. A testament may cover more than one kind of authority. |
| al-Ḥusayn | «وَ اخْتَرْتُ أَنَا الْحُسَيْنَ» (K777 · 11005 1:300–302) | An explicit choice in an address to Muḥammad b. ʿAlī. K776 and K778 also concern death and burial. |
| ʿAlī b. al-Ḥusayn | «فَلَمَّا رَجَعَ عَلِيُّ بْنُ الْحُسَيْنِ ع دَفَعَتْهَا إِلَيْهِ.» (K781 · 11005 1:304) | Documents delivered through Umm Salama. K779–780 describe a different intermediary. The similar handover at K772 has a different recipient. |
| Muḥammad al-Bāqir | «يَا مُحَمَّدُ احْمِلْ هَذَا الصُّنْدُوقَ» (K783 · 11005 1:305) | The contents matter. S109719 and S109724 in 15136 1:200–201 have different routes into the chest narrative. The deposit is an indirect sign. |
| Jaʿfar | «هَذَا وَ اللَّهِ قَائِمُ آلِ مُحَمَّدٍ» (K793 · 11005 1:307) | The continuation applies standing after the previous Imam to each Imam. K788 charges Jaʿfar with care of the companions. K794 says why a witnessed will was wanted. |
| Mūsā | «عَلَيْكُمْ بِهَذَا فَهُوَ وَ اللَّهِ صَاحِبُكُمْ بَعْدِي.» (K806 · 11005 1:310) | The indicated person is Abū al-Ḥasan. Compare the gesture in K800 and the wider testament in K807. |
| ʿAlī al-Riḍā | «هَذَا عَلِيٌّ سَيِّدُ وُلْدِي» (K811 · 11005 1:311) | Hishām draws a succession inference from this and the kunya. K815 gives a direct response. S105267 and S127931 preserve al-Ṣaḥḥāf’s scene and expand Aḥmad’s name. |
| Muḥammad al-Jawād | «فَأَشَارَ بِيَدِهِ إِلَى أَبِي جَعْفَرٍ» (K836 · 11005 1:321) | A response to who succeeds, followed by the age objection. S127960, 27035 2:276, explicitly goes through Muḥammad b. Yaʿqūb. |
| ʿAlī al-Hādī | «الْأَمْرُ مِنْ بَعْدِي إِلَى ابْنِي عَلِيٍّ.» (K841 · 11005 1:323) | The later of the narrated journeys gives the designation. S127982, 27035 2:298, runs through Muḥammad b. Yaʿqūb. |
| al-Ḥasan al-ʿAskarī | «لَا صَاحِبُكُمْ بَعْدِيَ الْحَسَنُ.» (K845 · 11005 1:325–326) | K851 gives a recognition inference at a mourning gathering. K853 explicitly designates. S127998 and S128006, 27035 2:314,318, both name Muḥammad b. Yaʿqūb. |
| Successor of al-ʿAskarī | K858 asks «هَلْ لَكَ وَلَدٌ فَقَالَ نَعَمْ» (K858 · 11005 1:328). K859 has «أَرَانِي أَبُو مُحَمَّدٍ ابْنَهُ وَ قَالَ هَذَا صَاحِبُكُمْ مِنْ بَعْدِي.» (K859 · 11005 1:328). | K858 proceeds to a question of where to inquire. K859 combines son, sight and appointment. S128040, 27035 2:348, names Muḥammad b. Yaʿqūb. S105459, 15084 1:234, repeats ʿAmr’s report. |

These transitions are not evidentially fungible. A person can know a present successor through an individual testament without possessing the entire future series. Equally, the preservation of an early segment cannot certify every later transition.

### 5. Birth, sight, mediation, restriction and public knowledge

**Separate the acts.** K857 reports notices before the father's death. K858 has a claim to a child and the answer Medina. K859 identifies the displayed child as successor. K874 has the same named route but uses a pronoun. K862 narrates a Persian man's service and a child shown by a maid, with «فَقَالَ هَذَا صَاحِبُكُمْ» (K862 · 11005 1:329). K876 is an abbreviated related account, with differences in the names. K865 attributes «أَنَّهَا رَأَتْهُ لَيْلَةَ مَوْلِدِهِ وَ بَعْدَ ذَلِكَ.» (K865 · 11005 1:330–331) to Ḥakīma. K864, K867–870, K872, K875 and K877 preserve other claims of varying directness. K871 explicitly distinguishes hearing that another saw him from seeing him oneself. None of those observations by itself establishes the identity of a child at all later dates.

K861 includes a reported message after the killing of al-Zubayrī and then a chronological statement «وَ وُلِدَ لَهُ وَلَدٌ سَمَّاهُ م‌ح‌م‌د» (K861 · 11005 1:329). It is unsafe to attribute the entire appended dating formula to the speaker of the first-person message. S106165 has the third-day presentation «وُلِدَ لِأَبِي مُحَمَّدٍ ع وَلَدٌ فَسَمَّاهُ مُحَمَّداً فَعَرَضَهُ عَلَى أَصْحَابِهِ يَوْمَ الثَّالِثِ» (27045 2:431). S106173 reports a letter to Aḥmad b. Isḥāq, «وُلِدَ لَنَا مَوْلُودٌ فَلْيَكُنْ عِنْدَكَ مَسْتُوراً» (27045 2:434). Original autograph and independent date of dispatch are NOT_RETRIEVED. S105480 concerns congratulation on a birth. It does not say the congratulator saw delivery.

**The agency reports.** K860 and K866 have Ḥamdān al-Qalānisī asking al-ʿAmrī. The description of a neck comes from the answer. K863 places ʿAbd Allāh b. Jaʿfar al-Ḥimyarī with Abū ʿAmr at Aḥmad b. Isḥāq’s. The text includes a prior account of «الْعَمْرِيُّ وَ ابْنُهُ ثِقَتَانِ» (K863 · 11005 1:329–330), then the specific question «أَنْتَ رَأَيْتَ الْخَلَفَ مِنْ بَعْدِ أَبِي مُحَمَّدٍ» (K863 · 11005 1:329–330) and an affirmative reply. The attribution of authority and the sighting are embedded in the same narrative. Its end also mentions a shaykh whose name the compiler has forgotten. That tail cannot supply a named independent confirmation.

S106188 has the analogous setting, neck gesture and refusal to pursue the name «إِيَّاكَ أَنْ تَبْحَثَ عَنْ هَذَا» (S106188 · 27045 2:441–442). It says al-ʿAmrī without supplying a personal name in the quoted encounter. S106183 is different. Al-Ḥimyarī expressly asks **Muḥammad b. ʿUthmān** and the reply includes «آخِرُ عَهْدِي بِهِ عِنْدَ بَيْتِ اللَّهِ الْحَرَامِ» (S106183 · 27045 2:440). S106182 and S106184 contain adjacent pilgrimage material. Shared relay through al-Ḥimyarī limits independence, even when the described occasion or agent differs. Equating the son in S106183 with Abū ʿAmr in K863 erases a distinction in the evidence. S106238 concerns payments to Muḥammad b. ʿUthmān. S106241 reports a request through al-Rūḥī after his death. These concern mediation. An agent's activity does not entail direct observation of the principal.

**Disclosure.** K878 and K856 distinguish al-Ḥasan from the successor after him. K879 associates knowledge of the name with its diffusion. K880 uses a negative description. K881 gives «صَاحِبُ هَذَا الْأَمْرِ لَا يُسَمِّيهِ بِاسْمِهِ إِلَّا كَافِرٌ.» (K881 · 11005 1:333). The object is called the holder of this affair. K881 alone supplies neither the ordinal twelve nor a final personal name. K863 supplies a rationale within its own exchange, «وَ إِذَا وَقَعَ الِاسْمُ وَقَعَ الطَّلَبُ» (K863 · 11005 1:329–330). Applying that context to every naming restriction is a further inference. K1385 and K861 preserve separated letters. A report explicitly writing a name, a reciter uttering it publicly and an intended ban on disclosure need not describe the same act.

### 6. Divergent counts and uncertainty

**The seven.** The notebook header at 86022 1:253 reads «جعفر بن محمّد بن شريح الحضرمي ، عن ذريح المحاربي» (86022 1:253). The immediate unit is S106740 on 1:266–269, opening with Jaʿfar from Dharīḥ and a pronominal question. It first enumerates through Muḥammad b. ʿAlī, then refers to the interlocutor’s present Imam. After an intervening account it says «سبعةَ أوصياءَ أئمّةً مفترَضةً طاعتُهم ، سابعهم [4] القائم» (86022 1:268) and «ثمّ بعد القائم أحد عشر [6] مهديّاً من ولد الحسين» (86022 1:268). The passage invokes divine discretion and the question about the seventh is repeated. The closing parallel through ʿAbd Allāh b. Ṭalḥa has a separate addition. Its placeholder cannot be turned into a personal name for Dharīḥ’s version. The text raises a real issue of structure. It is not simply a list of the first seven surnames in a twelve-name recital.

S105759 at 15084 1:478 gives eleven Mahdīs after the Qāʾim. S105363 gives twelve Imams followed by twelve Mahdīs, and directs a further handover. S106083, on its own attribution to Jaʿfar, explicitly explains «إِنَّمَا قَالَ اثْنَا عَشَرَ مَهْدِيّاً وَ لَمْ يَقُلْ اثْنَا عَشَرَ إِمَاماً» (27045 2:358) and calls them people from the Shīʿa. That is an internal distinction between offices. It does not change another report's numeral. By contrast S106000 and S106043 use Mahdīs of the line itself.

**An important correction.** K1393 and «أَنَا وَ أَحَدَ عَشَرَ مِنْ صُلْبِي أَئِمَّةٌ مُحَدَّثُونَ‌» (15220 1:60) agree on the number. The claim of a thirteen-Imam reading at that pair is not sustained by these checked lines. The consequential alternatives are K1399 «إِنِّي وَ اثْنَيْ عَشَرَ مِنْ وُلْدِي وَ أَنْتَ يَا عَلِيُّ» (K1399 · 11005 1:534), S106398 «إنّي وأحد عشر من ولدي وأنت يا عليّ» (86022 1:140), and S105353 at 15084 1:139, whose opening has eleven descendants and whose subsequent clause has «فَإِذَا ذَهَبَ الِاثْنَا عَشَرَ مِنْ وُلْدِي» (15084 1:139). K1400 has twelve chiefs among the Prophet’s descendants where S106396 has eleven. K1389 and K1396 also apply descent language to the collective. A headcount above twelve follows only under a disjoint literal reading of the ancestry phrases. These passages do not spell out an extra officeholder by name.

**Ismāʿīl, ʿAbd Allāh and Mūsā.** The Zayd material at 86022 1:196–197 contains the language of badāʾ and «أن يكون من [1] بعدي فأبى ربّي إلاّ أن يكون موسى ابني» (86022 1:197). A wish for Ismāʿīl and its refusal differ from an already operative designation. S106526 rejects the continued-life claim in its own terms. K4530, K4534 and K4576 include death or burial contexts. K807 includes several persons in a testament. It does not call them all Imams.

K922 gives Hishām b. Sālim’s account, identifying his companion by titles, first Ṣāḥib al-Ṭāq and then Abū Jaʿfar al-Aḥwal. They visit ʿAbd Allāh b. Jaʿfar, test him on zakāt and leave «بَاكِينَ حَيَارَى لَا نَدْرِي إِلَى أَيْنَ نَتَوَجَّهُ وَ لَا مَنْ نَقْصِدُ» (K922 · 11005 1:351–352). Hishām later has an exchange with Mūsā and is told «سَلْ تُخْبَرْ وَ لَا تُذِعْ» (K922 · 11005 1:351–352). The scene records both initial uncertainty and eventual confidence. It cannot be cited as if the speakers remained without a candidate. Nor may the secrecy instruction be projected backward as proof they knew throughout.

The report from ʿAlī b. Yaqṭīn in 10241 1:154 has «فَدَعَا زُرَارَةُ ابْنَهُ عُبَيْداً» (10241 1:154), with conflicting views and the elder-son rule. At 1:155 the report via Durust has «إِنَّ زُرَارَةَ شَكَّ فِي إِمَامَتِي» (10241 1:155). At 1:156 a distinct answer expresses hope for him in the category of one who left home in migration. The account through Muḥammad b. ʿAbd Allāh b. Zurāra at 27045 1:75–76 has the dispatch and appeal to the codex. The separately transmitted answer attributed to al-Riḍā on 1:75 says «إِنَّ زُرَارَةَ كَانَ يَعْرِفُ أَمْرَ أَبِي» (27045 1:75) and makes permission for disclosure the inquiry. Both readings must be kept. The neighbouring compiler argument is not another Imam witness.

**Other structural claims.** In 10241 1:350–351 the interlocutor reports Zayd affirming «الْأَئِمَّةُ أَرْبَعَةٌ ثَلَاثَةٌ مَضَوْا [1] وَ الرَّابِعُ هُوَ الْقَائِمُ!» (10241 1:351) and then reports Jaʿfar's rejection of his view. This is a narrated dispute, not an unqualified saying of Jaʿfar endorsing four. The texts about stopping at Mūsā are more specific than the generic use of Qāʾim in K793. S105287 says «ابْنِي هَذَا يَعْنِي أَبَا الْحَسَنِ ع هُوَ الْقَائِمُ» (15084 1:48) followed by the filling of the earth with equity. S105288 adds the sword. S105276 gives the counter-reading «فَكُلُّنَا قَائِمٌ» (15084 1:41) and directs transactions toward ʿAlī. S108340 and S108380 transmit al-Riḍā reporting Ibn Abī Ḥamza’s claim about his father. At 10241 1:458 a report through an unnamed man has al-Riḍā reject a claim of non-death. The testimony addressed to Abū Ḥafṣ at «فَكَشَفْتُهُ فَرَأَيْتُهُ مَيِّتاً» (27045 1:38) is embedded in an unmarked passage. Its opening cannot be inferred from the surrounding polemic.

**From al-Hādī to al-ʿAskarī.** K850 describes an expectation about the living Abū Jaʿfar. K845 denies the proposed candidate and identifies al-Ḥasan. K846 uses the funeral prayer as a sign. K847–848 use the formula «أَحْدِثْ لِلَّهِ شُكْراً فَقَدْ أَحْدَثَ فِيكَ أَمْراً.» (K847 · 11005 1:326). K851 gives the observers’ inference. K853 reports Abū Hāshim's reflection on the analogy with Mūsā and Ismāʿīl, then the speaker’s response «وَ أَبُو مُحَمَّدٍ ابْنِي الْخَلَفُ مِنْ بَعْدِي» (K853 · 11005 1:327). Expectation, discovery, reassignment and a divinely changed prior appointment are distinguishable hypotheses.

**After al-ʿAskarī.** The long K1325 unit, 11005 1:503–506, contains the administrative search and surveillance. Page 505 reports «قُسِمَ مِيرَاثُهُ بَيْنَ أُمِّهِ وَ أَخِيهِ جَعْفَرٍ» (11005 1:505) and continued official inquiry. K863 distinguishes the ruler's understanding from the agent's alleged private sight. K873 nests Jaʿfar’s reported denial inside Sīmā’s answer. K871 reports that Jaʿfar saw him twice through a speaker who expressly denies seeing him himself. The Abū al-Adyān segment at 27045 2:475–476 has a child demand «تَأَخَّرْ يَا عَمِّ فَأَنَا أَحَقُّ بِالصَّلَاةِ عَلَى أَبِي» (27045 2:475) and then pray. S106198 begins earlier with another narrative. Its opening chain cannot simply be assigned to this embedded scene. The narrative notice at 27035 2:336–337 distinguishes general visibility from the asserted private child. It is contextual prose. A communication at 15084 1:285 in S105506 refers to «الشَّكِّ وَ الْحَيْرَةِ فِي وُلَاةِ أُمُورِهِمْ» (15084 1:285). The notices at 15220 1:21 and 27045 1:16 attest that perplexity was a concern in the compilers’ settings. They cannot provide population shares or a census of private knowledge in 260.

K891 gives «سِتَّةَ أَيَّامٍ أَوْ سِتَّةَ أَشْهُرٍ أَوْ سِتَّ سِنِينَ» (K891 · 11005 1:338) for the bewilderment and absence. In S104470 the body reads «سَبْتٌ مِنَ الدَّهْرِ» (15220 1:61). The short alternatives in the note to that page belong to the Kāfī comparison. Neither wording by itself dates the public end of concealment.

### 7. Pairwise conflict register

A tag applies only to the paired propositions in its row. The premises in the right column are conditions for reconciliation, not findings that the conditions obtained. The logical tests specify the same time, referent and respect where necessary.

| Paired evidence | Tag | Judgment or exact extra premise |
|---|---|---|
| K1393 / S104469 | ikhtilaf | Chain and wording differ. Both have the speaker plus eleven. |
| K1399 / S106398 and K1400 / S106396 | ikhtilaf | Twelve versus eleven descendants or chiefs. S105353 preserves a mixed number. Priority is open. |
| K1389, K1396 / K1393 | taarud_zahiri | The collective descent predicate must be non-distributive, or the surface count must reflect a variant. Otherwise ʿAlī cannot be one of his descendants. |
| K1399 / a total of twelve including ʿAlī in S106000 | taarud_zahiri | One must take the descendants inclusively or accept a numeral change. A literal disjoint count gives a different total. |
| K1391 / F5400 / S105942 | ikhtilaf | Three or four ʿAlīs, last or one of them. Including the first ʿAlī explains a possible counting convention but does not establish which wording came first. |
| K1383 / S104468 | ikhtilaf | Son's line through al-Ḥasan versus broader descent through al-Ḥusayn. |
| K1385 / S105995 and S105927 / S117749 and S128539 / S105217 | ikhtilaf | Personal name versus omission, title or placeholder. No automatic direction of change. |
| S117742 / S106039 and S121606 | ikhtilaf | Named final son versus patronymic only in the corresponding sequence. |
| S110084 / K1402 / S106036 | ikhtilaf | Presence of Samāʿa and muḥaddath versus Mahdī wording must be tracked separately. |
| Political count in S121573 / complete list in S105927 | adam_mulazama | Twelve Qurashī rulers does not specify the same individuals or the same office. |
| S106740 / K1397 and S106000 | taarud_zahiri | Seven must close a phase, or count from a different starting point, with Qāʾim in a different sense. A common exhaustive final roster would not permit both totals. |
| S105759 / S105363 and S106083 | ikhtilaf | Eleven versus twelve after the Qāʾim. A change of office cannot alone eliminate a numerical difference. |
| S105363 / finality inferred from K1397 | taarud_zahiri | Later Mahdīs must be of a distinct office or a distinct period with a narrower meaning of finality. S106083 explicitly supplies an office distinction for its own report. |
| Zayd scene in 10241 1:351 / K1398 | taarud_zahiri | Four must be a restricted contemporary series or carry a different definition of Imam. The narrative itself disputes Zayd’s claim. |
| S105287–288 / K793 and S105276 | taarud_zahiri | Generic standing can explain the title only if the universal justice and sword clauses are also deferred or non-exclusive. The title alone is insufficient. |
| Assertion of no death in 10241 1:458 / Abū Ḥafṣ scene in 27045 1:38 | tanaqud | Mūsā had died and had not died by that same time, on a literal bodily reading. The first is quoted and rejected within the report. |
| S106525 / K806 | adam_mulazama | A request for Ismāʿīl to follow does not entail that the request was granted. |
| K807 / K806 | taarud_zahiri | Legal co-executors and leadership of the community must be different roles. |
| K922’s report of ʿAbd Allāh's claim / K806 | tanaqud | If both claim the unique immediate office at the same death, the exclusive assignments are incompatible. The act of reporting the claim is compatible with rejecting it. |
| 10241 1:155 / 27045 1:75 on Zurāra | taarud_zahiri | Doubt and knowledge must concern different moments or distinguish certainty of appointment from permission to announce. |
| K850 and K847–848 / K845 and K853 | taarud_zahiri | Private designation and public recognition must have different dates, or an earlier expectation must have been provisional. |
| K922 and the Zurāra mission / a complete text in S105994 | adam_mulazama | A purported list can circulate narrowly. Its existence does not entail access by every companion. A stronger claim of universal, continuously operative knowledge would conflict with the uncertainty if genuine. |
| K863 and K1325 / K858–859 | adam_mulazama | Non-registration, inheritance and unsuccessful inspection cannot entail biological non-existence. |
| Denial attributed to Jaʿfar in K873 / K858–859 | tanaqud | On the reading “no living son at death” versus “a living son at death,” the underlying existence claims exclude each other. K858 alone predates death. Survival must be asserted separately, as in K863. |
| K871 / K873 and the funeral scene in 27045 2:475 | taarud_zahiri | Different times, failure to identify the person seen, or a distinction between public assertion and private knowledge is required. |
| K881 / K861, K1385, S105994, S106165 | taarud_zahiri | The ban must be restricted by time, audience, medium or danger, or concern a different referent. A prohibition can also be disobeyed. The evidence does not decide among these. |
| K880 / K865 and K863 | taarud_zahiri | Non-visibility must refer to a later period or to ordinary public access rather than all occasions. |
| K891 / S104470 | ikhtilaf | A finite set of durations versus an indefinite expression. |
| K891 / continued uncertainty in S105506 | taarud_zahiri | The timed interval must describe an initial phase or have a different starting point, unless the readings themselves diverged. |
| K859 / K874, K860 / K866, K862 / K876 | ikhtilaf | Differences of pronoun, gesture or source wording do not constitute additional observations. |
| Agent's credibility in K863 / actual birth and identity | adam_mulazama | Trust in a relay does not alone establish identity, parentage or survival. |



### 8. Transmission structure before classical judgments

The ledger uses one parsed chain per row to register endpoints. Its endpoint is the last non-gap non-Imam node, sometimes a compiler's informant and sometimes a person inside an embedded chain. Its endpoint counts are **machine identities**, not counts of eyewitnesses. The sensitivity engine uses every parsed chain with sufficient internal vertices. In conservative mode an unresolved vertex is local to its chain. This can split the same transmitter. Most-probable mode applies reversible priors. Max-dependence uses additional candidate and surface mergers. A partial chain can still enter the all-resolved-path calculation if it has any strictly resolved vertex. Thus even exact packing is a property of a specified graph, not proof that the voices were independent.

The table gives raw conservative ledger rows, distinct_endpoint_count and shared_lower_link_count alongside the corresponding engine sweep. The first path column is vertex packing. Subsequent columns also cap one path per T1 family. Triples run conservative / most probable / maximum dependence. An asterisk marks packing the engine did not certify maximal. U denotes machine unbroken, C conditional, R biographical break, G gap. The U and U+C subsets are selected by the conservative classifier before the identity modes vary. Interpret them only after the ungraded all-path columns. The first-chain ledger and all-chain sweep have different units. D.crisis acquires an adjacent cross-reference, whereas D.dispute includes unmarked prose filtered by the sweep. The full UID memberships and overlaps are scheduled below.

| Selection | Ledger rows | Endpoints | Shared | Sweep rows | Chains | T1 | Vertex | T1 capped | T1 U+C | T1 U |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A.core | 14 | 10 | 9 | 14 | 14 | 12 | 6/6/5 | 6/6/5 | 5/5/4 | 0/0/0 |
| A.prophetic | 9 | 5 | 5 | 9 | 16 | 4 | 3/3/3 | 3/3/3 | 3/3/3 | 0/0/0 |
| A.recensions | 20 | 12 | 16 | 20 | 21 | 13 | 7/7/7 | 7/7/7 | 6/6/6 | 0/0/0 |
| B.personal | 7 | 6 | 9 | 7 | 7 | 6 | 4/4/4 | 4/4/4 | 2/2/2 | 0/0/0 |
| B.context | 5 | 3 | 4 | 5 | 10 | 5 | 3/3/3 | 3/3/3 | 2/2/2 | 0/0/0 |
| B.cross | 19 | 14 | 21 | 19 | 36 | 14 | 8/8/8 | 8/8/8 | 6/6/6 | 0/0/0 |
| C.son | 8 | 7 | 5 | 8 | 10 | 8 | 5/4/4 | 5/4/4 | 3/3/3 | 0/0/0 |
| C.relay | 7 | 5 | 3 | 7 | 13 | 5 | 3/3/3 | 3/3/3 | 2/2/2 | 0/0/0 |
| C.agents | 3 | 2 | 1 | 3 | 4 | 3 | 2/2/2 | 2/2/2 | 2/2/2 | 0/0/0 |
| C.same | 2 | 2 | 0 | 2 | 3 | 2 | 2/2/2 | 2/2/2 | 2/2/2 | 0/0/0 |
| C.ban | 1 | 1 | 0 | 1 | 1 | 1 | 1/1/1 | 1/1/1 | 1/1/1 | 1/1/1 |
| C.more | 12 | 8 | 3 | 12 | 16 | 12 | 4/4/4 | 4/4/4 | 4/4/4 | 0/0/0 |
| N.chapters | 103 | 87 | 56 | 103 | 121 | 99 | 32*/24*/19* | 32*/24*/19* | 20*/14*/12* | 0/0/0 |
| N.select | 12 | 12 | 8 | 12 | 14 | 12 | 6/6/6 | 6/6/6 | 5/5/5 | 0/0/0 |
| N.controls | 20 | 12 | 19 | 20 | 23 | 14 | 7/6/6 | 7/6/6 | 5/5/5 | 0/0/0 |
| D.crisis | 17 | 16 | 7 | 18 | 24 | 18 | 13/9/9 | 13/9/9 | 11/7/7 | 0/0/0 |
| D.mahdism | 10 | 7 | 4 | 10 | 11 | 9 | 6/5/5 | 6/5/5 | 4/3/3 | 0/0/0 |
| D.dispute | 15 | 10 | 8 | 13 | 16 | 12 | 6/6/6 | 6/6/6 | 6/6/6 | 0/0/0 |
| D.rivals | 16 | 14 | 5 | 16 | 16 | 15 | 7/7/7 | 7/7/7 | 4/4/4 | 0/0/0 |

**Checks on dependence.** I reran the same scoring functions with explicit extra shared-capacity constraints at the packing stage. These tests keep the published v4 sweeps intact. They test dependence hypotheses specified in advance of applying any narrator praise or criticism. The extra constraint joins the indicated rows only. Its use for an unresolved name is a sensitivity assumption. We should not identify unknown persons merely because their names look alike.

| Selection | Extra joint capacities, each block separated by · | Original T1 | Constrained T1 | Constrained U+C | Constrained U |
| --- | --- | --- | --- | --- | --- |
| A.prophetic | S104527 + S104968 + S105340 + S105948 + S117734 + S121573 + S123437 · S104936 + S121567 | 3/3/3 | 2/2/2 | 2/2/2 | 0/0/0 |
| B.personal | S105927 + S105055 + S105994 + S117723 | 4/4/4 | 3/3/3 | 1/1/1 | 0/0/0 |
| C.agents | K863 + S106183 + S106188 | 2/2/2 | 1/1/1 | 1/1/1 | 0/0/0 |
| C.son | K859 + K874 · K862 + K876 | 5/4/4 | 5/4/4 | 3/3/3 | 0/0/0 |
| N.controls | K760 + S115066 · K783 + S109719 + S109724 · K811 + S105267 + S127931 · K836 + S127960 · K841 + S127982 · K845 + S127998 · K853 + S128006 · K858 + S128040 · K859 + S105459 | 7/6/6 | 7/6/6 | 5/5/5 | 0/0/0 |
| D.mahdism | K1402 + S110084 + S106036 · S106000 + S117758 | 6/5/5 | 5/5/5 | 3/3/3 | 0/0/0 |

- **A.** The public-count stress test limits both the Jābir b. Samura and the Ibn Masʿūd series to their own companion line. For the internal numerical candidate set, A.core returns distinct_endpoint_count 10 and shared_lower_link_count 9. Its dual role is surface:محمد بن الفضیل, endpoint for S110084 and intermediate in K1392. The first is especially precarious because the counted sentence on 339 belongs to an internal restart of S110084. Endpoint counts therefore do not measure independent attestations of that sentence.
- **B.** The personal-list selection is seven stored texts, six ledger endpoints, nine shared lower links and zero conservative unbroken paths. The graph's four family-capped paths include incomplete chains. The additional test groups S105994 and S117723 with S105927 and S105055 through Muḥammad b. Ibrāhīm b. Isḥāq, treated as al-Ṭālaqānī where shortened. S105055 also opens through Muḥammad b. ʿAlī b. al-Ḥusayn. The two papers and the lights remain different stories. Sharing a teacher constrains independent transmission. This test yields 3/3/3 all paths and 1/1/1 non-broken, including conditional. The B.speech control restricts the selection to direct Prophetic narrative rather than the Jābir reading. The narrower proposition still needs the words and attribution to survive together.
- **C.** C.agents returns three ledger rows, two endpoints and one shared link. The ledger labels K863 differently from the staged al-Ḥimyarī even though K863 expressly names him. Treating the common interviewer as a capacity-one vertex gives 1/1/1. This does not turn the younger agent's pilgrimage memory into the older agent's conversation. C.son additionally caps each of the abbreviated K859/K874 and K862/K876 pairs. A report by a father, a servant and a financial intermediary bears on different facts.
- **N and D.** N.chapters has 87 distinct endpoints and 56 shared lower links. The machine's eight dual-role keys are printed with both roles in the overlap schedule. D.crisis has 16 endpoints and seven shared links, including person:3593 as endpoint in K1325 and intermediate in K848. The N.controls test caps verbal parallels by episode, including the chest narrative even where the intermediate men differ. The D.mahdism cap joins the Mecca conversation and, separately, the ʿAlī-to-ninth-descendant recension. None of the selections can be added to another selection.

The investigated lines offer evidence of repeated circulation. To infer non-collusive convergence on a particular verbatim roster one would need reliable separations below the later collectors, independence from shared written exemplars and evidence for the relevant date. Several such separations fail. There is no numerical cut-off at which the model automatically awards tawātur.

## Pass 2. The standards applied to those witnesses

### 9. Before and after the rebuild

The machine data below come from the dated sweep JSON. T1 is narrative clustering, T2 the engine's paraphrase merger. MP U is the alternative unbroken chain count after priors, distinct from U-path packing. The 107-book search adds textual controls but leaves chain eligibility at the Four Books plus the 45 eligible staged works.

| Preset | Rows | Four + staged | Books hit | Chains | T1 / T2 | U/C/R/G | Near | MP U | U paths | U+C paths | All paths |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A v3 | 206 | 14 + 192 | 19 | 237 | 168 / 155 | 0/158/27/52 | 16 | 0 | 0/0/0 | 44*/42*/35* | 64*/63*/49* |
| A v4 | 215 | 14 + 201 | 20 | 236 | 164 / 145 | 0/163/32/41 | 5 | 0 | 0/0/0 | 42*/41*/34* | 56*/56*/48* |
| B v3 | 369 | 43 + 326 | 41 | 550 | 347 / 328 | 4/323/52/171 | 76 | 6 | 4/4/4 | 81*/74*/66* | 124*/116*/100* |
| B v4 | 275 | 43 + 232 | 37 | 369 | 253 / 227 | 4/216/44/105 | 25 | 6 | 4/4/4 | 64*/60*/57* | 98*/94*/84* |
| C v3 | 105 | 23 + 82 | 21 | 160 | 89 / 85 | 4/94/7/55 | 21 | 6 | 3/3/3 | 23*/21*/21* | 39*/36*/35* |
| C v4 | 103 | 23 + 80 | 20 | 112 | 86 / 81 | 4/68/11/29 | 17 | 7 | 4/4/4 | 24*/23*/23* | 34*/31*/31* |

| Question | 24 December pass 2 and 25 December baseline | Fresh check |
|---|---|---|
| Scope | Pass 2 concentrated on survival tests. The v3 JSON used the earlier Stage 2 split. | Current shelf includes 57 collection works without staged chains. The v4 matching-book column counts hits, not the search denominator. |
| Stage 2 | Rebuild log reports 27,263 rows and 25,711 chains before the HTML re-split. | 28,639 chained-shelf rows, 24,580 staged chains and 126,600 nodes. A row need not have a parsed chain. S110084 and S105995 show remaining joins. |
| Resolution | Handoff benchmark moved from 55.6% to 79.5% identified named mentions in the Four Books and from 6,224 to 14,048 fully identified chains. | The live name register has 36,713 surfaces, including 304 sunni_books and 4,504 unlisted. It is a different metric. Staged and canonical identity mechanisms differ. |
| K1391 | Pass 2 identified the conflict with override 705. The repair was already underway before v3. | The live chain has 3063. Attribution still depends on the other links. The Arabic text has not acquired a list. |
| K1384 | Pass 2 allowed a qualified cross-reference reading. | K1384 is conditional conservatively and promoted with priors in B. It does not name the last man. |
| K881 and the agents | Pass 2 favoured K881. Earlier sweeps treated the Kamāl passages as stronger machine candidates. | K881 survives on normal individual identification. S106183 requires correction of a biographical hit. S106188 is promoted only with priors in C. The agents are distinguishable. |
| Grade alignment | The handoff logs 89 repaired Mirʾāt alignments across the database. | All grade cells are freshly read from hadith_gradings. Missing cells and non-selection are different states. No attribution decision below is inferred from either. |

The older resolution percentages and alignment repairs are versioned engineering measurements from AGENT_HANDOFF, not new narrator verdicts. I did not replay migrations or isolate causal contributions of individual changes. The v3 → v4 deltas reflect the combined live snapshot. The A preset misses K1389 even though B admits it. Changes in which rows enter a matching set are not changes in which statements exist.

### 10. Individual assessment of pivotal routes

The strict test here demands a continuous chain with each person specifically identified and supported by personal evidence in early biographical texts. A familiar abbreviated name can be expanded where the evidence discriminates. A blanket preface, an assertion about a book route or a verdict on a namesake is insufficient. This restricted test is deliberately distinguished from every ruling al-Khūʾī himself might reach by additional arguments. Biographical text is used to assess identity and transmission only.

**Control links.** The table gives the operative part of the entry. The location and the subject matter more than the occurrence of a word for reliability nearby. In particular the source 14028 carries an uncorrected digital warning. All manifest caveats are given in the edition schedule.

| Subject as used | Retrieved evidence | Effect |
|---|---|---|
| Muḥammad b. Yaḥyā al-ʿAṭṭār | «محمد بن يحيى أبو جعفر العطار القمي ، شيخ أصحابنا في زمانه ، ثقة ، عين ، كثير الحديث.» (14028 1:353) | Positive once this expansion fits. |
| Muḥammad b. al-Ḥusayn b. Abī al-Khaṭṭāb | «محمّد بن الحسين بن أبي الخطاب، كوفي، ثقة.» (12146 1:379) | Controls the abbreviated link. The full form occurs in 27045 1:311. |
| al-Ḥasan b. Maḥbūb | «الحسن بن محبوب السراد، ويقال له: الزراد، ويكنى أبا علي، مولى بجيلة، كوفي، ثقة.» (14010 1:96) | The repaired person in K1391. |
| ʿAlī b. Riʾāb | «علي بن رئاب الكوفي، له أصل كبير، وهو ثقة جليل القدر.» (14010 1:151) | Positive lower link of K881. |
| al-Ṣaffār | «كان وجها في أصحابنا القميين ، ثقة ، عظيم القدر» (14028 1:354) | Relevant to the named alternate opening K1384. |
| al-Barqī | «وكان ثقة في نفسه ، يروي عن الضعفاء واعتمد المراسيل.» (14028 1:76) | Distinguish personal standing from his choice of sources. |
| Abū Hāshim Dāwūd | «أبو هاشم الجعفري رحمه‌الله كان عظيم المنزلة عند الائمة عليهم‌السلام ، شريف القدر ، ثقة» (14028 1:156) | K1383 writes the name out. K1384 must be read against it. |
| Thābit, Abū Ḥamza | «ثابت بن أبي صفية أبو حمزة الثمالي واسم أبي صفية دينار ، مولى ، كوفي ، ثقة» (14028 1:115) | Literal al-Thumālī forms have the repaired identity. The shorter kunya alone still needs context. |
| ʿAbd Allāh b. Jaʿfar al-Ḥimyarī | «عبد اللّه بن جعفر الحميري، قمي، ثقة.» (12146 1:400) | Distinguish interviewer and alleged viewer. |
| Aḥmad b. Muḥammad b. ʿĪsā | «أحمد بن محمّد بن عيسى‌ الأشعري القمّيّ، ثقة،» (12146 1:351) | Counters late-only flags when the expansion is secure. |
| Aḥmad b. Idrīs | «أحمد بن إدريس بن أحمد أبو علي الاشعري القمي كان ثقة ، فقيها ، في أصحابنا» (14028 1:92) | K806 opening. |
| Muḥammad b. ʿAbd al-Jabbār | «محمّد بن عبد الجبار، و هو ابن أبي الصهبان، قمي، ثقة.» (12146 1:391) | K806 second link. |
| Ṣafwān b. Yaḥyā | «صفوان بن يحيى أبو محمد البجلي بياع السابري ، كوفي ، ثقة ثقة ، عين.» (14028 1:197) | Written out in K836, inferred in K806. |
| Ibn Muskān | «عبد الله بن مسكان أبو محمد مولى [ عنزة ] ، ثقة ، عين» (14028 1:214) | His transmission of Sulaymān's book is expressly recorded at 14028 1:183. |
| ʿAlī b. Ibrāhīm | «علي بن إبراهيم بن هاشم أبو الحسن القمي ، ثقة في الحديث ، ثبت ، معتمد» (14028 1:260) | Personal to the son. |
| Ismāʿīl b. Mihrān | «إسماعيل بن مهران بن أبي نصر السكوني واسم أبي نصر زيد مولى ، كوفي يكنى ابا يعقوب ، ثقة معتمد عليه» (14028 1:26) | K841's speaking witness. |
| Muʿammar b. Khallād | «معمر بن خلاد بن أبي خلاد أبو خلاد بغدادي ، ثقة» (14028 1:421) | K828 has a usable lower link. |
| al-Ḥusayn b. Nuʿaym | «الحسين بن نعيم الصحاف مولى بني أسد ثقة» (14028 1:53) | K811's external chain ends before the inner quotation. |
| ʿAlī b. Yaqṭīn | «علي بن يقطين رضي الله عنه، ثقة، جليل القدر،» (14010 1:154) | The inner informant in K811. |
| Hishām b. Sālim | «هشام بن سالم الجواليقي مولى بشر بن مروان أبو الحكم ، كان من سبي الجوزجان ، روى عن أبي عبد الله وأبي الحسن عليهما‌السلام ، ثقة ثقة.» (14028 1:434) | Useful in K788 and K922, without deciding their upstream links. |
| Ibn Abī ʿUmayr | «محمّد بن أبي عمير، يكنى أبا أحمد، و اسم أبي عمير زياد، مولى الأزد، ثقة.» (12146 1:365) | Personal evidence for the K788 and K1397 routes. |

#### A. Numerical evidence

The upper frame of ʿAbbād matters even if an individual lower man is accepted. The catalogue at 14010 1:192 gives «محمد بن علي، يكنى أبا سمينة، عنه.» (14010 1:192). The personal entry at 14028 1:332 has «أبا سمينة ، ضعيف جدا ، فاسد الاعتقاد» (14028 1:332). S106396 is also raised. The K1388 chain is a separate route into related wording. It cannot borrow the notebook header or the latter's defects wholesale. K1400 is explicitly raised. In S110084 the parser's opening belongs to a different unit. K1402 cannot be treated as a clean restoration of its inner chain.

In K1389 the B machine pass attaches 14028 1:227 to ʿAbd Allāh b. Muḥammad al-Khashshāb. The page actually says «عبد الله بن محمد بن حصين الحصيني الاهوازي ، روى عن الرضا عليه‌السلام ، ثقة ثقة» (14028 1:227). That is not the named transmitter. The narrower KD selection classifies the link differently. The explicit alternate chain in K1396 and the junction in S110085 require comparison of al-Ḥasan b. Mūsā al-Khashshāb and Ibn Samāʿa, rather than automatic merger of the upper names. The entry «الحسن بن محمد بن سماعة أبو محمد الكندي الصيرفي من شيوخ الواقفة كثير الحديث فقيه ثقة» (14028 1:40) shows how affiliation and personal reliability can coexist. A bare Ibn Samāʿa still needs identification. A Wāqifī identification at a common junction would not supply an independent document.

K1393's potentially stronger opening through Aḥmad b. Muḥammad b. ʿĪsā must be distinguished from the Sahl route. Both encounter al-Ḥasan b. al-ʿAbbās. The name and topic in «الحسن بن العباس بن الحريش الرازي أبو علي روى عن أبي جعفر الثاني عليه‌السلام ، ضعيف جدا.» (14028 1:60) weigh against this transmission. S121607 hits the same difficulty. K1397 is a serious numerical candidate. Saʿīd has «سعيد بن غزوان الاسدي مولاهم ، كوفي ، أخو فضيل. روى عن أبي عبد الله عليه‌السلام ، ثقة» (14028 1:181). Ibrāhīm b. Hāshim's standing is accepted by al-Khūʾī at 14036 1:291 on cumulative grounds. That is distinct from an express early personal formula. The final Abū Baṣīr is a kunya. The later argument about Yaḥyā at 14036 21:89 does not by itself identify this occurrence. K1398 passes through Muʿallā b. Muḥammad, of whom «مضطرب الحديث والمذهب ، وكتبه قريبة.» (14028 1:418) is qualified criticism. The result for direct numerical attribution is substantial contextual evidence and no unconditional pass in the selected strict test.

#### B. Tablets and complete lists

**K1391 after repair.** The chain is «مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنِ ابْنِ مَحْبُوبٍ عَنْ أَبِي الْجَارُودِ عَنْ أَبِي جَعْفَرٍ ع عَنْ جَابِرِ بْنِ عَبْدِ اللَّهِ الْأَنْصَارِيِّ» (K1391 · 11005 1:532). Its Ibn Maḥbūb is now person:3063, with the written-out parallel «مُحَمَّدِ بْنِ الْحُسَيْنِ بْنِ أَبِي الْخَطَّابِ عَنِ الْحَسَنِ بْنِ مَحْبُوبٍ عَنْ أَبِي الْجَارُودِ» (27045 1:311). That improves the case for both abbreviated names. The KD machine record still marks Muḥammad b. al-Ḥusayn ambiguous. The early notice on Ziyād b. al-Mundhir, Abū al-Jārūd, includes «وتغير لما خرج زيد» (14028 1:170). This is affiliation evidence. It does not itself decide honesty. Al-Khūʾī at 14036 8:335 invokes al-Mufīd’s collective testimony and a tafsīr generalization. At 8:336 he notes the possible objection «بعدم ثبوت وثاقة أحمد بن محمد بن يحيى و الحسين بن أحمد بن إدريس،» (14036 8:336) to the parallel openings. Do not use this transmission to establish a reversion and then use that reversion to authenticate it.

F5400 writes out al-Ḥasan, but opens with an abbreviated book route. Its database expansion 3129, path 108, is marked proposed. It runs by Ibn al-Mutawakkil, al-Ḥimyarī and Saʿd, Aḥmad b. Muḥammad b. ʿĪsā and al-Ḥasan. Adopting the proposed reconstruction cannot fix the disputed lower link or supply twelve missing names. Short-tablet verdict **conditional attribution, explicit count, no recited roster**.

**K1383–85.** K1383 alone has a collective opening. The K1384 alternate is credible given the identified teacher, al-Ṣaffār, al-Barqī, the explicit equivalence and K1383's written Dāwūd. Remove that equivalence and the bare Abū Hāshim and speaker are underdetermined. In K1385 and S104471, S105995 and S117724 the material junction runs through Bakr b. Ṣāliḥ, ʿAbd al-Raḥmān b. Sālim and Abū Baṣīr. If Bakr is al-Rāzī, 12146 1:417 gives the Ibrāhīm connection and «بكر بن صالح الرازي مولى بني ضبة ، روى عن أبي الحسن موسى عليه‌السلام ، ضعيف.» (14028 1:109) applies. A different Bakr needs evidence. The notice on the son at 14028 1:237 and the disputed «ضعيف. و أبوه ثقة،» (27444 1:74) must be kept separate. The latter is an attributed excerpt, excluded as direct testimony. Additional upper routes do not repair the lower uncertainty. For S105238 and S104484, Dāwūd al-Raqqī receives «داود بن كثير الرقي، مولى بني أسد، ثقة.» (12146 1:336) against «داود بن كثير الرقي وأبوه كثير يكنى أبا خالد ، وهو يكنى أبا سليمان. ضعيف جدا» (14028 1:156). These are competing personal assessments (taarud_zahiri if different periods or kinds of assessment are posited). The upper names still require individual evidence.

**Named versions.** S105927 and S105055 have the same lower sequence through Ibn Hammām, Aḥmad b. Mābandādh, Aḥmad b. Hilāl, Ibn Abī ʿUmayr and al-Mufaḍḍal. Al-Ṭālaqānī and Mābandādh are material proof gaps. Compare the doctrinal charge against Ibn Hilāl, 14010 1:83, with the explicitly transmission-related «مضطرب الرواية ، لا يعبأ به.» (14028 1:416) on al-Mufaḍḍal. The parser's different endpoint label cannot override the written chain. S105994 and S117723 have al-Ḥasan/al-Ḥusayn b. Ismāʿīl and ʿAbd Allāh/ʿUbayd Allāh discrepancies in closely parallel openings. Full individual proof of the intervening men down to Abū Naḍra is NOT_RETRIEVED. The deathbed synchronism also remains unverified.

S105363 begins collectively and goes through ʿAlī b. Sinān al-Mawṣilī, Aḥmad b. Muḥammad b. al-Khalīl and Jaʿfar b. Aḥmad al-Miṣrī with a relative reference. Restoring a father's name would not establish each intermediary. S128539 begins with an anaphoric reference and proceeds through al-Minqarī, al-Dahhān, Makhūl and Rustam before the al-Aʿmash sequence. Its parallel S105217 has a different final designation. S128581 goes through the Hārūn, al-Manṣūrī and ʿĪsā b. Aḥmad sequence. The authority cited in the matn cannot replace proof of those transmitters. For both, full personal authentication is NOT_RETRIEVED. The Dalāʾil compiler date is a proxy with an explicit stratum warning. **No selected complete personal list survives the strict individual rule.** This result does not require rejecting the presence or sincerity of the reported traditions.

#### C and N. Each appointment, birth and the agents

| Link | al-Kāfī | Rows | U/C/R/G | Majlisī, Mirʾāt | Behbūdī, Ṣaḥīḥ |
| --- | --- | --- | --- | --- | --- |
| 1 | K760–K768 | 9 | 0/7/4/0 | حسن كالموثق ×1 · ضعيف ×2 · ضعيف على المشهور ×1 · مجهول ×4 · موثق ×1 | لم يخرجه ×9 |
| 2 | K769–K775 | 7 | 0/10/0/1 | NOT_RETRIEVED ×2 · حسن ×1 · ضعيف ×1 · مجهول ×1 · مرسل ×1 · مرفوع ×1 | NOT_RETRIEVED ×3 · لم يخرجه ×4 |
| 3 | K776–K778 | 3 | 0/1/2/1 | ضعيف ×3 | لم يخرجه ×3 |
| 4 | K779–K782 | 4 | 0/4/1/0 | حسن ×1 · ضعيف ×2 · مجهول ×1 | لم يخرجه ×4 |
| 5 | K783–K786 | 4 | 0/2/1/1 | NOT_RETRIEVED ×2 · ضعيف على المشهور ×1 · مجهول ×1 | NOT_RETRIEVED ×2 · لم يخرجه ×2 |
| 6 | K787–K794 | 8 | 0/6/2/0 | حسن على الظاهر ×1 · صحيح ×2 · ضعيف ×1 · ضعيف على المشهور ×1 · مجهول ×3 | صحيح ×2 · لم يخرجه ×6 |
| 7 | K795–K810 | 16 | 0/14/2/1 | NOT_RETRIEVED ×2 · إما مرسل أو مجهول ×1 · حسن ×2 · صحيح ×1 · ضعيف ×5 · ضعيف على المشهور ×1 · مجهول ×2 · مرسل ×1 · موثق ×1 | NOT_RETRIEVED ×2 · صحيح ×2 · لم يخرجه ×12 |
| 8 | K811–K826 | 16 | 0/16/5/0 | NOT_RETRIEVED ×4 · ضعيف ×4 · ضعيف على المشهور ×4 · كالسابق ×1 · مجهول ×1 · موثق ×2 | NOT_RETRIEVED ×4 · لم يخرجه ×12 |
| 9 | K827–K840 | 14 | 0/9/3/2 | صحيح ×3 · ضعيف ×6 · مجهول ×4 · مجهول وقيل ضعيف ×1 | صحيح ×3 · لم يخرجه ×11 |
| 10 | K841–K843 | 3 | 0/1/1/3 | حسن ×1 · مجهول ×2 | لم يخرجه ×3 |
| 11 | K844–K856 | 13 | 0/9/3/2 | ضعيف على المشهور ×1 · مجهول ×8 · مجهول أيض ا ×1 · مجهول أيضا ×1 · مجهول كالصحيح ×1 · مجهول وقيل ضعيف ×1 | صحيح ×1 · لم يخرجه ×12 |
| 12 | K857–K862 | 6 | 0/3/2/2 | صحيح ×1 · ضعيف على المشهور ×3 · مجهول ×1 · مختلف فيه ×1 | صحيح ×1 · لم يخرجه ×5 |

These are per-chapter chain classifications from the explicit ID sweep and per-row grades from hadith_gradings. A row can have multiple chains. A missing grade is NOT_RETRIEVED. Behbūdī's non-selection is not a criticism. The raw N result has zero U chains. Several machine conditions can be improved by the retrieved entries. The following is a separate, qualified manual adjudication.

| Link | Individual test, including the remaining condition |
|---|---|
| 1 | K760 leaves Zayd b. al-Jahm unresolved. K761's Muḥammad b. al-Fuḍayl is shared. The formula at S115066 contains a raising. A direct individual pass on this chapter selection is open. |
| 2 | K769 joins through Abān to Sulaym. The reading of Abān, documentary transmission and personal standing are separate conditions. K772 has a copy notice, shortened Sayf and Abū Bakr. The appointment is clearer than its route. |
| 3 | K777 includes Sahl, al-Daylamī and an unnamed intermediary. The explicit choice remains conditional despite the neighbouring material. |
| 4 | K781 starts with a collective and abbreviated Aḥmad and ends by Abū Bakr al-Ḥaḍramī. Accepting the collective and identifying him would strengthen document delivery, without making it an express spoken appointment. |
| 5 | K783 has Abū al-Qāsim al-Kūfī and a long family report. S109719 differs at the upper junction. S109724 names Muḥammad b. Ismāʿīl al-Qummī and has a different lower informant. These are checks on the story, not a license to splice a chain. |
| 6 | K788 is individually credible on the normal Aḥmad b. ʿĪsā expansion. Its instruction is care for the companions. K793 explicitly points to Jaʿfar, but requires the Jābir identification and assessment of an embedded ʿAnbasa continuation. |
| 7 | K806 is a strong direct candidate. The first two machine flags are answered by the entries above. Accept Ṣafwān as Ibn Yaḥyā and the Sulaymān accreditation transmitted in 10241 1:356, «أَ ثِقَةٌ هُوَ فَقَالَ كَمَا يَكُونُ الثِّقَةُ» (10241 1:356), as applying to this man. The spelling and the reliability of the assessment need that final identification. 14028 1:183 independently records Ibn Muskān’s transmission and praise. |
| 8 | K811 gains from S127931 writing out Aḥmad b. ʿĪsā. With the inner ʿAlī b. Yaqṭīn checked separately, the relay is credible. The inference is made in the scene. K815 is more explicit but encounters the contested al-Raqqī. |
| 9 | K836 has an individually supported route through the standard ʿAṭṭār → Ibn ʿĪsā → Ṣafwān expansion. This is the strongest direct gesture in the selection on that reading. K828 has the separate Muʿammar endpoint but requires resolving bare Aḥmad. K829 is an answer by the son. |
| 10 | K841 has direct wording and a credible lower witness. The distinct condition is acceptance of Ibrāhīm b. Hāshim on cumulative evidence. S127982 returns through the same source. |
| 11 | K845 has the bare ʿAlī b. Muḥammad, Bashshār and al-Nawfalī problem. S127998 varies the names. K851 has a collective observation. K853 leaves the ʿAlī and Isḥāq identifications unresolved. No unconditional route was established in this test. |
| 12 | K858 becomes strong if Aḥmad is the Qummī agent and Abū Hāshim is Dāwūd. Compare «أحمد بن إسحاق بن سعد الأشعري، قمي، ثقة.» (12146 1:397) with the expanded genealogy and association at 14028 1:91 and 14010 1:70. The affirmative answer concerns a child. K859's combined sight and designation requires separate proof. |

**Sight and agency.** K859/K874 share ʿAlī b. Muḥammad, Jaʿfar al-Kūfī, Jaʿfar al-Makfūf and ʿAmr al-Ahwāzī. Personal coverage is incomplete. K860/K866 both print Ḥamdān al-Qalānisī. The automatic mapping to Ibn Khāqān needs independent evidence before using any adverse judgment. K862/K876 leave a Persian informant unnamed in the extant wording. K865 needs the al-Ḥusayn b. Rizq Allāh and Mūsā b. Muḥammad route to Ḥakīma. S106165's unresolved Abū Ghānim and the intermediary after al-Ḥimyarī require verification. S106173 has the obscure al-Ābī and Aḥmad b. al-Ḥasan route. The letter cannot itself authenticate its alleged bearers.

In K863 the joint upper wording includes Muḥammad b. Yaḥyā. On that explicit branch the interviewer can be reached. The text credits the agent. The elder is termed «عثمان بن سعيد العمري‌ الزيات، و يقال له: السمان، يكنى أبا عمرو، جليل القدر ثقة، وكيله» (12146 1:401) and both are identified as agents at 12146 1:447. A transmission role is distinct from direct corroboration of the principal. In S106188 the father opening can be read as ʿAlī b. al-Ḥusayn b. Bābawayh (14028 1:261), alongside the probable Ibn al-Walīd (14028 1:383). This makes the report to al-Ḥimyarī credible under those resolutions. The parser stops before the embedded reply.

S106183's C pass credits Ibn al-Mutawakkil from «محمد بن موسى أبو جعفر لقبه خورا ، كوفي ، ثقة.» (14028 1:342), a different identifying description. The later positive argument at 14036 18:299–300 includes «فالنتيجة أن الرجل لا ينبغي التوقف في وثاقته.» (14036 18:300). This can support a broader assessment. It cannot be described as the early personal statement for him. The exchange still rests on Muḥammad b. ʿUthmān for the asserted sight. S106238 and S106241 both encounter Muḥammad b. ʿAlī al-Aswad. S105467 and S105581 contain abridged or embedded parts of the agency dialogue. None yields a separate secure birth observation.

**Naming.** K881 has «مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنِ الْحَسَنِ بْنِ مَحْبُوبٍ عَنِ ابْنِ رِئَابٍ عَنْ أَبِي عَبْدِ اللَّهِ» (K881 · 11005 1:333). The standard expansions are individually supported above. This is a qualified strict pass for the prohibition spoken of the holder of the affair. Applying it to a particular historical child, indefinitely and in all media, requires additional interpretation.

#### D. Adverse and competing reports under the same rule

The full header for S106740 prevents treating bare Jaʿfar as a complete author-to-Imam chain. Dharīḥ has «ذريح المحاربي، ثقة.» (14010 1:127). The specific notebook transmission through al-Muthannā b. al-Qāsim and Jaʿfar b. Muḥammad b. Shurayḥ still requires proof. The pronominal speaker is inferred from the notebook context. S105759 has an abbreviated upper transmission and a Muḥammad b. al-Fuḍayl junction. S106083 runs through ʿAlī b. Abī Ḥamza and Abū Baṣīr. The machine flags the former, and identification and independence remain conditions. Its explicit distinction is meaningful even if the chain is disputed.

S105287 has Jaʿfar b. Samāʿa, Muḥammad b. al-Ḥasan and his father al-Ḥasan b. Hārūn within a cited adversarial dossier. S105288 starts mid-source. The attribution of the stronger eschatological clauses needs an authenticated upper route. S105276 starts with an abbreviated transmission too. S108340 is the better check on **the existence of an assertion** attributed to Ibn Abī Ḥamza, via Aḥmad b. Muḥammad b. ʿĪsā and Ibn Abī Naṣr. It does not authenticate the assertion itself. The Zayd notebook and 10241 reports are retained as attributed testimony with unverified upper links. The 10241 1:458 counter has an unnamed man.

K922's early attestation of Aḥmad b. Muḥammad b. ʿĪsā can be recovered. Abū Yaḥyā al-Wāsiṭī is still a material identification question. The 10241 1:155 route includes Aḥmad b. Hilāl and Abū Yaḥyā al-Ḍarīr. The 27045 1:75–76 codex report goes through Aḥmad b. Hilāl and Muḥammad b. ʿAbd Allāh b. Zurāra. The permission version goes via Aḥmad b. Ziyād, ʿAlī b. Ibrāhīm, Muḥammad b. ʿĪsā and Ibrāhīm b. Muḥammad al-Hamadānī. They cannot be treated as the same chain or settled by presupposing Zurāra’s knowledge.

K1325’s probable pass reflects a short parsed opening. The administrative narrative has further embedded speakers. K871 reports someone else's observation, K873 includes an unnamed source and S106198 combines distinct units. S105506 opens collectively. K891 and S104470 visibly vary the names Mundhir/Naṣr as well as duration. These are material limits on attribution. The same standards that prevent certainty from favourable testimony prevent certainty from private denials, administrative silence and unresolved rival traditions.



### 11. What survived the machine checks?

| Target | U chains | MP U | Near chains | Unique rows checked | Accepted U rows on stated reading | Relevant near rows |
| --- | --- | --- | --- | --- | --- | --- |
| A | 0 | 0 | 5 | 5 | 0 | 4 |
| B | 4 | 6 | 25 | 25 | 0 | 0 |
| C | 4 | 7 | 17 | 15 | 1 | 7 |

The U, MP and near columns count chains. A row occurring in more than one of them was inspected once with each chain kept visible. The accepted column counts only U rows on the stated target after reading and checking their subjects. For A the comparison target is an explicit numerical line. For B it is all the personal names. For C it includes the prohibition. The C pass is **K881 alone**. If the proposition is birth or direct sight alone, the reviewed conservative U ledger returns zero. C's relevant near column includes reports of agency and the official position, with the prayer-time letter treated separately as peripheral. The broader C.agency_near set below includes that letter. None of the columns is a count of all true claims in a book.

The A near set contains numerical reports with the question still in dispute, including a damaged chain. S106740 is counted on the adverse side. K1389, an actual count appearing among B’s strongest machine candidates, was tested separately and its namesake problem is reported above. For B the preset retrieves enough incidental personal names to make a favourable chain on an irrelevant subject unsurprising. The genuine named sequences were therefore subjected to new, explicit-ID sweeps. Their results cannot be inferred from the preset's false positives. For C, the nominal U sighting in S106183 remains in the record despite the failed source check.

| Supplement | Rows | Endpoints | Shared links | Chains | U/C/R/G | T1 paths | U paths |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B.speech | 5 | 4 | 5 | 5 | 0/3/0/2 | 3/3/3 | 0/0/0 |
| C.firsthand | 7 | 6 | 4 | 9 | 0/7/0/2 | 5/4/4 | 0/0/0 |
| N.identification | 7 | 7 | 3 | 7 | 0/7/0/0 | 3/3/3 | 0/0/0 |
| N.deictic | 1 | 1 | 0 | 1 | 0/1/0/0 | 1/1/1 | 0/0/0 |
| A.adjacent | 6 | 4 | 6 | 5 | 0/4/0/1 | 3/3/3 | 0/0/0 |
| A.cross | 18 | 10 | 13 | 27 | 0/26/0/1 | 4*/4*/4* | 0/0/0 |
| C.agency_near | 8 | 7 | 2 | 14 | 0/14/0/0 | 4/4/4 | 0/0/0 |

B.speech isolates the Prophetic speech sequences. C.firsthand is a candidate screen for alleged observations, including embedded witnesses and re-tellings. N.identification is a deliberately stronger group of successive designation, sign and child reports under the stated identity assumptions. N.deictic isolates K836. A.adjacent tests related count rows outside the preset's filter or with variant wording. A.cross inspects register matches alongside companion controls. Conditional paths in these sets do not become strict passes by repetition.

### 12. How to read the orphan evidence

Some apparent orphans lead directly to held material, to a named external book or to a compilation note. Examples with their own wording follow. The complete head register and machine source fields are in Schedule VII. No named source has been credited as a fresh chain without retrieving its actual route.

| Row | What survives | Evidential treatment |
|---|---|---|
| S311521, 71405 2:281 | «ما رواه البخاري في صحيحه» (S311521 · 71405 2:281) and the father's answer in the Jābir tradition | Explicit citation of al-Bukhārī. The automated source labels here are insufficient. Original in the cited edition NOT_RETRIEVED. |
| S310856, 71405 2:120 | Opens «و عن سليم بن قيس عن علي بن أبي طالب» (S310856 · 71405 2:120) | A claimed Sulaym transmission. The occurrence is text-only, and a match of every word with 15224 is NOT_RETRIEVED. |
| S311723, 71405 2:326–327 | «الأربعين» (S311723 · 71405 2:326–327) with a manuscript notice and «و المهدي محمد بن الحسن صاحب الزمان،» (71405 2:327) | A strong example of a late named-text lead. It opens through Ibn Tāj al-Dīn and uses a raising. Manuscript identity and complete early chain NOT_RETRIEVED. |
| S311341 and S311641, 71405 2:239 and 307 | Palace vision for the followers of ʿAlī and his descendants | Compare S128581. The first uses a carried-forward route, the second ascribes a route to al-Ḥājib. Strong excerpt candidates despite their orphan status. |
| S316262, 71405 5:99 | Ḥakīma, the birth and Narjis. The parser points to 27186. | A lead for Iʿlām al-warā. A source pointer is not proof that this is a new eyewitness. |
| S317270, 71405 5:325 | Birth narrative with a royal genealogy | The exact earlier carrier is NOT_RETRIEVED for this row. Keep apart from K865's much shorter claim. |
| S365652, 86666 1:816 | A mention of al-Ḥīra in Iraq | An example of a place name caught by the query for perplexity. This cannot count as a succession crisis. |

## Four levels of judgment

Each row separates the date of the surviving text (L1), the case for its speaker (L2), what it says if accepted (L3), and the event or state of the world it would explain (L4).

| Proposition | L1 · circulation | L2 · attribution | L3 · meaning | L4 · historical reality |
|---|---|---|---|---|
| A. Twelve rulers or guides | Early attributed strata include eleven descendants and twelve recipients of communication. By the Kāfī layer explicit Imams and legatees are visible. | Public Prophetic companion lines and internal Imam lines are distinguishable. The latter have material unresolved links. | Strong evidence of an intended twelve in several formulations. Office, descent and inclusion differ. | The development of twelve-based teaching is historically supported. A specific Prophetic prediction and its fulfilment remain open. |
| B. Personal names from first to last | The surviving Kāfī materials include a spelled ending and an unnamed ending. Full personal forms are visible by the Ṣadūq stratum. | Named core has no individually certified continuous route on this test. The qualified Khiḍr route lacks a last personal name. | Explicit names in some texts, title, count or claimed list in others. | A single authenticated pre-260 document and universal early access are unestablished. A private earlier source remains possible. |
| N. Individual appointment | K760–862 and cross-book parallels preserve each transition. | K806 and K836 are substantial under identified conditions. K788, K811 and K858 warrant narrower conclusions than a complete designation. Several other links remain conditional. | Title, inheritance, a gesture and an express appointment have different force. | Local succession claims and rival recognition have historical support. The exclusive divine status of each recipient is not established by a chain graph. |
| C. Birth and named presentation | Private, servant, family and agency traditions are visible by the Kāfī and Ṣadūq layers. | K858 supports a father's reported affirmation on the stated identities. A combined birth, appointment and naming claim faces weaker links. | Some accounts assert a living child and some add the personal name or a showing. | Credible historical possibility with affirmative testimony. The selected materials cannot independently settle paternity, precise date or unique identity. |
| C. Sight and mediation | Sighting and payment traditions have multiple literary settings. | The Ḥimyarī nexus limits agency independence. The servant and Ḥakīma routes need further individual evidence. | A relay of a sighting differs from a narrator personally identifying the child. | An active claimant network is more directly evidenced than uninterrupted survival of its principal. |
| C. Prohibition | Explicit in K878–881. | K881 is strong for the statement on normal expansions. | A serious restriction. Duration, readership and referent require context. | It supports the existence of a restriction in transmission. It cannot identify or establish the existence of the person concealed. |
| D. Alternative structures | Seven, other uses of Qāʾim and post-Qāʾim Mahdīs survive beside twelve. | Notebook, quoted adversarial and specialist routes have real limitations. | Some vary counts. Others vary offices. S106083 explicitly distinguishes Mahdīs from Imams. | Competing interpretive possibilities circulated. The actual occurrence of an eschatological sequence is open. |
| D. Uncertainty and inheritance | Companion disputes, later institutional searches and authorial concern occur in distinct strata. | Particular speeches vary in reliability. Embedded reports need their own chains. | Uncertainty by a specified person, private confidence and a public search can coexist. | Local uncertainty is credible. Neither universal ignorance nor a universal fixed public list follows. Searches and division of an estate cannot decide biological existence. |

### Same questions across four evidentiary standards

These are operational decision rules. “Strong” means a substantial case under the named rule, “conditional” specifies an assumption, and “open” leaves the inference undecided. The graph column uses provenance and dependence without importing school approval.

| Proposition | Strict personal tawthīq | Contextual qarāʾin and tawātur maʿnawī | Canonical book acceptance | Non-circular historical graph |
|---|---|---|---|---|
| Numerical doctrine | Open for a uniformly clean founding attribution in the selected routes | Strong convergence on twelve as a theme. Exact mandate and count boundary need separate review. | Strong through canonical reports, with variant numbers retained. | Clear literary circulation across distinct idioms. Independent diffusion of the exact Imami proposition is less secure. |
| Complete list before 260 | Open. Qualified K1384 does not complete it. | Supports a developing or privately transmitted roster. Early dating remains conditional. | Kāfī plus specialist texts can supply a coherent canonical identification if read together. Early publicity remains open. | Named and title-only forms coexist. The earlier date is a retrospective claim. |
| Every step individually designated | Mixed. The direct and indirect evidence varies by transition. | Complementary deposits, signs and instructions can strengthen local cases. | Strong cumulative canonical case when the chapter arrangement is accepted. | Specific local succession accounts are visible. Derivative copies return to the same routes. |
| Birth and identity | Qualified affirmation of a son. Joint birth, identity and appointment remain open. | Family and agency testimony supports a private child claim. Dependence reduces certainty. | Strong canonical affirmation if the attribution of the relevant reports is accepted. | The child claim and the public problem are documented. Biological identity and duration remain open. |
| Agency and sightings | Stronger for a report of testimony than for independent observation. | Meaningful convergence subject to the Ḥimyarī relay. | Agency and secrecy can be accepted together. | Mediation is better documented than physical verification of the principal. |
| Naming rule | Qualified strong statement. | Context makes a danger-based reading plausible. | Both naming and restriction are preserved. Application needs a premise. | Different practices and recensions are demonstrable. |
| Rival counts and confused companions | Some specific counterclaims remain weak, some require interpretation. | Repeated uncertainty constrains claims of publicity. | The same canon also contains confusion and denials. Acceptance cannot erase them. | Selective knowledge and competing expectations fit the witnesses. General prevalence cannot be measured. |

A trajectory from unnamed count to described successor to named successor is a possible explanation of increasing specificity in parts of the record. A transmission history with omission under a naming rule also fits some pairs. K1385 already has a spelled name, the 351–400 band has both title and name, and a later book can preserve either. **Direction of alteration is underdetermined** without dated manuscripts, demonstrable dependencies or an independently anchored early copy.

## Logical Reduction

1. **Individual accreditation.** The strongest argument is error control. A named chain allows the identity, personal evidence and actual passage of a specific assertion to be tested independently. The cost is sensitivity to lost biographies and abbreviated transmission. Lack of a recovered accreditation does not establish dishonesty (adam_mulazama). Accepting a reliable witness also does not guarantee accurate observation. The dividing premise is whether specific personal support at every indispensable link is necessary for attribution.
2. **Cumulative convergence.** Partial reports can make a common explanation more likely if their informative errors could not readily be shared. A common teacher, a book excerpt, a public political formula or a repeated private exchange can instead explain agreement. The extra capacity tests show measurable sensitivity even before grading. A convergence argument must specify the common content. Agreement on twelve carries less information than agreement on the last personal name, a date and public knowledge together. The dividing premise is whether sufficiently separated but imperfect routes can jointly establish a proposition and what degree of shared error is tolerable.
3. **Canonical acceptance.** The strongest case gives evidentiary weight to a compiler's access to earlier material and the community’s transmission of trusted collections. It can retain abbreviated routes that the individual test suspends. The stress test is symmetry. The same collections preserve adverse expectations, variant numerals and naming restrictions. Canonical standing alone supplies neither a priority rule for incompatible statements nor the public distribution of a text. The dividing premise is how much independent warrant is assigned to preservation and selection by the collection.
4. **Historical reconstruction.** The strongest case starts from observations that do not require belief in the office being proved. It dates recoverable strata, collapses documentary dependence and separates a claim about a private sighting from the fact of sight. It risks understating genuinely early material when preservation was selective. A late surviving copy does not establish late invention (adam_mulazama). The dividing premise is what external or independent anchor is necessary to move from transmitted memory to an event, especially a claimed pre-crisis list.
5. **Common limit.** Even a perfectly transmitted statement can be a warning, a quotation of an opponent, a report of perception or a designation. Elevating it to certainty about the world requires a further premise about the speaker’s knowledge, intended scope and accuracy. Using the claimant’s own authority to establish that very authority would be circular. These are epistemic choices. Later theological arguments and later grading preferences were not used as substitutes for the attributed reports.

## Conclusion

The best-supported historical result is circulation of a numerical doctrine in several forms, accompanied by specific succession accounts. Genuine fully named sequences survive. Their attribution, date and range of access are different questions. The checked evidence does **not** establish that all senior companions had a complete, usable personal roster before 260. The perplexity material is particularly relevant to that publicity claim. It does not exclude limited prior knowledge.

The repaired Ibn Maḥbūb link strengthens identification within K1391. The report still describes a list without reciting it. The strongest naming restriction, the strongest private acknowledgment of a son, and the strongest report of an agent's sight concern different propositions. Their combination can be persuasive under a cumulative or canonical rule. Neither the number of books nor a count of partly resolved paths establishes the historical identity and continuing life of the twelfth through independent physical evidence.

**Limits of completeness.** Every split row was screened and the full defined search results were grouped. The primary sweeps, appointment chapters, all returned unbroken and single-condition candidates, positive roster selections and pivotal adverse controls received the additional checks described here. The semantic decisions are bounded by those retrieval and selection rules. I have not certified every embedded report in all joined rows, every unresolved name, or every source inferred by a late compiler. No claim of absence across an author's works or proof of exhaustive semantic recall is made.

---

## Evidence schedules

The schedules preserve the underlying distinctions in the main findings. The source register supplies action, digital warning, attribution and trap information for each cited edition. A column showing a parser result documents the reading used by the engine even where the judgment above corrects it.

### Schedule I. Every returned unbroken and near-miss chain

U is the conservative bucket, MP the alternate unbroken bucket and near a single conservative condition. Suffix c is the engine chain index for that witness. Multiple indices on one line were checked against that row’s own text. Matn snippets are opening windows only. The ledger hash normalizes the entire matn. No clipped snippet was used to infer an ending.

### A · full returned check set

| Row · edition | Bucket and chain | Ledger hash | Matn opening | Adjudication |
| --- | --- | --- | --- | --- |
| S106740 · 86022 1:266–269 | near c0 | bb63fe422260 | قال : سألته عن الأئمّة بعد النبيّ صلّى الله عليه وعليهم قال : نَعم ، كان أمير المؤمنين عليّ بن أبي طال… | Seven followed by further Mahdīs, adverse structural evidence. |
| S121607 · 15339 2:479–480 | near c0 | e6dabdb5592a | أَنَّ أَمِيرَ الْمُؤْمِنِينَ ع قَالَ لِابْنِ عَبَّاسٍ إِنَّ لَيْلَةَ الْقَدْرِ فِي كُلِّ سَنَةٍ وَ إِن… | Speaker plus eleven. Al-Ḥarīsh needs a subject-specific check. |
| S104936 · 16054 1:24–25 | near c0 | e141f94db62b | قال إنك محدث آنس و إن هذا شي‌ء ما سألني عنه أحد قبلك نعم عهد إلينا نبينا6أن يكون من بعده اثنا عشر خليف… | Ibn Masʿūd question, Israelite chiefs, no roster. |
| S105086 · 16054 1:181–182 | near c0 | 62ecd96323b0 | قالت من أين أقبلت قلت من البصرة قالت مع أي الفريقين كنت قلت يا أم المؤمنين إني توقفت عن القتال إلى انت… | Grandsons and nine descendants. Prose parsed as transmission. |
| S105226 · 16063 1:16–18 | near c0 | 542dfc4ac6e7 | يَا هَارُونِيُّ إِنَّ لِمُحَمَّدٍ صَلَّى اللَّهُ عَلَيْهِ وَ آلِهِ اثْنَيْ عَشَرَ إِمَاماً عَدْلًا لَا… | Numerical with a misparsed question in the isnād field. |

### B · full returned check set

| Row · edition | Bucket and chain | Ledger hash | Matn opening | Adjudication |
| --- | --- | --- | --- | --- |
| tahdhib-7040 · 10083 6:24–25 | U c1, MP c1 | 8bf79c43c4f3 | حدثنا ابي قال : حدثنا علي بن الحسن بن فضال عن محمد بن عبد الله ابن زرارة عن أحمد بن محمد بن ابي نصر قا… | Ghadīr observance. Additional transmission inside the matn. |
| tahdhib-10475 · 10083 8:97 | U c1, MP c1 | 8e0978ea1cb1 | إذا قالت المرأة لزوجها جملة لا اطيع لك امرا مفسرا أو غير مفسر حل له ان يأخذ منها وليس له عليها رجعة. ق… | Marital dispute and separation. |
| K1389 · 11005 1:531 | U c1, MP c1 | c533fec4d6b2 | سَمِعْتُ أَبَا جَعْفَرٍ ع يَقُولُ‌ الِاثْنَا عَشَرَ الْإِمَامَ مِنْ آلِ مُحَمَّدٍ ع كُلُّهُمْ مُحَدَّث… | Twelve recipients of communication, no personal sequence. The 14028 match is a namesake. |
| S129196 · 15107 1:152–167 | U c0, MP c0 | 3bde66b91a02 | قال: لا يخلو المؤمن من خمسة: مسواك، ومشط، وسجادة ومسبحة فيها أربع وثلاثون حبة، وخاتم عقيق . (67) باب د… | Devotional objects, including a rosary. |
| K1325 · 11005 1:503–506 | MP c2, near c1, near c2, near c3 | 021706cd739e | كَانَ أَحْمَدُ بْنُ عُبَيْدِ اللَّهِ بْنِ خَاقَانَ عَلَى الضِّيَاعِ وَ الْخَرَاجِ بِقُمَّ فَجَرَى فِي … | Administrative account after death, no complete roster. |
| K1384 · 11005 1:526–527 | MP c1, near c1 | 2815e35dc15f | مُحَمَّدُ بْنُ يَحْيَى فَقُلْتُ لِمُحَمَّدِ بْنِ الْحَسَنِ يَا أَبَا جَعْفَرٍ وَدِدْتُ أَنَّ هَذَا الْ… | Ditto Khiḍr, explicitly unnamed last man. Timing evidence. |
| S106740 · 86022 1:266–269 | near c0 | bb63fe422260 | قال : سألته عن الأئمّة بعد النبيّ صلّى الله عليه وعليهم قال : نَعم ، كان أمير المؤمنين عليّ بن أبي طال… | Seven followed by further Mahdīs, adverse structural evidence. |
| S126777 · 15126 1:125–126 | near c0, near c1 | 9391ba1e00b3 | قال: الام 1) عنه في البحار: 104 / 25 ح 45 والمستدرك: 2 / 579 ح 5، وأخرجه في الوسائل: 14 / 360 ح 16 عن … | Apparatus and cross-references inside the row. No continuous list. |
| K596 · 11005 1:223–224 | near c1 | 1dba6dcdf096 | أَنَّهُ كَتَبَ إِلَيْهِ الرِّضَا ع أَمَّا بَعْدُ فَإِنَّ مُحَمَّداً ص كَانَ أَمِينَ اللَّهِ فِي خَلْقِ… | Recorded names concern adherents. |
| S105862 · 27045 1:213–220 | near c0 | b6a0ecba12f5 | قَالَ: إِنَّ اللَّهَ تَبَارَكَ وَ تَعَالَى عَهِدَ إِلَى آدَمَ ع أَنْ لَا يَقْرَبَ الشَّجَرَةَ فَلَمَّا… | Adam and a command about the tree. |
| S117462 · 14032 1:129–134 | near c0 | ec0c54b99ac2 | قال: علي بن محمد بن قتيبة النيسابوري عن الفضل شاذان قال: سئل المأمون علي بن موسى الرضا عليهما السلام أ… | Credal letter. Final title. |
| S117749 · 14032 2:60–61 | near c0 | 22a1b64a7882 | قال: قال رسول الله صلى الله عليه وآله: لما اسرى بى الى السماء اوحى الى ربى جل جلاله فقال: يا محمد اني … | Lights. Final title instead of personal name. |
| S118196 · 15257 1:125 | near c0 | 83cf6426d413 | قال : قرأت على أحمد بن محمد بن سليمان بن الحارث ، قال : حدثنا محمد بن علي بن خلف العطار ، قال : حدثنا … | Adam invokes members of the family. |
| S123079 · 15033 1:134–135 | near c0 | 9427add0af09 | قال: قرأت على أحمد ابن محمد بن سليمان بن الحارث، قلت: حدثكم محمد بن علي بن خلف العطار، قال: حدثنا حسين… | Adam invokes members of the family. |
| S105094 · 16054 1:190 | near c0 | 6433e2d7e1e5 | قالت نعم و فتحت الكتاب و قالت يا أبا سلمة كانت لنا مشربة و ذكرت الحديث فأخرجت البياض و كتبت هذا الخبر … | Refers to a written report of names. No recital here. |
| S130874 · 15032 2:2–20 | near c0 | 3fd1afdaff12 | أنه قال سمعت النبي صلى الله عليه وسلم يقول إن قلوب بني آدم كلها بين إصبعين من أصابع الرحمن يصرفها كيف … | Hearts of the children of Adam. |
| tahdhib-2746 · 10083 2:300 | near c1 | f810d0244f4d | دخلنا على أبي عبد الله عليه‌السلام وعنده قوم فصلى بهم العصر وقد كنا صلينا فعدد ناله في ركوعه سبحان ربي… | Prayer and number of glorifications. |
| tahdhib-7187 · 10083 6:113–114 | near c1 | c8a0548a412d | حدثنا محمد بن علي بن معمر قال : حدثني أبو الحسن علي بن محمد بن مسعدة والحسن بن علي بنى فضال عن سعدان ب… | Visitation instructions. |
| S105360 · 15084 1:144–146 | near c0 | 170b46e6e960 | دَخَلْتُ عَلَى أُمِّكَ فَاطِمَةَ صَلَوَاتُ اللَّهِ عَلَيْهَا فِي حَيَاةِ رَسُولِ اللَّهِ ص فَهَنَّأْتُ… | Tablet with name absent at completion. Speech in parsed chain. |
| S105480 · 15084 1:251 | near c0 | 1860b38585b4 | قَالَ: وَرَدْتُ عَلَى أَبِي مُحَمَّدٍ الْحَسَنِ‌ بْنِ عَلِيٍّ ع بِسُرَّ مَنْ رَأَى فَهَنَّأْتُهُ بِوِل… | Congratulation on birth. |
| S105581 · 15084 1:360–361 | near c0 | 868ff9bdeef0 | قَالَ سَأَلْتُهُ فَقُلْتُ لَهُ لِمَنْ أُعَامِلُ وَ عَمَّنْ آخُذُ وَ قَوْلَ مَنْ أَقْبَلُ فَقَالَ لَهُ … | Agency and danger of naming, no roster or new observation. |
| S131459 · 27197 1:391–394 | near c0 | 3cf4fec0a88c | كتب إليهما ، قال : حدّثني أبو أحمد محمّد بن إبراهيم بن اترويه الاسترابادي بها مراراً من لفظه ، قال : ح… | Narrative with Ṭāwūs and al-Ḥajjāj. |
| S132061 · 15015 1:72–101 | near c0 | 108985ed093a | قال : سمعت ام سلمة رضي الله عنها تقول : سمعت رسول الله صلى الله عليه وآله يقول : علي مع القرآن والقرآن… | Umm Salama on ʿAlī and the Qurʾān. Many units joined. |
| S132147 · 27788 1:134–135 | near c0 | 235287c1a977 | قال : قال لي : يا أبا محمد كأني أرى نزول القائم عليه‌السلام في مسجد السهلة باهله وعياله ، قلت : يكون م… | Dwelling at al-Sahla. |
| S132298 · 27788 1:473–480 | near c0, near c1 | 867b0c644339 | قال : دخلت على سيدي أبي عبد الله جعفر بن محمد عليهما‌السلام في يوم عاشوراء ، فألفيته كاسف اللون ، ظاهر… | ʿĀshūrāʾ mourning and visitation. |

### C · full returned check set

| Row · edition | Bucket and chain | Ledger hash | Matn opening | Adjudication |
| --- | --- | --- | --- | --- |
| tahdhib-11955 · 10083 9:146–148 | U c1, MP c1 | 6b09b6a98661 | بعث الي بهذه الوصية أبو ابراهيم عليه‌السلام (هذا ما أوصى به وقضى في ماله علي عبد الله ابتغاء وجه الله … | ʿAlī’s disposition of property. |
| K881 · 11005 1:333 | U c1, MP c1 | aa25d40fbe1b | صَاحِبُ هَذَا الْأَمْرِ لَا يُسَمِّيهِ بِاسْمِهِ إِلَّا كَافِرٌ.… | Prohibition. Qualifies on ordinary identification, no birth or sight. |
| S106183 · 27045 2:440 | U c0, MP c0 | db7bd20e8230 | قَالَ: سَأَلْتُ مُحَمَّدَ بْنَ عُثْمَانَ الْعَمْرِيَّ رَضِيَ اللَّهُ عَنْهُ فَقُلْتُ لَهُ أَ رَأَيْتَ … | Son of ʿUthmān reports sight. Matn endpoint outside parsed chain. Namesake hit. |
| S129196 · 15107 1:152–167 | U c0, MP c0 | 3bde66b91a02 | قال: لا يخلو المؤمن من خمسة: مسواك، ومشط، وسجادة ومسبحة فيها أربع وثلاثون حبة، وخاتم عقيق . (67) باب د… | Devotional objects, including a rosary. |
| K863 · 11005 1:329–330 | MP c1, near c1 | b0bb233fa169 | اجْتَمَعْتُ أَنَا وَ الشَّيْخُ أَبُو عَمْرٍو رَحِمَهُ اللَّهُ عِنْدَ أَحْمَدَ بْنِ إِسْحَاقَ فَغَمَزَن… | Abū ʿAmr questioned. Conditional/MP attribution, concern about disclosure. |
| K1384 · 11005 1:526–527 | MP c1, near c1 | 2815e35dc15f | مُحَمَّدُ بْنُ يَحْيَى فَقُلْتُ لِمُحَمَّدِ بْنِ الْحَسَنِ يَا أَبَا جَعْفَرٍ وَدِدْتُ أَنَّ هَذَا الْ… | Ditto Khiḍr, explicitly unnamed last man. Timing evidence. |
| S106188 · 27045 2:441–442 | MP c0, near c0, near c1 | 7252790958fd | قَالَ: كُنْتُ مَعَ أَحْمَدَ بْنِ إِسْحَاقَ عِنْدَ الْعَمْرِيِّ رَضِيَ اللَّهُ عَنْهُ فَقُلْتُ لِلْعَمْ… | Al-Ḥimyarī’s question. Same episode test as K863, father prior. |
| K6477 · 11005 4:127–128 | near c1 | e86c722f68a7 | سَمَّى رَسُولُ اللَّهِ ص قَوْماً صَامُوا حِينَ أَفْطَرَ وَ قَصَّرَ عُصَاةً وَ قَالَ هُمُ الْعُصَاةُ إِ… | Fasting. The verb concerns what the Prophet called a group. |
| S106241 · 27045 2:502–503 | near c0 | ad5e4acd09dd | قَالَ: سَأَلَنِي عَلِيُّ بْنُ الْحُسَيْنِ بْنِ مُوسَى بْنِ بَابَوَيْهِ رَضِيَ اللَّهُ عَنْهُ بَعْدَ مَ… | Request for mediation after the agent’s death. |
| S106238 · 27045 2:501–502 | near c0 | 96c7c3e2f324 | قَالَ: كُنْتُ أَحْمِلُ الْأَمْوَالَ الَّتِي تُجْعَلُ فِي بَابِ الْوَقْفِ إِلَى أَبِي جَعْفَرٍ مُحَمَّد… | Payments through an agent. |
| S106165 · 27045 2:431 | near c0 | df176c55440a | قَالَ: وُلِدَ لِأَبِي مُحَمَّدٍ ع وَلَدٌ فَسَمَّاهُ مُحَمَّداً فَعَرَضَهُ عَلَى أَصْحَابِهِ يَوْمَ الث… | Birth, name and presentation, Abū Ghānim unresolved. |
| istibsar-1065 · 11002 1:291 | near c1 | c30ce2441ec4 | قال لي جماعة من مشايخنا عن أبي الحسين محمد بن جعفر الأسدي وورد عليه فيما ورد من جواب مسائله عن محمد بن… | Response via agent about prayer times. Peripheral evidence of mediation only. |
| S105581 · 15084 1:360–361 | near c0 | 868ff9bdeef0 | قَالَ سَأَلْتُهُ فَقُلْتُ لَهُ لِمَنْ أُعَامِلُ وَ عَمَّنْ آخُذُ وَ قَوْلَ مَنْ أَقْبَلُ فَقَالَ لَهُ … | Agency and danger of naming, no roster or new observation. |
| S105439 · 15084 1:220–222 | near c1 | e91d0f8f8c59 | قالَ‌ قُلْتُ لِأَبِي عَبْدِ اللَّهِ ع أَ تَبْقَى الْأَرْضُ بِغَيْرِ إِمَامٍ فَقَالَ لَوْ بَقِيَتِ الْأ… | Need for an Imam and attached prose, no particular birth or viewer. |
| S105467 · 15084 1:243–244 | near c0, near c1, near c2, near c3, near c4, near c5 | 964b4d564389 | أَنَّ أَبَا مُحَمَّدٍ ع مَضَى وَ لَمْ يُخَلِّفْ وَلَداً وَ قَسَّمَ مِيرَاثَهُ وَ أَخَذَ مَنْ لَا حَقَّ… | Official understanding and danger, mixed dialogue. No separate viewer. |

### Schedule II. Later grading metadata only

Labels are database readings. A blank in an earlier publication has not been supplied from neighbouring rows. K1325 and K858 illustrate why the two later metadata channels should be kept distinct from the machine classifier.

| Witness | Majlisī | Behbūdī |
| --- | --- | --- |
| K793 | صحيح | لم يخرجه |
| K806 | صحيح | صحيح |
| K811 | NOT_RETRIEVED | NOT_RETRIEVED |
| K836 | صحيح | صحيح |
| K841 | حسن | لم يخرجه |
| K845 | مجهول | لم يخرجه |
| K851 | مجهول كالصحيح | صحيح |
| K853 | مجهول | لم يخرجه |
| K858 | صحيح | صحيح |
| K859 | ضعيف على المشهور | لم يخرجه |
| K860 | ضعيف على المشهور | لم يخرجه |
| K861 | ضعيف على المشهور | لم يخرجه |
| K862 | مجهول | لم يخرجه |
| K863 | صحيح وسنده التي مرسل | صحيح |
| K865 | مجهول | لم يخرجه |
| K866 | مختلف فيه | لم يخرجه |
| K871 | مجهول | لم يخرجه |
| K873 | مجهول أيض ا | لم يخرجه |
| K874 | ضعيف | لم يخرجه |
| K876 | مجهول | لم يخرجه |
| K878 | مجهول | لم يخرجه |
| K879 | NOT_RETRIEVED | لم يخرجه |
| K880 | موثق | لم يخرجه |
| K881 | صحيح | لم يخرجه |
| K891 | مجهول | لم يخرجه |
| K922 | مجهول بأبي يحيى | لم يخرجه |
| K1325 | ضعيف بأحمد | صحيح |
| K1383 | صحيح | لم يخرجه |
| K1384 | صحيح | لم يخرجه |
| K1385 | NOT_RETRIEVED | NOT_RETRIEVED |
| K1386 | مختلف في ه | لم يخرجه |
| K1387 | ضعيف | لم يخرجه |
| K1388 | مجهول | لم يخرجه |
| K1389 | مجهول | لم يخرجه |
| K1390 | NOT_RETRIEVED | NOT_RETRIEVED |
| K1391 | ضعيف | لم يخرجه |
| K1392 | NOT_RETRIEVED | NOT_RETRIEVED |
| K1393 | ضعيف على المشهور | لم يخرجه |
| K1394 | ضعيف على المشهور | لم يخرجه |
| K1395 | NOT_RETRIEVED | لم يخرجه |
| K1396 | مجهول | لم يخرجه |
| K1397 | حسن كالصحيح | لم يخرجه |
| K1398 | ضعيف على المشهور | لم يخرجه |
| K1399 | NOT_RETRIEVED | NOT_RETRIEVED |
| K1400 | مرفوع | لم يخرجه |
| K1401 | ضعيف | لم يخرجه |
| K1402 | مجهول | لم يخرجه |

### Schedule III. Appointment chapter register

Every chapter row is listed with its own opening and engine sequence of classifications. The additional literal-overlap pass examined all split rows. It removes frequent wrappers and indexes matching five-word sequences. For compact display these are leads with at least one quarter of the reference shingles shared and at least five shared where available, up to four books, prioritizing staged rows. A dash means no displayed lead at this threshold. A shared formula, an apparatus item or an unmarked passage can match. Such entries carry no new weight simply through matching.

| Row · edition | Ledger hash | Buckets | Opening (up to 300 characters) | Five-word overlap leads |
| --- | --- | --- | --- | --- |
| K760 · 11005 1:292 | 8b7299d60a3a | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنْ مُحَمَّدِ بْنِ إِسْمَاعِيلَ عَنْ مَنْصُورِ بْنِ يُونُسَ عَنْ زَيْدِ بْنِ الْجَهْمِ الْهِلَالِيِّ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ | S197877 (12024 3:81), S324690 (71664 3:450), S364746 (86666 1:265), S347817 (12013 2:268) |
| K761 · 11005 1:292–293 | 2828887d7cb0 | CC | مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ وَ أَحْمَدَ بْنِ مُحَمَّدٍ عَنِ ابْنِ مَحْبُوبٍ عَنْ مُحَمَّدِ بْنِ الْفُضَيْلِ‌ عَنْ أَبِي حَمْزَةَ الثُّمَالِيِّ عَنْ أَبِي جَعْفَرٍ ع قَالَ | S105862 (27045 1:213), S110494 (15136 1:487), S265953 (71660 2:281), S312068 (71405 3:4) |
| K762 · 11005 1:293–296 | 73334280a6c6 | R | مُحَمَّدُ بْنُ الْحُسَيْنِ وَ غَيْرُهُ عَنْ سَهْلٍ عَنْ مُحَمَّدِ بْنِ عِيسَى وَ مُحَمَّدُ بْنُ يَحْيَى وَ مُحَمَّدُ بْنُ الْحُسَيْنِ جَمِيعاً عَنْ مُحَمَّدِ بْنِ سِنَانٍ عَنْ إِسْمَاعِيلَ بْنِ جَابِرٍ وَ عَبْدِ الْكَرِيمِ بْنِ عَمْرٍو عَنْ عَبْدِ الْحَمِيدِ بْنِ أَبِي الدَّيْلَمِ عَنْ أَبِي عَبْدِ | S329966 (71664 5:300), S265978 (71660 2:314), S221509 (10565 1:191) |
| K763 · 11005 1:296 | 3a8b99b3de50 | CC | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ وَ صَالِحِ بْنِ السِّنْدِيِّ عَنْ جَعْفَرِ بْنِ بَشِيرٍ عَنْ يَحْيَى بْنِ مُعَمَّرٍ الْعَطَّارِ عَنْ بَشِيرٍ الدَّهَّانِ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ: | S121779 (15339 2:646), S110048 (15136 1:324), S265979 (71660 2:322), S312122 (71405 3:17) |
| K764 · 11005 1:296 | 0a5c27656134 | C | أَحْمَدُ بْنُ إِدْرِيسَ عَنْ مُحَمَّدِ بْنِ عَبْدِ الْجَبَّارِ عَنْ مُحَمَّدِ بْنِ إِسْمَاعِيلَ عَنْ مَنْصُورِ بْنِ يُونُسَ عَنْ أَبِي بَكْرٍ الْحَضْرَمِيِّ عَنْ أَبِي جَعْفَرٍ ع قَالَ: | S265983 (71660 2:325) |
| K765 · 11005 1:296 | ba6b4536edab | R | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنْ عَلِيِّ بْنِ الْحَكَمِ عَنْ عَلِيِّ بْنِ أَبِي حَمْزَةَ عَنْ أَبِي بَصِيرٍ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ: | S121789 (15339 2:649), S110061 (15136 1:328), S265984 (71660 2:325), bihar-17600 (71860 40:133) |
| K766 · 11005 1:296–297 | ee3e6a145c9f | C | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنِ ابْنِ أَبِي نَصْرٍ عَنْ فُضَيْلِ بْنِ سُكَّرَةَ قَالَ: | S265982 (71660 2:324), K4360 (11005 3:150), S309329 (71405 1:247), S135770 (11025 2:537) |
| K767 · 11005 1:297 | 61928ae7e375 | R | مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنِ الْحُسَيْنِ بْنِ سَعِيدٍ عَنِ الْقَاسِمِ بْنِ مُحَمَّدٍ عَنْ عَلِيِّ بْنِ أَبِي حَمْزَةَ عَنِ ابْنِ أَبِي سَعِيدٍ عَنْ أَبَانِ بْنِ تَغْلِبَ عَنْ أَبِي عَبْدِ اللَّهِ ع‌ قَالَ | S265981 (71660 2:324), S296011 (27083 1:221), bihar-17702 (71860 40:213), S349647 (15052 2:828) |
| K768 · 11005 1:297 | 359a323038f0 | R | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ سَهْلِ بْنِ زِيَادٍ عَنْ مُحَمَّدِ بْنِ الْوَلِيدِ شَبَابٍ الصَّيْرَفِيِّ عَنْ يُونُسَ بْنِ رِبَاطٍ قَالَ: | S265980 (71660 2:323) |
| K769 · 11005 1:297–298 | 039f4b335ba5 | CC | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنْ حَمَّادِ بْنِ عِيسَى عَنْ إِبْرَاهِيمَ بْنِ عُمَرَ الْيَمَانِيِّ وَ عُمَرَ بْنِ أُذَيْنَةَ عَنْ أَبَانٍ عَنْ سُلَيْمِ بْنِ قَيْسٍ قَالَ: | S105413 (15084 1:194), S310525 (71405 2:15), S293447 (16028 3:91), K773 (11005 1:298) |
| K770 · 11005 1:298 | ace53ab716c5 | C | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنِ ابْنِ أَبِي عُمَيْرٍ عَنْ عَبْدِ الصَّمَدِ بْنِ بَشِيرٍ عَنْ أَبِي الْجَارُودِ عَنْ أَبِي جَعْفَرٍ ع قَالَ: | S265994 (71660 2:332), S314500 (71405 4:5), S293448 (16028 3:92), S212109 (86840 1:500) |
| K771 · 11005 1:298 | 174ce7934ec0 | CCCC | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنْ عَلِيِّ بْنِ الْحَكَمِ عَنْ سَيْفِ بْنِ عَمِيرَةَ عَنْ أَبِي بَكْرٍ الْحَضْرَمِيِّ قَالَ حَدَّثَنِي الْأَجْلَحُ وَ سَلَمَةُ بْنُ كُهَيْلٍ وَ دَاوُدُ بْنُ أَبِي يَزِيدَ وَ زَيْدٌ الْيَمَامِيُّ قَالُوا حَدَّثَنَا شَهْرُ بْنُ حَوْشَبٍ‌ | K772 (11005 1:298), S293449 (16028 3:92), S314501 (71405 4:5), S265995 (71660 2:332) |
| K772 · 11005 1:298 | a5edbb757449 | C | وَ فِي نُسْخَةِ الصَّفْوَانِيِّ أَحْمَدُ بْنُ مُحَمَّدٍ عَنْ عَلِيِّ بْنِ الْحَكَمِ عَنْ سَيْفٍ عَنْ أَبِي بَكْرٍ عَنْ أَبِي عَبْدِ اللَّهِ ع‌ | K771 (11005 1:298), S293449 (16028 3:92), S314501 (71405 4:5), S265995 (71660 2:332) |
| K773 · 11005 1:298–299 | dff00e27b59b | C | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنِ الْحُسَيْنِ بْنِ سَعِيدٍ عَنْ حَمَّادِ بْنِ عِيسَى عَنْ عَمْرِو بْنِ شِمْرٍ عَنْ جَابِرٍ عَنْ أَبِي جَعْفَرٍ ع قَالَ: | S105413 (15084 1:194), S293451 (16028 3:93), F5425 (11021 4:189), S362528 (71542 2:348) |
| K774 · 11005 1:299–300 | 9be7e8997c6a | G | الْحُسَيْنُ بْنُ الْحَسَنِ الْحَسَنِيُّ رَفَعَهُ وَ مُحَمَّدُ بْنُ الْحَسَنِ عَنْ إِبْرَاهِيمَ بْنِ إِسْحَاقَ الْأَحْمَرِيِّ رَفَعَهُ قَالَ: | S265997 (71660 2:332), S293452 (16028 3:94), bihar-18390 (71860 42:206) |
| K775 · 11005 1:300 | cc2a6bbcbf94 | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ عَلِيِّ بْنِ الْحَسَنِ عَنْ عَلِيِّ بْنِ إِبْرَاهِيمَ الْعَقِيلِيِّ يَرْفَعُهُ قَالَ | S265998 (71660 2:335), S314505 (71405 4:6) |
| K776 · 11005 1:300 | c03a9e03abd8 | C | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنْ بَكْرِ بْنِ صَالِحٍ قَالَ | S266000 (71660 2:339), S293555 (16028 3:203), S314547 (71405 4:18), K778 (11005 1:302) |
| K777 · 11005 1:300–302 | b42a3814bae1 | RR | مُحَمَّدُ بْنُ الْحَسَنِ وَ عَلِيُّ بْنُ مُحَمَّدٍ عَنْ سَهْلِ بْنِ زِيَادٍ عَنْ مُحَمَّدِ بْنِ سُلَيْمَانَ الدَّيْلَمِيِّ عَنْ بَعْضِ أَصْحَابِنَا عَنِ الْمُفَضَّلِ بْنِ عُمَرَ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ: | S293556 (16028 3:204), S265999 (71660 2:337), S335778 (13244 17:78), S208314 (27186 1:422) |
| K778 · 11005 1:302–303 | e579db82f1d3 | G | وَ بِهَذَا الْإِسْنَادِ عَنْ سَهْلٍ عَنْ مُحَمَّدِ بْنِ سُلَيْمَانَ عَنْ هَارُونَ بْنِ الْجَهْمِ عَنْ مُحَمَّدِ بْنِ مُسْلِمٍ قَالَ | S293557 (16028 3:208), S201087 (12024 4:295), bihar-18988 (71860 44:142) |
| K779 · 11005 1:303–304 | f8a4f633e113 | CC | مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ وَ أَحْمَدَ بْنِ مُحَمَّدٍ عَنْ مُحَمَّدِ بْنِ إِسْمَاعِيلَ عَنْ مَنْصُورِ بْنِ يُونُسَ عَنْ أَبِي الْجَارُودِ عَنْ أَبِي جَعْفَرٍ ع قَالَ: | S104329 (70349 1:63), S266002 (71660 2:342), S314700 (71405 4:58), S293706 (16028 3:325) |
| K780 · 11005 1:304 | 5584deded039 | R | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنِ الْحُسَيْنِ بْنِ سَعِيدٍ عَنِ ابْنِ سِنَانٍ عَنْ أَبِي الْجَارُودِ عَنْ أَبِي جَعْفَرٍ ع قَالَ: | S109632 (15136 1:168), S266003 (71660 2:342), S293707 (16028 3:325), S314701 (71405 4:58) |
| K781 · 11005 1:304 | cebd374cbaeb | C | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنْ عَلِيِّ بْنِ الْحَكَمِ عَنْ سَيْفِ بْنِ عَمِيرَةَ عَنْ أَبِي بَكْرٍ الْحَضْرَمِيِّ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ: | S336434 (13244 18:26), S293708 (16028 3:326), S208355 (27186 1:483), S314699 (71405 4:58) |
| K782 · 11005 1:304 | 68589b8f584c | C | وَ فِي نُسْخَةِ الصَّفْوَانِيِّ عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنْ حَنَانِ بْنِ سَدِيرٍ عَنْ فُلَيْحِ بْنِ أَبِي بَكْرٍ الشَّيْبَانِيِّ قَالَ: | S266005 (71660 2:344), S309313 (71405 1:243) |
| K783 · 11005 1:305 | 7d95bb6888a2 | C | أَحْمَدُ بْنُ إِدْرِيسَ عَنْ مُحَمَّدِ بْنِ عَبْدِ الْجَبَّارِ عَنْ أَبِي الْقَاسِمِ الْكُوفِيِّ عَنْ مُحَمَّدِ بْنِ سَهْلٍ عَنْ إِبْرَاهِيمَ بْنِ أَبِي الْبِلَادِ عَنْ إِسْمَاعِيلَ بْنِ مُحَمَّدِ بْنِ عَبْدِ اللَّهِ بْنِ عَلِيِّ بْنِ الْحُسَيْنِ عَنْ أَبِي جَعْفَرٍ ع قَالَ: | S109719 (15136 1:200), S293855 (16028 3:441), S266006 (71660 2:344), S314785 (71405 4:90) |
| K784 · 11005 1:305 | 25e06fb62945 | G | مُحَمَّدُ بْنُ يَحْيَى عَنْ عِمْرَانَ بْنِ مُوسَى عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنْ مُحَمَّدِ بْنِ عَبْدِ اللَّهِ عَنْ عِيسَى بْنِ عَبْدِ اللَّهِ عَنْ أَبِيهِ عَنْ جَدِّهِ قَالَ: | S314786 (71405 4:90), S266007 (71660 2:345), S293856 (16028 3:441), S337060 (13244 19:45) |
| K785 · 11005 1:305–306 | 0947d7f94381 | C | مُحَمَّدُ بْنُ الْحَسَنِ عَنْ سَهْلٍ عَنْ مُحَمَّدِ بْنِ عِيسَى عَنْ فَضَالَةَ بْنِ أَيُّوبَ عَنِ الْحُسَيْنِ بْنِ أَبِي الْعَلَاءِ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ | S293857 (16028 3:442), S337064 (13244 19:49), S266008 (71660 2:345), S208376 (27186 1:501) |
| K786 · 11005 1:306 | 675ff5fd0fa7 | R | الْحُسَيْنُ بْنُ مُحَمَّدٍ عَنْ مُعَلَّى بْنِ مُحَمَّدٍ عَنِ الْحَسَنِ بْنِ عَلِيٍّ الْوَشَّاءِ عَنْ عَبْدِ الْكَرِيمِ بْنِ عَمْرٍو عَنِ ابْنِ أَبِي يَعْفُورٍ قَالَ | S293857 (16028 3:442), S266009 (71660 2:346), S221213 (10565 1:1) |
| K787 · 11005 1:306 | bb19c35eecc7 | R | الْحُسَيْنُ بْنُ مُحَمَّدٍ عَنْ مُعَلَّى بْنِ مُحَمَّدٍ عَنِ الْوَشَّاءِ عَنْ أَبَانِ بْنِ عُثْمَانَ عَنْ أَبِي الصَّبَّاحِ الْكِنَانِيِّ قَالَ: | S114658 (12015 1:25), S105397 (15084 1:184), S128539 (15165 1:447), S105217 (16063 1:6) |
| K788 · 11005 1:306 | 6c2b84320721 | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنِ ابْنِ أَبِي عُمَيْرٍ عَنْ هِشَامِ بْنِ سَالِمٍ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ: | S127858 (27035 2:180), S338006 (13244 20:57), S208399 (27186 1:517), S212471 (86840 2:702) |
| K789 · 11005 1:306 | 820ee6a27a74 | C | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنِ ابْنِ أَبِي عُمَيْرٍ عَنْ هِشَامِ بْنِ الْمُثَنَّى‌[3] عَنْ سَدِيرٍ الصَّيْرَفِيِّ قَالَ | S294074 (16028 4:180), S266012 (71660 2:347), S314893 (71405 4:128) |
| K790 · 11005 1:306 | a3db76fbff7e | C | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنْ عَلِيِّ بْنِ الْحَكَمِ عَنْ طَاهِرٍ قَالَ: | S205113 (12024 5:645), S314894 (71405 4:129), K791 (11005 1:307), S294075 (16028 4:180) |
| K791 · 11005 1:307 | ec3e110a6f46 | C | أَحْمَدُ بْنُ مُحَمَّدٍ عَنْ مُحَمَّدِ بْنِ خَالِدٍ عَنْ بَعْضِ أَصْحَابِنَا عَنْ يُونُسَ بْنِ يَعْقُوبَ عَنْ طَاهِرٍ قَالَ: | K790 (11005 1:306), S205113 (12024 5:645), S294075 (16028 4:180), S314894 (71405 4:129) |
| K792 · 11005 1:307 | 8d3dd4892ea4 | C | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ فُضَيْلِ بْنِ عُثْمَانَ عَنْ طَاهِرٍ قَالَ: | S205115 (12024 5:645), S208401 (27186 1:518), S266013 (71660 2:348), K790 (11005 1:306) |
| K793 · 11005 1:307 | b0f010a02bc0 | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنِ ابْنِ مَحْبُوبٍ عَنْ هِشَامِ بْنِ سَالِمٍ عَنْ جَابِرِ بْنِ يَزِيدَ الْجُعْفِيِّ عَنْ أَبِي جَعْفَرٍ ع قَالَ: | S266014 (71660 2:348), S314891 (71405 4:128), S294076 (16028 4:180), S338003 (13244 20:56) |
| K794 · 11005 1:307 | 3b099933b138 | R | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ مُحَمَّدِ بْنِ عِيسَى عَنْ يُونُسَ بْنِ عَبْدِ الرَّحْمَنِ عَنْ عَبْدِ الْأَعْلَى عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ: | S127862 (27035 2:181), S294077 (16028 4:181), S314895 (71405 4:129), S266015 (71660 2:349) |
| K795 · 11005 1:307 | f128e364220c | C | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ عَبْدِ اللَّهِ الْقَلَّاءِ عَنِ الْفَيْضِ بْنِ الْمُخْتَارِ قَالَ: | S127899 (27035 2:217), S315187 (71405 4:216), S294174 (16028 4:321), S266017 (71660 2:350) |
| K796 · 11005 1:308 | 03627fb9b8fb | C | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنْ عَلِيِّ بْنِ الْحَكَمِ عَنْ أَبِي أَيُّوبَ الْخَزَّازِ عَنْ ثُبَيْتٍ عَنْ مُعَاذِ بْنِ كَثِيرٍ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ: | S127897 (27035 2:217), S294175 (16028 4:321), S266016 (71660 2:350), S208435 (27186 2:9) |
| K797 · 11005 1:308 | e91d7357ec44 | G | وَ بِهَذَا الْإِسْنَادِ عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ قَالَ حَدَّثَنِي أَبُو عَلِيٍّ الْأَرَّجَانِيُّ الْفَارِسِيُّ عَنْ عَبْدِ الرَّحْمَنِ بْنِ الْحَجَّاجِ قَالَ: | S294176 (16028 4:322), S266031 (71660 2:356), S315189 (71405 4:216), S212575 (86840 2:750) |
| K798 · 11005 1:308 | ff1242c5a38e | C | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ مُوسَى الصَّيْقَلِ عَنِ الْمُفَضَّلِ بْنِ عُمَرَ قَالَ: | S266018 (71660 2:350), S294177 (16028 4:322), S208436 (27186 2:9), S315190 (71405 4:217) |
| K799 · 11005 1:308 | a44cfa100fd6 | C | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ يَعْقُوبَ بْنِ جَعْفَرٍ الْجَعْفَرِيِّ قَالَ حَدَّثَنِي إِسْحَاقُ بْنُ جَعْفَرٍ قَالَ: | S127906 (27035 2:219), S294178 (16028 4:323), S266019 (71660 2:351), S315191 (71405 4:217) |
| K800 · 11005 1:309 | 13d7b0a1b267 | C | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنِ ابْنِ أَبِي نَجْرَانَ عَنْ صَفْوَانَ الْجَمَّالِ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ: | S294179 (16028 4:324), S315193 (71405 4:217), S339470 (13244 21:36), S212577 (86840 2:750) |
| K801 · 11005 1:309 | 856269395fd9 | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنْ عَبْدِ الرَّحْمَنِ بْنِ أَبِي نَجْرَانَ عَنْ عِيسَى بْنِ عَبْدِ اللَّهِ بْنِ مُحَمَّدِ بْنِ عُمَرَ بْنِ عَلِيِّ بْنِ أَبِي طَالِبٍ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ: | S106072 (27045 2:349), S127901 (27035 2:218), S294180 (16028 4:324), S266022 (71660 2:352) |
| K802 · 11005 1:309 | 2fd978c8c8c2 | C | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ عَبْدِ اللَّهِ الْقَلَّاءِ عَنِ الْمُفَضَّلِ بْنِ عُمَرَ قَالَ: | S315192 (71405 4:217), S339483 (13244 21:46), S294181 (16028 4:325) |
| K803 · 11005 1:309–310 | e591fe88816c | CC | مُحَمَّدُ بْنُ يَحْيَى وَ أَحْمَدُ بْنُ إِدْرِيسَ عَنْ مُحَمَّدِ بْنِ عَبْدِ الْجَبَّارِ عَنِ الْحَسَنِ بْنِ الْحُسَيْنِ عَنْ أَحْمَدَ بْنِ الْحَسَنِ الْمِيثَمِيِّ عَنْ فَيْضِ بْنِ الْمُخْتَارِ فِي حَدِيثٍ طَوِيلٍ فِي أَمْرِ أَبِي الْحَسَنِ ع‌[1] حَتَّى قَالَ | S104907 (15220 1:324), S294182 (16028 4:325), S266023 (71660 2:352), S338580 (13244 20:362) |
| K804 · 11005 1:310 | de59bfc98ddd | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنْ جَعْفَرِ بْنِ بَشِيرٍ عَنْ فُضَيْلٍ عَنْ طَاهِرٍ عَنْ أَبِي عَبْدِ اللَّهِ قَالَ: | S104341 (70349 1:73), S266028 (71660 2:355), S294183 (16028 4:326), S315196 (71405 4:218) |
| K805 · 11005 1:310 | c65be2bec845 | R | الْحُسَيْنُ بْنُ مُحَمَّدٍ عَنْ مُعَلَّى بْنِ مُحَمَّدٍ عَنِ الْوَشَّاءِ عَنْ مُحَمَّدِ بْنِ سِنَانٍ عَنْ يَعْقُوبَ السَّرَّاجِ قَالَ: | S127903 (27035 2:219), S266025 (71660 2:354), S294184 (16028 4:327), S212580 (86840 2:750) |
| K806 · 11005 1:310 | 0eacb293c997 | C | أَحْمَدُ بْنُ إِدْرِيسَ عَنْ مُحَمَّدِ بْنِ عَبْدِ الْجَبَّارِ عَنْ صَفْوَانَ عَنِ ابْنِ مُسْكَانَ عَنْ سُلَيْمَانَ بْنِ خَالِدٍ قَالَ: | S294185 (16028 4:327), S266020 (71660 2:351), S339496 (13244 21:57), S212581 (86840 2:751) |
| K807 · 11005 1:310 | dbef71bf46e2 | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ سَهْلٍ أَوْ غَيْرِهِ عَنْ مُحَمَّدِ بْنِ الْوَلِيدِ عَنْ يُونُسَ عَنْ دَاوُدَ بْنِ زُرْبِيٍّ عَنْ أَبِي أَيُّوبَ النَّحْوِيِّ قَالَ: | S105417 (15084 1:197), S294186 (16028 4:328), S266029 (71660 2:356), S208446 (27186 2:13) |
| K808 · 11005 1:310–311 | 3b73a3b5de97 | C | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنِ النَّضْرِ بْنِ سُوَيْدٍ | S315200 (71405 4:219), S266030 (71660 2:356), S209915 (71561 1:198) |
| K809 · 11005 1:311 | 32309499b71b | R | الْحُسَيْنُ بْنُ مُحَمَّدٍ عَنْ مُعَلَّى بْنِ مُحَمَّدٍ عَنِ الْوَشَّاءِ عَنْ عَلِيِّ بْنِ الْحَسَنِ عَنْ صَفْوَانَ الْجَمَّالِ قَالَ: | S294188 (16028 4:329), S266026 (71660 2:354), S208444 (27186 2:12), S212582 (86840 2:751) |
| K810 · 11005 1:311 | 1065f97f4f91 | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ بَعْضِ أَصْحَابِنَا عَنْ عُبَيْسِ بْنِ هِشَامٍ‌[1] قَالَ حَدَّثَنِي عُمَرُ الرُّمَّانِيُّ عَنْ فَيْضِ بْنِ الْمُخْتَارِ قَالَ: | S339476 (13244 21:42), S294189 (16028 4:329), S315201 (71405 4:219), S266024 (71660 2:353) |
| K811 · 11005 1:311 | 99f80a37c6b1 | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنِ ابْنِ مَحْبُوبٍ عَنِ الْحُسَيْنِ بْنِ نُعَيْمٍ الصَّحَّافِ قَالَ: | S105267 (15084 1:35), S105144 (16054 1:271), S266043 (71660 2:361), S294267 (16028 4:487) |
| K812 · 11005 1:311–312 | 12757d922369 | C | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنْ مُعَاوِيَةَ بْنِ حُكَيْمٍ عَنْ نُعَيْمٍ الْقَابُوسِيِّ عَنْ أَبِي الْحَسَنِ ع أَنَّهُ قَالَ: | S105268 (15084 1:36), S294269 (16028 4:488), S340190 (13244 22:52), S266041 (71660 2:360) |
| K813 · 11005 1:312 | 27f483afaead | R | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ مُحَمَّدِ بْنِ سِنَانٍ وَ إِسْمَاعِيلَ بْنِ عَبَّادٍ الْقَصْرِيِّ جَمِيعاً عَنْ دَاوُدَ الرَّقِّيِّ قَالَ: | S105265 (15084 1:34), S127928 (27035 2:248), S294270 (16028 4:489), S315412 (71405 4:287) |
| K814 · 11005 1:312 | 90b2575afc82 | R | الْحُسَيْنُ بْنُ مُحَمَّدٍ عَنْ مُعَلَّى بْنِ مُحَمَّدٍ عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عَبْدِ اللَّهِ عَنِ الْحَسَنِ عَنِ ابْنِ أَبِي عُمَيْرٍ عَنْ مُحَمَّدِ بْنِ إِسْحَاقَ بْنِ عَمَّارٍ قَالَ: | S105266 (15084 1:34), S294271 (16028 4:489), S315425 (71405 4:291), S266042 (71660 2:360) |
| K815 · 11005 1:312 | 503c99be4b9f | R | أَحْمَدُ بْنُ إِدْرِيسَ عَنْ مُحَمَّدِ بْنِ عَبْدِ الْجَبَّارِ عَنِ الْحَسَنِ بْنِ الْحُسَيْنِ اللُّؤْلُؤِيِّ عَنْ يَحْيَى بْنِ عَمْرٍو عَنْ دَاوُدَ الرَّقِّيِّ قَالَ: | S339501 (13244 21:60), S294272 (16028 4:490), S266032 (71660 2:358), S315426 (71405 4:291) |
| K816 · 11005 1:312 | 9ea682e96a6c | CC | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ زِيَادِ بْنِ مَرْوَانَ الْقَنْدِيِّ وَ كَانَ مِنَ الْوَاقِفَةِ قَالَ: | S105270 (15084 1:37), S294273 (16028 4:490), S315413 (71405 4:287), S266037 (71660 2:359) |
| K817 · 11005 1:312 | 1d656d84788b | CCC | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ مُحَمَّدِ بْنِ الْفُضَيْلِ قَالَ حَدَّثَنِي الْمَخْزُومِيُّ وَ كَانَتْ أُمُّهُ مِنْ وُلْدِ جَعْفَرِ بْنِ أَبِي طَالِبٍ ع قَالَ: | S105271 (15084 1:37), S127935 (27035 2:250), S117703 (14032 2:36), S266038 (71660 2:359) |
| K818 · 11005 1:312–313 | 6623972ba0dc | C | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ مُحَمَّدِ بْنِ سِنَانٍ وَ عَلِيِّ بْنِ الْحَكَمِ جَمِيعاً عَنِ الْحُسَيْنِ بْنِ الْمُخْتَارِ قَالَ: | S105269 (15084 1:36), S127933 (27035 2:250), S340191 (13244 22:53), S266039 (71660 2:360) |
| K819 · 11005 1:313 | ba696f90d44e | C | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنْ عَلِيِّ بْنِ الْحَكَمِ عَنْ عَبْدِ اللَّهِ بْنِ الْمُغِيرَةِ عَنِ الْحُسَيْنِ بْنِ الْمُخْتَارِ قَالَ: | S294279 (16028 4:493), S266040 (71660 2:360), S315424 (71405 4:291) |
| K820 · 11005 1:313 | 6b6e7327b2c6 | C | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنِ ابْنِ مُحْرِزٍ عَنْ عَلِيِّ بْنِ يَقْطِينٍ عَنْ أَبِي الْحَسَنِ ع قَالَ: | S294280 (16028 4:494), S266044 (71660 2:361) |
| K821 · 11005 1:313 | 0b278beb7fcd | C | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ أَبِي عَلِيٍّ الْخَزَّازِ عَنْ دَاوُدَ بْنِ سُلَيْمَانَ قَالَ: | S105272 (15084 1:38), S127936 (27035 2:251), S340192 (13244 22:53), S294281 (16028 4:494) |
| K822 · 11005 1:313 | f411dc37f786 | C | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ سَعِيدِ بْنِ أَبِي الْجَهْمِ عَنِ النَّصْرِ بْنِ قَابُوسَ قَالَ: | S105273 (15084 1:38), S127937 (27035 2:251), S117715 (14032 2:39), S266035 (71660 2:358) |
| K823 · 11005 1:313 | 9ade8abcb8ef | C | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنِ الضَّحَّاكِ بْنِ الْأَشْعَثِ عَنْ دَاوُدَ بْنِ زُرْبِيٍّ قَالَ: | S105274 (15084 1:39), S127938 (27035 2:251), S294284 (16028 4:496), S340194 (13244 22:54) |
| K824 · 11005 1:313–316 | 3f07e616286f | C | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ أَبِي الْحَكَمِ الْأَرْمَنِيِّ قَالَ حَدَّثَنِي عَبْدُ اللَّهِ بْنُ إِبْرَاهِيمَ بْنِ عَلِيِّ بْنِ عَبْدِ اللَّهِ بْنِ جَعْفَرِ بْنِ أَبِي طَالِبٍ عَنْ يَزِيدَ بْنِ سَلِيطٍ الزَّيْدِيِّ قَالَ | S294285 (16028 4:496), S266045 (71660 2:361), S341048 (13244 23:60), S208483 (27186 2:48) |
| K825 · 11005 1:316–319 | 94cd8ada18c6 | CC | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ أَبِي الْحَكَمِ قَالَ حَدَّثَنِي عَبْدُ اللَّهِ بْنُ إِبْرَاهِيمَ الْجَعْفَرِيُّ وَ عَبْدُ اللَّهِ بْنُ مُحَمَّدِ بْنِ عُمَارَةَ عَنْ يَزِيدَ بْنِ سَلِيطٍ قَالَ: | S340601 (13244 22:374), S266046 (71660 2:366), bihar-21303 (71860 49:224) |
| K826 · 11005 1:319 | db88053a348d | RR | مُحَمَّدُ بْنُ الْحَسَنِ عَنْ سَهْلِ بْنِ زِيَادٍ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ وَ عُبَيْدِ اللَّهِ بْنِ الْمَرْزُبَانِ عَنِ ابْنِ سِنَانٍ قَالَ: | S105264 (15084 1:32), S127940 (27035 2:252), S341049 (13244 23:62), S266047 (71660 2:372) |
| K827 · 11005 1:320 | c0716a33af06 | R | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ سَهْلِ بْنِ زِيَادٍ عَنْ مُحَمَّدِ بْنِ الْوَلِيدِ عَنْ يَحْيَى بْنِ حَبِيبٍ الزَّيَّاتِ قَالَ: أَخْبَرَنِي مَنْ كَانَ عِنْدَ أَبِي الْحَسَنِ الرِّضَا ع جَالِساً فَلَمَّا نَهَضُوا قَالَ | S127969 (27035 2:280), S266048 (71660 2:374), S341072 (13244 23:73), S294347 (16028 4:603) |
| K828 · 11005 1:320 | d5439d0f2475 | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنْ مُعَمَّرِ بْنِ خَلَّادٍ قَالَ: | S127961 (27035 2:276), S341075 (13244 23:74), S294348 (16028 4:603), S208532 (27186 2:93) |
| K829 · 11005 1:320 | 637d7102549b | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عِيسَى عَنْ أَبِيهِ مُحَمَّدِ بْنِ عِيسَى قَالَ: | S294349 (16028 4:604), S266051 (71660 2:375) |
| K830 · 11005 1:320 | 4ce3ac7af034 | C | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنْ جَعْفَرِ بْنِ يَحْيَى عَنْ مَالِكِ بْنِ أَشْيَمَ عَنِ الْحُسَيْنِ بْنِ بَشَّارٍ[2] قَالَ: | S340311 (13244 22:120), S294350 (16028 4:604), S266053 (71660 2:375), S315481 (71405 4:307) |
| K831 · 11005 1:320 | 63c2a710d06a | C | بَعْضُ أَصْحَابِنَا عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ مُعَاوِيَةَ بْنِ حُكَيْمٍ عَنِ ابْنِ أَبِي نَصْرٍ قَالَ: | S127963 (27035 2:277), S340310 (13244 22:119), S266054 (71660 2:376), S294351 (16028 4:605) |
| K832 · 11005 1:321 | 7f7073ea1dec | C | أَحْمَدُ بْنُ مِهْرَانَ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ مُعَمَّرِ بْنِ خَلَّادٍ قَالَ: | S341074 (13244 23:74), S294352 (16028 4:606), S266049 (71660 2:374), K828 (11005 1:320) |
| K833 · 11005 1:321 | d64c90bc5441 | C | أَحْمَدُ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنِ ابْنِ قِيَامَا الْوَاسِطِيِّ قَالَ: | S341055 (13244 23:65), S266052 (71660 2:375), S315483 (71405 4:307), K926 (11005 1:354) |
| K834 · 11005 1:321 | 5285508d24a6 | C | أَحْمَدُ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنِ الْحَسَنِ بْنِ الْجَهْمِ قَالَ: | S127965 (27035 2:278), S266056 (71660 2:376), S341070 (13244 23:72), S294354 (16028 4:606) |
| K835 · 11005 1:321 | cdfd8ab90012 | G | عَنْهُ عَنْ مُحَمَّدِ بْنِ عَلِيٍّ عَنْ أَبِي يَحْيَى الصَّنْعَانِيِّ قَالَ: | S341243 (13244 23:153), S294355 (16028 4:607), S208538 (27186 2:95), S315697 (71405 4:384) |
| K836 · 11005 1:321 | 5c215d6150e5 | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنْ صَفْوَانَ بْنِ يَحْيَى قَالَ: | S127960 (27035 2:276), S340312 (13244 22:120), S294356 (16028 4:607), S266057 (71660 2:376) |
| K837 · 11005 1:321 | 84e93e498700 | R | الْحُسَيْنُ بْنُ مُحَمَّدٍ عَنْ مُعَلَّى بْنِ مُحَمَّدٍ عَنْ مُحَمَّدِ بْنِ جُمْهُورٍ عَنْ مُعَمَّرِ بْنِ خَلَّادٍ قَالَ: | S341078 (13244 23:76), S315698 (71405 4:384), S266064 (71660 2:379), bihar-21478 (71860 50:36) |
| K838 · 11005 1:322 | a75936772846 | R | الْحُسَيْنُ بْنُ مُحَمَّدٍ عَنْ مُحَمَّدِ بْنِ أَحْمَدَ النَّهْدِيِّ عَنْ مُحَمَّدِ بْنِ خَلَّادٍ الصَّيْقَلِ عَنْ مُحَمَّدِ بْنِ الْحَسَنِ بْنِ عَمَّارٍ قَالَ: | S342145 (13244 23:550), S294358 (16028 4:608), S266066 (71660 2:381), bihar-20473 (71860 47:266) |
| K839 · 11005 1:322 | 924e60201305 | G | الْحُسَيْنُ بْنُ مُحَمَّدٍ عَنِ الْخَيْرَانِيِّ عَنْ أَبِيهِ قَالَ: | S127967 (27035 2:279), K994 (11005 1:384), S198804 (12024 3:334), S341068 (13244 23:71) |
| K840 · 11005 1:322–323 | 68c7cc4b1ba9 | C | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ وَ عَلِيِّ بْنِ مُحَمَّدٍ الْقَاسَانِيِّ جَمِيعاً عَنْ زَكَرِيَّا بْنِ يَحْيَى بْنِ النُّعْمَانِ الصَّيْرَفِيِّ قَالَ | S266065 (71660 2:379), S340800 (13244 23:13), S294320 (16028 4:531) |
| K841 · 11005 1:323 | 24a6dbeb9637 | C | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنْ إِسْمَاعِيلَ بْنِ مِهْرَانَ قَالَ: | S127982 (27035 2:298), S342242 (13244 23:597), S266067 (71660 2:382), S294406 (16028 5:71) |
| K842 · 11005 1:324 | aa6cfc73dbcf | GGG | الْحُسَيْنُ بْنُ مُحَمَّدٍ عَنِ الْخَيْرَانِيِ‌[1] عَنْ أَبِيهِ أَنَّهُ قَالَ‌ كَانَ يَلْزَمُ بَابَ أَبِي جَعْفَرٍ ع لِلْخِدْمَةِ الَّتِي كَانَ وُكِّلَ بِهَا وَ كَانَ أَحْمَدُ بْنُ مُحَمَّدِ بْنِ عِيسَى يَجِي‌ءُ فِي السَّحَرِ فِي كُلِّ لَيْلَةٍ لِيَعْرِفَ خَبَرَ عِلَّةِ أَبِي جَعْفَرٍ ع وَ كَانَ الر | S294407 (16028 5:71), S208552 (27186 2:111), S212795 (86840 2:886) |
| K843 · 11005 1:325 | 7d9f8ed3698e | R | وَ فِي نُسْخَةِ الصَّفْوَانِيِّ مُحَمَّدُ بْنُ جَعْفَرٍ الْكُوفِيُّ عَنْ مُحَمَّدِ بْنِ عِيسَى بْنِ عُبَيْدٍ عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ الْوَاسِطِيِّ | S266068 (71660 2:382), S342247 (13244 23:600), bihar-21569 (71860 50:121) |
| K844 · 11005 1:325 | 9267719cbcf9 | R | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ مُحَمَّدِ بْنِ أَحْمَدَ النَّهْدِيِّ عَنْ يَحْيَى بْنِ يَسَارٍ الْقَنْبَرِيِ‌[4] قَالَ: | S105421 (15084 1:200), S294438 (16028 5:125), S315902 (71405 5:3), S266069 (71660 2:386) |
| K845 · 11005 1:325–326 | 9ab2e147269e | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ جَعْفَرِ بْنِ مُحَمَّدٍ الْكُوفِيِّ عَنْ بَشَّارِ بْنِ أَحْمَدَ الْبَصْرِيِّ عَنْ عَلِيِّ بْنِ عُمَرَ النَّوْفَلِيِّ قَالَ: | S127998 (27035 2:314), S266070 (71660 2:386), S212825 (86840 2:911), S294439 (16028 5:125) |
| K846 · 11005 1:326 | 907048c8fcb8 | G | عَنْهُ عَنْ بَشَّارِ بْنِ أَحْمَدَ عَنْ عَبْدِ اللَّهِ بْنِ مُحَمَّدٍ الْأَصْفَهَانِيِّ قَالَ | S127999 (27035 2:315), S294440 (16028 5:125), S266071 (71660 2:386), S212826 (86840 2:911) |
| K847 · 11005 1:326 | 2943c01ae88f | G | وَ عَنْهُ عَنْ مُوسَى بْنِ جَعْفَرِ بْنِ وَهْبٍ عَنْ عَلِيِّ بْنِ جَعْفَرٍ قَالَ: | S128000 (27035 2:315), S105426 (15084 1:203), S208572 (27186 2:133), S315905 (71405 5:3) |
| K848 · 11005 1:326 | b6a848215fce | R | الْحُسَيْنُ بْنُ مُحَمَّدٍ عَنْ مُعَلَّى بْنِ مُحَمَّدٍ عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عَبْدِ اللَّهِ بْنِ مَرْوَانَ الْأَنْبَارِيِّ قَالَ: | S128001 (27035 2:316), S294442 (16028 5:126), S266073 (71660 2:387), S208573 (27186 2:134) |
| K849 · 11005 1:326 | 2b59f3442bb7 | R | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ مُحَمَّدِ بْنِ أَحْمَدَ الْقَلَانِسِيِّ عَنْ عَلِيِّ بْنِ الْحُسَيْنِ بْنِ عَمْرٍو عَنْ عَلِيِّ بْنِ مَهْزِيَارَ قَالَ: | S128002 (27035 2:316), S294443 (16028 5:126), S208574 (27186 2:134), S315906 (71405 5:3) |
| K850 · 11005 1:326 | 122d83717e32 | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ أَبِي مُحَمَّدٍ الْإِسْبَارِقِينِيِّ عَنْ عَلِيِّ بْنِ عَمْرٍو الْعَطَّارِ قَالَ: | S128003 (27035 2:316), S315907 (71405 5:4), S266079 (71660 2:390), S294444 (16028 5:127) |
| K851 · 11005 1:326–327 | f6a303334b4d | CC | مُحَمَّدُ بْنُ يَحْيَى وَ غَيْرُهُ عَنْ سَعْدِ بْنِ عَبْدِ اللَّهِ عَنْ جَمَاعَةٍ مِنْ بَنِي هَاشِمٍ مِنْهُمُ الْحَسَنُ بْنُ الْحَسَنِ الْأَفْطَسُ‌ أَنَّهُمْ حَضَرُوا يَوْمَ تُوُفِّيَ مُحَمَّدُ بْنُ عَلِيِّ بْنِ مُحَمَّدٍ بَابَ أَبِي الْحَسَنِ يُعَزُّونَهُ وَ قَدْ بُسِطَ لَهُ | S266074 (71660 2:387), S315914 (71405 5:5), S226016 (10565 3:491), S294445 (16028 5:127) |
| K852 · 11005 1:327 | a25dcf728bb3 | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ إِسْحَاقَ بْنِ مُحَمَّدٍ عَنْ مُحَمَّدِ بْنِ يَحْيَى بْنِ دَرْيَابَ قَالَ: | S128005 (27035 2:318), S294446 (16028 5:128), S266076 (71660 2:389), S315908 (71405 5:4) |
| K853 · 11005 1:327 | d325bb84c5ff | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ إِسْحَاقَ بْنِ مُحَمَّدٍ عَنْ أَبِي هَاشِمٍ الْجَعْفَرِيِّ قَالَ: | S128006 (27035 2:318), S212833 (86840 2:912), S266075 (71660 2:388), S294447 (16028 5:128) |
| K854 · 11005 1:327–328 | 87e90a7eecc4 | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ إِسْحَاقَ بْنِ مُحَمَّدٍ عَنْ مُحَمَّدِ بْنِ يَحْيَى بْنِ دَرْيَابَ عَنْ أَبِي بَكْرٍ الْفَهْفَكِيِّ قَالَ: | S266077 (71660 2:389), S315910 (71405 5:4), S294448 (16028 5:129), S208578 (27186 2:135) |
| K855 · 11005 1:328 | 4c6daf2dee3e | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ إِسْحَاقَ بْنِ مُحَمَّدٍ عَنْ شَاهَوَيْهِ بْنِ عَبْدِ اللَّهِ الْجَلَّابِ قَالَ: | S105424 (15084 1:201), S128008 (27035 2:319), S196457 (12024 2:276), S294449 (16028 5:129) |
| K856 · 11005 1:328 | dd77f032850f | C | عَلِيُّ بْنُ مُحَمَّدٍ عَمَّنْ ذَكَرَهُ عَنْ مُحَمَّدِ بْنِ أَحْمَدَ الْعَلَوِيِّ عَنْ دَاوُدَ بْنِ الْقَاسِمِ قَالَ | S105425 (15084 1:202), S128009 (27035 2:320), S119514 (10107 1:245), S106105 (27045 2:381) |
| K857 · 11005 1:328 | 2db78c9a9915 | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ مُحَمَّدِ بْنِ عَلِيِّ بْنِ بِلَالٍ قَالَ: | S128039 (27035 2:348), S106234 (27045 2:499), S294483 (16028 5:195), S266083 (71660 2:391) |
| K858 · 11005 1:328 | 93225c8df0e5 | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ إِسْحَاقَ عَنْ أَبِي هَاشِمٍ الْجَعْفَرِيِّ قَالَ: | S128040 (27035 2:348), S105455 (15084 1:231), S316080 (71405 5:53), S266081 (71660 2:391) |
| K859 · 11005 1:328 | 68a3093033d9 | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ جَعْفَرِ بْنِ مُحَمَّدٍ الْكُوفِيِّ عَنْ جَعْفَرِ بْنِ مُحَمَّدٍ الْمَكْفُوفِ عَنْ عَمْرٍو الْأَهْوَازِيِّ قَالَ: | S105459 (15084 1:234), S294485 (16028 5:196), S316383 (71405 5:125), S266084 (71660 2:392) |
| K860 · 11005 1:329 | a31e748c9075 | R | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ حَمْدَانَ الْقَلَانِسِيِّ قَالَ: | S128048 (27035 2:351), S294486 (16028 5:196), S316079 (71405 5:53), S266086 (71660 2:393) |
| K861 · 11005 1:329 | fef2504edc30 | R | الْحُسَيْنُ بْنُ مُحَمَّدٍ الْأَشْعَرِيُّ عَنْ مُعَلَّى بْنِ مُحَمَّدٍ عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عَبْدِ اللَّهِ قَالَ: | S128043 (27035 2:349), S106160 (27045 2:430), S294487 (16028 5:196), S316081 (71405 5:53) |
| K862 · 11005 1:329 | c50b387d291c | GG | عَلِيُّ بْنُ مُحَمَّدٍ عَنِ الْحُسَيْنِ وَ مُحَمَّدٍ ابْنَيْ عَلِيِّ بْنِ إِبْرَاهِيمَ عَنْ مُحَمَّدِ بْنِ عَلِيِّ بْنِ عَبْدِ الرَّحْمَنِ الْعَبْدِيِّ مِنْ عَبْدِ قَيْسٍ عَنْ ضَوْءِ بْنِ عَلِيٍّ الْعِجْلِيِّ عَنْ رَجُلٍ مِنْ أَهْلِ فَارِسَ سَمَّاهُ قَالَ: | S106178 (27045 2:435), S105458 (15084 1:233), S266085 (71660 2:392), S294488 (16028 5:197) |

### Schedule IV. Source openings for the other ledger selections

The bucket sequence uses the first available A, B, C or explicit-set sweep in that order. A dash means no chain available in that particular extraction. Re-running a smaller selection may change the biographical evidence retrieved for the same person. A long string in an isnād field can contain part of the matn. These are stored openings, not silent reconstructions.

| Row · edition | Ledger hash | Buckets | Stored isnād, clipped where marked |
| --- | --- | --- | --- |
| tahdhib-2746 · 10083 2:300 | f810d0244f4d | CC | أحمد بن محمد عن ابن فضال عن ابن بكير عن حمزة ابن حمران والحسن بن زياد قالا |
| tahdhib-7040 · 10083 6:24–25 | 8bf79c43c4f3 | U | محمد بن أحمد بن داود عن ابي علي أحمد بن محمد بن عمار الكوفي قال : |
| tahdhib-7187 · 10083 6:113–114 | c8a0548a412d | C | اخبرنا جماعة من اصحابنا عن ابي محمد هارون بن موسى بن أحمد التلعكبري قال : |
| tahdhib-10475 · 10083 8:97 | 8e0978ea1cb1 | U | الحسين بن سعيد عن محمد بن ابي عمير عن جميل بن دراج عن محمد بن مسلم عن ابي جعفر عليه‌السلام قال : |
| tahdhib-11955 · 10083 9:146–148 | 6b09b6a98661 | U | الحسين بن سعيد عن صفوان عن عبد الرحمن بن الحجاج قال : |
| S119240 · 10107 1:96–98 | 8eaa4e14d3fb | C | 6 حَدَّثَنَا أَبِي رَضِيَ اللَّهُ عَنْهُ قَالَ حَدَّثَنَا سَعْدُ بْنُ عَبْدِ اللَّهِ عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ عَنِ ابْنِ خَالِدٍ الْبَرْقِيِّ عَنْ أَبِي هَاشِمٍ دَاوُدَ بْنِ الْقَاسِمِ الْجَعْفَرِيِّ عَنْ أَبِي جَعْفَرٍ الثَّانِي (ع) قَالَ أَقْبَلَ أَمِيرُ الْمُؤْمِنِينَ (ع) وَ مَعَهُ الْحَسَنُ بْنُ عَلِيٍّ (ع) وَ هُوَ مُتَّكِئٌ عَلَى يَدِ سَلْمَانَ فَدَخَلَ الْمَسْجِدَ الْحَرَامَ فَجَلَسَ إِذْ أَقْبَلَ رَجُلٌ حَسَنُ الْهَيْئَةِ وَ اللِّبَاسِ فَسَلَّمَ عَلَى أَمِيرِ الْمُؤْمِنِينَ فَرَدَّ (عليه السلام) فَجَلَسَ ثُمَّ |
| istibsar-1065 · 11002 1:291 | c30ce2441ec4 | C | روى ذلك أبو جعفر محمد بن علي بن الحسين بن بابويه رحمه‌الله قال : |
| K596 · 11005 1:223–224 | 1dba6dcdf096 | C | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنْ عَبْدِ الْعَزِيزِ بْنِ الْمُهْتَدِي عَنْ عَبْدِ اللَّهِ بْنِ جُنْدَبٍ‌ |
| K863 · 11005 1:329–330 | b0bb233fa169 | C | مُحَمَّدُ بْنُ عَبْدِ اللَّهِ وَ مُحَمَّدُ بْنُ يَحْيَى جَمِيعاً عَنْ عَبْدِ اللَّهِ بْنِ جَعْفَرٍ الْحِمْيَرِيِّ قَالَ: |
| K865 · 11005 1:330–331 | 30fe716ee219 | C | مُحَمَّدُ بْنُ يَحْيَى عَنِ الْحُسَيْنِ بْنِ رِزْقِ اللَّهِ أَبُو عَبْدِ اللَّهِ‌[2] قَالَ حَدَّثَنِي مُوسَى بْنُ‌ مُحَمَّدِ بْنِ الْقَاسِمِ بْنِ حَمْزَةَ بْنِ مُوسَى بْنِ جَعْفَرٍ قَالَ حَدَّثَتْنِي حَكِيمَةُ ابْنَةُ مُحَمَّدِ بْنِ عَلِيٍّ وَ هِيَ عَمَّةُ أَبِيهِ‌ |
| K866 · 11005 1:331 | 37ca3c2aa341 | R | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ حَمْدَانَ الْقَلَانِسِيِّ قَالَ: |
| K870 · 11005 1:331 | 353fc3e14dc5 | C | عَلِيٌّ عَنْ أَبِي عَلِيٍّ أَحْمَدَ بْنِ إِبْرَاهِيمَ بْنِ إِدْرِيسَ عَنْ أَبِيهِ أَنَّهُ قَالَ: |
| K871 · 11005 1:331 | 0adef5e4dc1e | CCCC | عَلِيٌّ عَنْ أَبِي عَبْدِ اللَّهِ بْنِ صَالِحٍ وَ أَحْمَدَ بْنِ النَّضْرِ عَنِ الْقَنْبَرِيِّ رَجُلٌ مِنْ وُلْدِ قَنْبَرٍ الْكَبِيرِ مَوْلَى أَبِي الْحَسَنِ الرِّضَا ع قَالَ: |
| K873 · 11005 1:331–332 | aec5b06501ab | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ عَلِيِّ بْنِ قَيْسٍ عَنْ بَعْضِ جَلَاوِزَةِ السَّوَادِ قَالَ: |
| K874 · 11005 1:332 | 5c818b641ac9 | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ جَعْفَرِ بْنِ مُحَمَّدٍ الْكُوفِيِّ عَنْ جَعْفَرِ بْنِ مُحَمَّدٍ الْمَكْفُوفِ عَنْ عَمْرٍو الْأَهْوَازِيِّ قَالَ: |
| K876 · 11005 1:332 | 7ec68afc15b7 | CC | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ مُحَمَّدٍ وَ الْحَسَنِ ابْنَيْ عَلِيِّ بْنِ إِبْرَاهِيمَ |
| K878 · 11005 1:332–333 | 8b0c6a8d8fdb | C | عَلِيُّ بْنُ مُحَمَّدٍ عَمَّنْ ذَكَرَهُ عَنْ مُحَمَّدِ بْنِ أَحْمَدَ الْعَلَوِيِّ عَنْ دَاوُدَ بْنِ الْقَاسِمِ الْجَعْفَرِيِّ قَالَ |
| K879 · 11005 1:333 | 74b91c5a61ee | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ أَبِي عَبْدِ اللَّهِ الصَّالِحِيِّ قَالَ: |
| K880 · 11005 1:333 | 43de9db0a9aa | C | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ جَعْفَرِ بْنِ مُحَمَّدٍ عَنِ ابْنِ فَضَّالٍ عَنِ الرَّيَّانِ بْنِ الصَّلْتِ قَالَ |
| K881 · 11005 1:333 | aa25d40fbe1b | U | مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنِ الْحَسَنِ بْنِ مَحْبُوبٍ عَنِ ابْنِ رِئَابٍ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ: |
| K891 · 11005 1:338 | cb1d12a09451 | C | عَلِيُّ بْنُ مُحَمَّدٍ عَنْ عَبْدِ اللَّهِ بْنِ مُحَمَّدِ بْنِ خَالِدٍ قَالَ حَدَّثَنِي مُنْذِرُ بْنُ مُحَمَّدِ بْنِ قَابُوسَ عَنْ مَنْصُورِ بْنِ السِّنْدِيِّ عَنْ أَبِي دَاوُدَ الْمُسْتَرِقِّ عَنْ ثَعْلَبَةَ بْنِ مَيْمُونٍ عَنْ مَالِكٍ الْجُهَنِيِّ عَنِ الْحَارِثِ بْنِ الْمُغِيرَةِ عَنِ الْأَصْبَغِ بْنِ نُبَاتَةَ قَالَ: |
| K922 · 11005 1:351–352 | c2625ee6fddf | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عِيسَى عَنْ أَبِي يَحْيَى الْوَاسِطِيِّ عَنْ هِشَامِ بْنِ سَالِمٍ قَالَ: |
| K1325 · 11005 1:503–506 | 021706cd739e | CCC | الْحُسَيْنُ بْنُ مُحَمَّدٍ الْأَشْعَرِيُّ وَ مُحَمَّدُ بْنُ يَحْيَى وَ غَيْرُهُمَا قَالُوا |
| K1383 · 11005 1:525–526 | 552b0e249aca | C | عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ الْبَرْقِيِّ عَنْ أَبِي هَاشِمٍ دَاوُدَ بْنِ الْقَاسِمِ الْجَعْفَرِيِّ عَنْ أَبِي جَعْفَرٍ الثَّانِي ع قَالَ: |
| K1384 · 11005 1:526–527 | 2815e35dc15f | C | وَ حَدَّثَنِي مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحَسَنِ الصَّفَّارِ عَنْ أَحْمَدَ بْنِ أَبِي عَبْدِ اللَّهِ عَنْ أَبِي هَاشِمٍ‌ مِثْلَهُ سَوَاءً قَالَ |
| K1385 · 11005 1:527–528 | 5e77b26e48a0 | CCCC | مُحَمَّدُ بْنُ يَحْيَى وَ مُحَمَّدُ بْنُ عَبْدِ اللَّهِ عَنْ عَبْدِ اللَّهِ بْنِ جَعْفَرٍ عَنِ الْحَسَنِ بْنِ ظَرِيفٍ وَ عَلِيُّ بْنُ مُحَمَّدٍ عَنْ صَالِحِ بْنِ أَبِي حَمَّادٍ عَنْ بَكْرِ بْنِ صَالِحٍ عَنْ عَبْدِ الرَّحْمَنِ بْنِ سَالِمٍ عَنْ أَبِي بَصِيرٍ عَنْ أَبِي عَبْدِ اللَّهِ ع قَالَ: |
| K1388 · 11005 1:530–531 | 4f4b521b8c58 | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ أَحْمَدَ عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنْ أَبِي سَعِيدٍ الْعُصْفُورِيِّ عَنْ عَمْرِو بْنِ ثَابِتٍ عَنْ أَبِي حَمْزَةَ قَالَ |
| K1389 · 11005 1:531 | c533fec4d6b2 | U | مُحَمَّدُ بْنُ يَحْيَى عَنْ عَبْدِ اللَّهِ بْنِ مُحَمَّدٍ الْخَشَّابِ‌[1] عَنِ ابْنِ سَمَاعَةَ عَنْ عَلِيِّ بْنِ الْحَسَنِ بْنِ رِبَاطٍ عَنِ ابْنِ أُذَيْنَةَ عَنْ زُرَارَةَ قَالَ |
| K1391 · 11005 1:532 | 7ed3042cac6e | R | مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنِ ابْنِ مَحْبُوبٍ عَنْ أَبِي الْجَارُودِ عَنْ أَبِي جَعْفَرٍ ع عَنْ جَابِرِ بْنِ عَبْدِ اللَّهِ الْأَنْصَارِيِّ قَالَ: |
| K1392 · 11005 1:532 | 8891774d2119 | R | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ مُحَمَّدِ بْنِ عِيسَى بْنِ عُبَيْدٍ عَنْ مُحَمَّدِ بْنِ الْفُضَيْلِ عَنْ أَبِي حَمْزَةَ عَنْ أَبِي جَعْفَرٍ ع قَالَ: |
| K1393 · 11005 1:532–533 | 043f11e9b0d2 | R | مُحَمَّدُ بْنُ يَحْيَى عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عِيسَى وَ مُحَمَّدُ بْنُ أَبِي عَبْدِ اللَّهِ وَ مُحَمَّدُ بْنُ الْحَسَنِ عَنْ سَهْلِ بْنِ زِيَادٍ جَمِيعاً عَنِ الْحَسَنِ بْنِ الْعَبَّاسِ بْنِ الْحَرِيشِ‌[2] عَنْ أَبِي جَعْفَرٍ الثَّانِي ع‌ أَنَّ أَمِيرَ الْمُؤْمِنِينَ ع قَالَ |
| K1396 · 11005 1:533 | 93dd9964759c | C | أَبُو عَلِيٍّ الْأَشْعَرِيُّ عَنِ الْحَسَنِ بْنِ عُبَيْدِ اللَّهِ عَنِ الْحَسَنِ بْنِ مُوسَى الْخَشَّابِ عَنْ عَلِيِّ بْنِ سَمَاعَةَ عَنْ عَلِيِّ بْنِ الْحَسَنِ بْنِ رِبَاطٍ عَنِ ابْنِ أُذَيْنَةَ عَنْ زُرَارَةَ قَالَ |
| K1397 · 11005 1:533 | 836b5c5224bd | C | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنِ ابْنِ أَبِي عُمَيْرٍ عَنْ سَعِيدِ بْنِ غَزْوَانَ عَنْ أَبِي بَصِيرٍ عَنْ أَبِي جَعْفَرٍ ع قَالَ: |
| K1398 · 11005 1:533 | 9faa287f1184 | R | الْحُسَيْنُ بْنُ مُحَمَّدٍ عَنْ مُعَلَّى بْنِ مُحَمَّدٍ عَنِ الْوَشَّاءِ عَنْ أَبَانٍ عَنْ زُرَارَةَ قَالَ |
| K1399 · 11005 1:534 | eb61cb563b75 | C | مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ أَحْمَدَ عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنْ أَبِي سَعِيدٍ الْعُصْفُورِيِّ عَنْ عَمْرِو بْنِ ثَابِتٍ عَنْ أَبِي الْجَارُودِ عَنْ أَبِي جَعْفَرٍ ع قَالَ |
| K1400 · 11005 1:534 | 8a20cb165b45 | G | وَ بِهَذَا الْإِسْنَادِ عَنْ أَبِي سَعِيدٍ رَفَعَهُ عَنْ أَبِي جَعْفَرٍ ع قَالَ |
| K1402 · 11005 1:534–535 | c74a87052764 | CC | مُحَمَّدُ بْنُ يَحْيَى وَ أَحْمَدُ بْنُ مُحَمَّدٍ عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنْ أَبِي طَالِبٍ عَنْ عُثْمَانَ بْنِ عِيسَى عَنْ سَمَاعَةَ بْنِ مِهْرَانَ قَالَ: |
| K6477 · 11005 4:127–128 | e86c722f68a7 | C | عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنْ حَمَّادٍ عَنْ حَرِيزٍ عَنْ زُرَارَةَ عَنْ أَبِي جَعْفَرٍ ع قَالَ: |
| F5400 · 11021 4:180 | 9b8b588e476c | G | وَ رَوَى اَلْحَسَنُ بْنُ مَحْبُوبٍ عَنْ أَبِي اَلْجَارُودِ عَنْ أَبِي جَعْفَرٍ عَلَيْهِ اَلسَّلاَمُ عَنْ جَابِرِ بْنِ عَبْدِ اَللَّهِ اَلْأَنْصَارِيِّ قَالَ : |
| S115066 · 12015 1:389 | b832a862a17b | GGGG | وَ قَالَ عَلِيُّ بْنُ إِبْرَاهِيمَ‌ فِي قَوْلِهِ: وَ أَوْفُوا بِعَهْدِ اللَّهِ إِذا عاهَدْتُمْ- وَ لا تَنْقُضُوا الْأَيْمانَ بَعْدَ تَوْكِيدِها- وَ قَدْ جَعَلْتُمُ اللَّهَ عَلَيْكُمْ كَفِيلًا فَإِنَّهُ حَدَّثَنِي أَبِي رَفَعَهُ قَالَ |
| S117462 · 14032 1:129–134 | ec0c54b99ac2 | C | حدثنا عبد الواحد بن محمد بن عبدوس النيسابوري العطار رضي الله عنه بنيسابور في شعبان سنة اثنين وخمسين وثلاثمأة |
| S117723 · 14032 2:47–48 | 5cf4662643f3 | C | حدثنا محمد بن إبراهيم بن اسحاق الطالقاني قال: حدثنا الحسين ابن اسماعيل قال: حدثنا أبو عمرو سعيد بن محمد بن نصر القطان قال: حدثنا عبيد الله بن محمد السلمى قال: حدثنا محمد بن عبد الرحيم قال: حدثنا محمد بن سعيد بن محمد قال: حدثنا العباس بن أبي عمرو عن صدقه بن أبي موسى عن أبي نضره |
| S117724 · 14032 2:48–50 | 46ca379b42f8 | CCCCCCCC | حدثنا أبي ومحمد بن الحسن بن أحمد بن الوليد قالا: حدثنا سعد بن عبد الله وعبد الله بن جعفر الحميرى جميعا عن أبي الخير صالح بن أبي حماد والحسن بن ظريف جميعا عن بكر بن صالح وحدثنا أبي ومحمد بن م وسى بن المتوكل ومحمد بن على ماجيلويه وأحمد بن على بن إبراهيم بن هاشم والحسين بن إبراهيم بن تاتانه وأحمد بن زياد بن جعفر الهمداني رضى الله عنهم قالوا: حدثنا على بن إبراهيم بن هاشم عن أبيه عن بكر بن صالح عن عبد الرحمن بن سالم عن أبي بصير عن أبي عبد الله عليه السلام |
| S117734 · 14032 2:54 | f916dec22e1b | CC | حدثنا احمد بن الحسن القطان قال: حدثنا أبو بكر أحمد محمد بن عبيده النيسابوري قال: حدثنا أبو القاسم هارون اسحاق يعنى الهمداني قال: حدثني عمى إبراهيم بن محمد عن زياد بن علاقه وعبد الملك بن عمير عن جابر بن سمره (2) |
| S117742 · 14032 2:57–59 | 46d8889323bf | CCCC | حدثنا أحمد بن الحسن القطان قال: حدثنا أحمد بن يحيى بن 1 - العجوة بالفتح: نوع من أجود التمر بالمدينة ونخلها تسمى لينة. زكريا القطان قال: حدثنا بكر بن عبد الله حبيب قال: حدثنا تميم بن بهلول قال: حدثنا الله بن أبي الهذيل وسالته عن الامامه فيمن تجب وما علامه من تجب له الامامه … واطيعوا الرسول واولى الامر منكم) (1) الموصوف بقوله عز وجل (إنما وليكم الله ورسوله والذين آمنوا الذين يقيمون الصلوه ويؤتون الزكاة وهم راكعون) (2) والمدعو إليه بالولاية المثبت له الامامه يوم غدير خم (3) بقول الرسول (ص) عن الله عز وجل: الست اولى بكم منكم بانفسكم قالوا: بلى |
| S117749 · 14032 2:60–61 | 22a1b64a7882 | C | حدثنا محمد بن إبراهيم بن اسحاق الطالقاني قال: حدثنا محمد بن 1 - علي بن الحسن بن رباط بالباء الموحدة والطاء المهملة البجلي أبو الحسن كوفي ثقة من اصحاب الرضا عليه السلام. همام قال: حدثنا أحمد بن بندار (1) قال: حدثنا أحمد بن هلال عن محمد بن أبي عمير عن المفضل بن عمر عن الصادق جعفر بن محمد عن أبيه عن آبائه عن أمير المؤمنين عليه السلام |
| S117757 · 14032 2:67–69 | 49428542d4a5 | CCCC | حدثنا أبي ومحمد بن الحسن بن أحمد بن الوليد رضى الله عنهما قالا: حدثنا سعد بن عبد الله وعبد الله بن جعفر الحميرى ومحمد بن يحيى العطار وأحمد بن ادريس جميعا قالوا: حدثنا أحمد بن ابي عبد الله البرقى قال: حدثنا أبي هاشم (1) داود بن القاسم الجعفري عن أبي جعفر محمد بن على الباقر عليهما السلام |
| S117758 · 14032 2:69 | 41d4d6491be2 | C | حدثنا أحمد بن زياد بن جعفر الهمداني رضى الله عنه قال: حدثنا على بن ابراهيم بن هاشم عن أبيه عن عبد السلام بن صالح الهروي قال: اخبرنا وكيع عن الربيع بن سعد عن عبد الرحمن بن سليط |
| S132061 · 15015 1:72–101 | 108985ed093a | C | أنا أبو غالب لاحق بن الحبيب بن محمد بن علي الصيدلاني وأبو المطهر الصيدلاني ، بقراءتي عليهما معا ، قالا ( 4 ) : أنا أبو منصور ( 5 ) محمد بن علي بن عبد الرزاق الصيدلاني : أنا أبو الحسن علي بن محمد بن أحمد بن ميلة : نا أبو عبد الله محمد بن عبد الله بن أحمد بن اسيد : نا أبو غالب علي بن أحمد بن النضر : نا عبد السلام بن صالح : ناعلي بن هاشم بن البريد : نا أبي ، عن أبي سعيد التميمي . عن أبي ثابت مولى أبي ذر |
| S130874 · 15032 2:2–20 | 3fd1afdaff12 | C | بسم الله الرحمن الرحيم [ تأويل خبر ] . . ان سأل سائل عن الخبر المروى عن عبد الله بن عمر |
| S123079 · 15033 1:134–135 | 9427add0af09 | C | حدثنا علي بن الفضل بن العباس البغدادي |
| S123437 · 15033 1:387 | 605dc345a09e | CC | حدثنا أحمد بن الحسن القطان، قال: حدثنا أبو بكر أحمد بن محمد ابن عبدة النيسابوري، قال: حدثنا أبو القاسم هارون بن إسحاق، قال: حدثنا عمي إبراهيم بن محمد، عن زياد بن علاقة وعبد الملك بن عمير، عن جابر بن سمرة |
| S105267 · 15084 1:35 | 64ceebb7d27f | G | عَنْهُ‌ عَنْ مُحَمَّدِ بْنِ يَحْيَى‌ عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عِيسَى عَنِ الْحَسَنِ بْنِ مَحْبُوبٍ عَنِ الْحُسَيْنِ بْنِ نُعَيْمٍ الصَّحَّافِ‌ |
| S105276 · 15084 1:40–41 | 4ddf0dfe6040 | G | وَ رَوَى أَبُو الْحُسَيْنِ مُحَمَّدُ بْنُ جَعْفَرٍ الْأَسَدِيُّ عَنْ سَعْدِ بْنِ عَبْدِ اللَّهِ عَنْ جَمَاعَةٍ مِنْ أَصْحَابِنَا مِنْهُمْ مُحَمَّدُ بْنُ الْحُسَيْنِ بْنِ أَبِي الْخَطَّابِ‌ وَ الْحَسَنُ بْنُ مُوسَى الْخَشَّابُ وَ مُحَمَّدُ بْنُ عِيسَى بْنِ عُبَيْدٍ عَنْ مُحَمَّدِ بْنِ سِنَانٍ عَنِ الْحَسَنِ بْنِ الْحَسَنِ فِي حَدِيثٍ لَهُ |
| S105287 · 15084 1:47–48 | 4eb05e4b2ba7 | C | قَالَ وَ رَوَى جَعْفَرُ بْنُ سَمَاعَةَ عَنْ مُحَمَّدِ بْنِ الْحَسَنِ عَنْ أَبِيهِ‌ الْحَسَنِ بْنِ هَارُونَ‌ قَالَ |
| S105288 · 15084 1:48 | d4f5c10cc8ad | — | NOT_RETRIEVED |
| S105289 · 15084 1:48–49 | c841af9a1a25 | C | قَالَ وَ أَخْبَرَنِي عَلِيُّ بْنُ رِزْقِ اللَّهِ عَنْ أَبِي الْوَلِيدِ الطَّرَائِفِيِّ |
| S105340 · 15084 1:127–128 | 9500e757869a | — | NOT_RETRIEVED |
| S105348 · 15084 1:133–134 | 19be6d57a211 | G | وَ بِهَذَا الْإِسْنَادِ عَنْ مُحَمَّدِ بْنِ عُثْمَانَ قَالَ حَدَّثَنَا عَبْدُ اللَّهِ بْنُ جَعْفَرٍ الرَّقِّيُّ قَالَ حَدَّثَنَا عِيسَى بْنُ يُونُسَ‌ عَنْ مُجَالِدِ بْنِ سَعِيدٍ عَنِ الشَّعْبِيِّ عَنْ مَسْرُوقٍ‌ |
| S105353 · 15084 1:138–139 | 58193478e531 | G | وَ بِهَذَا الْإِسْنَادِ عَنْ مُحَمَّدِ بْنِ عَبْدِ اللَّهِ بْنِ جَعْفَرٍ عَنْ أَبِيهِ عَنْ‌ مُحَمَّدِ بْنِ أَحْمَدَ بْنِ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنْ أَبِي سَعِيدٍ الْعُصْفُرِيِ‌ عَنْ عَمْرِو بْنِ ثَابِتٍ‌ عَنْ أَبِي الْجَارُودِ عَنْ أَبِي جَعْفَرٍ ع قَالَ |
| S105354 · 15084 1:139 | ae7590dc0f8c | G | عَنْهُ عَنْ أَبِيهِ عَنْ جَعْفَرِ بْنِ مُحَمَّدِ بْنِ مَالِكٍ عَنْ مُحَمَّدِ بْنِ نَعْمَةَ السَّلُولِيِّ عَنْ وُهَيْبِ بْنِ حَفْصٍ‌ عَنْ عَبْدِ اللَّهِ بْنِ الْقَاسِمِ عَنْ عَبْدِ اللَّهِ بْنِ خَالِدٍ عَنْ أَبِي السَّفَاتِجِ عَنْ جَابِرِ بْنِ يَزِيدَ عَنْ أَبِي جَعْفَرٍ ع عَنْ جَابِرِ بْنِ عَبْدِ اللَّهِ الْأَنْصَارِيِّ |
| S105360 · 15084 1:144–146 | 170b46e6e960 | C | يَا جَابِرُ أَخْبِرْنِي عَنِ اللَّوْحِ الَّذِي رَأَيْتَهُ فِي يَدِ أُمِّي فَاطِمَةَ ع وَ مَا أَخْبَرَتْكَ بِهِ أُمِّي أَنَّهُ فِي ذَلِكَ اللَّوْحِ مَكْتُوبٌ فَقَالَ جَابِرٌ أَشْهَدُ بِاللَّهِ أَنِّي |
| S105363 · 15084 1:150–151 | c9d7b9c509af | G | أَخْبَرَنَا جَمَاعَةٌ عَنْ أَبِي عَبْدِ اللَّهِ الْحُسَيْنِ بْنِ عَلِيِّ بْنِ سُفْيَانَ الْبَزَوْفَرِيِ‌ عَنْ عَلِيِّ بْنِ سِنَانٍ الْمَوْصِلِيِّ الْعَدْلِ عَنْ عَلِيِّ بْنِ الْحُسَيْنِ عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ الْخَلِيلِ عَنْ جَعْفَرِ بْنِ أَحْمَدَ الْمِصْرِيِ‌ عَنْ عَمِّهِ الْحَسَنِ بْنِ عَلِيٍّ عَنْ أَبِيهِ عَنْ أَبِي عَبْدِ اللَّهِ جَعْفَرِ بْنِ مُحَمَّدٍ عَنْ أَبِيهِ الْبَاقِرِ عَنْ أَبِيهِ ذِي الثَّفِنَاتِ‌ سَيِّدِ الْعَابِدِينَ عَنْ أَبِيهِ الْحُسَيْنِ الزَّكِيِّ الشَّهِيدِ عَنْ أَبِيهِ أَمِيرِ الْمُؤْمِنِينَ ع |
| S105366 · 15084 1:154–158 | f1cf671bb901 | G | وَ بِهَذَا الْإِسْنَادِ عَنْ مُحَمَّدِ بْنِ يَعْقُوبَ‌ عَنْ عِدَّةٍ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ الْبَرْقِيِّ عَنْ أَبِي هَاشِمٍ دَاوُدَ بْنِ الْقَاسِمِ الْجَعْفَرِيِّ عَنْ أَبِي جَعْفَرٍ الثَّانِي ع |
| S105439 · 15084 1:220–222 | e91d0f8f8c59 | RC | مَا رَوَاهُ سَعْدُ بْنُ عَبْدِ اللَّهِ الْأَشْعَرِيُّ عَنْ مُحَمَّدِ بْنِ عِيسَى بْنِ عُبَيْدٍ وَ مُحَمَّدِ بْنِ الْحُسَيْن بْنِ أَبِي الْخَطَّابِ عَنْ مُحَمَّدِ بْنِ الْفَضْلِ عَنْ أَبِي حَمْزَةَ الثُّمَالِيِّ |
| S105459 · 15084 1:234 | 915897a60221 | G | وَ بِهَذَا الْإِسْنَادِ عَنْ عَمْرٍو الْأَهْوَازِيِّ |
| S105467 · 15084 1:243–244 | 964b4d564389 | CCCCCC | وَ أَخْبَرَنِي أَبُو عَلِيٍّ أَنَّهُ سَأَلَ أَبَا مُحَمَّدٍ ع عَنْ مِثْلِ ذَلِكَ فَقَالَ لَهُ الْعَمْرِيُّ وَ ابْنُهُ ثِقَتَانِ فَمَا أَدَّيَا إِلَيْكَ فَعَنِّي يُؤَدِّيَانِ وَ مَا قَالا فَعَنِّي يَقُولَانِ فَاسْمَعْ لَهُمَا وَ أَطِعْهُمَا فَإِنَّهُمَا الثِّقَتَانِ الْمَأ … ُلْتُ بَقِيَتْ وَاحِدَةٌ فَقَالَ هَاتِ قُلْتُ الِاسْمُ قَالَ مُحَرَّمٌ عَلَيْكُمْ أَنْ تَسْأَلُوا عَنْ ذَلِكَ وَ لَا أَقُولُ هَذَا مِنْ عِنْدِي فَلَيْسَ لِي أَنْ أُحَلِّلَ وَ لَا أُحَرِّمَ وَ لَكِنْ عَنْهُ صَلَوَاتُ اللَّهِ عَلَيْهِ فَإِنَّ الْأَمْرَ عِنْدَ السُّلْطَانِ |
| S105480 · 15084 1:251 | 1860b38585b4 | C | أَخْبَرَنِي ابْنُ أَبِي جِيدٍ الْقُمِّيُّ عَنْ مُحَمَّدِ بْنِ الْحَسَنِ بْنِ الْوَلِيدِ عَنْ عَبْدِ اللَّهِ بْنِ الْعَبَّاسِ بْنِ عَبْدِ اللَّهِ بْنِ الْحَسَنِ بْنِ عَلِيِّ بْنِ عَلِيِّ بْنِ الْحُسَيْنِ بْنِ عَلِيِّ بْنِ أَبِي طَالِبٍ ع عَنْ أَبِي الْفَضْلِ الْحُسَيْنِ بْنِ الْحَسَنِ بْنِ الْحُسَيْنِ بْنِ الْحَسَنِ بْنِ عَلِيِّ بْنِ أَبِي طَالِبٍ ع |
| S105506 · 15084 1:285–287 | ce6bcfcf4c94 | C | أَخْبَرَنِي جَمَاعَةٌ عَنْ أَبِي مُحَمَّدٍ التَّلَّعُكْبَرِيِّ عَنْ أَحْمَدَ بْنِ عَلِيٍّ الرَّازِيِّ عَنِ الْحُسَيْنِ بْنِ عَلِيٍ‌ الْقُمِّيِّ قَالَ حَدَّثَنِي مُحَمَّدُ بْنُ عَلِيِّ بْنِ بُنَانِ‌ الطَّلْحِيُّ الْآبِيُّ عَنْ عَلِيِّ بْنِ مُحَمَّدِ بْنِ عَبْدَةَ النَّيْسَابُورِيِّ قَالَ حَدَّثَنِي عَلِيُّ بْنُ إِبْرَاهِيمَ الرَّازِيُّ قَالَ حَدَّثَنِي الشَّيْخُ الْمَوْثُوقُ‌ بِهِ بِمَدِينَةِ السَّلَامِ |
| S105581 · 15084 1:360–361 | 868ff9bdeef0 | C | وَ قَدْ أَخْبَرَنَا أَحْمَدُ بْنُ إِسْحَاقَ أَبُو عَلِيٍّ عَنْ أَبِي الْحَسَنِ ع |
| S105759 · 15084 1:478 | 287402a3b469 | GG | مُحَمَّدُ بْنُ عَبْدِ اللَّهِ بْنِ جَعْفَرٍ الْحِمْيَرِيُّ عَنْ أَبِيهِ عَنْ مُحَمَّدِ بْنِ عَبْدِ الْحَمِيدِ وَ مُحَمَّدِ بْنِ عِيسَى عَنْ مُحَمَّدِ بْنِ الْفُضَيْلِ‌ عَنْ أَبِي حَمْزَةَ عَنْ أَبِي عَبْدِ اللَّهِ ع فِي حَدِيثٍ طَوِيلٍ |
| S129196 · 15107 1:152–167 | 3bde66b91a02 | U | وروى عبيد الله بن علي الحلبي، عن أبي الحسن موسى بن جعفر عليهما السلام |
| S126777 · 15126 1:125–126 | 9391ba1e00b3 | CC | ابن أبي عمير، عن جميل وحماد، عن أبي عبد الله عليه السلام |
| S109719 · 15136 1:200 | f41066cec5ff | C | (18) حدثنا محمد بن عبد الله زياد ابى الجبار عن ابى القاسم عن محمد بن سهل عن ابراهيم بن ابى البلاد عن اسماعيل بن محمد بن عبد الله بن على بن الحسين عن ابى جعفر محمد بن على عليه السلام |
| S109724 · 15136 1:201 | ae01934aa1e4 | C | (24) حدثنا محمد بن عبد الجبار عن ابى القاسم الكوفى محمد بن اسماعيل القمى عن ابراهيم بن ابى البلاد عن عيسى بن عبد الله بن عمر عن جعفر بن محمد عليه السلام |
| S110084 · 15136 1:338–340 | bc35a4ea48d2 | C | (2) حدثنا ابراهيم بن هاشم عن محمد بن الفضيل أو عمن رواه عن محمد بن الفضيل |
| S110085 · 15136 1:340 | d15a75b70fb6 | — | NOT_RETRIEVED |
| S128203 · 15165 1:174–181 | f9d7409dd823 | C | وَ حَدَّثَنِي أَبُو الْمُفَضَّلِ مُحَمَّدُ بْنُ عَبْدِ اللَّهِ قَالَ: حَدَّثَنِي أَبُو النَّجْمِ بَدْرُ ابْنُ الطَّبَرِسْتَانِيِ‌ قَالَ: حَدَّثَنِي أَبُو جَعْفَرٍ مُحَمَّدُ بْنُ عَلِيٍّ قَالَ: رُوِيَ عَنْ أَبِي جَعْفَرٍ الثَّانِي (عَلَيْهِ السَّلَامُ) |
| S128539 · 15165 1:447–450 | 407d8f6a27c1 | G | وَ عَنْهُ، قَالَ: حَدَّثَنِي عَلِيُّ بْنُ الْحَسَنِ الْمِنْقَرِيُ‌ الْكُوفِيُّ، قَالَ: حَدَّثَنِي أَحْمَدُ بْنُ زَيْدٍ الدَّهَّانُ، عَنْ مَكْحُولِ‌ بْنِ إِبْرَاهِيمَ، عَنْ رُسْتُمَ‌ بْنِ عَبْدِ اللَّهِ بْنِ خَالِدٍ الْمَخْزُومِيِّ، عَنْ سُلَيْمَانَ الْأَعْمَشِ، عَنْ مُحَمَّدِ بْنِ خَلَفٍ الطَّاطَرِيِّ، عَنْ زَاذَانَ، عَنْ سَلْمَانَ (رَضِيَ اللَّهُ عَنْهُ) |
| S128581 · 15165 1:475–477 | 6a22639afaaa | C | وَ أَخْبَرَنِي أَبُو الْحُسَيْنِ مُحَمَّدُ بْنُ هَارُونَ، قَالَ: حَدَّثَنَا أَبِي هَارُونُ بْنُ مُوسَى (رَضِيَ اللَّهُ عَنْهُ)، قَالَ: حَدَّثَنَا مُحَمَّدُ بْنُ أَحْمَدَ بْنِ عُبَيْدِ اللَّهِ بْنِ أَحْمَدَ الْهَاشِمِيُّ الْمَنْصُورِيُّ بِسُرَّمَنْ‌رَأَى مِنْ لَفْظِهِ، قَا … ُ مُحَمَّدِ بْنِ عَلِيِّ بْنِ مُوسَى، عَنْ‌ عَلِيِّ بْنِ مُوسَى، عَنْ مُوسَى بْنِ جَعْفَرٍ، عَنْ أَبِيهِ جَعْفَرِ بْنِ مُحَمَّدٍ، قَالَ: حَدَّثَنِي مُحَمَّدُ بْنُ عَلِيٍّ، قَالَ: حَدَّثَنِي أَبِي عَلِيُّ بْنُ الْحُسَيْنِ، قَالَ: حَدَّثَنِي أَبِي الْحُسَيْنُ بْنُ عَلِيٍّ |
| S104468 · 15220 1:58–60 | d72a86ac4143 | C | أَخْبَرَنَا عَبْدُ الْوَاحِدِ بْنُ عَبْدِ اللَّهِ بْنِ يُونُسَ الْمَوْصِلِيُ‌ قَالَ حَدَّثَنَا مُحَمَّدُ بْنُ جَعْفَرٍ قَالَ حَدَّثَنَا أَحْمَدُ بْنُ مُحَمَّدِ بْنِ خَالِدٍ قَالَ حَدَّثَنَا أَبُو هَاشِمٍ دَاوُدُ بْنُ الْقَاسِمِ الْجَعْفَرِيُّ عَنْ أَبِي جَعْفَرٍ مُحَمَّدِ بْنِ عَلِيٍّ ع‌ عَنْ آبَائِهِ ع |
| S104469 · 15220 1:60 | 62030d6ecde4 | C | وَ أَخْبَرَنَا مُحَمَّدُ بْنُ يَعْقُوبَ الْكُلَيْنِيُّ عَنْ عِدَّةٍ مِنْ رِجَالِهِ عَنْ أَحْمَدَ بْنِ أَبِي عَبْدِ اللَّهِ مُحَمَّدِ بْنِ خَالِدٍ الْبَرْقِيِّ عَنِ الْحَسَنِ بْنِ الْعَبَّاسِ بْنِ الْجَرِيشِ عَنْ أَبِي جَعْفَرٍ مُحَمَّدِ بْنِ عَلِيٍّ ع عَنْ آبَائِهِ ع‌ |
| S104470 · 15220 1:60–61 | 584b0f899904 | C | وَ أَخْبَرَنَا مُحَمَّدُ بْنُ يَعْقُوبَ قَالَ حَدَّثَنَا عَلِيُّ بْنُ مُحَمَّدٍ عَنْ عَبْدِ اللَّهِ بْنِ مُحَمَّدِ بْنِ خَالِدٍ قَالَ حَدَّثَنِي نَصْرُ بْنُ مُحَمَّدِ بْنِ قَابُوسَ‌ عَنْ مَنْصُورِ بْنِ السِّنْدِيِّ عَنْ أَبِي دَاوُدَ الْمُسْتَرِقِّ عَنْ ثَعْلَبَةَ بْنِ مَيْمُونٍ عَنْ مَالِكٍ الْجُهَنِيِّ عَنِ الْحَارِثِ بْنِ الْمُغِيرَةِ عَنِ الْأَصْبَغِ بْنِ نُبَاتَةَ |
| S104471 · 15220 1:62–66 | c689388a96f7 | C | وَ حَدَّثَنِي مُوسَى بْنُ مُحَمَّدٍ الْقُمِّيُّ أَبُو الْقَاسِمِ‌ بِشِيرَازَ سَنَةَ ثَلَاثَ عَشْرَةَ وَ ثَلَاثِمِائَةٍ قَالَ حَدَّثَنَا سَعْدُ بْنُ عَبْدِ اللَّهِ الْأَشْعَرِيُّ عَنْ بَكْرِ بْنِ صَالِحٍ عَنْ عَبْدِ الرَّحْمَنِ بْنِ سَالِمٍ عَنْ أَبِي بَصِيرٍ عَنْ أَبِي عَبْدِ اللَّهِ جَعْفَرِ بْنِ مُحَمَّدٍ ع |
| S104484 · 15220 1:87–88 | 168e7e6140dd | C | أَخْبَرَنَا سَلَامَةُ بْنُ مُحَمَّدٍ قَالَ حَدَّثَنَا أَبُو الْحَسَنِ عَلِيُّ بْنُ عُمَرَ الْمَعْرُوفُ بِالْحَاجِيُ‌ قَالَ حَدَّثَنَا حَمْزَةُ بْنُ الْقَاسِمِ الْعَلَوِيُّ الْعَبَّاسِيُّ الرَّازِيُ‌ قَالَ حَدَّثَنَا جَعْفَرُ بْنُ مُحَمَّدٍ الْحَسَنِيُّ قَالَ حَدَّثَنَا عُبَيْدُ بْنُ كَثِيرٍ قَالَ حَدَّثَنَا أَبُو أَحْمَدَ بْنُ مُوسَى الْأَسَدِيُّ عَنْ دَاوُدَ بْنِ كَثِيرٍ الرَّقِّيِّ |
| S104527 · 15220 1:119–120 | 710a63ea258f | C | عَمْرُو بْنُ خَالِدِ بْنِ فَرُّوخٍ الْحَرَّانِيُ‌ قَالَ حَدَّثَنَا زُهَيْرُ بْنُ مُعَاوِيَةَ قَالَ حَدَّثَنَا زِيَادُ بْنُ خَيْثَمَةَ عَنِ الْأَسْوَدِ بْنِ سَعِيدٍ الْهَمْدَانِيِّ عَنْ جَابِرِ بْنِ سَمُرَةَ قَالَ |
| S104529 · 15220 1:120–121 | cb26126bee89 | C | عُثْمَانُ بْنُ أَبِي شَيْبَةَ قَالَ حَدَّثَنَا حَاتِمُ بْنُ إِسْمَاعِيلَ عَنْ مُهَاجِرِ بْنِ مِسْمَارٍ عَنْ عَامِرِ بْنِ سَعْدٍ |
| S104533 · 15220 1:122–123 | e81d3add6431 | C | وَ مِنْ حَدِيثِ خَلَفِ بْنِ هِشَامٍ الْبَزَّارِ قَالَ حَدَّثَنَا حَمَّادُ بْنُ زَيْدٍ عَنْ مُجَالِدِ بْنِ سَعِيدٍ عَنِ الشَّعْبِيِّ عَنْ جَابِرِ بْنِ سَمُرَةَ السُّوَائِيِّ |
| S118196 · 15257 1:125 | 83cf6426d413 | C | حدثنا علي بن الفضل بن العباس البغدادي |
| S121567 · 15339 2:466–467 | 8663fef4170d | CCCC | حَدَّثَنَا أَبُو عَلِيٍّ أَحْمَدُ بْنُ الْحَسَنِ بْنِ عَلِيِّ بْنِ عَبْدِ رَبِّهِ الْقَطَّانُ‌ قَالَ حَدَّثَنَا أَبُو يَزِيدَ مُحَمَّدُ بْنُ يَحْيَى بْنِ خَالِدِ بْنِ يَزِيدَ الْمَرْوَزِيُّ بِالرَّيِّ فِي رَبِيعٍ الْأَوَّلِ سَنَةَ اثْنَتَيْنِ وَ ثَلَاثِمِائَةٍ قَالَ حَدَّثَنَا إِسْحَاقُ بْنُ إِبْرَاهِيمَ الْحَنْظَلِيُّ فِي سَنَةِ ثَمَانٍ وَ ثَلَاثِينَ وَ مِائَتَيْنِ وَ هُوَ الْمَعْرُوفُ بِإِسْحَاقَ بْنِ رَاهَوَيْهِ قَالَ حَدَّثَنَا يَحْيَى بْنُ يَحْيَى‌ قَالَ حَدَّثَنَا هُشَيْمٌ عَنْ مُجَالِدٍ عَنِ الشَّعْبِيِّ عَنْ مَسْرُوقٍ |
| S121573 · 15339 2:469 | 6894a542e1af | CC | حَدَّثَنَا أَحْمَدُ بْنُ الْحَسَنِ الْقَطَّانُ قَالَ حَدَّثَنَا أَبُو بَكْرٍ أَحْمَدُ بْنُ مُحَمَّدِ بْنِ عُبَيْدٍ النَّيْسَابُورِيُّ قَالَ حَدَّثَنَا أَبُو الْقَاسِمِ هَارُونُ بْنُ إِسْحَاقَ يَعْنِي الْهَمْدَانِيَّ قَالَ حَدَّثَنِي عَمِّي إِبْرَاهِيمُ بْنُ مُحَمَّدٍ عَنْ زِيَادِ بْنِ عِلَاقَةَ وَ عَبْدِ الْمَلِكِ بْنِ عُمَيْرٍ عَنْ جَابِرِ بْنِ سَمُرَةَ |
| S121580 · 15339 2:471 | b46b2321d97e | CCC | حَدَّثَنَا أَحْمَدُ بْنُ الْحَسَنِ الْقَطَّانُ قَالَ حَدَّثَنَا عَبْدُ الرَّحْمَنِ بْنُ أَبِي حَاتِمٍ قَالَ حَدَّثَنَا الْعَلَاءُ بْنُ سَالِمٍ قَالَ حَدَّثَنَا يَزِيدُ بْنُ هَارُونَ قَالَ أَخْبَرَنَا شَرِيكٌ عَنْ سِمَاكٍ وَ عَبْدِ اللَّهِ بْنِ عُمَيْرٍ وَ حُصَيْنِ بْنِ عَبْدِ الرَّحْمَنِ قَالُوا سَمِعْنَا جَابِرَ بْنَ سَمُرَةَ يَقُولُ‌ |
| S121585 · 15339 2:472 | ec53b13ed607 | C | حَدَّثَنَا أَحْمَدُ بْنُ الْحَسَنِ الْقَطَّانُ قَالَ حَدَّثَنَا عَبْدُ الرَّحْمَنِ بْنُ أَبِي حَاتِمٍ قَالَ حَدَّثَنَا أَحْمَدُ بْنُ سَلَمَةَ بْنِ عَبْدِ اللَّهِ النَّيْسَابُورِيُّ قَالَ حَدَّثَنَا الْحُسَيْنُ بْنُ مَنْصُورٍ قَالَ حَدَّثَنَا مُبَشِّرُ بْنُ عَبْدِ اللَّهِ بْنِ رَزِينٍ قَالَ حَدَّثَنَا سُفْيَانُ بْنُ حُسَيْنٍ عَنْ سَعِيدِ بْنِ عَمْرِو بْنِ أَشْوَعَ عَنْ عَامِرٍ الشَّعْبِيِّ عَنْ جَابِرِ بْنِ سَمُرَةَ السِّوَائِيِّ |
| S121586 · 15339 2:472 | 1dadf12f7994 | C | حَدَّثَنَا أَحْمَدُ بْنُ الْحَسَنِ الْقَطَّانُ قَالَ حَدَّثَنَا أَبُو بَكْرٍ عَبْدُ اللَّهِ بْنُ سُلَيْمَانَ بْنِ الْأَشْعَثِ قَالَ حَدَّثَنَا أَحْمَدُ بْنُ يُوسُفَ بْنِ سَالِمٍ السُّلَمِيُ‌ قَالَ حَدَّثَنَا عُمَرُ بْنُ عَبْدِ اللَّهِ بْنِ رَزِينٍ قَالَ حَدَّثَنَا سُفْيَانُ بْنُ حُسَيْنٍ عَنْ سَعِيدِ بْنِ عَمْرِو بْنِ أَشْوَعَ عَنِ الشَّعْبِيِّ عَنْ جَابِرِ بْنِ سَمُرَةَ |
| S121606 · 15339 2:478–479 | e08ef228635d | C | حَدَّثَنَا أَحْمَدُ بْنُ الْحَسَنِ الْقَطَّانُ قَالَ حَدَّثَنَا أَحْمَدُ بْنُ يَحْيَى بْنِ زَكَرِيَّا الْقَطَّانُ قَالَ حَدَّثَنَا بَكْرُ بْنُ عَبْدِ اللَّهِ بْنِ حَبِيبٍ قَالَ حَدَّثَنَا تَمِيمُ بْنُ بُهْلُولٍ قَالَ حَدَّثَنِي عَبْدُ اللَّهِ بْنُ أَبِي الْهُذَيْلِ‌ وَ |
| S121607 · 15339 2:479–480 | e6dabdb5592a | C | حَدَّثَنَا مُحَمَّدُ بْنُ مُوسَى بْنِ الْمُتَوَكِّلِ رَضِيَ اللَّهُ عَنْهُ قَالَ حَدَّثَنَا مُحَمَّدُ بْنُ يَحْيَى الْعَطَّارُ عَنْ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عِيسَى قَالَ حَدَّثَنَا الْحَسَنُ بْنُ الْعَبَّاسِ بْنِ الْحَرِيشِ الرَّازِيُّ عَنْ أَبِي جَعْفَرٍ مُحَمَّدِ بْنِ عَلِيٍّ الثَّانِي ع‌ |
| S104936 · 16054 1:24–25 | e141f94db62b | C | أحمد بن الحسن بن علي بن عبد ربه قال ابن بابويه قال حدثنا أبو فرحة محمد بن يحيى بن خلف بن يزيد المروزي بالري في ربيع الأول سنة اثني و ثلاثمائة قال حدثنا إسحاق بن راهويه قال حدثنا يحيى بن يحيى النيسابوري عن هشام بن بلال قال حدثنا هشام الدستواني عن محالد عن سعيد عن الشعبي عن مسروق قال‌ كنا عند عبد الله بن مسعود و نعرض مصاحفنا عليه إذ يقول له فتى شاب هل عهد إليكم نبيكم6كم يكون من بعده خليفة |
| S104943 · 16054 1:29 | 99dbd037691f | C | حدثنا علي بن الحسين قال حدثنا أبو جعفر محمد بن الحسن البرقوي رضي الله عنه قال حدثنا القاضي أبو إسماعيل جعفر بن الحسين البلخي قال حدثنا شقيق البلخي عن سماك عن زيد بن أسلم عن أبي هارون العبدي عن سعيد الخدري قال سمعت رسول الله6يقول‌ أهل بيتي أمان لأهل الأرض كما أن النجوم أمان لأهل السماء قيل يا رسول الله فالأئمة بعدك من أهل بيتك |
| S104968 · 16054 1:49–50 | 86ac7aca56e8 | CC | حدثنا محمد بن علي رضي الله عنه قال حدثنا محمد بن الحسن القطان قال حدثنا محمد بن عبد الله النيسابوري قال حدثنا أبو القاسم هارون بن إسحاق يعني الهمداني قال حدثني إبراهيم بن محمد عن زياد بن علاقة و عبد الملك بن عمير بن جابر بن سمرة |
| S105055 · 16054 1:152–153 | ce1e8253be0e | C | حدثنا محمد بن علي بن الحسين رضي الله عنه قال حدثنا محمد بن إبراهيم بن إسحاق الطالقاني رضي الله عنه قال حدثنا محمد بن همام قال حدثنا أحمد بن مابنداذ قال حدثنا أحمد بن هلال عن محمد بن أبي عمير عن المفضل بن عمر عن الصادق جعفر بن محمد عن أبيه محمد بن علي عن أبيه علي بن الحسين عن أبيه الحسين بن علي عن أبيه أمير المؤمنين( ع )قال |
| S105086 · 16054 1:181–182 | 62ecd96323b0 | C | عن القتال إلى انتصاف النهار فلما كان قرب الليل ألقى الله في قلبي أن أقاتل مع علي فقاتلت معه حتى كان من أمره ما كان ثم إني أتيت المدينة فدخلت على أم سلمة |
| S105094 · 16054 1:190 | 6433e2d7e1e5 | C | تحدثيني بشي‌ء سمعته من رسول الله6قالت نعم حدثني حبيبي رسول الله6قال من أحسن فيما بقي من عمره غفر الله لما مضى و ما بقي و من أساء فيما بقي من عمره أخذ فيما مضى و فيما بقي ثم قلت يا أم المؤمنين هل عهد إليكم نبيكم كم يكون من بعده من الخلفاء قالت فأطبقت الكتاب ثم |
| S105104 · 16054 1:197–202 | 5efa422f1a4e | C | حدثنا علي بن الحسين قال حدثنا محمد بن الحسين الكوفي قال حدثنا محمد بن علي بن زكريا عن عبد الله بن‌ الضحاك عن هشام بن محمد عن عبد الرحمن عن عاصم بن عمر عن محمود بن لبيد |
| S105216 · 16063 1:5–6 | 2516d55b4f7e | C | حَدَّثَنَا أَبُو الْحَسَنِ بْنُ أَحْمَدَ بْنِ سَعِيدٍ الْمَالِكِيُّ الْحَرْبِيُّ؛ قَالَ: حَدَّثَنَا أَحْمَدُ بْنُ عَبْدِ الْجَبَّارِ الصُّوفِيُّ، قَالَ: حَدَّثَنَا يَحْيَى بْنُ مُعِينٍ؛ قَالَ: حَدَّثَنَا عَبْدُ اللَّهِ بْنُ صَالِحٍ، قَالَ: حَدَّثَنَا لَيْثُ بْنُ سَعْدٍ، عَنْ خَالِدِ بْنِ يَزِيدَ؛ عَنْ سَعْدِ بْنِ أَبِي هِلَالٍ، عَنْ رَبِيعَةَ بْنِ سَيْفٍ |
| S105226 · 16063 1:16–18 | 542dfc4ac6e7 | C | وَ عَنْ أَوَّلِ حَجَرٍ هَبَطَ إِلَى الْأَرْضِ؟ فَقَالَ عَلِيٌّ عَلَيْهِ السَّلَامُ |
| S105238 · 16063 1:30–31 | aaa450399f6e | C | قَالَ: حَدَّثَنِي أَبُو الْحُسَيْنِ عَبْدُ الصَّمَدِ بْنُ عَلِيِّ بْنِ مُحَمَّدِ بْنِ مُكْرَمٍ الطستى؛ قَالَ: حَدَّثَنِي أَحْمَدُ بْنُ مُوسَى الْأَسَدِيُّ؛ عَنْ دَاوُدَ بْنِ كَثِيرٍ الرَّقِّيِّ؛ |
| S127931 · 27035 2:249 | bfaff3d287d2 | C | أَخْبرَني أَبوُ القاسم جعفرُ بن محمد ، عن محمد بن يعقوب ، عن محمد بن يحيى ، عن أَحمدَ بن محمد بن عيسى ، عن الحسن بن محبوب ، عن الحسين بن نُعَيمْ الصحّاف |
| S127960 · 27035 2:276 | 83435199eb17 | C | أَخْبَرَني أَبو القاسم جعفرُ بن محمد ، عن محمد بن يعقوب ، عن محمد ابن يحيى ، عن أَحمدَ بن محمد ، عن صفوان بن يحيى |
| S127982 · 27035 2:298 | 72938c59c667 | G | أَخْبَرَني أَبو القاسم جعفرُ بن محمد ، عن محمد بن يعقوب ، عن عليّ ابن إبراهيم ، عن أَبيه ، عن إسماعيل بن مهران |
| S127998 · 27035 2:314–315 | 07b272a1d2e8 | C | أَخْبَرَني أَبو القاسم جعفر بن محمد ، عن محمد بن يعقوب ، عن عليِّ ابن محمد ، عن جعفر بن محمد الكوفي ، عن (يسار بن أحمد البصري ) ، عن عليِّ بن عمرو النوفلي |
| S128006 · 27035 2:318–319 | f2df44d018d2 | C | أَخْبَرَني أَبو القاسم ، عن محمد بن يعقوب ، عن عليّ بن محمد ، عن إِسحاق بن محمد ، عن أَبي هاشم الجعفري |
| S128040 · 27035 2:348 | 5d0f7290f1e6 | C | أخْبَرَني أبو القاسم ، عن محمد بن يعقوب ، عن محمد بن يحيى ، عن أحمدَ بن إِسحاق ، عن أبي هاشم الجعفري |
| S108340 · 27041 1:374–376 | 21a846aff3b2 | C | أحمد بن محمد بن عيسى ، عن أحمد بن محمد بن أبي نصر |
| S108380 · 27041 1:391–392 | bb139037a3f9 | G | بالاسناد |
| S105765 · 27045 1:37–45 | f438d5882a99 | — | NOT_RETRIEVED |
| S105774 · 27045 1:74–76 | d7c893a9c81b | — | NOT_RETRIEVED |
| S105862 · 27045 1:213–220 | b6a0ecba12f5 | C | حَدَّثَنَا مُحَمَّدُ بْنُ إِبْرَاهِيمَ بْنِ إِسْحَاقَ رَضِيَ اللَّهُ عَنْهُ قَالَ حَدَّثَنَا أَحْمَدُ بْنُ مُحَمَّدٍ الْهَمَدَانِيُّ قَالَ حَدَّثَنَا عَلِيُّ بْنُ الْحَسَنِ بْنِ عَلِيِّ بْنِ فَضَّالٍ عَنْ أَبِيهِ عَنْ مُحَمَّدِ بْنِ الْفُضَيْلِ عَنْ أَبِي حَمْزَةَ الثُّمَالِيِّ عَنْ أَبِي جَعْفَرٍ مُحَمَّدِ بْنِ عَلِيٍّ الْبَاقِرِ ع |
| S105927 · 27045 1:252–253 | f49ec86c1e92 | C | حَدَّثَنَا مُحَمَّدُ بْنُ إِبْرَاهِيمَ بْنِ إِسْحَاقَ رَضِيَ اللَّهُ عَنْهُ قَالَ حَدَّثَنَا مُحَمَّدُ بْنُ هَمَّامٍ قَالَ حَدَّثَنَا أَحْمَدُ بْنُ مَابُنْدَاذَ قَالَ حَدَّثَنَا أَحْمَدُ بْنُ هِلَالٍ عَنْ مُحَمَّدِ بْنِ أَبِي عُمَيْرٍ عَنِ الْمُفَضَّلِ بْنِ عُمَرَ عَنِ الصَّادِقِ جَعْفَرِ بْنِ مُحَمَّدٍ عَنْ أَبِيهِ عَنْ آبَائِهِ ع عَنْ أَمِيرِ الْمُؤْمِنِينَ ع قَالَ |
| S105948 · 27045 1:272 | 6894a542e1af | CC | حَدَّثَنَا أَحْمَدُ بْنُ الْحَسَنِ الْقَطَّانُ قَالَ حَدَّثَنَا أَبُو بَكْرٍ أَحْمَدُ بْنُ مُحَمَّدِ بْنِ عَبْدِ رَبِّهِ النَّيْسَابُورِيُّ قَالَ حَدَّثَنَا أَبُو الْقَاسِمِ هَارُونُ بْنُ إِسْحَاقَ يَعْنِي الْهَمْدَانِيَّ قَالَ حَدَّثَنَا عَمِّي إِبْرَاهِيمُ بْنُ مُحَمَّدٍ عَنْ زِيَادِ بْنِ عِلَاقَةَ وَ عَبْدِ الْمَلِكِ بْنِ عُمَيْرٍ عَنْ جَابِرِ بْنِ سَمُرَةَ |
| S105955 · 27045 1:279 | 3fa9161e3bd3 | C | حَدَّثَنَا مُحَمَّدُ بْنُ عُمَرَ الْحَافِظُ قَالَ حَدَّثَنِي أَبُو بَكْرٍ مُحَمَّدُ بْنُ عَلِيٍّ الْمُقْرِي كَانَ يُلَقَّبُ بِقَطَاةَ قَالَ حَدَّثَنِي أَحْمَدُ بْنُ مُحَمَّدِ بْنِ يَحْيَى السُّوسِيُّ قَالَ حَدَّثَنَا عَبْدُ الْعَزِيزِ بْنُ أَبَانٍ‌ قَالَ حَدَّثَنَا سُفْيَانُ الثَّوْرِيُّ عَنْ جَابِرٍ عَنِ الشَّعْبِيِّ عَنْ مَسْرُوقٍ |
| S105994 · 27045 1:305–307 | 508a0312f89b | C | حَدَّثَنَا مُحَمَّدُ بْنُ إِبْرَاهِيمَ بْنِ إِسْحَاقَ الطَّالَقَانِي رَضِيَ اللَّهُ عَنْهُ قَالَ حَدَّثَنَا الْحَسَنُ بْنُ إِسْمَاعِيلَ قَالَ حَدَّثَنَا أَبُو عَمْرٍو سَعِيدُ بْنُ مُحَمَّدِ بْنِ نَصْرٍ الْقَطَّانُ قَالَ حَدَّثَنَا عَبْدُ اللَّهِ بْنُ مُحَمَّدٍ السُّلَمِيُّ قَالَ حَدَّثَنَا مُحَمَّدُ بْنُ عَبْدِ الرَّحْمَنِ‌ قَالَ حَدَّثَنَا مُحَمَّدُ بْنُ سَعِيدِ بْنِ مُحَمَّدٍ قَالَ حَدَّثَنَا الْعَبَّاسُ بْنُ أَبِي عَمْرٍو عَنْ صَدَقَةَ بْنِ أَبِي مُوسَى عَنْ أَبِي نَضْرَةَ |
| S105995 · 27045 1:308–313 | 7780decfda43 | G | حَدَّثَنَا أَبِي وَ مُحَمَّدُ بْنُ الْحَسَنِ رَضِيَ اللَّهُ عَنْهُمَا قَالا حَدَّثَنَا سَعْدُ بْنُ عَبْدِ اللَّهِ وَ عَبْدُ اللَّهِ بْنُ جَعْفَرٍ الْحِمْيَرِيُّ جَمِيعاً عَنْ أَبِي الْحَسَنِ صَالِحِ بْنِ أَبِي حَمَّادٍ وَ الْحَسَنِ بْنِ طَرِيفٍ جَمِيعاً عَنْ بَكْرِ بْنِ ص … ِ نَاتَانَةَ وَ أَحْمَدُ بْنُ زِيَادٍ الْهَمَدَانِيُّ رَضِيَ اللَّهُ عَنْهُمْ قَالُوا حَدَّثَنَا عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ إِبْرَاهِيمَ بْنِ هَاشِمٍ عَنْ بَكْرِ بْنِ صَالِحٍ عَنْ عَبْدِ الرَّحْمَنِ بْنِ سَالِمٍ عَنْ أَبِي بَصِيرٍ عَنْ أَبِي عَبْدِ اللَّهِ ع |
| S105996 · 27045 1:313–315 | d7420447c8d5 | CCCCCCCC | حَدَّثَنَا أَبِي وَ مُحَمَّدُ بْنُ الْحَسَنِ رَضِيَ اللَّهُ عَنْهُمَا قَالا حَدَّثَنَا سَعْدُ بْنُ عَبْدِ اللَّهِ وَ عَبْدُ اللَّهِ بْنُ جَعْفَرٍ الْحِمْيَرِيُّ وَ مُحَمَّدُ بْنُ يَحْيَى الْعَطَّارُ وَ أَحْمَدُ بْنُ إِدْرِيسَ جَمِيعاً قَالُوا حَدَّثَنَا أَحْمَدُ بْنُ أَبِي عَبْدِ اللَّهِ الْبَرْقِيُّ قَالَ حَدَّثَنَا أَبُو هَاشِمٍ دَاوُدُ بْنُ الْقَاسِمِ الْجَعْفَرِيُّ عَنْ أَبِي جَعْفَرٍ الثَّانِي مُحَمَّدِ بْنِ عَلِيٍّ ع |
| S106000 · 27045 1:317 | d8b537896939 | — | NOT_RETRIEVED |
| S106036 · 27045 2:335 | 950c12f267f7 | CC | حَدَّثَنَا مُحَمَّدُ بْنُ عَلِيٍّ مَاجِيلَوَيْهِ وَ مُحَمَّدُ بْنُ مُوسَى بْنِ الْمُتَوَكِّلِ رَضِيَ اللَّهُ عَنْهُمَا قَالا حَدَّثَنَا مُحَمَّدُ بْنُ يَحْيَى الْعَطَّارُ عَنْ مُحَمَّدِ بْنِ الْحَسَنِ الصَّفَّارُ عَنْ أَبِي طَالِبٍ عَبْدِ اللَّهِ بْنِ الصَّلْتِ الْقُمِّيِّ عَنْ عُثْمَانَ بْنِ عِيسَى عَنْ سَمَاعَةَ بْنِ مِهْرَانَ |
| S106039 · 27045 2:336–337 | a7c71aa6051a | CCCCC | حَدَّثَنَا أَحْمَدُ بْنُ الْحَسَنِ الْقَطَّانُ‌ وَ عَلِيُّ بْنُ أَحْمَدَ بْنِ مُحَمَّدٍ الدَّقَّاقُ وَ عَلِيُّ بْنُ عَبْدِ اللَّهِ الْوَرَّاقُ وَ عَبْدُ اللَّهِ [بْنُ‌] مُحَمَّدٍ الصَّائِغُ وَ مُحَمَّدُ بْنُ أَحْمَدَ الشَّيْبَانِيُّ رَضِيَ اللَّهُ عَنْهُمْ قَالُوا حَدَّثَنَا أَحْمَدُ بْنُ يَحْيَى بْنِ زَكَرِيَّا الْقَطَّانُ قَالَ حَدَّثَنَا بَكْرُ بْنُ عَبْدِ اللَّهِ بْنِ حَبِيبٍ قَالَ حَدَّثَنَا تَمِيمُ بْنُ بُهْلُولٍ قَالَ حَدَّثَنَا عَبْدُ اللَّهِ بْنُ أَبِي الْهُذَيْلِ‌ وَ |
| S106043 · 27045 2:338 | 9bc989effee0 | — | NOT_RETRIEVED |
| S106083 · 27045 2:358 | d40877a0c78e | R | حَدَّثَنَا عَلِيُّ بْنُ أَحْمَدَ بْنِ مُحَمَّدِ بْنِ عِمْرَانَ الدَّقَّاقُ قَالَ حَدَّثَنَا مُحَمَّدُ بْنُ أَبِي عَبْدِ اللَّهِ الْكُوفِيُّ قَالَ حَدَّثَنَا مُوسَى بْنُ عِمْرَانَ النَّخَعِيُّ عَنْ عَمِّهِ الْحُسَيْنِ بْنِ يَزِيدَ النَّوْفَلِيِّ عَنْ عَلِيِّ بْنِ أَبِي حَمْزَةَ عَنْ أَبِي بَصِيرٍ |
| S106165 · 27045 2:431 | df176c55440a | C | حَدَّثَنَا مُحَمَّدُ بْنُ مُوسَى بْنِ الْمُتَوَكِّلِ رَضِيَ اللَّهُ عَنْهُ قَالَ حَدَّثَنَا عَبْدُ اللَّهِ بْنُ جَعْفَرٍ الْحِمْيَرِيُّ قَالَ حَدَّثَنَا مُحَمَّدُ بْنُ أَحْمَدَ الْعَلَوِيُّ عَنْ أَبِي غَانِمٍ الْخَادِمِ |
| S106173 · 27045 2:433–434 | 7261a852bde5 | C | حَدَّثَنَا أَبُو الْعَبَّاسِ أَحْمَدُ بْنُ الْحُسَيْنِ بْنِ عَبْدِ اللَّهِ بْنِ مِهْرَانَ الْآبِيُّ الْأَزْدِيُّ الْعَرُوضِيُ‌ بِمَرْوَ قَالَ حَدَّثَنَا أَحْمَدُ بْنُ الْحَسَنِ بْنِ إِسْحَاقَ الْقُمِّيُ‌ |
| S106182 · 27045 2:440 | 7d37223923aa | — | NOT_RETRIEVED |
| S106183 · 27045 2:440 | db7bd20e8230 | U | حَدَّثَنَا مُحَمَّدُ بْنُ مُوسَى بْنِ الْمُتَوَكِّلِ رَضِيَ اللَّهُ عَنْهُ قَالَ حَدَّثَنَا عَبْدُ اللَّهِ بْنُ جَعْفَرٍ الْحِمْيَرِيُّ |
| S106184 · 27045 2:440 | b9af26ba4a6c | — | NOT_RETRIEVED |
| S106188 · 27045 2:441–442 | 7252790958fd | CC | 14 حَدَّثَنَا أَبِي وَ مُحَمَّدُ بْنُ الْحَسَنِ رَضِيَ اللَّهُ عَنْهُمَا قَالا حَدَّثَنَا عَبْدُ اللَّهِ بْنُ جَعْفَرٍ الْحِمْيَرِيُّ |
| S106198 · 27045 2:473–476 | cdd0a215cd6e | G | حَدَّثَنَا أَبُو الْحَسَنِ عَلِيُّ بْنُ الْحَسَنِ بْنِ عَلِيِّ بْنِ مُحَمَّدِ بْنِ عَلِيِّ بْنِ الْحُسَيْنِ بْنِ عَلِيِّ بْنِ أَبِي طَالِبٍ ع قَالَ سَمِعْتُ أَبَا الْحُسَيْنِ الْحَسَنَ بْنَ وَجْنَاءَ يَقُولُ حَدَّثَنَا أَبِي عَنْ جَدِّهِ‌ أَنَّهُ كَانَ فِي دَارِ الْحَسَنِ … َ عَلَيْهِمْ مِنَ الْبَابِ وَ أَنَا أَنْظُرُ إِلَيْهِ وَ هُوَ ع ابْنُ سِتِّ سِنِينَ فَلَمْ يَرَهُ أَحَدٌ حَتَّى غَابَ. - - وَ وَجَدْتُ مُثْبَتاً فِي بَعْضِ الْكُتُبِ الْمُصَنَّفَةِ فِي التَّوَارِيخِ وَ لَمْ أَسْمَعْهُ إِلَّا عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ بْنِ عَبَّادٍ |
| S106238 · 27045 2:501–502 | 96c7c3e2f324 | C | وَ حَدَّثَنَا أَبُو جَعْفَرٍ مُحَمَّدُ بْنُ عَلِيٍّ الْأَسْوَدُ رَضِيَ اللَّهُ عَنْهُ |
| S106241 · 27045 2:502–503 | ad5e4acd09dd | C | وَ حَدَّثَنَا أَبُو جَعْفَرٍ مُحَمَّدُ بْنُ عَلِيٍّ الْأَسْوَدُ رَضِيَ اللَّهُ عَنْهُ |
| S131296 · 27197 1:283–284 | 6f194cbecba7 | G | وبالاسناد عن أبي محمّد الفحام ، قال : حدّثني عمّي ، قال : حدّثني أبو العباس أحمد بن عبدالله بن عليّ الرواس ، قال : حدّثنا أبو عبدالله عبدالرحمن بن عبدالله العمري ، قال : حدّثنا أبو سلمة يحيى بن المغيرة ، قال : حدّثني أخي محمّد بن المغيرة ، عن محمّد بن سنان ، عن سيدنا أبي عبدالله جعفر بن محمّد عليه‌السلام |
| S131459 · 27197 1:391–394 | 3cf4fec0a88c | C | حدّثني السيّد الزاهد والدي رضي‌الله‌عنه والقاضي أبو أحمد بن إبراهيم بن مطرف بن الحسن المطرفي ، ان الشيخ سعيد بن عبدالرحمان بن محمّد بن عبدالله بن إدريس الاسترابادي |
| S124967 · 27725 1:291–292 | 07019e649f6e | R | أَبُو مُحَمَّدٌ الْفَحَّامُ، قَالَ: حَدَّثَنِي عَمِّي، قَالَ: حَدَّثَنِي أَبُو الْعَبَّاسِ أَحْمَدُ بْنُ عَبْدِ اللَّهِ بْنِ عَلِيِّ الرَّأْسُ، قَالَ: حَدَّثَنَا أَبُو عَبْدِ اللَّهِ عَبْدُ الرَّحْمَنِ بْنُ عَبْدِ اللَّهِ الْعَمْرِيُّ، قَالَ: حَدَّثَنَا أَبُو سَلَمَةَ يَحْيَى بْنُ الْمُغِيرَةِ، قَالَ: حَدَّثَنِي أَخِي مُحَمَّدُ بْنُ الْمُغِيرَةِ، عَنْ مُحَمَّدِ بْنِ سِنَانٍ، عَنْ سَيِّدِنَا أَبِي عَبْدِ اللَّهِ جَعْفَرِ بْنِ مُحَمَّدٍ (عَلَيْهِمَا السَّلَامُ) |
| S132147 · 27788 1:134–135 | 235287c1a977 | C | وروي أبو بصير عن أبي عبد الله عليه‌السلام |
| S132165 · 27788 1:244–252 | e912b2c2fe48 | — | NOT_RETRIEVED |
| S132298 · 27788 1:473–480 | 867b0c644339 | CC | زيارة أبي عبد الله الحسين عليه‌السلام في يوم عاشوراء أخبرنا الشيخ الفقيه العالم عماد الدين محمد بن أبي القاسم الطبري قراءة عليه وانا اسمع في شهور سنة ثلاث وخمسين وخمسمائة بمشهد مولانا أمير المؤمنين صلوات الله عليه ، عن الشيخ المفيد أبي على الحسن بن محمد ، عن والده الشيخ أبي جعفر رضي‌الله‌عنه ، عن الشيخ المفيد أبي عبد الله محمد بن محمد بن النعمان ، عن ابن قولويه وأبي جعفر بن بابويه ، عن محمد بن يعقوب الكليني ، عن علي بن إبراهيم ، عن أبيه ، عن ابن أبي عمير ، عن عبد الله بن سنان |
| S104371 · 70349 1:106–109 | 5a87309914dd | — | سعد بن عبد الله ، وعبد الله بن جعفر الحميري ، ومحمد بن يحيى العطار ، وأحمد بن إدريس ، جميعا قالوا : حدثنا أحمد بن أبي عبد الله البرقي ، قال : حدثنا أبو هاشم داود بن القاسم الجعفري ، عن أبي جعفر الثاني محمد بن علي عليهما‌السلام |
| S106395 · 86022 1:139 | 1ab347c0e1ff | C | عبّاد ، عن عمرو ، عن أبي حمزة ، قال : سمعت عليّ بن الحسين ( عليه السلام ) |
| S106396 · 86022 1:139 | 85f912547e84 | G | عبّاد رفعه إلى أبي جعفر ( عليه السلام ) |
| S106398 · 86022 1:140 | f01bd8e490f5 | C | عبّاد ، عن عمرو ، عن أبي الجارود ، عن أبي جعفر ( عليه السلام ) |
| S106525 · 86022 1:196–197 | ebe32bca2818 | C | زيد ، عن أبي عبد الله ( عليه السلام ) |
| S106526 · 86022 1:197 | bd2448896d4e | C | زيد ، عن أبي عبد الله ( عليه السلام ) |
| S106740 · 86022 1:266–269 | bb63fe422260 | C | جعفر ، عن ذريح |

### Schedule V. Conservative witness ledgers and dual roles

For each named set, all shared_lower_links are shown with the engine's link key, canonical label and the two UID lists. Their union is all_witness_uids. Endpoint counts refer to the same set and mode. An empty list is printed as []. A surface key can conflate homonyms and a person key can be a mistaken identification. The full JSON, including exact unabridged engine records and alternative-mode runs, is retained in the local research folder.

**A.adjacent** · total_witnesses 6 · distinct_endpoint_count 4 · shared_lower_links 6

K1389 K1396 S110085 K1391 F5400 K1388

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K1389 K1391 K1388 |
| person:2807 | الحسن بن رباط | false |  | K1389 K1396 |
| person:3063 | الحسن بن محبوب | false |  | K1391 F5400 |
| person:4642 | زرارة بن أعين | false | K1389 K1396 |  |
| person:8659 | عمر بن أذينة | false |  | K1389 K1396 |
| surface:محمد بن الحسین | محمد بن الحسین | false |  | K1391 K1388 |

**A.checks** · total_witnesses 5 · distinct_endpoint_count 5 · shared_lower_links 0

S106740 S121607 S104936 S105086 S105226

[]

**A.core** · total_witnesses 14 · distinct_endpoint_count 10 · shared_lower_links 9

K1388 K1389 K1391 K1392 K1393 K1396 K1397 K1398 K1400 K1402 S106396 S110084 S110085 S121607

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K1388 K1389 K1391 K1393 K1402 |
| person:4642 | زرارة بن أعين | false | K1389 K1396 K1398 |  |
| surface:محمد بن الفضیل | محمد بن الفضیل | true | S110084 | K1392 |
| person:2807 | الحسن بن رباط | false |  | K1389 K1396 |
| person:332 | إبراهيم بن هاشم أبو إسحاق القمي | false |  | K1397 S110084 |
| person:7781 | علي بن إبراهيم بن هاشم | false |  | K1392 K1397 |
| person:8659 | عمر بن أذينة | false |  | K1389 K1396 |
| surface:ابی حمزة | ابی حمزة | false | K1388 K1392 |  |
| surface:محمد بن الحسین | محمد بن الحسین | false |  | K1388 K1391 |

**A.cross** · total_witnesses 18 · distinct_endpoint_count 10 · shared_lower_links 13

S104529 S104533 S104943 S105104 S105216 S105348 S105955 S121580 S121585 S121586 S104936 S121567 S121573 S105948 S117734 S123437 S104968 S105340

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:511 | أحمد بن الحسن القطان | false |  | S121580 S121585 S121586 S121573 S105948 S117734 S123437 |
| person:15291 | الشعبي | false |  | S104533 S105348 S105955 S121586 S121567 |
| person:2010 | جابر بن سمرة | false | S121580 S121586 S121573 S105948 S123437 |  |
| surface:زیاد بن علاقة | زیاد بن علاقة | true | S104968 | S121573 S105948 S123437 |
| surface:عمی ابراهیم بن محمد | عمی ابراهیم بن محمد | false |  | S121573 S105948 S117734 S123437 |
| surface:ابو القاسم هارون بن اسحاق یعنی الهمدانی | ابو القاسم هارون بن اسحاق یعنی الهمدانی | false |  | S121573 S105948 S104968 |
| surface:مسروق | مسروق | false | S105348 S105955 S121567 |  |
| surface:جابر بن سمرة السوائی | جابر بن سمرة السوائی | false | S104533 S121585 |  |
| surface:سعید بن عمرو بن اشوع | سعید بن عمرو بن اشوع | false |  | S121585 S121586 |
| surface:سفیان بن حسین | سفیان بن حسین | false |  | S121585 S121586 |
| surface:سماک | سماک | false |  | S104943 S121580 |
| surface:عبد الرحمن بن ابی حاتم | عبد الرحمن بن ابی حاتم | false |  | S121580 S121585 |
| surface:مجالد بن سعید | مجالد بن سعید | false |  | S104533 S105348 |

**A.prophetic** · total_witnesses 9 · distinct_endpoint_count 5 · shared_lower_links 5

S104527 S104968 S105340 S105948 S117734 S121573 S123437 S121567 S104936

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| surface:زیاد بن علاقة | زیاد بن علاقة | true | S104968 | S105948 S121573 S123437 |
| person:2010 | جابر بن سمرة | false | S104527 S105948 S121573 S123437 |  |
| person:511 | أحمد بن الحسن القطان | false |  | S105948 S117734 S121573 S123437 |
| surface:عمی ابراهیم بن محمد | عمی ابراهیم بن محمد | false |  | S105948 S117734 S121573 S123437 |
| surface:ابو القاسم هارون بن اسحاق یعنی الهمدانی | ابو القاسم هارون بن اسحاق یعنی الهمدانی | false |  | S104968 S105948 S121573 |

**A.recensions** · total_witnesses 20 · distinct_endpoint_count 12 · shared_lower_links 16

S106395 S106396 S106398 S105353 S105354 K1388 K1389 K1391 K1393 K1396 K1397 K1398 K1399 K1400 K1402 S110084 S110085 S106036 S104469 S121607

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K1388 K1389 K1391 K1393 K1399 K1402 |
| person:13940 | أبو الجارود | false | S106398 S105353 K1391 K1399 |  |
| surface:محمد بن الحسین | محمد بن الحسین | false |  | S105353 K1388 K1391 K1399 |
| surface:عباد | عباد | true | S106396 | S106395 S106398 |
| person:4642 | زرارة بن أعين | false | K1389 K1396 K1398 |  |
| person:10150 | محمد بن أحمد النهدي | false |  | K1388 K1399 |
| person:11961 | محمد بن يحيى العطار | false |  | S106036 S121607 |
| person:14252 | أبو سعيد العصفوري | false |  | K1388 K1399 |
| person:2807 | الحسن بن رباط | false |  | K1389 K1396 |
| person:332 | إبراهيم بن هاشم أبو إسحاق القمي | false |  | K1397 S110084 |
| person:5521 | سماعة بن مهران | false | K1402 S106036 |  |
| person:7574 | عثمان بن عيسى | false |  | K1402 S106036 |
| person:8599 | عمار بن مروان | false |  | K1388 K1399 |
| person:8659 | عمر بن أذينة | false |  | K1389 K1396 |
| surface:ابی حمزة | ابی حمزة | false | S106395 K1388 |  |
| surface:عمرو | عمرو | false |  | S106395 S106398 |

**A.reviewed_near** · total_witnesses 4 · distinct_endpoint_count 4 · shared_lower_links 0

S121607 S104936 S105086 S105226

[]

**A.variants** · total_witnesses 11 · distinct_endpoint_count 9 · shared_lower_links 4

K1389 K1396 S110085 K1393 S104469 S121607 K1399 K1400 S106396 S106740 S105363

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K1389 K1393 K1399 |
| person:2807 | الحسن بن رباط | false |  | K1389 K1396 |
| person:4642 | زرارة بن أعين | false | K1389 K1396 |  |
| person:8659 | عمر بن أذينة | false |  | K1389 K1396 |

**B.checks** · total_witnesses 25 · distinct_endpoint_count 24 · shared_lower_links 3

tahdhib-7040 tahdhib-10475 K1389 S129196 K1325 K1384 S106740 S126777 K596 S105862 S117462 S117749 S118196 S123079 S105094 S130874 tahdhib-2746 tahdhib-7187 S105360 S105480 S105581 S131459 S132061 S132147 S132298

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K1389 K1384 |
| person:2975 | الحسن بن علي بن فضال | false |  | S105862 tahdhib-2746 |
| surface:علی بن الفضل بن العباس البغدادی | علی بن الفضل بن العباس البغدادی | false | S118196 S123079 |  |

**B.context** · total_witnesses 5 · distinct_endpoint_count 3 · shared_lower_links 4

K1385 S117742 S124967 S131296 S132165

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:10875 | محمد بن سنان أبو جعفر الزاهري | false | S124967 S131296 |  |
| surface:ابو سلمة یحیی بن المغیرة | ابو سلمة یحیی بن المغیرة | false |  | S124967 S131296 |
| surface:اخی محمد بن المغیرة | اخی محمد بن المغیرة | false |  | S124967 S131296 |
| surface:عمی | عمی | false |  | S124967 S131296 |

**B.cross** · total_witnesses 19 · distinct_endpoint_count 14 · shared_lower_links 21

S117462 S117749 S117742 S106039 S121606 S105238 S104484 S104471 S105995 S117724 K1385 S105360 S105363 S105927 S105055 S105994 S117723 S128539 S128581

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| surface:محمد بن ابراهیم بن اسحاق الطالقانی | محمد بن ابراهیم بن اسحاق الطالقانی | true | S117749 | S105055 S105994 S117723 |
| person:6342 | عبد الرحمن بن سالم | false |  | S104471 S105995 S117724 K1385 |
| surface:ابی بصیر | ابی بصیر | false | S104471 S105995 S117724 K1385 |  |
| surface:بکر بن صالح | بکر بن صالح | false |  | S104471 S105995 S117724 K1385 |
| person:15659 | سعد بن عبد الله بن ابی خلف الاشعری القمی | false |  | S104471 S105995 S117724 |
| person:1918 | تميم بن بهلول | false |  | S117742 S106039 S121606 |
| person:511 | أحمد بن الحسن القطان | false |  | S117742 S106039 S121606 |
| person:5767 | صالح بن أبي حماد | false |  | S105995 S117724 K1385 |
| person:1008 | أحمد بن هلال | false |  | S105927 S105055 |
| person:1015 | أحمد بن يحيى بن زكريا القطان أبو العباس | false |  | S106039 S121606 |
| person:15753 | بکر بن عبد الله بن حبیب المزنی | false |  | S106039 S121606 |
| person:680 | أحمد بن علي بن إبراهيم بن هاشم | false |  | S105995 S117724 |
| person:769 | أحمد بن مابنداذ «مابنداد- مابندار» | false |  | S105927 S105055 |
| person:8027 | علي بن الحسين بن موسى بن بابويه | false |  | S105995 S117724 |
| person:9477 | القاسم بن عبد الرحمن الصيرفي | false | S105927 S105055 |  |
| person:9983 | محمد بن أبي عمير | false |  | S105927 S105055 |
| surface:ابو عمرو سعید بن محمد بن نصر القطان | ابو عمرو سعید بن محمد بن نصر القطان | false |  | S105994 S117723 |
| surface:العباس بن ابی عمرو | العباس بن ابی عمرو | false |  | S105994 S117723 |
| surface:عبد الله بن ابی الهذیل | عبد الله بن ابی الهذیل | false | S106039 S121606 |  |
| surface:محمد بن سعید بن محمد | محمد بن سعید بن محمد | false |  | S105994 S117723 |
| surface:محمد بن همام | محمد بن همام | false |  | S105927 S105055 |

**B.khidr** · total_witnesses 9 · distinct_endpoint_count 4 · shared_lower_links 5

K1383 K1384 S104468 S105996 S117757 S119240 S128203 S105366 S104371

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| surface:ابی هاشم داود بن القاسم الجعفری | ابی هاشم داود بن القاسم الجعفری | false | K1383 S117757 S119240 S105366 |  |
| person:15659 | سعد بن عبد الله بن ابی خلف الاشعری القمی | false |  | S105996 S117757 S119240 |
| person:414 | أحمد بن أبي عبد الله البرقي | false |  | S105996 S117757 S104371 |
| surface:ابو هاشم داود بن القاسم الجعفری | ابو هاشم داود بن القاسم الجعفری | false | S104468 S105996 S104371 |  |
| person:8027 | علي بن الحسين بن موسى بن بابويه | false |  | S105996 S119240 |

**B.long** · total_witnesses 5 · distinct_endpoint_count 2 · shared_lower_links 7

K1385 S104471 S105995 S117724 S105360

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:6342 | عبد الرحمن بن سالم | false |  | K1385 S104471 S105995 S117724 |
| surface:ابی بصیر | ابی بصیر | false | K1385 S104471 S105995 S117724 |  |
| surface:بکر بن صالح | بکر بن صالح | false |  | K1385 S104471 S105995 S117724 |
| person:15659 | سعد بن عبد الله بن ابی خلف الاشعری القمی | false |  | S104471 S105995 S117724 |
| person:5767 | صالح بن أبي حماد | false |  | K1385 S105995 S117724 |
| person:680 | أحمد بن علي بن إبراهيم بن هاشم | false |  | S105995 S117724 |
| person:8027 | علي بن الحسين بن موسى بن بابويه | false |  | S105995 S117724 |

**B.personal** · total_witnesses 7 · distinct_endpoint_count 6 · shared_lower_links 9

S105927 S105055 S105363 S128539 S128581 S105994 S117723

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| surface:محمد بن ابراهیم بن اسحاق الطالقانی | محمد بن ابراهیم بن اسحاق الطالقانی | false |  | S105055 S105994 S117723 |
| person:1008 | أحمد بن هلال | false |  | S105927 S105055 |
| person:769 | أحمد بن مابنداذ «مابنداد- مابندار» | false |  | S105927 S105055 |
| person:9477 | القاسم بن عبد الرحمن الصيرفي | false | S105927 S105055 |  |
| person:9983 | محمد بن أبي عمير | false |  | S105927 S105055 |
| surface:ابو عمرو سعید بن محمد بن نصر القطان | ابو عمرو سعید بن محمد بن نصر القطان | false |  | S105994 S117723 |
| surface:العباس بن ابی عمرو | العباس بن ابی عمرو | false |  | S105994 S117723 |
| surface:محمد بن سعید بن محمد | محمد بن سعید بن محمد | false |  | S105994 S117723 |
| surface:محمد بن همام | محمد بن همام | false |  | S105927 S105055 |

**B.short** · total_witnesses 3 · distinct_endpoint_count 3 · shared_lower_links 1

K1391 F5400 S105995

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:3063 | الحسن بن محبوب | false |  | K1391 F5400 |

**B.speech** · total_witnesses 5 · distinct_endpoint_count 4 · shared_lower_links 5

S105927 S105055 S105363 S128539 S128581

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:1008 | أحمد بن هلال | false |  | S105927 S105055 |
| person:769 | أحمد بن مابنداذ «مابنداد- مابندار» | false |  | S105927 S105055 |
| person:9477 | القاسم بن عبد الرحمن الصيرفي | false | S105927 S105055 |  |
| person:9983 | محمد بن أبي عمير | false |  | S105927 S105055 |
| surface:محمد بن همام | محمد بن همام | false |  | S105927 S105055 |

**C.agency_near** · total_witnesses 8 · distinct_endpoint_count 7 · shared_lower_links 2

K863 S106241 S106238 S106165 S106188 istibsar-1065 S105581 S105467

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:6724 | عبد الله بن جعفر الحميري | true | S106188 | S106165 |
| person:11212 | محمد بن علي الأسود | false | S106241 S106238 |  |

**C.agents** · total_witnesses 3 · distinct_endpoint_count 2 · shared_lower_links 1

K863 S106188 S106183

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:6724 | عبد الله بن جعفر الحميري | false | S106188 S106183 |  |

**C.ban** · total_witnesses 1 · distinct_endpoint_count 1 · shared_lower_links 0

K881

[]

**C.checks** · total_witnesses 15 · distinct_endpoint_count 13 · shared_lower_links 4

tahdhib-11955 K881 S106183 S129196 K863 K1384 S106188 K6477 S106241 S106238 S106165 istibsar-1065 S105581 S105439 S105467

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:6724 | عبد الله بن جعفر الحميري | true | S106183 S106188 | S106165 |
| person:11212 | محمد بن علي الأسود | false | S106241 S106238 |  |
| person:11807 | محمد بن موسى بن المتوكل | false |  | S106183 S106165 |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K881 K1384 |

**C.firsthand** · total_witnesses 7 · distinct_endpoint_count 6 · shared_lower_links 4

K859 K862 K865 K870 K874 K876 S106165

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| surface:علی بن محمد | علی بن محمد | false |  | K859 K862 K874 K876 |
| person:2199 | جعفر بن علي بن الحسن | false |  | K859 K874 |
| person:2306 | جعفر بن محمد المكفوف | false |  | K859 K874 |
| person:8798 | عمرو الأهوازي | false | K859 K874 |  |

**C.more** · total_witnesses 12 · distinct_endpoint_count 8 · shared_lower_links 3

S105480 S106173 S106182 S106183 S106184 S106188 S106165 S106238 S106241 S105467 S105581 S105506

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:6724 | عبد الله بن جعفر الحميري | true | S106183 S106188 | S106165 |
| person:11212 | محمد بن علي الأسود | false | S106238 S106241 |  |
| person:11807 | محمد بن موسى بن المتوكل | false |  | S106183 S106165 |

**C.prohibition** · total_witnesses 6 · distinct_endpoint_count 6 · shared_lower_links 0

K878 K879 K880 K881 K863 S106188

[]

**C.relay** · total_witnesses 7 · distinct_endpoint_count 5 · shared_lower_links 3

K860 K866 K863 S106183 S106188 S105467 S105581

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:10061 | محمد بن أحمد بن خاقان | false | K860 K866 |  |
| person:6724 | عبد الله بن جعفر الحميري | false | S106183 S106188 |  |
| surface:علی بن محمد | علی بن محمد | false |  | K860 K866 |

**C.relevant_good** · total_witnesses 2 · distinct_endpoint_count 2 · shared_lower_links 0

K881 S106183

[]

**C.relevant_MP** · total_witnesses 4 · distinct_endpoint_count 3 · shared_lower_links 1

K881 K863 S106183 S106188

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:6724 | عبد الله بن جعفر الحميري | false | S106183 S106188 |  |

**C.relevant_near** · total_witnesses 7 · distinct_endpoint_count 6 · shared_lower_links 2

K863 S106241 S106238 S106165 S106188 S105581 S105467

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:6724 | عبد الله بن جعفر الحميري | true | S106188 | S106165 |
| person:11212 | محمد بن علي الأسود | false | S106241 S106238 |  |

**C.reporting** · total_witnesses 2 · distinct_endpoint_count 2 · shared_lower_links 0

K881 S106183

[]

**C.reviewed_pass** · total_witnesses 1 · distinct_endpoint_count 1 · shared_lower_links 0

K881

[]

**C.same** · total_witnesses 2 · distinct_endpoint_count 2 · shared_lower_links 0

K863 S106188

[]

**C.son** · total_witnesses 8 · distinct_endpoint_count 7 · shared_lower_links 5

K858 K859 K861 K862 K865 K874 K876 S106165

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| surface:علی بن محمد | علی بن محمد | false |  | K859 K862 K874 K876 |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K858 K865 |
| person:2199 | جعفر بن علي بن الحسن | false |  | K859 K874 |
| person:2306 | جعفر بن محمد المكفوف | false |  | K859 K874 |
| person:8798 | عمرو الأهوازي | false | K859 K874 |  |

**D.crisis** · total_witnesses 17 · distinct_endpoint_count 16 · shared_lower_links 7

K807 K808 K845 K847 K848 K850 K851 K853 K863 K871 K873 K891 K922 K1325 S104470 S106740 S105363

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| surface:علی بن محمد | علی بن محمد | false |  | K807 K845 K850 K853 K873 K891 S104470 |
| person:3593 | الحسين بن محمد الأشعري | true | K1325 | K848 |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K851 K922 |
| person:12626 | منصور بن السندي | false |  | K891 S104470 |
| person:14176 | أبو داود المسترق | false |  | K891 S104470 |
| person:1513 | الأصبغ بن نباتة | false | K891 S104470 |  |
| person:1993 | ثعلبة بن ميمون | false |  | K891 S104470 |

**D.dispute** · total_witnesses 15 · distinct_endpoint_count 10 · shared_lower_links 8

S106525 S106526 S108340 S108380 S105774 S105765 K922 K853 K845 K851 K1325 S106198 S105506 S104470 K891

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| surface:علی بن محمد | علی بن محمد | false |  | K853 K845 S104470 K891 |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K922 K851 |
| person:12626 | منصور بن السندي | false |  | S104470 K891 |
| person:14176 | أبو داود المسترق | false |  | S104470 K891 |
| person:1513 | الأصبغ بن نباتة | false | S104470 K891 |  |
| person:1993 | ثعلبة بن ميمون | false |  | S104470 K891 |
| person:901 | أحمد بن محمد بن عيسى الأشعري | false |  | S108340 K922 |
| surface:زید | زید | false | S106525 S106526 |  |

**D.mahdism** · total_witnesses 10 · distinct_endpoint_count 7 · shared_lower_links 4

S106740 S105363 S105759 S106083 S106036 S106043 S106000 S117758 K1402 S110084

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| surface:محمد بن الفضیل | محمد بن الفضیل | true | S110084 | S105759 |
| person:332 | إبراهيم بن هاشم أبو إسحاق القمي | false |  | S117758 S110084 |
| person:5521 | سماعة بن مهران | false | S106036 K1402 |  |
| person:7574 | عثمان بن عيسى | false |  | S106036 K1402 |

**D.rivals** · total_witnesses 16 · distinct_endpoint_count 14 · shared_lower_links 5

S105276 S105287 S105288 S105289 S106525 S106526 S108340 S108380 K793 K806 K811 K922 S106740 S105759 S106083 S105363

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:901 | أحمد بن محمد بن عيسى الأشعري | false |  | S108340 K793 K811 K922 |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K793 K811 K922 |
| person:13272 | هشام بن سالم | true | K922 | K793 |
| person:3063 | الحسن بن محبوب | false |  | K793 K811 |
| surface:زید | زید | false | S106525 S106526 |  |

**N.chapters** · total_witnesses 103 · distinct_endpoint_count 87 · shared_lower_links 56

K760–K862

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| surface:محمد بن علی | محمد بن علی | false |  | K792 K795 K798 K799 K802 K813 K816 K817 K818 K820 K821 K822 K823 K824 K825 K826 K831 K832 K833 K834 K835 |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K760 K761 K767 K775 K779 K784 K788 K793 K801 K803 K804 K811 K828 K829 K836 K851 K858 |
| person:988 | أحمد بن مهران | false |  | K792 K795 K798 K799 K802 K813 K816 K817 K818 K820 K821 K822 K823 K824 K825 K832 |
| surface:احمد بن محمد | احمد بن محمد | false |  | K765 K766 K771 K773 K780 K781 K790 K791 K796 K797 K812 K819 K828 K830 |
| surface:علی بن محمد | علی بن محمد | false |  | K807 K810 K844 K845 K849 K850 K852 K853 K854 K855 K857 K859 K860 K862 |
| person:3593 | الحسين بن محمد الأشعري | false |  | K786 K787 K805 K809 K814 K837 K838 K839 K842 K848 K861 |
| person:7781 | علي بن إبراهيم بن هاشم | false |  | K763 K769 K770 K776 K789 K794 K800 K808 K840 K841 |
| person:332 | إبراهيم بن هاشم أبو إسحاق القمي | false |  | K763 K769 K770 K776 K782 K789 K800 K808 K841 |
| person:12455 | معلى بن محمد | false |  | K786 K787 K805 K809 K814 K837 K848 K861 |
| person:8052 | علي بن الحكم الأنباري | false |  | K765 K771 K772 K781 K790 K796 K819 |
| person:901 | أحمد بن محمد بن عيسى الأشعري | false |  | K767 K788 K793 K811 K829 K836 |
| person:10518 | محمد بن الحسين بن أبي الخطاب | false |  | K760 K761 K779 K801 K804 |
| person:10985 | محمد بن عبد الجبار | false |  | K764 K783 K803 K806 K815 |
| person:10061 | محمد بن أحمد بن خاقان | true | K860 | K838 K844 K849 |
| person:3024 | الحسن بن علي الوشاء | false |  | K786 K787 K805 K809 |
| person:427 | أحمد بن إدريس | false |  | K764 K783 K806 K815 |
| person:5604 | سهل بن زياد | false |  | K768 K777 K826 K827 |
| person:9985 | محمد بن أبي عمير زياد | false |  | K770 K788 K789 K814 |
| surface:اسحاق بن محمد | اسحاق بن محمد | false |  | K852 K853 K854 K855 |
| surface:طاهر | طاهر | false | K790 K791 K792 K804 |  |
| surface:محمد بن الحسن | محمد بن الحسن | false |  | K774 K777 K785 K826 |
| person:881 | أحمد بن محمد بن عبد الله بن مروان الأنباري | true | K848 K861 | K814 |
| surface:ابی بکر الحضرمی | ابی بکر الحضرمی | true | K764 K781 | K771 |
| person:10213 | محمد بن إسماعيل بن بزيع | false |  | K760 K764 K779 |
| person:10875 | محمد بن سنان أبو جعفر الزاهري | false |  | K762 K780 K805 |
| person:12467 | معمر بن خلاد | false | K828 K832 K837 |  |
| person:12612 | منصور بزرج | false |  | K760 K764 K779 |
| person:13940 | أبو الجارود | false | K770 K779 K780 |  |
| person:3063 | الحسن بن محبوب | false |  | K761 K793 K811 |
| person:3406 | الحسين بن سعيد الأهوازي | false |  | K767 K773 K780 |
| person:9477 | القاسم بن عبد الرحمن الصيرفي | false | K777 K798 K802 |  |
| surface:سهل | سهل | false |  | K762 K778 K785 |
| person:11945 | محمد بن يحيى بن درياب | true | K852 | K854 |
| person:13272 | هشام بن سالم | true | K788 | K793 |
| person:4367 | داود بن زربي | true | K823 | K807 |
| person:5894 | صفوان بن يحيى | true | K836 | K806 |
| surface:ابن ابی نصر | ابن ابی نصر | true | K831 | K766 |
| person:11467 | محمد بن عيسى بن عبيد | false |  | K794 K843 |
| person:12392 | معاوية بن حكيم بن معاوية | false |  | K812 K831 |
| person:1713 | بشار بن أحمد | false |  | K845 K846 |
| person:2131 | جعفر بن بشير | false |  | K763 K804 |
| person:2199 | جعفر بن علي بن الحسن | false |  | K845 K859 |
| person:3949 | حماد بن عيسى | false |  | K769 K773 |
| person:4400 | داود بن كثير | false | K813 K815 |  |
| person:5633 | سيف بن عميرة | false |  | K771 K781 |
| person:5893 | صفوان بن مهران | false | K800 K809 |  |
| person:7217 | عبد الله القلاء | false |  | K795 K802 |
| person:7797 | علي بن أبي حمزة | false |  | K765 K767 |
| person:8362 | علي بن محمد بن بندار | false |  | K768 K827 |
| surface:ابی هاشم الجعفری | ابی هاشم الجعفری | false | K853 K858 |  |
| surface:احمد | احمد | false |  | K833 K834 |
| surface:الحسین بن المختار | الحسین بن المختار | false | K818 K819 |  |
| surface:الخیرانی | الخیرانی | false | K839 K842 |  |
| surface:علی بن الحسن | علی بن الحسن | false |  | K775 K809 |
| surface:محمد بن الفضیل | محمد بن الفضیل | false |  | K761 K817 |
| surface:محمد بن الولید | محمد بن الولید | false |  | K807 K827 |

**N.controls** · total_witnesses 20 · distinct_endpoint_count 12 · shared_lower_links 19

S115066 S109719 S109724 S105267 S127931 S127960 S127982 S127998 S128006 S128040 S105459 K760 K783 K811 K836 K841 K845 K853 K858 K859

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:16355 | محمد بن یعقوب الکلینی | false |  | S127931 S127960 S127982 S127998 S128006 S128040 |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | S105267 K760 K811 K836 K858 |
| person:901 | أحمد بن محمد بن عيسى الأشعري | false |  | S105267 S127931 K811 K836 |
| surface:ابو القاسم جعفر بن محمد | ابو القاسم جعفر بن محمد | false |  | S127931 S127960 S127982 S127998 |
| surface:ابی هاشم الجعفری | ابی هاشم الجعفری | false | S128006 S128040 K853 K858 |  |
| surface:علی بن محمد | علی بن محمد | false |  | S128006 K845 K853 K859 |
| person:2199 | جعفر بن علي بن الحسن | false |  | S127998 K845 K859 |
| person:3683 | الحسين بن نعيم الصحاف | false | S105267 S127931 K811 |  |
| person:73 | إبراهيم بن أبي البلاد | false |  | S109719 S109724 K783 |
| person:10985 | محمد بن عبد الجبار | false |  | S109724 K783 |
| person:1435 | إسماعيل بن مرار | false | S127982 K841 |  |
| person:2256 | جعفر بن محمد بن الحسن بن محبوب | false |  | S105267 S127931 |
| person:8798 | عمرو الأهوازي | false | S105459 K859 |  |
| surface:ابو القاسم | ابو القاسم | false |  | S128006 S128040 |
| surface:احمد بن اسحاق | احمد بن اسحاق | false |  | S128040 K858 |
| surface:اسحاق بن محمد | اسحاق بن محمد | false |  | S128006 K853 |
| surface:اسماعیل بن محمد بن عبد الله بن علی بن الحسین | اسماعیل بن محمد بن عبد الله بن علی بن الحسین | false | S109719 K783 |  |
| surface:محمد بن سهل | محمد بن سهل | false |  | S109719 K783 |
| surface:محمد بن یحیی | محمد بن یحیی | false |  | S127931 S128040 |

**N.deictic** · total_witnesses 1 · distinct_endpoint_count 1 · shared_lower_links 0

K836

[]

**N.identification** · total_witnesses 7 · distinct_endpoint_count 7 · shared_lower_links 3

K788 K806 K811 K828 K836 K841 K858

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K788 K811 K828 K836 K858 |
| person:901 | أحمد بن محمد بن عيسى الأشعري | false |  | K788 K811 K836 |
| person:5894 | صفوان بن يحيى | true | K836 | K806 |

**N.qualified** · total_witnesses 3 · distinct_endpoint_count 3 · shared_lower_links 2

K806 K836 K858

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:5894 | صفوان بن يحيى | true | K836 | K806 |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K836 K858 |

**N.select** · total_witnesses 12 · distinct_endpoint_count 12 · shared_lower_links 8

K760 K769 K777 K781 K783 K793 K806 K811 K836 K841 K845 K858

| link_key | canonical_name_ar | dual_role | as_endpoint_uids | as_intermediary_uids |
| --- | --- | --- | --- | --- |
| person:11938 | محمد بن يحيى أبو جعفر العطار | false |  | K760 K793 K811 K836 K858 |
| person:901 | أحمد بن محمد بن عيسى الأشعري | false |  | K793 K811 K836 |
| person:5894 | صفوان بن يحيى | true | K836 | K806 |
| person:10985 | محمد بن عبد الجبار | false |  | K783 K806 |
| person:3063 | الحسن بن محبوب | false |  | K793 K811 |
| person:332 | إبراهيم بن هاشم أبو إسحاق القمي | false |  | K769 K841 |
| person:427 | أحمد بن إدريس | false |  | K783 K806 |
| person:7781 | علي بن إبراهيم بن هاشم | false |  | K769 K841 |

### Schedule VI. Edition register and retrieval record

A null field means explicitly null. NOT_RETRIEVED marks a missing field. Biḥār 71860 is text-only QUARANTINE by protocol even where the manifest is empty. The same zero graph weight applies to every collection-layer item. The six Sunni dictionaries supply name identification only. The attributed 27444 reconstruction is flagged as disputed even when its machine status is attributed_excerpt.

| source_book_id | Checked edition | action | digital_warning | attribution_status | trap |
| --- | --- | --- | --- | --- | --- |
| 10050 | المقنع | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 10083 | تهذيب الأحكام | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 10107 | علل الشرائع | STAGE_ONLY | null | staged_reports_review_only | Long lists share a header. Compare ʿUyūn and Faqīh at clause level. |
| 10112 | فقه الرضا | QUARANTINE | null | quarantined_text_only | Host names ʿAlī b. Bābawayh. Store competing attributions without promoting either. |
| 10241 | اختيار معرفة الرجال | STAGE_ONLY | null | rijal_reports_selection | Lost complete original. Prefer separate base over 14015 with Mīr Dāmād. Keep compiler comments out of reports. Inspect unit 0. |
| 10267 | مصباح المتهجد | STAGE_ONLY | null | staged_reports_review_only | Text by default. Only locally explicit chains qualify. |
| 10412 | الاحتجاج | QUARANTINE | null | quarantined_text_only | Prefer Arabic to Persian 86012 and 86013. Even exceptional isnāds stay text-only here. |
| 10414 | الزهد | STAGE_ONLY | "uncorrected" | staged_reports_review_only | Prefer traceable editor over unassigned 27373 pending collation. Distinguish introduction. |
| 10419 | نهج البلاغة | QUARANTINE | "uncorrected" | quarantined_text_only | Index by incipit and section. Earlier witnesses keep their own chains exclusively. |
| 10565 | جامع أحاديث الشيعة | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 11001 | الاختصاص | QUARANTINE | null | quarantined_text_only | Authorship and internal sources require separate dossiers. No automatic Mufīd edge. |
| 11002 | الإستبصار | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 11005 | الكافي- ط الاسلامية | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 11012 | روضة الواعظين و بصيرة المتعظين - ط القديمة | HARD_SKIP | null | reference_text | Skip bulk. Record a missing-source lead outside corpus. |
| 11013 | عوالي اللئالي | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 11015 | مستدرك الوسائل | HARD_SKIP | "checked_against_print" | reference_text | Skip body. Use separately catalogued conclusion 11011 and ingest identified antecedents. |
| 11021 | من لا يحضره الفقيه | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 11025 | وسائل الشيعة - ط آل البیت | HARD_SKIP | "uncorrected" | reference_text | Skip body and 11024, 27038. Use external locators only. No paths from abridgement or multiple headings. |
| 12008 | التفسير المنسوب إلى الإمام العسكري | QUARANTINE | null | quarantined_text_only | A recurring wrapper cannot supply independent chains. Distinguish citations in Ṣadūq. |
| 12013 | تفسير العياشي | QUARANTINE | null | quarantined_text_only | Surviving abridgement strips chains. Preserve terminal names as text mentions only. Check end at Q12. |
| 12015 | تفسير القمي | STAGE_ONLY | null | staged_reports_review_only | Segment Abū al-Jārūd, ʿAlī, wrapper and unknown. Reset at رجع. No global preface endorsement. |
| 12024 | تفسير نور الثقلين | HARD_SKIP | null | reference_text | Same rule. Repeated verse placement never multiplies reports. |
| 12146 | رجال الطوسي | CATALOGUE | null | primary_catalogue_and_strata | Repeated names are observations. Preserve لم يرو عنهم. Prefer signed edition to 86760 unless collation warrants change. |
| 12156 | مستدركات علم رجال الحديث | REFERENCE | "uncorrected" | reference_text | Modern compiler: an entry proves a name is recorded, not that the man is reliable or distinct. |
| 12538 | إرشاد القلوب إلى الصواب | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 13244 | مستدرك عوالم العلوم و المعارف | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 14010 | الفهرست | CATALOGUE | null | primary_catalogue_and_strata | Prefer named editor over bare 86948. Catalogue says Nashr Islāmī, imprint blank, AB names Nashr al-Fiqāha. Never silently reconcile. Compare Ṭabāṭabāʾī p. 408 in Tier 1B. |
| 14022 | خلاصة الأقوال | REFERENCE | null | attributed_excerpt | Preserve sections and source sigla. Cross-check 12147 only for variants. Do not duplicate copied verdicts. |
| 14028 | رجال النجاشي | CATALOGUE | "uncorrected" | primary_catalogue_and_strata | Keep قيل as reported. Entry 1112 distinguishes doctrine, transmission and book attribution. Uncorrected digital text. Check scan. |
| 14032 | عيون أخبار الرضا | STAGE_ONLY | null | staged_reports_review_only | Compare AB Aʿlamī against host before selection. Jahān 86808 is a distinct print. Split repeated family chains. |
| 14036 | معجم رجال الحديث | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 15015 | الأربعون حديثا | STAGE_ONLY | null | staged_reports_review_only | Check actual paths despite anthology design. No independence by chapter count. |
| 15032 | أمالي المرتضى | STAGE_ONLY | null | staged_reports_review_only | Selective. Distinguish poetry, objections and transmitted proofs. |
| 15033 | الأمالي | STAGE_ONLY | null | staged_reports_review_only | Keep majlis and date. No global import of Faqīh routes. |
| 15035 | الأمالي | STAGE_ONLY | null | staged_reports_review_only | Link sessions reused by Ṭūsī. Separate opening transmission of collection. Check preliminary unit separately. |
| 15046 | التوحيد | STAGE_ONLY | "uncorrected" | staged_reports_review_only | Split قال مصنف هذا الكتاب explanations. Compare Maʿānī and ʿUyūn before counting. |
| 15047 | الثاقب في المناقب | QUARANTINE | "uncorrected" | quarantined_text_only | Fetch only specific citation requests. |
| 15052 | الخرائج والجرائح | QUARANTINE | null | quarantined_text_only | Only unmatched or disputed passages. Do not convert narrative dialogue into links. |
| 15056 | الدعوات | QUARANTINE | null | quarantined_text_only | Preserve attribution formula without inferring intermediaries. |
| 15078 | الطرائف في معرفة مذهب الطوائف | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 15084 | الغيبة | STAGE_ONLY | null | staged_reports_review_only | 10890 redirects to 15084. Distinguish cited opponents, documents and author arguments. Do not queue the alias. |
| 15101 | المحاسن | STAGE_ONLY | null | staged_reports_review_only | Surviving sub-books only. Resolve أبي by speaker. Barqī appearing in a chain does not establish borrowing. |
| 15102 | المحتضر | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 15107 | المزار | STAGE_ONLY | null | staged_reports_review_only | Separate instructions from reports. Compare Ibn Qūlawayh. |
| 15126 | النوادر | STAGE_ONLY | null | staged_reports_review_only | Attribution and relation to Ḥusayn b. Saʿīd require review. No invented compiler prefix. |
| 15136 | بصائر الدرجات | STAGE_ONLY | null | staged_reports_review_only | Prefer identified corrections over bare 86650. AB lists Ḥasan, eShia Muḥsin. Track ghulūw allegations independently from themes. Exclude Ibn al-Walīd’s route here per Fihrist. Distinguish Saʿd’s work. Route exclusion is not a judgement of forgery. |
| 15139 | تحف العقول | QUARANTINE | null | quarantined_text_only | Omitted chains. Do not backfill from a parallel. |
| 15151 | ثواب الأعمال وعقاب الأعمال | STAGE_ONLY | null | staged_reports_review_only | Reset headings at second work. Detect shortened repeats. |
| 15165 | دلائل الإمامة | STAGE_ONLY | null | staged_reports_review_only | Require stratum review. Neither Sunni historian nor automatically author of Mustarshid. |
| 15191 | سعد السعود للنفوس - ط دار الذخائر | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 15197 | صفات الشيعة | STAGE_ONLY | null | staged_reports_review_only | Bare title page. Require imprint before release. Do not join to Faḍāʾil by adjacency. |
| 15213 | فضائل الشيعة | STAGE_ONLY | null | staged_reports_review_only | Disambiguate later homonyms. Align with Ṣifāt. |
| 15220 | الغيبة | STAGE_ONLY | null | staged_reports_review_only | 86543 redirects to 15220. A route through Kulaynī need not quote al-Kāfī. Check wording. Do not queue the alias. |
| 15224 | كتاب سليم بن قيس | QUARANTINE | null | quarantined_text_only | Separate 70632, recension families, Abān paths and later quotations. Printed attribution cannot date each layer. |
| 15226 | كشف المحجة لثمرة المهجة | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 15235 | مائة منقبة | STAGE_ONLY | "uncorrected" | staged_reports_review_only | Do not identify with Faḍl b. Shādhān. Record source milieu. |
| 15249 | مستطرفات السرائر | REFERENCE | null | attributed_excerpt | Starts at 547. Check against 10023 vol. 3. Book attribution is not an oral link. |
| 15253 | مشكاة الأنوار في غرر الأخبار - ط دار الحديث | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 15254 | مصادقة الإخوان | STAGE_ONLY | "uncorrected" | staged_reports_review_only | Cluster with Muʾmin and Kāfī. Preserve anonymous transmitters. |
| 15255 | مصباح الشريعة | QUARANTINE | null | quarantined_text_only | Heading formula is not an isnād. |
| 15257 | معاني الأخبار | STAGE_ONLY | "uncorrected" | staged_reports_review_only | Opening byline is introductory. Keep lemma, report and explanation distinct. |
| 15269 | نزهة الناظر و تنبيه الخاطر | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 15339 | الخصال | STAGE_ONLY | null | staged_reports_review_only | One list can contain many propositions. Preserve a single parent path. |
| 16007 | الجواهر السنية | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 16013 | المسترشد | STAGE_ONLY | null | staged_reports_review_only | Opponents’ material remains attributed to its source. Separate chains from argument. |
| 16028 | حلية الأبرار في أحوال محمد و آله الأطهار | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 16045 | شرح الأخبار | QUARANTINE | "uncorrected" | quarantined_text_only | Retain quote boundaries and source labels. |
| 16054 | كفاية الأثر | STAGE_ONLY | null | staged_reports_review_only | Use AB for edition control. Chapter head is not the first transmitter. |
| 16063 | مقتضب الأثر | STAGE_ONLY | null | staged_reports_review_only | Check literary witnesses and poetry separately. Do not merge title with Kifāya. |
| 16066 | مناقب آل أبي طالب | QUARANTINE | null | quarantined_text_only | Separate poetry, source lists and anonymous aggregation. |
| 22013 | تاريخ بغداد | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 27013 | المؤمن | STAGE_ONLY | "checked_against_print" | staged_reports_review_only | Test attribution separately. Preserve truncated initial links as gaps. |
| 27025 | قصص الأنبياء | STAGE_ONLY | "uncorrected" | staged_reports_review_only | Gate source attributions, including Ṣadūq extracts. Keep narrative transitions separate. |
| 27033 | أعلام الدين في صفات المؤمنين | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 27035 | الإرشاد | STAGE_ONLY | null | staged_reports_review_only | Extract only explicit reports. Prose chronology is not a chain. |
| 27036 | التمحيص | STAGE_ONLY | "checked_against_print" | staged_reports_review_only | Store rival attribution separately. Gate abbreviated reports. |
| 27040 | فضائل الأشهر الثلاثة | STAGE_ONLY | "uncorrected" | staged_reports_review_only | Separate three month sections. Cross-check Thawāb and Amālī. |
| 27041 | قرب الإسناد | STAGE_ONLY | "uncorrected" | staged_reports_review_only | Carry block headers only within explicit scope. Compare 27047, especially ʿAbd Allāh b. al-Ḥasan. |
| 27045 | كمال الدين وتمام النعمة | STAGE_ONLY | null | staged_reports_review_only | Prologue, disputation, report and embedded letter are separate. Match chapter recurrences. |
| 27046 | مختصر البصائر | QUARANTINE | "uncorrected" | quarantined_text_only | Prefer signed edition over 15241. Distinguish added sections. Never merge with Ṣaffār. |
| 27047 | مسائل علي بن جعفر ومستدركاتها | STAGE_ONLY | "uncorrected" | staged_reports_review_only | Partition original, parallel recension and modern mustadrak. No new witnesses from reprints. |
| 27049 | مكارم الاخلاق | HARD_SKIP | "uncorrected" | reference_text | Skip bulk under present research priorities. |
| 27083 | الإيقاظ من الهجعة بالبرهان على الرجعة | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 27170 | تفسير فرات الكوفي | STAGE_ONLY | null | staged_reports_review_only | 12021 redirects to 27170. معنعنا can conceal names. Keep that path incomplete. One destination. |
| 27186 | إعلام الورى بأعلام الهدى ط- الحديثة | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 27197 | بشارة المصطفى | STAGE_ONLY | "checked_against_print" | staged_reports_review_only | Sixth-century extension. Detect re-used Amālī. |
| 27444 | الرجال، الضعفاء | REFERENCE | null | attributed_excerpt | Reconstruction. Store each carrier and parallel wording. Exclude as direct testimony by default. Distinguish father and son. See attribution objection above. |
| 27725 | الأمالي | STAGE_ONLY | null | staged_reports_review_only | Identify the speaking shaykh, including son transmitting father. Do not add an alias as a new collection. Check preliminary unit separately. |
| 27788 | المزار الكبير | STAGE_ONLY | "uncorrected" | staged_reports_review_only | Keep preface scope local. No collective authentication. |
| 40173 | الإصابة في تمييز الصحابة | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 40200 | الثقات | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 40205 | الجرح والتعديل | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 40341 | تهذيب التهذيب | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 40424 | لسان الميزان | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 70349 | الإمامة والتبصرة من الحيرة | STAGE_ONLY | "uncorrected" | staged_reports_review_only | Check attribution and lacunae. Do not confuse father, son or editor’s introduction. |
| 71401 | غرر الحكم و درر الكلم | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 71404 | توحيد المفضل | QUARANTINE | "uncorrected" | quarantined_text_only | Matching a bibliographical description does not prove extant identity. |
| 71405 | إثبات الهداة بالنصوص و المعجزات | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 71423 | الإقبال بالأعمال الحسنة - ط الحديثة | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 71525 | الجعفريات، الأشعثيات | QUARANTINE | null | quarantined_text_only | Recension and transmission require review. Bound with Qurb in this print. |
| 71542 | دعائم الإسلام | QUARANTINE | null | quarantined_text_only | Selective parallels only. No supplied Twelver provenance. |
| 71546 | صحيفة الرضا | QUARANTINE | null | quarantined_text_only | AB is a different edition. A shared prefatory route is not repeated independent evidence. |
| 71551 | فلاح السائل و نجاح المسائل | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 71561 | مهج الدعوات و منهج العبادات | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 71576 | عدة الداعي و نجاح الساعي | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 71659 | جامع الأخبار | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 71660 | الوافي | HARD_SKIP | null | reference_text | Skip whole body including synthetic chains. Commentary outside scope. |
| 71664 | البرهان في تفسير القرآن | HARD_SKIP | null | reference_text | No mass import. Register orphan claims for separate source recovery. |
| 71860 | بحار الأنوار - ط دارالاحیاء التراث | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 86022 | الأصول الستة عشر | STAGE_ONLY | null | staged_reports_review_only | Split by incipit, explicit and route, not sixteen assumed autographs. Host omits 64 index pages. Record editorial readings borrowed from Biḥār. See apparatus p. 109. |
| 86423 | إثبات الوصية | QUARANTINE | null | quarantined_text_only | Disputed authorship. No transfer from other Masʿūdī works. |
| 86532 | الصحيفة السجادية - ط الهادی | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 86593 | الملاحم و الفتن في ظهور الغائب المنتظر | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 86666 | تأويل الآيات الظاهرة | REFERENCE | null | attributed_excerpt | Prefer signed single-volume edition. 12004 is Madrasa Imām Mahdī in two. Record lost-source claims, no direct early nodes. |
| 86698 | تفسير الحبري | STAGE_ONLY | null | staged_reports_review_only | Do not assume Twelver provenance. Split editor’s additional reports from the text. |
| 86805 | عوالم العلوم و المعارف | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 86827 | كامل الزيارات | STAGE_ONLY | null | staged_reports_review_only | Named editor over 27044. Unit 0 includes preliminaries. Test no endorsement, direct teachers, all transmitters as separate policies. |
| 86840 | كشف الغمة في معرفة الأئمة | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED | NOT_RETRIEVED |
| 86907 | منتخب الأنوار | QUARANTINE | null | quarantined_text_only | Do not substitute excerptor for source author. |
| ab:4860 | النوادر | STAGE_ONLY | null | staged_reports_review_only | Sixth century. Test dependence on Jaʿfariyyāt. Distinguish Quṭb and Ashʿarī. |
| sayyari:qiraat | كتاب القراءات (التنزيل والتحريف) | STAGE_ONLY | "ocr_uncorrected" | reference_text | External scholarly record (authorised Arabic text ingested under sayyari:qiraat from Kohlberg & Amir-Moezzi / standalone Arabic edition; non-Arabic apparatus separated into volume 0 editorial_supplement). Treat alternate titles (Kitab al-Tanzil wa-l-Tahrif) as aliases pending collation. Author rijal criticism (al-Sayyari weakened in Najashi/Tusi) is kept strictly separate from reading type. |

### Retrieval cues

These are query strings, not quotations. The same strings are recorded in the topic JSON. Beyond these searches the raw matn pattern scan allowed writing and spacing variants. Its search definitions, all row IDs and the separate ordered-name screen are retained in the scratch record. No single phrase test proves either presence or absence of the semantic proposition.

**A**

Text cues · اثنا عشر اماما · اثني عشر اماما · اثنا عشر اميرا · اثنا عشر خليفة · اثنا عشر مهديا · اثنا عشر محدثا · اثنا عشر نقيبا · اثني عشر نقيبا · اثنا عشر وصيا · اثنا عشر من اهل بيتي · اثنا عشر من قريش · الاثنا عشر الائمة · احد عشر من ولده · احد عشر من صلبي · احد عشر مهديا · احد عشر نقيبا · تسعة ائمة بعد الحسين · تسعة من ولد الحسين · تسعة من صلب الحسين · سبعة اوصياء · اثنا عشر · اثني عشر · اثنى عشر · الاثني عشر · الاثنا عشر · اثنا عشر رجلا · بعدي اثنا · تسعة من ولده · تسعة من صلبك · تسعة من ولدك · تسعة من صلبه · وعلي واحد عشر · احد عشر اماما · احد عشر وصيا · اثنا عشر من ولده · بعد القائم اثنا

Chapter cues · باب ما جاء في الاثني عشر · النص على الاثني عشر · الائمة الاثنا عشر · الاثني عشر · الاثنا عشر · اثنا عشر · تسعة من ولد الحسين · الاثنى عشر · عدد الائمة · عدد الأوصياء

**B**

Text cues · لوح فاطمة · اللوح الذي · اسماء الاوصياء · اسم ابي واسم بعلي · الخضر · من ولد الحسن لا يكنى · لا يكنى ولا يسمى · الحسن بن علي والخلف · علي بن محمد والحسن بن علي · ابنه م ح م د · اكمل ذلك بابنه · ثلاثة اسماؤهم علي · اربعة اسماؤهم علي · اربعة محمدون · سمى الائمة · اولهم علي بن ابي طالب واخرهم · باسماء الائمة · اسماء الائمة · اسماء الائمة الاثني · الائمة باسمائهم · سماهم لي · فسماهم · يسميهم · ثم علي بن موسى · ثم محمد بن علي · ثم الحسن بن علي · الحسن بن علي ثم · علي بن محمد ثم · ومحمد بن علي وعلي بن محمد · موسى بن جعفر وعلي بن موسى · وعلي بن موسى ومحمد بن علي · محمد بن الحسن بن علي · سميي وكنيي · اسمه اسمي وكنيته · حجة بن الحسن · الحجة بن الحسن · م ح م د · في يد فاطمة · لوح اخضر · الخلف من بعدي · وابنه القائم · بعده الحسن · والحسن العسكري · سيد العابدين · والتقي والنقي

Chapter cues · الاثني عشر · الاثنى عشر · الاثنا عشر · اسماء الائمة · تسمية الائمة · اسماء الاوصياء · حديث اللوح · ذكر اللوح · النصوص على الائمة · الائمة بأسمائهم

**C**

Text cues · ولد لابي محمد · اراني ابو محمد ابنه · ولد لنا مولود · مولد القائم · مولد صاحب الزمان · رايت صاحب الزمان · رايت القائم · الخلف الصالح · صاحب هذا الامر لا يسميه · لا يسميه باسمه · مضى ولم يخلف · لم يخلف ولدا · لا ولد له · مات ولم يخلف · لا خلف له · قبل الحيرة · الغيبة التامة · الغيبة الطويلة · له غيبتان · قلت للعمري · عثمان بن سعيد العمري · محمد بن عثمان العمري · ابو عمرو العمري · سمي رسول الله · ابن ابي محمد · ولادة القائم · ولد القائم · ولد صاحب الزمان · مولد الصاحب · مولد الحجة · ولد له ولد · رأيت الخلف · رايت ابنه · صاحب الدار · صاحب الناحية · رايت الحجة · رايت صاحب هذا الامر · من رآه · العسكري ابنه · له عقب · له ولد · لا يحل لكم ذكره · يحرم عليهم تسميته · لا يحل لهم تسميته · لا يحل لكم تسميته · لا تسموه · العمري وابنه · عق عنه · له ابن · له خلف · الحسن العسكري · ابنه الحجة · حكيمة بنت · نرجس · الغيبة الصغرى · سفراء · جعفر الكذاب · ابو الاديان · سنة ستين ومائتين · توقيع بخطه · خرج التوقيع · محمد بن الحسن بن علي

Chapter cues · تسمية من راه · النهي عن الاسم · في الغيبة · مولد الصاحب · صاحب الدار · ولادة القائم · ولادة صاحب · مولد القائم · ميلاد القائم · ميلاد صاحب · من شاهد · من رآه · السفراء · الوكلاء · غيبة القائم · النهي عن تسميته · مولد الحجة · مولد ابي محمد · من رأى القائم · النص على القائم

**N**

Text cues · الاشارة والنص · الاشارة و النص · والنص على · نص على ابنه · من كنت مولاه · انت مني بمنزلة هارون · وصية امير المؤمنين الى الحسن · اوصى الى الحسن · اوصى الى الحسين · الوصية الى علي بن الحسين · كتابا ملفوفا · صندوقا · اوصى الى ابي جعفر · اوصى الى جعفر · عليك بجعفر · عليكم بجعفر · جعفر امامكم · صاحبكم من بعدي · هذا صاحبكم · هذا امامكم · هذا هو القائم · الامام بعدي · الخلف من بعدي · الوصي من بعدي · القائم من بعدي · الحجة من بعدي · وصيي من بعدي · الامر من بعدي · الى من بعدك · من لنا بعدك · يفزع بعدك · فالى من · فإلى من · فلمن الامر · الاكبر من ولدي · ابني علي · ابني موسى · ابني محمد · ابني الحسن · عمرو الاهوازي · الحسن ابني · صاحب الدار · احدث لله شكرا · علي بن موسى الرضا امام · خذوا عنه · ما حالكم من بعدي

Chapter cues · الاشارة و النص · الاشارة والنص · الاشارة الى · الاشارة إلى · النص على · النص علي · ما نص الله · امامة ابي · امامة الحسن · امامة الحسين · امامة علي · امامة موسى · امامة الرضا · امامة محمد · ثبوت الامامة · امامة امير · باب الوصية الى · النصوص على

**D**

Text cues · سبعة اوصياء · سبعة ائمة · سابعهم القائم · السابع هو القائم · السابع القائم · سبع حجج · احد عشر مهديا · اثني عشر مهديا · اثنا عشر مهديا · بعد القائم · من بعد القائم · ثلاثة عشر اماما · ثلاثة عشر رجلا · اثنا عشر من ولده · اثنا عشر من ولد · اثنا عشر من ذريتي · اثنا عشر من صلبي · اثنا عشر من ولد علي · احد عشر من ولده · اثنا عشر من ولد فاطمة · الحيرة · حيران · حائرين · الى اين نتوجه · الى اين نذهب · نبكي · الحيرة بعد · لم ندر · زرارة ابنه · بعث زرارة · عبيد بن زرارة الى المدينة · زرارة وهو · الامام بعد · بدا لله · بدا له في · في اسماعيل · اسماعيل بن جعفر · مات اسماعيل · ابنه اسماعيل · القائم اسماعيل · عبد الله الافطح · الفطحية · الافطح · عبد الله بن جعفر بن محمد · الواقفة · الواقفية · الواقفي · لم يمت موسى · موسى بن جعفر لم يمت · وقف على موسى · موت موسى بن جعفر · وفاة موسى بن جعفر · موسى هو القائم · موسى القائم · مضى ولم يخلف · لم يخلف ولدا · لا ولد له · مات ولم يخلف · لا خلف له · لا عقب له · جعفر الكذاب · ميراثه · قسم ميراثه · ابن الرضا · مات محمد بن علي · مضى ابو جعفر · احدث لله شكرا · ستة اشهر او · لا يسميه باسمه · تسميته · ست سنين · سنة ستين ومائتين · اختلفت الشيعة

Chapter cues · الواقفة · الفطحية · اسماعيل بن جعفر · البداء · الحيرة · الغيبة · النهي عن الاسم · الشك في · مات ولم يعرف · دعوى الامامة · من ادعى الامامة · ما يفصل به · خروج القائم · ميراث ابي محمد · وفاة ابي محمد

### Schedule VII. Late-compendium orphan register

Every unresolved group head is listed under its head book and the parser’s source labels. Read S as staged_reports.id and @ as volume:starting page. The same group’s additional rows follow +. A dagger marks a source inferred from an earlier entry, and ? marks a group too short for reliable matching. Source labels may be book IDs, sigla or noisy fragments. NOT_RETRIEVED denotes an empty source list. The machine register is preserved even where the analysis above identifies a likely missed parallel. A large residual reflects broad cues and imperfect splitting as well as potential new texts. It is not a count of otherwise lost hadiths.

### A · 664 candidate groups

| Head book | Source labels exactly as parsed | Heads and other member IDs |
| --- | --- | --- |
| 10565 | 11005 | S257462@21:194 |
| 10565 | 11015 | S249008@16:576 · S237809@10:461 |
| 10565 | 11015, 71561, 14032 | S232858@7:281 |
| 10565 | 11015, الشيخ أبو الفتوح الرازي في تفسيره | S245618@15:135 |
| 10565 | 11015, درر اللئالي | S228159@4:634 |
| 10565 | 11015, لب اللباب | S245630@15:140 |
| 10565 | 15136, 10083, 11015, 11005, 11025 | S221213@1:1 |
| 10565 | NOT_RETRIEVED | S233187@8:1 · S234950@9:1 · S233012@7:352 |
| 11015 | 10112 | S191945@18:378+S264873 |
| 11015 | 11013† | S180698@10:178 |
| 11015 | 11015, ab:2820, 27788 | S172772@3:407+S227881 |
| 11015 | 11015, التحصين | S181939@11:285+S244187 |
| 11015 | 11015, الدروع الواقية | S172445@3:273+S249497 |
| 11015 | 11015, الرسالة العددية | S177445@7:405+S235242 |
| 11015 | 16063 | S183011@12:286 |
| 11015 | 71423 | S175742@6:284+S233061 |
| 11015 | مسكن الفؤاد† | S171342@2:462+S225938 |
| 11025 | 10083, 11002† | S144040@8:456 |
| 11025 | 10107† | S157891@20:63 |
| 11025 | 15339 | S153018@15:136 |
| 11025 | 16054† | S168817@30:211 · S167811@28:348 |
| 11025 | NOT_RETRIEVED | S168751@30:12 |
| 11025 | المصباح† | S143060@8:103 |
| 11025 | المقنعة | S153052@15:153+S242058 |
| 11025 | الملهوف على قتلى الطفوف† | S136581@3:282+S225966 |
| 12024 | 12023 | S193743@1:384 · S196918@2:405 · S196320@2:242 · S197554@3:4 |
| 12024 | 12023† | S205370@5:705 |
| 12024 | 27045 | S201387@4:374 · S201194@4:326 |
| 13244 | 10412† | S338772@20:616 |
| 13244 | 12008 | S337820@20:29 · S340868@23:32 |
| 13244 | 15102†? | S334830@11:843 |
| 13244 | 15220 | S337833@20:32 |
| 13244 | 16054 | S340871@23:33 · S337823@20:30 · S340878@23:34 |
| 13244 | 27035, أولاده الأئمة المعصومين, الذين هم خير أولاد, حجج الله القاطعة في البلاد أما بعد | S336365@18:4 |
| 13244 | 27045 | S340892@23:37 · S340869@23:32 · S340883@23:35 |
| 13244 | 71659? | S340866@23:32 · S337818@20:29 |
| 13244 | 71860 | S334617@11:599 |
| 13244 | 86666 | S337855@20:36+S340903 |
| 13244 | NOT_RETRIEVED | S336896@19:5 |
| 13244 | ab:2975 | S342219@23:594 |
| 13244 | آمنوا بليلة القدر† | S337029@19:36 |
| 13244 | إبراهيم | S337037@19:37 |
| 13244 | ابن عمران | S337968@20:49+S341016 |
| 13244 | الأعراف | S337034@19:36 · S337033@19:36 |
| 13244 | البرهان في تفسير القرآن | S337839@20:33 · S340887@23:36 |
| 13244 | التوبة | S337036@19:37 |
| 13244 | الفضائل لابن شاذان, فضائل ابن شاذان | S337848@20:34+S340896 |
| 13244 | اللؤلؤة المثنية في الآثار المعنعنة المروية | S334983@11:895 |
| 13244 | المصطفين على علم على العباد و بعد | S340798@23:5 |
| 13244 | النص من الأنبياء المتقدمين و الكتب المتقدمة, ووو و إتماما للفائدة, سنورد هنا مقاطعا منها | S336939@19:26 |
| 13244 | تاريخ بغداد | S340826@23:25 |
| 13244 | حججه على خلقه, عيبة علمه كيف و هم شجرة الرسالة, سنورد هنا إشارة إلى بعضها, ليتذكرها القارئ, يتمكن من مراجعتها في مظانها? | S341180@23:146 |
| 13244 | در بحر المناقب | S333864@11:125+S335233 |
| 13244 | رأيت النبي اثني عشر اسما مكتوبا بالنور, فهم | S336942@19:26 |
| 13244 | رأيت النبي اثني عشر اسما مكتوبا بالنور, فهم† | S336943@19:26 |
| 13244 | سيرة الأئمة الاثنى عشر | S333632@11:51 |
| 13244 | علي المرتضى بعلها | S333565@11:15 |
| 13244 | عيون التواريخ لمحمد شاكر الشافعي | S339977@21:454 |
| 13244 | فقال ابن عباس† | S337962@20:49+S341010 · S337961@20:49+S341009 |
| 13244 | فقال علي | S336967@19:29 |
| 13244 | فقال علي† | S336978@19:30 |
| 13244 | فكان في صحيفته مكتوب† | S336963@19:29 |
| 13244 | مرآة الجنان | S340407@22:183 |
| 13244 | مرآة الجنان لليافعي | S339440@21:25 |
| 13244 | مقاتل الطالبيين | S337586@19:363 |
| 13244 | منا اثنا عشر محدثا? | S337012@19:34 |
| 13244 | منا اثنا عشر محدثا† | S337016@19:34 · S337013@19:34 · S337018@19:34 |
| 13244 | نزهة الجليس | S337254@19:183 · S338067@20:86 |
| 13244 | وفيات الأعيان | S338064@20:85 |
| 13244 | يأتي 1142 ح 1 إلى قوله† | S338954@20:697 |
| 16007 | NOT_RETRIEVED | S207871@1:310 · S207865@1:303 · S207817@1:267 · S207309@1:3 |
| 16028 | 27725, 86840 | S293753@3:363+S293755,bihar-19827,bihar-19820 |
| 16028 | NOT_RETRIEVED | S294687@5:371 · S292533@1:1 · S292643@1:200 · S294412@5:77 |
| 16028 | العمدة | S294716@5:427+S215852,S215838,S215839 |
| 27083 | NOT_RETRIEVED | S296402@1:408 · S295739@1:8 · S295742@1:30 · S296177@1:293 · S295776@1:72 · S296353@1:375 · S296401@1:403 |
| 71405 | 10107 | S310589@2:33 |
| 71405 | 10419† | S313427@3:281 |
| 71405 | 11005 | S310536@2:17+bihar-10948 |
| 71405 | 11005† | S315712@4:388 · S315805@4:417 · S315931@5:9 · S315914@5:5 |
| 71405 | 11021 | S308735@1:32 |
| 71405 | 12008† | S309304@1:236+S311372 · S309303@1:236 · S316070@5:51 · S311266@2:222 |
| 71405 | 12023, تفسير قوله تعالى | S309264@1:218+S311115,S337829 |
| 71405 | 14032† | S309401@1:280 |
| 71405 | 15084 | S310582@2:31 |
| 71405 | 15136, 15084 | S310576@2:29 |
| 71405 | 15136, 16066, 86840 | S310532@2:17+bihar-11069,bihar-19859,bihar-19856 |
| 71405 | 15136, المزار | S310511@2:8 |
| 71405 | 16054 | S311069@2:178+bihar-16264,S215773,S337003,S340993,S337945 |
| 71405 | 16063 | S311750@2:336 |
| 71405 | 16066 | S315241@4:230+bihar-20464,S339012 · S311399@2:253+bihar-10086 |
| 71405 | 16066† | S311427@2:258 · S311434@2:260 · S311436@2:262 · S311435@2:260 · S311440@2:262 · S311425@2:257 · S311441@2:262 · S311437@2:262 · S311438@2:262 · S311444@2:263 · S311446@2:264 · S311439@2:262 |
| 71405 | 27186 | S317106@5:258 |
| 71405 | 86840 | S311328@2:237+bihar-2443 |
| 71405 | 86840† | S311483@2:272 |
| 71405 | NOT_RETRIEVED | S310499@2:3 · S311286@2:226 · S315479@4:304 · S313214@3:243 · S310856@2:120 · S313429@3:281 · S311096@2:187 · S311346@2:241 · S311598@2:300 · S310773@2:96 · S313473@3:288 · S311165@2:200 · S317092@5:255 · S311354@2:244 · S311560@2:291 · S311692@2:318+S311618 · S309231@1:210 · S316886@5:219 · S311573@2:293 · S311532@2:283 · S311467@2:269 · S310741@2:87 · S310861@2:121 · S311523@2:282 · S310819@2:111 · S311536@2:284 · S311352@2:243 · S311353@2:243 · S315163@4:204 · S311579@2:295 · S310592@2:34 · S311182@2:204 · S311389@2:252 · S311151@2:197 · S309158@1:171+S313417 · S311591@2:298 · S311459@2:265 · S311181@2:204 · S310594@2:35 · S311550@2:289 · S314432@3:549 · S311596@2:299 · S310818@2:110 · S310815@2:110 · S310546@2:19 · S311635@2:306 · S311612@2:303 · S316291@5:105 · S310667@2:62 · S311450@2:264 · S311568@2:293 · S311294@2:229 · S310994@2:157 · S310570@2:23 · S310855@2:120+bihar-13126,bihar-12468 · S311631@2:305 · S311036@2:167 · S311398@2:253 · S311381@2:251 · S311708@2:320 · S311533@2:284 · S310943@2:145 · S311699@2:319 · S311330@2:237 · S311282@2:225 · S311665@2:314 · S310540@2:18 · S311382@2:251 · S311700@2:319 · S310545@2:18 · S310752@2:91 · S311378@2:250 · S311668@2:314 · S311610@2:302 · S311627@2:304 · S311385@2:251 · S311460@2:268 · S311617@2:303 · S311691@2:318 · S311669@2:315 · S311564@2:292 · S311455@2:265 · S311057@2:174 · S311609@2:302 · S317389@5:360 · S311386@2:251 · S311686@2:317 · S311526@2:283 · S311578@2:295 · S311688@2:317 · S311613@2:303 · S311614@2:303 · S310811@2:109 · S310860@2:121 · S311908@2:344 · S311464@2:268 |
| 71405 | NOT_RETRIEVED? | S310719@2:79 · S311615@2:303 |
| 71405 | الخوارج† | S314172@3:488 |
| 71405 | العمدة, كتاب العمدة | S311482@2:272+bihar-16247,S215677 |
| 71405 | المزار كما مر | S311281@2:225+S311267 |
| 71405 | الناسوت, 12023 | S310542@2:18+bihar-4075,S196225 |
| 71405 | تفسير قوله تعالى† | S309283@1:228 · S311146@2:196 · S311119@2:191 · S309697@1:371 |
| 71405 | حلية الأولياء† | S313381@3:272 |
| 71405 | ذكر 7 حديثا طويلا حاصله† | S309949@1:424 |
| 71405 | سئل 6 | S311711@2:321 |
| 71405 | سئل 6† | S311719@2:323 · S311713@2:321 |
| 71405 | صحيحه من ستة طرق, تفسير القرآن | S311521@2:281 |
| 71405 | فنقول† | S310527@2:16 |
| 71405 | مناهج الفاضلين ص 239 مخطوط | S311727@2:331 |
| 71405 | نقل† | S314378@3:538 |
| 71405 | يقول محمد الحر مؤلف هذا الكتاب† | S317308@5:338 |
| 71405 | ينابيع المودة ص 85 ط اسلامبول† | S311731@2:332 |
| 71664 | 12015† | S318594@1:405 |
| 71664 | 12023 | S322932@2:807+S196299 · S319447@1:605 · S327958@4:564 |
| 71664 | 15254 | S328229@4:664 |
| 71664 | 15254† | S328230@4:672 |
| 71664 | 86666 | S329520@5:179+bihar-10922 |
| 71664 | ابن بابويه | S331608@5:777 |
| 71664 | الحسين بن حمدان الخصيبي | S329635@5:215 |
| 71664 | الخصائص† | S322854@2:779 |
| 71664 | السيد الرضي في كتاب المناقب | S320929@2:226 |
| 71664 | الشيباني | S322935@2:808 |
| 71664 | قية, الدروع الواقية | S324392@3:371+bihar-3954,bihar-18582,S334266 |
| 71860 | 10083 | bihar-22885@52:374 · bihar-19818@46:223 |
| 71860 | 10107 | bihar-38309@81:49 |
| 71860 | 10107† | bihar-5548@13:75 · bihar-5549@13:95 · bihar-36479@77:66 |
| 71860 | 10107, 14032 | bihar-40219@87:362 |
| 71860 | 10112 | bihar-42994@93:385+S232681 |
| 71860 | 10412 | bihar-13049@28:189 · bihar-12445@27:48 · bihar-19738@46:179 |
| 71860 | 10412† | bihar-4477@11:8 |
| 71860 | 10414, 15126 | bihar-49183@101:397 |
| 71860 | 10419 | bihar-10873@24:255 |
| 71860 | 10419† | bihar-14297@32:508 · bihar-14972@34:286 · bihar-14311@32:535 |
| 71860 | 11001 | bihar-24863@58:253 · bihar-19996@46:340 · bihar-20000@46:343 · bihar-19863@46:241 |
| 71860 | 11001? | bihar-19824@46:226 |
| 71860 | 11001† | bihar-16251@36:371 |
| 71860 | 11005 | bihar-19990@46:335 · bihar-11090@24:402 · bihar-19808@46:220 · bihar-19946@46:299 · bihar-19945@46:299 · bihar-19949@46:300 · bihar-19780@46:207 · bihar-11024@24:350 · bihar-19940@46:298 · bihar-19942@46:298 · bihar-19799@46:217 · bihar-19807@46:220 · bihar-19777@46:205 · bihar-19947@46:299 · bihar-19938@46:297 · bihar-19941@46:298 |
| 71860 | 11005† | bihar-13038@28:124 · bihar-11055@24:369 · bihar-5209@12:118 · bihar-11091@24:403 · bihar-10983@24:316 · bihar-11035@24:358 · bihar-6359@14:283 |
| 71860 | 11015 | bihar-16479@37:197+S216207,S215978 |
| 71860 | 11015, البلد الأمين, البلد الامين | bihar-39231@83:281+S175058,S246632 |
| 71860 | 11015, بعض الكتب | bihar-24060@56:107+S178171,S248523 |
| 71860 | 12008 | bihar-5641@13:185 · bihar-11071@24:388 |
| 71860 | 12008† | bihar-5643@13:198 |
| 71860 | 12013 | bihar-4061@8:363 · bihar-10973@24:308 · bihar-19983@46:332 · bihar-19754@46:191 · bihar-10903@24:268 |
| 71860 | 12013† | bihar-49281@102:21 · bihar-49287@102:67 · bihar-10974@24:308 |
| 71860 | 12015 | bihar-5694@13:244 · bihar-13780@31:635 · bihar-9720@23:185 · bihar-10967@24:305 · bihar-10929@24:278 · bihar-11085@24:400 · bihar-11022@24:350 |
| 71860 | 12015† | bihar-13121@28:310 · bihar-6098@14:66 · bihar-12952@27:352 |
| 71860 | 12538 | bihar-23757@56:4 |
| 71860 | 14032 | bihar-19728@46:175 · bihar-19732@46:177 |
| 71860 | 14032, 15339 | bihar-16281@36:393 |
| 71860 | 15052 | bihar-19907@46:274 · bihar-19748@46:184 · bihar-19884@46:254 · bihar-19749@46:185 · bihar-19902@46:270 |
| 71860 | 15052? | bihar-19900@46:269 · bihar-19865@46:242 |
| 71860 | 15052† | bihar-23352@54:336 · bihar-19871@46:247 |
| 71860 | 15056† | bihar-4971@11:345 |
| 71860 | 15078 | bihar-16466@37:181+S216265 · bihar-17562@40:72 |
| 71860 | 15078† | bihar-13334@29:649 |
| 71860 | 15084 | bihar-22119@51:179+bihar-18257,bihar-22118 · bihar-23106@53:147 |
| 71860 | 15084† | bihar-19747@46:183 |
| 71860 | 15101 | bihar-27882@63:536 · bihar-19934@46:294 |
| 71860 | 15101† | bihar-10897@24:266 |
| 71860 | 15136 | bihar-19842@46:234 · bihar-19854@46:237 · bihar-19789@46:213 · bihar-19849@46:236 · bihar-19843@46:235 · bihar-19857@46:238 |
| 71860 | 15139 | bihar-4418@10:360 |
| 71860 | 15220 | bihar-16285@36:395 · bihar-22075@51:147 · bihar-16306@36:410 |
| 71860 | 15249 | bihar-19755@46:191 · bihar-27881@63:536 |
| 71860 | 15257? | bihar-19810@46:221 |
| 71860 | 15339 | bihar-13065@28:208 · bihar-16030@36:233+S215523 · bihar-16058@36:241 · bihar-16277@36:392 |
| 71860 | 16054 | bihar-18917@43:363 · bihar-22418@52:143 · bihar-16136@36:292 · bihar-16119@36:282 |
| 71860 | 16054? | bihar-22104@51:159 |
| 71860 | 16054† | bihar-22102@51:158 |
| 71860 | 16066 | bihar-17029@39:44 · bihar-14623@33:388 · bihar-18829@43:277 · bihar-17726@40:234 · bihar-19895@46:262 · bihar-16102@36:266 · bihar-8080@19:25 · bihar-17089@39:132 · bihar-19891@46:257 · bihar-16700@38:46 · bihar-19995@46:339 · bihar-18837@43:295+S335689 · bihar-19924@46:289 · bihar-16108@36:271 · bihar-10913@24:271 · bihar-19796@46:215 · bihar-20003@46:345 · bihar-19841@46:234 · bihar-19922@46:288 · bihar-19873@46:247 · bihar-19920@46:288 · bihar-19844@46:235 |
| 71860 | 16066? | bihar-19850@46:236 · bihar-19972@46:327 · bihar-19906@46:274 · bihar-19848@46:236 · bihar-19861@46:240 · bihar-19768@46:198 |
| 71860 | 16066† | bihar-6941@16:136 · bihar-19968@46:319 |
| 71860 | 16066, 11012 | bihar-19797@46:216+bihar-19798 |
| 71860 | 16066, المناقب, 11015 | bihar-20874@48:141+S177419,S222286,S235213,S339741 |
| 71860 | 27025† | bihar-5619@13:166 · bihar-19966@46:317 |
| 71860 | 27033 | bihar-35732@75:378 |
| 71860 | 27035† | bihar-19751@46:186 |
| 71860 | 27035, 16066 | bihar-19935@46:294+bihar-19814 |
| 71860 | 27041 | bihar-39881@86:82 |
| 71860 | 27045 | bihar-5005@11:369 · bihar-16289@36:398 · bihar-22116@51:161 · bihar-22108@51:160 · bihar-22092@51:155 · bihar-22106@51:159 · bihar-22089@51:152 · bihar-6325@14:250 · bihar-22083@51:151 |
| 71860 | 27045† | bihar-22289@52:70 · bihar-11155@25:24 |
| 71860 | 27045, 14032 | bihar-15997@36:193 · bihar-16000@36:201 |
| 71860 | 27046† | bihar-19913@46:285 |
| 71860 | 27049 | bihar-40423@88:363 |
| 71860 | 27170 | bihar-10944@24:283 |
| 71860 | 27170? | bihar-10965@24:305 |
| 71860 | 27170† | bihar-10917@24:272 |
| 71860 | 27186 | bihar-16144@36:297 · bihar-16145@36:297 · bihar-19897@46:268 · bihar-16149@36:300 · bihar-19832@46:229 |
| 71860 | 27186? | bihar-19834@46:230 |
| 71860 | 27186† | bihar-16153@36:300 · bihar-16146@36:298 |
| 71860 | 27725 | bihar-19772@46:201+S336762 · bihar-19987@46:334 |
| 71860 | 27725† | bihar-12223@26:262 |
| 71860 | 71423† | bihar-43329@95:395 |
| 71860 | 71542 | bihar-39895@86:119+S203698 |
| 71860 | 71542† | bihar-43278@95:191 · bihar-44846@97:50 |
| 71860 | 71542, 86022, كتاب محمد بن المثنى | bihar-37358@78:371+S170788 |
| 71860 | 71546 | bihar-12447@27:50 |
| 71860 | 71659 | bihar-40973@89:350 · bihar-285@1:203 |
| 71860 | 71860 | bihar-41426@90:348+S174745,S246091 |
| 71860 | 86666 | bihar-11004@24:325 · bihar-10994@24:320 · bihar-10961@24:303 · bihar-10924@24:276 · bihar-11060@24:373 · bihar-10976@24:309 · bihar-10986@24:317 · bihar-10999@24:323 · bihar-10885@24:261 · bihar-11061@24:374 · bihar-11059@24:372 · bihar-11079@24:398 · bihar-11048@24:363 · bihar-10920@24:273 · bihar-11042@24:359 · bihar-10989@24:319 · bihar-10963@24:304 · bihar-10875@24:257 · bihar-10937@24:281 · bihar-10935@24:280 · bihar-11050@24:364 · bihar-11040@24:359 · bihar-10988@24:318 · bihar-10906@24:269 · bihar-10921@24:274 · bihar-11045@24:361 · bihar-10902@24:267 · bihar-10934@24:279 · bihar-10996@24:322 · bihar-11029@24:352 · bihar-10985@24:317 · bihar-10939@24:281 · bihar-10962@24:304 · bihar-11088@24:401 · bihar-10993@24:320 · bihar-10883@24:260 · bihar-10887@24:262 · bihar-10890@24:263 · bihar-10886@24:262 · bihar-10909@24:270 · bihar-10990@24:319 · bihar-10936@24:280 · bihar-10888@24:262 · bihar-11014@24:330 · bihar-11044@24:361 · bihar-11013@24:330 · bihar-11005@24:327 · bihar-10998@24:323 · bihar-10907@24:269 · bihar-11038@24:358 · bihar-10925@24:277 · bihar-11057@24:372 · bihar-10919@24:273 · bihar-11039@24:359 · bihar-11056@24:372 · bihar-10977@24:310 · bihar-10932@24:279 · bihar-11027@24:351 · bihar-10926@24:277 · bihar-10997@24:323 · bihar-11003@24:325 · bihar-10878@24:258 · bihar-11041@24:359 · bihar-10938@24:281 · bihar-10908@24:269 · bihar-11043@24:360 · bihar-11089@24:401 · bihar-10995@24:322 · bihar-11001@24:324 · bihar-11037@24:358 · bihar-10940@24:282 · bihar-11058@24:372 · bihar-11000@24:324 · bihar-11023@24:350 |
| 71860 | 86666† | bihar-11047@24:362 · bihar-11046@24:362 · bihar-10889@24:262 · bihar-11083@24:399 · bihar-10876@24:258 · bihar-11081@24:398 · bihar-10881@24:260 · bihar-11080@24:398+bihar-11082 |
| 71860 | 86666, 27170 | bihar-10911@24:270+bihar-10912 |
| 71860 | 86840 | bihar-18427@42:244 · bihar-19802@46:218 · bihar-19899@46:269 · bihar-19815@46:222 · bihar-19801@46:217 · bihar-19788@46:213 · bihar-19813@46:222 |
| 71860 | 86840? | bihar-19847@46:236 |
| 71860 | ab:4860 | bihar-36292@76:236 |
| 71860 | الجمال, 11015, جمال الأسبوع | bihar-40029@86:327+S175375,S231113,S231112 |
| 71860 | الجنة | bihar-40187@87:215 |
| 71860 | الدر المنثور† | bihar-23562@55:109 · bihar-25495@60:116 |
| 71860 | الدر المنثور للسيوطي† | bihar-25695@60:283 |
| 71860 | الدرر المنثور | bihar-23363@54:346 |
| 71860 | الرابع | bihar-2686@6:90 |
| 71860 | الروضات | bihar-49288@102:97 |
| 71860 | الروضة | bihar-10899@24:267 |
| 71860 | الروضة, الفضائل | bihar-16704@38:51 · bihar-16009@36:213 |
| 71860 | الزخرف† | bihar-7940@18:293 |
| 71860 | الصف | bihar-7281@16:407 |
| 71860 | الطب† | bihar-25320@59:249 |
| 71860 | العدد القوية | bihar-19970@46:321 · bihar-6840@15:369 · bihar-18246@42:74 |
| 71860 | العدد القوية† | bihar-6849@15:418 |
| 71860 | العمدة | bihar-16723@38:86 · bihar-16478@37:196+S216178,S215974 |
| 71860 | الفضائل | bihar-17159@39:186 |
| 71860 | الفضائل, الروضة | bihar-16140@36:294 |
| 71860 | الفضائل, الروضة, كتاب الروضة في الفضائل, فضائل شاذان | bihar-16008@36:212+S215505,S337888,S340936 |
| 71860 | المقابس† | bihar-49397@104:19 |
| 71860 | النجوم, 11015, أواخر المجلد الثاني, أواخر المجلد الثاني منه | bihar-23657@55:252+S183800,S251051,S339762 |
| 71860 | الهداية | bihar-49245@101:422 |
| 71860 | تاريخ قم† | bihar-21008@48:330 |
| 71860 | تفسير سعد بن عبد الله | bihar-38336@81:71 |
| 71860 | جمال الأسبوع | bihar-40188@87:278+S231119 · bihar-40302@88:185 |
| 71860 | حياة الحيوان | bihar-25949@61:285 · bihar-24526@57:240 |
| 71860 | رجال الكشي | bihar-19905@46:272 · bihar-19762@46:194 · bihar-19767@46:197 · bihar-19758@46:193 · bihar-19904@46:271 · bihar-19766@46:197 · bihar-19764@46:196 · bihar-11506@25:323 · bihar-19765@46:196 · bihar-19760@46:194 · bihar-10951@24:299 · bihar-19761@46:194 · bihar-19759@46:194 · bihar-19853@46:237 · bihar-19825@46:226 · bihar-19804@46:219 |
| 71860 | رجال الكشي? | bihar-19829@46:228 |
| 71860 | رجال الكشي† | bihar-19763@46:195 · bihar-19830@46:229 |
| 71860 | رسالة في إجازة† | bihar-49378@102:188 |
| 71860 | فقال | bihar-13344@30:100 |
| 71860 | قالوا | bihar-5620@13:172 |
| 71860 | قلت | bihar-6677@15:26+bihar-23289 · bihar-5149@12:87 |
| 71860 | كشف الحق ٩ للعلامة الحلي | bihar-13481@30:335 |
| 71860 | كشف اليقين | bihar-13425@30:206 · bihar-13078@28:214 |
| 71860 | كنز الكراجكي | bihar-7748@18:102 |
| 71860 | مثير الأحزان | bihar-19125@44:246+S335838 |
| 71860 | مصباح الزائر | bihar-45248@97:394 |
| 71860 | مصباح الكفعمي | bihar-19782@46:208 |
| 71860 | مصباح الكفعمي† | bihar-19783@46:208 |
| 71860 | والارب† | bihar-8596@21:252+S227653 |
| 71860 | والثانية | bihar-13624@31:522 |
| 71860 | وانظر† | bihar-13567@31:274 |
| 71860 | وفيها | bihar-11049@24:363 |
| 71860 | ولاحظ† | bihar-13558@31:248 |
| 71860 | يفه | bihar-16468@37:185 |
| 86666 | 86666 | S365389@1:662+S330167,bihar-10056 · S365078@1:471+S327924,bihar-9830 |
| 86666 | NOT_RETRIEVED | S365675@1:830 · S364539@1:61+S318078 · S364555@1:82+S311288 · S364677@1:207 · S365664@1:822+bihar-3583 · S365400@1:668+S330221 |
| 86666 | السيد شرف الدين النجفي | S364680@1:210+S322840 |
| 86805 | 11015† | S215847@1:305 · S215845@1:305 |
| 86805 | 12023, 16063 | S215438@1:16+S340877 |
| 86805 | 15078†? | S215935@2:77 |
| 86805 | 15084† | S215833@1:303 |
| 86805 | 15224 | S215458@1:27 |
| 86805 | 15224† | S215460@1:28 |
| 86805 | 27186† | S215618@1:152 |
| 86805 | اسد الغابة | S216201@2:251 |
| 86805 | اسد الغابة† | S216212@2:255 |
| 86805 | الأربعين في مناقب أمير المؤمنين | S216193@2:246 |
| 86805 | البداية و النهاية | S216199@2:250 |
| 86805 | السجدة, شواهد التنزيل | S215456@1:26+S337043 |
| 86805 | القدر, إلزام الناصب | S215467@1:32+S337050,S337858,S340906 |
| 86805 | الكتاب | S215857@1:315 |
| 86805 | المائدة, 15224 | S215436@1:14+S337032 |
| 86805 | المناقب† | S215449@1:23 |
| 86805 | تقديم و تجليل | S215426@1:1 |
| 86805 | تقديم و تجليل† | S215427@1:1 · S215428@1:9 |
| 86805 | فرائد السمطين | S216190@2:245 · S216202@2:251 |
| 86805 | كتاب العمدة† | S215835@1:303 · S215837@1:304 · S215836@1:304 · S215842@1:305 |
| 86805 | مشكل الآثار | S216203@2:252 |

### Bf · 636 candidate groups

| Head book | Source labels exactly as parsed | Heads and other member IDs |
| --- | --- | --- |
| 10565 | 10083† | S265187@26:548 · S245233@14:586 |
| 10565 | 10083, 11005, 11021, 15151, 11025, 11015, الهداية, 86827? | S240785@12:236 |
| 10565 | 10083, 11005, 15257, 71525? | S257938@21:334 |
| 10565 | 11005, 11002, 11015 | S250873@17:182 |
| 10565 | 11005, 11025, 27725? | S243015@13:513 |
| 10565 | 11005, 27725, 15339, 71401? | S243444@14:3 |
| 10565 | 11015 | S257956@21:338 |
| 10565 | 11015, 10419, 27725 | S224597@3:86 |
| 10565 | 11015, 16045 | S251781@17:519 |
| 10565 | 11015, لب اللباب | S257959@21:339 |
| 10565 | 11015, لب اللباب وفى | S257950@21:337 |
| 10565 | 11025 | S257953@21:338 |
| 10565 | 15136, 10083, 11015, 11005, 11025 | S221213@1:1 |
| 10565 | 27725 | S229766@5:422 · S250570@17:87 · S244758@14:427 · S243409@13:606 · S229632@5:369 · S228809@5:130 |
| 10565 | 27725? | S246741@15:482 |
| 10565 | 71542 | S257943@21:335 · S225701@3:403 |
| 10565 | 71576? | S245884@15:215 |
| 10565 | 71576, 27725, 14032, 11025, 11015, 15056 | S229593@5:357 |
| 10565 | الذكرى | S229475@5:315 |
| 10565 | عبقات الأنوار† | S221525@1:204 |
| 10565 | فرحة الغري | S225704@3:403 |
| 11015 | 11015 | S178317@8:261+S250082 |
| 11015 | 11015, اختيار المصباح | S174281@5:74+S229718 |
| 11015 | 11015, الشيخ أبو الفتوح في تفسيره, الشيخ ابو الفتوح في تفسيره | S174749@5:279+S246257 |
| 11015 | 11015, الماء فتغرق ولا | S189441@16:455+S261742 |
| 11015 | 27045? | S186700@15:141 |
| 11015 | 71404 | S183852@13:121 |
| 11015 | 71525 | S176488@7:39 |
| 11015 | 71860 | S175713@6:260+S173633,S232939 |
| 11015 | ab:2975 | S169195@1:196 |
| 11015 | جنته | S178143@8:128 |
| 11015 | درر اللآلي | S174258@5:60 |
| 11015 | لب اللباب | S171012@2:341 |
| 11015 | لب اللباب† | S170482@2:125 |
| 11015 | ه صلاة أخرى ليلة الجمعة ركعتين† | S175382@6:84+S231117 |
| 11025 | 10267, 71423, المصباح | S142912@8:23+S232693 |
| 11025 | 11001 | S135463@2:424+bihar-41831,S245749 |
| 11025 | 11005† | S148559@12:84 |
| 11025 | 11021, 10107, 10083, 11002, المقنعة, 12015 | S168753@30:21 |
| 11025 | 11025, جمال الأسبوع | S143258@8:184+S233121 |
| 11025 | 12013† | S157744@19:435 |
| 11025 | 15151† | S154696@16:390 |
| 11025 | 27045† | S154327@16:245 · S154323@16:243 |
| 11025 | NOT_RETRIEVED | S168750@30:5 · S168822@30:283 |
| 11025 | طب الأئمة† | S140696@6:232 |
| 11025 | طب الأئمة, 11025 | S135581@2:464+bihar-37199,S224800 |
| 12024 | 12023 | S198608@3:279 · S193846@1:412 · S196320@2:242 · S198592@3:273 |
| 12024 | كتاب جعفر بن محمد | S198071@3:147 |
| 13244 | 10107† | S342165@23:561 |
| 13244 | 10412† | S338772@20:616 |
| 13244 | 12008 | S337820@20:29 · S340868@23:32 |
| 13244 | 12023 | S337829@20:31 · S340877@23:34 |
| 13244 | 15102†? | S334830@11:843 |
| 13244 | 15220 | S337833@20:32 |
| 13244 | 16054 | S340871@23:33 · S337823@20:30 · S340878@23:34 |
| 13244 | 16066 | S337824@20:30 |
| 13244 | 27045 | S340892@23:37 · S340869@23:32 · S340883@23:35 |
| 13244 | 71659? | S340866@23:32 · S337818@20:29 |
| 13244 | 86666 | S337855@20:36+S340903 |
| 13244 | ab:2975 | S341161@23:127 |
| 13244 | آمنوا بليلة القدر† | S337028@19:36 |
| 13244 | أخبار أصبهان | S340506@22:240 |
| 13244 | البرهان في تفسير القرآن | S340887@23:36 |
| 13244 | العدد القوية | S336400@18:16 |
| 13244 | اللؤلؤة المثنية في الآثار المعنعنة المروية | S334983@11:895 |
| 13244 | بسم الله الرحمن الرحيم عوالم العلوم | S335612@17:3 |
| 13244 | سيد العابدين ذي الثفنات علي? | S337000@19:33 |
| 13244 | مقتل الحسين | S334271@11:353 |
| 13244 | منا اثنا عشر محدثا† | S337015@19:34 |
| 16007 | NOT_RETRIEVED | S207871@1:310 · S207685@1:207 · S208041@1:376 · S208033@1:369 · S207319@1:12 |
| 16028 | 27725, 86840 | S293753@3:363+S293755,bihar-19827,bihar-19820,S337072 |
| 16028 | NOT_RETRIEVED | S294687@5:371 · S292568@1:69 · S293073@2:123 · S293457@3:108 · S293350@2:446 · S294437@5:121 · S293574@3:235 · S294610@5:306 · S294457@5:135 · S292885@1:371 |
| 16028 | العمدة | S294716@5:427+S215852,S215838 |
| 27083 | NOT_RETRIEVED | S295739@1:8 · S296353@1:375 · S295934@1:185+S295879 · S295873@1:153 |
| 71405 | 10107 | S310589@2:33 |
| 71405 | 10267 | S310888@2:130+bihar-40111 |
| 71405 | 11005 | S310536@2:17+bihar-10948 |
| 71405 | 11005† | S315931@5:9 · S314507@4:6 |
| 71405 | 11021 | S308735@1:32 |
| 71405 | 12008† | S314784@4:86+S293653 |
| 71405 | 14032, الرجال | S315437@4:294+S294291,bihar-21031,S340165 |
| 71405 | 15084 | S310582@2:31 |
| 71405 | 15136, 15084 | S310576@2:29 |
| 71405 | 15136, المزار | S310511@2:8 |
| 71405 | 16066† | S311427@2:258 · S311434@2:260 · S311436@2:262 · S311435@2:260 · S311440@2:262 · S311441@2:262 · S311437@2:262 · S311438@2:262 · S311439@2:262 |
| 71405 | 27035 | S315919@5:7 |
| 71405 | 27186 | S317106@5:258 |
| 71405 | NOT_RETRIEVED | S308734@1:27+S157746 · S310499@2:3 · S310774@2:97 · S310856@2:120 · S311598@2:300 · S310779@2:99 · S311347@2:241 · S311639@2:306 · S310886@2:129 · S317025@5:242 · S316878@5:216 · S311560@2:291 · S311341@2:239 · S311643@2:308 · S311573@2:293 · S311316@2:234 · S315183@4:208 · S311641@2:307 · S311317@2:234 · S310592@2:34 · S310777@2:98 · S311591@2:298 · S309598@1:343 · S309449@1:296 · S316290@5:105 · S310594@2:35 · S316754@5:196 · S310546@2:19 · S315170@4:206 · S311417@2:256 · S310570@2:23 · S311330@2:237 · S310540@2:18 · S311700@2:319 · S309232@1:210+S312260 · S310545@2:18 · S316980@5:235 · S311356@2:244 · S311592@2:299 · S310418@1:452 |
| 71405 | NOT_RETRIEVED? | S310993@2:156 |
| 71405 | الخوارج† | S309793@1:389 |
| 71405 | النصوص على الأئمة | S308923@1:115 |
| 71405 | بعضها† | S313482@3:291 |
| 71405 | تفسير قوله تعالى† | S309697@1:371 |
| 71405 | ذكر المهدي الحديث الثالث† | S317128@5:275 |
| 71405 | سئل 6† | S311719@2:323 · S311723@2:326 |
| 71405 | ص 26 | S314707@4:60 |
| 71405 | صحيحه من ستة طرق, تفسير القرآن | S311521@2:281 |
| 71405 | فنقول† | S310527@2:16 |
| 71660 | 10083, 11021 | S276682@12:45 |
| 71660 | NOT_RETRIEVED | S265189@1:1 · S274294@10:13+S279863,S289655 |
| 71664 | 11005† | S325431@3:679 · S325432@3:681 |
| 71664 | 12008 | S328087@4:602+bihar-28517 |
| 71664 | البرهان في تفسير القرآن | S326457@4:72+S215447,S337839 |
| 71664 | الروضة, الفضائل | S324679@3:447+bihar-17650 |
| 71860 | 10083 | bihar-46054@99:62 · bihar-45294@97:440 · bihar-45847@98:144 · bihar-19818@46:223 |
| 71860 | 10107† | bihar-11608@26:1 |
| 71860 | 10112 | bihar-9281@22:516 |
| 71860 | 10267 | bihar-39185@83:235 |
| 71860 | 10412 | bihar-22220@51:380 · bihar-19738@46:179 |
| 71860 | 10412† | bihar-46059@99:83 |
| 71860 | 10412, 12008† | bihar-18216@42:50 |
| 71860 | 10419 | bihar-10873@24:255 |
| 71860 | 10419† | bihar-14736@33:492 |
| 71860 | 11001 | bihar-19996@46:340 · bihar-20000@46:343 · bihar-19863@46:241 |
| 71860 | 11001? | bihar-19824@46:226 |
| 71860 | 11002† | bihar-49416@104:143 |
| 71860 | 11005 | bihar-19990@46:335 · bihar-22606@52:265 · bihar-11090@24:402 · bihar-19808@46:220 · bihar-19946@46:299 · bihar-19945@46:299 · bihar-19949@46:300 · bihar-19780@46:207 · bihar-11024@24:350 · bihar-19940@46:298 · bihar-19942@46:298 · bihar-19799@46:217 · bihar-19807@46:220 · bihar-19777@46:205 · bihar-19947@46:299 · bihar-19938@46:297 · bihar-5737@13:303+bihar-5738 · bihar-19941@46:298 |
| 71860 | 11005† | bihar-46069@99:146 · bihar-13038@28:124 · bihar-11055@24:369 · bihar-6927@16:125 · bihar-11091@24:403 · bihar-10983@24:316 · bihar-11035@24:358 |
| 71860 | 11015, العروس | bihar-40062@86:353+S175468,S229739 |
| 71860 | 11015, طب الأئمة عليهم | bihar-25045@59:120+S183725,S248951 |
| 71860 | 12008 | bihar-2676@6:51 |
| 71860 | 12008, 27725 | bihar-3332@7:224+S243110 |
| 71860 | 12013 | bihar-15668@36:8 · bihar-10973@24:308 · bihar-19983@46:332 · bihar-5742@13:304 · bihar-19754@46:191 · bihar-5739@13:303 · bihar-5763@13:312 · bihar-5754@13:310 |
| 71860 | 12013? | bihar-22548@52:229 |
| 71860 | 12013† | bihar-49281@102:21 · bihar-49287@102:67 · bihar-5765@13:312 · bihar-10974@24:308 |
| 71860 | 12015 | bihar-5694@13:244 · bihar-5312@12:232 · bihar-22459@52:181 · bihar-10967@24:305 · bihar-10929@24:278 · bihar-11085@24:400 · bihar-11022@24:350 |
| 71860 | 12015† | bihar-5269@12:172 |
| 71860 | 14032 | bihar-19728@46:175 · bihar-19732@46:177 |
| 71860 | 15035 | bihar-22542@52:225 |
| 71860 | 15052 | bihar-19907@46:274 · bihar-19748@46:184 · bihar-19884@46:254 · bihar-19749@46:185 · bihar-19902@46:270 |
| 71860 | 15052? | bihar-19900@46:269 · bihar-19865@46:242 |
| 71860 | 15052† | bihar-22119@51:179 · bihar-23131@53:298 · bihar-22118@51:178 · bihar-19871@46:247 |
| 71860 | 15056† | bihar-40452@88:385 |
| 71860 | 15078 | bihar-22008@51:105 |
| 71860 | 15084 | bihar-22212@51:354 · bihar-22209@51:350 · bihar-23106@53:147 · bihar-21688@50:241 · bihar-22523@52:214 · bihar-22512@52:211 · bihar-22505@52:210 · bihar-22529@52:216 · bihar-22516@52:212 · bihar-22525@52:215 |
| 71860 | 15084† | bihar-19747@46:183 · bihar-22517@52:213 |
| 71860 | 15084, 15220 | bihar-22447@52:155+bihar-22442 |
| 71860 | 15101 | bihar-19934@46:294 |
| 71860 | 15101† | bihar-3028@6:296 · bihar-10897@24:266 |
| 71860 | 15136 | bihar-27998@64:132 · bihar-12107@26:205 · bihar-12117@26:209 · bihar-19842@46:234 · bihar-12104@26:204 · bihar-19854@46:237 · bihar-19789@46:213 · bihar-12113@26:207 · bihar-19849@46:236 · bihar-19843@46:235 · bihar-19857@46:238 · bihar-7426@17:153 · bihar-12147@26:221 · bihar-12131@26:216 · bihar-12121@26:211 · bihar-12140@26:219 · bihar-12119@26:210 · bihar-12137@26:218 · bihar-12114@26:208 |
| 71860 | 15136? | bihar-12145@26:221 · bihar-12139@26:219 |
| 71860 | 15136† | bihar-12149@26:222 |
| 71860 | 15136, 16066, 86840 | bihar-11069@24:387+bihar-19859,bihar-19856 |
| 71860 | 15220 | bihar-22564@52:241 · bihar-22454@52:157 · bihar-22455@52:158 · bihar-22600@52:253 · bihar-22591@52:250 · bihar-22589@52:249 · bihar-22587@52:249 · bihar-22571@52:243 · bihar-22576@52:244 · bihar-22561@52:240 · bihar-22445@52:155 · bihar-22579@52:246 · bihar-22446@52:155 · bihar-22585@52:248 · bihar-22575@52:244 · bihar-22577@52:245 · bihar-22588@52:249 · bihar-22521@52:214 |
| 71860 | 15220? | bihar-22569@52:243 |
| 71860 | 15220† | bihar-22567@52:242 |
| 71860 | 15249 | bihar-19755@46:191 |
| 71860 | 15249† | bihar-40106@87:29 |
| 71860 | 15257 | bihar-22472@52:189 · bihar-6881@16:87 |
| 71860 | 15257? | bihar-19810@46:221 |
| 71860 | 15257, 10107? | bihar-9169@22:405 |
| 71860 | 15257, 15033 | bihar-9661@23:168 |
| 71860 | 15339 | bihar-13065@28:208 |
| 71860 | 15339† | bihar-49558@108:267 |
| 71860 | 16054? | bihar-22104@51:159 |
| 71860 | 16054† | bihar-22102@51:158 |
| 71860 | 16063 | bihar-16012@36:220+S215509 |
| 71860 | 16066 | bihar-17029@39:44 · bihar-19617@46:82 · bihar-19895@46:262 · bihar-20348@47:137 · bihar-19935@46:294+S337258 · bihar-17089@39:132 · bihar-19891@46:257 · bihar-21437@50:8 · bihar-18155@41:321 · bihar-19995@46:339 · bihar-19924@46:289 · bihar-10913@24:271 · bihar-19796@46:215 · bihar-20003@46:345 · bihar-19841@46:234 · bihar-19922@46:288 · bihar-19873@46:247 · bihar-19920@46:288 · bihar-19844@46:235 |
| 71860 | 16066? | bihar-19850@46:236 · bihar-19972@46:327 · bihar-19906@46:274 · bihar-19848@46:236 · bihar-19861@46:240 · bihar-19768@46:198 |
| 71860 | 16066† | bihar-19536@46:37 · bihar-19968@46:319 |
| 71860 | 16066, 11012 | bihar-19797@46:216+bihar-19798 |
| 71860 | 27025 | bihar-17088@39:131 |
| 71860 | 27025† | bihar-19966@46:317 |
| 71860 | 27033 | bihar-35758@75:458 |
| 71860 | 27035† | bihar-19751@46:186 |
| 71860 | 27045 | bihar-11328@25:175 · bihar-22488@52:204 · bihar-22491@52:205 · bihar-22203@51:340 · bihar-22116@51:161 · bihar-22108@51:160 · bihar-22484@52:203 · bihar-22092@51:155 · bihar-22498@52:207 · bihar-22106@51:159 · bihar-22089@51:152 · bihar-22083@51:151 · bihar-22486@52:204 |
| 71860 | 27045, 14032 | bihar-15997@36:193 · bihar-16000@36:201 |
| 71860 | 27046† | bihar-19913@46:285 |
| 71860 | 27049 | bihar-27073@63:240 |
| 71860 | 27170 | bihar-10944@24:283 |
| 71860 | 27170? | bihar-10965@24:305 |
| 71860 | 27170† | bihar-10917@24:272 |
| 71860 | 27186 | bihar-19897@46:268 · bihar-19832@46:229 |
| 71860 | 27186? | bihar-19834@46:230 |
| 71860 | 27186† | bihar-16153@36:300 |
| 71860 | 27197 | bihar-3353@7:240 |
| 71860 | 27725 | bihar-19772@46:201+S336762 · bihar-22471@52:188 · bihar-19987@46:334 |
| 71860 | 27725† | bihar-12223@26:262 · bihar-12302@26:315 |
| 71860 | 27725, 15035 | bihar-13099@28:247 |
| 71860 | 27788† | bihar-45904@98:262 · bihar-45927@98:357 |
| 71860 | 71423 | bihar-43331@95:397 · bihar-45103@97:199 |
| 71860 | 71551 | bihar-39350@84:79 |
| 71860 | 71561 | bihar-38879@82:268 · bihar-41234@90:223 · bihar-21773@50:312 |
| 71860 | 71561† | bihar-41713@91:366 · bihar-18565@43:69 · bihar-41677@91:220 |
| 71860 | 71576 | bihar-42500@93:158 · bihar-41398@90:333 |
| 71860 | 71860 | bihar-40348@88:251+S175720,S232945 |
| 71860 | 86666 | bihar-11004@24:325 · bihar-10994@24:320 · bihar-10961@24:303 · bihar-10924@24:276+bihar-3335 · bihar-11060@24:373 · bihar-10922@24:274 · bihar-10976@24:309 · bihar-10986@24:317 · bihar-10999@24:323 · bihar-22468@52:187 · bihar-10885@24:261 · bihar-11061@24:374 · bihar-11059@24:372 · bihar-11079@24:398 · bihar-11048@24:363 · bihar-10920@24:273 · bihar-11042@24:359 · bihar-10478@24:91 · bihar-10989@24:319 · bihar-10963@24:304 · bihar-10875@24:257 · bihar-10937@24:281 · bihar-10935@24:280 · bihar-11050@24:364 · bihar-11040@24:359 · bihar-10988@24:318 · bihar-10906@24:269 · bihar-10921@24:274 · bihar-11045@24:361 · bihar-10902@24:267 · bihar-10934@24:279 · bihar-10996@24:322 · bihar-11029@24:352 · bihar-10985@24:317 · bihar-10939@24:281 · bihar-10962@24:304 · bihar-11088@24:401 · bihar-10065@23:325 · bihar-10993@24:320 · bihar-10883@24:260 · bihar-10887@24:262 · bihar-10890@24:263 · bihar-10886@24:262 · bihar-10909@24:270 · bihar-10990@24:319 · bihar-10936@24:280 · bihar-10888@24:262 · bihar-11014@24:330 · bihar-11044@24:361 · bihar-11013@24:330 · bihar-11005@24:327 · bihar-10998@24:323 · bihar-10907@24:269 · bihar-11038@24:358 · bihar-10925@24:277 · bihar-11057@24:372 · bihar-10919@24:273 · bihar-11039@24:359 · bihar-11056@24:372 · bihar-10977@24:310 · bihar-10932@24:279 · bihar-11027@24:351 · bihar-10926@24:277 · bihar-10997@24:323 · bihar-11003@24:325 · bihar-10878@24:258 · bihar-11041@24:359 · bihar-10938@24:281 · bihar-10908@24:269 · bihar-11043@24:360 · bihar-11089@24:401 · bihar-10995@24:322 · bihar-11001@24:324 · bihar-11037@24:358 · bihar-10940@24:282 · bihar-11058@24:372 · bihar-11000@24:324 · bihar-11023@24:350 |
| 71860 | 86666† | bihar-11047@24:362 · bihar-11046@24:362 · bihar-10889@24:262 · bihar-11083@24:399 · bihar-10876@24:258 · bihar-11081@24:398 · bihar-10881@24:260 · bihar-11080@24:398+bihar-11082 |
| 71860 | 86666, 27170 | bihar-10911@24:270+bihar-10912 |
| 71860 | 86827 | bihar-24418@57:155 · bihar-45014@97:141 |
| 71860 | 86827† | bihar-46094@99:265 |
| 71860 | 86840 | bihar-19802@46:218 · bihar-19899@46:269 · bihar-19815@46:222 · bihar-21840@51:23 · bihar-19801@46:217 · bihar-19687@46:145 · bihar-19788@46:213 · bihar-19813@46:222 |
| 71860 | 86840? | bihar-19847@46:236 |
| 71860 | 86840, رجال الكشي | bihar-21146@49:62+S340222 |
| 71860 | ab:4860† | bihar-3058@6:315 |
| 71860 | أسرى | bihar-41006@90:65 |
| 71860 | البلد الأمين | bihar-41515@90:389 |
| 71860 | البلد الأمين† | bihar-41634@91:120 |
| 71860 | البلد الأمين والجنة | bihar-39045@83:75 |
| 71860 | الثاني | bihar-7277@16:398 |
| 71860 | الجمال | bihar-40019@86:321 |
| 71860 | الروضات | bihar-49288@102:97 |
| 71860 | الروضة | bihar-10899@24:267 |
| 71860 | الروضة, الفضائل | bihar-16704@38:51 |
| 71860 | الروضة, الفضائل, الفضائل لابن شاذان, فضائل ابن شاذان, كتاب الروضة في الفضائل و فضائل شاذان | bihar-16009@36:213+S215502,S337848,S340896 |
| 71860 | الشهاب† | bihar-24774@58:150 |
| 71860 | الطب | bihar-25212@59:189+S189415,S261733 |
| 71860 | العدد القوية | bihar-19707@46:155+S336737 · bihar-19970@46:321 |
| 71860 | الفضائل | bihar-18196@42:8 |
| 71860 | الفضائل, الروضة | bihar-16008@36:212 · bihar-16141@36:296 |
| 71860 | الكتاب العتيق الغروي | bihar-42162@92:444 · bihar-45941@98:371 · bihar-46077@99:240 · bihar-46081@99:249 · bihar-46078@99:244 · bihar-42155@92:406 |
| 71860 | الكشي, رجال الكشي, الكشي في رجاله | bihar-39173@83:226+S174429,S229875 |
| 71860 | المصباح للشيخ ره | bihar-43220@94:112+S236210 |
| 71860 | المصباحين† | bihar-45900@98:231 |
| 71860 | النجوم† | bihar-23358@54:339 |
| 71860 | تاريخ قم | bihar-21007@48:290 |
| 71860 | تفسير سعد بن عبد الله | bihar-38626@81:382 |
| 71860 | جمال الأسبوع | bihar-40118@87:54 |
| 71860 | جنة الأمان | bihar-39023@83:51 |
| 71860 | حياة الحيوان | bihar-25949@61:285 · bihar-24526@57:240 · bihar-25958@61:304 |
| 71860 | رجال الكشي | bihar-19905@46:272 · bihar-19696@46:149+S336892 · bihar-21561@50:108 · bihar-19762@46:194 · bihar-38863@82:202 · bihar-14506@33:244 · bihar-19767@46:197 · bihar-19758@46:193 · bihar-19904@46:271 · bihar-19766@46:197 · bihar-19764@46:196 · bihar-19765@46:196 · bihar-19760@46:194 · bihar-10951@24:299 · bihar-19761@46:194 · bihar-2941@6:242 · bihar-19759@46:194 · bihar-19853@46:237 · bihar-19825@46:226 · bihar-40521@89:54 · bihar-19804@46:219 |
| 71860 | رجال الكشي? | bihar-19829@46:228 |
| 71860 | رجال الكشي† | bihar-12938@27:312 · bihar-19763@46:195 · bihar-19830@46:229 |
| 71860 | رسالة في إجازة† | bihar-49389@102:219 |
| 71860 | طب الأئمة | bihar-39076@83:126+S174334,S229791 · bihar-41776@92:39 · bihar-40818@89:235 · bihar-41759@92:21 · bihar-26847@63:175+S189233,S261370 |
| 71860 | فرحة الغري | bihar-45214@97:281 |
| 71860 | فقال الحسن | bihar-7787@18:121 |
| 71860 | قبس المصباح | bihar-41543@91:23 · bihar-46079@99:245 |
| 71860 | كشف اليقين | bihar-22534@52:217 · bihar-16560@37:299 |
| 71860 | كشف اليقين, اليقين | bihar-16099@36:263+S340874,S337826 |
| 71860 | كنز الكراجكي | bihar-37588@79:181 |
| 71860 | كنز الكراجكي 2 | bihar-35757@75:454 |
| 71860 | كنزالكراجكى† | bihar-4397@10:249 |
| 71860 | مروج الذهب | bihar-21774@50:315 |
| 71860 | مسكن الفؤاد | bihar-37505@79:96 |
| 71860 | مشارق الانوار | bihar-21766@50:304+bihar-4505 |
| 71860 | مصباح الزائر | bihar-46089@99:259 |
| 71860 | مصباح الكفعمي | bihar-19782@46:208 |
| 71860 | مصباح الكفعمي† | bihar-19783@46:208 · bihar-46074@99:235 |
| 71860 | مصباح الكفعمي, الكفعمي | bihar-19494@46:14+S336391 |
| 71860 | منية المريد | bihar-392@1:226+S179030,S242997 |
| 71860 | نجم | bihar-22156@51:300 |
| 71860 | هاتف | bihar-49549@107:2 |
| 71860 | هاتف† | bihar-49552@107:31 |
| 71860 | والريف | bihar-28702@66:6 |
| 71860 | والشورى | bihar-11610@26:14 |
| 71860 | وغيرها أن المجلد الأول غير الثاني, إذ لا نجد مثل هذا هناك, 12538, فقال | bihar-13487@30:347 |
| 71860 | وفي شرح الديوان† | bihar-8349@20:143 |
| 71860 | وفيها | bihar-11049@24:363 |
| 86666 | 12023 | S364971@1:407+S327018,S200409 |
| 86666 | 86666 | S365093@1:485+S311344,S311292,S328084,bihar-15932 |
| 86666 | 86666, كنز الكراجكي | S365438@1:688+S330523,bihar-13452,bihar-16485,S216078 |
| 86666 | NOT_RETRIEVED | S364742@1:260 · S364580@1:110 · S364574@1:104+S310538 |
| 86666 | السيد شرف الدين النجفي | S364680@1:210+S322840 |
| 86805 | 11015† | S215847@1:305 · S215845@1:305 |
| 86805 | 15084† | S215833@1:303 |
| 86805 | 15224 | S215458@1:27 |
| 86805 | 27045† | S215821@1:290 |
| 86805 | إلزام الناصب | S215467@1:32+S337858,S340906 |
| 86805 | الكتاب | S215857@1:315 |
| 86805 | الكتاب† | S215858@1:317 |
| 86805 | تقديم و تجليل† | S215427@1:1 |
| 86805 | كتاب العمدة | S215818@1:287 |
| 86805 | كتاب العمدة† | S215835@1:303 · S215837@1:304 · S215836@1:304 · S215842@1:305 |

### C · 401 candidate groups

| Head book | Source labels exactly as parsed | Heads and other member IDs |
| --- | --- | --- |
| 10565 | 10083† | S265187@26:548 · S245233@14:586 |
| 10565 | 10083, 11002, 11021, 27045, 10412 | S226958@4:259 |
| 10565 | 10083, 11005, 11021, 15151, 11025, 11015, الهداية, 86827? | S240785@12:236 |
| 10565 | 11005? | S258270@21:416 |
| 10565 | 11005, 10083 | S233732@8:183 |
| 10565 | 11005, 10083† | S233733@8:184 |
| 10565 | 11005, 10083, 11021 | S228230@4:661 |
| 10565 | 11005, 11015, الطرف, 27725, درر اللئالي, 10419, 12023, الشيخ أبو الفتوح الرازي في تفسيره, ذلك, 12015, 71860, 15197, 15339, 11013, 71525, 15257, 15056, 10083, 71576, 15151, 11025, الغايات سئل رسول, ab:4860, الشيخ أبو الفتوح في تفسيره, 15032 | S245236@15:1 |
| 10565 | 11005, 11021, 14032, 15257, 12015, 10083 | S254423@19:338 |
| 10565 | 11005, 11025, 27725? | S243015@13:513 |
| 10565 | 11005, 27725, 15339, 71401? | S243444@14:3 |
| 10565 | 11015 | S253550@18:546 · S229169@5:231 |
| 10565 | 11015, 10419, 27725 | S224597@3:86 |
| 10565 | 11015, 16045 | S251781@17:519 |
| 10565 | 11015, لب اللباب في | S247209@15:619 |
| 10565 | 11021† | S233603@8:144 |
| 10565 | 11025 | S249010@16:579 |
| 10565 | 15136, 10083, 11015, 11005, 11025 | S221213@1:1 |
| 10565 | 15151 | S241505@12:617 |
| 10565 | 27725 | S229766@5:422 · S250570@17:87 · S244758@14:427 · S243409@13:606 · S229632@5:369 · S228809@5:130 |
| 10565 | 27725? | S246741@15:482 |
| 10565 | 71542 | S233734@8:184 |
| 10565 | 71576? | S245884@15:215 |
| 10565 | 71576, 27725, 14032, 11025, 11015, 15056 | S229593@5:357 |
| 10565 | رجال الكشي | S242113@13:233 |
| 10565 | طب الأئمة | S257883@21:315 |
| 11015 | 11015, ab:2975 | S169824@1:393+S249052 |
| 11015 | 11015, الأخلاق | S186888@15:194+S258384 |
| 11015 | 11015, الأنوار المضيئة حديث, الانوار المضيئة | S173885@4:389+S245612 |
| 11015 | 11015, التعازي | S171170@2:399+S226060 |
| 11015 | 11015, الحسين بن حمدان الحضيني في كتابه | S183008@12:285+S245172 |
| 11015 | 11015, الشيخ أبو الفتوح الرازي في تفسيره | S176641@7:96+S233557 |
| 11015 | 11015, لب اللباب | S177561@7:458+S235072 |
| 11015 | 11015, مسكن الفؤاد | S171156@2:394+S226067 |
| 11015 | 11015, ه وقال | S182998@12:281+S245185 |
| 11015 | 16063 | S183011@12:286 |
| 11015 | ab:2820 | S191616@18:257+S264442 |
| 11015 | التعازي† | S171171@2:399+S226061 |
| 11015 | الشيخ أبو الفتوح الرازي في تفسيره† | S185269@14:156 |
| 11015 | الهداية | S176774@7:146 |
| 11025 | 11005? | S160504@21:486 |
| 11025 | 11021? | S160309@21:418 |
| 11025 | 11021, 10107, 10083, 11002, المقنعة, 12015 | S168753@30:21 |
| 11025 | 12013† | S157744@19:435 |
| 11025 | 15052 | S147510@11:208 |
| 11025 | 15151† | S154696@16:390 |
| 11025 | 27045 | S136439@3:241+bihar-37485,S225951 |
| 11025 | 27045† | S154327@16:245 · S154323@16:243 |
| 11025 | NOT_RETRIEVED | S168750@30:5 · S168828@30:328 |
| 11025 | الرجال† | S166202@27:100+S221552 |
| 11025 | رجال الكشي, الرجال | S165563@26:148+bihar-48944 |
| 11025 | كتاب الرجال† | S167776@28:336 |
| 12024 | 10107 | S197693@3:42 |
| 12024 | 12023 | S204876@5:590 |
| 12024 | 12023† | S201660@4:457 |
| 12024 | 27045 | S198682@3:306 |
| 13244 | 10107† | S342165@23:561 |
| 13244 | 11005 | S335654@17:26 · S335079@11:941 |
| 13244 | 14032 | S336234@17:597 |
| 13244 | 14032, 27045 | S340823@23:23 |
| 13244 | 16066† | S338158@20:126 |
| 13244 | ab:2975 | S337804@20:25 |
| 13244 | آمنوا بليلة القدر† | S337025@19:35 |
| 13244 | أبو عبد الله أحمد بن محمد الأعرج, المعروف بنقيب قم† | S342179@23:569 |
| 13244 | إتحاف السادة المتقين | S340479@22:220 |
| 13244 | الأنوار القدسية | S337076@19:58 |
| 13244 | التذكرة لابن الجوزي | S342123@23:541 |
| 13244 | الفضائل لابن شاذان | S334110@11:261 |
| 13244 | المجدي في أنساب الطالبيين | S339029@20:926 |
| 13244 | بسم الله الرحمن الرحيم عوالم العلوم | S335612@17:3 |
| 13244 | بعض مؤلفات المتأخرين | S336229@17:593 |
| 13244 | جمهرة أنساب العرب | S337528@19:340 |
| 13244 | مسند أحمد | S334150@11:282 |
| 16007 | NOT_RETRIEVED | S208030@1:367 · S208041@1:376 · S208033@1:369 · S207508@1:114 |
| 16028 | NOT_RETRIEVED | S294716@5:427 · S294687@5:371 · S292568@1:69 · S293554@3:197 · S292537@1:13+bihar-11144 · S294464@5:162 · S293350@2:446 · S294463@5:161 |
| 27083 | NOT_RETRIEVED | S295739@1:8 · S295741@1:21 |
| 71405 | 11005† | S315920@5:7 · S316083@5:54 |
| 71405 | 11015, الغيبة | S316753@5:196+S182997,S245184 |
| 71405 | 12008† | S316061@5:45 |
| 71405 | 15136 | S314701@4:58 |
| 71405 | 16066† | S311427@2:258 |
| 71405 | 27186 | S317106@5:258 · S316262@5:99 |
| 71405 | 71546† | S314733@4:71 |
| 71405 | NOT_RETRIEVED | S315684@4:374 · S308734@1:27+S157746 · S317037@5:245 · S310779@2:99 · S316347@5:117 · S317270@5:325 · S310886@2:129 · S317092@5:255 · S317025@5:242 · S316878@5:216 · S311316@2:234 · S317093@5:256 · S317040@5:246 · S316008@5:34 · S317284@5:330 · S316936@5:228 · S316980@5:235 · S316751@5:195 · S316405@5:130 · S316269@5:100 · S316938@5:228 |
| 71405 | أخرج الترمذي | S313849@3:394 |
| 71405 | تفسير قوله تعالى† | S311119@2:191 |
| 71405 | ذكر المهدي الحديث الثالث† | S317138@5:279 |
| 71405 | سئل 6† | S311723@2:326 |
| 71405 | علي† | S313650@3:314 |
| 71405 | ها 7 بعد آبائه† | S315737@4:399 |
| 71660 | 10083† | S289982@25:697+S320082,bihar-48943 |
| 71660 | 10083, 11021 | S276682@12:45 |
| 71660 | 11005? | S266101@2:402 · S288638@23:1388 |
| 71660 | 11021 | S288741@23:1434 · S288965@24:152 · S286968@22:605 |
| 71660 | NOT_RETRIEVED | S270585@7:5+S266846,S265674,S275539,S276640,S290519,S285894,S288743,S289654,S274293,S279862 |
| 71664 | 10083, 11002 | S323660@3:158 |
| 71664 | 12008 | S328087@4:602+bihar-28517,S337715 |
| 71664 | 12013† | S321469@2:382 · S323396@3:71 |
| 71664 | 12015 | S328920@4:885 |
| 71664 | 12023 | S321140@2:299+S194817 |
| 71664 | 12023† | S319182@1:534 |
| 71664 | ابن بابويه† | S328981@5:23 |
| 71664 | طب الأئمة, كتاب طب الأئمة | S329533@5:182+bihar-47164 |
| 71860 | 10083 | bihar-46054@99:62 · bihar-45847@98:144 |
| 71860 | 10112 | bihar-48955@101:336+S189941 |
| 71860 | 10267 | bihar-39185@83:235 · bihar-40113@87:44 |
| 71860 | 10267, 10083, 11021 | bihar-40379@88:293 |
| 71860 | 10412 | bihar-22220@51:380 · bihar-15078@34:423 · bihar-20527@47:334 · bihar-41115@90:186 |
| 71860 | 10412† | bihar-46059@99:83 · bihar-15080@34:424 · bihar-15087@34:429 · bihar-15084@34:427 · bihar-15085@34:428 · bihar-15086@34:429 · bihar-15081@34:425 · bihar-15088@34:430 · bihar-15079@34:424 · bihar-15083@34:427 · bihar-15082@34:426 |
| 71860 | 10414† | bihar-4067@9:15 · bihar-4068@9:55 |
| 71860 | 10419 | bihar-2036@4:313 |
| 71860 | 10419† | bihar-14297@32:508 · bihar-14928@34:239 · bihar-14707@33:471 |
| 71860 | 11002† | bihar-49416@104:143 |
| 71860 | 11005† | bihar-46069@99:146 · bihar-8690@22:28 · bihar-6978@16:190 · bihar-24220@56:337 |
| 71860 | 11013 | bihar-32859@72:197 |
| 71860 | 11013† | bihar-1995@4:212 |
| 71860 | 12008 | bihar-13820@31:652 |
| 71860 | 12013 | bihar-4823@11:252 · bihar-23105@53:146 |
| 71860 | 12013† | bihar-49281@102:21 · bihar-49287@102:67 |
| 71860 | 12015 | bihar-1556@3:253 · bihar-13780@31:635 · bihar-4198@9:227 · bihar-5152@12:93+bihar-15750 |
| 71860 | 12015† | bihar-4350@10:162 · bihar-4217@9:236 |
| 71860 | 12538† | bihar-49186@101:398 |
| 71860 | 14032, 10107† | bihar-13227@29:402 |
| 71860 | 15033† | bihar-19223@44:324 |
| 71860 | 15046 | bihar-4354@10:194 |
| 71860 | 15052 | bihar-20804@48:67 |
| 71860 | 15052† | bihar-22119@51:179 · bihar-23131@53:298 · bihar-14938@34:267 · bihar-23156@53:343 |
| 71860 | 15078 | bihar-22008@51:105 |
| 71860 | 15084 | bihar-22212@51:354 · bihar-22209@51:350 · bihar-22216@51:362 · bihar-21660@50:220 · bihar-22208@51:349 · bihar-21688@50:241 · bihar-21458@50:20 · bihar-36127@76:159+bihar-27802 |
| 71860 | 15101 | bihar-18453@42:316 |
| 71860 | 15220 | bihar-22455@52:158 |
| 71860 | 15339 | bihar-49557@108:251 |
| 71860 | 15339† | bihar-49558@108:267 |
| 71860 | 16066 | bihar-17029@39:44 · bihar-24861@58:250 · bihar-21657@50:216 · bihar-18065@41:244 · bihar-18891@43:343 · bihar-17862@41:32 · bihar-21619@50:172 |
| 71860 | 27033 | bihar-35732@75:378 |
| 71860 | 27035 | bihar-14078@32:236 · bihar-21000@48:283 |
| 71860 | 27045 | bihar-22206@51:342+bihar-22232 |
| 71860 | 27045† | bihar-22289@52:70 |
| 71860 | 27045, 14032 | bihar-15997@36:193 |
| 71860 | 27049 | bihar-24062@56:143 · bihar-26471@63:50 · bihar-15066@34:414 · bihar-33871@73:143 · bihar-15089@34:431 |
| 71860 | 27049† | bihar-15103@34:440 · bihar-15095@34:434 · bihar-15104@34:442 · bihar-15106@34:443 · bihar-15102@34:439 · bihar-15098@34:436 · bihar-15067@34:415 · bihar-15092@34:433 · bihar-15108@34:444 · bihar-15090@34:432 · bihar-15099@34:437 · bihar-15094@34:434 · bihar-15107@34:444 · bihar-15096@34:435 · bihar-15091@34:433 · bihar-15105@34:443 · bihar-15100@34:438 · bihar-15097@34:436 · bihar-15068@34:416 · bihar-15093@34:434 · bihar-15101@34:438 |
| 71860 | 27725 | bihar-3607@8:39 · bihar-40809@89:231+bihar-41822 · bihar-15036@34:362 |
| 71860 | 27725† | bihar-15037@34:362 · bihar-15043@34:399 · bihar-15041@34:397 · bihar-15042@34:398 · bihar-15039@34:397 · bihar-16337@37:46 · bihar-15038@34:396 · bihar-15044@34:400 · bihar-15040@34:397 |
| 71860 | 27788† | bihar-45904@98:262 · bihar-45927@98:357 |
| 71860 | 71423 | bihar-21786@50:335 · bihar-10666@24:166 |
| 71860 | 71423† | bihar-43308@95:351 |
| 71860 | 71542 | bihar-36760@77:300 |
| 71860 | 71542† | bihar-26176@62:195 |
| 71860 | 71551 | bihar-39360@84:90 · bihar-38935@82:324 |
| 71860 | 71561 | bihar-41234@90:223 · bihar-21773@50:312 · bihar-21665@50:224 |
| 71860 | 71576† | bihar-13350@30:117 |
| 71860 | 71860 | bihar-37289@78:299+S170634,S224998 |
| 71860 | 86666 | bihar-10924@24:276+bihar-3335 · bihar-22468@52:187 · bihar-10478@24:91 · bihar-10065@23:325 |
| 71860 | 86827 | bihar-24418@57:155 · bihar-45014@97:141 |
| 71860 | 86827? | bihar-46097@99:268 |
| 71860 | 86840 | bihar-19629@46:99+S336553,S336567 · bihar-18763@43:254 · bihar-18983@44:136 · bihar-21679@50:236 · bihar-21297@49:221 · bihar-21840@51:23 · bihar-21851@51:31 |
| 71860 | ab:6590 | bihar-15069@34:417 · bihar-15060@34:411 · bihar-15109@34:445 · bihar-15045@34:401 · bihar-15071@34:419 |
| 71860 | ab:6590† | bihar-15049@34:403 · bihar-15050@34:405 · bihar-15053@34:407 · bihar-15118@34:449 · bihar-15112@34:446 · bihar-15072@34:419 · bihar-15064@34:412 · bihar-15055@34:409 · bihar-15117@34:448 · bihar-15115@34:447 · bihar-15073@34:420 · bihar-15052@34:407 · bihar-15056@34:410 · bihar-15070@34:418 · bihar-15124@34:452 · bihar-15123@34:452 · bihar-15110@34:445 · bihar-15047@34:401 · bihar-15057@34:410 · bihar-15116@34:448 · bihar-15111@34:446 · bihar-15048@34:402 · bihar-15061@34:411 · bihar-15062@34:412 · bihar-15114@34:447 · bihar-15077@34:422 · bihar-15058@34:410 · bihar-15046@34:401 · bihar-15063@34:412 · bihar-15075@34:421 · bihar-15051@34:407 · bihar-15054@34:408 · bihar-15120@34:450 · bihar-15119@34:449 · bihar-15074@34:420 · bihar-15113@34:447 · bihar-15121@34:451 · bihar-15076@34:421 · bihar-15122@34:451 |
| 71860 | أمان الأخطار | bihar-28881@66:285 |
| 71860 | الأمالي | bihar-24845@58:234 |
| 71860 | الانفال | bihar-8147@19:136 |
| 71860 | البلد الأمين | bihar-46082@99:253 |
| 71860 | الدروس | bihar-21787@50:335 |
| 71860 | الروضات | bihar-49288@102:97 |
| 71860 | الروضة, الفضائل | bihar-17761@40:281 |
| 71860 | الطب† | bihar-25052@59:123+S249005 |
| 71860 | الطب, طب الأئمة | bihar-25313@59:245+S189458,S261752 |
| 71860 | الطعن العاشر† | bihar-13528@30:700 |
| 71860 | العدد القوية | bihar-19707@46:155 |
| 71860 | العدد القوية† | bihar-6844@15:385 |
| 71860 | الفضائل† | bihar-15334@35:274 |
| 71860 | الفضائل, الروضة | bihar-16141@36:296 |
| 71860 | الكشي | bihar-39150@83:207+S174445,S229863 |
| 71860 | المسكن | bihar-37526@79:119 · bihar-37528@79:121 · bihar-37556@79:142 |
| 71860 | المقابس† | bihar-49394@102:270 |
| 71860 | الناسوت | bihar-4075@9:81 |
| 71860 | الهداية | bihar-48139@101:126 |
| 71860 | تاريخ قم | bihar-21778@50:323 |
| 71860 | جمال الأسبوع | bihar-40194@87:331 |
| 71860 | جمال الأسبوع, 11015 | bihar-40094@86:371+S175306,S231091 |
| 71860 | حديثا ٢٠٢ تفسير الآيات, وأقوال حول كلمة | bihar-49556@108:87 |
| 71860 | حديثا ٢٥٤ تفسير قوله عز وجل† | bihar-49582@110:44 |
| 71860 | حياة الحيوان | bihar-25941@61:273 |
| 71860 | رجال الكشي | bihar-20910@48:195+S339905 · bihar-20990@48:269+S340047 · bihar-28703@66:7 · bihar-11496@25:316+S263954 |
| 71860 | رجال الكشي† | bihar-9149@22:390 |
| 71860 | رجال النجاشي | bihar-21630@50:186 |
| 71860 | رسالة في إجازة† | bihar-49389@102:219 |
| 71860 | رواه أبو جعفر الطوسي وغيره | bihar-15065@34:413 |
| 71860 | رواه الشريف الرضي في المختار | bihar-14862@34:116 · bihar-14806@33:594 |
| 71860 | رواه مع ما بعده الثقفي في الحديث† | bihar-15035@34:357 |
| 71860 | صفوة الصفات للكفعمي | bihar-5872@13:371 |
| 71860 | طب الأئمة | bihar-41788@92:51 |
| 71860 | طب الأئمة, 11025 | bihar-24907@59:64+S261712 |
| 71860 | عيون المعجزات | bihar-21791@50:335 · bihar-21542@50:98 |
| 71860 | فرحة الغري | bihar-45214@97:281 |
| 71860 | قبس المصباح | bihar-41543@91:23 |
| 71860 | قلت | bihar-6677@15:26 · bihar-4070@9:68 |
| 71860 | كشف اليقين | bihar-18057@41:235 · bihar-16560@37:299 |
| 71860 | كنز الكراجكي | bihar-7748@18:102 |
| 71860 | مروج الذهب | bihar-21774@50:315 · bihar-21792@50:336 |
| 71860 | هاتف† | bihar-49552@107:31 |
| 71860 | ولا تعملون للآخرة وأنتم لاترزقون فيهاإلا بالعمل† | bihar-551@2:39 |
| 86666 | NOT_RETRIEVED | S364505@1:25 · S364522@1:43 · S365022@1:432 |
| 86805 | 15224 | S215458@1:27 |
| 86805 | 16054† | S215827@1:297+S340572,S342284 |
| 86805 | 27045† | S215821@1:290 |
| 86805 | الكتاب† | S215858@1:317 |

### N · 597 candidate groups

| Head book | Source labels exactly as parsed | Heads and other member IDs |
| --- | --- | --- |
| 10565 | 10083, 11002, 11021 | S227149@4:310 |
| 10565 | 10107, 10050 | S257614@21:237 |
| 10565 | 11013 | S259573@22:362 |
| 10565 | 11015 | S231571@6:380 |
| 10565 | 11025 | S259571@22:360 · S221668@1:264 |
| 10565 | 71576? | S245884@15:215 |
| 10565 | منية المريد† | S259569@22:359 |
| 11015 | 10050† | S191644@18:265 |
| 11015 | 11015, ab:2975 | S179779@9:266+S238907 · S186744@15:154+S258081 |
| 11015 | 11015, الحسين بن حمدان الحضيني في كتابه | S183009@12:285+S245178 |
| 11025 | 11005† | S165747@26:223 |
| 11025 | 11025 | S138805@5:58+S249671 |
| 11025 | 27045† | S154327@16:245 |
| 12024 | 12023 | S204876@5:590 |
| 13244 | 11005† | S335760@17:73 |
| 13244 | 12008 | S337820@20:29 · S340868@23:32 |
| 13244 | 12023 | S337829@20:31 · S340877@23:34 |
| 13244 | 14032 | S339498@21:59 |
| 13244 | 15052? | S341527@23:310 |
| 13244 | 15220 | S337833@20:32 · S340881@23:35 |
| 13244 | 16054 | S335766@17:74 · S340871@23:33 · S337823@20:30 · S340878@23:34 |
| 13244 | 16054† | S340899@23:39+S337851 |
| 13244 | 16054†? | S335765@17:74 |
| 13244 | 16066 | S340904@23:40+S337856 · S337824@20:30 |
| 13244 | 27045 | S340892@23:37 · S340869@23:32 · S340883@23:35 |
| 13244 | 71659? | S340866@23:32 · S337818@20:29 |
| 13244 | 86423 | S341114@23:97 · S339508@21:64 |
| 13244 | 86666 | S337855@20:36+S340903 |
| 13244 | ab:2975 | S340377@22:165 · S339625@21:151 |
| 13244 | آمنوا بليلة القدر? | S337023@19:35 |
| 13244 | آمنوا بليلة القدر† | S337029@19:36 · S337026@19:35 · S337025@19:35 · S337028@19:36 |
| 13244 | أسنى المطالب | S334914@11:877 |
| 13244 | إبراهيم | S337037@19:37 |
| 13244 | الأعراف | S337034@19:36 · S337033@19:36 |
| 13244 | البرهان في تفسير القرآن | S340887@23:36 |
| 13244 | التوبة | S337036@19:37 |
| 13244 | الحج | S337039@19:37 |
| 13244 | الزخرف | S337047@19:38 |
| 13244 | السجدة | S337043@19:37 |
| 13244 | الفجر | S337048@19:38 |
| 13244 | القدر, إلزام الناصب | S337050@19:38+S337858,S340906 |
| 13244 | المحمود فعاله, محمد, يموت موتا, بالحكمة ناطق, مظهر كل معجزة و سراج الامة, يموت موتا بأرض طيبة? | S336969@19:29 |
| 13244 | النص من الأنبياء المتقدمين و الكتب المتقدمة, ووو و إتماما للفائدة, سنورد هنا مقاطعا منها | S336939@19:26 |
| 13244 | النور, البرهان في تفسير القرآن | S337839@20:33+S337040 |
| 13244 | بعض تأليفات أصحابنا | S339102@20:1007 |
| 13244 | دعاء† | S341047@23:60 |
| 13244 | رأيت النبي اثني عشر اسما مكتوبا بالنور, فهم | S336942@19:26 |
| 13244 | رأيت النبي اثني عشر اسما مكتوبا بالنور, فهم† | S336943@19:26 |
| 13244 | سيد العابدين ذي الثفنات علي? | S337000@19:33 |
| 13244 | سيد العابدين ذي الثفنات علي† | S337003@19:33 · S337002@19:33 · S337004@19:33 |
| 13244 | علي ابني, بعده محمد ابنه? | S337005@19:33 |
| 13244 | علي ابني, بعده محمد ابنه† | S337010@19:34 · S337007@19:33 |
| 13244 | عوالم الإمام موسى بن جعفر | S338944@20:691 |
| 13244 | فقال عز و جل | S336948@19:27 |
| 13244 | فقال عز و جل† | S336951@19:27 · S336949@19:27 |
| 13244 | فقال علي | S336967@19:29 |
| 13244 | فقال علي† | S336978@19:30 · S336968@19:29 · S336974@19:30 · S336979@19:31 · S336984@19:31 · S336975@19:30 · S336982@19:31 |
| 13244 | فقلت ابن عباس | S336986@19:32 |
| 13244 | فقلت ابن عباس† | S336993@19:32 · S336992@19:32 · S336991@19:32 |
| 13244 | فكان في صحيفته مكتوب† | S336966@19:29 · S336964@19:29 · S336963@19:29 |
| 13244 | فكان في صحيفته مكتوب†? | S336965@19:29 |
| 13244 | فهم | S336944@19:26+S336945 |
| 13244 | فهم† | S336947@19:26 · S336946@19:26 |
| 13244 | فوجد فيه† | S336959@19:28 |
| 13244 | كتاب المسلسلات† | S339861@21:353 |
| 13244 | محمد الباقر لعلمي, المعدن لحكمتي سيهلك المرتابون في جعفر, الراد عليه كالراد علي, حق القول مني لأكرمن مثوى جعفر? | S336961@19:28 |
| 13244 | محمد بن علي? | S337020@19:35 |
| 13244 | محمد بن علي† | S337022@19:35 · S337021@19:35 |
| 13244 | منا اثنا عشر محدثا? | S337012@19:34 |
| 13244 | منا اثنا عشر محدثا† | S337019@19:34 · S337015@19:34 · S337016@19:34 · S337013@19:34 · S337018@19:34 · S337014@19:34 |
| 13244 | نظم درر السمطين | S334990@11:897 |
| 16007 | NOT_RETRIEVED | S207871@1:310 |
| 16028 | 27725, 86840 | S293753@3:363+S293755,bihar-19827,bihar-19820,S337072 |
| 16028 | NOT_RETRIEVED | S294687@5:371 · S293553@3:187 · S293073@2:123 · S294392@5:45 · S293270@2:335 · S294437@5:121 · S294274@4:491 · S294309@4:519 |
| 71405 | 10107 | S309184@1:186 |
| 71405 | 10419 | S313377@3:271+S216212,S216176 |
| 71405 | 10419† | S313399@3:275 · S313409@3:277 · S313407@3:277 · S313406@3:276 · S313405@3:276 |
| 71405 | 11005 | S315798@4:416 |
| 71405 | 11005† | S315712@4:388 · S315805@4:417 · S314520@4:11 · S315200@4:219 · S315931@5:9 · S315914@5:5 · S315700@4:385 · S314603@4:33 · S314703@4:59 · S314704@4:59 · S316092@5:56 · S314899@4:130 · S314507@4:6 · S315918@5:6 · S315690@4:383 · S316083@5:54 · S315204@4:220 |
| 71405 | 12008† | S314281@3:517 · S316070@5:51 |
| 71405 | 12013† | S312572@3:129 · S312552@3:126 · S312557@3:127 · S312551@3:126 |
| 71405 | 14032, الرجال | S315437@4:294+S294291,bihar-21031,S340165 |
| 71405 | 15033 | S309174@1:182 |
| 71405 | 15078 | S313308@3:260+bihar-16469,S215957,S215938 |
| 71405 | 15078, العمدة | S313470@3:288+bihar-16470,S215958,S216167 |
| 71405 | 15084 | S316094@5:56 |
| 71405 | 15136 | S314701@4:58 · S316074@5:52 · S315913@5:4 |
| 71405 | 15220 | S315801@4:416 |
| 71405 | 16066† | S311434@2:260+S316887 · S311436@2:262 · S311435@2:260 · S311440@2:262 · S311441@2:262 · S311437@2:262 · S311438@2:262 · S311439@2:262 |
| 71405 | 27035 | S315919@5:7 |
| 71405 | 27170 | S313408@3:277+bihar-16503,S216282,S216281,S216280 · S312828@3:178+bihar-16454,S216077 |
| 71405 | 71546† | S312593@3:132 |
| 71405 | 86840 | S313080@3:220+bihar-16915,bihar-16963 |
| 71405 | 86840† | S311479@2:271 |
| 71405 | NOT_RETRIEVED | S309170@1:174 · S315479@4:304 · S313188@3:238 · S311096@2:187 · S311346@2:241 · S313062@3:216 · S310773@2:96 · S312701@3:154 · S312762@3:166 · S313473@3:288 · S312961@3:198 · S312975@3:200 · S313057@3:213 · S311354@2:244 · S316878@5:216 · S313242@3:250 · S313231@3:248 · S311316@2:234 · S313359@3:268 · S312903@3:188 · S314329@3:528 · S313234@3:248 · S311651@2:309 · S313039@3:209 · S316888@5:220 · S313358@3:268 · S312253@3:49 · S312788@3:171 · S309598@1:343 · S312882@3:185 · S311390@2:252 · S312530@3:120 · S312652@3:144+bihar-13782,bihar-16434,S196324 · S312625@3:138 · S316754@5:196 · S313219@3:245 · S313597@3:307 · S313357@3:267 · S314432@3:549 · S313123@3:226 · S312948@3:195 · S313244@3:250 · S316342@5:116 · S313290@3:257 · S311635@2:306 · S312296@3:57 · S312544@3:124 · S312868@3:183 · S313223@3:246 · S313167@3:234 · S312855@3:182 · S313069@3:218 · S312241@3:47 · S313220@3:245 · S313302@3:259 · S313218@3:245 · S313164@3:233 · S313354@3:267 · S312798@3:173 · S314534@4:14 · S312539@3:123 · S316135@5:65 · S311358@2:244 · S313258@3:253 · S313271@3:255 · S313344@3:266 · S313239@3:250 · S316120@5:61 · S315457@4:299+S339955 · S313081@3:220 · S312852@3:181 · S313189@3:239 · S313215@3:244 · S313029@3:208 · S312778@3:170 · S311678@2:316 · S313346@3:266 · S313277@3:255 · S315244@4:231 · S316106@5:59 · S312061@3:3 · S313353@3:267 · S313307@3:260 · S313267@3:254 |
| 71405 | NOT_RETRIEVED? | S313130@3:226 · S312908@3:189 |
| 71405 | الثعلبي في تفسيره مسندة† | S313518@3:299 |
| 71405 | الرجال | S315688@4:383 |
| 71405 | العرش مكتوبا† | S313014@3:205 |
| 71405 | النصوص على الأئمة† | S309187@1:187 |
| 71405 | بعضها† | S313483@3:291 · S313488@3:292 · S313500@3:295 |
| 71405 | تفسير قوله تعالى | S316890@5:220 |
| 71405 | تفسير قوله تعالى† | S316891@5:221 |
| 71405 | حلية الأولياء† | S313381@3:272 |
| 71405 | ذي الثدية† | S313529@3:300 · S313532@3:301 |
| 71405 | رجال الكشي | S315237@4:229+bihar-20720,S339474 · S313163@3:233+bihar-18037 |
| 71405 | علي† | S313650@3:314 |
| 71405 | فرائد السمطين | S313352@3:267+S216130 |
| 71405 | كتاب الولاية لابن عقدة | S313048@3:211+S216135 |
| 71405 | ها أيضا† | S313459@3:286+S313497,S215985 · S313461@3:287 · S313454@3:286 · S313452@3:286 · S313449@3:285 |
| 71660 | 11005 | S290627@26:376+bihar-8332,S193788 |
| 71660 | 11005? | S265996@2:332 |
| 71664 | 12023 | S330609@5:485+S204070,S195976 |
| 71664 | 16066† | S320299@2:78 |
| 71664 | السيد الرضي في كتاب المناقب | S320929@2:226 |
| 71664 | الكشكول | S321869@2:492 |
| 71664 | تذكرة الخواص, كتاب الغدير | S320942@2:244+S216286,S216100 |
| 71664 | طرائفه† | S320943@2:245 |
| 71860 | 10083 | bihar-19818@46:223 |
| 71860 | 10107 | bihar-43838@96:144 |
| 71860 | 10107† | bihar-11608@26:1 |
| 71860 | 10412 | bihar-16484@37:219 · bihar-19738@46:179 |
| 71860 | 10419 | bihar-6839@15:361 |
| 71860 | 10419† | bihar-14972@34:286 · bihar-13986@32:140 |
| 71860 | 11001 | bihar-19996@46:340 · bihar-20000@46:343 · bihar-19863@46:241 |
| 71860 | 11001? | bihar-19824@46:226 |
| 71860 | 11005 | bihar-20005@46:349 · bihar-19990@46:335 · bihar-7401@17:142 · bihar-20009@46:353 · bihar-19808@46:220 · bihar-19946@46:299 · bihar-19945@46:299 · bihar-19949@46:300 · bihar-19780@46:207 · bihar-19940@46:298 · bihar-19942@46:298 · bihar-19799@46:217 · bihar-19807@46:220 · bihar-19777@46:205 · bihar-19947@46:299 · bihar-19938@46:297 · bihar-15196@35:78 · bihar-19941@46:298 |
| 71860 | 11005† | bihar-40501@89:40 · bihar-20029@46:370 · bihar-20026@46:369 · bihar-20028@46:369 · bihar-20027@46:369 |
| 71860 | 11015 | bihar-16479@37:197+S216207,S215978,S216175,S215980 |
| 71860 | 12013 | bihar-13431@30:219 · bihar-19983@46:332 · bihar-19754@46:191 |
| 71860 | 12015 | bihar-13780@31:635 |
| 71860 | 12015† | bihar-13124@28:337 |
| 71860 | 14032 | bihar-19728@46:175 · bihar-19732@46:177 |
| 71860 | 14032† | bihar-12501@27:80 |
| 71860 | 15052 | bihar-19907@46:274 · bihar-14561@33:326 · bihar-19748@46:184 · bihar-19884@46:254 · bihar-19749@46:185 · bihar-19902@46:270 |
| 71860 | 15052? | bihar-19900@46:269 · bihar-19865@46:242 |
| 71860 | 15052† | bihar-22119@51:179 · bihar-23131@53:298 · bihar-22118@51:178 · bihar-23156@53:343 · bihar-19871@46:247 |
| 71860 | 15078 | bihar-22008@51:105 |
| 71860 | 15084 | bihar-22212@51:354 · bihar-21693@50:243 · bihar-22208@51:349 · bihar-21688@50:241 |
| 71860 | 15084† | bihar-19747@46:183 |
| 71860 | 15101 | bihar-19934@46:294 |
| 71860 | 15136 | bihar-19842@46:234 · bihar-19854@46:237 · bihar-19789@46:213 · bihar-19849@46:236 · bihar-19843@46:235 · bihar-19857@46:238 · bihar-11705@26:50 |
| 71860 | 15139 | bihar-2159@5:68 |
| 71860 | 15220 | bihar-22760@52:329 · bihar-16006@36:210+S215492,S340929,S337881 · bihar-22521@52:214 |
| 71860 | 15249 | bihar-19755@46:191 |
| 71860 | 15257? | bihar-19810@46:221 |
| 71860 | 16054? | bihar-22104@51:159 |
| 71860 | 16054† | bihar-22102@51:158 |
| 71860 | 16066 | bihar-17029@39:44 · bihar-16876@38:201 · bihar-18034@41:206 · bihar-19895@46:262 · bihar-19935@46:294 · bihar-20344@47:131+S338615 · bihar-17011@39:27 · bihar-19891@46:257 · bihar-21437@50:8 · bihar-19995@46:339 · bihar-20464@47:253+S339012 · bihar-20011@46:355 · bihar-16975@38:338 · bihar-19924@46:289 · bihar-19796@46:215 · bihar-20003@46:345 · bihar-19922@46:288 · bihar-19873@46:247 · bihar-19920@46:288 · bihar-19844@46:235 |
| 71860 | 16066? | bihar-19850@46:236 · bihar-19972@46:327 · bihar-19906@46:274 · bihar-19848@46:236 · bihar-19861@46:240 · bihar-19768@46:198 |
| 71860 | 16066† | bihar-15177@35:58 · bihar-19968@46:319 |
| 71860 | 16066, 11012 | bihar-19797@46:216+bihar-19798 |
| 71860 | 16066, 86840 | bihar-19859@46:239+bihar-19856 |
| 71860 | 16066, ابن عباس | bihar-16436@37:156+S216013 |
| 71860 | 16066, تفسير الثعلبي | bihar-16435@37:155+S216049 |
| 71860 | 27025† | bihar-19966@46:317 |
| 71860 | 27035 | bihar-22282@52:60 |
| 71860 | 27035† | bihar-19751@46:186 |
| 71860 | 27041 | bihar-39843@86:26 |
| 71860 | 27045 | bihar-22116@51:161 · bihar-22108@51:160 · bihar-22092@51:155 · bihar-22089@51:152 · bihar-22083@51:151 |
| 71860 | 27045, 14032 | bihar-15997@36:193 · bihar-16000@36:201 |
| 71860 | 27046† | bihar-19913@46:285 |
| 71860 | 27170 | bihar-15717@36:30 |
| 71860 | 27186 | bihar-19897@46:268 · bihar-19832@46:229 |
| 71860 | 27186? | bihar-19834@46:230 |
| 71860 | 27725 | bihar-19772@46:201 · bihar-16513@37:256 · bihar-19987@46:334 |
| 71860 | 27725† | bihar-17564@40:75 · bihar-15250@35:185 |
| 71860 | 71423† | bihar-45225@97:359+S216091,S216158 |
| 71860 | 86666† | bihar-15938@36:157 |
| 71860 | 86840 | bihar-18846@43:301 · bihar-15861@36:116 · bihar-14394@33:51 · bihar-21751@50:290 · bihar-19802@46:218 · bihar-20012@46:356 · bihar-19899@46:269 · bihar-19815@46:222 · bihar-19801@46:217 · bihar-20021@46:366 · bihar-19788@46:213 · bihar-19813@46:222 |
| 71860 | 86840? | bihar-19847@46:236 |
| 71860 | NOT_RETRIEVED | bihar-47234@100:311+S186177,S256884 |
| 71860 | البلد الأمين | bihar-41630@91:99 |
| 71860 | الروضة | bihar-13580@31:360 · bihar-17577@40:121 · bihar-18334@42:155 |
| 71860 | الروضة, الفضائل | bihar-16704@38:51 |
| 71860 | الروضة, الفضائل, الصافات, الفضائل لابن شاذان, فضائل ابن شاذان, كتاب الروضة في الفضائل و فضائل شاذان | bihar-16009@36:213+S215502,S337848,S340896,S340934,S337886,S337045,S336962 |
| 71860 | الصف | bihar-7281@16:407 |
| 71860 | العدد† | bihar-41637@91:153 |
| 71860 | العدد القوية | bihar-13288@29:558 · bihar-19970@46:321 |
| 71860 | العدد القوية† | bihar-6844@15:385 |
| 71860 | العمدة | bihar-16467@37:184+S215933 · bihar-16478@37:196+S215975,S216174,S215976 |
| 71860 | العمدة† | bihar-16532@37:264 · bihar-16523@37:261 · bihar-16529@37:263 · bihar-16535@37:266 · bihar-16526@37:262 |
| 71860 | العمدة, فضائل أحمد بن حنبل | bihar-16473@37:190+S215968,S215966,S216192,S216183,S215967 |
| 71860 | الفضائل | bihar-15212@35:99 |
| 71860 | الفضائل† | bihar-15334@35:274 |
| 71860 | الفضائل, 11015 | bihar-41536@91:20+S174656,S246000 |
| 71860 | الفضائل, الروضة | bihar-16140@36:294 · bihar-18333@42:155 |
| 71860 | الفضائل, الروضة, كتاب الروضة في الفضائل, فضائل شاذان | bihar-16008@36:212+S215505,S337888,S340936 |
| 71860 | الكتاب العتيق الغروي† | bihar-42160@92:416 |
| 71860 | المفجع | bihar-17031@39:77 |
| 71860 | المقابس† | bihar-49394@102:270 |
| 71860 | الهداية† | bihar-48140@101:126 |
| 71860 | تاريخ قم | bihar-21007@48:290 |
| 71860 | رجال الكشي | bihar-19905@46:272 · bihar-19762@46:194 · bihar-20645@47:405+S339289 · bihar-20993@48:272+S340050 · bihar-19767@46:197 · bihar-21069@49:27+S340159 · bihar-19758@46:193 · bihar-19904@46:271 · bihar-19766@46:197 · bihar-20985@48:265+S340017 · bihar-19764@46:196 · bihar-19765@46:196 · bihar-19760@46:194 · bihar-19761@46:194 · bihar-19759@46:194 · bihar-19853@46:237 · bihar-19825@46:226 · bihar-19804@46:219 |
| 71860 | رجال الكشي? | bihar-19829@46:228 |
| 71860 | رجال الكشي† | bihar-19763@46:195 · bihar-19830@46:229 |
| 71860 | قلت | bihar-6677@15:26 |
| 71860 | كشف اليقين | bihar-17478@40:15 · bihar-16574@37:304 · bihar-13426@30:213 · bihar-16499@37:233+S215998 |
| 71860 | كنزالكراجكى† | bihar-4397@10:249 |
| 71860 | مصباح الأنوار, 71860 | bihar-46772@100:184+S185000,S253842,S335365 |
| 71860 | مصباح الكفعمي | bihar-19782@46:208 |
| 71860 | مصباح الكفعمي† | bihar-19783@46:208 |
| 71860 | نجم | bihar-20877@48:145+S339762 |
| 71860 | هاتف† | bihar-49552@107:31 |
| 71860 | والعمدة | bihar-16432@37:149 |
| 71860 | ويقول | bihar-22924@53:25 |
| 71860 | يفه, 15078 | bihar-16468@37:185+S215934,S216206 |
| 86666 | 86666 | S365069@1:466+S327844,bihar-10247 · S365435@1:686+S312779,S330492,bihar-15952 · S365412@1:674+S330373,bihar-15716 |
| 86666 | 86666, 12015, كنز الكراجكي | S365066@1:463+S327818,S327817,bihar-13817,bihar-16441,S216035,S216034 |
| 86666 | 86666, كنز الكراجكي | S365438@1:688+S312780,S330523,bihar-13452,bihar-16485,S216078 |
| 86666 | NOT_RETRIEVED | S364583@1:113 · S364940@1:389 · S365220@1:553+S328917 · S364623@1:161 · S364616@1:151 · S364612@1:148 · S364597@1:134 |
| 86805 | 10419 | S216223@2:262 · S216239@2:276 |
| 86805 | 11015 | S215945@2:84 · S215952@2:87 |
| 86805 | 11015† | S215946@2:84 |
| 86805 | 14032† | S215486@1:53+S215508,S215510,S215512 |
| 86805 | 14032†? | S215494@1:63 |
| 86805 | 15078 | S215948@2:85 |
| 86805 | 15078† | S215504@1:77 |
| 86805 | 15078†? | S215935@2:77 |
| 86805 | 15224 | S215458@1:27 |
| 86805 | 16054 | S215953@2:88 |
| 86805 | 27045† | S215822@1:292 |
| 86805 | 27725† | S215880@2:47 |
| 86805 | أخبار أصفهان | S216200@2:251 |
| 86805 | أخرج الحافظ أبو العباس بن عقدة | S216228@2:266 |
| 86805 | أرجح المطالب | S216170@2:238 · S215947@2:85 · S216204@2:252 |
| 86805 | إنسان العيون | S215943@2:83 |
| 86805 | اسد الغابة | S216169@2:238 · S216201@2:251 · S216185@2:244 · S216211@2:254 |
| 86805 | الأربعين في مناقب أمير المؤمنين | S216193@2:246 |
| 86805 | الإصابة | S216210@2:254 |
| 86805 | الإمامة و السياسة | S216237@2:274 |
| 86805 | الاعتقاد | S216220@2:259 |
| 86805 | البداية و النهاية | S216014@2:116 |
| 86805 | الجرح و التعديل | S215917@2:71 |
| 86805 | الحاوي للفتاوي | S216132@2:205 |
| 86805 | الخصائص | S216187@2:244 |
| 86805 | الخصائص للنسائي† | S216182@2:243 |
| 86805 | الدر المنثور† | S215963@2:91 |
| 86805 | الروض الأزهر | S216250@2:283 |
| 86805 | الروض الأزهر†? | S216251@2:284 |
| 86805 | الشرف المؤبد | S216188@2:245 |
| 86805 | الصراط المستقيم† | S216024@2:120 |
| 86805 | العقد الفريد | S216244@2:279 |
| 86805 | الكتاب† | S215858@1:317 |
| 86805 | الكنى و الأسماء | S216198@2:250 |
| 86805 | المائدة, 15224 | S215436@1:14+S337032 |
| 86805 | المعتصر من المختصر | S216168@2:237 |
| 86805 | المعجم الكبير | S216195@2:249 |
| 86805 | المناقب لابن الجوزي | S215897@2:60+S216131 · S216196@2:249+S215895 · S216213@2:257+S215892 · S215891@2:58 |
| 86805 | تاريخ الإسلام | S215954@2:88 |
| 86805 | تاريخ بغداد | S215991@2:106 |
| 86805 | تاريخ دمشق | S216285@2:370 |
| 86805 | جامع الاصول من صحيح الترمذي | S215984@2:104 |
| 86805 | جامع الاصول من صحيح الترمذي† | S215986@2:104 |
| 86805 | حلية الأولياء | S216243@2:279 |
| 86805 | خصائص النسائي | S216209@2:254 |
| 86805 | زين الفتى | S216128@2:204 |
| 86805 | صحيفة الإمام الرضا† | S216283@2:357 |
| 86805 | صحيفة الإمام الرضا, كنز العمال | S216279@2:314+S215919 |
| 86805 | فرائد السمطين | S216226@2:263 |
| 86805 | فضائل الصحابة للسمعاني | S216224@2:262 |
| 86805 | فقال أحمد | S216214@2:257+S215894 |
| 86805 | فقال أحمد† | S215896@2:59 |
| 86805 | قد أكثر الشعراء في يوم الغدير, فقال حسان بن ثابت | S216288@2:380 |
| 86805 | قد أكثر الشعراء في يوم الغدير, فقال حسان بن ثابت† | S216289@2:381 |
| 86805 | كتاب الغدير† | S216287@2:373 |
| 86805 | كنز العمال | S215956@2:88 |
| 86805 | مجمع الزوائد | S216208@2:254 |
| 86805 | مسند أحمد بن حنبل | S216186@2:244 |
| 86805 | مشكل الآثار | S216203@2:252 · S216022@2:119 |
| 86805 | مناقب ابن المغازلي | S216162@2:227 |
| 86805 | مناقب الخوارزمي | S216236@2:274 · S216238@2:275 · S216218@2:259 · S216184@2:243 |
| 86805 | نظم درر السمطين | S216121@2:200 |
| 86805 | نهاية العقول | S216172@2:240 |
| 86805 | ينابيع المودة | S216165@2:236 · S216225@2:263 · S216044@2:131 · S215918@2:71 |
| 86805 | يوجب نصرته على المسلمين | S216284@2:367 |

### D · 371 candidate groups

| Head book | Source labels exactly as parsed | Heads and other member IDs |
| --- | --- | --- |
| 10565 | 10083†? | S239309@11:358 |
| 10565 | 10083, 11002 | S239323@11:360 |
| 10565 | 10083, 11005, 11021 | S239327@11:361 |
| 10565 | 10083, 11021, 27045 | S225642@3:386 |
| 10565 | 10112 | S235466@9:192 |
| 10565 | 11001 | S262406@25:193 · S248381@16:341 |
| 10565 | 11005, 10083, 11021, 27041, 11015, 71551, 15151 | S226520@4:122 |
| 10565 | 11015 | S239319@11:360 · S239318@11:360 |
| 10565 | 11015, 71551 | S223692@2:391 |
| 10565 | 11015, الروضة على ما | S248375@16:339 |
| 10565 | 11015, الشيخ أبو الفتوح الرازي في تفسيره | S248382@16:341 |
| 10565 | 11021 | S239330@11:362 · S225243@3:275 |
| 10565 | 11025 | S235464@9:192 |
| 10565 | 12015 | S228011@4:591 |
| 10565 | 15101? | S261096@23:363 |
| 10565 | 15151 | S235469@9:192 |
| 10565 | 15249 | S239324@11:360 |
| 10565 | 15339, 11015 | S223672@2:384 |
| 10565 | 71860? | S224853@3:154 |
| 10565 | المناقب, 15139 | S262804@25:316 |
| 10565 | مصباح المجتهد | S230896@6:130 |
| 11015 | 10112 | S173049@4:52 · S189920@17:149 · S190597@17:405 |
| 11015 | 11001 | S190122@17:224 |
| 11015 | 11015, ab:6590 | S171327@2:455+S225994 |
| 11015 | 11015, التحصين | S181939@11:285+S244187 |
| 11015 | 11015, الحسين بن حمدان الحضيني في كتابه | S183008@12:285+S245172 |
| 11015 | 71542† | S176230@6:493 |
| 11015 | 71659† | S176228@6:493 |
| 11015 | ab:13367 | S189926@17:151 |
| 11015 | الاستغاثة | S189898@17:143 |
| 11015 | لب اللباب | S170569@2:162 |
| 11025 | 10083, 11002 | S165805@26:246 |
| 11025 | 10083, 11002† | S166675@27:299 · S165834@26:259+S190087 |
| 11025 | 27045 | S136439@3:241+bihar-37485,S225951,S338997 · S135520@2:442 |
| 11025 | 27045† | S154316@16:241 |
| 11025 | NOT_RETRIEVED | S168824@30:291 |
| 11025 | رجال الكشي | S152754@14:598+bihar-12172,S342192,S341569 |
| 11025 | فرحة الغري | S136213@3:161+bihar-45142,S225666 |
| 11025 | كتاب الرجال, 11005 | S168405@29:230 |
| 12024 | 11005† | S196072@2:174 |
| 12024 | 15046 | S201549@4:420 |
| 13244 | 10107† | S342165@23:561 |
| 13244 | 10412† | S334687@11:692 |
| 13244 | 11005† | S341050@23:63 |
| 13244 | 15033 | S333740@11:92 |
| 13244 | 15084 | S340025@21:490 · S340021@21:488 |
| 13244 | 27186† | S335202@11:993 |
| 13244 | 71561 | S338654@20:445 |
| 13244 | ab:2975 | S339609@21:135 · S340313@22:120 · S337804@20:25 · S342219@23:594 |
| 13244 | أعيان الشيعة | S342171@23:566 |
| 13244 | ابن عمران | S337968@20:49+S341016 |
| 13244 | الدروع الواقية† | S335066@11:927 |
| 13244 | المجدي في أنساب الطالبيين | S339014@20:916 |
| 13244 | تاريخ الأئمة | S337740@19:443 |
| 13244 | تاريخ اليعقوبي | S340526@22:267 |
| 13244 | تاريخ بغداد | S341410@23:261 · S340826@23:25 |
| 13244 | تاريخ قم | S339820@21:333 |
| 13244 | جمهرة أنساب العرب | S337528@19:340 |
| 13244 | رجال الكشي | S339903@21:383 · S340047@21:497 · S340048@21:499 · S340050@21:501 · S340028@21:491+S340026,S340054 · S340051@21:502 · S340017@21:486 · S339997@21:470 · S341305@23:176 · S339865@21:357 · S340037@21:494 |
| 13244 | رجال الكشي† | S342148@23:552 · S340052@21:502 · S340033@21:493 · S340032@21:492 · S340040@21:495 · S340049@21:501 |
| 13244 | عدم جواز التخلف عنهم, إنكاره بالقلب و اللسان | S334696@11:704 |
| 13244 | محمد بن موسى | S342174@23:566 |
| 13244 | مسند فاطمة للسيوطي | S334671@11:632 |
| 13244 | مقاتل الطالبيين | S337581@19:362 |
| 13244 | منا اثنا عشر محدثا† | S337016@19:34 |
| 13244 | نهاية الإرب | S340766@22:527 |
| 13244 | هي هذه | S336336@17:665 |
| 16028 | 86840 | S294339@4:568+bihar-21538,bihar-24222 |
| 16028 | NOT_RETRIEVED | S294687@5:371 · S293073@2:123 · S292537@1:13+bihar-11144,bihar-23258 · S294338@4:567 |
| 16028 | تنبيه الخاطر | S293294@2:388+bihar-18436 |
| 16028 | فرحة الغري, 11015 | S294655@5:342+bihar-45177,S180811,S240978 |
| 27083 | NOT_RETRIEVED | S296306@1:354 · S295869@1:151 · S296401@1:403 |
| 27083 | رجال الكشي | S296131@1:275+bihar-23006 |
| 71405 | 10419 | S313978@3:418 |
| 71405 | 11005† | S315708@4:387 · S315927@5:8 |
| 71405 | 15078 | S313454@3:286+S313308,bihar-16469,S215957 |
| 71405 | 15136 | S315913@5:4 |
| 71405 | 27725 | S312198@3:36 |
| 71405 | 71546† | S314733@4:71 |
| 71405 | NOT_RETRIEVED | S315185@4:209 · S310774@2:97 · S316880@5:217 · S314014@3:444 · S311347@2:241 · S309674@1:366 · S316886@5:219 · S317058@5:248 · S311536@2:284 · S315225@4:225 · S311181@2:204 · S315284@4:246 · S317284@5:330 · S310772@2:96+S316215 · S316310@5:110 · S315394@4:275 · S310752@2:91 · S311407@2:254 · S316857@5:213+bihar-22908 · S311968@2:347 · S315245@4:231 |
| 71405 | أخرج الترمذي† | S313851@3:395 |
| 71405 | الفصول المهمة | S315797@4:412+S342081 |
| 71405 | علي† | S313650@3:314 |
| 71405 | مشارق الأنوار | S315638@4:365+bihar-21159,S340305 |
| 71405 | ه 7† | S316805@5:204 |
| 71660 | 10050, 10083 | S272666@8:950+bihar-39815 · S272732@8:976+bihar-39811 |
| 71660 | 10083 | S289386@24:369+S269842 · S272647@8:943 · S272755@8:987 · S272660@8:949 · S272764@8:990 · S290466@25:933 · S272747@8:985 · S272728@8:975 · S272722@8:974 · S278526@13:865 · S272657@8:948 · S272720@8:973 |
| 71660 | 10083? | S272662@8:949 · S285362@20:644 · S272729@8:975 · S272658@8:948 · S272664@8:949 · S278516@13:861 · S272315@8:782 · S272716@8:972 · S272668@8:950 |
| 71660 | 10083, 11005, 10050, 71542 | S265189@1:1+S254432 |
| 71660 | 11005 | S282227@17:156+S155172,bihar-20620,S251201,S339328 · S265599@1:511 · S268799@5:1068 · S278517@13:861 |
| 71660 | 11005? | S272656@8:948 · S278515@13:861 · S265594@1:507 · S265608@1:514 |
| 71660 | 11005† | S265630@1:537 |
| 71660 | 11005, 10083 | S272758@8:988 · S289798@25:553 |
| 71660 | NOT_RETRIEVED | S274294@10:13+S279863,S289655 |
| 71664 | 12013† | S320657@2:161 |
| 71664 | 12015 | S317926@1:147 |
| 71664 | 12023 | S328118@4:621+S201554 |
| 71664 | 16066 | S322668@2:722+bihar-16948 |
| 71664 | رجال الكشي, الكشي | S320787@2:190+bihar-20983,S340035 · S331191@5:644+bihar-20988,bihar-38863,S215869,S340013,S340018,S340045,S340044,S341337,S340020,S340042,S340043 |
| 71860 | 10083 | bihar-22885@52:374 |
| 71860 | 10083† | bihar-45976@99:16 |
| 71860 | 10107, 15339 | bihar-5112@12:62 |
| 71860 | 10112 | bihar-37357@78:349 |
| 71860 | 10267 | bihar-40092@86:369 |
| 71860 | 10412 | bihar-4456@10:406 |
| 71860 | 10412† | bihar-4477@11:8 · bihar-4463@10:418 · bihar-4471@10:446 · bihar-4472@10:448 · bihar-4457@10:408 · bihar-4470@10:443 · bihar-4465@10:427 · bihar-4462@10:417 · bihar-4461@10:414 · bihar-4474@10:451 · bihar-4459@10:411 · bihar-4460@10:412 · bihar-4469@10:439 · bihar-4468@10:436 · bihar-4467@10:431 · bihar-4458@10:411 · bihar-4466@10:428 · bihar-4473@10:451 · bihar-4464@10:424 |
| 71860 | 10414† | bihar-4067@9:15 |
| 71860 | 10419 | bihar-36189@76:186 |
| 71860 | 10419† | bihar-14928@34:239 · bihar-14253@32:415 · bihar-14814@34:21 · bihar-13924@32:92 |
| 71860 | 11001† | bihar-20908@48:182 |
| 71860 | 11005 | bihar-21006@48:289 · bihar-39020@83:42 · bihar-20806@48:68 · bihar-2986@6:265 · bihar-4860@11:284 · bihar-2976@6:260 |
| 71860 | 11005† | bihar-8853@22:166 · bihar-1940@4:124 · bihar-28071@64:196 · bihar-5209@12:118 |
| 71860 | 12008 | bihar-33332@72:401 |
| 71860 | 12013 | bihar-42586@93:188 |
| 71860 | 12015 | bihar-42575@93:186 · bihar-42574@93:185 |
| 71860 | 12015† | bihar-5214@12:127 |
| 71860 | 14032 | bihar-20456@47:246 |
| 71860 | 15046 | bihar-1947@4:140 · bihar-1950@4:143 |
| 71860 | 15046? | bihar-1954@4:144 |
| 71860 | 15052 | bihar-20804@48:67 · bihar-20457@47:247 |
| 71860 | 15056 | bihar-3003@6:270 · bihar-2948@6:244 |
| 71860 | 15078 | bihar-16924@38:253 |
| 71860 | 15084 | bihar-22119@51:179+bihar-18257,bihar-20964,S340065 · bihar-21693@50:243 · bihar-23106@53:147 · bihar-21688@50:241 · bihar-21458@50:20 · bihar-22132@51:224 |
| 71860 | 15101 | bihar-449@2:19 · bihar-27882@63:536 |
| 71860 | 15101? | bihar-27214@63:291 |
| 71860 | 15107 | bihar-46053@99:62 |
| 71860 | 15136 | bihar-11267@25:108 · bihar-9705@23:182 · bihar-20478@47:268 |
| 71860 | 15136? | bihar-20488@47:273 |
| 71860 | 15136† | bihar-2963@6:249 |
| 71860 | 15151 | bihar-39689@85:47 |
| 71860 | 15220 | bihar-16285@36:395 · bihar-22395@52:132 |
| 71860 | 15249 | bihar-27881@63:536 |
| 71860 | 16054 | bihar-21784@50:334 |
| 71860 | 16066 | bihar-21618@50:162 · bihar-20815@48:73+S339644 · bihar-19995@46:339 · bihar-20464@47:253+S339012 · bihar-21562@50:113 · bihar-17716@40:221 |
| 71860 | 16066† | bihar-19404@45:258+S336225 · bihar-19536@46:37 · bihar-16927@38:294 |
| 71860 | 27033 | bihar-34634@74:172 |
| 71860 | 27035 | bihar-20454@47:241 · bihar-21674@50:235 |
| 71860 | 27041 | bihar-40214@87:358 |
| 71860 | 27045 | bihar-37408@79:23+S225783,S339002 · bihar-22025@51:117 · bihar-16289@36:398 |
| 71860 | 27045, 14032 | bihar-15997@36:193 |
| 71860 | 27186 | bihar-8617@21:336 |
| 71860 | 27186† | bihar-8373@20:188 |
| 71860 | 71423† | bihar-22615@52:271 |
| 71860 | 71542 | bihar-39895@86:119 · bihar-39775@85:133 |
| 71860 | 71546† | bihar-42675@93:225 |
| 71860 | 71561 | bihar-41699@91:327 · bihar-21773@50:312 |
| 71860 | 71576 | bihar-29459@67:321 |
| 71860 | 86666 | bihar-42588@93:188 |
| 71860 | 86840 | bihar-18622@43:124+S334378 · bihar-21563@50:114 · bihar-21521@50:63 · bihar-21679@50:236 · bihar-9293@22:530 |
| 71860 | 86840† | bihar-35234@75:203 |
| 71860 | ab:13367 | bihar-2953@6:245 |
| 71860 | البلد الأمين | bihar-41630@91:99 |
| 71860 | الدر المنثور | bihar-24734@58:62 |
| 71860 | الدر المنثور للسيوطي | bihar-24125@56:198 |
| 71860 | الدروس | bihar-21787@50:335 |
| 71860 | الروضات | bihar-49288@102:97 |
| 71860 | الطب† | bihar-24951@59:87+S189679 |
| 71860 | الطعن العاشر† | bihar-13528@30:700 |
| 71860 | العدد القوية | bihar-6720@15:161 · bihar-6691@15:116 |
| 71860 | العدد القوية† | bihar-6845@15:396 · bihar-6721@15:162 · bihar-22923@52:396 |
| 71860 | المختلف† | bihar-26325@62:294 |
| 71860 | المسكن | bihar-37526@79:119 |
| 71860 | المفجع | bihar-17031@39:77 |
| 71860 | المقابس† | bihar-49394@102:270 |
| 71860 | الناسوت | bihar-4075@9:81 |
| 71860 | تاريخ قم | bihar-21007@48:290 · bihar-21778@50:323 |
| 71860 | ثالثها | bihar-3204@7:141 |
| 71860 | حديثا ١٦٣ في أن معنى قوله تعالى† | bihar-49561@108:349 |
| 71860 | دين إلى غيره ١ قوله 7 | bihar-8428@20:368 |
| 71860 | رجال الكشي | bihar-40677@89:121 · bihar-11490@25:308 · bihar-20989@48:267+S340019,S340024,S340041,S340039 · bihar-36237@76:212 · bihar-11317@25:157 · bihar-21556@50:106 · bihar-20468@47:261 · bihar-20494@47:275 · bihar-11489@25:308 · bihar-20470@47:263+S339035 · bihar-25835@61:198+S338546 · bihar-20982@48:264+S340034 · bihar-44289@96:268 · bihar-20979@48:263+S340030,S340038,S340031 · bihar-2942@6:242 · bihar-20984@48:264+S340036 |
| 71860 | رجال الكشي† | bihar-11318@25:160 |
| 71860 | رجال الكشي, 11005 | bihar-20955@48:239+S248108,S339866 |
| 71860 | رسالة في إجازة† | bihar-49389@102:219 |
| 71860 | طب الأئمة | bihar-25209@59:186+S341656 |
| 71860 | عيون المعجزات | bihar-21791@50:335 |
| 71860 | فرحة الغري | bihar-45180@97:247 · bihar-45149@97:237 · bihar-45176@97:246 |
| 71860 | فقالت | bihar-13266@29:460 |
| 71860 | قيه | bihar-43254@94:135 |
| 71860 | كشف الحق للعلامة قدس الله روحه قال† | bihar-14484@33:198 |
| 71860 | كنز الفوائد للكراجكي† | bihar-6611@14:513 |
| 71860 | كنز الكراجكي | bihar-7748@18:102 |
| 71860 | مجموع الدعوات | bihar-39283@84:11 |
| 71860 | محمد عبده | bihar-13210@29:293 |
| 71860 | مروج الذهب | bihar-21792@50:336 |
| 71860 | مشارق الأنوار | bihar-20821@48:96+S339608 |
| 71860 | مصباح الأنوار | bihar-37292@78:303 |
| 71860 | مصباح الزائر† | bihar-45913@98:296 |
| 71860 | نجم | bihar-22272@52:53 |
| 71860 | هاتف† | bihar-49552@107:31 |
| 71860 | وانظر | bihar-13513@30:602 · bihar-13538@31:37 |
| 86666 | 86666, كنز الكراجكي | S365652@1:816+bihar-10407,bihar-13729,bihar-4361,S188673,S338709 |
| 86666 | NOT_RETRIEVED | S364559@1:87 · S365433@1:685 |
| 86805 | 11015† | S215847@1:305 · S215845@1:305 |
| 86805 | 15084† | S215833@1:303 |
| 86805 | 15224 | S215445@1:20 |
| 86805 | اسد الغابة† | S216212@2:255 |
| 86805 | العمدة | S215852@1:308 |
| 86805 | الكتاب | S215857@1:315 |
| 86805 | الكتاب† | S215858@1:317 · S215868@1:345 |
| 86805 | المناقب لابن الجوزي | S216213@2:257+S215892 |
| 86805 | تقديم و تجليل | S215426@1:1 |
| 86805 | تقديم و تجليل† | S215427@1:1 |
| 86805 | كتاب العمدة† | S215835@1:303 · S215838@1:304 · S215837@1:304 · S215836@1:304 · S215842@1:305 |

