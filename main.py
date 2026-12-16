import asyncio
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from config import (
    ADMIN_IDS,
    BOT_TOKEN,
    SUMMARY_RECIPIENT_IDS,
    SUMMARY_TIME,
    TIMEZONE,
)
from database import (
    claim_summary_run,
    finish_summary_run,
    get_daily_messages,
    get_stats,
    init_db,
    mark_summary_recipient_sent,
    save_message,
    summary_recipient_already_sent,
)
from summarizer import SummaryError, generate_summary, provider_label

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
# httpx logs full Telegram API URLs at INFO level, including the bot token.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
TZ = ZoneInfo(TIMEZONE)

# Prevent a manual /summary and the automatic job from generating at the same
# time and unnecessarily using the free AI quota twice.
SUMMARY_LOCK = asyncio.Lock()


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def split_telegram_text(text, limit=3800):
    """Split long text for Telegram, preferring line boundaries."""
    if len(text) <= limit:
        return [text]

    parts = []
    current = ""

    for line in text.splitlines(keepends=True):
        while len(line) > limit:
            if current:
                parts.append(current.rstrip())
                current = ""
            parts.append(line[:limit].rstrip())
            line = line[limit:]

        if current and len(current) + len(line) > limit:
            parts.append(current.rstrip())
            current = line
        else:
            current += line

    if current.strip():
        parts.append(current.rstrip())
    return [part for part in parts if part.strip()]


async def send_long_text(send_function, text):
    for part in split_telegram_text(text):
        await send_function(part)


def get_today_rows(now=None):
    now = now or datetime.now(TZ)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return now, get_daily_messages(start.isoformat(), now.isoformat())


def build_raw_report(rows, now):
    lines = [f"နေ့စဉ်လုပ်ငန်းမှတ်တမ်း ({now.strftime('%Y-%m-%d')})", ""]
    for row in rows:
        time_text = row["message_time"][11:16]
        name = row["full_name"] or row["username"] or f"User {row['user_id']}"
        body = row["text"].strip()
        lines.append(f"• {time_text} | {name}: {body}")
    return "\n".join(lines)


async def build_summary_text(rows, now, provider=None, include_raw_fallback=True):
    date_text = now.strftime("%Y-%m-%d")
    label = provider_label(provider)
    if not rows:
        return f"နေ့စဉ်လုပ်ငန်းအနှစ်ချုပ် ({date_text})\n\nဒီနေ့ မှတ်တမ်းတင်ထားတဲ့ စာမရှိသေးပါ။"

    try:
        summary = await generate_summary(rows, date_text, provider=provider)
    except SummaryError as exc:
        logger.warning("AI summary failed for %s: %s", label, exc)
        if not include_raw_fallback:
            return (
                f"နေ့စဉ်လုပ်ငန်းအနှစ်ချုပ် ({date_text}) — {label}\n\n"
                "AI အနှစ်ချုပ် ထုတ်မရသေးပါ။\n"
                f"အကြောင်းရင်း: {exc}"
            )
        return (
            f"နေ့စဉ်လုပ်ငန်းအနှစ်ချုပ် ({date_text}) — {label}\n\n"
            "AI အနှစ်ချုပ် ထုတ်မရသေးပါ။ မူရင်းမှတ်တမ်းကို အောက်တွင် ပို့ထားပါတယ်။\n"
            f"အကြောင်းရင်း: {exc}\n\n"
            f"{build_raw_report(rows, now)}"
        )

    return (
        f"နေ့စဉ်လုပ်ငန်းအနှစ်ချုပ် ({date_text}) — {label}\n\n"
        f"{summary.strip()}"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "Construction AI Bot အလုပ်လုပ်နေပါပြီ။\n"
        "Group ထဲက လုပ်ငန်းစာများကို မှတ်တမ်းတင်ပေးပါမယ်။\n"
        "Site ကို ခွဲခြားသိရှိစေရန် စာထဲတွင် #SiteA၊ #SiteB စသည့် tag ထည့်ရေးပါ။"
    )


