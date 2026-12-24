# Forensic audit — Twelve-Imam designation and succession

**Status: Substantial Pass 1 completed. Pass 2 blocked by an MCP transport failure.**

The strongest conclusion supported by the retrieved Arabic record is that **the numerical doctrine of twelve has identifiable third-century textual witnesses, while the complete identification of the final successors is much more securely documented in fourth-century compilations.** The surviving evidence also contains genuine numerical variants, competing expectations, and explicit admissions of uncertainty among adherents.

One particularly important report claims that a succession list circulated ten years before the *ḥayra*. Its own transmission history preserves an objection to its source.

The evidence does not warrant either categorical conclusion that the entire doctrine originated after 260 AH or that a universally known, independently authenticated list of twelve was demonstrably circulating before 260 AH.

The following assessment uses only the requested read-only audit engine. No files were modified.

---

# PASS 1 — Non-circular historical and graph audit

## 1. Chronological and digital controls

The dates below are the audit engine’s catalogue descriptions. An author's date establishes a chronological constraint on a compilation attributed to him. It does not establish the date of every surviving reading.

| Source | Catalogue attribution | Action | Digital warning | Manifest control |
|---|---|---|---|---|
| الأصول الستة عشر `86022` | Multiple attributed authors, principally second–third centuries | STAGE_ONLY | null | Separate individual works, incipits and routes. Host omits 64 index pages. Check readings borrowed from Biḥār and apparatus p.109. |
| المحاسن `15101` | Aḥmad al-Barqī, 274/280 | STAGE_ONLY | null | Surviving sub-books only. Resolve أبي by speaker. Barqī in a chain does not establish literary borrowing. |
| بصائر الدرجات `15136` | Ṣaffār, 290 | STAGE_ONLY | null | Author-name discrepancy between catalogues. Distinguish Saʿd’s work. Exclude Ibn al-Walīd’s route here per Fihrist. This exclusion does not by itself establish fabrication. |
| قرب الإسناد `27041` | Ḥimyarī, alive 297 | STAGE_ONLY | **uncorrected** | Carry block headings only within explicit scope. Compare `27047`. |
| مسائل علي بن جعفر `27047` | Early third century | STAGE_ONLY | **uncorrected** | Separate original recension, parallels and modern supplements. |
| تفسير الحبري `86698` | Ḥusayn b. Ḥakam, 286 | STAGE_ONLY | null | Do not assume Twelver provenance. Separate editorial additions. |
| الإمامة والتبصرة `70349` | Attributed to ʿAlī b. Bābawayh, 329 | STAGE_ONLY | **uncorrected** | Attribution and lacunae require checking. Distinguish father, son and editor. |
| الغيبة للنعماني `15220` | Fourth century, catalogue 360 | STAGE_ONLY | null | `86543` redirects here. Transmission through Kulaynī need not entail direct quotation of al-Kāfī. |
| كمال الدين `27045` | Ṣadūq, 381 | STAGE_ONLY | null | Separate prologue, disputation, report and embedded letter. Check repeated chapters. |
| مقتضب الأثر `16063` | Ibn ʿAyyāsh, 401 | STAGE_ONLY | null | Separate literary testimony and poetry. Distinguish from Kifāya. |
| كفاية الأثر `16054` | Late fourth/early fifth century | STAGE_ONLY | null | Check edition against AB. Chapter heading is not the first transmitter. |
| الغيبة للطوسي `15084` | Ṭūsī, 460 | STAGE_ONLY | null | `10890` redirects here. Separate opponents, documents and authorial arguments. |

All these staged witnesses returned `attribution_status: staged_reports_review_only` and `disputed_attribution: false` in the retrieved manifest records. The attribution caveat concerning `70349` remains operative despite that boolean.

The Four Books dossiers returned separate parser and review metadata. The relevant retrieved dossiers are marked `review_status: pending`.

**No quarantined witness is counted as an independent route.** The initial unrestricted cluster search returned 45 Biḥār records among 60 results. I excluded those results from the controlled graph calculations.

---

# BUCKET A — Strongest primary support

## A1. The early ʿAbbād al-ʿUṣfurī collection

### A1.1. The actual transmission header

