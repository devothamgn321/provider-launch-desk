"""Optional Playwright check for the static gh-pages build. No key or paid calls."""

import argparse
import json
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent
SITE = "https://devothamgn321.github.io/provider-launch-desk/"


def review(browser, url, width, axe):
    page = browser.new_page(viewport={"width": width, "height": 840}, locale="en-US")
    page.set_default_timeout(12000)
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: requests.append(request.url))
    page.goto(url)
    brief = page.locator("#brief")

    def scan():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if axe:
            if not page.evaluate("!!window.axe"):
                page.add_script_tag(path=axe)
            issues = page.evaluate("async () => (await axe.run()).violations.map(v => v.id)")
            assert not issues, issues

    def activate(locator):
        if width > 800:
            locator.press("Enter")
        else:
            locator.click()

    def button(text):
        return brief.get_by_role("button", name=text)

    def export(text):
        with page.expect_download() as event:
            activate(button(text))
        return event.value.path().read_text(encoding="utf-8")

    scan()
    expect(brief.get_by_role("row", name="Responses 12/12 12/12")).to_be_visible()
    expect(brief.get_by_role("row", name="Exact answers 12/12 10/12")).to_be_visible()
    activate(brief.locator("summary"))
    expect(brief.locator("code").last).to_contain_text('"needs_human":false')
    expect(brief.locator("code").first).to_contain_text('"needs_human":true')
    scan()
    activate(button("T09"))
    expect(brief).to_contain_text("Extra field")
    activate(button("T12"))
    expect(brief.locator(".answers")).to_contain_text("3,100 ms")
    expect(brief).to_contain_text("2,500 ms")
    activate(button("Record HOLD"))
    scan()
    alias = brief.get_by_label("Reviewer alias")
    expect(alias).to_be_focused()
    alias.fill("  ")
    page.keyboard.press("Tab")
    page.keyboard.type("Fix T03 and rerun.")
    page.keyboard.press("Tab")
    expect(button("Save HOLD")).to_be_focused()
    activate(button("Save HOLD"))
    expect(brief.get_by_role("alert")).to_contain_text("valid reviewer alias")
    alias.fill("fixture-reviewer")
    activate(button("Save HOLD"))
    scan()
    note = export("Download release note")
    record = json.loads(export("Export JSON"))
    assert record["review"]["decision"] == "HOLD"
    assert all(s in note for s in [record["id"], "Fix T03", "HOLD", "SIMULATION"])
    expected = json.loads((ROOT / "examples/simulated-review.json").read_text())
    assert record["result"] == expected["result"], "Browser results differ from Python"
    page.reload()
    activate(button("View saved review"))
    expect(brief).to_contain_text(record["id"])
    activate(page.locator("#switch-view"))
    activate(page.locator("#catalog"))
    expect(page.locator("#catalog_result")).to_contain_text("qwen/qwen3-32b")
    expect(page.locator("#report")).to_contain_text("fixture-reviewer")
    activate(page.locator("#switch-view"))
    activate(button("Start a new review"))
    expect(button("Record HOLD")).to_be_visible()
    allowed = {url, *(urljoin(url, x) for x in ("review.css", "review.js", "demo-api.js", "fixtures.js"))}
    assert set(requests) <= allowed, set(requests) - allowed
    print(width, "review, negative test, fixture parity, exports, reload, catalog and static requests passed")
    activate(page.get_by_text("Watch demo"))
    page.wait_for_url(urljoin(url, "watch.html"))
    video = page.locator("video")
    video.evaluate("v => v.play()")
    video.evaluate("v => new Promise(resolve => v.ontimeupdate = () => v.currentTime > 0.3 && resolve(true))", timeout=12000)
    assert video.evaluate(
        "v => Math.abs(v.duration - 83.458) < 0.1 && v.videoWidth === 1280 && v.videoHeight === 892"
    )
    assert video.evaluate("v => !v.muted && v.webkitAudioDecodedByteCount > 0"), "No AAC audio decoded"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(page.get_by_role("link", name="Download MP4")).to_have_attribute(
        "href", "media/provider-launch-desk.mp4"
    )
    assert not errors, errors
    print(width, "video playing")
    page.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=SITE, help="Pages root URL including trailing slash")
    parser.add_argument("--browser", type=Path)
    parser.add_argument("--axe", type=Path, help="Trusted local axe.min.js")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.browser)
        print(browser.version)
        for width in (1280, 390, 320):
            review(browser, args.url, width, args.axe)
        browser.close()


if __name__ == "__main__":
    main()
