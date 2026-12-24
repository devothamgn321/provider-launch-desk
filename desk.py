"""Provider Launch Desk: local-first, protected launch records and eval runs."""

import argparse
import base64
import collections
import contextlib
import hashlib
import json
import logging
import math
import os
import re
import secrets
import sqlite3
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib import request

import launch_gate as gate

PAGE = Path(__file__).with_name("index.html")
API_ROOT = "https://openrouter.ai/api/v1"
LOG = logging.getLogger("provider-desk")
MAX_BODY = 8192
MODEL_PATTERN = re.compile(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.:-]+")
PROVIDER_PATTERN = re.compile(r"[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+){0,3}")
CHECKS = ("scope", "provider_contact", "pricing_quotas", "docs", "migration_rollback")
SUITE_SHA256 = "64bce1e21fb536602609f8afa50d9b0bfb7d30c93d6a65cb01d03ee2b42f9468"


def now():
    return datetime.now(timezone.utc).isoformat()


class InputError(ValueError):
    pass


def text_field(v, name, maxlen=240, required=True):
    if not isinstance(v, str) or len(v) > maxlen or (required and not v.strip()):
        raise InputError(f"Provide a valid {name} (up to {maxlen} characters).")
    return v.strip()


def normalize(p):
    if not isinstance(p, dict):
        raise InputError("Expected a JSON object.")
    mode = p.get("mode")
    if mode not in ("demo", "live"):
        raise InputError("Choose simulation or live inference.")
    model = text_field(p.get("model", ""), "model ID", 100)
    a = text_field(p.get("baseline", ""), "baseline provider", 100)
    b = text_field(p.get("candidate", ""), "candidate provider", 100)
    if mode == "live" and (
        not MODEL_PATTERN.fullmatch(model)
        or model in ("openrouter/auto", "openrouter/free")
        or not PROVIDER_PATTERN.fullmatch(a)
        or not PROVIDER_PATTERN.fullmatch(b)
        or a.lower() == b.lower()
        or p.get("accept_cost") is not True
    ):
        raise InputError(
            "Live mode needs a specific model, distinct provider slugs, and cost acknowledgment."
        )
    version = text_field(p.get("version", ""), "launch version", 24)
    if not re.fullmatch(r"v?[0-9]+(?:\.[0-9]+){1,2}(?:-[A-Za-z0-9.-]+)?", version):
        raise InputError("Use a version like 0.1.0.")
    checklist = {x: text_field(p.get(x, ""), x.replace("_", " "), 1000, False) for x in CHECKS}
    return dict(
        mode=mode, model=model, baseline=a, candidate=b, version=version, checklist=checklist
    )


@contextlib.contextmanager
def connect(path):
    c = sqlite3.connect(path, timeout=5)
    c.row_factory = sqlite3.Row
    try:
        with c:
            yield c
    finally:
        c.close()


