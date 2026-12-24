import base64
import json
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import desk


class SmokeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "desk.db"
        self.app = desk.Desk(self.db, "test-secret-only-123")
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), desk.handler(self.app))
        self.worker = threading.Thread(
            target=self.http.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
        )
        self.worker.start()
        self.base = "http://127.0.0.1:" + str(self.http.server_port)
        self.demo = {
            "mode": "demo",
            "model": "synthetic/text",
            "baseline": "incumbent",
            "candidate": "new-provider",
            "version": "0.1.0",
        }

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.worker.join(2)
        self.temp.cleanup()

    def call(self, url, data=None, auth=True, origin_header=True):
        h = (
            {
                "Authorization": "Basic "
                + base64.b64encode(b"operator:test-secret-only-123").decode()
            }
            if auth
            else {}
        )
        if data is not None:
            h["Content-Type"] = "application/json"
            if origin_header:
                h["X-Launch-Desk"] = "1"
        req = Request(
            self.base + url, data=json.dumps(data).encode() if data is not None else None, headers=h
        )
        try:
            with urlopen(req, timeout=3) as r:
                return r.status, r.read().decode()
        except HTTPError as r:
            with r:
                return r.code, r.read().decode()

    def complete(self):
        code, s = self.call("/api/runs", self.demo)
        self.assertEqual(code, 202)
        rid = json.loads(s)["id"]
        for _ in range(80):
            code, s = self.call("/api/runs/" + rid)
            obj = json.loads(s)
            if obj["state"] != "running":
                self.assertEqual(obj["state"], "completed")
                return obj
            time.sleep(0.025)
        self.fail("Simulation did not finish")

    def test_auth_and_health(self):
        self.assertEqual(self.call("/healthz", auth=False)[0], 200)
        for path in ("/", "/api/runs", "/api/metrics"):
            self.assertEqual(self.call(path, auth=False)[0], 401)
        self.assertEqual(self.call("/api/runs", self.demo, auth=False)[0], 401)

    def test_readable_ui_and_404(self):
        code, html = self.call("/")
        self.assertEqual(code, 200)
        self.assertIn("<h1>Provider Launch Desk</h1>", html)
        self.assertEqual(self.call("/arbitrary")[0], 404)

    def test_request_guard_and_validation(self):
        self.assertEqual(self.call("/api/runs", self.demo, origin_header=False)[0], 403)
        self.assertEqual(self.call("/api/runs", dict(self.demo, version="bad"))[0], 400)
        self.assertEqual(self.call("/api/runs", dict(self.demo, scope="a" * 9000))[0], 413)

    def test_live_disabled_without_server_credential(self):
        p = dict(self.demo, mode="live", accept_cost=True)
        code, data = self.call("/api/runs", p)
        self.assertEqual(code, 409)
        self.assertIn("no OpenRouter key", data)

    def test_simulation_persisted_with_decision(self):
        a = self.complete()
        self.assertEqual(a["result"]["decision"], "HOLD")
        self.assertEqual(a["result"]["summary"]["candidate"]["critical_failures"], 1)
        self.assertEqual(self.app.list_runs()[0]["id"], a["id"])

    def test_backup_and_restore_as_separate_database(self):
        a = self.complete()
        target = Path(self.temp.name) / "restored.db"
        desk.backup(self.db, target)
        restored = desk.Desk(target, "different-password-test")
        self.assertEqual(restored.load(a["id"]), a)

    def test_one_concurrent_run_and_daily_limit(self):
        wait = threading.Event()
        app = desk.Desk(
            Path(self.temp.name) / "mock-live.db",
            "separate-test-secret",
            key="fake",
            daily_limit=1,
            eval_runner=lambda p: (wait.wait(2), {"decision": "HOLD"})[1],
        )
        app.metadata = lambda model: self.catalog()
        test = dict(self.demo, mode="live", accept_cost=True)
        rid, err = app.enqueue(test)
        self.assertIsNotNone(rid)
        self.assertIn("already", app.enqueue(test)[1])
        wait.set()
        for _ in range(80):
            if app.load(rid)["state"] == "completed":
                break
            time.sleep(0.025)
        else:
            self.fail("Mock run did not complete")
        self.assertIn("Daily", app.enqueue(test)[1])

    def catalog(self):
        return {
            "source": "test",
            "retrieved_at": desk.now(),
            "routes": [
                {
                    "provider": name.title(),
                    "slug": name,
                    "prompt_usd_per_token": "0",
                    "completion_usd_per_token": "0.000001",
                    "supported_parameters": ["structured_outputs"],
                }
                for name in ("incumbent", "new-provider")
            ],
        }

    def test_review_is_protected_once_only_and_restorable(self):
        run = self.complete()
        url = f"/api/runs/{run['id']}/review"
        review = dict(decision="HOLD", reviewer="demo-owner", reason="T03 needs escalation")
        self.assertEqual(self.call(url, review, auth=False)[0], 401)
        self.assertEqual(self.call(url, review, origin_header=False)[0], 403)
        self.assertEqual(self.call(url, dict(review, reason=" "))[0], 400)
        self.assertEqual(self.call(url, dict(review, decision="CANARY"))[0], 409)
        code, data = self.call(url, review)
        self.assertEqual(code, 201)
        self.assertEqual(json.loads(data)["review"]["reason"], review["reason"])
        self.assertEqual(self.call(url, review)[0], 409)
        self.assertEqual(self.app.list_runs()[0]["review"], "HOLD")
        target = self.db.with_name("copy.db")
        desk.backup(self.db, target)
        self.assertEqual(desk.Desk(target, "temporary-test").load(run["id"]), json.loads(data))
        with self.assertRaises(desk.InputError):
            desk.backup(self.db, target)

    def test_live_preflight_fails_before_spend(self):
        self.app.key = "mock"
        data = dict(self.demo, mode="live", accept_cost=True)
        with patch.object(desk.gate, "live") as call:
            for changes in (
                {"provider": "Incumbent"},
                {"slug": "wrong"},
                {"completion_usd_per_token": None},
                {"prompt_usd_per_token": "NaN"},
                {"supported_parameters": []},
            ):
                catalog = self.catalog()
                catalog["routes"][1].update(changes)
                with patch.object(self.app, "metadata", return_value=catalog):
                    self.assertEqual(self.call("/api/runs", data)[0], 400)
            with patch.object(self.app, "metadata", side_effect=RuntimeError("Unavailable")):
                self.assertEqual(self.call("/api/runs", data)[0], 502)
            call.assert_not_called()
            self.assertFalse(self.app.list_runs())

    def live_payload(self):
        p = desk.normalize(
            dict(
                self.demo,
                mode="live",
                accept_cost=True,
                **{field: "Test evidence" for field in desk.CHECKS},
            )
        )
        with patch.object(self.app, "metadata", return_value=self.catalog()):
            p["catalog"] = self.app.preflight(p)
        return p

    def test_edited_suite_blocks_all_inference(self):
        cases = desk.gate.load_cases(desk.gate.BASE / "cases.json")
        cases[0]["text"] = "unapproved data"
        with (
            patch.object(desk.gate, "load_cases", return_value=cases),
            patch.object(desk.gate, "live") as call,
        ):
            with self.assertRaises(RuntimeError):
                self.app.evaluate(self.live_payload())
            call.assert_not_called()

    def test_billing_stop_is_global_and_skips_are_not_attempts(self):
        with patch.object(
            desk.gate, "live", return_value=desk.gate.Attempt("http_402", 25, None)
        ) as call:
            result = self.app.evaluate(self.live_payload())
        call.assert_called_once()
        self.assertEqual(result["decision"], "HOLD")
        self.assertEqual(result["summary"]["baseline"]["attempts"], 1)
        self.assertEqual(result["summary"]["candidate"]["attempts"], 0)
        self.assertFalse(result["checks"]["Coverage"])
        self.assertEqual(result["summary"]["candidate"]["distinct_cases"], 0)

    @staticmethod
    def clean(case, model, provider, key):
        return desk.gate.Attempt("response", 10, 0.0001, case["expected"], provider.title(), model)

    def test_wrong_route_and_missing_launch_evidence_block_canary(self):
        p = self.live_payload()
        with patch.object(desk.gate, "live", side_effect=self.clean):
            p["checklist"]["docs"] = ""
            self.assertEqual(self.app.evaluate(p)["decision"], "EVIDENCE INCOMPLETE")
            p["checklist"]["docs"] = "approved"
            p["catalog"]["candidate"]["provider"] = "Unexpected"
            result = self.app.evaluate(p)
            self.assertFalse(result["checks"]["Route identity"])
            self.assertEqual(result["decision"], "HOLD")

    def test_mocked_live_success_needs_explicit_review(self):
        self.app.key = "mock"
        self.demo.update(
            mode="live", accept_cost=True, **{field: "Evidence" for field in desk.CHECKS}
        )
        with (
            patch.object(self.app, "metadata", return_value=self.catalog()),
            patch.object(desk.gate, "live", side_effect=self.clean) as call,
        ):
            run = self.complete()
            self.assertEqual(call.call_count, 24)
        self.assertEqual(run["result"]["decision"], "READY FOR HUMAN REVIEW")
        self.assertIsNone(run["review"])
        code, data = self.call(
            f"/api/runs/{run['id']}/review",
            dict(decision="CANARY", reviewer="operator", reason="Mock checks pass"),
        )
        self.assertEqual(code, 201)
        self.assertEqual(json.loads(data)["review"]["decision"], "CANARY")

    def test_restart_interrupts_inflight_without_retry(self):
        with desk.connect(self.db) as c:
            c.execute(
                "INSERT INTO runs VALUES (?,?,'running',?,NULL,NULL)",
                ("a" * 16, desk.now(), json.dumps(self.demo)),
            )
        desk.init(self.db)
        self.assertEqual(self.app.load("a" * 16)["state"], "interrupted")

    def test_unserializable_result_does_not_block_new_work(self):
        with desk.connect(self.db) as c:
            c.execute(
                "INSERT INTO runs VALUES (?,?,'running',?,NULL,NULL)",
                ("a" * 16, desk.now(), json.dumps(self.demo)),
            )
        self.app.eval_runner = lambda p: {"bad": float("nan")}
        with self.assertLogs("provider-desk", level="ERROR"):
            self.app.work("a" * 16, self.demo)
        self.assertEqual(self.app.load("a" * 16)["state"], "failed")

    def test_duplicate_mode_is_rejected_before_admission(self):
        data = b'{"mode":"demo","mode":"live"}'
        headers = {
            "Authorization": "Basic " + base64.b64encode(b"operator:test-secret-only-123").decode(),
            "Content-Type": "application/json",
            "X-Launch-Desk": "1",
        }
        with patch.object(self.app, "enqueue") as enqueue:
            with self.assertRaises(HTTPError) as failure:
                urlopen(Request(self.base + "/api/runs", data=data, headers=headers), timeout=3)
            self.assertEqual(failure.exception.code, 400)
            failure.exception.close()
            enqueue.assert_not_called()

    def test_health_covers_review_storage(self):
        with desk.connect(self.db) as c:
            c.execute("ALTER TABLE reviews RENAME TO unavailable")
        self.assertEqual(self.call("/healthz", auth=False)[0], 503)

    def test_worker_start_failure_releases_active_slot(self):
        with (
            patch.object(threading.Thread, "start", side_effect=RuntimeError),
            self.assertLogs("provider-desk", level="ERROR"),
        ):
            rid, _ = self.app.enqueue(self.demo)
        self.assertEqual(self.app.load(rid)["state"], "failed")
        self.complete()

    def test_recorded_demo_matches_evaluator(self):
        record = json.loads(
            (Path(__file__).parent / "examples" / "simulated-review.json").read_text()
        )
        self.assertEqual(record["payload"]["mode"], "demo")
        self.assertEqual(self.app.evaluate(record["payload"]), record["result"])
        self.assertEqual(record["review"]["decision"], "HOLD")

    def test_no_catalog_path_traversal(self):
        self.assertEqual(self.call("/api/catalog", {"model": "../../other-host"})[0], 400)


if __name__ == "__main__":
    unittest.main()
