"""Capture the real MaktabKhoone course page for the link-copy motion.

Uses the cached local Session from `.maktabkhoone/session.json` and masks the
account avatar and any personal account information before writing the
screenshot used by the Remotion composition.
"""

from __future__ import annotations

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

from maktabkhoone_downloader.config import Settings
from maktabkhoone_downloader.services.auth import SessionStore

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_FILE = ROOT / "motion" / "public" / "course-page.png"
COURSE_URL = "https://maktabkhooneh.org/course/یادگیری-ماشین-پایتون-mk1318/"


def chromium_executable() -> str | None:
    configured = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
    if configured:
        return configured
    cache = Path.home() / ".cache" / "ms-playwright"
    candidates = sorted(cache.glob("chromium-*/chrome-linux64/chrome"))
    return str(candidates[-1]) if candidates else None


def main() -> None:
    settings = Settings(
        _env_file=ROOT / ".env",
        state_dir=ROOT / ".maktabkhoone",
    )
    account = settings.email.strip().lower()
    cookies = SessionStore(settings.session_file).load(account)
    if not cookies:
        raise RuntimeError(
            "No cached Session found; log in through the app once before capturing"
        )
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
            status = response.status if response is not None else None
            raise RuntimeError(f"Could not capture course page (status {status})")
        page.wait_for_selector("h1")
        page.evaluate(
            """(account) => {
              const addMask = (label, box) => {
                const mask = document.createElement("div");
                mask.setAttribute("data-privacy-mask", label);
                mask.style.cssText = [
                  "position: fixed",
                  `left: ${box.left}px`,
                  `top: ${box.top}px`,
                  `width: ${box.width}px`,
                  `height: ${box.height}px`,
                  "border-radius: 16px",
                  "backdrop-filter: blur(14px)",
                  "-webkit-backdrop-filter: blur(14px)",
                  "background: rgba(240, 247, 247, 0.72)",
                  "z-index: 2147483647",
                ].join(";");
                document.body.appendChild(mask);
              };
              addMask("account-avatar", { left: 12, top: 10, width: 58, height: 54 });
              const elements = new Set();
              const selectors = [
                "header a[href*='profile']",
                "header a[href*='account']",
                "header a[href*='dashboard']",
                "header [class*='avatar']",
                "header [class*='account']",
                "header [class*='user']",
              ];
              document.querySelectorAll(selectors.join(",")).forEach((el) => {
                elements.add(el);
              });
              if (account) {
                const walker = document.createTreeWalker(
                  document.body,
                  NodeFilter.SHOW_TEXT
                );
                while (walker.nextNode()) {
                  const text = (walker.currentNode.textContent || "").trim();
                  if (text.includes(account) && walker.currentNode.parentElement) {
                    elements.add(walker.currentNode.parentElement);
                  }
                }
              }
              for (const el of elements) {
                const rect = el.getBoundingClientRect();
                if (rect.width > 0 && rect.height > 0 && rect.width < 500 && rect.height < 200) {
                  addMask("account-info", {
                    left: rect.left - 4,
                    top: rect.top - 4,
                    width: rect.width + 8,
                    height: rect.height + 8,
                  });
                }
              }
            }""",
            account,
        )
        page.screenshot(path=str(OUTPUT_FILE))
        browser.close()
    print(f"Wrote {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
