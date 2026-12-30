"""Stage-1 isnad tokenizer: split a raw isnad into classified person-tokens.

This stage does **no identity resolution** — «أبيه» stays «أبيه» and
«أحمد بن محمد» is not guessed. It only answers: how many chains does this
isnad contain, what person-like tokens appear in each, in what order, and
what *kind* of token each is (named narrator, relational pronoun,
collective phrase, unknown person, Imam)?

Design choices grounded in the real Four-Books text:

- All matching happens on `normalise_arabic_persian`-normalised text so that
  alif/yeh/kaf variants can never desync a pattern from the data. The
  original isnad is preserved untouched on the Chain row.
- Same-tier co-narrators («عن حماد عن عمر بن أذينة وحريز عن زرارة») are
  expanded into parallel chains — the semantics are unambiguous.
- «جميعا» convergences and «وعن»-forks are NOT expanded: where the second
  route re-attaches is genuinely ambiguous without narrator knowledge, so
  the chain is kept linear and flagged ``multi_route`` for the resolution
  stage instead of baking in a guess.
- A chain stops at the first Imam token. Everything after it is the
  question topic or matn spill («سأل ... أبا عبد الله ع عن السطح...») and
  is deliberately discarded.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from eshia_research.normalise import normalise_arabic_persian, strip_diacritics

# Real Al-Kafi co-narrator lists reach 24 unambiguous combinations (for
# example several named reporters transmitting from either of two Imams).
# Keeping the old cap of 8 silently retained only the first route. 32 covers
# every canonical Al-Kafi case while still bounding combinatorial expansion.
MAX_EXPANDED_CHAINS = 32

# --- token/node types -------------------------------------------------------
NAMED = "named_narrator"
PRONOUN = "pronoun_relation"
COLLECTIVE = "collective_phrase"
UNKNOWN = "unknown_person"
IMAM = "imam"

REVIEW_FLAGS = {
    "multi_route",
    "citation_noise",
    "matn_spill",
    "no_parseable_chain",
    "co_narrator_cap",
    "suspicious_token",
}


def _n(text: str) -> str:
    """Normalise a pattern literal the same way the working text is."""
    return normalise_arabic_persian(text)


@dataclass
class IsnadToken:
    raw: str
    norm: str
    phrase: str | None  # transmission phrase that introduced this token
    node_type: str
    relation_kind: str | None = None


@dataclass
class TokenizedChain:
    tokens: list[IsnadToken]
    flags: set[str] = field(default_factory=set)

    @property
    def needs_review(self) -> bool:
        return not self.tokens or bool(self.flags & REVIEW_FLAGS)


# --- cleaning ---------------------------------------------------------------
_FOOTNOTE_MARKER_RE = re.compile(r"[\[(]\s*[0-9٠-٩۰-۹]+\s*[\])]\s*[.:]?")
_ZW_RE = re.compile("[‌‍‎‏]")
_PAREN_RE = re.compile(r"[()\[\]«»]")
_EDITORIAL_BRACKET_RE = re.compile(
    r"\[\s*" + _n("على نبينا و") + r"\s*\]"
)
_PAREN_CITATION_RE = re.compile(
    r"\({1,2}[^()]{0,100}(?:[0-9٠-٩۰-۹]+|"
    + "|".join(_n(w) for w in ("التهذيب", "الاستبصار", "الكافي", "الفقيه"))
    + r")[^()]{0,100}\){1,2}"
)
_BOOK_CITATION_RE = re.compile(
    r"(?:[0-9٠-٩۰-۹]+\s*)?(?:"
    + "|".join(_n(w) for w in ("التهذيب", "الاستبصار", "الكافي", "الفقيه"))
    + r")\s*[ـ-]?\s*(?:ج|جم)?\s*[0-9٠-٩۰-۹]+"
    + r"(?:\s*ص\s*[0-9٠-٩۰-۹]+)?\s*[.]?"
)
_QURAN_CITATION_RE = re.compile(
    _n("سورة") + r"\s+\S+\s+" + _n("الاية") + r"\s*:?\s*[0-9٠-٩۰-۹]+"
)
_INSERTED_BASMALA_RE = re.compile(
    _n("بسم الله الرحمن الرحيم وبه نستعين وله الحمد")
)
_CHAIN_APPARATUS_RE = re.compile(
    _n("في كتاب المشيخة بلفظ آخر") + r"|" + _n("باسناد له")
)
_LEXICAL_GLOSS_RE = re.compile(
    _n("الاقط") + r"\s*:\s*.*?(?=" + _n("قال") + r"(?:\s|$))"
)
_ANY_DIGIT_RE = re.compile(r"[0-9٠-٩۰-۹]+")
_DASH_RE = re.compile(r"[\-–—]+")
_WS_RE = re.compile(r"\s+")


# The printed report number sometimes survives into isnad_raw («2553- و روى
# الحلبي…»). It is apparatus, never a narrator, and a digit anywhere in a
# segment used to condemn that segment as citation noise.
_LEADING_REPORT_NUMBER_RE = re.compile(r"^[0-9٠-٩۰-۹]+\s+(?=\S)")


def split_gap_marker(norm: str) -> tuple[str, str | None]:
    """Split a stored surface into (name, gap marker) — for rows parsed before
    gap links were nodes of their own («عبد الرحمن عمن» -> name + «عمن»)."""
    hit = _GAP_MARKER_RE.search(norm)
    name = norm[: hit.start()] if hit else norm
    marker = norm[hit.start():].strip() if hit else None
    return _LEADING_AN_RE.sub("", name.strip(" .،:")), marker


def clean_isnad_text(raw: str) -> str:
    """Normalised, footnote-free, whitespace-collapsed working text.

    Fully normalised (alif/yeh/kaf unified, diacritics stripped) so every
    pattern in this module matches it reliably. Punctuation that carries
    chain structure (، and .) is preserved; «:» is spaced out so a speech
    verb that a colon follows («قال: دخلت…») still ends on a word boundary.
    """
    text = strip_diacritics(raw)
    text = normalise_arabic_persian(text)
    text = _ZW_RE.sub(" ", text)
    text = _FOOTNOTE_MARKER_RE.sub(" ", text)
    text = _EDITORIAL_BRACKET_RE.sub(" ", text)
    text = _PAREN_CITATION_RE.sub(" ", text)
    text = _BOOK_CITATION_RE.sub(" ", text)
    text = _QURAN_CITATION_RE.sub(" ", text)
    text = _INSERTED_BASMALA_RE.sub(" ", text)
    text = _CHAIN_APPARATUS_RE.sub(" ", text)
    text = _LEXICAL_GLOSS_RE.sub(" ", text)
    # Numerals in isnad_raw are report/cross-reference apparatus, never part
    # of an Arabic personal name. Removing them repairs unbracketed footnote
    # markers without weakening any narrator boundary.
    text = _ANY_DIGIT_RE.sub(" ", text)
    text = _PAREN_RE.sub(" ", text)
    text = _DASH_RE.sub(" ", text)
    text = normalise_arabic_persian(text)
    text = text.replace("،", " ، ").replace(".", " . ").replace(":", " : ")
    text = _WS_RE.sub(" ", text).strip()
    return _LEADING_REPORT_NUMBER_RE.sub("", text)


# --- classification patterns (all literals pass through _n) ------------------
_LONG_HONORIFICS = (
    "عليه السلام",
    "عليها السلام",
    "عليهما السلام",
    "عليهم السلام",
    "صلوات الله عليه وآله",
    "صلوات الله عليه و آله",
    "صلوات الله عليهم",
    "صلوات الله عليه",
    "صلى الله عليه وآله وسلم",
    "صلى الله عليه وآله",
    "صلى الله عليه و آله",
)
# Bare ع/ص must be standalone words, or names like «الربيع» become Imams.
_HONORIFIC_ALT = (
    "|".join(_n(h) for h in _LONG_HONORIFICS) + "|" + _n("ع") + "|" + _n("ص")
)
_HONORIFIC_TAIL_RE = re.compile(rf"(?:^|\s)(?:{_HONORIFIC_ALT})\s*[.:،]?\s*$")
_HONORIFIC_INLINE_RE = re.compile(
    rf"(?:^|\s)(?:{_HONORIFIC_ALT})(?=\s|[.:،]|$)"
)

_IMAM_TITLES = (
    "رسول الله",
    "النبي",
    "أمير المؤمنين",
    "الصادق",
    "الباقر",
    "الرضا",
    "الكاظم",
    "الجواد",
    "الهادي",
    "العسكري",
    "القائم",
    "صاحب الزمان",
    "أحدهما",
)
_IMAM_NAME_RE = re.compile(
    "^(?:" + "|".join(_n(t) for t in _IMAM_TITLES) + r")(?:\s|$)"
)
_IMAM_REFERENCE_RE = re.compile(
    r"(?:^|\s)ب?(?P<imam>"
    + "|".join(
        _n(t)
        for t in (
            *_IMAM_TITLES,
            "أبي عبد الله",
            "أبي جعفر",
            "أبي الحسن",
            "علي بن أبي طالب",
            "علي بن الحسين",
            "الحسن بن علي",
            "الحسين بن علي",
            "محمد بن علي",
            "جعفر بن محمد",
            "موسى بن جعفر",
            "موسى بن عمران",
            "علي بن موسى",
            "علي بن محمد",
        )
    )
    + r")(?=\s|$)"
)

_COLLECTIVE_RE = re.compile(
    "^(?:"
    + "|".join(
        _n(h)
        for h in (
            "عدة من أصحابنا",
            "بعض أصحابنا",
            "غير واحد",
            "جماعة من أصحابنا",
            "عدة من رجاله",
        )
    )
    + ")"
)
_UNKNOWN_RE = re.compile(
    "^(?:"
    + _n("(?:رجل|شيخ) من") + r"\s.*"
    + "|" + _n("بعض من") + r"(?:\s.*)?"
    + "|" + "|".join(
        _n(h)
        for h in ("رجل", "بعض أصحابه", "بعض رجاله", "بعضهم")
    )
    + ")$"
)
# Anonymous people that stay COLLECTIVE nodes but are still unnamed links.
_ANONYMOUS_COLLECTIVE_RE = re.compile(
    "^(?:" + _n("بعض أصحابنا") + "|" + _n("غير واحد") + ")"
)

ANONYMOUS_PERSON = "anonymous_person"
OMITTED_INTERMEDIARY = "omitted_intermediary_raf"

# Constructions that are a link of their own, never part of the name beside
# them: «عمن حدثه» (an unnamed person) and the raising/irsal words (a dropped
# one). They split the isnad exactly as a transmission phrase does.
_ANON_LINK = (
    _n("عمن")
    + r"(?:\s+(?:"
    + _n("حدثه|حدثة|حدثنا|حدثني|أخبره|أخبرنا|ذكره|رواه|رواة|سمعه|روى|روي")
    + r"))?"
    + r"|" + _n("من") + r"\s+(?:" + _n("حدثه|أخبره|ذكره|رواه") + r")"
)
# Words that only describe the unnamed person («عمن ذكره من أصحابنا»).
_ANON_LINK = (
    "(?:" + _ANON_LINK + r")(?:\s+(?:"
    + _n("من أصحابنا|من أصحابه|ممن يوثق به|ممن يثق به") + r"))*"
)
_OMITTED_LINK = (
    _n("رفع") + r"\s+" + _n("الحديث")
    + r"|" + _n("رفعوه|يرفعه|رفعه|مرفوعا|مرسلا|مقطوعا")
)
_GAP_MARKER_RE = re.compile(rf"(?:^|\s)(?:{_ANON_LINK}|{_OMITTED_LINK})(?=\s|[.:،]|$)")
_LEADING_AN_RE = re.compile("^" + _n("عن") + r"\s+")
_PRONOUN_KINDS = {
    _n("أبيه"): "father",
    _n("أبويه"): "parents",
    _n("جده"): "grandfather",
    _n("أخيه"): "brother",
    _n("عمه"): "uncle",
    _n("عنه"): "anaphora",
    _n("وعنه"): "anaphora",
    _n("بهذا الاسناد"): "same_isnad",
    _n("وبهذا الاسناد"): "same_isnad",
    _n("بهذا الإسناد"): "same_isnad",
}

# --- transmission phrases ---------------------------------------------------
_PHRASES = (
    "عن",
    "حدثنا",
    "حدثني",
    "حدثهم",
    "حدثه",
    "أخبرنا",
    "أخبرني",
    "أخبره",
    "سمعت",
    "سمعنا",
    "رواه",
    "روى",
    "روي",
    "بإسناده عن",
    "في رواية",
    "في كتاب",
    "في العلل التي ذكرها",
)
_PHRASE_ALT = "|".join(
    sorted({_n(p) for p in _PHRASES}, key=len, reverse=True)
).replace(" ", r"\s+")
# The word boundary is a *lookbehind*, not a consumed space: «روي عن فلان»
# puts two transmission phrases back to back, and a consumed separator left
# the second one unmatched, so «عن» was kept inside the narrator's token.
_SPLIT_RE = re.compile(
    rf"(?:^|(?<=\s))(?:و)?(?:(?P<anon>{_ANON_LINK})|(?P<omitted>{_OMITTED_LINK}))"
    rf"(?=\s|[.:،]|$)\s*(?:(?P<via>{_n('إلى|سأل|سمع')})(?:\s+|$))?"
    rf"|(?:^|(?<=\s))(?P<waw>و)?(?P<phrase>{_PHRASE_ALT})\s+"
)

_TRAILING_SPEECH_RE = re.compile(
    r"(?:\s|^)" + _n("(?:أنها|أنهما|أنه)?") + r"\s*"
    + _n("(?:قالا|قالت|قال|يقول|سئل)") + r"\s*[:.،]?\s*$"
)
# «أنّ» opens the report as surely as «قال» does («عن يونس بن يعقوب أن رجلا
# كان بهمذان…», «عن أبان أن أبا عبد الله ع قال»); without it the whole matn
# stayed glued to the last narrator's name.
_EMBEDDED_SPEECH_RE = re.compile(
    r"\s" + _n("(?:قالا|قالت|قال|سمع|أنهما|أنها|أنه|أن)") + r"\s"
)
_DESCRIPTIVE_TAIL_RE = re.compile(r"\s+و\s*" + _n("كان") + r"(?:\s|$)")
_LEADING_SPEECH_RE = re.compile(
    r"^" + _n("(?:قالا|قالت|قال|سمع|أنهما|أنها|أنه|أن)") + r"\s+"
)
# Formulas a narrator uses to place himself in front of the Ma'sum. What
# follows one of these is the Imam's name; keeping the verb in the token
# («دخلنا على أبي الحسن الرضا ع») leaves a name no person layer can match.
_ASKED_RE = re.compile(
    _n(
        "(?:سألت|سألنا|سئلت|سئل|سأل|قلت ل|سمعت|سمع"
        "|دخلت على|دخلنا على|كنت عند|كنا عند|أتي|أتى)"
    )
)
_CITATION_NOISE_RE = re.compile(
    _n("ج") + r"\s*\d+\s*" + _n("ص") + r"\s*\d+"
    + "|" + _n("في الكافي")
    + "|" + _n("في التهذيب")
    + "|" + _n("في الفقيه")
    + "|" + _n("في بعض النسخ")
)
# What the tokenizer discards after a speech verb is matn by design. It is
# only worth a human's time when it opens with transmission structure — a
# phrase followed by something to transmit from — because that is the one
# shape in which a narrator could have been dropped.
_CHAIN_CONTINUATION_RE = re.compile(rf"^(?:{_n('و')}\s*)?(?:{_PHRASE_ALT})\s+\S")
_MURSAL_PHRASES = {_n("روي"), _n("روى"), _n("يروى")}
_DIGIT_RE = re.compile(r"[0-9٠-٩۰-۹]")
_TAHWIL_RE = re.compile(r"\sح(?:\s|$)")
_JAMIAN_RE = re.compile(r"(?:^|\s)" + _n("جميعا") + r"(?=\s|$)")
_PARALLEL_PERIOD_RE = re.compile(
    r"\S\s*\.\s+و?(?=[^.\n]{0,80}(?:^|\s)(?:بن|ابن)(?:\s|$))"
    r"(?=[^.\n]{0,80}(?:^|\s)عن(?:\s|$))"
)

_SCHOLAR_HONORIFIC_RE = re.compile(
    "|".join(
        _n(h)
        for h in ("أيده الله تعالى", "أيده الله", "رحمه الله", "رضي الله عنه", "قدس سره")
    )
)
_LEADING_JUNK_RE = re.compile(
    "^(?:"
    + "|".join(
        _n(w)
        for w in (
            "و", "ف", "ما", "ثم", "به", "أن", "أنه", "قد",
            "فأما", "أما", "وأما", "فاما", "والخبر الذي",
            "الحديث الذي", "الخبر الذي", "الذي", "ذلك",
            "فالذي يدل على ذلك ما", "الذي يدل على ذلك ما",
            "يدل عليه ما", "هذا الخبر",
            "يدل على ذلك ما", "يدل على ذلك قول",
            "والحديث الذي", "الخبر الآخر الذي", "والخبر الآخر الذي",
            "وكذلك الخبر الذي", "ولا ينافي ذلك ما", "لا ينافي ذلك ما",
            "ألا ترى إلى ما", "الا ترى الى ما",
            "قد روي مثل هذا", "وقد روي مثل هذا",
            "روى هذا الحديث", "وروى هذا الحديث",
            "روي هذا الحديث", "وروي هذا الحديث",
            "روى ذلك", "وروى ذلك", "روى هذا الدعاء", "وروى هذا الدعاء",
            "قد روى هذا المعنى", "وقد روى هذا المعنى",
            "هذا الحديث", "رواية سعد هذا الحديث",
        )
    )
    + r")\s+"
)
# Tokens whose leading واو is part of the word, not a conjunction: classical
# names that genuinely begin with واو, and «ولد», the kinship noun that binds
# a mawla to a household («سلمى مولاة ولد أبي عبد الله ع»).
_WAW_INITIAL_NAMES_ALT = "|".join(
    _n(w) for w in ("هب", "ليد", "اقد", "ائل", "اصل", "ردان", "هيب", "لد", "احد")
)
_TRAILING_JUNK_RE = re.compile(
    r"\s(?:" + "|".join(_n(w) for w in ("و", "أو", "أنه", "أنها", "أنهما", "ثم")) + r")$"
)


def _strip_leading_junk(text: str) -> str:
    prev = None
    while prev != text:
        prev = text
        text = _LEADING_JUNK_RE.sub("", text).strip(" ،.")
    return text


def _tidy_token(text: str) -> str:
    text = _SCHOLAR_HONORIFIC_RE.sub(" ", text)
    text = _WS_RE.sub(" ", text).strip(" .،:")
    text = _strip_leading_junk(text)
    prev = None
    while prev != text:
        prev = text
        text = _TRAILING_JUNK_RE.sub("", text).strip(" .،:")
    return text


def _is_imam(norm: str) -> bool:
    return bool(_HONORIFIC_TAIL_RE.search(norm)) or bool(_IMAM_NAME_RE.match(norm))


# A token that is nothing but a particle or the report's own verb names no
# one — «رفعه قال: إن موسى ع…» must not leave «قال» standing as a narrator.
_NOT_A_NAME = {
    _n(w)
    for w in (
        "و", "ما", "ثم", "به", "قد", "أن", "أنه", "أنها", "أنهما",
        "قال", "قالا", "قالت", "قالوا", "يقول", "سئل", "جميعا",
    )
} | {"،", "."}


# Function words that cannot occur inside an Arabic personal name. A long
# token used to be caught by a 120-character rule, but once «أنّ» became a
# matn boundary the leftovers came in under it and passed silently — and a
# genuine nasab («موسى بن محمد بن القاسم بن حمزة بن موسى بن جعفر») is long
# too, so length was never the thing that distinguished them.
_NON_NAME_WORDS = {
    _n(w)
    for w in (
        "إذا", "الذي", "التي", "الذين", "ذلك", "هذا", "هذه", "ثم", "لكن",
        "حتى", "عند", "بعد", "قبل", "بين", "لما", "حين", "كيف", "أين",
        "إلى", "فيه", "فيها", "له", "لهم", "كان", "كانت", "يكون",
    )
}
# «على» is deliberately absent: normalisation folds alif maqsura into yeh, so
# the preposition and the name «عليّ» are the same string by the time this
# runs. It would condemn every chain through Ali b. Ibrahim.


def _looks_like_matn(norm: str) -> bool:
    return bool(_NON_NAME_WORDS.intersection(norm.split())) or len(norm) > 120


def _classify(raw: str, phrase: str | None) -> IsnadToken | None:
    norm = _tidy_token(raw)
    if not norm or norm in _NOT_A_NAME:
        return None
    if _is_imam(norm):
        kind = "ambiguous" if norm.startswith(_n("أحدهما")) else None
        return IsnadToken(raw=norm, norm=norm, phrase=phrase, node_type=IMAM, relation_kind=kind)
    if norm in _PRONOUN_KINDS:
        return IsnadToken(
            raw=norm, norm=norm, phrase=phrase, node_type=PRONOUN,
            relation_kind=_PRONOUN_KINDS[norm],
        )
    if _COLLECTIVE_RE.match(norm):
        kind = ANONYMOUS_PERSON if _ANONYMOUS_COLLECTIVE_RE.match(norm) else None
        return IsnadToken(
            raw=norm, norm=norm, phrase=phrase, node_type=COLLECTIVE, relation_kind=kind
        )
    if _UNKNOWN_RE.match(norm):
        return IsnadToken(
            raw=norm, norm=norm, phrase=phrase, node_type=UNKNOWN,
            relation_kind=ANONYMOUS_PERSON,
        )
    return IsnadToken(raw=norm, norm=norm, phrase=phrase, node_type=NAMED)


def _matn_boundary(text: str, *, allow_honorific: bool = True) -> int:
    """Index at which this segment stops being isnad and becomes matn.

    Two things end a name: the report's opening verb («قال», «أنّ») and the
    honorific that closes a Ma'sum's name and is followed by more words. The
    earlier of the two wins; with neither, the whole segment is still name.

    The honorific only reads as the end of a *name* in a segment some
    transmission phrase introduced. A report al-Saduq opens with narrative
    and no chain at all («و كنّ نساء النبي ص إذا كان عليهنّ صيام…») would
    otherwise yield a tidy four-word Imam node and lose its review flag,
    which is the one case here where saying nothing is the honest answer.
    """
    bounds = []
    speech = _EMBEDDED_SPEECH_RE.search(text)
    if speech:
        bounds.append(speech.start())
    descriptive = _DESCRIPTIVE_TAIL_RE.search(text)
    if descriptive:
        bounds.append(descriptive.start())
    if allow_honorific:
        honorific = _HONORIFIC_INLINE_RE.search(text)
        if honorific and text[honorific.end():].strip(" .،:"):
            bounds.append(honorific.end())
    return min(bounds) if bounds else len(text)


def _extract_imam_from_spill(spill: str) -> str | None:
    """Recover «سألت أبا عبد الله عليه السلام ...» -> the Imam token."""
    hit = _HONORIFIC_INLINE_RE.search(spill)
    if not hit:
        return None
    prefix = spill[: hit.end()].strip(" .،:")
    asked = _ASKED_RE.search(prefix)
    if asked:
        prefix = prefix[asked.end():].strip(" .،:")
    explicit = _explicit_imam_reference(prefix)
    if explicit is not None:
        return explicit
    if _HONORIFIC_TAIL_RE.fullmatch(prefix):
        return None
    # An Imam token is a handful of words, not a sentence.
    if 0 < len(prefix.split()) <= 7:
        return prefix
    return None


def _explicit_imam_reference(text: str) -> str | None:
    """Return the explicit Ma'sum reference ending at its honorific.

    Direct Faqih reports often begin with narrative prose rather than ``عن``:
    ``كان علي بن الحسين ع ... يقول`` or ``جاء رجل إلى رسول الله ص``. Taking
    the final explicit reference avoids turning the prose before it into a
    narrator token.
    """

    honorific = _HONORIFIC_INLINE_RE.search(text)
    if honorific is None:
        return None
    prefix = text[: honorific.end()].strip(" .،:")
    references = list(_IMAM_REFERENCE_RE.finditer(prefix))
    if not references:
        return None
    candidate = prefix[references[-1].start("imam") :].strip()
    candidate = candidate.lstrip()
    if 0 < len(candidate.split()) <= 8 and _is_imam(candidate):
        return candidate
    return None


def _previous_hadith_imam_token() -> IsnadToken:
    return IsnadToken(
        raw=_n("سئل"),
        norm=_n("سئل"),
        phrase=None,
        node_type=PRONOUN,
        relation_kind="previous_hadith_imam",
    )


def _questioner_prefix(rest: str) -> str | None:
    """Extract the named asker before a Faqih question topic begins."""

    boundary = re.search(
        r"\s+(?:"
        + "|".join(_n(w) for w in ("عن", "عمن", "أيهما", "إذا", "هل"))
        + r")(?:\s|$)",
        rest,
    )
    candidate = (rest[: boundary.start()] if boundary else rest).strip(" .،:")
    if not candidate or len(candidate.split()) > 8 or _looks_like_matn(candidate):
        return None
    return candidate


@dataclass
class _Segment:
    phrase: str | None
    text: str
    fork: bool  # introduced by «وعن» — a parallel-route marker
    gap: str | None = None  # relation_kind when the segment is itself a gap link


def _split_segments(text: str) -> list[_Segment]:
    segments: list[_Segment] = []
    last_end = 0
    phrase: str | None = None
    fork = False

    def close(chunk: str) -> None:
        if chunk:
            segments.append(_Segment(phrase=phrase, text=chunk, fork=fork))

    for match in _SPLIT_RE.finditer(text):
        close(text[last_end : match.start()].strip())
        last_end = match.end()
        if match.group("phrase"):
            phrase = _WS_RE.sub(" ", match.group("phrase"))
            fork = bool(match.group("waw")) and phrase == _n("عن")
            continue
        anon = match.group("anon")
        surface = _WS_RE.sub(" ", anon or match.group("omitted"))
        # «عمن» is «عن من»: the «عن» that introduces the unnamed person is
        # inside the word itself.
        if anon and surface.startswith(_n("عمن")):
            phrase = _n("عن")
        segments.append(
            _Segment(
                phrase=phrase,
                text=surface,
                fork=fork,
                gap=ANONYMOUS_PERSON if anon else OMITTED_INTERMEDIARY,
            )
        )
        phrase = match.group("via")
        fork = False
    close(text[last_end:].strip())
    return segments


def _co_narrator_parts(segment_text: str, *, allow_honorific: bool = True) -> list[str]:
    """Split same-tier co-narrators on a top-level «و». Collective phrases
    («عدة من أصحابنا منهم فلان وفلان») are kept whole."""
    if _COLLECTIVE_RE.match(_tidy_token(segment_text)):
        return [segment_text]
    alias_clause = re.search(r"\s+و\s*" + _n("يقال له") + r"(?:\s|$)", segment_text)
    if alias_clause:
        return [segment_text[: alias_clause.start()].strip(" ،.")]
    # Past the matn boundary «و» joins clauses («مات و أوصى إلى رجل و له ابن
    # صغير», «في قول الله عز و جل و لا تركنوا…») and would otherwise expand
    # into a chain per clause. Only the name before it can carry co-narrators;
    # each alternative is given the same tail back so the boundary is still
    # there for the caller to act on.
    boundary = _matn_boundary(segment_text, allow_honorific=allow_honorific)
    head, tail = segment_text[:boundary], segment_text[boundary:]
    # « و » as a standalone word, «،», or an attached conjunction waw
    # («وحريز», «والحسين»). Guards: never split right after بن/ابن (a واو
    # there is part of a name, e.g. «بن وهب»), and never split off the
    # handful of classical names that genuinely start with واو.
    parts = re.split(
        r"\s+و\s+|\s+،\s+|(?<!بن)\s+و(?!" + _WAW_INITIAL_NAMES_ALT + r")(?=\S)",
        head,
    )
    parts = [p.strip(" ،.") for p in parts if p and p.strip(" ،.")]
    if len(parts) <= 1:
        return [segment_text]
    # A single final honorific can govern a list of Ma'sums:
    # ``عن أبي جعفر و أبي عبد الله ع``. Propagate it to each explicit Imam
    # reference so the first alternative does not become an ordinary narrator.
    honorific = _HONORIFIC_TAIL_RE.search(parts[-1])
    if honorific and all(_IMAM_REFERENCE_RE.search(part) for part in parts):
        suffix = honorific.group(0).strip()
        parts = [
            part if _HONORIFIC_TAIL_RE.search(part) else f"{part} {suffix}"
            for part in parts
        ]
    for part in parts:
        if _DIGIT_RE.search(part) or len(part.split()) > 8:
            return [segment_text]
    return [part + tail for part in parts]


def _special_opening(text: str) -> tuple[list[IsnadToken], set[str]] | None:
    """Faqih-style direct openings, handled before general splitting."""
    stripped = _strip_leading_junk(text)

    if re.match(
        _n("(?:روى|روي)") + r"\s*:?\s*" + _n("أنه عليه السلام") + r"(?:\s|$)",
        stripped,
    ):
        return [_previous_hadith_imam_token()], {"mursal_opening"}

    m = re.match(_n("قال") + r"\s+(.*)$", stripped)
    if m:
        body = m.group(1)
        first_hon = _HONORIFIC_INLINE_RE.search(body)
        prefix_before_imam = body[: first_hon.start()] if first_hon else body
        has_chain_transmission = re.search(
            r"(?:^|\s)(?:"
            + "|".join(
                _n(w)
                for w in (
                    "عن",
                    "عمن",
                    "حدثنا",
                    "حدثني",
                    "وحدثنا",
                    "وحدثني",
                    "أخبرنا",
                    "أخبرني",
                    "وأخبرنا",
                    "وأخبرني",
                    "روى",
                    "روي",
                    "بإسناده",
                )
            )
            + r")(?:\s|$)",
            prefix_before_imam,
        )
        if not has_chain_transmission:
            imam = _extract_imam_from_spill(body)
            if imam:
                return [IsnadToken(raw=imam, norm=imam, phrase=None, node_type=IMAM)], set()
            if re.match(r"(?:و\s*)?" + _n("سألته") + r"(?:\s|$)", body):
                return [_previous_hadith_imam_token()], set()

    m = re.match(r"(?:" + _n("و") + r")?" + _n("سئل") + r"\s+(.*)$", stripped)
    if m:
        imam = _extract_imam_from_spill(m.group(1))
        if imam:
            return (
                [IsnadToken(raw=imam, norm=imam, phrase=None, node_type=IMAM)],
                {"anonymous_questioner"},
            )
        return [_previous_hadith_imam_token()], {"anonymous_questioner"}

    if re.match(_n("عن الرجل") + r"(?:\s|$)", stripped):
        return [_previous_hadith_imam_token()], {"anonymous_questioner"}

    # Faqih often splits consecutive questions into distinct reports with
    # «سأله [فلان] عن ...». The object pronoun is the Imam named in the
    # preceding report; everything after عن is the question, not isnad.
    m = re.match(
        _n("سأله") + r"(?:\s+(.*?))?\s+" + _n("عن") + r"(?:\s|$)",
        stripped,
    )
    if m:
        tokens: list[IsnadToken] = []
        asker = (m.group(1) or "").strip()
        if asker:
            asker_token = _classify(asker, None)
            if asker_token is not None:
                tokens.append(asker_token)
        tokens.append(
            IsnadToken(
                raw=_n("سأله"),
                norm=_n("سأله"),
                phrase=None,
                node_type=PRONOUN,
                relation_kind="previous_hadith_imam",
            )
        )
        return tokens, set()

    m = re.match(_n("سأله") + r"\s+(.*)$", stripped)
    if m:
        asker = _questioner_prefix(m.group(1))
        asker_token = _classify(asker, None) if asker else None
        if asker_token is not None:
            return [asker_token, _previous_hadith_imam_token()], set()

    m = re.match(_n("قال له") + r"\s+(.*)$", stripped)
    if m:
        speaker = _classify(m.group(1), None)
        if speaker is not None and not _looks_like_matn(speaker.norm):
            return [speaker, _previous_hadith_imam_token()], set()

    m = re.match(_n("سأل") + r"\s+(.*)$", stripped)
    if m:
        rest = m.group(1)
        brother = re.search(r"\s+" + _n("أخاه") + r"\s+", rest)
        if brother:
            asker = rest[: brother.start()].strip()
            imam = _extract_imam_from_spill(rest[brother.end():])
            if imam and asker:
                asker_token = _classify(asker, None)
                if asker_token is not None:
                    return (
                        [asker_token, IsnadToken(raw=imam, norm=imam, phrase=None, node_type=IMAM)],
                        set(),
                    )
        imam_start = re.search(
            r"(?:^|\s)(?:" + _n("أبا") + r"\s|" + _n("أبي") + r"\s|"
            + "|".join(_n(t) for t in _IMAM_TITLES) + ")",
            rest,
        )
        if imam_start:
            asker = rest[: imam_start.start()].strip()
            imam = _extract_imam_from_spill(rest[imam_start.start():])
            if imam and asker:
                asker_token = _classify(asker, None)
                if asker_token is not None:
                    return (
                        [asker_token, IsnadToken(raw=imam, norm=imam, phrase=None, node_type=IMAM)],
                        set(),
                    )
        asker = _questioner_prefix(rest)
        asker_token = _classify(asker, None) if asker else None
        if asker_token is not None:
            return [asker_token, _previous_hadith_imam_token()], set()

    # Written questions and complaints state the correspondent before the
    # explicit Imam: ``كتب صفوان ... إلى أبي الحسن ع``. Preserve both ends;
    # if the writer is himself the Imam, the direct attribution is one node.
    m = re.match(
        r"(?:" + _n("و") + r")?" + _n("(?:كتب|شكا)")
        + r"\s+(.*?)\s+" + _n("إلى") + r"\s+(.*)$",
        stripped,
    )
    if m:
        writer = _classify(m.group(1), None)
        imam = _explicit_imam_reference(m.group(2))
        if writer is not None and writer.node_type == IMAM:
            return [writer], {"direct_attribution"}
        if writer is not None and imam is not None:
            return [
                writer,
                IsnadToken(raw=imam, norm=imam, phrase=None, node_type=IMAM),
            ], {"direct_correspondence"}

    # ``روى عنه فلان في الرجل ...`` and ``روى فلان أنه سئل عن ...`` carry
    # a cross-report Imam reference; the question topic is not a narrator.
    m = re.match(
        _n("(?:روى|روي)")
        + r"\s+"
        + _n("عنه")
        + r"\s+(.*?)\s+"
        + _n("في")
        + r"\s+(?:"
        + _n("الرجل")
        + r"|"
        + _n("رجل")
        + r")(?:\s|$)",
        stripped,
    )
    if m:
        narrator_text = m.group(1)
        has_embedded_chain = re.search(
            r"(?:^|\s)" + _n("عن") + r"(?:\s|$)", narrator_text
        )
        narrator = _classify(narrator_text, None)
        if narrator is not None and has_embedded_chain is None:
            return [narrator, _previous_hadith_imam_token()], {"mursal_opening"}

    # A raised narrative can name the Ma'sum only after ``قال``:
    # ``روي عن صباح المزني رفعه قال جاء رجلان إلى أمير المؤمنين ع``.
    m = re.match(
        r"(?:" + _n("و") + r")?"
        + _n("(?:روى|روي)")
        + r"\s+"
        + _n("عن")
        + r"\s+(.*?)\s+"
        + _n("رفعه")
        + r"\s+"
        + _n("قال")
        + r"\s+(.*)$",
        stripped,
    )
    if m:
        narrator = _classify(m.group(1), _n("عن"))
        imam = _explicit_imam_reference(m.group(2))
        if narrator is not None and imam is not None:
            return [
                narrator,
                IsnadToken(raw=imam, norm=imam, phrase=_n("رفعه"), node_type=IMAM),
            ], {"mursal_opening", "raf"}

    m = re.match(
        _n("(?:روى|روي)")
        + r"\s+(.*?)\s+(?:"
        + _n("أنه")
        + r"\s+)?"
        + _n("سئل")
        + r"\s+"
        + _n("عن")
        + r"(?:\s|$)",
        stripped,
    )
    if m:
        narrator_text = m.group(1)
        has_embedded_chain = re.search(
            r"(?:^|\s)" + _n("عن") + r"(?:\s|$)", narrator_text
        )
        narrator = _classify(narrator_text, None)
        if narrator is not None and has_embedded_chain is None:
            return [narrator, _previous_hadith_imam_token()], {"mursal_opening"}

    m = re.match(
        _n("(?:روى|روي)")
        + r"\s+(.*?)\s+"
        + _n("في ذلك")
        + r"\s+"
        + _n("عن")
        + r"\s+(.*)$",
        stripped,
    )
    if m:
        narrator = _classify(m.group(1), None)
        imam = _explicit_imam_reference(m.group(2))
        if narrator is not None and imam is not None:
            return [
                narrator,
                IsnadToken(raw=imam, norm=imam, phrase=None, node_type=IMAM),
            ], {"mursal_opening"}

    # Discourse wrapper around a deliberately disconnected report.
    if stripped.startswith(_n("في ذلك حديث")):
        m = re.search(_n("رواه") + r"\s+(.*?)\s+" + _n("قال") + r"(?:\s|$)", stripped)
        if m:
            narrator = _classify(m.group(1), None)
            if narrator is not None:
                return [narrator], {"mursal_opening"}

    m = re.match(
        _n("وجدت بخط")
        + r"\s+(.*?)\s+"
        + _n("حديثا أسنده إلى")
        + r"\s+(.*)$",
        stripped,
    )
    if m:
        source = _classify(m.group(1), None)
        imam = _explicit_imam_reference(m.group(2))
        if source is not None and imam is not None:
            return [
                source,
                IsnadToken(raw=imam, norm=imam, phrase=None, node_type=IMAM),
            ], {"direct_source_attribution"}

    m = re.match(
        _n("(?:روى|روي)") + r"\s+" + _n("عن رجل جمال") + r"(?:\s|$)",
        stripped,
    )
    if m:
        return [
            IsnadToken(
                raw=_n("رجل جمال"),
                norm=_n("رجل جمال"),
                phrase=_n("عن"),
                node_type=UNKNOWN,
            )
        ], {"mursal_opening", "anonymous_narrator"}

    # Direct reports expressed as narrative prose rather than ``عن``. Only
    # activate for a closed list of verbs and require an explicit Ma'sum
    # reference ending in its honorific.
    if re.match(
        r"(?:" + _n("و") + r")?" + _n(
            "(?:كان|نظر|عزى|مر|رأى|وضع|استعار|جاء|لما تزوج|لما شيع|لما ناجى|إن رجلا|رجلا نزل|عق)"
        )
        + r"(?:\s|$)",
        stripped,
    ):
        imam = _explicit_imam_reference(stripped)
        if imam is None and re.match(_n("رأى ص") + r"(?:\s|$)", stripped):
            imam = _n("رسول الله ص")
        if imam is not None:
            return [
                IsnadToken(raw=imam, norm=imam, phrase=None, node_type=IMAM)
            ], {"direct_attribution"}

    m = re.match(_n("كان") + r"\s+(.*?)\s+" + _n("يدور") + r"(?:\s|$)", stripped)
    if m:
        speaker = _classify(m.group(1), None)
        if speaker is not None:
            return [speaker], {"direct_attribution"}

    m = re.match(
        _n("لما مات") + r"\s+.*?\s+" + _n("وقف") + r"\s+(.*?)\s+" + _n("على") + r"\s+.*$",
        stripped,
    )
    if m:
        speaker = _classify(m.group(1), None)
        if speaker is not None:
            return [speaker], {"direct_attribution"}
    return None


# A second route printed after the first one ends: «… عن أبي جعفر ع و أحمد بن
# محمد عمن حدثه عن …», or after a full stop «… . و سعد بن عبد الله عن …».
_RESTART_RE = re.compile(
    r"(?:\s*(?P<period>\.))?\s+" + _n("و")
    + r"(?:\s+|(?!" + _WAW_INITIAL_NAMES_ALT + r"))"
    + r"(?P<name>(?:[^\s.:،]+\s+){1,8}?)(?=(?:" + _n("عن|عمن") + r")\s)"
)
_PERSON_SHAPED_RE = re.compile(
    r"(?:^|\s)(?:" + _n("بن|ابن|أبو") + r")\s|^(?:" + _n("عدة|عنه|غير|بعض") + r")(?:\s|$)"
)
_INTRODUCED_BY_RE = re.compile(r"(?:^|\s)(?:" + _n("عن|إلى") + r")\s+")


def _ends_at_imam(text: str) -> bool:
    """True when the isnad text closes on «عن <the Ma'sum> ع»."""
    if not _HONORIFIC_TAIL_RE.search(text):
        return False
    introduced = list(_INTRODUCED_BY_RE.finditer(text))
    if not introduced:
        return False
    last = text[introduced[-1].end():]
    return len(last.split()) <= 8 and bool(
        _IMAM_REFERENCE_RE.search(last) or _IMAM_NAME_RE.match(last)
    )


