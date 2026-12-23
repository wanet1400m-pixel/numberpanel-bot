import os
import logging
import requests
from flask import Flask, request
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("numberpanel-bot")

BOT_TOKEN = os.environ["BOT_TOKEN"]
NP_API_KEY = os.environ["NP_API_KEY"]
OWNER_ID = int(os.environ["OWNER_ID"])
BASE_URL = "https://numberpanel.tech/api"

app = Flask(__name__)
tg_app = Application.builder().token(BOT_TOKEN).build()

def api(method, path, **kwargs):
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {NP_API_KEY}"
    headers.setdefault("Accept", "application/json")
    r = requests.request(method, BASE_URL + path, headers=headers, timeout=25, **kwargs)
    r.raise_for_status()
    return r.json()

def owner_only(update: Update) -> bool:
    return bool(update.effective_user and update.effective_user.id == OWNER_ID)

async def deny(update: Update):
    if update.callback_query:
        await update.callback_query.answer("این ربات خصوصی است.", show_alert=True)
    elif update.effective_message:
        await update.effective_message.reply_text("این ربات خصوصی است و فقط مالک می‌تواند از آن استفاده کند.")

def menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🛍 خرید شماره", callback_data="buy"),
         InlineKeyboardButton("📋 سرویس‌ها", callback_data="services")],
        [InlineKeyboardButton("🌍 شماره‌های کشورهای موجود", callback_data="countries")],
        [InlineKeyboardButton("📱 شماره‌های فعال من", callback_data="numbers"),
         InlineKeyboardButton("📩 بررسی OTP", callback_data="otp")],
        [InlineKeyboardButton("♻️ آزاد کردن شماره", callback_data="release")]
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not owner_only(update):
        return await deny(update)
    await update.message.reply_text("ربات خصوصی NumberPanel آماده است.", reply_markup=menu())

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not owner_only(update):
        return await deny(update)
    await q.answer()
    action = q.data
    try:
        if action == "services":
            data = api("GET", "/services")
            rows = data.get("services", [])
            text = "سرویس‌های موجود:\n" + "\n".join(
                f"• {x.get('name','?')} — تعداد: {x.get('count','?')}" for x in rows[:80]
            )
            await q.message.reply_text(text or "سرویسی برنگشت.")
        elif action == "countries":
            context.user_data["step"] = "country_service"
            await q.message.reply_text("نام سرویس را دقیقاً وارد کن؛ مثلاً WhatsApp")
        elif action == "buy":
            context.user_data["step"] = "buy_service"
            await q.message.reply_text("نام سرویس را وارد کن؛ مثلاً WhatsApp")
        elif action == "numbers":
            data = api("GET", "/my_numbers")
            await q.message.reply_text("شماره‌های فعال:\n" + str(data)[:3500])
        elif action == "otp":
            data = api("GET", "/my_otps")
            await q.message.reply_text("تاریخچه OTPهای حساب:\n" + str(data)[:3500])
        elif action == "release":
            context.user_data["step"] = "release_number"
            await q.message.reply_text("شماره‌ای را که خودت از پنل خریده‌ای وارد کن:")
    except requests.HTTPError as e:
        body = e.response.text[:1200] if e.response is not None else str(e)
        await q.message.reply_text(f"خطای API:\n{body}")
    except Exception as e:
        log.exception("API error")
        await q.message.reply_text(f"خطا در ارتباط با سایت: {e}")

async def text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not owner_only(update):
        return await deny(update)
    step = context.user_data.get("step")
    value = (update.message.text or "").strip()
    try:
        if step == "buy_service":
            context.user_data["service"] = value
            context.user_data["step"] = "buy_country"
            data = api("GET", "/countries", params={"service": value})
            countries = data.get("countries", [])
            listing = "\n".join(f"• {c.get('name','?')} — تعداد: {c.get('count','?')}" for c in countries[:60])
            await update.message.reply_text("کشورهای موجود:\n" + (listing or "کشوری برنگشت.") + "\n\nحالا نام کشور دلخواه را دقیق وارد کن:")
        elif step == "buy_country":
            service = context.user_data.pop("service", None)
            context.user_data.pop("step", None)
            data = api("POST", "/request_number", json={"service": service, "country": value})
            await update.message.reply_text("پاسخ خرید شماره:\n" + str(data)[:3500], reply_markup=menu())
        elif step == "country_service":
            context.user_data.pop("step", None)
            data = api("GET", "/countries", params={"service": value})
            await update.message.reply_text("کشورهای موجود:\n" + str(data)[:3500], reply_markup=menu())
        elif step == "release_number":
            context.user_data.pop("step", None)
            data = api("POST", "/release_number", json={"number": value})
            await update.message.reply_text("پاسخ آزادسازی:\n" + str(data)[:2500], reply_markup=menu())
        else:
            await update.message.reply_text("از منوی ربات استفاده کن:", reply_markup=menu())
    except requests.HTTPError as e:
        body = e.response.text[:1200] if e.response is not None else str(e)
        await update.message.reply_text(f"خطای API:\n{body}", reply_markup=menu())
    except Exception as e:
        log.exception("Input/API error")
        await update.message.reply_text(f"خطا: {e}", reply_markup=menu())

async def setup():
    from telegram.ext import MessageHandler, filters
    tg_app.add_handler(CommandHandler("start", start))
    tg_app.add_handler(CallbackQueryHandler(buttons))
    tg_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_input))
    await tg_app.initialize()
    await tg_app.start()
    await tg_app.bot.set_webhook(url=os.environ["WEBHOOK_URL"].rstrip("/") + "/telegram")

@app.get("/")
def health():
    return "NumberPanel Telegram bot is running", 200

# A dedicated asyncio loop is shared by Telegram handlers and webhook requests.
import asyncio
import threading
_loop = asyncio.new_event_loop()

def _loop_runner():
    asyncio.set_event_loop(_loop)
    _loop.run_forever()

threading.Thread(target=_loop_runner, daemon=True).start()

def _schedule(coro):
    return asyncio.run_coroutine_threadsafe(coro, _loop)

_schedule(setup()).result(timeout=60)

@app.post("/telegram")
def telegram_webhook():
    update = Update.de_json(request.get_json(force=True), tg_app.bot)
    _schedule(tg_app.process_update(update)).result(timeout=50)
    return "ok", 200
