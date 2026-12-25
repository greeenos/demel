"""Journal taps in a real browser against a throwaway backend whose /api/state is slow, like production after a change.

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
        browser.close()
        print("journal check ok")
    finally:
        server.terminate()
        server.wait()
