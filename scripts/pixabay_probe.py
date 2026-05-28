"""Probe v2: capture the real streaming MP3 URL + track metadata + license.

Findings from v1:
  * track row  = div[class*='audioRow']
  * title link = a.title--... (href contains track id, e.g. ...-523576/)
  * artist     = a.name--...
  * play btn   = button.playOverlay--...
Now: click the actual play overlay → capture the .mp3 stream URL; then open
one detail page to see where license/attribution info lives.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services.pixabay_music import PROFILE_DIR  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

SEARCH_URL = "https://pixabay.com/music/search/meditation/"


def main() -> int:
    mp3_urls: list[str] = []

    with sync_playwright() as p:
        kw = dict(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            viewport={"width": 1440, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
            ignore_default_args=["--enable-automation"],
        )
        try:
            ctx = p.chromium.launch_persistent_context(channel="chrome", **kw)
        except Exception:
            ctx = p.chromium.launch_persistent_context(**kw)
        ctx.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        def on_response(resp):
            u = resp.url
            if ".mp3" in u:  # strict: real audio, not _200x200.jpg thumbnails
                mp3_urls.append(u)
                print(f"[MP3] {resp.status} {u}", flush=True)

        page.on("response", on_response)

        print(f">>> goto {SEARCH_URL}", flush=True)
        page.goto(SEARCH_URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(4000)

        # Extract metadata for first 5 rows.
        print("\n>>> track metadata (first 5):", flush=True)
        rows = page.locator("div[class*='audioRow']")
        n = min(rows.count(), 5)
        meta = page.evaluate(
            """() => {
                const rows = [...document.querySelectorAll("div[class*='audioRow']")].slice(0,5);
                return rows.map(r => {
                    const t = r.querySelector("a[class*='title']");
                    const a = r.querySelector("a[class*='name']");
                    const dl = r.querySelector("a[download], a[href*='download'], button[class*='download']");
                    return {
                        title: t ? t.textContent.trim() : null,
                        href: t ? t.getAttribute('href') : null,
                        artist: a ? a.textContent.trim() : null,
                        downloadEl: dl ? dl.outerHTML.slice(0,200) : null,
                    };
                });
            }"""
        )
        for m in meta:
            print(f"   {m}", flush=True)

        # Click the FIRST real play overlay to trigger the stream.
        print("\n>>> clicking first play overlay…", flush=True)
        try:
            play = page.locator("button[class*='playOverlay']").first
            play.click(timeout=8000)
            page.wait_for_timeout(5000)
        except Exception as e:
            print(f"[PLAY] err: {e}", flush=True)

        # Open first track detail page to inspect license/attribution location.
        first_href = meta[0]["href"] if meta and meta[0].get("href") else None
        if first_href:
            detail = "https://pixabay.com" + first_href
            print(f"\n>>> goto detail {detail}", flush=True)
            page.goto(detail, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(3500)
            # License-related text on the detail page.
            body = page.evaluate("() => document.body.innerText")
            for kw_ in ["attribution", "Attribution", "credit", "Credit", "Pixabay License", "License", "Free for use"]:
                idx = body.find(kw_)
                if idx >= 0:
                    print(f"[LIC '{kw_}'] …{body[max(0,idx-40):idx+80]!r}…", flush=True)
            # Download button on detail page?
            dl_html = page.evaluate(
                """() => {
                    const el = document.querySelector("a[download], a[href*='download'], button[class*='download'], [class*='downloadButton']");
                    return el ? el.outerHTML.slice(0,300) : null;
                }"""
            )
            print(f"[DETAIL DOWNLOAD EL] {dl_html}", flush=True)

        page.wait_for_timeout(1500)
        print(f"\n>>> mp3 URLs captured: {len(mp3_urls)}", flush=True)
        for u in mp3_urls[:10]:
            print(f"    {u}", flush=True)

        ctx.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