async def myid_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user:
        await update.effective_message.reply_text(f"သင့် Telegram User ID: {user.id}")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "အသုံးပြုနိုင်သော Command များ\n"
        "/start - Bot အခြေအနေ\n"
        "/help - အကူအညီ\n"
        "/summary - ယနေ့ AI အနှစ်ချုပ် (Admin သာ)\n"
        "/summary_groq - Groq ဖြင့် စမ်းသပ်အနှစ်ချုပ် (Admin သာ)\n"
        "/summary_gemini - Gemini ဖြင့် စမ်းသပ်အနှစ်ချုပ် (Admin သာ)\n"
        "/summary_compare - Groq နှင့် Gemini နှစ်ခုစလုံး နှိုင်းယှဉ်ရန် (Admin သာ)\n"
        "/report - ယနေ့ မူရင်းမှတ်တမ်း (Admin သာ)\n"
        "/stats - ယနေ့ စာအရေအတွက် (Admin သာ)\n\n"
        f"AI အနှစ်ချုပ်ကို နေ့တိုင်း {SUMMARY_TIME.strftime('%H:%M')} တွင် "
        "သတ်မှတ်ထားသူထံ အလိုအလျောက် ပို့ပေးပါမယ်။\n\n"
        "စာရေးပုံ ဥပမာ:\n"
        "#SiteA ဘိလပ်မြေ ၅၀ အိတ် လိုအပ်ပါတယ်။ မနက်ဖြန်မတိုင်မီ ပို့ပေးပါ။"
    )


async def handle_group_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user

    if not message or not chat or not user:
        return
    if chat.type not in ("group", "supergroup"):
        return
    if user.is_bot:
        return

    text_value = message.text or message.caption
    if not text_value:
        # Text and captions only. Media/document handling can be added later.
        return

    message_time = message.date.astimezone(TZ).isoformat()
    save_message(
        telegram_message_id=message.message_id,
        chat_id=chat.id,
        chat_title=chat.title or "",
        user_id=user.id,
        username=user.username or "",
        full_name=user.full_name or "",
        message_time=message_time,
        text=text_value,
    )
    logger.info("Saved group message chat=%s user=%s", chat.id, user.id)


async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user or not is_admin(user.id):
        await update.effective_message.reply_text("ဒီ Command ကို ခွင့်ပြုထားသူသာ အသုံးပြုနိုင်ပါတယ်။")
        return

    now, rows = get_today_rows()
    if not rows:
        await update.effective_message.reply_text("ဒီနေ့ မှတ်တမ်းတင်ထားတဲ့ စာမရှိသေးပါ။")
        return

    await send_long_text(update.effective_message.reply_text, build_raw_report(rows, now))


async def _summary_command(update, provider=None):
    user = update.effective_user
    if not user or not is_admin(user.id):
        await update.effective_message.reply_text("ဒီ Command ကို ခွင့်ပြုထားသူသာ အသုံးပြုနိုင်ပါတယ်။")
        return

    now, rows = get_today_rows()
    if not rows:
        await update.effective_message.reply_text("ဒီနေ့ မှတ်တမ်းတင်ထားတဲ့ စာမရှိသေးပါ။")
        return

    await update.effective_message.reply_text(
        f"{provider_label(provider)} အနှစ်ချုပ် ပြင်ဆင်နေပါတယ်။ ခဏစောင့်ပါ။"
    )
    async with SUMMARY_LOCK:
        # Re-read after waiting so a summary requested during another run uses
        # the newest messages available when generation actually starts.
        now, rows = get_today_rows()
        text = await build_summary_text(rows, now, provider=provider)
    await send_long_text(update.effective_message.reply_text, text)


async def summary_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _summary_command(update)


async def summary_groq_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _summary_command(update, provider="groq")


async def summary_gemini_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _summary_command(update, provider="gemini")


