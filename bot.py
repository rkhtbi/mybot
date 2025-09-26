# bot.py
import os, csv, contextlib, requests
from datetime import datetime

from telegram import (
    Update, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, ContextTypes, filters
)

# ---------------- Env ----------------
BOT_TOKEN         = os.getenv("BOT_TOKEN", "").strip()
N8N_WEBHOOK_URL   = os.getenv("N8N_WEBHOOK_URL", "").strip()
EASY_MARRIAGE_URL = os.getenv("EASY_MARRIAGE_URL", "").strip()
GS_SPREADSHEET    = os.getenv("GS_SPREADSHEET", "TelegramBotData").strip()
GS_CREDENTIALS    = os.getenv("GS_CREDENTIALS_FILE", "service_account.json").strip()

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is missing.")

# --------------- Keyboards ---------------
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
     ["تشریفات عروسی"],
     ["⬅️ بازگشت"]],
    resize_keyboard=True
)

# --------------- Google Sheets ---------------
# ساخت اتصال به شیت‌ها (Users, Questions, Support)
# اگر به هر دلیل کرش کرد، ربات همچنان کار می‌کند ولی روی شیت نمی‌نویسد.
gs_client = None
users_ws = questions_ws = support_ws = None

def _now():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

def init_gs():
    """Initialize Google Sheets client & worksheets."""
    global gs_client, users_ws, questions_ws, support_ws
    try:
        import gspread
        from oauth2client.service_account import ServiceAccountCredentials

        scope = [
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = ServiceAccountCredentials.from_json_keyfile_name(GS_CREDENTIALS, scope)
        gs_client = gspread.authorize(creds)

        sh = (gs_client.open_by_key(GS_SPREADSHEET)
              if len(GS_SPREADSHEET) > 30 else gs_client.open(GS_SPREADSHEET))

        # سه شیت را اگر نبودند بساز
        def get_or_create(title, header):
            try:
                ws = sh.worksheet(title)
            except Exception:
                ws = sh.add_worksheet(title=title, rows=1000, cols=len(header))
                ws.append_row(header)
            # اگر ردیف اول هدر نبود، اضافه‌اش کن (ایمن)
            try:
                first = ws.row_values(1)
                if not first or first[0] != header[0]:
                    ws.insert_row(header, 1)
            except Exception:
                pass
            return ws

        users_ws     = get_or_create("Users",     ["ts_utc", "user_id", "name", "username", "phone_number"])
        questions_ws = get_or_create("Questions", ["ts_utc", "user_id", "name", "username", "message"])
        support_ws   = get_or_create("Support",   ["ts_utc", "user_id", "name", "username", "support_phone"])
    except Exception as e:
        print(f"[GS] Disabled (reason: {e})")
        gs_client = None

def gs_append(row, ws_name):
    """Append row to a worksheet safely."""
    try:
        if gs_client is None:
            return
        ws = {"Users": users_ws, "Questions": questions_ws, "Support": support_ws}[ws_name]
        ws.append_row(row)
    except Exception as e:
        print(f"[GS] append failed ({ws_name}): {e}")

# --------------- Handlers ---------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "سلام! برای ادامه لطفاً شماره موبایل خود را ارسال کنید:",
        reply_markup=CONTACT_KB
    )

async def menu_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("منوی اصلی:", reply_markup=MAIN_MENU_KB)

