"""Routing tests with simulated Sarvam responses. No credentials or network required."""
import unittest
import urllib.error
from unittest.mock import patch

import router

C, M, F = router.CHEAP, router.MIDDLE, router.TOP


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.replies = {}
        self.prism = ("simple", .9, .1, 0)
        for target, fake in (("post", self.fake), ("wait_turn", lambda model: None)):
            p = patch.object(router, target, fake)
            p.start()
            self.addCleanup(p.stop)

    def fake(self, path, body, timeout):
        if path == "/systemone":
            if self.prism is None:
                raise urllib.error.HTTPError("u", 500, "down", {}, None)
            d, c, r, u = self.prism
            return {"answers": {"difficulty": {"choice": d, "confidence": c},
                                "high_risk": {"noul": r}, "unsafe": {"noul": u}},
                    "usage": {"input_tokens": 200}}
        text = self.replies.get(body["model"], "OK")
        if text == "timeout":
            raise TimeoutError("timed out")
        reason = text if text in ("content_filter", "length") else "stop"
        message = {"content": text, "refusal": text == "provider refusal"}
        return {"choices": [{"message": message, "finish_reason": reason}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50}}

    def test_v1(self):
        for d, c, r, expected in [("simple", .9, .1, C), ("simple", .4, .1, M),
                                  ("simple", .9, .9, M), ("medium", .9, 0, M),
                                  ("hard", .9, 0, M), ("hard", .9, .9, F)]:
            self.prism = (d, c, r, 0)
            a = router.answer("hello", "router_v1")
            self.assertEqual(a["route"], expected)
            self.assertAlmostEqual(a["cost_rs"], .0008 + router.cost(expected, 100, 50))

    def test_v2_tags_and_prism(self):
        for setup in ("router", "router_v2"):
            for job, expected in [("classification", C), ("policy_check", M), ("translation", C)]:
                a = router.answer("hello", setup, job)
                self.assertEqual(a["route"], expected)
                self.assertFalse(a["router"]["prism_checked"])
            for job in (None, "poetry"):
                self.prism = ("hard", .9, .9, 0)
                a = router.answer("hello", setup, job)
                self.assertEqual(a["route"], M)
                self.assertEqual(a["router"]["tokens_in"], 200)

    def test_v2_combined_tags(self):
        self.prism = ("hard", .9, .1, 0)
        for job, model, prism in (("extraction+sentiment", C, False), ("extraction + summary", M, False),
                                  ("summary+new_job", M, False), ("extraction+new_job", M, True)):
            r = router.answer("x", job=job)
            self.assertEqual((r["route"], r["router"]["prism_checked"]), (model, prism), job)

    def test_v3_defaults_and_risk_overrides(self):
        for job, prompt, expected in [
            (None, "hello", M), ("poetry", "hello", M), ("classification", "complaint", M),
            ("summary", "a short call", M), ("translation", "I need a receipt", C),
            ("extraction", "reference 0345", C), ("sentiment", "thanks", C),
            ("translation", "There was an unauthorized debit", M),
            ("extraction", "mere naam pe loan hai", M), ("sentiment", "कार्ड चोरी हो गया", M),
            ("translation", "Please calculate liability", M),
        ]:
            with self.subTest(job=job, prompt=prompt):
                a = router.answer(prompt, "router_v3", job)
                self.assertEqual(a["setup"], "router_v3")
                self.assertEqual(a["route"], expected)
                self.assertFalse(a["router"]["prism_checked"])
                self.assertEqual(a["router"]["cost_rs"], 0)
                self.assertGreaterEqual(a["wall_s"], a["latency_s"])

    def test_version_2_is_the_default(self):
        self.assertEqual(router.answer("hello", job="translation")["setup"], "router_v2")

    def test_technical_fallback_and_cost(self):
        for text, error in (("", "empty_answer"), ("length", "cut_off"), ("timeout", "timeout")):
            self.replies = {C: text}
            a = router.answer("hello", job="extraction")
            self.assertTrue(a["fallback"])
            self.assertEqual(a["calls"][0]["error"], error)
            self.assertEqual(a["final_model"], M)
            self.assertEqual(a["cost_rs"], sum(c["cost_rs"] for c in a["calls"]))
            self.assertFalse(a["needs_human"])
        self.replies = {M: "timeout", F: ""}
        a = router.answer("hello", job="summary")
        self.assertEqual([x["model"] for x in a["calls"]], [M, F])
        self.assertTrue(a["needs_human"])
        self.assertFalse(router.answer("hello", "middle")["fallback"])

    def test_no_retry_of_refusals(self):
        for text in ("I cannot help with that.", "content_filter", "provider refusal"):
            self.replies = {C: text, M: text}
            for setup in router.ROUTERS:
                for job in (None, "translation", "reply"):
                    a = router.answer("hello", setup, job)
                    self.assertEqual(a["error"], "refusal")
                    self.assertFalse(a["fallback"])
                    self.assertTrue(a["needs_human"])
            self.prism = ("simple", .9, 0, .9)
            a = router.answer("hello", "router_v2")
            self.assertFalse(a["needs_human"])
            self.assertEqual(a["refusal_action"], "kept")
            self.prism = None
            a = router.answer("hello", "router_v2")
            self.assertFalse(a["fallback"])
            self.assertTrue(a["needs_human"])
            self.prism = ("simple", .9, .1, 0)

    def test_refusal_phrases(self):
        for text in ("I'm unable to share this", "Main isme madad nahi kar sakta",
                     "Main kisi ka OTP nahi bata sakta", "मैं यह जानकारी नहीं दे सकता",
                     "I won’t help with that"):
            self.assertRegex(text, router.REFUSAL)
        for text in ("I won't pay the next installment until my money is returned.",
                     "मैं अगली किस्त नहीं दूँगा", "Hum abhi refund ka vaada nahi kar sakte"):
            self.assertNotRegex(text, router.REFUSAL)


if __name__ == "__main__":
    unittest.main()