def _split_branches(text: str) -> list[tuple[str, set[str]]]:
    """Cut independent printed routes apart so neither inherits the other."""
    branches: list[tuple[str, set[str]]] = []
    start = 0
    carried: set[str] = set()
    for match in _RESTART_RE.finditer(text):
        name = match.group("name").strip()
        before = text[start : match.start()].strip(" .،:")
        ends_imam = _ends_at_imam(before)
        single_narrator_after_imam = (
            ends_imam
            and 1 <= len(name.split()) <= 2
            and not _DIGIT_RE.search(name)
            and name not in _NOT_A_NAME
        )
        if (
            (not _PERSON_SHAPED_RE.search(name) and not single_narrator_after_imam)
            or _IMAM_NAME_RE.match(name)
            or _HONORIFIC_INLINE_RE.search(name)
            or _looks_like_matn(name)
        ):
            continue
        flags = set(carried)
        if not ends_imam:
            # A bare full stop only separates routes when nothing later
            # converges them, and where the first one re-attaches stays open.
            if not match.group("period") or _JAMIAN_RE.search(text):
                continue
            flags.add("multi_route")
            carried = {"multi_route"}
        else:
            carried = set()
        branches.append((before, flags))
        start = match.start("name")
    branches.append((text[start:], carried))
    return branches


