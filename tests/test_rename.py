def test_pre_rename_session_cookie_still_logs_in(logged):
    token = logged.cookies.get("demel_session")
    assert token and not logged.cookies.get("vital_session")
    logged.cookies.clear()
    logged.cookies.set("vital_session", token)
    assert logged.get("/api/state").status_code == 200
