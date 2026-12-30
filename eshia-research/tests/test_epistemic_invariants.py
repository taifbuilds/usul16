"""Automated epistemological invariants & 8-category discourse benchmark for Usul16.

Enforces six global research invariants across the engine:
1. Permutation Invariance: Reordering `witness_ids` cannot change any conclusion,
   count, family representative, dependency, or uncertainty bound (bit-for-bit JSON equality).
2. Duplication Invariance: Repeating a witness UID or adding an intra-book duplicate
   cannot increase independent corroboration.
3. Derivative-Removal Monotonicity: Removing a derivative witness cannot destroy
   an existing primary witness or reduce primary family counts.
4. Parallel Retrieval Symmetry: If `B in find_parallels(A)`, then `A in find_parallels(B)`.
5. Tentative Identity Quarantine: Hedged (`لا يبعد`, `يحتمل`, `قيل`) and relational
   (`مؤذن فلان`, `مولى فلان`) links never transitively collapse into `same_person_clusters`.
6. Compiler Commentary Non-Inflation: Adding inline compiler commentary across all
   eight classical usuli categories never alters `transmitted_matn_raw`, inflates
   matn search counts, or creates false proposition matches — while genuine Imam
   and companion dialogue mentioning `التقية`, `هذا الخبر`, `هذه الرواية`, or Qur'an
   verses is preserved 100% intact.
"""

from __future__ import annotations

import itertools
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from eshia_research.db import Base
from eshia_research.discourse_layers import segment_hadith_discourse
from eshia_research.fts import FTS_HADITHS_TABLE, FTS_PAGES_TABLE, rebuild_fts_indexes, search_hadiths_fts
from eshia_research.mcp import server
from eshia_research.models import (
    Book,
    Chain,
    ChainNode,
    Hadith,
    MentionResolution,
    Person,
    PersonEntryLink,
    PersonRelation,
    RijalEntry,
)
from eshia_research.normalise import normalise_arabic_persian as norm
from eshia_research.report_groups import find_parallels
from eshia_research.rijal.identity_links import (
    materialize_same_person_relations,
    same_person_clusters,
)
from eshia_research.rijal.person_resolver import PERSON_RESOLVER_VERSION
from eshia_research.topic_census import query_topic_hadiths
from eshia_research.witness_ledger import compute_witness_ledger


# --- 1. Eight-Category Usuli Discourse Classification & False-Positive Benchmark ------


EIGHT_CATEGORY_POSITIVE_CASES: list[tuple[str, str, str, str, str]] = [
    # (case_id, source_book_id, matn_part, commentary_part, expected_subkind)
    (
        "taqiyya_tahdhib_10200",
        "10083",
        "نعم عتق رقبة أو صيام أو صدقة.",
        "وهذا الخبر محمول على التقية لانه مذهب قوم من المخالفين والصحيح الاول.",
        "haml_ala_taqiyya",
    ),
    (
        "ijma_istibsar_5078",
        "11002",
        "سمعت أبا عبد الله عليه السلام يقول : مات مولى لابنة حمزة وله ابنة فأعطى رسول الله صلى الله عليه وآله ابنة حمزة النصف وابنته النصف.",
        "فهذا الخبر مخالف لاجماع الفرقة المحقة والاخبار التي قدمناها المتضمنة ، والوجه في هذا الخبر التقية.",
        "mukhalafat_al_ijma",
    ),
    (
        "taqiyya_furuq_istibsar_5316",
        "11002",
        "انه أتي بشارب الخمر فاستقرأه القرآن فقرأ فأخذ رداءه فألقاه مع أردية الناس وقال له خلص رداك فلم يخلصه فحده.",
        "فما يتضمن هذه الأخبار من الفرق بين شرب النبيذ والخمر كل ذلك محمول على التقية لان ذلك أجمع من فروق العامة وأجمعت الطائفة المحقة على أنه لا فرق.",
        "haml_ala_taqiyya",
    ),
    (
        "tarjih_amal",
        "10083",
        "لا بأس بالصلاة في ثوب أصابه نبيذ.",
        "فينبغي أن يكون العمل على الاخبار الاولى لانها أشهر وأضبط.",
        "al_tarjih_bayna_al_akhbar",
    ),
    (
        "jam_urfi_unpunctuated_istibsar_114",
        "11002",
        "إذا وقع السام أبرص في البئر نزح منها سبع دلاء [٢]",
        "فلا ينافي الخبر الأول لان الخبر الأول محمول على الاستحباب وهذا الخبر مطابق لما قدمناه.",
        "al_jam_al_urfi",
    ),
    (
        "sanad_itirad_wuhm",
        "10083",
        "اغسلي رأسك فإذا أردت الركوب فاغسلي جسدك.",
        "فهذا الخبر وهم من الراوي واشتبه عليه ، ومع هذا فهو مرسل لا يعارض به الاخبار المسندة.",
        "itirad_ala_al_sanad",
    ),
    (
        "tawil_matn_short_answer",
        "10083",
        "لا.",
        "ثم قال أيده الله تعالى : (ولا بأس أن يقرأ من سور القرآن ما شاء ما بينه وبين سبع آيات).",
        "al_istidlal_bi_riwaya_ukhra",
    ),
    (
        "tawil_matn_murad",
        "10083",
        "إذا قبل الرجل المرأة من شهوة أو مس فرجها أعاد الوضوء.",
        "فمحمول على الاستحباب ، أو على أنه يغسل يده وغسل اليد قد يسمى وضوءا على ما تقدم ، والذي يدل على هذا التأويل :",
        "tawil_al_matn",
    ),
    (
        "istidlal_zahir_quran",
        "10083",
        "المطلقة ثلاثا لا تحل له حتى تنكح زوجا غيره.",
        "فظاهر الكتاب يدل على ما ذكرناه لقوله تعالى حتى تنكح زوجا غيره.",
        "al_istidlal_bi_zahir_al_quran",
    ),
]