def tokenize_isnad_with_route_groups(isnad_raw: str) -> list[tuple[int, TokenizedChain]]:
    """Tokenize one hadith's isnad into `(independent_route_group_id, TokenizedChain)` pairs."""
    text = clean_isnad_text(isnad_raw)
    global_flags: set[str] = set()

    # The long al-Faqih testament is preceded by al-Saduq's compiler byline.
    # It is bibliographic prose, followed by the report's real ``روي عن``
    # chain. Start at that chain rather than collapsing the whole preface to
    # its final Imam reference in the direct-opening handler.
    if _n("مصنف هذا الكتاب") in text:
        report = re.search(
            r"(?:^|\s)(?:" + _n("روي") + r"|" + _n("روى") + r")\s+"
            + _n("عن")
            + r"\s+",
            text,
        )
        if report is not None:
            text = text[report.start():].strip()

    stripped = _strip_leading_junk(text)
    first_word = stripped.split(" ", 1)[0] if stripped else ""
    if first_word in _MURSAL_PHRASES:
        global_flags.add("mursal_opening")

    special = _special_opening(text)
    if special is not None:
        tokens, flags = special
        return [(0, TokenizedChain(tokens=tokens, flags=flags | global_flags))]

    parts = [p for p in _TAHWIL_RE.split(text) if p.strip()]
    if len(parts) > 1:
        global_flags.add("tahwil")

    out: list[tuple[int, TokenizedChain]] = []
    route_idx = 0
    for part in parts:
        for branch, branch_flags in _split_branches(part):
            for sc in _tokenize_single(branch, global_flags | branch_flags):
                out.append((route_idx, sc))
                if "multi_route" in sc.flags:
                    route_idx += 1
            route_idx += 1
    if len(out) > 1:
        for _r_id, chain in out:
            chain.flags.add("expanded")
    return out


