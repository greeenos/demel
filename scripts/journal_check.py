"""Journal taps and the notification prompt in a real browser against a throwaway backend whose /api/state is slow, like production after a change.

Run: npm run build && .venv/bin/python scripts/journal_check.py   (PW_CHROMIUM = path to a Chromium-based browser)
"""
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from cryptography.fernet import Fernet
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.update(ENCRYPTION_KEY=Fernet.generate_key().decode(), APP_PASSWORD_HASH="00:00")
from backend.main import password_hash  # noqa: E402

with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
url, password = f"http://127.0.0.1:{port}", "journal-check-password"
with tempfile.TemporaryDirectory() as data, sync_playwright() as p:
    env = {**os.environ, "DATA_DIR": data, "APP_URL": url, "APP_PASSWORD_HASH": password_hash(password)}
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.main:app", "--port", str(port), "--log-level", "warning"], cwd=ROOT, env=env)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(url + "/api/health")
                break
            except OSError:
                time.sleep(.5)
        browser = p.chromium.launch(executable_path=os.environ.get("PW_CHROMIUM"))
        page = browser.new_page(viewport={"width": 393, "height": 852}, device_scale_factor=3, is_mobile=True, has_touch=True, service_workers="block")
        page.goto(url)
        page.fill("[name=password]", password)
        page.click("#login-form button[type=submit]")
        page.locator('.bottom-nav [data-action="nav:journal"]').tap()

        def tick(key, value):
            return page.locator(f'[data-action="habit:{key}:{value}"]')

        def slow(route):
            response = route.fetch()  # the answer is computed now and arrives late
            time.sleep(1.5)
            route.fulfill(response=response)
        page.route("**/api/state*", slow)
        taps = [("added_sugar", "yes"), ("keto", "no"), ("sunlight", "yes"), ("late_meal", "no"), ("illness", "yes")]
        for key, value in taps:
            tick(key, value).tap()
            expect(tick(key, value)).to_have_attribute("aria-pressed", "true", timeout=700)  # at once, not after the reload
        page.wait_for_timeout(4000)
        page.unroute("**/api/state*")
        if os.environ.get("SHOT"):
            page.screenshot(path=os.environ["SHOT"])
        page.reload()
        for key, value in taps:
            expect(tick(key, value)).to_have_attribute("aria-pressed", "true")
        tick("illness", "no").tap()
        expect(tick("illness", "no")).to_have_attribute("aria-pressed", "true")
        page.wait_for_load_state("networkidle")

        # A tick that was not saved must not stay on screen, even when the reload fails too.
        page.route("**/api/**", lambda route: route.abort())
        tick("sauna", "yes").tap()
        expect(tick("sauna", "unset")).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#toast.error")).to_be_visible()
        expect(tick("keto", "no")).to_have_attribute("aria-pressed", "true")
        page.unroute("**/api/**")

        # Notifications: a device without permission is asked on start; one with permission subscribes by itself.
        page.request.put(url + "/api/profile", data={"bedtime_reminder": True})
        fake = """(() => { let permission = localStorage.getItem('fake-permission') || 'default', sub = null;
          class N { static get permission() { return permission; } static async requestPermission() { localStorage.setItem('fake-permission', permission = 'granted'); return permission; } }
          const key = n => btoa('x'.repeat(n)).replace(/=/g, ''), pushManager = { getSubscription: async () => sub, subscribe: async o => sub = { options: o,
            toJSON: () => ({ endpoint: 'https://web.push.apple.com/fake', keys: { p256dh: key(65), auth: key(16) } }) } };
          Object.defineProperty(window, 'Notification', { value: N }); Object.defineProperty(window, 'PushManager', { value: class {} });
          Object.defineProperty(navigator, 'serviceWorker', { value: { register: async () => ({}), ready: Promise.resolve({ pushManager }), addEventListener() {}, getRegistration: async () => undefined } }); })()"""
        page.add_init_script(fake)
        page.goto(url + "/#settings")
        page.reload()
        prompt = page.locator('dialog [data-action="enable-push"]')
        expect(prompt).to_be_visible()
        if os.environ.get("SHOT"):
            page.wait_for_timeout(600)
            page.screenshot(path=os.environ["SHOT"].replace(".png", "-push.png"))
        prompt.tap()
        expect(page.locator('[data-action="test-push:10"]')).to_be_visible()
        expect(page.locator("dialog")).to_be_hidden()
        with page.expect_response("**/api/push/subscribe") as again:
            page.reload()
        assert again.value.ok
        expect(page.locator('[data-action="test-push:10"]')).to_be_visible()
        expect(page.locator("dialog")).to_be_hidden()
        if os.environ.get("SHOT"):
            page.locator('[data-action="test-push:10"]').scroll_into_view_if_needed()
            page.screenshot(path=os.environ["SHOT"].replace(".png", "-settings.png"))
        browser.close()
        print("journal check ok")
    finally:
        server.terminate()
        server.wait()
