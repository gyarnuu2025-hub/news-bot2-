import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler, ContextTypes, filters
)

from config import BOT_TOKEN, ADMIN_IDS, TIMEZONE
from database import init_db, save_message, get_daily_messages, get_stats

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)
# httpx logs full Telegram API URLs at INFO level, including the bot token.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
TZ = ZoneInfo(TIMEZONE)


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Construction AI Bot အလုပ်လုပ်နေပါပြီ။\n"
        "Group ထဲက လုပ်ငန်းစာများကို မှတ်တမ်းတင်ပေးပါမယ်။\n"
        "Site ကို ခွဲခြားသိရှိစေရန် စာထဲတွင် #SiteA၊ #SiteB စသည့် tag ထည့်ရေးပါ။"
    )


async def myid_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user:
        await update.effective_message.reply_text(f"သင့် Telegram User ID: {user.id}")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "အသုံးပြုနိုင်သော Command များ\n"
        "/start - Bot အခြေအနေ\n"
        "/help - အကူအညီ\n"
        "/report - ယနေ့ မှတ်တမ်းအနှစ်ချုပ် (Admin သာ)\n"
        "/stats - ယနေ့ စာအရေအတွက် (Admin သာ)\n\n"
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
        # Phase 1 records text and captions only. Media/document handling can be added later.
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
        text=text_value
    )
    logger.info("Saved group message chat=%s user=%s", chat.id, user.id)


async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user or not is_admin(user.id):
        await update.effective_message.reply_text("ဒီ Command ကို ခွင့်ပြုထားသူသာ အသုံးပြုနိုင်ပါတယ်။")
        return

    now = datetime.now(TZ)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    rows = get_daily_messages(start.isoformat(), now.isoformat())

    if not rows:
        await update.effective_message.reply_text("ဒီနေ့ မှတ်တမ်းတင်ထားတဲ့ စာမရှိသေးပါ။")
        return

    # Phase 1: safe chronological digest. AI classification/summary will be added in Phase 2.
    lines = [f"နေ့စဉ်လုပ်ငန်းမှတ်တမ်း ({now.strftime('%Y-%m-%d')})", ""]
    for row in rows[:35]:
        time_text = row["message_time"][11:16]
        name = row["full_name"] or row["username"] or f"User {row['user_id']}"
        body = row["text"].replace("\n", " ").strip()
        if len(body) > 220:
            body = body[:217] + "..."
        lines.append(f"• {time_text} | {name}: {body}")

    if len(rows) > 35:
        lines.append(f"\nကျန်ရှိသောစာ {len(rows) - 35} ခုကို Database တွင် သိမ်းဆည်းထားသည်။")

    output = "\n".join(lines)
    # Telegram message limit is 4096 characters; split conservatively.
    for i in range(0, len(output), 3800):
        await update.effective_message.reply_text(output[i:i + 3800])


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


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN မတွေ့ပါ။ Cloud Server Environment Variables ကို စစ်ဆေးပါ။")

    init_db()
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("myid", myid_command))
    app.add_handler(CommandHandler("report", report_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_group_message))
    app.add_handler(MessageHandler(filters.CaptionRegex(r".+") , handle_group_message))

    logger.info("Construction AI Bot started")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
