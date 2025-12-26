from telegram.ext import Updater, CommandHandler
from telegram import ChatMember
from datetime import time
import sqlite3
import logging
import os
import pytz

BOT_TOKEN = os.getenv("BOT_TOKEN")
IST = pytz.timezone("Asia/Kolkata")

logging.basicConfig(level=logging.INFO)

# ---------------- DATABASE ----------------
conn = sqlite3.connect("reminders.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER,
    type TEXT,
    hour INTEGER,
    minute INTEGER,
    day INTEGER,
    message TEXT
)
""")
conn.commit()

# ---------------- HELPERS ----------------
def is_admin(update, context):
    member = context.bot.get_chat_member(
        update.message.chat_id,
        update.message.from_user.id
    )
    return member.status in [ChatMember.ADMINISTRATOR, ChatMember.CREATOR]

def send_reminder(context):
    context.bot.send_message(
        chat_id=context.job.context["chat_id"],
        text=context.job.context["message"]
    )

# ---------------- COMMANDS ----------------
def start(update, context):
    update.message.reply_text(
        "Reminder Bot (IST)\n\n"
        "Admin Commands:\n"
        "/add_daily HH:MM Message\n"
        "/add_weekly DAY HH:MM Message\n"
        "/add_monthly DATE HH:MM Message\n"
        "/list\n"
        "/edit ID HH:MM New message\n"
        "/delete ID"
    )

def add_daily(update, context):
    if not is_admin(update, context):
        return update.message.reply_text("Admins only.")

    try:
        chat_id = update.message.chat_id
        hour, minute = map(int, context.args[0].split(":"))
        message = " ".join(context.args[1:])

        cursor.execute(
            "INSERT INTO reminders VALUES (NULL,?,?,?,?,?,?)",
            (chat_id, "daily", hour, minute, None, message)
        )
        conn.commit()

        context.job_queue.run_daily(
            send_reminder,
            time=time(hour, minute, tzinfo=IST),
            context={"chat_id": chat_id, "message": message}
        )

        update.message.reply_text("Daily reminder added.")
    except:
        update.message.reply_text("Usage: /add_daily HH:MM Message")

def add_weekly(update, context):
    if not is_admin(update, context):
        return update.message.reply_text("Admins only.")

    try:
        days = {
            "monday": 0, "tuesday": 1, "wednesday": 2,
            "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6
        }

        chat_id = update.message.chat_id
        weekday = days[context.args[0].lower()]
        hour, minute = map(int, context.args[1].split(":"))
        message = " ".join(context.args[2:])

        cursor.execute(
            "INSERT INTO reminders VALUES (NULL,?,?,?,?,?,?)",
            (chat_id, "weekly", hour, minute, weekday, message)
        )
        conn.commit()

        context.job_queue.run_daily(
            send_reminder,
            time=time(hour, minute, tzinfo=IST),
            days=(weekday,),
            context={"chat_id": chat_id, "message": message}
        )

        update.message.reply_text("Weekly reminder added.")
    except:
        update.message.reply_text("Usage: /add_weekly DAY HH:MM Message")

def add_monthly(update, context):
    if not is_admin(update, context):
        return update.message.reply_text("Admins only.")

    try:
        chat_id = update.message.chat_id
        day = int(context.args[0])
        hour, minute = map(int, context.args[1].split(":"))
        message = " ".join(context.args[2:])

        cursor.execute(
            "INSERT INTO reminders VALUES (NULL,?,?,?,?,?,?)",
            (chat_id, "monthly", hour, minute, day, message)
        )
        conn.commit()

        update.message.reply_text("Monthly reminder added.")
    except:
        update.message.reply_text("Usage: /add_monthly DATE HH:MM Message")

def list_reminders(update, context):
    cursor.execute(
        "SELECT id,type,hour,minute,day,message FROM reminders WHERE chat_id=?",
        (update.message.chat_id,)
    )
    rows = cursor.fetchall()

    if not rows:
        return update.message.reply_text("No reminders.")

    text = "Reminders:\n"
    for r in rows:
        text += f"{r[0]}. {r[1]} {r[2]:02d}:{r[3]:02d} - {r[5]}\n"

    update.message.reply_text(text)

def edit_reminder(update, context):
    if not is_admin(update, context):
        return update.message.reply_text("Admins only.")

    try:
        rid = int(context.args[0])
        hour, minute = map(int, context.args[1].split(":"))
        message = " ".join(context.args[2:])

        cursor.execute(
            "UPDATE reminders SET hour=?, minute=?, message=? WHERE id=?",
            (hour, minute, message, rid)
        )
        conn.commit()

        update.message.reply_text("Reminder updated. Restart bot to reschedule.")
    except:
        update.message.reply_text("Usage: /edit ID HH:MM New message")

def delete_reminder(update, context):
    if not is_admin(update, context):
        return update.message.reply_text("Admins only.")

    try:
        cursor.execute("DELETE FROM reminders WHERE id=?", (int(context.args[0]),))
        conn.commit()
        update.message.reply_text("Reminder deleted.")
    except:
        update.message.reply_text("Usage: /delete ID")

# ---------------- MAIN ----------------
def main():
    updater = Updater(BOT_TOKEN, use_context=True)
    dp = updater.dispatcher

    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(CommandHandler("add_daily", add_daily))
    dp.add_handler(CommandHandler("add_weekly", add_weekly))
    dp.add_handler(CommandHandler("add_monthly", add_monthly))
    dp.add_handler(CommandHandler("list", list_reminders))
    dp.add_handler(CommandHandler("edit", edit_reminder))
    dp.add_handler(CommandHandler("delete", delete_reminder))

    updater.start_polling()
    updater.idle()

if __name__ == "__main__":
    main()
