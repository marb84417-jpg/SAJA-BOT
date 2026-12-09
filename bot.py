

import os
import logging
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

logging.basicConfig(level=logging.INFO)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
    if not token:
        raise RuntimeError("BOT_TOKEN is missing")

    app = ApplicationBuilder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))
    app.run_polling()

if __name__ == "__main__":
    main()
          
