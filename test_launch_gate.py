import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

import launch_gate as g


class GateTests(unittest.TestCase):
    def setUp(self):
        self.cases = g.load_cases(g.BASE / "cases.json")
        self.base = g.summarize(g.evaluate(self.cases, g.demo, "baseline"))
        self.candidate = g.summarize(g.evaluate(self.cases, g.demo, "candidate"))

    def test_hold_and_expected_failure_types(self):
        verdict, gates = g.decide(self.base, self.candidate)
        self.assertEqual(verdict, "HOLD")
        self.assertEqual(self.candidate["exact_rate"], 10 / 12)
        self.assertEqual(self.candidate["p95_ms"], 3100)
        self.assertFalse(gates["Critical cases"])
        self.assertFalse(gates["Exact quality"])
        self.assertFalse(gates["p95 latency"])

    def test_clean_candidate_passes_for_manual_review(self):
        self.assertEqual(g.decide(self.base, self.base)[0], "PASS FOR MANUAL REVIEW")

    def test_missing_cost_fails_closed(self):
        self.assertEqual(g.decide(self.base, dict(self.base, mean_cost_usd=None))[0], "HOLD")
        self.assertEqual(g.decide(dict(self.base, mean_cost_usd=None), self.base)[0], "HOLD")

    def test_insufficient_distinct_cases_fails_closed(self):
        self.assertEqual(g.decide(self.base, dict(self.base, distinct_cases=3))[0], "HOLD")

    def test_schema_requires_boolean_exact_fields(self):
        v = self.cases[0]["expected"]
        self.assertTrue(g.valid(v))
        self.assertFalse(g.valid(dict(v, needs_human=0)))
        self.assertFalse(g.valid(dict(v, extra=True)))
        self.assertFalse(g.valid({"category": "billing"}))

    def test_failed_requests_are_in_quality_denominator(self):
        rows = g.evaluate(
            self.cases[:2],
            lambda a, b, c: g.Attempt("http_429", 18, None) if c else g.demo(a, b, c),
            "baseline",
        )
        s = g.summarize(rows)
        self.assertEqual(s["response_rate"], 0.5)
        self.assertEqual(s["exact_rate"], 0.5)
        self.assertIsNone(s["mean_cost_usd"])

    def test_api_adapter_pins_request_without_fallback(self):
        c = self.cases[0]
        f = {
            "provider": "Demo Provider",
            "model": "test/model",
            "choices": [
                {"finish_reason": "stop", "message": {"content": json.dumps(c["expected"])}}
            ],
            "usage": {"cost": 0.0002},
        }
        opener = Mock()
        opener.open.return_value = BytesIO(json.dumps(f).encode())
        with patch.object(g.request, "build_opener", return_value=opener):
            a = g.live(c, "test/model", "test-provider", "not-a-real-key")
        req = opener.open.call_args.args[0]
        data = json.loads(req.data)
        self.assertEqual(req.full_url, g.URL)
        self.assertEqual(data["service_tier"], "default")
        self.assertEqual(
            data["provider"],
            {"only": ["test-provider"], "allow_fallbacks": False, "require_parameters": True},
        )
        self.assertEqual(a.value, c["expected"])
        self.assertEqual(a.cost_usd, 0.0002)

    def test_duplicate_keys_and_nonstandard_numbers_are_invalid(self):
        for invalid in (
            '{"priority":"urgent","priority":"normal"}',
            '{"cost":NaN}',
            '{"cost":1e999}',
        ):
            with self.assertRaises(ValueError):
                g.strict_json(invalid)

    def test_mocked_http_429_is_not_retried(self):
        opener = Mock()
        opener.open.side_effect = HTTPError(g.URL, 429, "rate", None, None)
        with patch.object(g.request, "build_opener", return_value=opener):
            a = g.live(self.cases[0], "test/model", "test", "fake")
        self.assertEqual(a.status, "http_429")
        self.assertEqual(opener.open.call_count, 1)

    def test_demo_entrypoint_produces_both_reports(self):
        with tempfile.TemporaryDirectory() as p:
            self.assertEqual(g.main(["demo", "--out", p, "--fail-on-hold"]), 2)
            result = json.loads((Path(p) / "report.json").read_text())
            self.assertEqual(result["mode"], "demo")
            self.assertEqual(result["decision"], "HOLD")
            self.assertIn("NOT LIVE PROVIDER DATA", (Path(p) / "report.html").read_text())

    def test_cli_cannot_bypass_daily_ledger(self):
        with (
            patch.dict(os.environ, {"OPENROUTER_API_KEY": "fake"}),
            patch.object(g, "live") as live,
        ):
            with patch("sys.stderr"), self.assertRaises(SystemExit):
                g.main(["live"])
            live.assert_not_called()


if __name__ == "__main__":
    unittest.main()