GENUINE_IMAM_AND_NARRATOR_NEGATIVE_CONTROLS: list[tuple[str, str, str]] = [
    # Must NEVER be segmented (`has_inline_compiler_commentary == False`)
    (
        "imam_taqiyya_doctrine",
        "10083",
        "سمعت أبا عبد الله عليه السلام يقول : التقية ديني ودين آبائي ولا إيمان لمن لا تقية له.",
    ),
    (
        "imam_patience_on_taqiyya",
        "11002",
        "قال أبو جعفر عليه السلام : أولئك يؤتون أجرهم مرتين بما صبروا على التقية ويدرؤون بالحسنة السيئة.",
    ),
    (
        "narrator_presented_riwaya",
        "10083",
        "قال : عرضت هذه الرواية على أبي الحسن الرضا عليه السلام فقال : صدق ، هكذا قال أبي.",
    ),
    (
        "narrator_dialogue_hadha_khabar",
        "11005",
        "فقلت لمحمد بن الحسن يا أبا جعفر وددت أن هذا الخبر جاء من غير جهة أحمد بن أبي عبد الله فقال لقد حدثني قبل الحيرة بعشر سنين.",
    ),
    (
        "imam_quoting_quran_verse",
        "10083",
        "فقال أبو عبد الله عليه السلام : إن الله تبارك وتعالى يقول في كتابه : ما جعل عليكم في الدين من حرج.",
    ),
    (
        "samaa_opposing_clauses_without_commentary",
        "11002",
        "سأل رجل أبا عبد الله عليه السلام وأنا حاضر فقال إني رجل أبيع العذرة فما تقول؟ فقال : حرام بيعها وثمنها وقال : لا بأس ببيع العذرة.",
    ),
]


def test_eight_category_discourse_classification_and_negative_controls() -> None:
    for cid, sbid, matn_part, comm_part, expected_tag in EIGHT_CATEGORY_POSITIVE_CASES:
        combined = f"{matn_part} {comm_part}"
        seg = segment_hadith_discourse(sbid, combined)
        assert seg["has_inline_compiler_commentary"] is True, f"Missed compiler commentary in {cid}"
        assert seg["transmitted_matn_raw"] == matn_part, (
            f"Bad transmitted_matn_raw in {cid}: {seg['transmitted_matn_raw']!r}"
        )
        assert expected_tag in seg["compiler_commentary"][0]["subkinds"], (
            f"Expected {expected_tag} in {cid}, got {seg['compiler_commentary'][0]['subkinds']}"
        )

    for cid, sbid, pure_matn in GENUINE_IMAM_AND_NARRATOR_NEGATIVE_CONTROLS:
        seg = segment_hadith_discourse(sbid, pure_matn)
        assert seg["has_inline_compiler_commentary"] is False, (
            f"False-positive truncation on genuine report {cid}: {seg}"
        )
        assert seg["transmitted_matn_raw"] == pure_matn


def test_nested_transmitter_commentary_kalam_al_rawi_and_parallel_boundary_consistency() -> None:
    # 1. Istibsar 4:172 #652 (istibsar-5079): THREE speakers (Imam -> Abu 'Ali Ibn Sama'a -> Shaykh al-Tusi)
    s_ist = segment_hadith_discourse(
        "11002",
        "مات مولى لحمزة بن عبد المطلب عليه‌السلام فدفع رسول الله صلى‌الله‌عليه‌وآله ميراثه إلى بنت حمزة ، "
        "قال أبو علي الحسن بن محمد بن سماعة هذه الرواية تدل على أنه لم يكن للمولى بنت كما تروي العامة وأن المرأة أيضا ترث الولاء ليس كما يروون العامة. "
        "قال محمد بن الحسن : هذا الخبر يدل على أن البنت ترث من ميراث المولى كما يرث الابن وهو الأظهر من مذهب أصحابنا.",
    )
    assert s_ist["has_inline_compiler_commentary"] is True
    assert s_ist["transmitted_matn_raw"].endswith("إلى بنت حمزة")
    assert "قال أبو علي" not in s_ist["transmitted_matn_raw"]
    assert len(s_ist["compiler_commentary"]) == 2
    assert s_ist["compiler_commentary"][0]["layer_type"] == "kalam_al_rawi"
    assert "أبو علي الحسن بن محمد بن سماعة" in s_ist["compiler_commentary"][0]["speaker_ar"]
    assert s_ist["compiler_commentary"][1]["layer_type"] == "kalam_al_musannif"
    assert "الطوسي" in s_ist["compiler_commentary"][1]["speaker_ar"]

    # 2. Tahdhib 9:331 #1191 (tahdhib-12518): MUST NOT leave `قال أبو علي :` stranded on matn!
    s_tah = segment_hadith_discourse(
        "10083",
        "مات مولى لحمزة بن عبد المطلب رضي‌الله‌عنه فدفع رسول الله صلى‌الله‌عليه‌وآله ميراثه إلى بنت حمزة رضي‌الله‌عنه. "
        "قال أبو علي : هذه الرواية تدل على انه لم يكن للمولى بنت كما تروي العامة وإن المرأة أيضا ترث الولاء ليس كما يرون العامة.",
    )
    assert s_tah["has_inline_compiler_commentary"] is True
    assert s_tah["transmitted_matn_raw"].endswith("بنت حمزة رضي\u200cالله\u200cعنه.")
    assert "قال أبو علي" not in s_tah["transmitted_matn_raw"]
    assert s_tah["compiler_commentary"][0]["layer_type"] == "kalam_al_rawi"
    assert "أبو علي" in s_tah["compiler_commentary"][0]["speaker_ar"]

    # 3. al-Kafi 7:135 (alkafi-13581): Same Ibn Sama'a gloss inside al-Kafi (`قال الحسن فهذه الرواية تدل...`)
    s_kafi = segment_hadith_discourse(
        "11005",
        "مات مولى لحمزة بن عبد المطلب فدفع رسول الله ص ميراثه إلى ابنة حمزة. "
        "قال الحسن فهذه الرواية تدل على أنه لم يكن للمولى ابنة كما تروي العامة وأن المرأة أيضا ترث الولاء.",
    )
    assert s_kafi["has_inline_compiler_commentary"] is True
    assert s_kafi["transmitted_matn_raw"] == "مات مولى لحمزة بن عبد المطلب فدفع رسول الله ص ميراثه إلى ابنة حمزة."
    assert s_kafi["compiler_commentary"][0]["layer_type"] == "kalam_al_rawi"

    # 4. al-Fadl b. Shadhan's chronological rijal critique (tahdhib-12519 / istibsar-5081)
    s_fadl = segment_hadith_discourse(
        "10083",
        "أخبرك فيها بقضاء علي بن أبي طالب عليه‌السلام جعل للبنت النصف وللمرأة الثمن وما بقي رد على البنت ولم يعط الموالي شيئا. "
        "قال الفضل : وهذا الخبر أصح مما رواه سلمة بن كهيل لان سلمة لم يدرك عليا عليه‌السلام وسويدا قد أدرك عليا عليه‌السلام.",
    )
    assert s_fadl["has_inline_compiler_commentary"] is True
    assert "قال الفضل" not in s_fadl["transmitted_matn_raw"]
    assert s_fadl["compiler_commentary"][0]["layer_type"] == "kalam_al_rawi"
    assert "الفضل" in s_fadl["compiler_commentary"][0]["speaker_ar"]