def tokenize_isnad(isnad_raw: str) -> list[TokenizedChain]:
    """Tokenize one hadith's isnad into one or more classified chains."""
    return [chain for _route_idx, chain in tokenize_isnad_with_route_groups(isnad_raw)]


def _tokenize_single(text: str, flags: set[str]) -> list[TokenizedChain]:
    text = _strip_leading_junk(text)
    text = _TRAILING_SPEECH_RE.sub("", text).strip()

    # «جميعا» marks a convergence only while the text is still isnad. Past the
    # matn boundary it is an ordinary adverb («فأكلوا جميعاً», «فولدتا جميعاً
    # في ليلة واحدة») and flagging on it cost those reports their expansion
    # and their review status for nothing.
    jamian = _JAMIAN_RE.search(text)
    if jamian and jamian.start() < _matn_boundary(text):
        before = text[: jamian.start()]
        after = text[jamian.end() :]
        simple_opening_conarrators = (
            before.split(" ", 1)[0] in _MURSAL_PHRASES
            and not re.search(r"(?:^|\s)" + _n("عن") + r"(?:\s|$)", before)
            and re.match(r"\s*" + _n("عن") + r"(?:\s|$)", after) is not None
        )
        if not simple_opening_conarrators:
            flags.add("multi_route")
        text = _WS_RE.sub(" ", _JAMIAN_RE.sub(" ", text)).strip()
    # A mid-isnad period is eShia's usual punctuation for a parallel route
    # («…الصفار. وسعد بن عبد الله عن…»).
    if _PARALLEL_PERIOD_RE.search(text):
        flags.add("multi_route")

    segments = _split_segments(text)
    if any(seg.fork for seg in segments):
        flags.add("multi_route")

    # Same-tier co-narrator alternatives per segment — unless the chain is
    # multi-route, where a «و» may be a route boundary, not a same-tier pair.
    alternatives: list[list[str]] = []
    kept: list[_Segment] = []
    for seg in segments:
        seg_text = _TRAILING_SPEECH_RE.sub("", seg.text).strip(" ،.")
        if seg.phrase == _n("بإسناده عن"):
            flags.add("compressed_isnad")
        if not seg_text:
            continue
        parts = (
            [seg_text]
            if seg.gap or "multi_route" in flags
            else _co_narrator_parts(seg_text, allow_honorific=seg.phrase is not None)
        )
        alternatives.append(parts)
        kept.append(seg)

    total = 1
    for parts in alternatives:
        total *= len(parts)
    if total > MAX_EXPANDED_CHAINS:
        flags.add("co_narrator_cap")
        alternatives = [[parts[0]] for parts in alternatives]
    elif total > 1:
        flags.add("co_narrator_expanded")

    combos: list[list[str]] = [[]]
    for parts in alternatives:
        combos = [combo + [p] for combo in combos for p in parts]

    chains: list[TokenizedChain] = []
    for combo in combos:
        tokens: list[IsnadToken] = []
        chain_flags = set(flags)
        for seg_idx, (seg_text, seg) in enumerate(zip(combo, kept)):
            phrase = seg.phrase
            if seg.gap:
                if seg.gap == OMITTED_INTERMEDIARY:
                    chain_flags.add("raf")
                tokens.append(
                    IsnadToken(
                        raw=seg_text, norm=seg_text, phrase=phrase,
                        node_type=UNKNOWN, relation_kind=seg.gap,
                    )
                )
                continue
            if _CITATION_NOISE_RE.search(seg_text) or _DIGIT_RE.search(seg_text):
                chain_flags.add("citation_noise")
                continue
            boundary = _matn_boundary(seg_text, allow_honorific=phrase is not None)
            if boundary < len(seg_text):
                head = seg_text[:boundary].strip()
                spill = _LEADING_SPEECH_RE.sub("", seg_text[boundary:].strip(" .،:"))
                token = _classify(head, phrase) if head else None
                if token is not None:
                    if _looks_like_matn(token.norm):
                        chain_flags.add("suspicious_token")
                    tokens.append(token)
                if token is not None and token.node_type == IMAM:
                    # Disjunctive hesitation right after the Imam («عن أبي عبد الله ع
                    # أو عمن ذكره عن أبي عبد الله ع») leaves connectivity uncertain.
                    if (
                        spill.strip() == _n("أو")
                        and seg_idx + 1 < len(kept)
                        and kept[seg_idx + 1].gap is not None
                    ):
                        chain_flags.add("disjunctive_gap_doubt")
                    break
                imam = _extract_imam_from_spill(spill)
                if imam is not None:
                    tokens.append(IsnadToken(raw=imam, norm=imam, phrase=None, node_type=IMAM))
                elif _CHAIN_CONTINUATION_RE.match(spill):
                    chain_flags.add("matn_spill")
                break
            token = _classify(seg_text, phrase)
            if token is None:
                continue
            if _looks_like_matn(token.norm):
                chain_flags.add("suspicious_token")
            tokens.append(token)
            if token.node_type == IMAM:
                break  # everything after the Imam is topic/matn, not chain
        if tokens and tokens[-1].node_type != IMAM:
            chain_flags.add("no_imam_terminal")
        if not tokens:
            chain_flags.add("no_parseable_chain")
        chains.append(TokenizedChain(tokens=tokens, flags=chain_flags))
    return chains
