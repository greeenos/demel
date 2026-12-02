"""Weekly scorecard against the targets in Andrew Huberman's *Protocols* (2026).

A pure function of what is already logged (journal habits, workouts, meals, sleep, steps): nothing new has to
be entered and nothing is sent to the user. Each item has a progress value from 0 to 1 and a status:
ok (target met), mid (at least half way), low, or none (not enough data to judge).
"""
import math
import statistics
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .models import drank, drinks

WINDOW = 7
LB_PER_KG = 2.2046
# Activity names as stored: manual entries use the app's list, Google sends its exerciseType in lower case.
STRENGTH = {"strength", "strength_training", "weightlifting", "weight_training"}
NOT_CARDIO = STRENGTH | {"walking", "power_walking", "yoga"}  # walking is the steps row; yoga is mobility


def status(progress):
    return "none" if progress is None else "ok" if progress >= 1 else "mid" if progress >= .5 else "low"


def item(key, title, ref, value, target, progress, note=""):
    progress = None if progress is None else round(max(0.0, min(1.0, progress)), 3)
    return {"key": key, "title": title, "ref": ref, "value": value, "target": target, "progress": progress,
            "status": status(progress), "note": note}


def number(x, digits=0):
    return f"{x:,.{digits}f}".replace(",", " ")


def bedtime_spread(sleeps, timezone):
    """Circular standard deviation of the bedtimes, in minutes."""
    angles = []
    for s in sleeps:
        try:
            dt = datetime.fromisoformat(s["bedtime"].replace("Z", "+00:00"))
        except (KeyError, ValueError, AttributeError):
            continue
        if dt.tzinfo:
            dt = dt.astimezone(ZoneInfo(timezone))
        angles.append((dt.hour * 60 + dt.minute) * 2 * math.pi / 1440)
    if len(angles) < 3:
        return None
    r = math.hypot(statistics.mean(math.cos(a) for a in angles), statistics.mean(math.sin(a) for a in angles))
    return math.sqrt(max(0, -2 * math.log(max(r, 1e-10)))) * 1440 / (2 * math.pi)


