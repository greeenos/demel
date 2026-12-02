"""Background loop: daily database backup and the hourly Google Health sync."""
import asyncio
import logging
from datetime import datetime

from . import db

log = logging.getLogger("demel")


async def scheduler():
    from .google_health import sync
    counter = 0
    while True:
        try:
            day = datetime.now().date().isoformat()
            if db.get("backup_day") != day:
                await asyncio.to_thread(db.backup)
                db.put("backup_day", day)
            if counter % 60 == 0 and db.secret("google_tokens"):
                await sync()
        except Exception as exc:
            log.warning("Scheduled job failed: %s", type(exc).__name__)
        counter += 1
        await asyncio.sleep(60)