async def summary_compare_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    user = update.effective_user
    if not user or not is_admin(user.id):
        await update.effective_message.reply_text("ဒီ Command ကို ခွင့်ပြုထားသူသာ အသုံးပြုနိုင်ပါတယ်။")
        return

    now, rows = get_today_rows()
    if not rows:
        await update.effective_message.reply_text("ဒီနေ့ မှတ်တမ်းတင်ထားတဲ့ စာမရှိသေးပါ။")
        return

    await update.effective_message.reply_text(
        "Groq နှင့် Gemini နှစ်ခုစလုံးဖြင့် အနှစ်ချုပ် ပြင်ဆင်နေပါတယ်။ ခဏစောင့်ပါ။"
    )
    async with SUMMARY_LOCK:
        # Use one snapshot for both providers so the comparison is fair.
        now, rows = get_today_rows()
        texts = []
        for provider in ("groq", "gemini"):
            texts.append(
                await build_summary_text(
                    rows,
                    now,
                    provider=provider,
                    include_raw_fallback=False,
                )
            )

    for text in texts:
        await send_long_text(update.effective_message.reply_text, text)


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user or not is_admin(user.id):
        await update.effective_message.reply_text("ဒီ Command ကို ခွင့်ပြုထားသူသာ အသုံးပြုနိုင်ပါတယ်။")
        return

    now = datetime.now(TZ)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    total, people = get_stats(start.isoformat(), now.isoformat())
    await update.effective_message.reply_text(
        f"ယနေ့စာရင်း\nစုစုပေါင်းစာ: {total} ခု\nပါဝင်သူ: {people} ဦး"
    )


async def automatic_summary_job(context: ContextTypes.DEFAULT_TYPE):
    now = datetime.now(TZ)
    if now.time() < SUMMARY_TIME:
        return

    if not SUMMARY_RECIPIENT_IDS:
        logger.error(
            "Automatic summary skipped: SUMMARY_RECIPIENT_IDS and ADMIN_IDS are empty"
        )
        return

    summary_date = now.strftime("%Y-%m-%d")
    retry_before = now - timedelta(minutes=15)
    if not claim_summary_run(
        summary_date,
        now.isoformat(),
        retry_before.isoformat(),
        max_attempts=3,
    ):
        return

    try:
        async with SUMMARY_LOCK:
            now, rows = get_today_rows()
            text = await build_summary_text(rows, now)

        failures = []
        for recipient_id in SUMMARY_RECIPIENT_IDS:
            if summary_recipient_already_sent(summary_date, recipient_id):
                continue
            try:
                await send_long_text(
                    lambda part, chat_id=recipient_id: context.bot.send_message(
                        chat_id=chat_id,
                        text=part,
                    ),
                    text,
                )
                mark_summary_recipient_sent(
                    summary_date,
                    recipient_id,
                    datetime.now(TZ).isoformat(),
                )
            except Exception as exc:  # Telegram/network errors vary by version.
                failures.append(f"{recipient_id}: {exc.__class__.__name__}")
                logger.exception("Automatic summary delivery failed for %s", recipient_id)

        if failures:
            finish_summary_run(
                summary_date,
                success=False,
                now_iso=datetime.now(TZ).isoformat(),
                error="; ".join(failures),
            )
        else:
            finish_summary_run(
                summary_date,
                success=True,
                now_iso=datetime.now(TZ).isoformat(),
            )
            logger.info("Automatic daily summary sent for %s", summary_date)
    except Exception as exc:
        logger.exception("Automatic daily summary failed")
        finish_summary_run(
            summary_date,
            success=False,
            now_iso=datetime.now(TZ).isoformat(),
            error=f"{exc.__class__.__name__}: {exc}",
        )


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN မတွေ့ပါ။ Cloud Server Environment Variables ကို စစ်ဆေးပါ။")

    init_db()
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("myid", myid_command))
    app.add_handler(CommandHandler("summary", summary_command))
    app.add_handler(CommandHandler("summary_groq", summary_groq_command))
    app.add_handler(CommandHandler("summary_gemini", summary_gemini_command))
    app.add_handler(CommandHandler("summary_compare", summary_compare_command))
    app.add_handler(CommandHandler("report", report_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_group_message))
    app.add_handler(MessageHandler(filters.CaptionRegex(r".+"), handle_group_message))
    # Edited group messages update the stored text through the existing upsert.
    app.add_handler(
        MessageHandler(
            filters.UpdateType.EDITED_MESSAGE & (filters.TEXT | filters.CAPTION),
            handle_group_message,
        )
    )

    if app.job_queue is None:
        raise RuntimeError(
            "JobQueue is unavailable. Install python-telegram-bot[job-queue]."
        )
    # Checking every minute also lets a bot restarted after 16:00 send that
    # day's summary instead of waiting until the next day.
    app.job_queue.run_repeating(
        automatic_summary_job,
        interval=60,
        first=10,
        name="automatic-daily-summary",
    )

    logger.info(
        "Construction AI Bot started; automatic summary at %s %s",
        SUMMARY_TIME.strftime("%H:%M"),
        TIMEZONE,
    )
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
