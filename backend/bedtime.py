"""Recommended bedtime: one web push 30 minutes before it, and a per-day log of the target.

The log (`bedtime_log` setting, day -> {"target": "HH:MM", "done": bool}) is what lets the Journal compare
nights you went to bed on time with late ones. A target stops changing once its reminder time has passed.
"""
import base64
import json
import logging
import os
from datetime import date, datetime, time, timedelta
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from py_vapid import Vapid
from pywebpush import WebPushException, webpush

from . import db

log = logging.getLogger("demel")
LEAD = 30     # minutes between the reminder and the bedtime
ON_TIME = 30  # in bed at most this many minutes after the target counts as on time
LATE = 15     # a reminder missed by more than this (server down) is not sent any more


# --- web push ---------------------------------------------------------------------------------------------
def init_keys():
    if not db.secret("vapid_private"):
        key = ec.generate_private_key(ec.SECP256R1())
        private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
        public = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        db.secret("vapid_private", private)
        db.put("vapid_public", base64.urlsafe_b64encode(public).rstrip(b"=").decode())


def valid_subscription(subscription):
    url = urlparse(subscription.get("endpoint", ""))
    host = url.hostname or ""
    allowed = host == "fcm.googleapis.com" or host.endswith(".push.apple.com") or host.endswith(".push.services.mozilla.com")
    keys = subscription.get("keys", {})
    if url.scheme != "https" or url.port not in (None, 443) or url.username or not allowed:
        raise ValueError("Invalid push server")
    for field, length in (("p256dh", 65), ("auth", 16)):
        value = keys.get(field, "")
        try:
            decoded = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
        except Exception:
            raise ValueError("Invalid push keys")
        if len(decoded) != length:
            raise ValueError("Invalid push keys")


def contact():
    """VAPID `sub`: Apple rejects made-up mail domains; py_vapid rejects URLs with a port."""
    url = urlparse(os.environ.get("APP_URL", ""))
    return f"https://{url.hostname}" if url.scheme == "https" and url.hostname else "mailto:admin@localhost"


def send(title, body, tag="demel", url="/#today"):
    with db.db() as c:
        subscriptions = c.execute("SELECT subscription FROM push").fetchall()
    key = Vapid.from_pem(db.secret("vapid_private").encode()) if subscriptions else None
    count = 0
    for row in subscriptions:
        sub = json.loads(row[0])
        try:
            webpush(subscription_info=sub, data=json.dumps({"title": title, "body": body, "tag": tag, "url": url}),
                    vapid_private_key=key, vapid_claims={"sub": contact()}, timeout=15,
                    # The default ttl=0 drops the message when the phone is asleep; low urgency may wait for the next wake-up.
                    ttl=LEAD * 60, headers={"Urgency": "high"})
            count += 1
        except WebPushException as exc:
            response = exc.response
            if response is not None and response.status_code in (404, 410):
                with db.db() as c:
                    c.execute("DELETE FROM push WHERE endpoint=?", (sub["endpoint"],))
            # The push service explains rejections in the body, e.g. Apple's {"reason":"BadJwtToken"}.
            log.warning("Push failed (HTTP %s): %s", response.status_code if response is not None else "network",
                        (response.text[:200] if response is not None else str(exc)[:200]))
    return count


# --- bedtime log ------------------------------------------------------------------------------------------
def record(day, bed):
    """Store the recommendation for the night after `day` until its reminder time has passed."""
    entries = db.get("bedtime_log", {})
    if bed and not entries.get(day, {}).get("done") and entries.get(day, {}).get("target") != bed["time"]:
        entries[day] = {"target": bed["time"]}
        db.put("bedtime_log", entries)


def bed_at(day, target):
    """Local datetime of the target; a bedtime before noon belongs to the evening of `day`, so it is the next date."""
    h, m = map(int, target.split(":"))
    at = datetime.combine(date.fromisoformat(day), time(h, m))
    return at + timedelta(days=1) if h < 12 else at


def tick(now, enabled):
    """Called every minute with the local naive time. Returns the pushes it decided to send (for tests)."""
    entries = db.get("bedtime_log", {})
    sent = []
    for day in ((now.date() - timedelta(days=1)).isoformat(), now.date().isoformat()):
        item = entries.get(day)
        if not item or item.get("done"):
            continue
        late = now - (bed_at(day, item["target"]) - timedelta(minutes=LEAD))
        if late < timedelta(0):
            continue
        item["done"] = True
        db.put("bedtime_log", entries)
        if enabled and late < timedelta(minutes=LATE):
            sent.append(day)
            send(f"Lights out at {item['target']}", "Wind down now. Log today's journal before bed.", "bedtime", "/#journal")
    return sent


def actual(sleep, tz):
    """Local HH:MM the sleep started, or None."""
    try:
        start = datetime.fromisoformat((sleep or {}).get("bedtime", "").replace("Z", "+00:00"))
    except ValueError:
        return None
    if start.tzinfo:
        start = start.astimezone(ZoneInfo(tz))
    return f"{start.hour:02d}:{start.minute:02d}"


def on_time(target, real):
    """True when in bed no later than ON_TIME minutes after the target (both HH:MM, across midnight)."""
    if not target or not real:
        return None
    t, r = (int(x[:2]) * 60 + int(x[3:]) for x in (target, real))
    return (r - t + 720) % 1440 - 720 <= ON_TIME


if __name__ == "__main__":
    assert bed_at("2026-12-18", "23:10") == datetime(2026, 12, 18, 23, 10)
    assert bed_at("2026-12-18", "00:30") == datetime(2026, 12, 19, 0, 30)
    assert on_time("23:10", "23:35") and not on_time("23:10", "23:45") and on_time("23:50", "00:10")
    assert on_time("00:20", "23:30") and not on_time("23:30", "00:30") and on_time(None, "23:00") is None
    assert actual({"bedtime": "2026-12-18T22:05:00Z"}, "Europe/Prague") == "23:05"
    print("ok")
