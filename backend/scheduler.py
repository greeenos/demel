"""Background loop: daily database backup and the hourly Google Health sync."""
import asyncio
import logging
from datetime import datetime

from . import db

log = logging.getLogger("demel")


async def scheduler():
    from . import google_health
    counter = 0
    while True:
        # Two separate jobs: a failing backup (full disk) must not stop the Google sync, and the other way round.
        try:
            day = datetime.now().date().isoformat()
            if db.get("backup_day") != day:
                await asyncio.to_thread(db.backup)
                db.put("backup_day", day)
        except Exception as exc:
            log.warning("Backup failed: %s", type(exc).__name__)
        try:
            if counter % 60 == 0 and db.secret("google_tokens"):
                await google_health.sync()
        except Exception as exc:
            log.warning("Google sync failed: %s", type(exc).__name__)
        counter += 1
        await asyncio.sleep(60)
