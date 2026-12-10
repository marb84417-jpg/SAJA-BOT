import os
import logging
from datetime import datetime, timezone
from html import escape

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from appwrite.client import Client
from appwrite.services.tables_db import TablesDB
from appwrite.id import ID
from appwrite.query import Query
from appwrite.exception import AppwriteException

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

ADMIN_ID = 7973973839
SUPPORT_URL = "https://t.me/i_thoq"
CATEGORY_NAMES = {
    "gifts": "🎁 هدايا تيليجرام",
    "collectibles": "💎 المقتنيات",
    "stars": "⭐ نجوم تيليجرام",
}

client = None
tables_db = None
DATABASE_ID = None
USERS_TABLE_ID = None
PRODUCTS_TABLE_ID = None


def is_admin(user_id):
    return user_id == ADMIN_ID


def row_value(row, key, default=None):
    """Read an Appwrite row field from either a dict or SDK model."""
    if isinstance(row, dict):
        if key == "$id":
            return row.get("$id", row.get("id", default))
        return row.get(key, default)
    if key == "$id":
        return getattr(row, "id", default)
    data = getattr(row, "data", None)
    if isinstance(data, dict):
        return data.get(key, default)
    return getattr(row, key, default)


def save_user(user):
    if not user or tables_db is None:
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
            table_id=USERS_TABLE_ID,
            row_id=str(user.id),
            data=data,
        )
        logging.info("تم تسجيل مستخدم جديد: %s", user.id)
    except AppwriteException as error:
        if error.code == 409:
            logging.info("المستخدم مسجل مسبقاً: %s", user.id)
        else:
            logging.error("خطأ Appwrite أثناء حفظ المستخدم: %s", error.message)
    except Exception:
        logging.exception("تعذر حفظ بيانات المستخدم")


def main_keyboard(user_id):
    keyboard = [
        [InlineKeyboardButton("🎁 هدايا تيليجرام", callback_data="section:gifts")],
        [InlineKeyboardButton("💎 المقتنيات", callback_data="section:collectibles")],
        [InlineKeyboardButton("⭐ نجوم تيليجرام", callback_data="section:stars")],
        [InlineKeyboardButton("📦 طلباتي", callback_data="orders")],
        [InlineKeyboardButton("💬 التواصل مع المطوّر", url=SUPPORT_URL)],
    ]
    if is_admin(user_id):
        keyboard.append([InlineKeyboardButton("⚙️ لوحة تحكم المطوّر", callback_data="admin:home")])
    return InlineKeyboardMarkup(keyboard)


def admin_keyboard():
    keyboard = [
        [InlineKeyboardButton("➕ إضافة هدية", callback_data="admin:add:gifts")],
        [InlineKeyboardButton("➕ إضافة مقتنى", callback_data="admin:add:collectibles")],
        [InlineKeyboardButton("➕ إضافة باقة نجوم", callback_data="admin:add:stars")],
        [InlineKeyboardButton("🛠️ إدارة المنتجات", callback_data="admin:manage")],
        [InlineKeyboardButton("📊 إحصائيات المنتجات", callback_data="admin:stats")],
        [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="home")],
    ]
    return InlineKeyboardMarkup(keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    save_user(update.effective_user)
    context.user_data.pop("new_product", None)
    context.user_data.pop("add_step", None)
    await update.message.reply_text(
        "أهلاً بك في متجر سجى SAJA 💜\n\nاختر القسم الذي تريده:",
        reply_markup=main_keyboard(update.effective_user.id),
    )


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("هذا القسم مخصص للإدارة فقط.")
        return
    context.user_data.pop("new_product", None)
    context.user_data.pop("add_step", None)
    await update.message.reply_text("⚙️ لوحة تحكم المطوّر", reply_markup=admin_keyboard())


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("new_product", None)
    context.user_data.pop("add_step", None)
    await update.message.reply_text("تم إلغاء العملية.", reply_markup=main_keyboard(update.effective_user.id))


async def show_section(query, category):
    title = CATEGORY_NAMES[category]
    result = tables_db.list_rows(
        database_id=DATABASE_ID,
        table_id=PRODUCTS_TABLE_ID,
        queries=[Query.limit(100)],
    )
    rows = result.rows if hasattr(result, "rows") else result.get("rows", [])
    rows = [
        row for row in rows
        if row_value(row, "category") == category
        and bool(row_value(row, "active", False))
    ]
    keyboard = []
    lines = [title, ""]

    for row in rows:
        product_name = str(row_value(row, "name", "منتج"))
        row_id = row_value(row, "$id")
        if row_id:
            keyboard.append([InlineKeyboardButton(product_name[:60], callback_data=f"product:{row_id}")])

    if not rows:
        lines.append("لا توجد منتجات متاحة في هذا القسم حالياً.")
    else:
        lines.append("اختر المنتج لعرض التفاصيل:")

    keyboard.append([InlineKeyboardButton("⬅️ رجوع للأقسام", callback_data="home")])
    await query.edit_message_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(keyboard))


