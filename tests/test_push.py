import json
import time
from datetime import datetime

from backend import bedtime, db


def test_vapid_key_can_sign_real_claims_and_push_uses_key_object(logged, monkeypatch):
    claims = {"sub": "mailto:admin@demel.local", "aud": "https://web.push.apple.com", "exp": int(time.time()) + 3600}
    captured = []

    def fake_webpush(**kwargs):
        assert kwargs["vapid_private_key"].sign(claims)["Authorization"].startswith("vapid ")
        assert kwargs["ttl"] >= 600  # 0 (the library default) drops the push when the phone is asleep
        captured.append(json.loads(kwargs["data"]))
    monkeypatch.setattr(bedtime, "webpush", fake_webpush)
    sub = {"endpoint": "https://web.push.apple.com/example", "keys": {}}
    with db.db() as c:
        c.execute("INSERT INTO push VALUES(?,?)", (sub["endpoint"], json.dumps(sub)))
    assert bedtime.send("Test", "Body") == 1
    assert captured[0]["title"] == "Test"


def test_subscribe_rejects_foreign_push_servers(logged):
    bad = {"endpoint": "https://evil.example/push", "keys": {"p256dh": "x", "auth": "y"}}
    assert logged.post("/api/push/subscribe", json=bad).status_code == 422
    assert logged.get("/api/state").json()["connections"]["push_devices"] == 0


def test_bedtime_reminder_fires_once_freezes_target_and_skips_when_off(logged, monkeypatch):
    sent = []
    monkeypatch.setattr(bedtime, "send", lambda *a: sent.append(a) or 1)
    bedtime.record("2026-12-18", {"time": "23:10"})
    assert bedtime.tick(datetime(2026, 12, 18, 22, 39), True) == []           # 31 min before: not yet
    assert bedtime.tick(datetime(2026, 12, 18, 22, 42), True) == ["2026-12-18"]
    assert bedtime.tick(datetime(2026, 12, 18, 22, 43), True) == []           # only once
    assert sent[0][3] == "/#journal"
    bedtime.record("2026-12-18", {"time": "23:50"})                           # frozen after the reminder
    assert db.get("bedtime_log")["2026-12-18"]["target"] == "23:10"
    bedtime.record("2026-12-19", {"time": "00:20"})                           # after midnight: reminder 23:50 on the 19th
    assert bedtime.tick(datetime(2026, 12, 19, 23, 52), False) == [] and db.get("bedtime_log")["2026-12-19"]["done"]


def test_on_time_nights_become_a_journal_pattern(logged):
    from datetime import date, timedelta
    from backend.models import Entry
    start = date.today() - timedelta(days=13)
    log = {}
    for i in range(12):
        day = start + timedelta(days=i)
        late = i % 2
        log[day.isoformat()] = {"target": "22:30", "done": True}
        # the night after `day` is stored on the wake day
        bed = f"{(day + timedelta(days=1)).isoformat()}T{'00:40' if late else '22:20'}:00"
        if not late:
            bed = f"{day.isoformat()}T22:20:00"
        db.save(Entry(kind="sleep", day=day + timedelta(days=1), data={"minutes": 400 if late else 480, "bedtime": bed,
                                                                      "wake_time": f"{(day + timedelta(days=1)).isoformat()}T06:40:00"}))
    db.put("bedtime_log", log)
    items = logged.get("/api/state").json()["rings"]["journal_insights"]["items"]
    row = next(x for x in items if x["key"] == "bed_on_time")
    assert row["label"] == "In bed on time" and row["with"] >= 3 and row["without"] >= 3


def test_ten_test_pushes_do_not_replace_each_other(logged, monkeypatch):
    sent = []
    monkeypatch.setattr(bedtime, "send", lambda *a: sent.append(a) or 1)
    assert logged.post("/api/push/test?count=10").json()["sent"] == 10
    assert len({tag for _, _, tag in sent}) == 10
    assert logged.post("/api/push/test?count=11").status_code == 422