# --- 2. Six Automated Epistemological Invariants --------------------------------------


def _build_invariant_fixture_db() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = Session(engine)

    b_kafi = Book(source_book_id="11005", title_original="الكافي", title_normalised=norm("الكافي"), source_url="https://lib.eshia.ir/11005")
    b_tah = Book(source_book_id="10083", title_original="التهذيب", title_normalised=norm("التهذيب"), source_url="https://lib.eshia.ir/10083")
    b_ist = Book(source_book_id="11002", title_original="الاستبصار", title_normalised=norm("الاستبصار"), source_url="https://lib.eshia.ir/11002")
    b_muj = Book(source_book_id="14036", title_original="معجم رجال الحديث", title_normalised=norm("معجم رجال الحديث"), source_url="https://lib.eshia.ir/14036")
    db.add_all([b_kafi, b_tah, b_ist, b_muj])
    db.flush()

    # Persons: Kulayni (16355), Ahmad b. Muhammad b. Isa (901), Hasan b. Ali b. Yaqtin (3500),
    # Husayn b. Ali b. Yaqtin (3537), Ali b. Yaqtin (8546), Zurara (4945)
    p_kul = Person(id=16355, canonical_name_ar="محمد بن يعقوب الكليني", canonical_name_norm=norm("محمد بن يعقوب الكليني"), kind="individual")
    p_ahm = Person(id=901, canonical_name_ar="أحمد بن محمد بن عيسى", canonical_name_norm=norm("أحمد بن محمد بن عيسى"), kind="individual")
    p_has = Person(id=3500, canonical_name_ar="الحسن بن علي بن يقطين", canonical_name_norm=norm("الحسن بن علي بن يقطين"), kind="individual")
    p_hus = Person(id=3537, canonical_name_ar="الحسين بن علي بن يقطين", canonical_name_norm=norm("الحسين بن علي بن يقطين"), kind="individual")
    p_ali = Person(id=8546, canonical_name_ar="علي بن يقطين", canonical_name_norm=norm("علي بن يقطين"), kind="individual")
    p_zur = Person(id=4945, canonical_name_ar="زرارة بن أعين", canonical_name_norm=norm("زرارة بن أعين"), kind="individual")
    db.add_all([p_kul, p_ahm, p_has, p_hus, p_ali, p_zur])
    db.flush()
    db.add(PersonRelation(person_id=3537, related_person_id=8546, relation_kind="father"))

    zakat_matn_k = "سألت أبا الحسن ع عن المال الذي لا يعمل به ولا يقلب قال يلزمه الزكاة في كل سنة إلا أن يسبك."
    zakat_matn_i = "سألت أبا الحسن ع عن المال الذي لا يعمل به ولا يقلب قال تلزمه الزكاة إلا أن يسبك."
    zakat_matn_t = "سألت أبا الحسن ع عن المال الذي لا يعمل به ولا يقلب قال يلزمه الزكاة في كل سنة إلا أن يسبك. وهذا الخبر محمول على التقية لانه مذهب قوم من المخالفين."

    # Preceding Kulayni-headed reports in Istibsar & Tahdhib so `عنه` resolves to Kulayni!
    h_ist_prev = Hadith(
        public_id="istibsar-1898",
        book_id=b_ist.id,
        sequence_in_book=1,
        sequence_in_page=1,
        volume_start=2,
        page_start=7,
        volume_end=2,
        page_end=7,
        isnad_raw="محمد بن يعقوب عن زرارة",
        isnad_normalised=norm("محمد بن يعقوب عن زرارة"),
        matn_raw="حديث آخر مستقل.",
        matn_normalised=norm("حديث آخر مستقل."),
        full_text_raw="حديث آخر مستقل.",
        full_text_normalised=norm("حديث آخر مستقل."),
        source_url="https://lib.eshia.ir/11002/2/7",
    )
    h_tah_prev = Hadith(
        public_id="tahdhib-4194",
        book_id=b_tah.id,
        sequence_in_book=1,
        sequence_in_page=1,
        volume_start=4,
        page_start=7,
        volume_end=4,
        page_end=7,
        isnad_raw="محمد بن يعقوب عن زرارة",
        isnad_normalised=norm("محمد بن يعقوب عن زرارة"),
        matn_raw="حديث آخر مستقل.",
        matn_normalised=norm("حديث آخر مستقل."),
        full_text_raw="حديث آخر مستقل.",
        full_text_normalised=norm("حديث آخر مستقل."),
        source_url="https://lib.eshia.ir/10083/4/7",
    )

    h_kafi = Hadith(
        public_id="alkafi-5780",
        book_id=b_kafi.id,
        sequence_in_book=1,
        sequence_in_page=1,
        volume_start=3,
        page_start=518,
        volume_end=3,
        page_end=518,
        isnad_raw="عدة من أصحابنا عن أحمد بن محمد بن عيسى عن الحسن بن علي بن يقطين عن أخيه الحسين عن علي بن يقطين",
        isnad_normalised=norm("عدة من أصحابنا عن أحمد بن محمد بن عيسى عن الحسن بن علي بن يقطين عن أخيه الحسين عن علي بن يقطين"),
        matn_raw=zakat_matn_k,
        matn_normalised=norm(zakat_matn_k),
        full_text_raw=zakat_matn_k,
        full_text_normalised=norm(zakat_matn_k),
        source_url="https://lib.eshia.ir/11005/3/518",
    )
    h_ist = Hadith(
        public_id="istibsar-1899",
        book_id=b_ist.id,
        sequence_in_book=2,
        sequence_in_page=2,
        volume_start=2,
        page_start=7,
        volume_end=2,
        page_end=7,
        isnad_raw="عنه عن عدة من أصحابنا عن أحمد بن محمد بن عيسى عن الحسن بن علي بن يقطين عن أخيه عن أبيه",
        isnad_normalised=norm("عنه عن عدة من أصحابنا عن أحمد بن محمد بن عيسى عن الحسن بن علي بن يقطين عن أخيه عن أبيه"),
        matn_raw=zakat_matn_i,
        matn_normalised=norm(zakat_matn_i),
        full_text_raw=zakat_matn_i,
        full_text_normalised=norm(zakat_matn_i),
        source_url="https://lib.eshia.ir/11002/2/7",
    )
    h_tah = Hadith(
        public_id="tahdhib-4195",
        book_id=b_tah.id,
        sequence_in_book=2,
        sequence_in_page=2,
        volume_start=4,
        page_start=7,
        volume_end=4,
        page_end=7,
        isnad_raw="وعنه عن عدة من أصحابنا عن أحمد بن محمد بن عيسى عن الحسن بن علي بن يقطين عن أخيه الحسين بن علي بن يقطين",
        isnad_normalised=norm("وعنه عن عدة من أصحابنا عن أحمد بن محمد بن عيسى عن الحسن بن علي بن يقطين عن أخيه الحسين بن علي بن يقطين"),
        matn_raw=zakat_matn_t,
        matn_normalised=norm(zakat_matn_t),
        full_text_raw=zakat_matn_t,
        full_text_normalised=norm(zakat_matn_t),
        source_url="https://lib.eshia.ir/10083/4/7",
    )
    # Independent second family on same topic via Zurara
    h_kafi_zur = Hadith(
        public_id="alkafi-5782",
        book_id=b_kafi.id,
        sequence_in_book=2,
        sequence_in_page=2,
        volume_start=3,
        page_start=518,
        volume_end=3,
        page_end=518,
        isnad_raw="أحمد بن محمد بن عيسى عن زرارة عن أبي الحسن ع",
        isnad_normalised=norm("أحمد بن محمد بن عيسى عن زرارة عن أبي الحسن ع"),
        matn_raw=zakat_matn_k,
        matn_normalised=norm(zakat_matn_k),
        full_text_raw=zakat_matn_k,
        full_text_normalised=norm(zakat_matn_k),
        source_url="https://lib.eshia.ir/11005/3/518",
    )
    db.add_all([h_ist_prev, h_tah_prev, h_kafi, h_ist, h_tah, h_kafi_zur])
    db.flush()

    def _add_chain(h_obj: Hadith, specs: list[tuple[str, str, int | None]]) -> None:
        c = Chain(hadith_id=h_obj.id, chain_number=1, raw_isnad=h_obj.isnad_raw or "", node_count=len(specs))
        db.add(c)
        db.flush()
        for pos, (tok, ntype, pid) in enumerate(specs):
            nd = ChainNode(
                chain_id=c.id,
                position=pos,
                raw_token=tok,
                token_normalised=norm(tok),
                node_type=ntype,
            )
            db.add(nd)
            db.flush()
            if pid is not None:
                db.add(
                    MentionResolution(
                        chain_node_id=nd.id,
                        resolver_version=PERSON_RESOLVER_VERSION,
                        rank=1,
                        person_id=pid,
                        status="resolved",
                    )
                )

    _add_chain(h_ist_prev, [("محمد بن يعقوب", "named_narrator", 16355), ("زرارة", "named_narrator", 4945)])
    _add_chain(h_tah_prev, [("محمد بن يعقوب", "named_narrator", 16355), ("زرارة", "named_narrator", 4945)])
    _add_chain(
        h_kafi,
        [
            ("عدة من أصحابنا", "collective_phrase", None),
            ("أحمد بن محمد بن عيسى", "named_narrator", 901),
            ("الحسن بن علي بن يقطين", "named_narrator", 3500),
            ("أخيه الحسين", "named_narrator", 3537),
            ("علي بن يقطين", "named_narrator", 8546),
        ],
    )
    _add_chain(
        h_ist,
        [
            ("عنه", "pronoun_relation", None),
            ("عدة من أصحابنا", "collective_phrase", None),
            ("أحمد بن محمد بن عيسى", "named_narrator", 901),
            ("الحسن بن علي بن يقطين", "named_narrator", 3500),
            ("أخيه", "pronoun_relation", 3537),
            ("أبيه", "pronoun_relation", 8546),
        ],
    )
    _add_chain(
        h_tah,
        [
            ("وعنه", "pronoun_relation", None),
            ("عدة من أصحابنا", "collective_phrase", None),
            ("أحمد بن محمد بن عيسى", "named_narrator", 901),
            ("الحسن بن علي بن يقطين", "named_narrator", 3500),
            ("أخيه الحسين بن علي بن يقطين", "named_narrator", 3537),
        ],
    )
    _add_chain(
        h_kafi_zur,
        [
            ("أحمد بن محمد بن عيسى", "named_narrator", 901),
            ("زرارة", "named_narrator", 4945),
            ("أبي الحسن ع", "imam", None),
        ],
    )

    rebuild_fts_indexes(db, tables=[FTS_HADITHS_TABLE, FTS_PAGES_TABLE])
    db.commit()
    return db


