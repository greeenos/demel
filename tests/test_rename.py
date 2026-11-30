import sqlite3


def test_old_vital_database_is_renamed_on_start(tmp_path, monkeypatch):
    from backend import db
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    con = sqlite3.connect(tmp_path / "vital.sqlite")
    con.execute("CREATE TABLE keep_me (x)")
    con.commit(); con.close()
    db.init()
    assert not (tmp_path / "vital.sqlite").exists()
    with db.db() as c:
        assert c.execute("SELECT name FROM sqlite_master WHERE name='keep_me'").fetchone()


def test_pre_rename_session_cookie_still_logs_in(logged):
    token = logged.cookies.get("demel_session")
    assert token and not logged.cookies.get("vital_session")
    logged.cookies.clear()
    logged.cookies.set("vital_session", token)
    assert logged.get("/api/state").status_code == 200
