import logging
from datetime import datetime, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.memory import MemoryJobStore

scheduler = AsyncIOScheduler(jobstores={"default": MemoryJobStore()})

logger = logging.getLogger(__name__)


async def send_reminder(bot, user_id: int, time: str):
    try:
        await bot.send_message(
            user_id,
            f"⏰ <b>Напоминание!</b>\n\n"
            f"Напоминаем, что вы записаны на маникюр завтра в <b>{time}</b>.\n"
            f"Ждём вас! 💅",
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"Не удалось отправить напоминание пользователю {user_id}: {e}")


def schedule_reminder(bot, user_id: int, date: str, time: str, job_id: str):
    try:
        visit_dt = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
        remind_dt = visit_dt - timedelta(hours=24)
        now = datetime.now()

        if remind_dt <= now:
            logger.info(f"Напоминание для {user_id} не создано — менее 24 часов до визита")
            return False

        scheduler.add_job(
            send_reminder,
            trigger="date",
            run_date=remind_dt,
            args=[bot, user_id, time],
            id=job_id,
            replace_existing=True
        )
        logger.info(f"Напоминание запланировано для {user_id} на {remind_dt}")
        return True
    except Exception as e:
        logger.error(f"Ошибка планирования напоминания: {e}")
        return False


def cancel_reminder(job_id: str):
    try:
        if scheduler.get_job(job_id):
            scheduler.remove_job(job_id)
            logger.info(f"Напоминание {job_id} отменено")
    except Exception as e:
        logger.error(f"Ошибка отмены напоминания {job_id}: {e}")


async def restore_reminders(bot):
    from database.db import get_all_bookings_for_reminder
    bookings = await get_all_bookings_for_reminder()
    for b in bookings:
        if b.get("reminder_job_id"):
            schedule_reminder(bot, b["user_id"], b["date"], b["time"], b["reminder_job_id"])
    logger.info(f"Восстановлено напоминаний: {len(bookings)}")