def test_invariants_1_2_3_permutation_duplication_and_derivative_monotonicity() -> None:
    db = _build_invariant_fixture_db()

    # Test both 3-witness disputed Kulayni/Tusi trio (6 permutations) and 4-witness multi-family set (24 permutations)
    for witness_set in (
        ["alkafi-5780", "istibsar-1899", "tahdhib-4195"],
        ["istibsar-1899", "tahdhib-4195"],
        ["alkafi-5780", "istibsar-1899", "tahdhib-4195", "alkafi-5782"],
    ):
        for mode in ("conservative", "most_probable"):
            perms = list(itertools.permutations(witness_set))
            baseline = compute_witness_ledger(db, witness_ids=list(perms[0]), mode=mode)

            # Invariant 1: Exact bit-for-bit JSON permutation invariance across ALL N! orderings
            for perm in perms[1:]:
                res_p = compute_witness_ledger(db, witness_ids=list(perm), mode=mode)
                assert res_p == baseline, f"Order dependence detected for {perm} in {mode}!"

            # Competing chain readings (`علي بن يقطين` 8546 vs `الحسين بن علي بن يقطين` 3537) must BOTH remain visible!
            disputed_fams = [f for f in baseline["transmission_families"] if f["has_endpoint_disagreement"]]
            assert len(disputed_fams) == 1
            variant_pids = {v["cluster_root_person_id"] for v in disputed_fams[0]["endpoint_variants"]}
            assert variant_pids == {8546, 3537}
            assert baseline["endpoint_uncertainty_bounds"]["disputed_family_count"] == 1
            assert (
                baseline["endpoint_uncertainty_bounds"]["max_endpoints_if_disputed_variants_split"]
                > baseline["endpoint_uncertainty_bounds"]["min_independent_endpoints"]
            )

            # Invariant 2: Duplicating witnesses never increases corroboration or alters ledger
            duplicated = compute_witness_ledger(
                db, witness_ids=list(witness_set) + list(reversed(witness_set)), mode=mode
            )
            assert duplicated == baseline

            # Invariant 3: Removing derivative witnesses cannot destroy existing primary representatives
            prim_uids = {w["witness_uid"] for w in baseline["witnesses"] if w["is_independent_witness"]}
            deriv_uids = [w["witness_uid"] for w in baseline["witnesses"] if not w["is_independent_witness"]]
            for d_uid in deriv_uids:
                reduced_list = [u for u in witness_set if u != d_uid]
                reduced = compute_witness_ledger(db, witness_ids=reduced_list, mode=mode)
                assert reduced["independent_witness_count"] == baseline["independent_witness_count"]
                reduced_prim_uids = {w["witness_uid"] for w in reduced["witnesses"] if w["is_independent_witness"]}
                assert reduced_prim_uids == prim_uids


