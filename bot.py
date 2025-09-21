import os, requests, contextlib, csv
from datetime import datetime
from telegram import Update, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

BOT_TOKEN = os.getenv("BOT_TOKEN")
N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL")
EASY_MARRIAGE_URL = os.getenv("EASY_MARRIAGE_URL")

CONTACT_KB = ReplyKeyboardMarkup(
    [[KeyboardButton("ارسال شماره موبایل 📱", request_contact=True)]],
    resize_keyboard=True, one_time_keyboard=True
)

MAIN_MENU_KB = ReplyKeyboardMarkup(
    [["مشاوره تالار", "قیمت تالار"],
     ["طرح ازدواج آسان", "پشتیبانی"]],
    resize_keyboard=True
)

AREAS_KB = ReplyKeyboardMarkup(
    [["شرق", "غرب", "شمال"],
     ["جنوب", "مرکز"],
     ["احمدآباد", "شهریار", "گرمدره"],
     ["بازگشت ⬅️"]],
    resize_keyboard=True
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("سلام! لطفاً شماره موبایل خود را ارسال کنید:", reply_markup=CONTACT_KB)

async def on_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c = update.message.contact
    u = update.effective_user
    os.makedirs("data", exist_ok=True)
    with open("data/contacts.csv", "a", encoding="utf-8-sig", newline="") as f:
        import csv
        w = csv.writer(f)
        w.writerow([datetime.utcnow().isoformat(), u.id, u.full_name, u.username or "", c.phone_number])
    await update.message.reply_text("✅ شماره شما ثبت شد. از منوی زیر انتخاب کنید:", reply_markup=MAIN_MENU_KB)

async def menu_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("منوی اصلی:", reply_markup=MAIN_MENU_KB)

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    txt = (update.message.text or "").strip()
    if txt == "طرح ازدواج آسان":
        await update.message.reply_text(f"اطلاعات طرح ازدواج آسان 👇\n{EASY_MARRIAGE_URL}", reply_markup=MAIN_MENU_KB)
        return
    if txt == "قیمت تالار":
        await update.message.reply_text("منطقه را انتخاب کنید:", reply_markup=AREAS_KB)
        return
    if txt in {"شرق","غرب","شمال","جنوب","مرکز","احمدآباد","شهریار","گرمدره"}:
        wait_msg = await update.message.reply_text("⏳ لطفاً صبر کنید...")
        try:
            r = requests.post(N8N_WEBHOOK_URL, json={"event":"price_inquiry","area":txt,"user_id":update.effective_user.id}, timeout=30)
            reply_text = r.text[:4000]
        except Exception:
            reply_text = "اتصال به n8n برقرار نشد."
        with contextlib.suppress(Exception): await wait_msg.delete()
        await update.message.reply_text(reply_text, reply_markup=AREAS_KB, parse_mode='Markdown')
        return
    await update.message.reply_text("یکی از گزینه‌ها را انتخاب کنید.", reply_markup=MAIN_MENU_KB)

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("menu", menu_cmd))
    app.add_handler(MessageHandler(filters.CONTACT, on_contact))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.run_polling()

if __name__ == "__main__":
    main()