async def on_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c = update.message.contact
    u = update.effective_user

    # ثبت در شیت Users
    gs_append([_now(), u.id, u.full_name, u.username or "", c.phone_number], "Users")

    # اگر در حالت درخواست پشتیبانی منتظر شماره بودیم، همان‌جا به شیت Support هم ذخیره کن
    if context.user_data.get("awaiting_support_phone"):
        gs_append([_now(), u.id, u.full_name, u.username or "", c.phone_number], "Support")
        context.user_data.pop("awaiting_support_phone", None)
        await update.message.reply_text("✅ شماره شما برای پشتیبانی ثبت شد. همکاران تماس می‌گیرند.", reply_markup=MAIN_MENU_KB)
        return

    await update.message.reply_text("✅ شماره شما ثبت شد. از منوی زیر یکی را انتخاب کنید:", reply_markup=MAIN_MENU_KB)

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    u = update.effective_user

    # بازگشت
    if text in {"⬅️ بازگشت", "بازگشت"}:
        context.user_data.clear()
        await update.message.reply_text("منوی اصلی:", reply_markup=MAIN_MENU_KB)
        return

    # منوها
    if text == "طرح ازدواج آسان":
        await update.message.reply_text(f"اطلاعات طرح ازدواج آسان 👇\n{EASY_MARRIAGE_URL}", reply_markup=MAIN_MENU_KB)
        return

    if text == "پشتیبانی":
        context.user_data["awaiting_support_phone"] = True
        await update.message.reply_text(
            "لطفاً شماره تماس خود را ارسال کنید (یا از دکمه زیر استفاده کنید).",
            reply_markup=ReplyKeyboardMarkup([[KeyboardButton("ارسال شماره موبایل 📱", request_contact=True)], ["⬅️ بازگشت"]],
                                             resize_keyboard=True)
        )
        return

    if context.user_data.get("awaiting_support_phone"):
        # کاربر شماره را به صورت متن فرستاده
        gs_append([_now(), u.id, u.full_name, u.username or "", text], "Support")
        context.user_data.pop("awaiting_support_phone", None)
        await update.message.reply_text("✅ شماره شما برای پشتیبانی ثبت شد. همکاران تماس می‌گیرند.", reply_markup=MAIN_MENU_KB)
        return

    if text == "مشاوره تالار":
        await update.message.reply_text(
            "سوال خود را درباره تالار بنویسید تا ثبت شود (فارسی بنویسید).",
            reply_markup=ReplyKeyboardMarkup([["⬅️ بازگشت"]], resize_keyboard=True)
        )
        context.user_data["awaiting_question"] = True
        return

    if context.user_data.get("awaiting_question"):
        # ذخیره سوال فارسی در شیت Questions
        gs_append([_now(), u.id, u.full_name, u.username or "", text], "Questions")
        context.user_data.pop("awaiting_question", None)
        await update.message.reply_text("✅ سوال شما ثبت شد. به‌زودی با شما تماس می‌گیریم.", reply_markup=MAIN_MENU_KB)
        return

    if text == "قیمت تالار":
        await update.message.reply_text("منطقه را انتخاب کنید:", reply_markup=AREAS_KB)
        return

    if text in {"شرق", "غرب", "شمال", "جنوب", "مرکز", "احمدآباد", "شهریار", "گرمدره", "تشریفات عروسی"}:
        wait_msg = await update.message.reply_text("⏳ لطفاً صبر کنید...")
        reply_text = "❗️اتصال به n8n برقرار نشد."
        try:
            # نگاشت کلیدها به متن ارسالی برای n8n
            mapped = "مستوفی" if text == "احمدآباد" else ("تشریفات" if text == "تشریفات عروسی" else text)
            r = requests.post(
                N8N_WEBHOOK_URL,
                json={"event": "price_inquiry", "area": mapped, "user_id": u.id},
                timeout=30
            )
            reply_text = (r.text or "").strip()
            # تلگرام حداکثر 4096 کاراکتر
            reply_text = reply_text[:4096]
        except Exception as e:
            reply_text = f"❗️خطا در اتصال به n8n: {e}"

        with contextlib.suppress(Exception):
            await wait_msg.delete()
        await update.message.reply_text(reply_text, reply_markup=AREAS_KB, parse_mode="Markdown")
        return

    # هر متن دیگری را به عنوان «سوال عمومی» ذخیره کن
    gs_append([_now(), u.id, u.full_name, u.username or "", text], "Questions")
    await update.message.reply_text("✅ پیام شما ثبت شد.", reply_markup=MAIN_MENU_KB)

# --------------- Main ---------------
def main():
    # تلاش برای راه‌اندازی Google Sheets
    init_gs()

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("menu", menu_cmd))

    app.add_handler(MessageHandler(filters.CONTACT, on_contact))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))

    print("Bot started. Listening for updates...")
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)

if __name__ == "__main__":
    main()