def test_invariant_4_parallel_retrieval_symmetry() -> None:
    db = _build_invariant_fixture_db()
    cluster = ["alkafi-5780", "istibsar-1899", "tahdhib-4195", "alkafi-5782"]
    for a in cluster:
        det_a = server.get_report_detail(uid=a, find_parallels=True, db=db)
        found_from_a = set(det_a["parallels"]["all_primary_witness_uids"])
        assert len(found_from_a) >= 2
        for b in found_from_a:
            det_b = server.get_report_detail(uid=b, find_parallels=True, db=db)
            assert a in set(det_b["parallels"]["all_primary_witness_uids"]), (
                f"Asymmetric parallel link: {b} in parallels({a}) but {a} not in parallels({b})"
            )


def test_invariant_5_tentative_identity_never_transitively_merges() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = Session(engine)

    mujam = Book(source_book_id="14036", title_original="معجم", title_normalised=norm("معجم"), source_url="https://lib.eshia.ir/14036")
    db.add(mujam)
    db.flush()

    # Chain: A definitely = B (`تقدم بعنوان`), B tentatively = C (`لا يبعد اتحاده`), C occupational (`مؤذن D`)
    e_a = RijalEntry(id=1, book_id=mujam.id, entry_kind="mujam_numbered_entry", entry_number=1, title_raw="أبو زيد الكوفي", title_normalised=norm("أبو زيد الكوفي"), canonical_name_raw="أبو زيد الكوفي", canonical_name_normalised=norm("أبو زيد الكوفي"), text_raw="1- أبو زيد الكوفي: تقدم بعنوان زيد بن عمرو.", text_normalised=norm("1- أبو زيد الكوفي: تقدم بعنوان زيد بن عمرو."))
    e_b = RijalEntry(id=2, book_id=mujam.id, entry_kind="mujam_numbered_entry", entry_number=2, title_raw="زيد بن عمرو", title_normalised=norm("زيد بن عمرو"), canonical_name_raw="زيد بن عمرو", canonical_name_normalised=norm("زيد بن عمرو"), text_raw="2- زيد بن عمرو: ولا يبعد اتحاده مع زيد بن عامر مؤذن جعفر بن بشير المتقدم.", text_normalised=norm("2- زيد بن عمرو: ولا يبعد اتحاده مع زيد بن عامر مؤذن جعفر بن بشير المتقدم."))
    e_c = RijalEntry(id=3, book_id=mujam.id, entry_kind="mujam_numbered_entry", entry_number=3, title_raw="زيد بن عامر", title_normalised=norm("زيد بن عامر"), canonical_name_raw="زيد بن عامر", canonical_name_normalised=norm("زيد بن عامر"), text_raw="3- زيد بن عامر: مؤذن جعفر بن بشير.", text_normalised=norm("3- زيد بن عامر: مؤذن جعفر بن بشير."))
    e_d = RijalEntry(id=4, book_id=mujam.id, entry_kind="mujam_numbered_entry", entry_number=4, title_raw="جعفر بن بشير", title_normalised=norm("جعفر بن بشير"), canonical_name_raw="جعفر بن بشير", canonical_name_normalised=norm("جعفر بن بشير"), text_raw="4- جعفر بن بشير: ثقة.", text_normalised=norm("4- جعفر بن بشير: ثقة."))
    db.add_all([e_a, e_b, e_c, e_d])
    db.flush()

    db.add_all([
        Person(id=10, canonical_name_ar="أبو زيد الكوفي", canonical_name_norm=norm("أبو زيد الكوفي"), kind="individual", origin="mujam_entry", primary_entry_id=1),
        Person(id=20, canonical_name_ar="زيد بن عمرو", canonical_name_norm=norm("زيد بن عمرو"), kind="individual", origin="mujam_entry", primary_entry_id=2),
        Person(id=30, canonical_name_ar="زيد بن عامر", canonical_name_norm=norm("زيد بن عامر"), kind="individual", origin="mujam_entry", primary_entry_id=3),
        Person(id=40, canonical_name_ar="جعفر بن بشير", canonical_name_norm=norm("جعفر بن بشير"), kind="individual", origin="mujam_entry", primary_entry_id=4),
    ])
    db.flush()
    db.add_all([
        PersonEntryLink(person_id=10, entry_id=1, link_type="tamyiz_discussion", evidence_quote=e_a.text_normalised),
        PersonEntryLink(person_id=20, entry_id=2, link_type="tamyiz_discussion", evidence_quote=e_b.text_normalised),
    ])
    db.commit()

    materialize_same_person_relations(db, refresh_quotes=True, commit=True)
    clusters = same_person_clusters(db, {10, 20, 30, 40})
    assert clusters[10] == {10, 20}
    assert clusters[30] == {30}
    assert clusters[40] == {40}


