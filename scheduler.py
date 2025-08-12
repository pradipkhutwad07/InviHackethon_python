from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session, joinedload
from datetime import datetime, date, timedelta
import logging
import asyncio

from database import SessionLocal
from models import User, Item, UserSettings
from firebase_utils import send_fcm_notification

# Configure logging for APScheduler
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def send_expiring_item_notifications():
    """
    Scheduled job to find items expiring soon and send notifications to users.
    """
    logger.info("Running scheduled job: send_expiring_item_notifications")
    db = SessionLocal()

    try:
        today = date.today()
        loop = asyncio.get_running_loop()

        def sync_db_operations():
            # Load users with settings and items eagerly
            users = db.query(User).options(
                joinedload(User.settings),
                joinedload(User.items)
            ).all()

            for user in users:
                if user.settings and user.settings.push_notifications_enabled and user.settings.fcmToken:
                    reminder_days = user.settings.default_reminder_days
                    reminder_date = today + timedelta(days=reminder_days)

                    expiring_items = [
                        item for item in user.items
                        if item.expiry_date and today <= item.expiry_date <= reminder_date
                    ]

                    if expiring_items:
                        item_list_str = "\n".join(
                            f"- {item.name} (Expires: {item.expiry_date.strftime('%Y-%m-%d')})"
                            for item in expiring_items
                        )
                        notification_title = "Items Expiring Soon!"
                        notification_body = f"You have items expiring within {reminder_days} days:\n{item_list_str}"

                        send_fcm_notification(user.settings.fcmToken, notification_title, notification_body)
                        logger.info(f"Sent notification to user {user.email} for {len(expiring_items)} expiring items.")
                    else:
                        logger.debug(f"No items expiring soon for user {user.email}.")
                else:
                    logger.debug(f"Skipping notifications for user {user.email}: settings or token missing/disabled.")

        # Run sync DB ops in a separate thread to avoid blocking
        await loop.run_in_executor(None, sync_db_operations)

    except Exception as e:
        logger.error(f"Error in send_expiring_item_notifications job: {e}")
    finally:
        db.close()

    logger.info("Finished scheduled job: send_expiring_item_notifications")
