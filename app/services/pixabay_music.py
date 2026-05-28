"""Pixabay music fetcher via Playwright.

Pixabay has no music API and blocks plain HTTP (403 + Cloudflare Turnstile),
so we drive a real Chromium (channel="chrome") with a persistent logged-in
profile. Approach B: the browser only *discovers* each track's CDN .mp3 URL
(by clicking play and intercepting the stream response); the actual bytes are
pulled with `requests` — the CDN serves the full track publicly, no auth.

Bootstrap the login once with `scripts/pixabay_bootstrap.py`.

DOM contract (validated against the live site, 2026-05):
  * track row   : div[class*='audioRow']
  * title link  : a[class*='title']   (href ends with the track id, e.g. -523576/)
  * artist      : a[class*='name']
  * play button : button[class*='playOverlay']
  * stream URL  : clicking play fires GET cdn.pixabay.com/audio/.../audio_<hash>.mp3

License: all Pixabay content (post-2019) is the single "Pixabay Content
License" which does NOT require attribution. Detail pages read
"Free for use under the Pixabay Content License". `verify_no_attribution`
visits each detail page to drop the rare track that asks for credit.
"""
import re
from pathlib import Path
from typing import Optional

import requests
from loguru import logger

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PROFILE_DIR = ROOT / "storage" / "pixabay_profile"
MUSIC_CACHE_DIR = ROOT / "storage" / "music_cache"

_SEARCH_URL = "https://pixabay.com/{section}/search/{query}/"
_DOWNLOAD_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
_TRACK_ID_RE = re.compile(r"-(\d+)/?$")


def _launch_context(p, headless: bool):
    """Persistent, stealthed Chrome context that survives Cloudflare."""
    kw = dict(
        user_data_dir=str(PROFILE_DIR),
        headless=headless,
        viewport={"width": 1440, "height": 900},
        args=["--disable-blink-features=AutomationControlled"],
        ignore_default_args=["--enable-automation"],
    )
    try:
        ctx = p.chromium.launch_persistent_context(channel="chrome", **kw)
    except Exception as e:
        logger.warning(f"real Chrome channel unavailable ({e}); using Chromium")
        ctx = p.chromium.launch_persistent_context(**kw)
    ctx.add_init_script(
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
    )
    return ctx


def _track_id(href: str) -> Optional[str]:
    m = _TRACK_ID_RE.search(href or "")
    return m.group(1) if m else None


def search_and_capture(
    mood: str,
    count: int = 20,
    headless: bool = False,
    verify_no_attribution: bool = True,
    section: str = "music",
) -> list[dict]:
    """Return up to `count` track dicts: {title, artist, track_id, mp3_url}.

    `section` selects the Pixabay catalog: "music" for melodic tracks, or
    "sound-effects" for real ambience (rain, fire, ocean) — both share the same
    audioRow/playOverlay DOM, so the capture logic is identical.

    Clicks each track's play button to capture its CDN .mp3 URL. When
    `verify_no_attribution`, opens the detail page and skips tracks whose
    license text isn't the standard no-attribution Pixabay Content License.
    """
    query = mood.strip().replace(" ", "%20")
    url = _SEARCH_URL.format(section=section, query=query)
    results: list[dict] = []

    with sync_playwright() as p:
        ctx = _launch_context(p, headless=headless)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        logger.info(f"pixabay music search: {url}")
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_selector("div[class*='audioRow']", timeout=30000)
        except Exception:
            logger.error("no audioRow elements — Cloudflare block or layout change")
            ctx.close()
            return []
        page.wait_for_timeout(2500)

        # Pull more rows into the DOM if the first page is short.
        while page.locator("div[class*='audioRow']").count() < count:
            before = page.locator("div[class*='audioRow']").count()
            page.mouse.wheel(0, 6000)
            page.wait_for_timeout(2000)
            if page.locator("div[class*='audioRow']").count() == before:
                break  # no more loaded

        meta = page.evaluate(
            """(limit) => {
                const rows = [...document.querySelectorAll("div[class*='audioRow']")].slice(0, limit);
                return rows.map(r => {
                    const t = r.querySelector("a[class*='title']");
                    const a = r.querySelector("a[class*='name']");
                    return {
                        title: t ? t.textContent.trim() : null,
                        href: t ? t.getAttribute('href') : null,
                        artist: a ? a.textContent.trim() : null,
                    };
                });
            }""",
            count * 2,  # over-fetch so license filtering still leaves enough
        )

        rows = page.locator("button[class*='playOverlay']")
        for i, m in enumerate(meta):
            if len(results) >= count:
                break
            if not m.get("href"):
                continue
            try:
                with page.expect_response(
                    lambda r: ".mp3" in r.url, timeout=15000
                ) as resp_info:
                    rows.nth(i).click(timeout=8000)
                mp3_url = resp_info.value.url
            except Exception as e:
                logger.warning(f"track {i} play/capture failed: {e}")
                continue

            track = {
                "title": m.get("title"),
                "artist": m.get("artist"),
                "track_id": _track_id(m.get("href")),
                "href": m.get("href"),
                "mp3_url": mp3_url.split("?")[0],
            }
            results.append(track)
            logger.info(
                f"captured {len(results)}/{count}: "
                f"{track['title']} → {track['mp3_url'].rsplit('/', 1)[-1]}"
            )

        if verify_no_attribution and results:
            results = _filter_no_attribution(page, results)

        ctx.close()

    return results