def test_invariant_6_compiler_commentary_cannot_increase_hadith_evidence() -> None:
    db = _build_invariant_fixture_db()
    # `tahdhib-4195` in fixture has appended `وهذا الخبر محمول على التقية لانه مذهب قوم من المخالفين.`
    assert search_hadiths_fts(db, "محمول على التقية", phrase=True) == []
    assert search_hadiths_fts(db, "مذهب قوم من المخالفين", phrase=True) == []
    assert len(search_hadiths_fts(db, "محمول على التقية", phrase=True, compiler_commentary_only=True)) == 1

    tc = query_topic_hadiths(
        db,
        queries=["محمول على التقية", "مذهب قوم من المخالفين"],
        chapter_cues=[],
        source_book_ids=["10083", "11002"],
    )
    assert tc["coverage_ledger"]["deduplication"]["raw_matched_reports"] == 0

    ledger = compute_witness_ledger(
        db,
        witness_ids=["tahdhib-4195"],
        proposition_queries=["محمول على التقية"],
    )
    assert ledger["proposition_verification"]["verified_matching_witness_count"] == 0


# --- 3. Permanent Regression Suite from the 300-Case Dev Split Repairs -----------------


def test_dev300_regression_commentary_nested_jurists_and_fadl_ibn_rabi_negative() -> None:
    # 1. Footnote marker + proclitic `ب` before `هذا الحديث` (`tahdhib-10446` pattern)
    s_10446 = segment_hadith_discourse(
        "10083",
        "سألته عن رجل خير امرأته فاختارت نفسها بانت منه؟ قال : لا انما هذا شئ كان لرسول الله خاصة "
        "[١]قال الحسن بن سماعة وبهذا الحديث نأخذ في الخيار.",
    )
    assert s_10446["has_inline_compiler_commentary"] is True
    assert "قال الحسن بن سماعة" not in s_10446["transmitted_matn_raw"]
    assert s_10446["compiler_commentary"][0]["layer_type"] == "kalam_al_rawi"

    # 2. Nested jurist citations inside al-Tusi's `kalam_al_musannif` (`tahdhib-10268` & `tahdhib-12622` patterns)
    s_12622 = segment_hadith_discourse(
        "10083",
        "انه كان يورث المجوسي إذا تزوج بامه وابنته من وجهين. "
        "قال محمد بن الحسن : قد اختلفت اصحابنا في ميراث المجوسي. "
        "فقال يونس بن عبد الرحمان وكثير ممن تبعه من المتأخرين : انه لا يورث الا من جهة النسب والسبب "
        "وقال الفضل بن شاذان وقوم من المتأخرين ممن تبعوه على : انه يورث من جهة النسب على كل حال.",
    )
    assert s_12622["has_inline_compiler_commentary"] is True
    assert s_12622["transmitted_matn_raw"] == "انه كان يورث المجوسي إذا تزوج بامه وابنته من وجهين."
    layer_types = [l["layer_type"] for l in s_12622["compiler_commentary"]]
    assert "kalam_al_musannif" in layer_types
    assert "kalam_al_rawi" in layer_types

    # 3. Hard negative control (`tahdhib-5521`): Abbasid vizier al-Fadl b. al-Rabi' speaking to Imam al-Kazim
    s_5521 = segment_hadith_discourse(
        "10083",
        "وآخر عهدي بابي انه دخل على الفضل بن الربيع وعليه ثوبان وساج فقال الفضل بن الربيع : "
        "يا ابا الحسن ان لنا بك اسوة انت مفرد للحج وانا مفرد فقال له ابي : لا ما انا مفرد انا متمتع.",
    )
    assert s_5521["has_inline_compiler_commentary"] is False