**الأصول الستة عشر**, `86022`, [1:138](https://lib.eshia.ir/86022/1/138).

> كتاب أبي سعيد عباد العصفري  
> أبو محمد هارون بن موسى بن أحمد التلعكبري قال : حدثنا أبو علي محمد بن همام بن سهيل ، قال : أخبرنا أبو جعفر محمد بن أحمد بن خاقان النهدي ، قال : حدثني محمد بن علي بن إبراهيم الصيرفي أبو سمينة ، قال : حدثني أبو سعيد العصفري - وهو عباد - عن عمرو بن ثابت

“Book of Abū Saʿīd ʿAbbād al-ʿUṣfurī. Abū Muḥammad Hārūn b. Mūsā al-Tallaʿukbarī said that Muḥammad b. Hammām related to him, from Muḥammad b. Aḥmad b. Khāqān al-Nahdī, from Muḥammad b. ʿAlī b. Ibrāhīm al-Ṣayrafī, Abū Sumayna, from Abū Saʿīd al-ʿUṣfurī, who is ʿAbbād, from ʿAmr b. Thābit.”

This header matters. The surviving collection reaches us through an identifiable transmission history. Its presence in an anthology of early works does not independently date the preserved wording to the author's lifetime.

### A1.2. ʿAlī and eleven descendants

**الأصول الستة عشر**, `86022`, [1:139, report 37](https://lib.eshia.ir/86022/1/139).

> عبّاد ، عن عمرو ، عن أبي حمزة ، قال : سمعت عليّ بن الحسين ( عليه السلام ) يقول :  
> إنّ الله خلق محمّداً وعليّاً وأحد عشر من ولده من نور عظمته

“ʿAbbād, from ʿAmr, from Abū Ḥamza, who said that he heard ʿAlī b. al-Ḥusayn say that God created Muḥammad, ʿAlī and eleven of his descendants from the light of His greatness.”

The continuation explicitly identifies them as Imams.

The corresponding **الكافي**, `alkafi-1388`, [1:530–531](https://lib.eshia.ir/11005/1/530), reads:

> خَلَقَ مُحَمَّداً وَ عَلِيّاً وَ أَحَدَ عَشَرَ مِنْ وُلْدِهِ مِنْ نُورِ عَظَمَتِهِ

“He created Muḥammad, ʿAlī and eleven of his descendants from the light of His greatness.”

**Topology:** The two occurrences converge on Abū Saʿīd → ʿAmr b. Thābit → Abū Ḥamza. They preserve one underlying transmission family.

### A1.3. Eleven descendants ending with the Qāʾim

**الأصول الستة عشر**, `86022`, [1:139, report 38](https://lib.eshia.ir/86022/1/139).

> عبّاد رفعه إلى أبي جعفر ( عليه السلام ) ، قال :  
> قال رسول الله ( صلى الله عليه وآله ) : مِن ولدي أحد عشر نقيباً نجباء محدَّثون مفهَّمون ، آخرهم القائم بالحقّ ، يملؤها عدلا كما ملئت جوراً .

“ʿAbbād elevated it to Abū Jaʿfar. The Messenger of God said that eleven noble leaders from his descendants, divinely addressed and endowed with understanding, would have as their last the one who rises with truth and fills the earth with justice as it had been filled with injustice.”

The wording supports a defined numerical sequence and terminal Qāʾim.

**Chain defect:** `رفعه` explicitly indicates an omitted transmission segment. The corresponding al-Kāfī version also contains this defect and changes the number. See B1.

---

## A2. Baṣāʾir al-Darajāt actually contains explicit twelve-Imam language

This is the most significant correction to an argument from early silence.

### A2.1. The twelve Imams explicitly

**بصائر الدرجات**, `15136`, [1:340, report 5](https://lib.eshia.ir/15136/1/340).

> حدثنا عبد الله عن الحسن بن موسى الخشاب عن ابن سماعة وعلى بن الحسين بن رباطة  
> عن ابن اذينه عن زرارة قال سمعت ابا جعفر عليه السلام يقول الاثنا عشر الائمة من آل محمد كلهم محدث من ولد رسول الله صلى الله عليه واله وولد على عليه السلام فرسول الله صلى الله عليه وآله وعلى عليهما السلام هما الوالدان

“ʿAbd Allāh related to us, from al-Ḥasan b. Mūsā al-Khashshāb, from Ibn Samāʿa and ʿAlī b. al-Ḥusayn b. Ribāṭa, from Ibn Udhayna, from Zurāra, who said that he heard Abū Jaʿfar say that the twelve Imams from the family of Muḥammad are all divinely addressed, of the offspring of the Messenger of God and ʿAlī. The Messenger and ʿAlī are the two progenitors.”

The printed name `على بن الحسين بن رباطة` requires reconciliation. The page's apparatus records another reading.

This is direct evidence for **twelve Imams** in the work catalogued to Ṣaffār, who died in 290 AH. It does not independently establish a pre-260 recension.

### A2.2. A second numerical formulation

**بصائر الدرجات**, `15136`, [1:340, report 4](https://lib.eshia.ir/15136/1/340).

> حدثنا على بن حسان عن موسى بن بكر عن حمران عن ابى جعفر عليه السلام قال قال رسول الله من اهل بيتى اثنا عشر محدثا

“ʿAlī b. Ḥassān related to us, from Mūsā b. Bakr, from Ḥumrān, from Abū Jaʿfar, that the Messenger said that twelve members of his household are divinely addressed.”

The named route differs from the Zurāra route.

### A2.3. A third formulation with an internal demand for confirmation

**بصائر الدرجات**, `15136`, [1:339](https://lib.eshia.ir/15136/1/339).

> حدثنا أبو طالب عن عثمان بن عيسى قال كنت انا وابو بصير ومحمد بن عمران مولى ابى جعفر بمنزله مكه قال فقال محمد بن عمران سمعت ابا عبد الله يقول نحن اثنا عشر محدثا

“Abū Ṭālib related from ʿUthmān b. ʿĪsā, who said that he, Abū Baṣīr and Muḥammad b. ʿImrān were together in Mecca. Muḥammad b. ʿImrān said that he had heard Abū ʿAbd Allāh say, ‘We are twelve who are divinely addressed.’”

The continuation reads:

> فحلفه مرة واثنتين انه سمعت قال فقال أبو بصير كذا سمعت ابا جعفر عليه السلام يقول.

“He made him swear once and twice that he had heard it. Abū Baṣīr then said that he had likewise heard Abū Jaʿfar say it.”

This is a useful internal verification claim, although both alleged hearings are preserved within one narrated encounter.

### A2.4. Twelve worlds and the Qāʾim

**بصائر الدرجات**, `15136`, [1:425](https://lib.eshia.ir/15136/1/425).

> وهى اثنى عشر عالما كل عالم كهيئة ما رايت كلما مضى منا امام سكن احد هذه العوالم حتى يكون اخرهم القائم في عالمنا الذى نحن ساكنوه

“They are twelve worlds, each like that which you saw. Whenever an Imam from among us passes away, he inhabits one of these worlds, until the last of them, the Qāʾim, is in this world which we inhabit.”

This is indirect numerical corroboration within a cosmological narrative. It supplies no personal list.

---

## A3. The remaining early collections

| Witness | Verbatim Arabic | Translation and evidential scope |
|---|---|---|
| **المحاسن** `15101`, [1:173](https://lib.eshia.ir/15101/1/173) | «مَنْ مَاتَ مِنْكُمْ عَلَى هَذَا الْأَمْرِ مُنْتَظِراً لَهُ كَانَ كَمَنْ كَانَ فِي فُسْطَاطِ الْقَائِمِ» | “Whoever among you dies awaiting this affair is like one who was in the Qāʾim’s tent.” Evidence of expectation without a complete list. |
| **قرب الإسناد** `27041`, [1:374](https://lib.eshia.ir/27041/1/374) | «إن أمر القائم حتم من الله ، وأمر السفياني حتم من الله ، ولا يكون قائم إلا بسفياني» | “The affair of the Qāʾim is decreed by God, as is the affair of the Sufyānī. There will be no Qāʾim without a Sufyānī.” An eschatological expectation. |
| **مسائل علي بن جعفر** `27047`, [1:320, no.802](https://lib.eshia.ir/27047/1/320) | «استوصوا بابني موسى عليه‌السلام خيراً ، فانه أفضل ولدي ، ومن اخلف من بعدي ، وهو القائم مقامي» | “Treat my son Mūsā well. He is the best of my children, my successor after me and the one who takes my place.” Explicit individual succession. The apparatus cites al-Irshād and Iʿlām al-Warā, so this cannot automatically be counted as an independent early recension. |
| **تفسير الحبري** `86698`, [1:333](https://lib.eshia.ir/86698/1/333) | «حدّثنا الحسين- معنعنا- عن أبي جعفر» … «هو وليّكم من بعدي» | “Al-Ḥusayn related through an unspecified sequence from Abū Jaʿfar” … “He is your guardian after me.” The editor expressly classes this as supplementary material. The `معنعنا` compression prevents reconstruction. |

An additional search hit in **تفسير الحبري**, `86698`, [1:679](https://lib.eshia.ir/86698/1/679), says:

> 159- كفاية الأثر في النصّ على الأئمة الاثني عشر:

“159. Kifāyat al-Athar concerning explicit designation of the twelve Imams.”

That is a bibliographic entry. Counting it as an early twelve-Imam narration would be a search-index error.

**Result:** No complete named twelve-Imam list was retrieved from these four early collections. This is a bounded search result, not proof of absolute absence.

---

## A4. The strongest internal claim of pre-crisis transmission

### The Khiḍr report and Ṣaffār’s testimony

**الكافي**, `alkafi-1383`, [1:525–526](https://lib.eshia.ir/11005/1/525).

The chain begins:

> عِدَّةٌ مِنْ أَصْحَابِنَا عَنْ أَحْمَدَ بْنِ مُحَمَّدٍ الْبَرْقِيِّ عَنْ أَبِي هَاشِمٍ دَاوُدَ بْنِ الْقَاسِمِ الْجَعْفَرِيِّ عَنْ أَبِي جَعْفَرٍ الثَّانِي

“A group of our companions, from Aḥmad b. Muḥammad al-Barqī, from Abū Hāshim Dāwūd b. al-Qāsim al-Jaʿfarī, from Abū Jaʿfar the Second.”

The succession sequence concludes:

> وَ أَشْهَدُ عَلَى الْحَسَنِ بْنِ عَلِيٍّ بِأَنَّهُ الْقَائِمُ بِأَمْرِ عَلِيِّ بْنِ مُحَمَّدٍ وَ أَشْهَدُ عَلَى رَجُلٍ مِنْ وُلْدِ الْحَسَنِ لَا يُكَنَّى وَ لَا يُسَمَّى حَتَّى يَظْهَرَ أَمْرُهُ

“I testify that al-Ḥasan b. ʿAlī assumes the authority of ʿAlī b. Muḥammad, and I testify concerning a man descended from al-Ḥasan who is given neither a kunya nor a name until his affair becomes manifest.”

The immediately following report is crucial.

**الكافي**, `alkafi-1384`, [1:526–527](https://lib.eshia.ir/11005/1/526).

> وَ حَدَّثَنِي مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحَسَنِ الصَّفَّارِ عَنْ أَحْمَدَ بْنِ أَبِي عَبْدِ اللَّهِ عَنْ أَبِي هَاشِمٍ‌ مِثْلَهُ سَوَاءً قَالَ مُحَمَّدُ بْنُ يَحْيَى فَقُلْتُ لِمُحَمَّدِ بْنِ الْحَسَنِ يَا أَبَا جَعْفَرَ وَدِدْتُ أَنَّ هَذَا الْخَبَرَ جَاءَ مِنْ غَيْرِ جِهَةِ أَحْمَدَ بْنِ أَبِي عَبْدِ اللَّهِ‌ قَالَ فَقَالَ لَقَدْ حَدَّثَنِي- قَبْلَ الْحَيْرَةِ بِعَشْرِ سِنِينَ.

“Muḥammad b. Yaḥyā related to me from Muḥammad b. al-Ḥasan al-Ṣaffār, from Aḥmad b. Abī ʿAbd Allāh, from Abū Hāshim, exactly the same. Muḥammad b. Yaḥyā said, ‘I told Muḥammad b. al-Ḥasan, Abū Jaʿfar, I wish this report had come through someone other than Aḥmad b. Abī ʿAbd Allāh.’ He replied, ‘He related it to me ten years before the perplexity.’”

### Historical significance

If the *ḥayra* here refers to the succession crisis associated with 260 AH, the claimed transmission dates to approximately 250 AH.

That inference is conditional. The wording does not provide an absolute date.

This is simultaneously:

- Evidence claiming pre-crisis circulation.
- Evidence that a recipient questioned the transmission channel.
- Evidence that the two routes converge on the same Barqī–Abū Hāshim transmission.
- Evidence for the eleventh Imam and a successor descended from him, with the final personal name withheld.

**Raw occurrences: 2. Underlying lower transmission family: 1.**

---

## A5. Lawḥ Fāṭima — the extended named tablet

**الكافي**, `alkafi-1385`, [1:527–528](https://lib.eshia.ir/11005/1/527).

The load-bearing portion of the isnād reads:

> عَنْ بَكْرِ بْنِ صَالِحٍ عَنْ عَبْدِ الرَّحْمَنِ بْنِ سَالِمٍ عَنْ أَبِي بَصِيرٍ عَنْ أَبِي عَبْدِ اللَّهِ ع

“From Bakr b. Ṣāliḥ, from ʿAbd al-Raḥmān b. Sālim, from Abū Baṣīr, from Abū ʿAbd Allāh.”

Fāṭima is represented as saying:

> هَذَا لَوْحٌ أَهْدَاهُ اللَّهُ إِلَى رَسُولِهِ ص فِيهِ اسْمُ أَبِي وَ اسْمُ بَعْلِي وَ اسْمُ ابْنَيَّ وَ اسْمُ الْأَوْصِيَاءِ مِنْ وُلْدِي

“This is a tablet which God presented to His Messenger. It contains the name of my father, the name of my husband, the names of my two sons and the names of the successors from my descendants.”

Jābir reports:

> فَقَرَأْتُهُ وَ اسْتَنْسَخْتُهُ

“I read it and copied it.”

The comparison of the alleged copies concludes:

> فَمَا خَالَفَ حَرْفٌ حَرْفاً

“Not a single letter differed from another.”

The closing succession designation reads:

> أُخْرِجُ مِنْهُ الدَّاعِيَ إِلَى سَبِيلِي وَ الْخَازِنَ لِعِلْمِيَ الْحَسَنَ وَ أُكْمِلُ ذَلِكَ بِابْنِهِ م‌ح‌م‌د رَحْمَةً لِلْعَالَمِينَ

“From him I shall bring forth al-Ḥasan, the caller to My path and custodian of My knowledge. I shall complete that through his son M-ḥ-m-d, as a mercy to the worlds.”

This is the clearest personally identifying tablet wording retrieved.

The narrative describes documentary collation. The database supplied the narration about that collation. It did not supply either physical document for independent comparison.

### Nuʿmānī's parallel

**الغيبة للنعماني**, `15220`, [1:62](https://lib.eshia.ir/15220/1/62).

> وَ حَدَّثَنِي مُوسَى بْنُ مُحَمَّدٍ الْقُمِّيُّ أَبُو الْقَاسِمِ بِشِيرَازَ سَنَةَ ثَلَاثَ عَشْرَةَ وَ ثَلَاثِمِائَةٍ قَالَ حَدَّثَنَا سَعْدُ بْنُ عَبْدِ اللَّهِ الْأَشْعَرِيُّ عَنْ بَكْرِ بْنِ صَالِحٍ عَنْ عَبْدِ الرَّحْمَنِ بْنِ سَالِمٍ عَنْ أَبِي بَصِيرٍ عَنْ أَبِي عَبْدِ اللَّهِ جَعْفَرِ بْنِ مُحَمَّدٍ

“Mūsā b. Muḥammad al-Qummī related to me in Shiraz in the year 313, from Saʿd b. ʿAbd Allāh al-Ashʿarī, from Bakr b. Ṣāliḥ, from ʿAbd al-Raḥmān b. Sālim, from Abū Baṣīr, from Jaʿfar b. Muḥammad.”

This particular route bypasses Kulaynī but rejoins the same Bakr–ʿAbd al-Raḥmān–Abū Baṣīr channel.

### Ṣadūq’s parallel

**كمال الدين**, `27045`, [1:311](https://lib.eshia.ir/27045/1/311).

> قَالَ عَبْدُ الرَّحْمَنِ بْنُ سَالِمٍ قَالَ أَبُو بَصِيرٍ لَوْ لَمْ تَسْمَعْ فِي دَهْرِكَ إِلَّا هَذَا الْحَدِيثَ لَكَفَاكَ فَصُنْهُ إِلَّا عَنْ أَهْلِهِ.

“ʿAbd al-Raḥmān b. Sālim said that Abū Baṣīr said, ‘If you had heard only this report in your lifetime, it would suffice you. Guard it except from those fit to receive it.’”

The beginning of this recension was not successfully retrieved. Its surviving conclusion confirms a shared lower channel.

**Result:** Three occurrences of the extended tradition converge at least at ʿAbd al-Raḥmān b. Sālim and Abū Baṣīr. The four machine-expanded chains of `alkafi-1385` do not create four independent documentary witnesses.

---

## A6. Jābir’s short tablet — multiple recensions

| Source | Arabic | Translation |
|---|---|---|
| **الكافي** `alkafi-1391`, [1:532](https://lib.eshia.ir/11005/1/532) | «فَعَدَدْتُ اثْنَيْ عَشَرَ آخِرُهُمُ الْقَائِمُ ع ثَلَاثَةٌ مِنْهُمْ مُحَمَّدٌ وَ ثَلَاثَةٌ مِنْهُمْ عَلِيٌ» | “I counted twelve. The last was the Qāʾim. Three were Muḥammad and three were ʿAlī.” |
| **من لا يحضره الفقيه** `faqih-5400`, [4:180](https://lib.eshia.ir/11021/4/180) | «فَعَدَدْتُ اِثْنَيْ عَشَرَ أَحَدُهُمْ اَلْقَائِمُ ثَلاَثَةٌ مِنْهُمْ مُحَمَّدٌ وَ أَرْبَعَةٌ مِنْهُمْ عَلِيٌّ» | “I counted twelve. One of them was the Qāʾim. Three were Muḥammad and four were ʿAlī.” |
| **كمال الدين** `27045`, [1:269](https://lib.eshia.ir/27045/1/269) | «فَعَدَدْتُ اثْنَيْ عَشَرَ آخِرُهُمُ الْقَائِمُ ثَلَاثَةٌ مِنْهُمْ مُحَمَّدٌ وَ أَرْبَعَةٌ مِنْهُمْ عَلِيٌّ» | “I counted twelve, the last being the Qāʾim. Three were Muḥammad and four were ʿAlī.” |
| **كمال الدين** `27045`, [1:311–312](https://lib.eshia.ir/27045/1/312) | «لَوْحٌ مَكْتُوبٌ فِيهِ أَسْمَاءُ الْأَوْصِيَاءِ فَعَدَدْتُ اثْنَيْ عَشَرَ آخِرُهُمُ الْقَائِمُ» | “A tablet containing the names of the successors. I counted twelve, the last being the Qāʾim.” |
| **كمال الدين** `27045`, [1:313](https://lib.eshia.ir/27045/1/313) | «فَعَدَدْتُ اثْنَيْ عَشَرَ اسْماً آخِرُهُمُ الْقَائِمُ ثَلَاثَةٌ مِنْهُمْ مُحَمَّدٌ وَ أَرْبَعَةٌ مِنْهُمْ عَلِيٌّ» | “I counted twelve names, the last being the Qāʾim. Three were Muḥammad and four were ʿAlī.” |
| **الغيبة للطوسي** `15084`, [1:139](https://lib.eshia.ir/15084/1/139) | «فَعَدَدْتُ اثْنَيْ عَشَرَ اسْماً آخِرُهُمْ الْقَائِمُ ثَلَاثَةٌ مِنْهُمْ مُحَمَّدٌ وَ ثَلَاثَةٌ مِنْهُمْ عَلِيٌ» | “I counted twelve names, the last being the Qāʾim. Three were Muḥammad and three were ʿAlī.” |

A further recension expressly explains the arithmetic.

**كمال الدين**, `27045`, [1:311](https://lib.eshia.ir/27045/1/311).

> هَذِهِ أَسْمَاءُ الْأَوْصِيَاءِ أَوَّلُهُمْ ابْنُ عَمِّي وَ أَحَدَ عَشَرَ مِنْ وُلْدِي آخِرُهُمُ الْقَائِمُ

“These are the names of the successors. The first is my cousin, followed by eleven of my descendants, the last of whom is the Qāʾim.”

### Transmission families

**Family 1**

Ibn Maḥbūb → Abū al-Jārūd → Abū Jaʿfar → Jābir al-Anṣārī.

This includes al-Kāfī, al-Faqīh and three identified Kamāl al-Dīn occurrences.

**Family 2**

Jaʿfar b. Muḥammad b. Mālik → differing intermediaries → ʿAbd Allāh b. al-Qāsim → differing intermediaries → Abū al-Safātij → Jābir al-Juʿfī / Jābir b. Yazīd → Abū Jaʿfar → Jābir al-Anṣārī.

This includes Kamāl al-Dīn 1:311 and Ṭūsī 1:139.

**Family 3, abbreviated**

**كفاية الأثر**, `16054`, [1:196](https://lib.eshia.ir/16054/1/196).

> حدثني أبو مروان عن أبي جعفر محمد بن علي( ع )عن جابر بن عبد الله الأنصاري قال‌ دخلت على فاطمة( ع )و في يدها لوح من زمرد أخضر و ذكر

“Abū Marwān related from Abū Jaʿfar Muḥammad b. ʿAlī, from Jābir al-Anṣārī, who said, ‘I entered upon Fāṭima and in her hand was a green emerald tablet,’ and he mentioned [the account].”

This provides an additional abbreviated tablet route. The retrieved passage does not reproduce the complete list.

**Count:** Seven explicit numerical tablet occurrences in the first two families, plus one abbreviated tablet witness. All ultimately converge on the Jābir–Abū Jaʿfar account. They do not establish seven or eight independent eyewitnesses.

### Important graph-resolution defect

The dossier for `alkafi-1391` maps `ابن محبوب` by approved override to **Aḥmad b. ʿAlī b. Maḥbūb**. The al-Faqīh dossier resolves the explicit `الحسن بن محبوب` to al-Ḥasan b. Maḥbūb.

Kamāl al-Dīn 1:311 and 1:313 explicitly supply the latter name.

This discrepancy requires reopening the person override before an exact cross-book convergence calculation.

---

## A7. Additional numbered pathways

| Source | Arabic | Translation |
|---|---|---|
| **الكافي** `alkafi-1386`, [1:529](https://lib.eshia.ir/11005/1/529) | «ثُمَّ يُكَمِّلُهُ اثْنَيْ عَشَرَ إِمَاماً تِسْعَةً مِنْ وُلْدِ الْحُسَيْنِ» | “He then completes it with twelve Imams, nine descended from al-Ḥusayn.” |
| **الكافي** `alkafi-1387`, [1:529–530](https://lib.eshia.ir/11005/1/530) | «إِنَّ لِمُحَمَّدٍ اثْنَيْ عَشَرَ إِمَامَ عَدْلٍ» | “Muḥammad has twelve just Imams.” |
| **الكافي** `alkafi-1390`, [1:531–532](https://lib.eshia.ir/11005/1/532) | «إِنَّ لِهَذِهِ الْأُمَّةِ اثْنَيْ عَشَرَ إِمَاماً هُدًى مِنْ ذُرِّيَّةِ نَبِيِّهَا وَ هُمْ مِنِّي» | “This community has twelve guiding Imams from the descendants of its Prophet, and they are from me.” |
| **الكافي** `alkafi-1392`, [1:532](https://lib.eshia.ir/11005/1/532) | «وَ جَعَلَ مِنْ بَعْدِهِ اثْنَيْ عَشَرَ وَصِيّاً» | “He appointed twelve successors after him.” |
| **الكافي** `alkafi-1393`, [1:532–533](https://lib.eshia.ir/11005/1/533) | «أَنَا وَ أَحَدَ عَشَرَ مِنْ صُلْبِي أَئِمَّةٌ مُحَدَّثُونَ» | “I and eleven from my loins are divinely addressed Imams.” |
| **الكافي** `alkafi-1397`, [1:533](https://lib.eshia.ir/11005/1/533) | «يَكُونُ تِسْعَةُ أَئِمَّةٍ بَعْدَ الْحُسَيْنِ بْنِ عَلِيٍّ تَاسِعُهُمْ قَائِمُهُمْ» | “There will be nine Imams after al-Ḥusayn b. ʿAlī. Their ninth is their Qāʾim.” |
| **الكافي** `alkafi-1398`, [1:533](https://lib.eshia.ir/11005/1/533) | «نَحْنُ اثْنَا عَشَرَ إِمَاماً مِنْهُمْ حَسَنٌ وَ حُسَيْنٌ ثُمَّ الْأَئِمَّةُ مِنْ وُلْدِ الْحُسَيْنِ» | “We are twelve Imams, among whom are Ḥasan and Ḥusayn, followed by the Imams descended from Ḥusayn.” |

`alkafi-1397` deserves attention under a purely structural screen because the printed chain is explicit:

> عَلِيُّ بْنُ إِبْرَاهِيمَ عَنْ أَبِيهِ عَنِ ابْنِ أَبِي عُمَيْرٍ عَنْ سَعِيدِ بْنِ غَزْوَانَ عَنْ أَبِي بَصِيرٍ عَنْ أَبِي جَعْفَرٍ

“ʿAlī b. Ibrāhīm, from his father, from Ibn Abī ʿUmayr, from Saʿīd b. Ghazwān, from Abū Baṣīr, from Abū Jaʿfar.”

The search did not resolve every personal identification. Its numerical precision is nevertheless substantial.

### The attributed Ibn Bābawayh collection

**الإمامة والتبصرة**, `70349`, [1:134, no.146](https://lib.eshia.ir/70349/1/134).

> سعد بن عبد الله ، عن محمد بن عيسى بن عبيد ، عن محمد بن الفضيل عن أبي حمزة ، عن أبي جعفر عليه‌السلام

> وجعل من بعده الاثني عشر وصيا منهم من مضى ومنهم من بقي

“Saʿd b. ʿAbd Allāh, from Muḥammad b. ʿĪsā b. ʿUbayd, from Muḥammad b. al-Fuḍayl, from Abū Ḥamza, from Abū Jaʿfar” … “He appointed twelve successors after him, some of whom have passed and some of whom remain.”

This parallels `alkafi-1392` from Muḥammad b. ʿĪsā downward.

However, the volume at [1:97](https://lib.eshia.ir/70349/1/97) explicitly begins:

> المستدرك. لامامة والتبصرة من الحيرة في ما رواه الصدوق عن والده ( المؤلف ره ) في تمام هذا الموضوع.

“Supplement to al-Imāma wa-l-Tabṣira concerning what al-Ṣadūq narrated from his father, the author, to complete this subject.”

Consequently, p.134 cannot be treated as independently preserved original text of the father's book without further recension analysis.

---

## A8. Named lists in later specialist compilations

**كفاية الأثر**, `16054`, [1:195–196](https://lib.eshia.ir/16054/1/195).

The report through Sahl b. Saʿd represents Fāṭima as narrating a sequential designation:

> فإذا مضى علي فابنه الحسن‌ أَوْلى‌ بِالْمُؤْمِنِينَ مِنْ أَنْفُسِهِمْ‌ فإذا مضى الحسن فالقائم المهدي‌ أَوْلى‌ بِالْمُؤْمِنِينَ مِنْ أَنْفُسِهِمْ‌

“When ʿAlī passes away, his son al-Ḥasan has greater authority over the believers than they have over themselves. When al-Ḥasan passes away, the Qāʾim al-Mahdī has that authority.”

**مقتضب الأثر**, `16063`, [1:31](https://lib.eshia.ir/16063/1/31).

> عَلِيُّ بْنُ أَبِي طَالِبٍ؛ وَ الْحَسَنُ بْنُ عَلِيٍّ؛ وَ الْحُسَيْنُ بْنُ عَلِيٍّ، وَ عَلِيُّ بْنُ الْحُسَيْنِ؛ وَ مُحَمَّدُ بْنُ عَلِيٍّ؛ وَ جَعْفَرُ بْنُ مُحَمَّدٍ؛ وَ مُوسَى بْنُ جَعْفَرٍ؛ وَ عَلِيُّ بْنُ مُوسَى، وَ مُحَمَّدُ بْنُ عَلِيٍّ، وَ عَلِيُّ بْنُ مُحَمَّدٍ، وَ الْحَسَنُ بْنُ عَلِيٍّ؛ وَ الْخَلَفُ مِنْهُمُ الْحُجَّةُ لِلَّهِ

“ʿAlī b. Abī Ṭālib, al-Ḥasan b. ʿAlī, al-Ḥusayn b. ʿAlī, ʿAlī b. al-Ḥusayn, Muḥammad b. ʿAlī, Jaʿfar b. Muḥammad, Mūsā b. Jaʿfar, ʿAlī b. Mūsā, Muḥammad b. ʿAlī, ʿAlī b. Muḥammad, al-Ḥasan b. ʿAlī, and their successor, God's proof.”

The passage explicitly provides eleven personal names and a final title. The connecting page containing the preceding chain was unavailable after the transport failure. Its independence is therefore unresolved.

---

## A9. Direct designation of al-Ḥasan al-ʿAskarī

| Source | Arabic | Translation |
|---|---|---|
| **الكافي** `alkafi-845`, [1:325–326](https://lib.eshia.ir/11005/1/326) | «فَقَالَ لَا صَاحِبُكُمْ بَعْدِيَ الْحَسَنُ» | “He said, ‘No. Your master after me is al-Ḥasan.’” |
| **الكافي** `alkafi-849`, [1:326](https://lib.eshia.ir/11005/1/326) | «عَهْدِي إِلَى الْأَكْبَرِ مِنْ وَلَدَيَّ» | “My covenant is with the elder of my two sons.” |
| **الكافي** `alkafi-853`, [1:327](https://lib.eshia.ir/11005/1/327) | «وَ أَبُو مُحَمَّدٍ ابْنِي الْخَلَفُ مِنْ بَعْدِي عِنْدَهُ عِلْمُ مَا يُحْتَاجُ إِلَيْهِ وَ مَعَهُ آلَةُ الْإِمَامَةِ» | “Abū Muḥammad, my son, is my successor. He possesses the necessary knowledge and the instrument of the Imamate.” |
| **الكافي** `alkafi-855`, [1:328](https://lib.eshia.ir/11005/1/328) | «وَ صَاحِبُكَ بَعْدِي أَبُو مُحَمَّدٍ ابْنِي» | “Your master after me is Abū Muḥammad, my son.” |
| **الكافي** `alkafi-856`, [1:328](https://lib.eshia.ir/11005/1/328) | «الْخَلَفُ مِنْ بَعْدِيَ الْحَسَنُ» | “The successor after me is al-Ḥasan.” |

There are multiple distinct reported recipients. The compiler-side concentration is significant, especially through ʿAlī b. Muḥammad and Isḥāq b. Muḥammad.

The last report expressly contains `عمن ذكره`, an unnamed intermediary.

---

## A10. Direct testimony concerning al-ʿAskarī’s successor

| Source | Arabic | Translation |
|---|---|---|
| **الكافي** `alkafi-857`, [1:328](https://lib.eshia.ir/11005/1/328) | «خَرَجَ إِلَيَّ مِنْ أَبِي مُحَمَّدٍ قَبْلَ مُضِيِّهِ بِسَنَتَيْنِ يُخْبِرُنِي بِالْخَلَفِ مِنْ بَعْدِهِ» | “A communication came to me from Abū Muḥammad two years before his death informing me of his successor.” |
| **الكافي** `alkafi-858`, [1:328](https://lib.eshia.ir/11005/1/328) | «يَا سَيِّدِي هَلْ لَكَ وَلَدٌ فَقَالَ نَعَمْ» | “My master, do you have a child? He answered, ‘Yes.’” |
| **الكافي** `alkafi-859`, [1:328](https://lib.eshia.ir/11005/1/328) | «أَرَانِي أَبُو مُحَمَّدٍ ابْنَهُ وَ قَالَ هَذَا صَاحِبُكُمْ مِنْ بَعْدِي» | “Abū Muḥammad showed me his son and said, ‘This is your master after me.’” |
| **الكافي** `alkafi-861`, [1:329](https://lib.eshia.ir/11005/1/329) | «وَ وُلِدَ لَهُ وَلَدٌ سَمَّاهُ م‌ح‌م‌د فِي سَنَةِ سِتٍّ وَ خَمْسِينَ وَ مِائَتَيْنِ» | “A child was born to him whom he named M-ḥ-m-d in the year 256.” |
| **الكافي** `alkafi-865`, [1:330–331](https://lib.eshia.ir/11005/1/331) | «حَدَّثَتْنِي حَكِيمَةُ ابْنَةُ مُحَمَّدِ بْنِ عَلِيٍّ وَ هِيَ عَمَّةُ أَبِيهِ‌ أَنَّهَا رَأَتْهُ لَيْلَةَ مَوْلِدِهِ وَ بَعْدَ ذَلِكَ» | “Ḥakīma, daughter of Muḥammad b. ʿAlī and his father's paternal aunt, related to me that she saw him on the night of his birth and thereafter.” |
| **كمال الدين** `27045`, [2:434](https://lib.eshia.ir/27045/2/434) | «وُلِدَ لَنَا مَوْلُودٌ فَلْيَكُنْ عِنْدَكَ مَسْتُوراً وَ عَنْ جَمِيعِ النَّاسِ مَكْتُوماً» | “A child has been born to us. Keep this concealed with you and hidden from everyone.” |

The most direct combined sighting and designation is `alkafi-859`.

Its chain:

> عَلِيُّ بْنُ مُحَمَّدٍ عَنْ جَعْفَرِ بْنِ مُحَمَّدٍ الْكُوفِيِّ عَنْ جَعْفَرِ بْنِ مُحَمَّدٍ الْمَكْفُوفِ عَنْ عَمْرٍو الْأَهْوَازِيِّ

“ʿAlī b. Muḥammad → Jaʿfar b. Muḥammad al-Kūfī → Jaʿfar b. Muḥammad al-Makfūf → ʿAmr al-Ahwāzī.”

The dossier resolves the final three nodes and retains the opening ʿAlī b. Muḥammad as ambiguous.

The letter in Kamāl al-Dīn is a reported document. Its original physical handwriting was not supplied.

---

# BUCKET B — Counter-evidence, collisions and friction

## B1. Eleven versus twelve descendants

This is a substantive textual collision within related transmission families.

### First pair

**الأصول الستة عشر**, `86022`, [1:139](https://lib.eshia.ir/86022/1/139).

> مِن ولدي أحد عشر نقيباً

“Eleven leaders from my descendants.”

**الكافي**, `alkafi-1400`, [1:534](https://lib.eshia.ir/11005/1/534).

> مِنْ وُلْدِيَ اثْنَا عَشَرَ نَقِيباً

“Twelve leaders from my descendants.”

Both versions use an elevated or interrupted attribution through Abū Saʿīd.

### Second pair

**الأصول الستة عشر**, `86022`, [1:140](https://lib.eshia.ir/86022/1/140).

> إنّي وأحد عشر من ولدي وأنت يا عليّ رِزّ الأرض

“I, eleven of my descendants, and you, ʿAlī, are the supports of the earth.”

**الكافي**, `alkafi-1399`, [1:534](https://lib.eshia.ir/11005/1/534).

> إِنِّي وَ اثْنَيْ عَشَرَ مِنْ وُلْدِي وَ أَنْتَ يَا عَلِيُّ زِرُّ الْأَرْضِ

“I, twelve of my descendants, and you, ʿAlī, are the supports of the earth.”

The shared channel is ʿAbbād/Abū Saʿīd → ʿAmr b. Thābit → Abū al-Jārūd → Abū Jaʿfar.

**الغيبة للطوسي**, `15084`, [1:139](https://lib.eshia.ir/15084/1/139), preserves a particularly revealing mixed reading:

> إِنِّي وَ أَحَدَ عَشَرَ مِنْ وُلْدِي وَ أَنْتَ يَا عَلِيُّ زِرُّ الْأَرْضِ

“I, eleven of my descendants, and you, ʿAlī, are the supports of the earth.”

Yet it subsequently says:

> فَإِذَا ذَهَبَ الِاثْنَا عَشَرَ مِنْ وُلْدِي سَاخَتِ الْأَرْضُ بِأَهْلِهَا

“When the twelve of my descendants depart, the earth will sink with its inhabitants.”

The numerical inconsistency exists within the retrieved printed text itself.

**Finding:** There is positive evidence of instability in numerical wording. The direction of alteration remains unresolved. Neither deliberate fabrication nor a particular original reading follows automatically.

---

## B2. Seven successors followed by additional Mahdīs

**الأصول الستة عشر**, `86022`, [1:268](https://lib.eshia.ir/86022/1/268).

> إنّ منّا بعد الرسول سبعةَ أوصياءَ أئمّةً مفترَضةً طاعتُهم ، سابعهم القائم إن شاء

“From among us after the Messenger are seven successors, Imams whose obedience is obligatory. Their seventh is the Qāʾim, God willing.”

The same passage continues:

> ثمّ بعد القائم أحد عشر مهديّاً من ولد الحسين

“Then after the Qāʾim there will be eleven Mahdīs from the descendants of al-Ḥusayn.”

It also says:

> ثمّ بعدي إمامكم وقائمكم إن شاء الله

“Then after me comes your Imam and your Qāʾim, God willing.”

The apparatus preserves an attempted harmonization:

> الوجه فيه أنّ ابتداء العدد من أبي عبد الله ( عليه السلام ) وهذه من شبهات الواقفة

“The explanation is that the count begins with Abū ʿAbd Allāh, and this is among the objections of the Wāqifa.”

That explanation belongs to the marginal discussion. It cannot replace the surface wording of the report.

The preceding chain and incipit remain `NOT_RETRIEVED`.

### A later alternative formulation

**الغيبة للطوسي**, `15084`, [1:151](https://lib.eshia.ir/15084/1/151).

> فَذَلِكَ اثْنَا عَشَرَ إِمَاماً ثُمَّ يَكُونُ مِنْ بَعْدِهِ اثْنَا عَشَرَ مَهْدِيّاً

“That makes twelve Imams. Then, after him, there will be twelve Mahdīs.”

This witness distinguishes the categories of Imams and subsequent Mahdīs. It complicates assumptions that every tradition necessarily ends all divinely guided succession with the twelfth Imam.

It cannot independently validate the seven-plus-eleven reading.

---

## B3. Three ʿAlīs versus four, and one Qāʾim versus the last Qāʾim

The short tablet witnesses in A6 contain three distinct variations:

| Reading | Witnesses |
|---|---|
| Three named ʿAlī | `alkafi-1391`, Ṭūsī `15084` 1:139 |
| Four named ʿAlī | `faqih-5400`, Kamāl `27045` 1:269, 312, 313 |
| The last is the Qāʾim | Al-Kāfī and the specified Kamāl versions |
| One of them is the Qāʾim | `faqih-5400` |

The apparatus of **الكافي**, `alkafi-1391`, [1:532](https://lib.eshia.ir/11005/1/532), explains:

> ثلاثة منهم أي من الاولاد لا من الجميع، فان المسمى بعلى من الجميع أربعة.

“Three of them means among the descendants, rather than among everyone, because four of the whole group bear the name ʿAlī.”

This is a plausible harmonization. It is a commentary on the wording, not a separately transmitted reading.

The explicit alternative in Kamāl al-Dīn 1:311 supplies a coherent first-cousin-plus-eleven-descendants formulation. It remains necessary to determine which wording is earlier.

---

## B4. Ismāʿīl, Mūsā and *badāʾ*

### B4.1. An early attributed collection preserves unfulfilled succession wishes

**الأصول الستة عشر**, `86022`, [1:196, no.166](https://lib.eshia.ir/86022/1/196).

> زيد ، عن عبيد بن زرارةُ ، عن أبي عبد الله ( عليه السلام ) ، قال :  
> ما بدا الله بداء أعظم من بداء بدا له في إسماعيلَ ابني

“Zayd, from ʿUbayd b. Zurāra, from Abū ʿAbd Allāh, who said that no manifestation of badāʾ was greater than that concerning his son Ismāʿīl.”

The next report, **الأصول الستة عشر**, `86022`, [1:196–197, no.167](https://lib.eshia.ir/86022/1/197), states:

> إنّي ناجيت الله ونازلته في إسماعيل ابني أن يكون من بعدي فأبى ربّي إلاّ أن يكون موسى ابني

“I privately pleaded with God concerning my son Ismāʿīl, that he might succeed me, but my Lord would allow only my son Mūsā.”

Another on the same page says:

> ما زِلت أبتهل إلى الله عزّ وجلّ في إسماعيل ابني أن يحييه لي ويكونَ القيّمَ من بعدي

“I continued to implore God concerning my son Ismāʿīl, that He might keep him alive for me and make him the one in charge after me.”

These statements distinguish an expressed desire from the ultimate succession. They are difficult to reconcile with the strongest proposition that every Imam openly possessed and communicated an immutable, exhaustive succession schedule.

They do not themselves say that Ismāʿīl had received an irrevocable formal designation.

### B4.2. A competing identification of the Qāʾim

**قرب الإسناد**, `27041`, [1:374, no.1330](https://lib.eshia.ir/27041/1/374).

> أحمد بن محمد بن عيسى ، عن أحمد بن محمد بن أبي نصر قال : سمعت الرضا عليه‌السلام يقول : « يزعم ابن أبي حمزة أن جعفرا زعم أن أبي القائم وما علم جعفر بما يحدث من أمر الله »

“Aḥmad b. Muḥammad b. ʿĪsā, from Aḥmad b. Muḥammad b. Abī Naṣr, who heard al-Riḍā say, ‘Ibn Abī Ḥamza claims that Jaʿfar asserted that my father was the Qāʾim. What did Jaʿfar know of what God would bring about?’”

The parallel, **قرب الإسناد**, `27041`, [1:391, no.1370](https://lib.eshia.ir/27041/1/391), has:

> بالاسناد ، قال : سمعت الرضا عليه‌السلام يقول : « يزعم ابن أبي حمزة أن أبي القائم وما علم جعفر بما يحدث من أمر الله »

“Through the preceding chain, he said that he heard al-Riḍā say, ‘Ibn Abī Ḥamza claims that my father is the Qāʾim. What did Jaʿfar know of what God would bring about?’”

The second version omits part of the attribution.

This is evidence that a competing identification was remembered and contested. It represents the opponent's position through a rebuttal.

The second occurrence has an abbreviated chain heading, and the edition is digitally uncorrected.

---

## B5. Real confusion following Jaʿfar al-Ṣādiq’s death

**الكافي**, `alkafi-922`, [1:351–352](https://lib.eshia.ir/11005/1/351).

The printed channel is Muḥammad b. Yaḥyā → Aḥmad b. Muḥammad b. ʿĪsā → Abū Yaḥyā al-Wāsiṭī → Hishām b. Sālim.

> كُنَّا بِالْمَدِينَةِ بَعْدَ وَفَاةِ أَبِي عَبْدِ اللَّهِ ع أَنَا وَ صَاحِبُ الطَّاقِ وَ النَّاسُ مُجْتَمِعُونَ عَلَى عَبْدِ اللَّهِ بْنِ جَعْفَرٍ أَنَّهُ صَاحِبُ الْأَمْرِ بَعْدَ أَبِيهِ

“After Abū ʿAbd Allāh died, Ṣāḥib al-Ṭāq and I were in Medina. People had gathered around ʿAbd Allāh b. Jaʿfar, believing him to hold authority after his father.”

The stated basis was:

> إِنَّ الْأَمْرَ فِي الْكَبِيرِ مَا لَمْ تَكُنْ بِهِ عَاهَةٌ

“Authority belongs to the eldest unless he has a defect.”

After testing him on zakāt, the narrators say:

> فَخَرَجْنَا مِنْ عِنْدِهِ ضُلَّالًا لَا نَدْرِي إِلَى أَيْنَ نَتَوَجَّهُ

“We left him bewildered, not knowing where to turn.”

> بَاكِينَ حَيَارَى لَا نَدْرِي إِلَى أَيْنَ نَتَوَجَّهُ وَ لَا مَنْ نَقْصِدُ

“Weeping and perplexed, we did not know where to turn or whom to approach.”

The narrative ends with acceptance of Mūsā among many adherents, while preserving dissent:

> فَكُلُّ مَنْ دَخَلَ عَلَيْهِ قَطَعَ إِلَّا طَائِفَةَ عَمَّارٍ وَ أَصْحَابَهُ

“Everyone who entered upon him became convinced, except the group of ʿAmmār and his companions.”

**Historical weight:** This is especially strong evidence against universal access to an unambiguous succession list. Its apologetic ending also provides an internal explanation for how Mūsā’s authority was recognized through testing.

The dossier retained unresolved or ambiguous identities for Aḥmad b. Muḥammad b. ʿĪsā and Abū Yaḥyā al-Wāsiṭī.

---

## B6. Al-ʿAskarī’s designation occurred amid competing expectations

This material is particularly important because the same collection supplies both the designation and the difficulty.

### The recognition was delayed

**الكافي**, `alkafi-846`, [1:326](https://lib.eshia.ir/11005/1/326).

> وَ لَمْ نَعْرِفْ أَبَا مُحَمَّدٍ قَبْلَ ذَلِكَ

“We had not recognized Abū Muḥammad before that.”

### The death of Muḥammad b. ʿAlī changes the situation

**الكافي**, `alkafi-847` and `alkafi-848`, [1:326](https://lib.eshia.ir/11005/1/326).

> يَا بُنَيَّ أَحْدِثْ لِلَّهِ شُكْراً فَقَدْ أَحْدَثَ فِيكَ أَمْراً

“My son, renew your gratitude to God, for He has brought about a matter concerning you.”

These are recorded through different immediate transmission channels.

### A witness expected the other son

**الكافي**, `alkafi-850`, [1:326](https://lib.eshia.ir/11005/1/326).

> وَ أَبُو جَعْفَرٍ ابْنُهُ فِي الْأَحْيَاءِ وَ أَنَا أَظُنُّ أَنَّهُ هُوَ

“His son Abū Jaʿfar was alive, and I thought he was the one.”

The instruction was:

> لَا تَخُصُّوا أَحَداً حَتَّى يَخْرُجَ إِلَيْكُمْ أَمْرِي

“Do not single anyone out until my instruction reaches you.”

The narrator subsequently explains:

> وَ كَانَ أَبُو مُحَمَّدٍ أَكْبَرَ مِنْ أَبِي جَعْفَرٍ

“Abū Muḥammad was older than Abū Jaʿfar.”

This qualifies simplistic readings of the eldest-son principle.

### Recognition at the mourning gathering

**الكافي**, `alkafi-851`, [1:326–327](https://lib.eshia.ir/11005/1/327).

> وَ نَحْنُ لَا نَعْرِفُهُ

“We did not recognize him.”

> فَيَوْمَئِذٍ عَرَفْنَاهُ وَ عَلِمْنَا أَنَّهُ قَدْ أَشَارَ إِلَيْهِ بِالْإِمَامَةِ وَ أَقَامَهُ مَقَامَهُ

“On that day we recognized him and understood that he had indicated him for the Imamate and appointed him in his place.”

The route includes a group of Hāshimites and an unspecified `وغيره`. The reported crowd size cannot be converted directly into independent isnāds.

### Explicit analogy to Ismāʿīl and Mūsā

**الكافي**, `alkafi-853`, [1:327](https://lib.eshia.ir/11005/1/327).

> نَعَمْ يَا أَبَا هَاشِمٍ بَدَا لِلَّهِ فِي أَبِي مُحَمَّدٍ بَعْدَ أَبِي جَعْفَرٍ ع‌ مَا لَمْ يَكُنْ يُعْرَفُ لَهُ كَمَا بَدَا لَهُ فِي مُوسَى بَعْدَ مُضِيِّ إِسْمَاعِيلَ مَا كَشَفَ بِهِ عَنْ حَالِهِ

“Yes, Abū Hāshim. God manifested concerning Abū Muḥammad after Abū Jaʿfar what had not previously been known of him, just as He manifested concerning Mūsā after Ismāʿīl's death that which disclosed his situation.”

The very report that explicitly establishes al-ʿAskarī’s succession in A9 also records prior uncertainty.

That makes it an important against-interest witness. Its evidential force is strongest against universal prior recognition.

---

## B7. The succession crisis after al-ʿAskarī

### B7.1. The official understanding was that he left no child

**الكافي**, `alkafi-863`, [1:329–330](https://lib.eshia.ir/11005/1/330).

> فَإِنَّ الْأَمْرَ عِنْدَ السُّلْطَانِ أَنَّ أَبَا مُحَمَّدٍ مَضَى وَ لَمْ يُخَلِّفْ وَلَداً وَ قَسَّمَ مِيرَاثَهُ وَ أَخَذَهُ مَنْ لَا حَقَّ لَهُ فِيهِ

“The understanding of the authorities is that Abū Muḥammad died without leaving a child. His inheritance was divided, and someone without a right to it took it.”

The same account contains the speaker's positive claim that he saw the successor:

> أَنْتَ رَأَيْتَ الْخَلَفَ مِنْ بَعْدِ أَبِي مُحَمَّدٍ ع فَقَالَ إِي وَ اللَّهِ

“Have you seen the successor after Abū Muḥammad? He replied, ‘Yes, by God.’”

The practical reason given for secrecy is:

> وَ إِذَا وَقَعَ الِاسْمُ وَقَعَ الطَّلَبُ

“Once the name becomes known, the search will begin.”

This is a meaningful explanation for concealment within the report. The same report establishes that public verification was difficult.

The corroborating addition by Kulaynī has an explicit defect:

> وَ حَدَّثَنِي شَيْخٌ مِنْ أَصْحَابِنَا ذَهَبَ عَنِّي اسْمُهُ

“A shaykh from our companions whose name I have forgotten related to me.”

### B7.2. Authorities sought evidence of a child

**الكافي**, `11005`, [1:505](https://lib.eshia.ir/11005/1/505). Exact public ID `NOT_RETRIEVED`.

> وَ طَلَبُوا أَثَرَ وَلَدِهِ وَ جَاءُوا بِنِسَاءٍ يَعْرِفْنَ الْحَمْلَ فَدَخَلْنَ إِلَى جَوَارِيهِ يَنْظُرْنَ إِلَيْهِنَّ فَذَكَرَ بَعْضُهُنَّ أَنَّ هُنَاكَ جَارِيَةً بِهَا حَمْلٌ

“They sought evidence of his child and brought women knowledgeable about pregnancy. They entered among his slave women to examine them, and some reported that one of the women was pregnant.”

This independently illustrates the nature of the narrated succession investigation. Its relationship to the other accounts still requires full parsing.

### B7.3. Jaʿfar’s denial

**الكافي**, `alkafi-873`, [1:331–332](https://lib.eshia.ir/11005/1/332).

> إِنَّ جَعْفَراً زَعَمَ أَنَّ أَبَاكَ مَضَى وَ لَا وَلَدَ لَهُ

“Jaʿfar claimed that your father died without a child.”

The channel contains:

> عَنْ بَعْضِ جَلَاوِزَةِ السَّوَادِ

“From one of the unidentified officers of the Sawād.”

### B7.4. Jaʿfar was allegedly a witness himself

**الكافي**, `alkafi-871`, [1:331](https://lib.eshia.ir/11005/1/331).

> لَمْ أَرَهُ وَ لَكِنْ رَآهُ غَيْرِي

“I have not seen him, but someone else has.”

> قَدْ رَآهُ جَعْفَرٌ مَرَّتَيْنِ

“Jaʿfar saw him twice.”

The speaker explicitly disclaims personal sight. This is indirect testimony about Jaʿfar.

### B7.5. Jaʿfar’s apparent recognition and displacement

**كمال الدين**, `27045`, [2:475](https://lib.eshia.ir/27045/2/475).

> وَ إِذَا أَنَا بِجَعْفَرِ بْنِ عَلِيٍّ أَخِيهِ بِبَابِ الدَّارِ وَ الشِّيعَةُ مِنْ حَوْلِهِ يُعَزُّونَهُ وَ يُهَنُّونَهُ

“I found his brother Jaʿfar b. ʿAlī at the door of the house, surrounded by Shiʿa offering condolences and congratulations.”

The narrative then represents a child as intervening:

> تَأَخَّرْ يَا عَمِّ فَأَنَا أَحَقُّ بِالصَّلَاةِ عَلَى أَبِي

“Stand back, uncle. I have a greater right to lead the prayer over my father.”

On [2:476](https://lib.eshia.ir/27045/2/476), Jaʿfar answers:

> وَ اللَّهِ مَا رَأَيْتُهُ قَطُّ وَ لَا أَعْرِفُهُ

“By God, I have never seen him before and do not know him.”

This collides with `alkafi-871` if both statements are read literally as claims about prior acquaintance. Different occasions or deliberate denial remain possible explanations. Neither was independently established.

### B7.6. Another dispute over whether a successor existed

**الغيبة للطوسي**, `15084`, [1:285](https://lib.eshia.ir/15084/1/285).

> تَشَاجَرَ ابْنُ أَبِي غَانِمٍ الْقَزْوِينِيُّ وَ جَمَاعَةٌ مِنَ الشِّيعَةِ فِي الْخَلَفِ فَذَكَرَ ابْنُ أَبِي غَانِمٍ أَنَّ أَبَا مُحَمَّدٍ ع مَضَى وَ لَا خَلَفَ لَهُ

“Ibn Abī Ghānim al-Qazwīnī and a group of Shiʿa disputed concerning the successor. Ibn Abī Ghānim maintained that Abū Muḥammad had died without a successor.”

The report proceeds to a purported written response from the *nāḥiya*. Its chain includes an unnamed `الشيخ الموثوق به بمدينة السلام`, “the trusted shaykh in the City of Peace.”

The description “trusted” cannot independently supply the missing identity.

---

## B8. The prohibition on naming the final Imam

### Explicit reports

**الكافي**, `alkafi-856`, [1:328](https://lib.eshia.ir/11005/1/328), repeated as `alkafi-878`, [1:332–333](https://lib.eshia.ir/11005/1/333).

> إِنَّكُمْ لَا تَرَوْنَ شَخْصَهُ وَ لَا يَحِلُّ لَكُمْ ذِكْرُهُ بِاسْمِهِ

“You will not see his person, and it is impermissible for you to mention him by name.”

> قُولُوا الْحُجَّةُ مِنْ آلِ مُحَمَّدٍ

“Say, ‘The Proof from the family of Muḥammad.’”

Both occurrences have the same unnamed intermediary.

**الكافي**, `alkafi-879`, [1:333](https://lib.eshia.ir/11005/1/333).

> إِنْ دَلَلْتُهُمْ عَلَى الِاسْمِ أَذَاعُوهُ وَ إِنْ عَرَفُوا الْمَكَانَ دَلُّوا عَلَيْهِ

“If I inform them of the name, they will publicize it. If they know the location, they will disclose it.”

**الكافي**, `alkafi-880`, [1:333](https://lib.eshia.ir/11005/1/333).

> لَا يُرَى جِسْمُهُ وَ لَا يُسَمَّى اسْمُهُ

“His body is not seen, and his name is not pronounced.”

**الكافي**, `alkafi-881`, [1:333](https://lib.eshia.ir/11005/1/333).

> صَاحِبُ هَذَا الْأَمْرِ لَا يُسَمِّيهِ بِاسْمِهِ إِلَّا كَافِرٌ.

“Only an unbeliever names the holder of this authority by his name.”

The last report is particularly significant because it is one of only two succession-cluster chains without a machine-flagged unresolved gap.

Its printed chain is:

> مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ الْحُسَيْنِ عَنِ الْحَسَنِ بْنِ مَحْبُوبٍ عَنِ ابْنِ رِئَابٍ عَنْ أَبِي عَبْدِ اللَّهِ

“Muḥammad b. Yaḥyā → Muḥammad b. al-Ḥusayn → al-Ḥasan b. Maḥbūb → Ibn Riʾāb → Abū ʿAbd Allāh.”

### Collision with named reports

`alkafi-1385` and `alkafi-861` expressly represent the name as `م‌ح‌م‌د`.

The apparatus of **الكافي**, [1:329](https://lib.eshia.ir/11005/1/329), acknowledges the convention:

> تقطيع الحروف لعدم جواز التسمية.

“Separating the letters because naming is impermissible.”

There is an observable tension between transmitting identifying information and prohibiting public naming. A restriction associated with danger could explain part of it. The categorical language of `alkafi-881` requires separate analysis.

---

## B9. The *ḥayra* and unstable duration of concealment

### A prediction with a finite timeframe

**الكافي**, `alkafi-891`, [1:338](https://lib.eshia.ir/11005/1/338).

> وَ لَكِنِّي فَكَّرْتُ فِي مَوْلُودٍ يَكُونُ مِنْ ظَهْرِي الْحَادِيَ عَشَرَ مِنْ وُلْدِي هُوَ الْمَهْدِيُّ

“I was thinking about a child descended from me, the eleventh of my descendants, who is the Mahdī.”

When asked how long the perplexity and concealment will last:

> سِتَّةَ أَيَّامٍ أَوْ سِتَّةَ أَشْهُرٍ أَوْ سِتَّ سِنِينَ

“Six days, six months or six years.”

The ending allows further contingency:

> يَفْعَلُ اللَّهُ ما يَشاءُ فَإِنَّ لَهُ بَدَاءَاتٍ وَ إِرَادَاتٍ وَ غَايَاتٍ وَ نِهَايَاتٍ

“God does what He wills, for He has manifestations, intentions, purposes and ends.”

### Nuʿmānī's differently worded recension

**الغيبة للنعماني**, `15220`, [1:60–61](https://lib.eshia.ir/15220/1/61).

> وَ لَكِنَّ فِكْرِي فِي مَوْلُودٍ يَكُونُ مِنْ ظَهْرِي‌ هُوَ الْمَهْدِيُّ

“My thought concerns a child descended from me who is the Mahdī.”

The question about the duration receives:

> سَبْتٌ مِنَ الدَّهْرِ

“A period of time.”

The printed main text omits the ordinal found in al-Kāfī. The apparatus preserves another reading involving the eleventh descendant.

Nuʿmānī introduces this route through Muḥammad b. Yaʿqūb. The chains substantially overlap, with a further name variant of Naṣr versus Mundhir b. Muḥammad b. Qābūs.

These are directly comparable recensions of substantially the same report. They preserve different levels of chronological precision.

---

## B10. The compilers explicitly acknowledge widespread uncertainty

### Ibn Bābawayh attribution

**الإمامة والتبصرة**, `70349`, [1:9](https://lib.eshia.ir/70349/1/9).

> ورأيت كثيرا ممن صح عقده ، وثبتت على دين الله وطأته ، وظهرت في الله خشيته ، قد أحادته الغيبة ، وطال عليه الأمد حتى دخلته الوحشة

“I saw many whose belief had been sound, whose footing in God's religion had been firm and whose fear of God was evident, whom the concealment had unsettled. The period became so prolonged that estrangement entered them.”

The stated purpose of the compilation includes:

> فجمعت أخبارا تكشف الحيرة وتجسم النعمة وتنبئ عن العدد ، وتؤنس من وحشة طول الأمد.

“I therefore collected reports that dispel perplexity, make the blessing manifest, disclose the number and bring comfort from the estrangement caused by the prolonged period.”

This is unusually important evidence concerning the purpose for which numbered reports were gathered.

### Nuʿmānī

**الغيبة للنعماني**, `15220`, [1:21](https://lib.eshia.ir/15220/1/21).

> و شكوا جميعا إلا القليل في إمام زمانهم و ولي أمرهم و حجة ربهم

“They all doubted, except a few, concerning the Imam of their time, the holder of their authority and the proof of their Lord.”

This is authorial rhetoric and cannot be converted into a demographic percentage. It nevertheless records perceived widespread doubt.

### Ṣadūq

**كمال الدين**, `27045`, [1:16](https://lib.eshia.ir/27045/1/16).

> و لقد كلمني رجل بمدينة السلام فقال لي إن الغيبة قد طالت و الحيرة قد اشتدت و قد رجع كثير عن القول بالإمامة لطول الأمد

“A man spoke to me in the City of Peace and said that the concealment had become prolonged, perplexity had intensified and many had abandoned belief in the Imamate because of the length of time.”

This is an interlocutor’s objection preserved by the compiler.

### Forensic conclusion

Three fourth-century sources explicitly make uncertainty, prolonged absence or the need to explain the number part of their literary context.

This supports a historical conclusion about the active consolidation and defence of the doctrine. It does not settle the origin date of every tradition collected for that purpose.

---

# 2. Controlled graph audit and deduplication

I executed `audit_claim_cluster` against two explicitly bounded Four Books populations.

| Engine metric | Twelve-Imam chapter and Faqīh tablet | Succession, sightings and naming |
|---|---:|---:|
| Public IDs | `alkafi-1383`–`1402`, `faqih-5400` | `alkafi-844`–`881` |
| Raw reports | 21 | 38 |
| Parsed chains | 30 | 46 |
| Chain nodes | 199 | 140 |
| Resolved nodes | 137 | 59 |
| Chains containing unresolved gaps | 29 | 44 |
| Mashyakha proposals | 1 | 0 |
| Distinct route components | 6 | 27 |
| Detected common links | 13 | 10 |

**Total audited population: 59 reports, 76 parsed chains, 73 chains with unresolved or ambiguous segments.**

A graph component is not equivalent to a fully independent historical transmission. An unresolved person may conceal a shared link. Conversely, an ambiguous node does not by itself establish interruption or unreliability.

### Main detected common links

| Engine person ID | Identity | Numbered-cluster reports |
|---:|---|---:|
| 11938 | محمد بن يحيى أبو جعفر العطار | 10 |
| 13940 | أبو الجارود | 3 |
| 4642 | زرارة بن أعين | 3 |
| 7781 | علي بن إبراهيم بن هاشم | 3 |
| 9985 | محمد بن أبي عمير زياد | 2 |
| 332 | إبراهيم بن هاشم | 2 |
| 5604 | سهل بن زياد | 2 |
| 8823 | عمرو بن ثابت | 2 |
| 14252 | أبو سعيد العصفوري | 2 |

For the succession cluster, 25 of the 38 raw printed chains begin explicitly with `علي بن محمد`. The person graph does not consolidate all of these under a confidently identified individual.

The raw wording therefore reveals a concentration that the resolved graph understates.

## 2.1. Manual cross-compilation deduplication

| Transmission unit | Raw occurrences compared | What remains |
|---|---:|---|
| Khiḍr succession report | 2 | One Barqī–Abū Hāshim family. |
| ʿAbbād light-creation report | 2 | One ʿAbbād–ʿAmr–Abū Ḥamza family. |
| ʿAbbād numerical leaders report | 2 | One explicitly interrupted family, with conflicting number. |
| ʿAbbād supports-of-earth report | 3 | One shared lower family with eleven/twelve variants. |
| Zurāra–Ibn Udhayna twelve-Imam report | 3 | One shared lower family in Baṣāʾir 340 and al-Kāfī 531, 533. |
| ʿUthmān b. ʿĪsā numerical encounter | 2 | One encounter tradition, with a chain discrepancy involving Samāʿa. |
| Extended Lawḥ | 3 | One confirmed overlapping lower route. |
| Short numerical Lawḥ | 7 | Two distinguishable intermediate families, converging on Abū Jaʿfar and Jābir. |
| Abū Ḥamza twelve-successors report | 2 | One overlapping lower route. |
| ʿAmr al-Ahwāzī sighting | 2 | One named transmission. |
| Ḥamdān al-Qalānisī testimony | 2 | One named transmission. |
| Persian household witness | 2 | One anonymous witness tradition with intermediary-name variation. |
| Dāwūd b. al-Qāsim naming prohibition | 2 | One route with an anonymous intermediary. |
| Aṣbagh concealment report | 2 | One extensively shared route with textual and personal-name variants. |

The entries describe comparisons within each family and should not be summed as mutually independent pathways.

### Specific duplicate examples

**الكافي**, `alkafi-859` [1:328](https://lib.eshia.ir/11005/1/328) and `alkafi-874` [1:332](https://lib.eshia.ir/11005/1/332).

> أَرَانِي أَبُو مُحَمَّدٍ ابْنَهُ وَ قَالَ هَذَا صَاحِبُكُمْ مِنْ بَعْدِي

“Abū Muḥammad showed me his son and said, ‘This is your master after me.’”

> أَرَانِيهِ أَبُو مُحَمَّدٍ ع وَ قَالَ هَذَا صَاحِبُكُمْ

“Abū Muḥammad showed him to me and said, ‘This is your master.’”

The chain is identical.

**الكافي**, `alkafi-860` [1:329](https://lib.eshia.ir/11005/1/329) and `alkafi-866` [1:331](https://lib.eshia.ir/11005/1/331).

> قَدْ مَضَى وَ لَكِنْ قَدْ خَلَّفَ فِيكُمْ مَنْ رَقَبَتُهُ مِثْلُ هَذِهِ

“He has passed away, but he has left among you someone whose neck is like this.”

Both transmit through Ḥamdān al-Qalānisī from al-ʿAmrī.

**الكافي**, `alkafi-862` [1:329](https://lib.eshia.ir/11005/1/329) and `alkafi-876` [1:332](https://lib.eshia.ir/11005/1/332).

> عَنْ رَجُلٍ مِنْ أَهْلِ فَارِسَ سَمَّاهُ

“From a man from Persia whom he named.”

The identity is absent from the surviving printed chain. The second version states:

> أَنَّهُمَا حَدَّثَاهُ فِي سَنَةِ تِسْعٍ وَ سَبْعِينَ وَ مِائَتَيْنِ

“That the two related it to him in the year 279.”

This supplies an internal transmission date after the crisis.

## 2.2. Additional manual chain problems

### Zurāra recensions

**الكافي**, `alkafi-1389`, [1:531](https://lib.eshia.ir/11005/1/531), and `alkafi-1396`, [1:533](https://lib.eshia.ir/11005/1/533).

> الِاثْنَا عَشَرَ الْإِمَامَ مِنْ آلِ مُحَمَّدٍ ع كُلُّهُمْ مُحَدَّثٌ

“The twelve Imams of the family of Muḥammad are all divinely addressed.”

Both converge on Ibn Udhayna → Zurāra. Baṣāʾir 1:340 supplies a corresponding route and variant names. The opening and conjunctions require manual reconstruction.

### Samāʿa insertion or omission

**الكافي**, `alkafi-1402`, [1:534–535](https://lib.eshia.ir/11005/1/534).

> عَنْ أَبِي طَالِبٍ عَنْ عُثْمَانَ بْنِ عِيسَى عَنْ سَمَاعَةَ بْنِ مِهْرَانَ قَالَ

“From Abū Ṭālib, from ʿUthmān b. ʿĪsā, from Samāʿa b. Mihrān, who said…”

Baṣāʾir 1:339 instead gives:

> حدثنا أبو طالب عن عثمان بن عيسى قال كنت انا وابو بصير ومحمد بن عمران

“Abū Ṭālib related from ʿUthmān b. ʿĪsā, who said, ‘I, Abū Baṣīr and Muḥammad b. ʿImrān…’”

The same scene has different first-person narrators in the two printed versions. This affects identification of the alleged eyewitness.

### Reused chain formula

**الكافي**, `alkafi-1394` and `alkafi-1395`, [1:533](https://lib.eshia.ir/11005/1/533).

> وَ بِهَذَا الْإِسْنَادِ

“And through this same chain.”

These cannot receive independent-chain credit from their separate report numbers. The preceding `alkafi-1393` contains multiple openings converging on al-Ḥasan b. al-ʿAbbās b. al-Ḥarīsh.

Nuʿmānī's corresponding version, **الغيبة**, `15220`, [1:60](https://lib.eshia.ir/15220/1/60), states:

> وَ أَخْبَرَنَا مُحَمَّدُ بْنُ يَعْقُوبَ الْكُلَيْنِيُّ عَنْ عِدَّةٍ مِنْ رِجَالِهِ

“Muḥammad b. Yaʿqūb al-Kulaynī informed us through a group of his transmitters.”

It shares the same core statement:

> أَنَا وَ أَحَدَ عَشَرَ مِنْ صُلْبِي أَئِمَّةٌ مُحَدَّثُونَ

“I and eleven from my loins are divinely addressed Imams.”

The route includes `الجريش` where al-Kāfī has `الحريش`, requiring textual reconciliation.

### Mashyakha

**من لا يحضره الفقيه**, `faqih-5400`, [4:180](https://lib.eshia.ir/11021/4/180), opens:

> وَ رَوَى الْحَسَنُ بْنُ مَحْبُوبٍ عَنْ أَبِي الْجَارُودِ

“Al-Ḥasan b. Maḥbūb narrated from Abū al-Jārūd.”

The engine returned:

- `mursal_opening`
- One Mashyakha proposal
- `review_status: proposed`
- Exact first-narrator matching
- [Mashyakha chapter 108](https://thaqalayn.net/chapter/38/1/108)

The proposed source reads:

> و ما كان فيه عن الحسن بن محبوب فقد رويته عن محمّد بن موسى بن المتوكّل- رضي اللّه عنه- عن عبد اللّه بن جعفر الحميريّ؛ و سعد بن عبد اللّه، عن أحمد بن محمّد ابن عيسى، عن الحسن بن محبوب‌.

“What I have narrated from al-Ḥasan b. Maḥbūb I transmitted from Muḥammad b. Mūsā b. al-Mutawakkil, from ʿAbd Allāh b. Jaʿfar al-Ḥimyarī and Saʿd b. ʿAbd Allāh, from Aḥmad b. Muḥammad b. ʿĪsā, from al-Ḥasan b. Maḥbūb.”

This is a proposed compiler-to-source expansion. The report's own printed opening remains abbreviated.

### Independence verdict

The engine returned six components for the numerical cluster and 27 for the succession cluster. It did not establish six or 27 fully disjoint historical routes.

**The exact maximum number of genuinely independent paths across the complete corpus is unresolved.** The manual family reductions above are the defensible counts available from the retrieved material.

---

# PASS 2 — Classical rijāl and methodological overlay

## 3. Narrator dossiers

The audit-engine transport closed while retrieving the narrator layer.

I attempted 131 named dossier lookups, followed by direct person-ID lookups and filtered searches against the classical rijāl sources. The calls returned `Transport closed`.

The failure occurred after the primary passages and both controlled graph clusters had already been retrieved.

### Required verdict matrix

| Load-bearing transmitter group | Najāshī `14028` | Kashshī `10241` | Ṭūsī `12146/14010` | Ibn al-Ghaḍāʾirī `27444` | Khulāṣa `14022` | Muʿjam `14036` |
|---|---|---|---|---|---|---|
| ʿAbbād, ʿAmr b. Thābit, Abū Sumayna | NR | NR | NR | NR | NR | NR |
| Bakr b. Ṣāliḥ, ʿAbd al-Raḥmān b. Sālim, Abū Baṣīr | NR | NR | NR | NR | NR | NR |
| Ibn Maḥbūb, Abū al-Jārūd, Jābir al-Anṣārī | NR | NR | NR | NR | NR | NR |
| Jaʿfar b. Muḥammad b. Mālik, Abū al-Safātij, Jābir al-Juʿfī | NR | NR | NR | NR | NR | NR |
| Barqī, Ṣaffār, Abū Hāshim | NR | NR | NR | NR | NR | NR |
| Zurāra, Ibn Udhayna, Ibn Ribāṭ, Ibn Samāʿa | NR | NR | NR | NR | NR | NR |
| ʿAlī b. Muḥammad, Isḥāq b. Muḥammad, Ibn Bilāl | NR | NR | NR | NR | NR | NR |
| Jaʿfar al-Kūfī, Jaʿfar al-Makfūf, ʿAmr al-Ahwāzī | NR | NR | NR | NR | NR | NR |
| Ḥimyarī, Aḥmad b. Isḥāq, al-ʿAmrī | NR | NR | NR | NR | NR | NR |
| Hishām b. Sālim, Abū Yaḥyā al-Wāsiṭī | NR | NR | NR | NR | NR | NR |

**NR = `NOT_RETRIEVED`.** Ibn al-Ghaḍāʾirī’s disputed-attribution warning is required by the brief. Its manifest record was not independently retrieved.

No positive or negative narrator verdict has been supplied from memory. Machine person-resolution decisions have not been converted into rijāl judgments.

---

## 4. Retrieved theological interpretations

These texts substantially clarify the methodological choices later scholars made.

### 4.1. Al-Ṣadūq and al-Mufīd differ on Ismāʿīl

**الاعتقادات**, `71470`, [1:41](https://lib.eshia.ir/71470/1/41).

`REFERENCE`, `reference_text`, digital warning null. Manifest requires identification of the speaker and exact chapter and cautions against inferring Qummī consensus.

> إذ اخترمه قبلي، ليعلم أنّه ليس بإمام بعدي

“He took him before me, so that it would be known that he was not the Imam after me.”

**تصحيح اعتقادات الإمامية**, `15141`, [1:66](https://lib.eshia.ir/15141/1/66).

`REFERENCE`, `reference_text`, digital warning null. Manifest requires pairing the quotation with its source and preserving omissions and respondent.

> فإنما أراد به ما ظهر من الله تعالى فيه من دفاع القتل عنه

“What he meant was what became manifest from God in averting his killing.”

Al-Mufīd goes on:

> كان القتل قد كتب على إسماعيل مرتين فسألت الله في دفعه عنه فدفعه.

“Being killed had been decreed for Ismāʿīl twice. I asked God to avert it from him, and He averted it.”

These explanations differ materially. One explains the manifestation through premature death clarifying succession. The other explains it through averting assassination.

Neither explanation should be silently inserted into the earlier report as its original wording.

### 4.2. Al-Mufīd’s definition of Imāmism

**أوائل المقالات**, `15133`, [1:38](https://lib.eshia.ir/15133/1/38).

`REFERENCE`, `reference_text`, digital warning null. Manifest requires distinction between the author's view, attributed majority and variant opinions.

> وأوجب النص الجلي والعصمة والكمال لكل إمام، ثم حصر الإمامة في ولد الحسين بن علي - عليهما السلام - وساقها إلى الرضا علي بن موسى

“He required explicit designation, infallibility and perfection for every Imam, then restricted the Imamate to the descendants of al-Ḥusayn b. ʿAlī and carried it through to al-Riḍā ʿAlī b. Mūsā.”

The passage concerns the evolution and application of a confessional designation. It is evidence for theological classification, not an early eyewitness list terminating with al-Riḍā.

### 4.3. Al-Murtaḍā explicitly separates existence from the explanation of concealment

**المقنع في الغيبة**, `27101`, [1:46](https://lib.eshia.ir/27101/1/46).

`REFERENCE`, `reference_text`, `digital_warning: checked_against_print`. Manifest explicitly distinguishes modal defence from historical evidence.

> إذا لم تثبت لنا إمامة ابن الحسن فلا كلام لنا في الغَيْبة ؛ لأنّا إنّما نتكلم في سبب غَيْبة مَنْ ثبتت إمامتُه وعُلِمَ وجودُه ، والكلام في وجوه غَيْبة مَنْ ليس بموجود هذيان.

“If the Imamate of the son of al-Ḥasan has not been established for us, we have no discussion concerning the concealment. We discuss the reason for the absence of someone whose Imamate has been established and whose existence is known. Discussing the reasons for the absence of someone who does not exist is nonsense.”

He adds:

> وإنْ لم تثبت لنا إمامته وعجزنا عن الدلالة على صحّتها ، فقد بطل قولنا بإمامة ابن الحسن

“If his Imamate is not established for us and we are unable to demonstrate its validity, our position concerning the Imamate of the son of al-Ḥasan is invalid.”

This is an exceptionally valuable methodological control.

Showing that concealment could be rationally possible does not by itself demonstrate the existence or appointment of the concealed person.

### 4.4. Al-Mufīd acknowledges Jaʿfar’s denial

**المسائل العشر في الغيبة**, `71825`, [1:65](https://lib.eshia.ir/71825/1/65).

`REFERENCE`, `reference_text`, digital warning null. Manifest requires separation of objector and response and comparison of alternate titles.

> وأسباب إنكاره خلفاً له من بعده، وجحد ولدٍ كان له في حياته

“The reasons for his denial that his brother had a successor after him, and his denial of a child who had existed during his lifetime.”

At [1:67](https://lib.eshia.ir/71825/1/67):

> إنكار جعفر بن علي لوجود ابن الحسن بن علي

“Jaʿfar b. ʿAlī's denial of the existence of the son of al-Ḥasan b. ʿAlī.”

This preserves knowledge of the denial alongside al-Mufīd's rejection of its validity. The author is defending a position.

### 4.5. Al-Ṭūsī’s explicit dependence on prior doctrinal premises

**الغيبة للطوسي**, `15084`, [1:222](https://lib.eshia.ir/15084/1/222).

> و أما القائلون بإمامة جعفر بن علي بعد أخيه ع. فقولهم باطل بما دللنا عليه من أنه يجب أن يكون الإمام معصوما لا يجوز عليه الخطأ

“As for those who maintain the Imamate of Jaʿfar b. ʿAlī after his brother, their position is invalid by what we have demonstrated concerning the necessity that the Imam be infallible and incapable of error.”

He then addresses the proposition that al-ʿAskarī had no child:

> و أما من قال لا ولد لأبي محمد ع فقوله يبطل بما دللنا عليه من إمامة الاثني عشر و سياقة الأمر فيهم

“As for whoever says that Abū Muḥammad had no child, his position is invalid by what we have demonstrated concerning the Imamate of the twelve and the succession of authority among them.”

This argument is explicitly conditional upon the antecedent proof of twelve. It can function within a theological demonstration.

A historical investigation must independently test that antecedent before using it to prove the existence of the final successor.

---

# 5. Four methodological rulebooks

The table applies the standards specified in the brief. The personal-verdict component of the first standard remains unavailable.

| Claim | Strict individual tawthīq | Akhbārī / contextual corroboration | Baghdad solitary-report scepticism | Historical-critical convergence |
|---|---|---|---|---|
| Numerical twelve doctrine circulated in early material | Unscored | Substantial contextual support | Numerical convergence merits investigation | Strong textual evidence by the third-century compilation stratum |
| A fully specified list circulated before 260 AH | Unscored | Supported by the Barqī report and later parallels | A single shared lower channel is insufficient by itself | Plausible, presently unverified |
| Extended Lawḥ preserves the original document verbatim | Unscored | Internally corroborated by the copying narrative | Insufficient independent documentary verification | One overlapping transmission family, original document unavailable |
| Eleven descendants plus ʿAlī | Unscored | Multiple mutually explanatory reports | Requires treatment of conflicting numerals | Strongly represented, but the wording varies |
| Al-ʿAskarī received designation | Unscored | Multiple supporting reports | Requires evaluation of shared openings and situational evidence | Considerable reported support, alongside prior uncertainty |
| Al-ʿAskarī had a son acknowledged privately | Unscored | Sightings, letters and concealment explanations reinforce one another | Independent corroboration remains necessary | Multiple preserved claims, uneven chain independence |
| The son was publicly identifiable as the twelfth Imam | Unscored | Concealment explains restricted access | Public verification remains limited | Evidence explicitly records public uncertainty |
| Every major disciple knew the succession in advance | Unscored | Requires substantial qualification through secrecy or limited disclosure | Contrary testimony is material | Strongly challenged by recorded confusion |
| Succession disputes and *ḥayra* occurred | Unscored | Explicitly acknowledged in the tradition | Supported by multiple kinds of testimony | Strong convergence across reports, prologues and polemics |

No authenticity grade in this table substitutes for the missing primary narrator records.

---

# 6. Evidence Ledger

## A. Textually secure findings

1. **The numerical doctrine exists in early attributed material.** Baṣāʾir 1:340 explicitly says `الاثنا عشر الائمة من آل محمد`.
2. **The ʿAbbād collection preserves an eleven-descendants-plus-ʿAlī formulation**, alongside an explicit terminal Qāʾim.
3. **Al-Kāfī preserves a claim of transmission ten years before the perplexity**, together with an internal objection concerning its route.
4. **The extended Lawḥ explicitly identifies al-Ḥasan and his son M-ḥ-m-d** in al-Kāfī 1:528.
5. **The sources preserve competing succession expectations**, including ʿAbd Allāh b. Jaʿfar, Ismāʿīl, competing identification of Mūsā as Qāʾim, and Jaʿfar b. ʿAlī.
6. **The fourth-century compilers acknowledge perplexity, disagreement and prolonged concealment.**
7. **There is demonstrable numerical and chronological textual variation**, including eleven versus twelve, three versus four ʿAlīs, and finite versus indeterminate concealment periods.

These are secure findings about the surviving record. Their respective narrated events require separate historical authentication.

## B. Claims requiring additional assumptions

- That every report attributed to an early transmitter preserves an unchanged pre-260 reading.
- That a report repeated across several compilations constitutes several independent witnesses.
- That Jābir's described copy of the tablet survives as an independently examinable contemporary document.
- That concealment alone establishes the existence of the particular person concealed.
- That theological necessity independently verifies a disputed historical birth.
- That all numerical discrepancies can be resolved through the preferred later interpretation.
- That the testimony of uncertainty proves the complete absence of earlier private designation.

## C. Exact outstanding work

| Priority | Missing verification |
|---|---|
| 1 | Restore the audit-engine transport and retrieve the 131 attempted narrator dossiers with source-specific Arabic verdicts. |
| 2 | Reconcile the `alkafi-1391` Ibn Maḥbūb override against explicit al-Ḥasan b. Maḥbūb parallels. |
| 3 | Parse `86022` 1:265–268 to establish the complete incipit and chain of the seven-successors report. |
| 4 | Inspect `86022` 1:109 and relevant apparatus for editorial restoration from Biḥār. |
| 5 | Retrieve Nuʿmānī 1:58–59 and the complete tablet continuation after p.62. |
| 6 | Retrieve Kamāl al-Dīn 1:308–310 and 2:433 to establish the complete chains of the long tablet and birth notification. |
| 7 | Retrieve Muqtaḍab al-Athar 1:30 and reconstruct the chain preceding its named list. |
| 8 | Resolve the Samāʿa b. Mihrān discrepancy between Baṣāʾir 339 and `alkafi-1402`. |
| 9 | Resolve the Ibn Ribāṭ and Ibn Samāʿa spelling, conjunction and person-identification differences across Baṣāʾir 340 and `alkafi-1389/1396`. |
| 10 | Recompute vertex-disjoint transmission paths after staged-page parsing, duplicate collapse and person-resolution review. |

**Final historical assessment:** The evidence supports a distinction between early numerical traditions, the later securely preserved identification of the complete succession, and the historical reception of those claims. The strongest pre-crisis evidence is the explicit retrospective dating in `alkafi-1384`. The strongest counterweight is the combination of early competing numerical formulations, firsthand narratives of succession confusion, and the compilers’ own admissions of widespread doubt.

A complete classical rijāl verdict and an exhaustive database-wide independence count remain `NOT_RETRIEVED` because the read-only audit-engine connection failed.