def _filter_no_attribution(page, tracks: list[dict]) -> list[dict]:
    """Drop tracks whose detail page asks for credit/attribution."""
    kept = []
    for t in tracks:
        if not t.get("href"):
            kept.append(t)  # can't verify → keep
            continue
        detail = "https://pixabay.com" + t["href"]
        try:
            page.goto(detail, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(1200)
            body = page.evaluate("() => document.body.innerText").lower()
        except Exception as e:
            logger.warning(f"license check failed for {t['track_id']}: {e}; keeping")
            kept.append(t)
            continue
        # Standard free license present AND no explicit attribution demand.
        free = "pixabay content license" in body or "free for use" in body
        demands_credit = (
            "attribution required" in body
            or "must credit" in body
            or "credit the creator is required" in body
        )
        if free and not demands_credit:
            kept.append(t)
        else:
            logger.info(f"skip (license) {t['title']}")
    logger.info(f"license filter: kept {len(kept)}/{len(tracks)} tracks")
    return kept


def download_track(mp3_url: str, dest: Path) -> bool:
    """Download a track's MP3 from the public CDN via requests."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 1024:
        logger.info(f"music already cached: {dest.name}")
        return True
    try:
        r = requests.get(mp3_url, headers={"User-Agent": _DOWNLOAD_UA}, timeout=120)
        r.raise_for_status()
        dest.write_bytes(r.content)
        return dest.stat().st_size > 1024
    except Exception as e:
        logger.error(f"download failed {mp3_url}: {e}")
        return False


def fetch_music(
    mood: str,
    count: int = 20,
    headless: bool = False,
    verify_no_attribution: bool = True,
    section: str = "music",
) -> list[dict]:
    """High-level: discover + download `count` no-attribution tracks for `mood`.

    `section`: "music" (melodic) or "sound-effects" (real rain/fire/ocean beds).

    Returns track dicts augmented with `path`. Cached under
    storage/music_cache/<section>-<mood-slug>/ so repeat renders skip the browser
    and music vs sound-effect results for the same query don't collide.
    """
    slug = re.sub(r"[^a-z0-9]+", "-", mood.strip().lower()).strip("-")
    if section != "music":
        slug = f"{section}-{slug}"
    cache_dir = MUSIC_CACHE_DIR / slug

    tracks = search_and_capture(
        mood, count=count, headless=headless,
        verify_no_attribution=verify_no_attribution, section=section,
    )
    if not tracks:
        return []

    downloaded = []
    for t in tracks:
        fname = t["mp3_url"].rsplit("/", 1)[-1]
        dest = cache_dir / fname
        if download_track(t["mp3_url"], dest):
            t["path"] = str(dest)
            downloaded.append(t)

    logger.success(
        f"pixabay music: {len(downloaded)} tracks for '{mood}' in {cache_dir}"
    )
    return downloaded