def weekly(days, entries, profile, on, today=None):
    """`days` is scores.daily(entries); the week is the 7 days ending `on`.

    Averages (steps, protein, fiber) skip today while it is not over: at 09:00 today holds one breakfast and
    800 steps, which would drag a good week down."""
    end = date.fromisoformat(on)
    keys = [(end - timedelta(i)).isoformat() for i in range(WINDOW - 1, -1, -1)]
    week = [days.get(k, {}) for k in keys]
    finished = week[:-1] if on == today else week
    journals = [d.get("journal") or {} for d in week]
    journaled = any(journals)
    active = any(week)  # a week without any data says nothing about missed sessions
    workouts = [e["data"] for e in entries if e["kind"] == "workout" and e["day"] in keys]

    def habit_days(name):
        return sum(1 for j in journals if (j.get("habits") or {}).get(name))

    def count_item(key, title, ref, name, target, lower_is_better=False, unit="days"):
        n = habit_days(name)
        if not journaled:
            return item(key, title, ref, "–", f"{target} {unit}" if not lower_is_better else "none", None)
        if lower_is_better:
            return item(key, title, ref, f"{n} of {WINDOW} {unit}", "none", 1 - n / WINDOW)
        return item(key, title, ref, f"{n} of {WINDOW} {unit}", f"{target}+ {unit}", n / target)

    sleeps = [d["sleep"] for d in week if d.get("sleep")]
    hours = statistics.mean(s["minutes"] for s in sleeps) / 60 if len(sleeps) >= 3 else None
    spread = bedtime_spread(sleeps, profile.timezone)
    # A "yes" without a count is at least one drink.
    total_drinks = sum(drinks(j) if drinks(j) is not None else int(bool(drank(j))) for j in journals)
    sleep = [
        item("sleep_hours", "Sleep duration", "Sleep Protocol 4", "–" if hours is None else f"{hours:.1f} h", f"{profile.sleep_goal:g} h",
             None if hours is None else hours / profile.sleep_goal, "Average over the nights with data."),
        item("bedtime", "Regular bedtime", "Sleep Protocol 4", "–" if spread is None else f"±{spread:.0f} min", "within ±30 min",
             None if spread is None else (1 if spread <= 30 else 30 / spread), "How much your bedtime moved this week."),
        count_item("late_caffeine", "No late caffeine", "Sleep Protocol 11", "late_caffeine", 0, True),
        count_item("device_in_bed", "No device in bed", "Sleep Protocol 14", "device_in_bed", 0, True),
        item("alcohol", "Alcohol", "Sleep Protocol 12", "–" if not journaled else f"{total_drinks} drinks", "2 or fewer",
             None if not journaled else (1 if total_drinks <= 2 else 2 / total_drinks), "Zero to two drinks a week; none within 8 h of sleep."),
    ]

    steps = [d["steps"] for d in finished if d.get("steps") is not None]
    avg_steps = statistics.mean(steps) if len(steps) >= 3 else None
    strength = [w for w in workouts if w.get("activity") in STRENGTH]
    cardio = [w for w in workouts if w.get("activity") not in NOT_CARDIO and w["minutes"] >= 6]
    mix = (sum(w["minutes"] >= 45 for w in cardio), sum(25 <= w["minutes"] < 45 for w in cardio), sum(w["minutes"] < 25 for w in cardio))
    exercise = [
        item("steps", "Daily steps", "Exercise Protocol 1", "–" if avg_steps is None else number(avg_steps), "7 000+",
             None if avg_steps is None else avg_steps / 7000, "10 000 is even better."),
        item("resistance", "Resistance training", "Exercise Protocol 2", f"{len(strength)} sessions", "3 a week", len(strength) / 3 if active else None),
        item("cardio", "Cardio sessions", "Exercise Protocol 3", f"{len(cardio)} sessions", "3 a week", len(cardio) / 3 if active else None,
             f"Long {mix[0]} · medium {mix[1]} · brief {mix[2]} (45+ min, 25–44, under 25). Walking has its own row."),
        count_item("stretching", "Mobility work", "Exercise Protocol 4", "stretching", 2),
    ]

    meditation = sum(1 for j in journals if (j.get("meditation") or 0) > 0 or (j.get("habits") or {}).get("meditation"))
    stress = [
        item("meditation", "Meditation or NSDR", "Stress Protocols 3–4", "–" if not journaled else f"{meditation} of {WINDOW} days", "5+ days",
             None if not journaled else meditation / 5),
        count_item("cold", "Cold exposure", "Stress Protocol 2", "cold_exposure", 3),
    ]

    eaten = [d for d in finished if d.get("calories")]
    weight = next((days[k]["weight"] for k in sorted(days, reverse=True) if k <= on and days[k].get("weight")), None)
    protein = statistics.mean(d["protein"] for d in eaten) if len(eaten) >= 3 else None
    fiber = statistics.mean(d["fiber"] for d in eaten) if len(eaten) >= 3 else None
    book_protein = f" The book suggests about 1 g per pound of bodyweight ({weight * LB_PER_KG:.0f} g for you)." if weight else ""
    # One goal per nutrient: the one in Settings. The book numbers are shown as a note, not as a second target.
    nutrition = [
        item("protein", "Protein", "Nutrition Protocol 3", "–" if protein is None else f"{protein:.0f} g", f"{profile.protein_goal} g",
             None if protein is None else protein / profile.protein_goal, "Your goal from Settings." + book_protein),
        item("fiber", "Fiber", "Nutrition Protocol 4", "–" if fiber is None else f"{fiber:.0f} g", f"{profile.fiber_goal} g",
             None if fiber is None else fiber / profile.fiber_goal, "Your goal from Settings. The book suggests at least 35 g for men and 25 g for women."),
        count_item("added_sugar", "No added sugar", "Nutrition Protocol 1", "added_sugar", 0, True),
    ]

    light = [count_item("sunlight", "Morning sunlight", "Light Protocol 1", "sunlight", 5, unit="mornings")]

    groups = [{"id": "sleep", "title": "Sleep", "items": sleep}, {"id": "light", "title": "Light", "items": light},
              {"id": "exercise", "title": "Exercise", "items": exercise}, {"id": "stress", "title": "Stress", "items": stress},
              {"id": "nutrition", "title": "Nutrition", "items": nutrition}]
    judged = [i for g in groups for i in g["items"] if i["status"] != "none"]
    return {"from": keys[0], "to": keys[-1], "groups": groups,
            "met": sum(i["status"] == "ok" for i in judged), "judged": len(judged)}
