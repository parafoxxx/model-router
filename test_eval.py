"""Offline checks for accounting, latency and the benchmark's use of metadata."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from economics import monthly
import router
import run_eval


class EvaluationTests(unittest.TestCase):
    def test_cost_includes_prism_and_failed_attempts(self):
        def call(model):
            return {"model": model, "tokens_in": 100, "tokens_out": 20}
        row = {"calls": [call(router.CHEAP), call(router.MIDDLE)], "router": {"tokens_in": 200}}
        flat, bill, prism = monthly([row])
        self.assertEqual(prism, 400)
        self.assertEqual(bill, flat[router.CHEAP] + flat[router.MIDDLE] + prism)

    def test_service_time_keeps_retries_and_excludes_local_waits(self):
        clock = [0]
        def advance(seconds):
            clock[0] += seconds
        def post(*args):
            advance(1)
            if clock[0] == 11:
                raise HTTPError("u", 429, "rate limit", {}, None)
            return {"ok": True}
        with patch.object(router, "post", post), patch.object(router, "wait_turn", lambda m: advance(10)), \
                patch("time.perf_counter", lambda: clock[0]), patch("time.sleep", advance):
            _, error, service_s = router.timed_post(router.CHEAP, "/", {})
        self.assertIsNone(error)
        self.assertEqual(service_s, 4)  # two one-second calls plus two seconds of backoff
        self.assertEqual(clock[0], 24)

    def test_actual_job_not_expected_task_is_sent_to_router(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data").mkdir()
            (root / "results").mkdir()
            for f in ("router.py", "judge.py", "run_eval.py", "config.json"):
                (root / f).touch()
            items = [dict(id=str(i), prompt="question", job=tag, task="policy_check",
                          level="hard", lang="english", critical=True, mistagged=bool(tag),
                          check="label", expected="WAIT") for i, tag in enumerate([None, "translation"])]
            (root / "data/heldout_v3.jsonl").write_text("\n".join(map(json.dumps, items)), encoding="utf-8")
            reply = {"text": "WAIT", "error": None, "cost_rs": .002, "latency_s": 1,
                     "model": router.MIDDLE, "tokens_in": 100, "tokens_out": 1}
            with patch.object(run_eval, "HERE", root), patch.object(run_eval, "api_key"), \
                    patch.object(router, "call_model", return_value=reply), patch("builtins.print"), \
                    patch("sys.argv", ["run_eval.py", "--split", "heldout_v3", "--setups", "router_v3"]):
                run_eval.main()
            log = next((root / "results").glob("*.jsonl"))
            rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual({r["job"]: r["route"] for r in rows}, {None: router.MIDDLE, "translation": router.CHEAP})
            self.assertTrue(all(r["quality"] == 1 and r["format_ok"] for r in rows))


if __name__ == "__main__":
    unittest.main()
