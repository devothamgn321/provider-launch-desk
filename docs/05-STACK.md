# 05 · Stack and verification

Run Python 3.10+ with SQLite JSON functions. The app, CLI demo and unit suite use the standard library. Browser checks are optional developer tooling. Run from the project root.

| Environment or check | Observed result for 0.2.1 |
|---|---|
| Linux, CPython 3.12.16, SQLite 3.55.0 | `python3 -m unittest -q` passed 31 tests |
| Linux, CPython 3.13.5, SQLite 3.46.1 | `/usr/bin/python3 -m unittest -q` passed the same 31 tests |
| Playwright Python 1.62.0 with Chromium 143.0.7499.0 | 1366×850, 390×850 and 320×850 CSS pixels. Basic auth, mode selection, disabled live, invalid model and version, recovery, populated intake, HOLD, T03, review, counters, both downloads, reopen and backup restart passed. |
| Keyboard and layout | Tab, arrows, Enter, focus on report, case expansion, form labels and no document horizontal overflow at all widths. Inspected desktop and narrow captures. Phone widths are emulated. |
| axe-core 4.10.3 | No violations in nine scans across initial, review and saved states in 0.2.1. The 0.2.0 run also checked the desktop catalog. No screen-reader audit or WCAG certification. |
| Slow and failed operations | 600 ms delay on run endpoint with disabled submit, real HTTP 400 recovery, simulated catalog 502 and mock billing errors, missing runs table returned 503 on disposable restored DB. No wide-area load test. |
| Public API | `--catalog` checked model qwen/qwen3-32b and the two selected slugs. Public listing only. Re-run separately if the listing changes. |
| Remote builds | Check Python 3.10–3.13 in [Actions](https://github.com/devothamgn321/provider-launch-desk/actions/workflows/verify.yml) for the exact revision. See [Pages checks](08-PUBLIC-DEMO.md) for the browser simulation. |
| Pending | Native Mac, actual phones, Safari, Firefox, authenticated inference, staging alerts and production reliability. |

### Reproduce

```sh
python3 -m unittest -q
python3 launch_gate.py demo --out verification
```

For browser QA in a separate Python environment install Playwright, run `python3 -m playwright install chromium` or supply a trusted local Chromium executable with `--browser`. To reproduce the full matrix, supply a trusted local axe-core 4.10.3 script. The runner starts the actual `desk.py` CLI with a temporary password and no OpenRouter key, uses temporary databases and creates the optional output directory only if new.

```sh
python3 browser_smoke.py
python3 browser_smoke.py --browser /path/to/chromium --axe /path/to/axe.min.js --catalog --out output/qa-new
```

The default browser download was unavailable in the test environment. The verified run used an isolated @sparticuz/chromium 143.0.4 build. No QA packages ship in the app. Without `--catalog` the runner only sends an invalid model to the local validation endpoint. Without `--axe` it skips that scanner. The GitHub workflow targets Python 3.10 through 3.13 and runs the offline tests and demo. Check the Actions results for each commit.
