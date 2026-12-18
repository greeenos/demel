"""Background loop: daily database backup, the hourly Google Health sync and the bedtime reminder."""
import asyncio
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from . import bedtime, db

log = logging.getLogger("demel")


def refresh_bedtime():
    from .main import physiology, profile  # main imports this module
    p = profile()
    day = datetime.now(ZoneInfo(p.timezone)).date().isoformat()
    rings, _, _ = physiology(p, day)
    bedtime.record(day, rings.get("bedtime"))


def bedtime_tick():
    from .main import profile
    p = profile()
    bedtime.tick(datetime.now(ZoneInfo(p.timezone)).replace(tzinfo=None), p.bedtime_reminder)


async def scheduler():
    from . import google_health
    counter = 0
    while True:
        # Separate jobs: a failing backup (full disk) must not stop the Google sync, and the other way round.
        try:
            day = datetime.now().date().isoformat()
            if db.get("backup_day") != day:
                await asyncio.to_thread(db.backup)
                db.put("backup_day", day)
        except Exception as exc:
            log.warning("Backup failed: %s: %s", type(exc).__name__, str(exc)[:300])
        try:
            if counter % 60 == 0 and db.secret("google_tokens"):
                result = await google_health.sync()
                if result.get("errors"):
                    log.warning("Google sync partial: %s", "; ".join(result["errors"])[:500])
        except Exception as exc:
            log.warning("Google sync failed: %s: %s", type(exc).__name__, str(exc)[:300])
        try:
            if counter % 15 == 0:
                await asyncio.to_thread(refresh_bedtime)
            await asyncio.to_thread(bedtime_tick)
        except Exception as exc:
            log.warning("Bedtime reminder failed: %s: %s", type(exc).__name__, str(exc)[:300])
        counter += 1
        await asyncio.sleep(60)
