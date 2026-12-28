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
