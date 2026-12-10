
import os
import logging
from datetime import datetime, timezone

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

from appwrite.client import Client
from appwrite.services.tables_db import TablesDB
from appwrite.id import ID
from appwrite.exception import AppwriteException

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# إعداد Appwrite
client = Client()
client.set_endpoint(os.getenv("APPWRITE_ENDPOINT"))
client.set_project(os.getenv("APPWRITE_PROJECT_ID"))
client.set_key(os.getenv("APPWRITE_API_KEY"))

tables_db = TablesDB(client)

DATABASE_ID = os.getenv("APPWRITE_DATABASE_ID")
TABLE_ID = os.getenv("APPWRITE_TABLE_ID")


def save_user(user):
    if not user:
        return

    data = {
        "telegram_id": str(user.id),
        "username": user.username or "",
        "first_name": user.first_name or "",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    try:
        tables_db.create_row(
            database_id=DATABASE_ID,
            table_id=TABLE_ID,
            row_id=str(user.id),
            data=data,
        )
        logging.info("تم تسجيل مستخدم جديد: %s", user.id)

    except AppwriteException as error:
        if error.code == 409:
            logging.info("المستخدم مسجل مسبقاً: %s", user.id)
        else:
            logging.error("خطأ Appwrite: %s", error.message)

    except Exception:
        logging.exception("تعذر حفظ بيانات المستخدم")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    save_user(update.effective_user)

    keyboard = [
        [InlineKeyboardButton("🎁 هدايا تيليجرام", callback_data="gifts")],
        [InlineKeyboardButton("💎 المقتنيات", callback_data="collectibles")],
        [InlineKeyboardButton("⭐ نجوم تيليجرام", callback_data="stars")],
        [InlineKeyboardButton("📦 طلباتي", callback_data="orders")],
        [InlineKeyboardButton("📞 الدعم الفني", callback_data="support")],
    ]

    await update.message.reply_text(
        "أهلاً بك في متجر سجى SAJA 💜\n\nاختر القسم الذي تريده:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    sections = {
        "gifts": "🎁 قسم هدايا تيليجرام",
        "collectibles": "💎 قسم المقتنيات",
        "stars": "⭐ قسم نجوم تيليجرام",
        "orders": "📦 طلباتك",
        "support": "📞 الدعم الفني",
    }

    await query.edit_message_text(
        sections.get(query.data, "القسم غير متاح حالياً.")
        + "\n\nسيتم تجهيز هذا القسم قريباً."
    )


def main():
    token = os.getenv("BOT_TOKEN")

    required = [
        "APPWRITE_ENDPOINT",
        "APPWRITE_PROJECT_ID",
        "APPWRITE_API_KEY",
        "APPWRITE_DATABASE_ID",
        "APPWRITE_TABLE_ID",
    ]

    missing = [name for name in required if not os.getenv(name)]

    if not token:
        raise RuntimeError("BOT_TOKEN غير موجود")

    if missing:
        raise RuntimeError("إعدادات ناقصة: " + ", ".join(missing))

    app = ApplicationBuilder().token(token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))

    logging.info("SAJA Bot is starting...")
    app.run_polling()


if __name__ == "__main__":
    main()

          
