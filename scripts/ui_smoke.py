"""UI smoke test against an isolated test backend (see scripts/ui_smoke.sh). Creates test records: never run it on real data.

Checks the things a type check cannot: login, the five navigation items, the Protocols page, the collapsed profile
card with autosave (only changed fields are sent, an invalid value is refused), and the service worker's precache.

Usage: DEMEL_TEST_URL=http://127.0.0.1:8208 DEMEL_TEST_PASSWORD=... python scripts/ui_smoke.py
Set PW_CHROMIUM to any installed Chromium (e.g. Brave) if Playwright's own browser is not installed.
"""
import json
import os
import sys
from datetime import date, timedelta

from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("DEMEL_TEST_URL", "http://127.0.0.1:8208")
PASSWORD = os.environ["DEMEL_TEST_PASSWORD"]
errors, profile_puts = [], []


def day(offset):
    return (date.today() - timedelta(days=offset)).isoformat()


def check(condition, message):
    if not condition:
        print("FAILED:", message)
        sys.exit(1)


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("PW_CHROMIUM") or None, headless=True)
    context = browser.new_context(viewport={"width": 393, "height": 852}, device_scale_factor=2, is_mobile=True, has_touch=True, color_scheme="dark")
    page = context.new_page()
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: profile_puts.append(json.loads(r.post_data)) if r.method == "PUT" and r.url.endswith("/api/profile") else None)

    page.goto(BASE)
    page.locator("#login-form [name=password]").fill(PASSWORD)
    page.locator("#login-form button[type=submit]").click()
    page.wait_for_selector(".bottom-nav", timeout=15000)
    check(page.locator(".bottom-nav button").count() == 5, "the bottom navigation has five items")

    # Test data through the API: Google-style activity names, a journal and some steps.
    api = context.request
    rows = [("workout", day(1), {"name": "Legs", "activity": "strength_training", "minutes": 50}),
            ("workout", day(3), {"name": "Push", "activity": "strength_training", "minutes": 45}),
            ("workout", day(2), {"name": "Stroll", "activity": "walking", "minutes": 40}),
            ("workout", day(4), {"name": "Run", "activity": "running", "minutes": 35}),
            *[("vitals", day(i), {"steps": 8000}) for i in range(1, 5)],
            *[("journal", day(i), {"alcohol": False, "alcohol_drinks": 3 if i == 1 else None, "habits": {"sunlight": True}}) for i in range(1, 6)]]
    for kind, d, data in rows:
        r = api.post(f"{BASE}/api/entries", data={"kind": kind, "day": d, "data": data})
        check(r.ok, f"entry {kind} {d}: {r.status} {r.text()[:120]}")

    page.reload()
    page.wait_for_selector(".bottom-nav")
    page.locator('.bottom-nav [data-action="nav:protocols"]').click()
    page.wait_for_selector(".proto-row")
    rowtext = {page.locator(".proto-main b").nth(i).inner_text(): page.locator(".proto-row").nth(i).inner_text() for i in range(page.locator(".proto-row").count())}
    check("2 sessions" in rowtext["Resistance training"], "two strength_training sessions count as resistance")
    check("1 sessions" in rowtext["Cardio sessions"], "a walk is not cardio, the run is")
    check("3 drinks" in rowtext["Alcohol"], "drinks entered as a number are counted")
    check("5 of 7 mornings" in rowtext["Morning sunlight"], "journal habits are counted")

    # Profile card: collapsed, autosave sends only the changed field, invalid values are refused.
    page.evaluate("location.hash='#settings'")
    page.wait_for_selector("#profile-details")
    check(page.locator("#profile-details").get_attribute("open") is None, "profile starts collapsed")
    page.locator("#profile-details > summary").click()
    page.locator("#profile-form [name=name]").fill("Smoke")
    page.locator("#profile-form [name=sleep_goal]").click()
    expect(page.locator("#profile-state")).to_have_attribute("data-state", "saved", timeout=8000)
    check(profile_puts[-1] == {"name": "Smoke"}, f"only the changed field is sent, got {profile_puts[-1]}")
    check("Smoke" in page.inner_text("#profile-summary"), "summary shows the new name")
    page.locator("#profile-form [name=steps_goal]").fill("100")
    page.locator("#profile-form [name=sleep_goal]").click()
    expect(page.locator("#profile-state")).to_have_attribute("data-state", "error", timeout=4000)
    check(len(profile_puts) == 1, "an invalid value is not sent")
    page.reload()
    page.wait_for_selector(".bottom-nav")
    page.evaluate("location.hash='#settings'")
    page.wait_for_selector("#profile-summary")
    check("Smoke" in page.inner_text("#profile-summary") and page.locator("#profile-details").get_attribute("open") is None, "saved name survives a reload, card is collapsed again")

    # Service worker: installed, and its precache holds the built files.
    cached = page.evaluate("""async () => {
        await navigator.serviceWorker.ready;
        const keys = (await caches.keys()).filter(k => k.startsWith('demel-shell-'));
        return keys.length ? (await (await caches.open(keys[0])).keys()).map(r => new URL(r.url).pathname) : [];
    }""")
    check(any(u.startswith("/assets/") and u.endswith(".js") for u in cached), f"service worker precached the app bundle: {cached}")

    check(not errors, f"console errors: {errors}")
    browser.close()
print("ui smoke test passed")
