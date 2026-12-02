from datetime import date, timedelta

from backend import protocols
from backend.models import Profile
from backend.scores import daily

ON = "2026-12-02"


def entry(kind, day, data, source="manual"):
    return {"kind": kind, "day": day, "data": data, "source": source, "updated": ""}


def day(offset):
    return (date.fromisoformat(ON) - timedelta(days=offset)).isoformat()


def build(entries, **profile):
    return protocols.weekly(daily(entries), entries, Profile(timezone="UTC", **profile), ON)


def items(result):
    return {i["key"]: i for g in result["groups"] for i in g["items"]}


def test_without_data_nothing_is_judged():
    result = build([])
    assert result["judged"] == 0 and result["met"] == 0
    assert {i["status"] for i in items(result).values()} == {"none"}


def test_habits_alcohol_and_sessions_are_scored():
    entries = [entry("journal", day(i), {"alcohol": False, "alcohol_drinks": 1 if i == 0 else None,
                                         "habits": {"sunlight": i < 6, "late_caffeine": i == 3, "cold_exposure": i < 3}}) for i in range(7)]
    entries += [entry("workout", day(i), {"activity": "strength", "minutes": 50}) for i in (1, 3, 5)]
    entries += [entry("workout", day(2), {"activity": "running", "minutes": 60}), entry("workout", day(4), {"activity": "running", "minutes": 10}),
                entry("workout", day(40), {"activity": "running", "minutes": 60})]  # outside the week
    r = items(build(entries))
    assert r["sunlight"]["value"] == "6 of 7 mornings" and r["sunlight"]["status"] == "ok"
    assert r["late_caffeine"]["value"] == "1 of 7 days" and r["late_caffeine"]["status"] == "mid"  # the target is none at all
    assert r["cold"]["status"] == "ok"
    assert r["alcohol"]["value"] == "1 drinks" and r["alcohol"]["status"] == "ok"
    assert r["resistance"]["status"] == "ok" and r["resistance"]["value"] == "3 sessions"
    assert r["cardio"]["value"] == "2 sessions" and r["cardio"]["note"].startswith("Long 1 · medium 0 · brief 1")


def test_more_than_two_drinks_is_not_on_target():
    entries = [entry("journal", day(0), {"alcohol_drinks": 4})]
    r = items(build(entries))["alcohol"]
    assert r["status"] == "mid" and r["progress"] == 0.5


def test_nutrition_and_steps_need_enough_days_and_use_the_goals_from_settings():
    entries = [entry("meal", day(i), {"calories": 600, "protein": 160, "fiber": 20}) for i in range(4)]
    entries += [entry("vitals", day(i), {"steps": 8000}) for i in range(3)] + [entry("vitals", day(10), {"weight": 70})]
    r = items(build(entries, fiber_goal=25, protein_goal=150))
    assert r["steps"]["status"] == "ok"
    assert r["fiber"]["target"] == "25 g" and r["fiber"]["progress"] == 0.8
    assert r["protein"]["target"] == "150 g" and r["protein"]["status"] == "ok"
    assert "154 g" in r["protein"]["note"]  # the book number (1 g per pound) is a note, not a second target
    assert items(build(entries[:2]))["fiber"]["status"] == "none"  # two days are not a week


def test_google_activity_names_are_classified():
    names = [("strength_training", 60), ("strength_training", 50), ("walking", 40), ("power_walking", 30), ("walking", 45),
             ("soccer", 90), ("running", 12), ("yoga", 30)]
    entries = [entry("workout", day(i), {"activity": a, "minutes": m}, source="google") for i, (a, m) in enumerate(names)]
    r = items(build(entries))
    assert r["resistance"]["value"] == "2 sessions"
    assert r["cardio"]["value"] == "2 sessions"  # soccer and the short run; walks and yoga are not cardio
    assert r["cardio"]["note"].startswith("Long 1 · medium 0 · brief 1")


def test_averages_skip_today_while_it_is_not_over():
    entries = [entry("meal", day(i), {"calories": 600, "protein": 150, "fiber": 30}) for i in range(1, 5)]
    entries += [entry("meal", day(0), {"calories": 200, "protein": 20, "fiber": 2}), entry("vitals", day(0), {"steps": 800})]
    entries += [entry("vitals", day(i), {"steps": 9000}) for i in range(1, 4)]
    live = protocols.weekly(daily(entries), entries, Profile(timezone="UTC"), ON, today=ON)
    past = protocols.weekly(daily(entries), entries, Profile(timezone="UTC"), ON, today="2026-12-09")  # looking at a finished day
    assert items(live)["protein"]["value"] == "150 g" and items(live)["steps"]["value"] == "9\u00a0000"
    assert items(past)["protein"]["value"] != "150 g" and items(past)["steps"]["value"] != "9\u00a0000"


def test_bedtime_regularity_and_sleep_hours():
    entries = [entry("sleep", day(i), {"minutes": 420, "bedtime": f"{day(i)}T23:{'00' if i % 2 else '10'}:00Z"}) for i in range(5)]
    r = items(build(entries))
    assert r["sleep_hours"]["value"] == "7.0 h" and r["sleep_hours"]["status"] == "mid"  # goal is 8 h
    assert r["bedtime"]["status"] == "ok"
    wild = [entry("sleep", day(i), {"minutes": 420, "bedtime": f"{day(i)}T{h}:00:00Z"}) for i, h in enumerate(("21", "01", "23", "03"))]
    assert items(build(wild))["bedtime"]["status"] in ("mid", "low")


def test_state_includes_the_scorecard(logged):
    p = logged.get("/api/state").json()["protocols"]
    assert [g["id"] for g in p["groups"]] == ["sleep", "light", "exercise", "stress", "nutrition"]
    assert p["to"] and p["judged"] == 0


def test_one_rule_for_alcohol_everywhere():
    from backend.models import drank, drinks
    assert (drinks({"alcohol_drinks": 3, "alcohol": False}), drank({"alcohol_drinks": 3, "alcohol": False})) == (3, True)
    assert (drinks({"alcohol": False}), drank({"alcohol": False})) == (0, False)
    assert (drinks({"alcohol": True}), drank({"alcohol": True})) == (None, True)
    assert (drinks({}), drank({})) == (None, None)
    # the scorecard counts the 3 drinks even though the yes/no flag says no
    entries = [entry("journal", day(0), {"alcohol": False, "alcohol_drinks": 3})]
    assert items(build(entries))["alcohol"]["value"] == "3 drinks"
