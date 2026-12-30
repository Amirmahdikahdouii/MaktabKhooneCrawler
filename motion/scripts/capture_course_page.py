"""Capture the real MaktabKhoone course page for the link-copy motion.

Uses the cached local Session from `.maktabkhoone/session.json` and masks the
account avatar before writing the screenshot used by the Remotion composition.
"""

from __future__ import annotations

import glob
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SESSION_FILE = ROOT / ".maktabkhoone" / "session.json"
OUTPUT_FILE = ROOT / "motion" / "public" / "course-page.png"
COURSE_URL = "https://maktabkhooneh.org/course/یادگیری-ماشین-پایتون-mk1318/"


def chromium_executable() -> str | None:
    candidates = sorted(
        glob.glob("/home/arcaptcha/.cache/ms-playwright/chromium-*/chrome-linux64/chrome")
    )
    return candidates[-1] if candidates else None


def main() -> None:
    session = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
    cookies = [
        {
            "name": cookie["name"],
            "value": cookie["value"],
            "domain": cookie.get("domain") or "maktabkhooneh.org",
            "path": cookie.get("path") or "/",
        }
        for cookie in session["cookies"]
    ]
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except Exception:
            executable = chromium_executable()
            if not executable:
                raise
            browser = playwright.chromium.launch(headless=True, executable_path=executable)
        context = browser.new_context(
            viewport={"width": 1440, "height": 810},
            locale="fa-IR",
        )
        context.add_cookies(cookies)
        page = context.new_page()
        response = page.goto(COURSE_URL, wait_until="networkidle", timeout=60000)
        if response is None or response.status >= 400:
            raise RuntimeError(f"Could not capture course page (status {response and response.status})")
        page.wait_for_selector("h1")
        page.evaluate(
            """() => {
              const mask = document.createElement("div");
              mask.setAttribute("data-privacy-mask", "account-avatar");
              mask.style.cssText = [
                "position: fixed",
                "left: 12px",
                "top: 10px",
                "width: 58px",
                "height: 54px",
                "border-radius: 16px",
                "backdrop-filter: blur(14px)",
                "-webkit-backdrop-filter: blur(14px)",
                "background: rgba(240, 247, 247, 0.72)",
                "z-index: 2147483647",
              ].join(";");
              document.body.appendChild(mask);
            }"""
        )
        page.screenshot(path=str(OUTPUT_FILE))
        browser.close()
    print(f"Wrote {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