def test_dev300_regression_align_isnads_matn_variants_marfu_chrono_and_stage2_tier_a() -> None:
    from eshia_research.mcp.audit import (
        _build_hadith_methodology_comparison,
        detect_chain_chronological_anomalies,
    )
    from eshia_research.models import HadithGrading, PersonGeneration, StagedChain, StagedChainNode, StagedReport
    from eshia_research.scholarly_reasoning import align_parallel_isnads, compare_parallel_matns

    # A. Parallel isnad alignment on `وبهذا الإسناد` vs mashyakha abbreviation & pronominal `أبيه`
    al_backref = align_parallel_isnads(
        [
            {
                "witness_uid": "tahdhib-234",
                "non_masum_links": [
                    {"position": 0, "surface_form": "وبهذا الاسناد", "cluster_root_person_id": None, "canonical_name_ar": None},
                    {"position": 1, "surface_form": "الحسين بن سعيد", "cluster_root_person_id": 3406, "canonical_name_ar": "الحسين بن سعيد"},
                    {"position": 2, "surface_form": "زرارة", "cluster_root_person_id": 4945, "canonical_name_ar": "زرارة"},
                ],
            },
            {
                "witness_uid": "istibsar-228",
                "non_masum_links": [
                    {"position": 0, "surface_form": "الحسين", "cluster_root_person_id": 3406, "canonical_name_ar": "الحسين بن سعيد"},
                    {"position": 1, "surface_form": "زرارة", "cluster_root_person_id": 4945, "canonical_name_ar": "زرارة"},
                ],
            },
        ]
    )
    assert any(d["discrepancy_type"] == "upper_tariq_referenced_vs_abbreviated" for d in al_backref["discrepancies"])

    # B. Structured matn_variants including polarity shifts (`لا` omitted/added) and verb inflections
    mv = compare_parallel_matns(
        [
            ("tahdhib-34", "سألت الرضا عليه السلام عن القيء والرعاف والمدة أتنقض الوضوء أم لا؟ قال : لا تنقض شيئا."),
            ("istibsar-265", "سألت الرضا عليه السلام عن القيء والرعاف والمدة أينقض الوضوء أم لا؟ قال : ينقض شيئا."),
        ]
    )
    assert mv["has_matn_variants"] is True
    assert len(mv["polarity_or_negation_differences"]) >= 1

    # C. Marfu' in `transmission_phrase` (even on an Imam node) & compound `raw_token` (`عمن ذكره`)
    mc = _build_hadith_methodology_comparison(
        [
            {
                "chain_number": 1,
                "nodes": [
                    {"position": 0, "raw_token": "الحسين بن محمد", "transmission_phrase": None, "node_type": "named_narrator", "effective_resolution": {"status": "resolved"}},
                    {"position": 1, "raw_token": "محمد بن علي", "transmission_phrase": "عن", "node_type": "named_narrator", "effective_resolution": {"status": "resolved"}},
                    {"position": 2, "raw_token": "عن أبي عبد الله ع", "transmission_phrase": "رفعه", "node_type": "imam", "effective_resolution": {"status": "resolved"}},
                ],
            }
        ],
        [HadithGrading(grader_key="majlisi", author_name_en="al-Majlisi", grade_ar="مرفوع", grade_en="Marfu'")],
    )
    assert mc["is_formally_connected"] is False
    assert len(mc["anonymous_intermediaries"]) >= 1

    # D. Boroujerdi tabaqat chronological chasm (>=3 generations):
    #    - Unanchored `propagated`-only generation estimates must NOT emit circular chasms;
    #    - Anchor-backed (`ashab_anchor` / `anchor_and_propagated`) pairs DO emit chasms,
    #      including terminal Ma'sum surface inference (`رأيت أمير المؤمنين ع`).
    propagated_only_anoms = detect_chain_chronological_anomalies(
        [
            {
                "chain_number": 1,
                "nodes": [
                    {
                        "position": 0,
                        "raw_token": "سلمان الفارسي",
                        "transmission_phrase": "عن",
                        "node_type": "named_narrator",
                        "effective_resolution": {
                            "status": "resolved",
                            "person": {
                                "person_id": 5315,
                                "canonical_name_ar": "سلمان الفارسي",
                                "generation": {"gen_lo": 7, "gen_hi": 7, "method": "propagated"},
                            },
                        },
                        "ranked_resolutions": [],
                    },
                    {
                        "position": 1,
                        "raw_token": "رأيت أمير المؤمنين ع",
                        "transmission_phrase": None,
                        "node_type": "named_narrator",
                        "effective_resolution": {"status": "text_or_chain_issue", "person": None},
                        "ranked_resolutions": [],
                    },
                ],
            }
        ]
    )
    assert propagated_only_anoms == []

    anoms = detect_chain_chronological_anomalies(
        [
            {
                "chain_number": 1,
                "nodes": [
                    {
                        "position": 0,
                        "raw_token": "هشام بن الحكم",
                        "transmission_phrase": "عن",
                        "node_type": "named_narrator",
                        "effective_resolution": {
                            "status": "resolved",
                            "person": {
                                "person_id": 13500,
                                "canonical_name_ar": "هشام بن الحكم",
                                "generation": {"gen_lo": 5, "gen_hi": 7, "method": "ashab_anchor"},
                            },
                        },
                        "ranked_resolutions": [],
                    },
                    {
                        "position": 1,
                        "raw_token": "رأيت أمير المؤمنين ع",
                        "transmission_phrase": None,
                        "node_type": "named_narrator",
                        "effective_resolution": {"status": "text_or_chain_issue", "person": None},
                        "ranked_resolutions": [],
                    },
                ],
            }
        ]
    )
    assert len(anoms) == 1
    assert anoms[0]["anomaly_type"] == "generational_chasm_inqaṭa"
    assert anoms[0]["generation_gap"] == 4

    # E. Stage 2 -> al-Kulayni Tier A dependency with unresolved/abbreviated terminal surface + possessive topic fallback
    db = _build_invariant_fixture_db()
    db.add_all(
        [
            PersonGeneration(person_id=3500, resolver_version="tabaqat_c1", gen_lo=9, gen_hi=9, method="propagated"),
            PersonGeneration(person_id=8546, resolver_version="tabaqat_c1", gen_lo=5, gen_hi=5, method="ashab_anchor"),
        ]
    )
    b_irshad = Book(source_book_id="27035", title_original="الإرشاد", title_normalised=norm("الإرشاد"), source_url="https://lib.eshia.ir/27035")
    db.add(b_irshad)
    db.flush()
    sr = StagedReport(
        id=999001,
        source_book_id="27035",
        tier="1B",
        layer="primary_text",
        compiler_death_ah=413,
        volume=2,
        start_page=300,
        end_page=300,
        isnad_raw="أخبرني أبو القاسم عن محمد بن يعقوب عن أحمد بن محمد بن عيسى عن علي بن يقطين",
        matn_raw="سألت أبا الحسن ع عن المال الذي لا يعمل به ولا يقلب قال يلزمه الزكاة في كل سنة إلا أن يسبك.",
        matn_norm=norm("سألت أبا الحسن ع عن المال الذي لا يعمل به ولا يقلب قال يلزمه الزكاة في كل سنة إلا أن يسبك."),
        source_url="https://lib.eshia.ir/27035/2/300",
    )
    db.add(sr)
    db.flush()
    sc = StagedChain(staged_report_id=sr.id, chain_index=0, opening_type="full", isnad_raw=sr.isnad_raw or "")
    db.add(sc)
    db.flush()
    db.add_all(
        [
            StagedChainNode(staged_chain_id=sc.id, position=0, surface_form="أبو القاسم", surface_norm=norm("أبو القاسم"), resolution_status="unresolved", is_gap=False),
            StagedChainNode(staged_chain_id=sc.id, position=1, surface_form="محمد بن يعقوب", surface_norm=norm("محمد بن يعقوب"), resolved_person_id=16355, resolution_status="resolved", is_gap=False),
            StagedChainNode(staged_chain_id=sc.id, position=2, surface_form="أحمد بن محمد", surface_norm=norm("أحمد بن محمد"), resolution_status="unresolved", is_gap=False),
            StagedChainNode(staged_chain_id=sc.id, position=3, surface_form="علي ابن يقطين", surface_norm=norm("علي ابن يقطين"), resolution_status="unresolved", is_gap=False),
        ]
    )
    h_shaf = Hadith(
        public_id="alkafi-9991",
        book_id=1,
        sequence_in_book=99,
        sequence_in_page=1,
        volume_start=8,
        page_start=1,
        volume_end=8,
        page_end=1,
        isnad_raw="محمد بن يحيى عن أبي عبد الله ع",
        isnad_normalised=norm("محمد بن يحيى عن أبي عبد الله ع"),
        matn_raw="إنما شفاعتي لأهل الكبائر من أمتي.",
        matn_normalised=norm("إنما شفاعتي لأهل الكبائر من أمتي."),
        full_text_raw="إنما شفاعتي لأهل الكبائر من أمتي.",
        full_text_normalised=norm("إنما شفاعتي لأهل الكبائر من أمتي."),
        source_url="https://lib.eshia.ir/11005/8/1",
    )
    db.add(h_shaf)
    db.flush()
    rebuild_fts_indexes(db, tables=[FTS_HADITHS_TABLE])
    db.commit()

    wl_st = compute_witness_ledger(db, witness_ids=["staged:27035:2:300:999001", "alkafi-5780"], mode="conservative")
    assert wl_st["independent_witness_count"] == 1

    tc_shaf = query_topic_hadiths(db, queries=["شفاعتنا لأهل الكبائر من أمتي"])
    assert tc_shaf["coverage_ledger"]["deduplication"]["raw_matched_reports"] == 1
