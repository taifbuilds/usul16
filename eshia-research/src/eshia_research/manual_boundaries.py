"""Source-checked boundaries. A changed transcription invalidates the decision.

Reviewed against Jami 2:521–522 no. 2941, Kafi 3:104 no. 1 and
Tahdhib 1:394 no. 45. Only text boundaries are asserted here.
No narrator, authenticity or legal judgement follows from these records.
"""

# Boundaries before the compiler's inference and the following chapter.
_JAMI_2941 = (
    '2941 (3) كا 29 - محمد بن يحيى عن محمد بن أحمد عن أحمد بن الحسن بن علي يب 112 - محمد بن أحمد بن يحيى عن أحمد بن الحسن عن عمرو بن سعيد\nعن مصدق بن صدقة عن عمار (بن موسى - كا) (الساباطي - يب) عن أبي عبد الله (عليه السلام) في المرأة تكون في الصلاة فتظن انها قد حاضت قال تدخل يدها فتمس الموضع فان رأت شيئا انصرفت وإن لم تر شيئا أتمت صلاتها ',
    'وقد استدل في الوسائل على عدم اعتبار الظن بالحيض ما لم يتيقن بعموم قوله (عليه السلام) لا تنقض اليقين بالشك ',
    '(18) باب بطلان صوم الحائض متى صادف حيضها جزء من النهار واستحباب امساكها عن المفطرات',
)
_EDITS = {("10565", "".join(_JAMI_2941)): _JAMI_2941}


def reviewed_layers(book: str, raw: str) -> tuple[str, str, str] | None:
    return _EDITS.get((book, raw))


# Keep the entire situation and question in the matn for both witnesses.
# Key by UID and both verbatim fields so no other printing inherits the split.
_SPLITS = {
    ('alkafi-4204',
     'مُحَمَّدُ بْنُ يَحْيَى عَنْ مُحَمَّدِ بْنِ أَحْمَدَ عَنْ أَحْمَدَ بْنِ الْحَسَنِ بْنِ عَلِيٍّ عَنْ عَمْرِو بْنِ سَعِيدٍ عَنْ مُصَدِّقِ بْنِ صَدَقَةَ عَنْ عَمَّارِ بْنِ مُوسَى عَنْ أَبِي عَبْدِ اللَّهِ ع\u200c فِي الْمَرْأَةِ تَكُونُ فِي الصَّلَاةِ فَتَظُنُّ أَنَّهَا قَدْ حَاضَتْ قَالَ',
     'تُدْخِلُ يَدَهَا فَتَمَسُّ الْمَوْضِعَ فَإِنْ رَأَتْ شَيْئاً انْصَرَفَتْ وَ إِنْ لَمْ تَرَ شَيْئاً أَتَمَّتْ صَلَاتَهَا[1].'): 204,
    ('tahdhib-1217',
     'محمد بن احمد بن يحيى عن احمد بن الحسن عن عمرو بن سعيد عن مصدق بن صدقة عن عمار الساباطي عن أبي عبد الله عليه\u200cالسلام في المرأة تكون في الصلاة فتظن',
     'أنها قد حاضت قال : تدخل يدها فتمس الموضع فان رأت شيئا انصرفت وان لم تر شيئا أتمت صلاتها.'): 115,
}


def reviewed_split(uid: str, chain: str | None, body: str) -> tuple[str | None, str]:
    cut = _SPLITS.get((uid, chain, body))
    if cut is None or chain is None:
        return chain, body
    return chain[:cut].rstrip(), chain[cut:] + " " + body
