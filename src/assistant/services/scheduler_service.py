import asyncio
import logging

from src.assistant.config import (
    AUTOMATIC_ALERTS_ENABLED,
    ALERT_CHECK_INTERVAL_MINUTES,
)
from src.assistant.services.alert_service import (
    scan_supply_chain_alerts,
    send_pending_alert_email,
)

logger = logging.getLogger(__name__)


async def automatic_alert_loop():
    if not AUTOMATIC_ALERTS_ENABLED:
        logger.info("Automatic alerts are disabled.")
        return

    interval = max(5, ALERT_CHECK_INTERVAL_MINUTES) * 60

    logger.info("CHAINIQ automatic alert scheduler started.")

    while True:
        try:
            await asyncio.to_thread(scan_supply_chain_alerts)
            await asyncio.to_thread(send_pending_alert_email)

        except asyncio.CancelledError:
            logger.info("Automatic alert scheduler stopped.")
            raise

        except Exception:
            logger.exception("Automatic alert check failed.")

        await asyncio.sleep(interval)