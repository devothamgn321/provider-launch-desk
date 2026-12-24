"""Optional browser QA. Starts the real server with disposable state and no API key."""

import argparse
import contextlib
import json
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent
ENV = {**os.environ, "DESK_PASSWORD": secrets.token_urlsafe(18)}
ENV.pop("OPENROUTER_API_KEY", None)
CMD = [sys.executable, str(ROOT / "desk.py")]


@contextlib.contextmanager
def server(path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    address = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(CMD + ["--db", str(path), "--port", str(port)], env=ENV)
    try:
        for _ in range(80):
            if proc.poll() is not None:
                raise RuntimeError("Server exited")
            try:
                with urlopen(address + "/healthz", timeout=1) as response:
                    assert json.load(response) == {"status": "ok"}
                    break
            except URLError:
                time.sleep(0.05)
        else:
            raise RuntimeError("No healthy service")
        yield address
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def audit(page, axe):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.get_by_role("heading", level=1).count() == 1
    assert page.evaluate(
        "Array.from(document.querySelectorAll('input,textarea,select')).every(x=>x.labels.length)"
    )
    if axe:
        page.evaluate(axe.read_text())
        issues = page.evaluate("""async () => (await axe.run()).violations.map(v =>
            [v.id, v.nodes.map(n => n.target)])""")
        print("axe violations", issues)
        assert not issues


def exercise(page, address, width, args):
    page.set_viewport_size({"width": width, "height": 850})
    page.goto(address)
    expect(page.locator("#access")).to_contain_text("Live checks disabled")
    page.keyboard.press("Tab")
    expect(page.get_by_role("combobox", name="Mode", exact=True)).to_be_focused()
    page.keyboard.press("ArrowDown")
    expect(page.locator("#run")).to_be_disabled()
    page.keyboard.press("ArrowUp")
    expect(page.locator("#run")).to_be_enabled()
    audit(page, args.axe)
    model = page.get_by_label("Model ID")
    model.fill("invalid")
    page.locator("#catalog").click()
    expect(page.locator("#catalog_result")).to_contain_text("Use a model ID")
    if args.catalog and width > 800:
        model.fill("qwen/qwen3-32b")
        page.locator("#catalog").click()
        metadata = page.locator("#catalog_result")
        expect(metadata).to_contain_text("deepinfra/fp8", timeout=15000)
        expect(metadata).to_contain_text("siliconflow/fp8")
        print("Public metadata", metadata.inner_text())
        audit(page, args.axe)
    model.fill("demo/support-ticket-text")
    expect(page.locator("#catalog_result")).to_contain_text("Model changed")
    version = page.get_by_label("Release version")
    version.fill("invalid")
    page.locator("#run").click()
    expect(page.locator("#action")).to_contain_text("Use a version")
    version.fill("0.2.1")
    page.get_by_text("Attach launch evidence").click()
    for name, value in {
        "scope": "Simulation only. Evaluate urgent ticket triage before a route change.",
        "provider_contact": "Demo owner is the launch operator. No external contact.",
        "pricing_quotas": "Fixture USD values only. Confirm real pricing and quotas before live review.",
        "docs": "Hold announcement until escalation and schema tests pass.",
        "migration_rollback": "Leave incumbent at 100%. Revert any later canary to incumbent on critical miss.",
    }.items():
        page.locator(f'[name="{name}"]').fill(value)
    page.get_by_text("Attach launch evidence").click()
    page.route("**/api/runs", lambda route: (time.sleep(0.6), route.continue_()))
    page.locator("#run").press("Enter")
    expect(page.locator("#run")).to_be_disabled()
    expect(page.locator("#reporthead")).to_be_focused()
    expect(page.locator(".badge")).to_have_text("HOLD")
    page.unroute("**/api/runs")
    t03 = page.locator("summary").filter(has_text="T03")
    t03.focus()
    page.keyboard.press("Enter")
    expect(page.locator(".case[open]")).to_contain_text('"needs_human":false')
    expect(page.locator(".case[open]")).to_contain_text('"needs_human":true')
    expect(page.locator(".case[open]")).to_contain_text("unauthorized purchases")
    expect(t03).to_contain_text("Incorrect human handoff")
    page.get_by_text("Other matching cases (9)").click()
    expect(
        page.get_by_role("table", name="Response times for matching cases").locator("tbody tr")
    ).to_have_count(9)
    assert page.locator("#report option").count() == 1
    audit(page, args.axe)
    page.get_by_label("Reviewer alias").fill("scripted-demo")
    page.get_by_label("Rationale").fill(
        "T03 missed human escalation. Fix T09 schema and investigate T12 latency before rerunning."
    )
    page.get_by_role("button", name="Save review").click()
    expect(page.locator("#report")).to_contain_text("Operator review · HOLD")
    page.get_by_role("button", name="Refresh counters").click()
    expect(page.locator("#metrics")).to_contain_text("400")
    downloads = []
    for name in ("Download release note", "Download run evidence"):
        with page.expect_download() as event:
            page.get_by_role("button", name=name).click()
        downloads.append(event.value.path().read_text())
    note, raw = downloads
    record = json.loads(raw)
    assert record["review"]["decision"] == record["result"]["decision"] == "HOLD"
    assert record["result"]["summary"]["candidate"]["exact_rate"] == 10 / 12
    assert all(x in note for x in (record["id"], "SIMULATION", "scripted-demo", "T03"))
    assert ENV["DESK_PASSWORD"] not in note + raw
    page.reload()
    page.locator("#history button").first.click()
    expect(page.locator("#report")).to_contain_text(record["id"])
    expect(page.locator("#report")).to_contain_text("Operator review · HOLD")
    t03.click()
    audit(page, args.axe)
    if args.out:
        page.screenshot(path=args.out / f"review-{width}.png", full_page=True)
        if width > 800:
            (args.out / "release.md").write_text(note)
            (args.out / "evidence.json").write_text(raw + "\n")
    print(width, "review and both downloads verified", record["id"])
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", type=Path)
    parser.add_argument("--axe", type=Path, help="Trusted local axe.min.js")
    parser.add_argument("--out", type=Path, help="New folder for screenshots and synthetic exports")
    parser.add_argument("--catalog", action="store_true", help="Also check real public metadata")
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        db, copy = (Path(tmp) / name for name in ("test.db", "restored.db"))
        browser = pw.chromium.launch(executable_path=args.browser)
        print(browser.version)
        page = browser.new_page(
            http_credentials={"username": "operator", "password": ENV["DESK_PASSWORD"]}
        )
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        with server(db) as address:
            for width in (1366, 390, 320):
                record = exercise(page, address, width, args)
            subprocess.run(CMD + ["--db", str(db), "--backup", str(copy)], check=True, env=ENV)
        with server(copy) as address:
            page.goto(address)
            page.locator("#history button").first.click()
            expect(page.locator("#report")).to_contain_text(record["id"])
            expect(page.locator("#report")).to_contain_text("Operator review · HOLD")
            with contextlib.closing(sqlite3.connect(copy)) as c:
                c.execute("ALTER TABLE runs RENAME TO unavailable")
            try:
                urlopen(address + "/healthz")
                raise AssertionError("Expected failing health check")
            except HTTPError as e:
                assert e.code == 503
        browser.close()
        assert not errors, errors
        print("Restored review, 503 drill and browser checks passed")


if __name__ == "__main__":
    main()
