NumberPanel Telegram bot

Render settings:
- Runtime: Python 3
- Build Command: pip install -r requirements.txt
- Start Command: gunicorn main:app --bind 0.0.0.0:$PORT
- Environment variables:
  BOT_TOKEN = token from BotFather (secret)
  NP_API_KEY = fresh NumberPanel API key (secret)
  OWNER_ID = your Telegram numeric user ID
  WEBHOOK_URL = your Render service public URL, e.g. https://your-service.onrender.com

Important:
- Never put BOT_TOKEN or NP_API_KEY in GitHub files.
- Rotate any API key that was pasted into a chat or public place.
- API response formats may vary; this first version displays raw purchase/API responses.
- Render free web services may sleep when idle, so webhook replies can be delayed after inactivity.
