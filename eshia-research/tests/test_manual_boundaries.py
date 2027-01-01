"""Regression cases for the three checked witnesses of the prayer report."""
from types import SimpleNamespace
from unittest import TestCase

from eshia_research.discourse_layers import segment_hadith_discourse
from eshia_research.effective_reports import get_effective_hadith_text
from eshia_research.manual_boundaries import _JAMI_2941, _SPLITS, reviewed_layers, reviewed_split
from eshia_research.normalise import strip_diacritics
from eshia_research.scholarly_reasoning import compare_parallel_matns


class TestTextBoundaries(TestCase):
    def test_jami_preserves_three_layers(self):
        raw = "".join(_JAMI_2941)
        result = segment_hadith_discourse("10565", raw)
        self.assertTrue(result["reviewed_boundaries"])
        body, note, heading = result["leaf_spans"]
        self.assertEqual("".join(x["raw_slice"] for x in result["leaf_spans"]), raw)
        self.assertTrue(body["raw_slice"].strip().endswith("أتمت صلاتها"))
        self.assertEqual(note["layer_type"], "kalam_al_musannif")
        self.assertIn("لا تنقض اليقين بالشك", note["raw_slice"])
        self.assertEqual(heading["layer_type"], "editorial_apparatus")
        self.assertTrue(heading["raw_slice"].startswith("(18) باب"))
        self.assertNotIn("لا تنقض", result["transmitted_matn_raw"])

    def test_no_transfer_to_another_edition(self):
        raw = "".join(_JAMI_2941)
        self.assertIsNone(reviewed_layers("11005", raw))
        self.assertIsNone(reviewed_layers("10565", raw + " زيادة"))

    def test_question_preserved_in_both_bodies(self):
        texts = []
        for uid, chain, body in _SPLITS:
            row = SimpleNamespace(public_id=uid, isnad_raw=chain, matn_raw=body)
            left, right, approved = get_effective_hadith_text(row)
            self.assertFalse(approved)
            self.assertEqual(left + " " + right, chain + " " + body)
            self.assertTrue(strip_diacritics(right).startswith("في المرأة"))
            self.assertIn("قد حاضت قال", strip_diacritics(right))
            texts.append((uid, right))
        self.assertEqual({uid for uid, _ in texts}, {"alkafi-4204", "tahdhib-1217"})
        comparison = compare_parallel_matns(texts)
        for diff in comparison["pairwise_differences"]:
            for span in diff["diff_spans"]:
                self.assertNotIn("حاضت", span["a_span"] + span["b_span"])

    def test_existing_decisions_and_changed_readings_win(self):
        for uid, chain, body in _SPLITS:
            self.assertEqual(reviewed_split(uid, chain, body + "!"), (chain, body + "!"))
            self.assertEqual(reviewed_split("other", chain, body), (chain, body))
            row = SimpleNamespace(public_id=uid, isnad_raw=chain, matn_raw=body)
            review = SimpleNamespace(review_status="approved", approved_isnad_raw=chain, approved_matn_raw=body)
            self.assertEqual(get_effective_hadith_text(row, review), (chain, body, True))
