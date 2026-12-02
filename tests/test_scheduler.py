import asyncio

from backend import db, google_health, scheduler


def test_failing_backup_does_not_stop_the_google_sync(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    db.init()
    db.secret("google_tokens", "{}")
    calls = []

    def broken_backup():
        raise OSError("disk full")

    async def fake_sync(days=30):
        calls.append("sync")

    async def stop(_seconds):
        raise asyncio.CancelledError

    monkeypatch.setattr(db, "backup", broken_backup)
    monkeypatch.setattr(google_health, "sync", fake_sync)
    monkeypatch.setattr(scheduler.asyncio, "sleep", stop)
    try:
        asyncio.run(scheduler.scheduler())
    except asyncio.CancelledError:
        pass
    assert calls == ["sync"]