async def show_product(query, row_id):
    row = tables_db.get_row(
        database_id=DATABASE_ID,
        table_id=PRODUCTS_TABLE_ID,
        row_id=row_id,
    )
    name = escape(str(row_value(row, "name", "منتج")))
    description = escape(str(row_value(row, "description", "لا توجد تفاصيل.")))
    price = escape(str(row_value(row, "price", "غير محدد")))
    category = row_value(row, "category", "gifts")
    if category not in CATEGORY_NAMES:
        category = "gifts"
    text = (
        f"{CATEGORY_NAMES[category]}\n\n"
        f"🎁 <b>{name}</b>\n"
        f"📝 {description}\n"
        f"💰 السعر: {price}\n\n"
        "للاستفسار عن التوفر وطريقة الطلب، تواصل مع المطوّر."
    )
    keyboard = [
        [InlineKeyboardButton("💬 التواصل مع المطوّر", url=SUPPORT_URL)],
        [InlineKeyboardButton("⬅️ رجوع للقسم", callback_data=f"section:{category}")],
        [InlineKeyboardButton("🏠 الرئيسية", callback_data="home")],
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML")


async def show_manage_products(query):
    result = tables_db.list_rows(
        database_id=DATABASE_ID,
        table_id=PRODUCTS_TABLE_ID,
        queries=[Query.limit(30)],
    )
    rows = result.rows if hasattr(result, "rows") else result.get("rows", [])
    keyboard = []
    for row in rows:
        row_id = row_value(row, "$id")
        name = str(row_value(row, "name", "منتج"))
        active = bool(row_value(row, "active", False))
        status = "🟢 ظاهر" if active else "⚪ مخفي"
        if row_id:
            keyboard.append([
                InlineKeyboardButton(
                    f"{status} | {name[:35]}",
                    callback_data=f"admin:toggle:{row_id}",
                )
            ])
    if not keyboard:
        message = "لا توجد منتجات مسجلة بعد. أضف منتجاً من لوحة التحكم."
    else:
        message = "🛠️ إدارة المنتجات\nاضغط على المنتج لتغيير ظهوره في المتجر."
    keyboard.append([InlineKeyboardButton("⬅️ لوحة التحكم", callback_data="admin:home")])
    await query.edit_message_text(message, reply_markup=InlineKeyboardMarkup(keyboard))


async def show_stats(query):
    result = tables_db.list_rows(
        database_id=DATABASE_ID,
        table_id=PRODUCTS_TABLE_ID,
        queries=[Query.limit(1)],
    )
    total = getattr(result, "total", None)
    if total is None and isinstance(result, dict):
        total = result.get("total", 0)
    await query.edit_message_text(
        f"📊 إحصائيات المتجر\n\nعدد المنتجات المسجلة: {total or 0}",
        reply_markup=admin_keyboard(),
    )


async def callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data or ""
    user_id = query.from_user.id

    if data.startswith("admin:") and not is_admin(user_id):
        await query.answer("هذا القسم مخصص للإدارة فقط.", show_alert=True)
        return

    await query.answer()

    if data == "home":
        context.user_data.pop("new_product", None)
        context.user_data.pop("add_step", None)
        await query.edit_message_text(
            "أهلاً بك في متجر سجى SAJA 💜\n\nاختر القسم الذي تريده:",
            reply_markup=main_keyboard(user_id),
        )
        return

    if data.startswith("section:"):
        category = data.split(":", 1)[1]
        if category not in CATEGORY_NAMES:
            return
        try:
            await show_section(query, category)
        except AppwriteException as error:
            logging.error("تعذر تحميل المنتجات: %s", error.message)
            await query.edit_message_text("تعذر تحميل المنتجات الآن. حاول مرة أخرى لاحقاً.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ الرئيسية", callback_data="home")]]))
        return

    if data.startswith("product:"):
        row_id = data.split(":", 1)[1]
        try:
            await show_product(query, row_id)
        except AppwriteException as error:
            logging.error("تعذر تحميل المنتج: %s", error.message)
            await query.edit_message_text("تعذر فتح تفاصيل هذا المنتج.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ الرئيسية", callback_data="home")]]))
        return

    if data == "orders":
        await query.edit_message_text(
            "📦 طلباتي\n\nسجل الطلبات وربطه بحالات الدفع والتسليم سيكون في المرحلة التالية بعد إنشاء جدول الطلبات في Appwrite.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ الرئيسية", callback_data="home")]]),
        )
        return

    if data == "admin:home":
        await query.edit_message_text("⚙️ لوحة تحكم المطوّر", reply_markup=admin_keyboard())
        return

    if data.startswith("admin:add:"):
        category = data.split(":", 2)[2]
        if category not in CATEGORY_NAMES:
            return
        context.user_data["new_product"] = {"category": category}
        context.user_data["add_step"] = "name"
        await query.edit_message_text(
            f"إضافة منتج إلى {CATEGORY_NAMES[category]}\n\nأرسل اسم المنتج.\n\nللإلغاء أرسل /cancel"
        )
        return

    if data == "admin:manage":
        try:
            await show_manage_products(query)
        except AppwriteException as error:
            logging.error("تعذر فتح إدارة المنتجات: %s", error.message)
            await query.edit_message_text("تعذر تحميل قائمة المنتجات. تحقق من صلاحيات Appwrite.", reply_markup=admin_keyboard())
        return

    if data.startswith("admin:toggle:"):
        row_id = data.split(":", 2)[2]
        try:
            row = tables_db.get_row(database_id=DATABASE_ID, table_id=PRODUCTS_TABLE_ID, row_id=row_id)
            current = bool(row_value(row, "active", False))
            tables_db.update_row(
                database_id=DATABASE_ID,
                table_id=PRODUCTS_TABLE_ID,
                row_id=row_id,
                data={"active": not current},
            )
            await show_manage_products(query)
        except AppwriteException as error:
            logging.error("تعذر تغيير حالة المنتج: %s", error.message)
            await query.edit_message_text("تعذر تحديث المنتج. حاول مرة أخرى.", reply_markup=admin_keyboard())
        return

    if data == "admin:stats":
        try:
            await show_stats(query)
        except AppwriteException as error:
            logging.error("تعذر عرض الإحصائيات: %s", error.message)
            await query.edit_message_text("تعذر تحميل الإحصائيات.", reply_markup=admin_keyboard())
        return


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return

    step = context.user_data.get("add_step")
    product = context.user_data.get("new_product")
    if not step or not product:
        return

    value = (update.message.text or "").strip()
    if not value:
        await update.message.reply_text("أرسل نصاً صحيحاً، أو /cancel للإلغاء.")
        return

    if step == "name":
        product["name"] = value[:255]
        context.user_data["add_step"] = "description"
        await update.message.reply_text("أرسل وصف المنتج.")
        return

    if step == "description":
        product["description"] = value[:2000]
        context.user_data["add_step"] = "price"
        await update.message.reply_text("أرسل السعر كما تريد عرضه للزبون.")
        return

    if step == "price":
        product["price"] = value[:100]
        context.user_data["add_step"] = "product_id"
        await update.message.reply_text("أرسل معرّف المنتج أو رابط التسليم. إذا لا يوجد، أرسل شرطة: -")
        return

    if step == "product_id":
        product["product_id"] = "" if value == "-" else value[:255]
        data = {
            "name": product["name"],
            "category": product["category"],
            "description": product["description"],
            "price": product["price"],
            "product_id": product["product_id"],
            "active": True,
        }
        try:
            tables_db.create_row(
                database_id=DATABASE_ID,
                table_id=PRODUCTS_TABLE_ID,
                row_id=ID.unique(),
                data=data,
            )
            category_name = CATEGORY_NAMES[product["category"]]
            context.user_data.pop("new_product", None)
            context.user_data.pop("add_step", None)
            await update.message.reply_text(
                f"✅ تمت إضافة المنتج إلى {category_name} وأصبح ظاهراً في المتجر.",
                reply_markup=admin_keyboard(),
            )
        except AppwriteException as error:
            logging.error("فشل حفظ المنتج في Appwrite: %s", error.message)
            await update.message.reply_text(
                "تعذر حفظ المنتج. تحقق من أعمدة جدول المنتجات وصلاحيات مفتاح Appwrite، ثم حاول مجدداً.\n"
                "لم يتم تأكيد الإضافة.",
                reply_markup=admin_keyboard(),
            )
            context.user_data.pop("new_product", None)
            context.user_data.pop("add_step", None)


