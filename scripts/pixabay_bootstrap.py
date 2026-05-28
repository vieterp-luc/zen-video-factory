"""One-time Pixabay login bootstrap for the music fetcher.

Pixabay blocks plain HTTP (403 + Cloudflare) and gates music downloads behind
login, so the music fetcher drives a real Chromium with a persistent profile.
Run this ONCE to log in by hand; the session is saved and reused headless
afterwards.

Usage:
    .venv/bin/python scripts/pixabay_bootstrap.py

A browser window opens on the Pixabay login page. Log in (email/Google),
then come back to the terminal and press Enter. The profile is written to
storage/pixabay_profile/ and the fetcher will reuse it.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services.pixabay_music import PROFILE_DIR  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402


def main() -> int:
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"profile dir: {PROFILE_DIR}", flush=True)
    print("opening Chromium… log in to Pixabay, then return here.", flush=True)

    with sync_playwright() as p:
        # Cloudflare Turnstile (Pixabay's login CAPTCHA) blocks automated
        # browsers. Two mitigations:
        #  1. channel="chrome" → drive the real installed Google Chrome, which
        #     has a legitimate fingerprint instead of Playwright's Chromium.
        #  2. disable the AutomationControlled blink feature + scrub the
        #     navigator.webdriver flag that Turnstile checks first.
        launch_kwargs = dict(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            viewport={"width": 1440, "height": 900},
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-features=IsolateOrigins,site-per-process",
            ],
            ignore_default_args=["--enable-automation"],
        )
        try:
            ctx = p.chromium.launch_persistent_context(channel="chrome", **launch_kwargs)
        except Exception as e:
            print(f"(real Chrome channel unavailable: {e}; falling back to Chromium)", flush=True)
            ctx = p.chromium.launch_persistent_context(**launch_kwargs)

        # Remove the webdriver flag before any page script runs.
        ctx.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )

        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://pixabay.com/accounts/login/", wait_until="domcontentloaded")

        print("\n" + "=" * 60, flush=True)
        print("Đăng nhập Pixabay trong cửa sổ browser vừa mở.", flush=True)
        print("Login xong → quay lại đây bấm Enter để lưu session.", flush=True)
        print("=" * 60, flush=True)
        try:
            input()
        except (EOFError, KeyboardInterrupt):
            pass

        # Quick check: hit the music page and see if we're recognized.
        try:
            page.goto(
                "https://pixabay.com/music/", wait_until="domcontentloaded", timeout=30000
            )
            logged_in = "login" not in page.url.lower()
            print(f"music page url: {page.url} | looks logged in: {logged_in}", flush=True)
        except Exception as e:
            print(f"(could not verify music page: {e})", flush=True)

        ctx.close()

    print(f"\nsession saved to {PROFILE_DIR}", flush=True)
    print("you can now run the music fetcher headless.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