def init(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.execute(
            "CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, created TEXT NOT NULL, state TEXT NOT NULL, payload TEXT NOT NULL, result TEXT, error TEXT)"
        )
        c.execute("""CREATE TABLE IF NOT EXISTS reviews (
            run_id TEXT PRIMARY KEY REFERENCES runs(id), recorded TEXT NOT NULL,
            reviewer TEXT NOT NULL, decision TEXT NOT NULL, reason TEXT NOT NULL)""")
        c.execute(
            "UPDATE runs SET state='interrupted', error='Server restarted before this run completed.' WHERE state='running'"
        )


def backup(src, dst):
    src, dst = Path(src).resolve(), Path(dst).resolve()
    if not src.is_file() or src == dst or dst.exists():
        raise InputError("Backup needs an existing source and a new destination file.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        dst.touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        raise InputError("Backup destination already exists.") from None
    with connect(src) as a, connect(dst) as b:
        a.backup(b)
        if b.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Backup did not pass integrity_check.")


class Desk:
    def __init__(self, db, password, key=None, daily_limit=2, eval_runner=None):
        self.db, self.password, self.key = db, password, key
        self.daily_limit = daily_limit
        self.lock = threading.Lock()
        self.metrics = collections.Counter()
        self.request_ms = collections.deque(maxlen=200)
        self.eval_runner = eval_runner or self.evaluate
        init(db)

    def metric(self, key, ms):
        with self.lock:
            self.metrics[key] += 1
            self.request_ms.append(ms)

    def status(self):
        with self.lock:
            return {
                "responses": dict(self.metrics),
                "recent_request_p95_ms": gate.percentile(list(self.request_ms), 0.95),
            }

    def metadata(self, model):
        if not MODEL_PATTERN.fullmatch(model) or model.split("/")[1] in (".", ".."):
            raise InputError("Use a model ID like vendor/model.")
        # Paths are restricted to vendor/model and a fixed official origin.
        r = request.Request(
            API_ROOT + "/models/" + model + "/endpoints", headers={"Accept": "application/json"}
        )
        try:
            with request.build_opener(gate.NoRedirect()).open(r, timeout=10) as response:
                raw = gate.strict_json(response.read(1024 * 1024))
            data = raw["data"]
            if not isinstance(data, dict) or not isinstance(data.get("endpoints"), list):
                raise ValueError("Invalid catalog")
            routes = []
            for x in data.get("endpoints", [])[:50]:
                pricing = x.get("pricing") or {}
                params = x.get("supported_parameters") or []
                if not isinstance(params, list) or not all(isinstance(v, str) for v in params):
                    raise ValueError("Invalid capabilities")
                routes.append(
                    {
                        "provider": x.get("provider_name"),
                        "slug": x.get("tag"),
                        "prompt_usd_per_token": pricing.get("prompt"),
                        "completion_usd_per_token": pricing.get("completion"),
                        "context_tokens": x.get("context_length"),
                        "supported_parameters": params,
                    }
                )
            return {"model": model, "routes": routes, "retrieved_at": now(), "source": r.full_url}
        except (ValueError, TypeError, KeyError, AttributeError, OSError) as e:
            LOG.warning("catalog failure class=%s", type(e).__name__)
            raise RuntimeError(
                "OpenRouter catalog unavailable. Retry discovery before live testing."
            ) from None

    def preflight(self, p):
        catalog = self.metadata(p["model"])
        selected = {}
        for tag in ("baseline", "candidate"):
            matches = [r for r in catalog["routes"] if r["slug"] == p[tag]]
            if len(matches) != 1 or not matches[0]["provider"]:
                raise InputError(f"Select an exact current {tag} endpoint slug from the catalog.")
            route = matches[0]
            if p[tag].endswith(("/flex", "/priority", "/fast")):
                raise InputError("Use standard-tier routes for this comparison.")
            if "structured_outputs" not in route["supported_parameters"]:
                raise InputError(f"The {tag} does not list structured output support.")
            for field in ("prompt_usd_per_token", "completion_usd_per_token"):
                try:
                    price = float(route[field])
                    if isinstance(route[field], bool) or not math.isfinite(price) or price < 0:
                        raise ValueError
                except (ValueError, TypeError, OverflowError):
                    raise InputError(f"Missing or invalid {tag} token pricing.") from None
            selected[tag] = route
        if selected["baseline"]["provider"] == selected["candidate"]["provider"]:
            raise InputError("Choose two distinct providers for the paired test.")
        return {"source": catalog["source"], "retrieved_at": catalog["retrieved_at"], **selected}

    def review(self, run_id, data):
        decision = data.get("decision")
        if decision not in ("HOLD", "CANARY"):
            raise InputError("Choose HOLD or CANARY.")
        reviewer = text_field(data.get("reviewer"), "reviewer alias", 64)
        reason = text_field(data.get("reason"), "review rationale", 1000)
        with connect(self.db) as c:
            c.execute("BEGIN IMMEDIATE")
            run = c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
            if not run:
                return 404, {"error": "Run not found."}
            if (
                run["state"] != "completed"
                or c.execute("SELECT 1 FROM reviews WHERE run_id=?", (run_id,)).fetchone()
            ):
                return 409, {"error": "Only completed, unreviewed runs can be signed off."}
            result = json.loads(run["result"])
            if decision == "CANARY" and not (
                result["mode"] == "live"
                and result["decision"] == "READY FOR HUMAN REVIEW"
                and result.get("checks", {}).get("Route identity")
            ):
                return 409, {"error": "Canary requires complete, passing live evidence."}
            c.execute(
                "INSERT INTO reviews VALUES (?,?,?,?,?)",
                (run_id, now(), reviewer, decision, reason),
            )
        return 201, self.load(run_id)

    def enqueue(self, data):
        p = normalize(data)
        if p["mode"] == "live":
            if not self.key:
                return None, "Live inference is disabled: no OpenRouter key on this server."
            p["catalog"] = self.preflight(p)
        with self.lock, connect(self.db) as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM runs WHERE state='running'").fetchone():
                return None, "A run is already in progress."
            created = now()
            if p["mode"] == "live":
                d = c.execute(
                    "SELECT count(*) FROM runs WHERE json_extract(payload,'$.mode')='live' AND substr(created,1,10)=?",
                    (created[:10],),
                ).fetchone()[0]
                if d >= self.daily_limit:
                    return None, "Daily live-run limit reached. A run attempts at most 24 requests."
            current = secrets.token_hex(8)
            c.execute(
                "INSERT INTO runs (id,created,state,payload) VALUES (?,?,'running',?)",
                (current, created, json.dumps(p)),
            )
        try:
            threading.Thread(target=self.work, args=(current, p), daemon=True).start()
        except RuntimeError:
            with connect(self.db) as c:
                c.execute(
                    "UPDATE runs SET state='failed',error=? WHERE id=?",
                    ("Worker could not start. No inference was attempted.", current),
                )
            LOG.error("worker startup failed run=%s", current)
        return current, None

    def work(self, run_id, p):
        try:
            result = json.dumps(self.eval_runner(p), allow_nan=False)
            status = "completed"
            err = None
        except Exception as e:
            LOG.error("run failed run=%s class=%s", run_id, type(e).__name__)
            result, status, err = (
                None,
                "failed",
                "The run could not complete. Inspect server logs for the run ID.",
            )
        with connect(self.db) as c:
            c.execute(
                "UPDATE runs SET state=?, result=?, error=? WHERE id=?",
                (status, result, err, run_id),
            )
        LOG.info("run=%s mode=%s state=%s", run_id, p["mode"], status)

    def evaluate(self, p):
        cases = gate.load_cases(gate.BASE / "cases.json")
        fingerprint = hashlib.sha256(json.dumps(cases, sort_keys=True).encode()).hexdigest()
        if len(cases) != 12 or fingerprint != SUITE_SHA256:
            raise RuntimeError("Approved suite changed. Review cases before testing.")
        config = {"baseline": p["baseline"], "candidate": p["candidate"]}
        call = (
            gate.demo
            if p["mode"] == "demo"
            else lambda case, tag, _: gate.live(case, p["model"], config[tag], self.key)
        )
        rows = {"baseline": [], "candidate": []}
        blocked = False
        for ix, case in enumerate(cases):
            for tag in ("baseline", "candidate") if ix % 2 == 0 else ("candidate", "baseline"):
                # Billing and authorization apply to the shared account. Never retry either route.
                outcome = gate.Attempt("skipped", 0, None) if blocked else call(case, tag, ix)
                blocked = blocked or outcome.status in ("http_401", "http_402", "http_403")
                rows[tag].extend(gate.evaluate([case], lambda *_: outcome, tag))
        stats = {key: gate.summarize(v) for key, v in rows.items()}
        decision, checks = gate.decide(stats["baseline"], stats["candidate"])
        if p["mode"] == "live":
            checks["Route identity"] = all(
                row["provider"] == p["catalog"][tag]["provider"]
                and row["served_model"] == p["model"]
                for tag, attempts in rows.items()
                for row in attempts
            )
            if not checks["Route identity"]:
                decision = "HOLD"
        missing = [x for x in CHECKS if not p["checklist"][x]]
        readiness = (
            "HOLD"
            if decision == "HOLD"
            else "EVIDENCE INCOMPLETE"
            if missing
            else "READY FOR HUMAN REVIEW"
        )
        return {
            "suite": {
                "id": "ticket-triage-v1",
                "sha256": fingerprint,
                "tickets": {c["id"]: c["text"] for c in cases},
            },
            "mode": p["mode"],
            "decision": readiness,
            "eval_result": decision,
            "checks": checks,
            "missing_launch_evidence": missing,
            "summary": stats,
            "rows": rows,
            "policy": gate.POLICY,
        }

    def load(self, run_id):
        with connect(self.db) as c:
            row = c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
            review = c.execute("SELECT * FROM reviews WHERE run_id=?", (run_id,)).fetchone()
        if row is None:
            return None
        return {
            **dict(row),
            "review": dict(review) if review else None,
            "payload": json.loads(row["payload"]),
            "result": json.loads(row["result"]) if row["result"] else None,
        }

    def list_runs(self):
        with connect(self.db) as c:
            rows = c.execute(
                "SELECT id,created,state,reviews.decision AS review,json_extract(payload,'$.mode') mode,json_extract(payload,'$.model') model,json_extract(payload,'$.version') version,json_extract(result,'$.decision') decision FROM runs LEFT JOIN reviews ON runs.id=reviews.run_id ORDER BY created DESC LIMIT 20"
            ).fetchall()
        return [dict(x) for x in rows]


def handler(desk):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ProviderLaunchDesk"
        sys_version = ""

        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def log_message(self, *args):
            pass

        def out(self, status, body, kind="application/json", headers=()):
            payload = (
                body if isinstance(body, bytes) else json.dumps(body, allow_nan=False).encode()
            )
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
            for k, v in headers:
                self.send_header(k, v)
            self.end_headers()
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                self.wfile.write(payload)
            desk.metric(str(status), (time.monotonic() - self.started) * 1000)

        def auth(self):
            # All routes except minimal health are protected; no user-supplied secrets are logged.
            try:
                typ, token = self.headers.get("Authorization", "").split(" ", 1)
                decoded = base64.b64decode(token, validate=True).decode()
                return typ.lower() == "basic" and secrets.compare_digest(
                    decoded.encode(), ("operator:" + desk.password).encode()
                )
            except (ValueError, UnicodeError):
                return False

        def handle_api(self, method):
            self.started = time.monotonic()
            url = self.path.split("?", 1)[0]
            review_path = re.fullmatch(r"/api/runs/([0-9a-f]{16})/review", url)
            if url == "/healthz" and method == "GET":
                try:
                    with connect(desk.db) as c:
                        c.execute("SELECT id FROM runs LIMIT 1").fetchone()
                        c.execute("SELECT run_id FROM reviews LIMIT 1").fetchone()
                    return self.out(200, {"status": "ok"})
                except sqlite3.Error:
                    return self.out(503, {"status": "unavailable"})
            if not self.auth():
                return self.out(
                    401,
                    {"error": "Operator authentication required."},
                    headers=(("WWW-Authenticate", 'Basic realm="Provider Launch Desk"'),),
                )
            try:
                if method == "GET":
                    if url == "/":
                        return self.out(200, PAGE.read_bytes(), "text/html")
                    if url == "/api/runs":
                        return self.out(
                            200, {"runs": desk.list_runs(), "live_enabled": bool(desk.key)}
                        )
                    if url == "/api/metrics":
                        return self.out(200, desk.status())
                    m = re.fullmatch(r"/api/runs/([0-9a-f]{16})", url)
                    if m:
                        x = desk.load(m.group(1))
                        return self.out(200, x) if x else self.out(404, {"error": "Run not found."})
                elif method == "POST" and (review_path or url in ("/api/runs", "/api/catalog")):
                    if (
                        self.headers.get("X-Launch-Desk") != "1"
                        or self.headers.get_content_type() != "application/json"
                    ):
                        return self.out(
                            403, {"error": "JSON and a same-origin request header are required."}
                        )
                    try:
                        length = int(self.headers.get("Content-Length", "0"))
                    except ValueError:
                        raise InputError("Invalid Content-Length.") from None
                    if not 0 < length <= MAX_BODY:
                        return self.out(
                            413, {"error": "Request must contain at most 8 KB of JSON."}
                        )
                    p = gate.strict_json(self.rfile.read(length))
                    if not isinstance(p, dict):
                        raise InputError("Expected a JSON object.")
                    if review_path:
                        return self.out(*desk.review(review_path.group(1), p))
                    if url.endswith("catalog"):
                        return self.out(
                            200, desk.metadata(text_field(p.get("model", ""), "model ID", 100))
                        )
                    run, failure = desk.enqueue(p)
                    return self.out(202, {"id": run}) if run else self.out(409, {"error": failure})
                return self.out(404, {"error": "Route not found."})
            except InputError as e:
                return self.out(400, {"error": str(e)})
            except (ValueError, RecursionError):
                return self.out(400, {"error": "Invalid JSON request."})
            except RuntimeError as e:
                return self.out(502, {"error": str(e)})
            except Exception:
                LOG.exception("request failed")
                return self.out(500, {"error": "Unexpected server error."})

        def do_GET(self):
            self.handle_api("GET")

        def do_POST(self):
            self.handle_api("POST")

    return Handler


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", default="state/desk.sqlite3")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--backup")
    args = p.parse_args()
    if args.backup:
        backup(args.db, args.backup)
        print("Backup created and integrity checked.")
        return
    password = os.getenv("DESK_PASSWORD", "")
    if len(password) < 12:
        p.error("Set DESK_PASSWORD to a local operator password of at least 12 characters.")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    key = os.getenv("OPENROUTER_API_KEY")
    desk = Desk(args.db, password, key)
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler(desk)) as s:
        print(f"Provider Launch Desk: http://127.0.0.1:{args.port} (operator login)", flush=True)
        s.serve_forever()


if __name__ == "__main__":
    main()