def main():
    global client, tables_db, DATABASE_ID, USERS_TABLE_ID, PRODUCTS_TABLE_ID

    token = os.getenv("BOT_TOKEN")
    required = [
        "APPWRITE_ENDPOINT",
        "APPWRITE_PROJECT_ID",
        "APPWRITE_API_KEY",
        "APPWRITE_DATABASE_ID",
        "APPWRITE_TABLE_ID",
        "APPWRITE_PRODUCTS_TABLE_ID",
    ]
    missing = [name for name in required if not os.getenv(name)]
    if not token:
        raise RuntimeError("BOT_TOKEN غير موجود في GitHub Secrets")
    if missing:
        raise RuntimeError("إعدادات ناقصة: " + ", ".join(missing))

    DATABASE_ID = os.getenv("APPWRITE_DATABASE_ID")
    USERS_TABLE_ID = os.getenv("APPWRITE_TABLE_ID")
    PRODUCTS_TABLE_ID = os.getenv("APPWRITE_PRODUCTS_TABLE_ID")

    client = Client()
    client.set_endpoint(os.getenv("APPWRITE_ENDPOINT"))
    client.set_project(os.getenv("APPWRITE_PROJECT_ID"))
    client.set_key(os.getenv("APPWRITE_API_KEY"))
    tables_db = TablesDB(client)

    app = ApplicationBuilder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CallbackQueryHandler(callbacks))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logging.info("SAJA Bot is starting...")
    app.run_polling()


if __name__ == "__main__":
    main()

