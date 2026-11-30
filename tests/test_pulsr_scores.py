import math
from datetime import date

from backend.engine import Engine
from backend.models import Profile


def test_population_prior_pulls_a_short_baseline_toward_age_norm():
    e = Engine({}, [], Profile(birthdate=date(1995, 1, 1)), "2026-11-30")
    # 3 identical nights would give SD 0 -> min_sd; the prior keeps the baseline realistic
    assert Engine.z(65, [50, 50, 50], 2.0) == 3.0
    assert 0 < Engine.z(65, [50, 50, 50], 2.0, e.prior("rhr")) < 3.0
    older = Engine({}, [], Profile(birthdate=date(1966, 1, 1)), "2026-11-30")
    assert older.prior("ln_hrv")[0] < e.prior("ln_hrv")[0]
    assert math.exp(e.prior("ln_hrv")[0]) > 40


def test_strain_raises_sleep_need_and_sets_bedtime():
    days = {f"2026-11-{d:02d}": {"sleep": {"minutes": 480, "bedtime": f"2026-11-{d - 1:02d}T22:00:00+01:00",
                                         "wake_time": f"2026-11-{d:02d}T07:00:00+01:00"}} for d in range(23, 31)}
    e = Engine(days, [], Profile(sleep_goal=8), "2026-11-30")
    e.strain = lambda day: {"score": 95} if day == "2026-11-29" else None
    need = e.sleep_need("2026-11-30")
    assert need["strain"] == round(3.6 * (0.21 * 95 - 10)) and need["minutes"] == 480 + need["strain"]
    bed = e.bedtime("2026-11-30")
    assert bed["wake"] == "07:00" and bed["need"] == 480  # tonight's need uses today's strain (none)
    assert bed["time"] == "22:18"  # 07:00 − 480/0.92 min
