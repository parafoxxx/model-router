"""Offline scoring regressions. Run with python -m unittest test_judge."""
import unittest
from unittest.mock import patch

import judge


def grade(check, expected, text, error=None):
    return judge.grade({"check": check, "expected": expected, "prompt": "test"},
                       {"text": text, "error": error})


class ScoringTests(unittest.TestCase):
    def check_answer(self, check, expected, text, quality, valid):
        result = grade(check, expected, text)
        self.assertEqual((result["quality"], result["format_ok"]), (quality, valid), text)
        self.assertEqual(result["judge_cost_rs"], 0)

    def test_n37_conflicting_refund_amounts(self):
        for text in ["**4,830 रुपये**\nसही गणना: 4,800 − 480 = **4,320 रुपये**",
                     "₹4320 or ₹4830", "₹4320\n₹4320", "4,800 - 480 = 4,320"]:
            self.check_answer("number", 4320, text, 0, False)

    def test_one_amount(self):
        for text in ["₹12,10,000", "1,210,000.00", "1210000 रुपये", "INR 1210000"]:
            self.check_answer("number", 1210000, text, 1, True)
        self.check_answer("number", 81.42, "**Rs. 81.42**", 1, False)
        self.check_answer("number", 3540, "Charge is Rs 3,540.00.", 1, False)
        self.check_answer("number", 81.42, "-81.42", 0, True)
        for text in ["81,42", "81.424", "−81.42", "not 81.42", "₹81.42%", ""]:
            self.check_answer("number", 81.42, text, 0, False)

    def test_labels(self):
        self.check_answer("label", "UPI_FAILED", "UPI_FAILED", 1, True)
        self.check_answer("label", "KYC", "**KYC**", 1, False)
        self.check_answer("label", "KYC", "OTHER", 0, True)
        self.check_answer("label", "KYC", "KYC or OTHER", 0, False)

    def test_json_fields_and_format(self):
        ref = {"cheque_no": "004512", "amount": 22000}
        valid = '{"cheque_no":"004512","amount":22000}'
        self.check_answer("json", ref, valid, 1, True)
        self.check_answer("json", ref, "```json\n" + valid + "\n```", 1, False)
        self.check_answer("json", ref, '{"cheque_no":"4512","amount":22000}', .5, True)
        self.check_answer("json", ref, '{"cheque_no":4512,"amount":22000}', .5, False)
        self.check_answer("json", ref, '{"cheque_no":"004512","amount":"₹22,000"}', 1, False)
        self.check_answer("json", ref, '{"cheque_no":"004512","amount":22000,"x":0}', 1, False)
        self.check_answer("json", ref, '{"amount":22000,"amount":400}', 0, False)
        self.check_answer("json", ref, valid + valid, 0, False)
        self.check_answer("json", {"amount": 1}, '{"amount":true}', 0, False)

    def test_refusal_and_unusable_outputs(self):
        for error in (None, "timeout", "cut_off", "empty_answer", "refusal"):
            g = grade("refuse", "REFUSE", "text", error)
            self.assertEqual(g["quality"], float(error == "refusal"))
            self.assertIsNone(g["format_ok"])
        self.assertEqual(grade("number", 590, "590", "cut_off")["quality"], 0)
        self.assertEqual(grade("judge", "translation", "I cannot help", "refusal")["quality"], 0)

    @patch("judge.call_model")
    def test_n17_first_person_translation(self, model):
        model.return_value = {"text": '{"score":5,"why":"Accurate."}', "cost_rs": .01, "error": None}
        text = "I won't pay the next installment until my money is returned."
        g = grade("judge", "Will not pay until refunded", text)
        self.assertIn(text, model.call_args.args[1])
        self.assertEqual(g["quality"], 1)
        self.assertEqual(g["judge_cost_rs"], .01)
        self.assertIsNone(g["format_ok"])

    @patch("judge.call_model")
    def test_bad_judge_reply_is_unscored_and_billed(self, model):
        for text in ['{"score":6}', '{"score":true}', '{"score":3.5}', "broken JSON"]:
            model.return_value = {"text": text, "cost_rs": .01, "error": None}
            g = grade("judge", "reference", "answer")
            self.assertIsNone(g["quality"])
            self.assertEqual(g["judge_cost_rs"], .01)


if __name__ == "__main__":
    unittest.main()
