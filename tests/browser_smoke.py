"""Optional actual-browser QA of the generated static report.

Usage: python tests/browser_smoke.py --chromium /path/to/chromium [--screenshots]
Requires the development-only Python Playwright package and an installed Chromium.
"""
import argparse
from pathlib import Path
import tempfile
import subprocess
import sys

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples"
DOCS = ROOT / "docs"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", help="Path to installed Chromium", default=None)
    parser.add_argument("--screenshots", action="store_true", help="Refresh documentation screenshots")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        report = Path(tmp) / "report"
        subprocess.run(
            [sys.executable, "-m", "evallens", str(DEMO / "cases.jsonl"),
             str(DEMO / "baseline.jsonl"), str(DEMO / "candidate.jsonl"),
             "--gate", "none", "--out", str(report)],
            cwd=ROOT, check=True, stdout=subprocess.DEVNULL,
        )
        browser = pw.chromium.launch(executable_path=options.chromium,
                                      headless=True, args=["--no-sandbox"])
        for label, width, height in (("desktop", 1280, 900), ("mobile", 390, 844)):
            page = browser.new_page(viewport={"width": width, "height": height},
                                    device_scale_factor=1, is_mobile=label == "mobile")
            remote = []
            page.on("request", lambda request: remote.append(request.url)
                    if request.url.startswith(("http://", "https://")) else None)
            page.goto((report / "index.html").as_uri())
            expect(page.locator("tbody tr.case-row:visible")).to_have_count(8)
            expect(page.get_by_text("Same pass count, different cases.")).to_be_visible()
            # Click all CSS-only filter variants and ensure the ledger is accurate.
            for choice, count in (("regressed", 3), ("fixed", 3), ("still_pass", 2),
                                  ("still_nonpass", 0), ("all", 8)):
                page.locator(f'label[for="view-{choice}"]').click()
                expect(page.locator("tbody tr.case-row:visible")).to_have_count(count)
                if choice == "still_nonpass":
                    expect(page.get_by_text("No unchanged nonpassing cases in this preview.")).to_be_visible()
            # Keyboard-operable native radio group despite visual clipping.
            page.locator("#view-all").focus()
            page.keyboard.press("ArrowRight")
            expect(page.locator("#view-regressed")).to_be_checked()
            expect(page.locator("tbody tr.case-row:visible")).to_have_count(3)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Page overflows horizontally"
            assert not remote, f"Unexpected network requests: {remote}"
            if options.screenshots:
                DOCS.mkdir(exist_ok=True)
                if label == "desktop":
                    page.locator('label[for="view-all"]').click()
                # Blur the native radio (no keyboard focus ring) without changing the filter.
                page.evaluate("document.activeElement.blur()")
                page.evaluate("window.scrollTo(0,0)")
                page.mouse.move(2, 2)
                page.screenshot(path=str(DOCS / f"report-{label}.png"), full_page=True)
            print(f"{label}: case filters, keyboard radio group, width and offline checks passed")
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
