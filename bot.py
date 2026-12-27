import json, os, logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (Application, CommandHandler, MessageHandler, CallbackQueryHandler,
                           ContextTypes, filters)

logging.basicConfig(level=logging.INFO)

# ---- AYARLAR (bunları doldurun ya da .env / mühit dəyişəni kimi verin) ----
BOT_TOKEN = os.environ.get("BOT_TOKEN", "BURAYA_BOT_TOKEN")
ADMIN_CHAT_ID = int(os.environ.get("ADMIN_CHAT_ID", "0"))          # sizin Telegram ID-niz
M10_NUMBER = os.environ.get("M10_NUMBER", "+994 XX XXX XX XX")     # M10 nömrəniz
PRICE = os.environ.get("PRICE", "1.99 AZN")
SITE_URL = os.environ.get("SITE_URL", "https://istifadeciadi.github.io/repo-adi/")
ACCESS_CODE = os.environ.get("ACCESS_CODE", "VYRON2026")            # saytda istənəcək kod
DATA_FILE = "approved_users.json"
# ---------------------------------------------------------------------------

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {"approved": {}, "pending": {}}

def save_data(d):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)

WELCOME = (
    "👋 Salam! VYRON tətbiqinə xoş gəlmisən.\n\n"
    f"💳 Ödəniş: *{PRICE}*\n"
    f"📲 M10 nömrəsi: `{M10_NUMBER}`\n\n"
    "Ödənişi edəndən sonra, ödəniş ekranının *şəklini* (screenshot) birbaşa bura göndər. "
    "Mən onu yoxlanış üçün göndərəcəm, təsdiqlənən kimi sənə giriş linkini və kodunu göndərəcəyəm."
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    uid = str(update.effective_user.id)
    if uid in data["approved"]:
        await update.message.reply_text(
            f"✅ Artıq təsdiqlənmisən!\n\n🔗 Sayt: {SITE_URL}\n🔑 Giriş kodu: `{ACCESS_CODE}`",
            parse_mode="Markdown")
        return
    await update.message.reply_text(WELCOME, parse_mode="Markdown")

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    uid = str(user.id)
    data = load_data()

    if uid in data["approved"]:
        await update.message.reply_text("✅ Sən artıq təsdiqlənmisən, yenidən şəkil göndərməyə ehtiyac yoxdur.")
        return

    photo = update.message.photo[-1]
    data["pending"][uid] = {
        "name": user.full_name,
        "username": user.username or "-",
        "file_id": photo.file_id,
    }
    save_data(data)

    await update.message.reply_text("📩 Şəkil göndərildi, nəzərdən keçirilir. Təsdiqlənəndə sənə bildirəcəm.")

    caption = (f"🆕 Yeni ödəniş iddiası\n"
               f"Ad: {user.full_name}\n"
               f"Username: @{user.username or '-'}\n"
               f"Telegram ID: {uid}")
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Təsdiqlə", callback_data=f"approve:{uid}"),
        InlineKeyboardButton("❌ Rədd et", callback_data=f"reject:{uid}"),
    ]])
    if ADMIN_CHAT_ID:
        await context.bot.send_photo(chat_id=ADMIN_CHAT_ID, photo=photo.file_id,
                                      caption=caption, reply_markup=keyboard)
    else:
        logging.warning("ADMIN_CHAT_ID təyin olunmayıb, admin bildirişi göndərilmədi.")

async def handle_decision(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_CHAT_ID:
        await query.answer("Bu düymə yalnız admin üçündür.", show_alert=True)
        return

    action, uid = query.data.split(":")
    data = load_data()
    info = data["pending"].pop(uid, None)
    save_data(data)

    if not info:
        await query.edit_message_caption(caption=(query.message.caption or "") + "\n\n⚠️ Artıq həll edilib.")
        return

    if action == "approve":
        data = load_data()
        data["approved"][uid] = info
        save_data(data)
        await context.bot.send_message(
            chat_id=int(uid),
            text=f"✅ Ödənişin təsdiqləndi!\n\n🔗 Sayt: {SITE_URL}\n🔑 Giriş kodu: `{ACCESS_CODE}`",
            parse_mode="Markdown")
        await query.edit_message_caption(caption=(query.message.caption or "") + "\n\n✅ Təsdiqləndi")
    else:
        await context.bot.send_message(
            chat_id=int(uid),
            text="❌ Ödənişin təsdiqlənmədi. Zəhmət olmasa düzgün şəkli yenidən göndər, "
                 "yaxud bizimlə əlaqə saxla.")
        await query.edit_message_caption(caption=(query.message.caption or "") + "\n\n❌ Rədd edildi")

async def pending_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_CHAT_ID:
        return
    data = load_data()
    if not data["pending"]:
        await update.message.reply_text("Gözləyən sorğu yoxdur.")
        return
    lines = [f"{uid}: {v['name']} (@{v['username']})" for uid, v in data["pending"].items()]
    await update.message.reply_text("Gözləyənlər:\n" + "\n".join(lines))

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("pending", pending_cmd))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(CallbackQueryHandler(handle_decision))
    app.run_polling()

if __name__ == "__main__":
    main()
