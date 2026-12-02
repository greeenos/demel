from backend import engine
from backend.models import Profile


def test_finished_days_are_cached_but_yesterday_and_today_are_not(monkeypatch):
    seen = []
    monkeypatch.setattr(engine, "cached_stress", lambda key, day, build: seen.append((key, day)))
    e = engine.Engine({}, [], Profile(timezone="UTC"), "2026-12-02", cache_key="k")
    for day in ("2026-11-30", "2026-12-01", "2026-12-02"):
        e.stress(day)
    assert seen == [("k", "2026-11-30")]  # yesterday still depends on today's sleep window
    seen.clear()
    engine.Engine({}, [], Profile(timezone="UTC"), "2026-12-02").stress("2026-11-30")
    assert seen == []  # no key, no cache


def test_cache_returns_the_stored_value_until_the_key_changes():
    calls = []

    def build():
        calls.append(1)
        return {"n": len(calls)}

    first = engine.cached_stress("rev1", "2026-11-30", build)
    assert engine.cached_stress("rev1", "2026-11-30", build) is first and len(calls) == 1
    assert engine.cached_stress("rev2", "2026-11-30", build) == {"n": 2}  # new data revision: recomputed
    assert engine.cached_stress("rev2", "2026-11-29", build) == {"n": 3}


def test_data_revision_changes_when_data_changes(logged):
    from backend import main
    from backend.models import Entry
    from datetime import date
    before = main.data_revision()
    assert main.data_revision() == before
    main.db.save(Entry(kind="vitals", day=date.today(), data={"rhr": 55}))
    assert main.data_revision() != before
