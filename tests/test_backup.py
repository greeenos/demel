import sqlite3
from backend import db
from backend.models import Entry
from datetime import date


def test_consistent_backup_preserves_rows(logged):
    db.save(Entry(kind="vitals", day=date.today(), data={"weight": 76}))
    filename = db.backup()
    with sqlite3.connect(db.DATA_DIR / "backups" / filename) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("SELECT count(*) FROM entries").fetchone()[0] == 1
