"""
Sharayia Stocks - Telegram Bot
Vercel Serverless Function
"""

import os
import json
import base64
import requests
from datetime import datetime
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs

from google.oauth2 import service_account
from googleapiclient.discovery import build


# ============================================================
# الإعدادات (من Vercel Environment Variables)
# ============================================================
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
DRIVE_FOLDER_ID = os.environ.get("DRIVE_FOLDER_ID", "")
GDRIVE_CREDENTIALS = os.environ.get("GDRIVE_CREDENTIALS_JSON", "")
GH_PAT = os.environ.get("GH_PAT", "")
GH_REPO = os.environ.get("GH_REPO", "Mojake0078/sharayia-stocks")
GH_WORKFLOW = os.environ.get("GH_WORKFLOW", "daily_update.yml")

TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"


# ============================================================
# Google Drive
# ============================================================
_data_cache = {"data": None, "time": None}

def get_drive_service():
    """يربط Google Drive"""
    try:
        creds_dict = json.loads(GDRIVE_CREDENTIALS)
    except Exception as e:
        print(f"⚠️ Credentials parse error: {e}")
        return None

    creds = service_account.Credentials.from_service_account_info(
        creds_dict,
        scopes=["https://www.googleapis.com/auth/drive.readonly"]
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def get_bot_data():
    """يقرأ bot_data.json من Drive (مع cache 5 دقايق)"""
    # Cache
    if _data_cache["data"] and _data_cache["time"]:
        delta = (datetime.now() - _data_cache["time"]).total_seconds()
        if delta < 300:
            return _data_cache["data"]

    try:
        service = get_drive_service()
        if not service:
            return None

        # البحث عن الملف
        query = f"name='bot_data.json' and '{DRIVE_FOLDER_ID}' in parents and trashed=false"
        results = service.files().list(
            q=query,
            fields="files(id, modifiedTime)"
        ).execute()

        files = results.get("files", [])
        if not files:
            print("⚠️ bot_data.json not found")
            return None

        file_id = files[0]["id"]
        content = service.files().get_media(fileId=file_id).execute()
        data = json.loads(content.decode("utf-8"))

        # Cache
        _data_cache["data"] = data
        _data_cache["time"] = datetime.now()
        return data

    except Exception as e:
        print(f"❌ Get data error: {e}")
        return None


# ============================================================
# Telegram API
# ============================================================
def send_message(chat_id, text, parse_mode="Markdown"):
    """يبعت رسالة تلجرام"""
    try:
        r = requests.post(
            f"{TELEGRAM_API}/sendMessage",
            data={
                "chat_id": chat_id,
                "text": text[:4096],
                "parse_mode": parse_mode,
                "disable_web_page_preview": True,
            },
            timeout=15
        )
        return r.status_code == 200
    except Exception as e:
        print(f"⚠️ Send error: {e}")
        return False


def escape_md(text):
    """يحمي الرموز الخاصة في Markdown"""
    if text is None:
        return "—"
    chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    text = str(text)
    for c in chars:
        text = text.replace(c, f"\\{c}")
    return text


# ============================================================
# Trigger GitHub Update
# ============================================================
def trigger_update(chat_id):
    """يشغّل GitHub Action"""
    url = f"https://api.github.com/repos/{GH_REPO}/actions/workflows/{GH_WORKFLOW}/dispatches"
    headers = {
        "Authorization": f"token {GH_PAT}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    payload = {"ref": "main"}

    try:
        r = requests.post(url, headers=headers, json=payload, timeout=15)
        if r.status_code == 204:
            send_message(chat_id,
                "🔄 *تم بدء التحديث*\n\n"
                "⏳ استنى ~7 دقايق\n"
                "📱 هيتم إرسال التقرير تلقائيًا على تلجرام"
            )
            return True
        else:
            send_message(chat_id, f"❌ فشل التحديث: {r.status_code}")
            return False
    except Exception as e:
        send_message(chat_id, f"❌ خطأ: {escape_md(str(e))}")
        return False


# ============================================================
# Helper: البحث عن سهم
# ============================================================
def find_stock(data, code):
    """يبحث عن سهم بالرمز"""
    code = code.upper().strip()
    for stock in data.get("stocks", []):
        if str(stock.get("الرمز", "")).upper() == code:
            return stock
    return None


# ============================================================
# الأوامر
# ============================================================
def cmd_start(chat_id):
    send_message(chat_id,
        "👋 *أهلاً بك في Sharayia Stocks Bot!*\n\n"
        "🎯 تحليل الأسهم الشرعية في البورصة المصرية\n"
        "📊 84 سهم × 6 مصادر شرعية\n"
        "📈 مؤشرات فنية متقدمة\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "📖 اكتب `/help` لعرض كل الأوامر\n"
        "🔍 مثال: `/search BIOC`"
    )


def cmd_help(chat_id):
    send_message(chat_id,
        "🤖 *Sharayia Stocks — المساعدة*\n\n"
        "━━━ 📊 *البحث والتحليل* ━━━\n"
        "🔍 `/search CODE` — بحث شامل\n"
        "💰 `/price CODE` — السعر + المؤشرات\n"
        "📈 `/stock CODE` — تفاصيل كاملة\n"
        "📊 `/tech CODE` — المؤشرات الفنية\n"
        "📦 `/volume CODE` — الفوليوم\n"
        "🏭 `/sector NAME` — أسهم قطاع\n\n"
        "━━━ 🎯 *الفرص* ━━━\n"
        "✨ `/pure` — الأسهم النقية (6/6)\n"
        "🟢 `/opportunities` — فرص ممتازة\n"
        "🔴 `/warnings` — تحذيرات مقاومة\n"
        "🏆 `/top` — أفضل 10 R/R\n\n"
        "━━━ 📈 *عام* ━━━\n"
        "📊 `/stats` — إحصائيات السوق\n"
        "🔄 `/update` — تحديث فوري\n"
        "ℹ️ `/about` — عن المشروع\n\n"
        "━━━ 💡 *أمثلة* ━━━\n"
        "`/search BIOC`\n"
        "`/price KRDI`\n"
        "`/sector أدوية`"
    )


def cmd_search(chat_id, code):
    data = get_bot_data()
    if not data:
        send_message(chat_id, "❌ لا توجد بيانات متاحة")
        return

    stock = find_stock(data, code)
    if not stock:
        send_message(chat_id, f"❌ لم يتم العثور على: `{escape_md(code)}`")
        return

    sources = str(stock.get("المصادر المتفقة", "")).split(" ، ")
    count = stock.get("عدد المصادر الخضراء", 0)
    refused = 6 - int(count) if count else 0

    sources_list = "\n".join([f"• {escape_md(s)}" for s in sources if s]) if sources else "• —"

    msg = (
        f"🔍 *نتيجة البحث: {escape_md(stock.get('الرمز', ''))}*\n\n"
        f"📊 *الاسم:* {escape_md(stock.get('اسم السهم', ''))}\n"
        f"🏭 *القطاع:* {escape_md(stock.get('التصنيف', ''))}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"✨ *المصادر:* {count}/6\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"✅ *المتفقة ({count}):*\n{sources_list}\n\n"
        f"❌ *الرافضة:* {refused}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 *السعر:* {escape_md(stock.get('السعر_المعتمد', '—'))}\n"
        f"🎯 *الإشارة:* {escape_md(stock.get('الإشارة', '—'))}\n"
        f"📈 *R/R:* {escape_md(stock.get('R/R', '—'))}"
    )
    send_message(chat_id, msg)


def cmd_price(chat_id, code):
    data = get_bot_data()
    if not data:
        send_message(chat_id, "❌ لا توجد بيانات")
        return

    stock = find_stock(data, code)
    if not stock:
        send_message(chat_id, f"❌ لم يتم العثور على: `{escape_md(code)}`")
        return

    rsi = stock.get("RSI", "—")
    rsi_status = stock.get("RSI_حالة", "—")
    macd = stock.get("MACD_حالة", "—")
    stoch = stock.get("Stochastic", "—")

    msg = (
        f"💰 *أسعار: {escape_md(stock.get('الرمز', ''))}*\n\n"
        f"📊 *{escape_md(stock.get('اسم السهم', ''))}*\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"💵 *السعر المعتمد:* {escape_md(stock.get('السعر_المعتمد', '—'))}\n"
        f"🔒 *الثقة:* {escape_md(stock.get('مستوى_الثقة', '—'))}\n"
        f"📌 *المصدر:* {escape_md(stock.get('المصدر_المعتمد', '—'))}\n"
        f"📅 *آخر تحديث:* {escape_md(stock.get('آخر_تحديث_EGXBot', '—'))}\n"
        f"⏱️ *عمر السعر:* {escape_md(stock.get('عمر_السعر_ساعات', '—'))} ساعة\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📊 *المصادر:*\n"
        f"├─ EGXBot:  {escape_md(stock.get('السعر_EGXBot', '—'))}\n"
        f"└─ Mubasher: {escape_md(stock.get('السعر_Mubasher', '—'))}\n\n"
        f"━━━ 📦 *الفوليوم* ━━━\n"
        f"🔊 الحجم: {escape_md(stock.get('حجم_التداول', '—'))}\n"
        f"💵 القيمة السوقية: {escape_md(stock.get('القيمة_السوقية', '—'))}\n\n"
        f"━━━ 📊 *المؤشرات* ━━━\n"
        f"📈 الاتجاه: {escape_md(stock.get('الاتجاه', '—'))}\n"
        f"⚡ RSI: {rsi} ({escape_md(rsi_status)})\n"
        f"📊 MACD: {escape_md(macd)}\n"
        f"🎯 Stochastic: {stoch}\n\n"
        f"━━━ 🎯 *التحليل* ━━━\n"
        f"🎯 الإشارة: {escape_md(stock.get('الإشارة', '—'))}\n"
        f"📈 R/R: {escape_md(stock.get('R/R', '—'))}\n"
        f"⭐ التقييم: {escape_md(stock.get('التقييم_الفني', '—'))}/100"
    )
    send_message(chat_id, msg)


def cmd_stock(chat_id, code):
    data = get_bot_data()
    if not data:
        send_message(chat_id, "❌ لا توجد بيانات")
        return

    stock = find_stock(data, code)
    if not stock:
        send_message(chat_id, f"❌ لم يتم العثور على: `{escape_md(code)}`")
        return

    sources = str(stock.get("المصادر المتفقة", "")).split(" ، ")
    count = stock.get("عدد المصادر الخضراء", 0)
    sources_list = "\n".join([f"• {escape_md(s)}" for s in sources if s])

    msg = (
        f"📈 *{escape_md(stock.get('الرمز', ''))} — تفاصيل كاملة*\n\n"
        f"🏢 *{escape_md(stock.get('اسم السهم', ''))}*\n"
        f"🏭 القطاع: {escape_md(stock.get('التصنيف', ''))}\n\n"
        f"━━━ 💰 *الأسعار* ━━━\n"
        f"💵 السعر: {escape_md(stock.get('السعر_المعتمد', '—'))}\n"
        f"🔒 الثقة: {escape_md(stock.get('مستوى_الثقة', '—'))}\n"
        f"📅 آخر تحديث: {escape_md(stock.get('آخر_تحديث_EGXBot', '—'))}\n\n"
        f"━━━ 📦 *الفوليوم* ━━━\n"
        f"🔊 الحجم: {escape_md(stock.get('حجم_التداول', '—'))}\n"
        f"💵 القيمة السوقية: {escape_md(stock.get('القيمة_السوقية', '—'))}\n\n"
        f"━━━ 📊 *المؤشرات* ━━━\n"
        f"📈 الاتجاه: {escape_md(stock.get('الاتجاه', '—'))}\n"
        f"⚡ RSI: {escape_md(stock.get('RSI', '—'))} ({escape_md(stock.get('RSI_حالة', '—'))})\n"
        f"📊 MACD: {escape_md(stock.get('MACD_حالة', '—'))}\n"
        f"🎯 Stochastic: {escape_md(stock.get('Stochastic', '—'))}\n\n"
        f"━━━ 📐 *الدعوم والمقاومات* ━━━\n"
        f"🔻 دعم 1: {escape_md(stock.get('الدعم الأول', '—'))}\n"
        f"🔺 مقاومة 1: {escape_md(stock.get('المقاومة الأولى', '—'))}\n"
        f"📊 % للدعم: {escape_md(stock.get('% للدعم 1', '—'))}%\n"
        f"📊 % للمقاومة: {escape_md(stock.get('% للمقاومة 1', '—'))}%\n"
        f"📈 R/R: {escape_md(stock.get('R/R', '—'))}\n\n"
        f"━━━ 🎯 *التحليل* ━━━\n"
        f"🎯 الإشارة: {escape_md(stock.get('الإشارة', '—'))}\n"
        f"⭐ التقييم: {escape_md(stock.get('التقييم_الفني', '—'))}/100\n"
        f"📊 % التغير: {escape_md(stock.get('% التغير_EGXBot', '—'))}%\n\n"
        f"━━━ ✨ *الشرعية* ━━━\n"
        f"📊 المصادر: {count}/6\n"
        f"{sources_list}\n\n"
        f"━━━ 💼 *المالية* ━━━\n"
        f"P/E: {escape_md(stock.get('مكرر_الربحية', '—'))}\n"
        f"EPS: {escape_md(stock.get('ربحية_السهم', '—'))}\n"
        f"عائد التوزيع: {escape_md(stock.get('عائد_التوزيع', '—'))}%"
    )
    send_message(chat_id, msg)


def cmd_tech(chat_id, code):
    data = get_bot_data()
    if not data:
        send_message(chat_id, "❌ لا توجد بيانات")
        return

    stock = find_stock(data, code)
    if not stock:
        send_message(chat_id, f"❌ لم يتم العثور على: `{escape_md(code)}`")
        return

    msg = (
        f"📊 *{escape_md(stock.get('الرمز', ''))} — المؤشرات الفنية*\n\n"
        f"━━━ 📈 *المتوسطات* ━━━\n"
        f"MA 20: {escape_md(stock.get('MA_20', '—'))} ({escape_md(stock.get('MA_20_diff', '—'))}%)\n"
        f"MA 50: {escape_md(stock.get('MA_50', '—'))} ({escape_md(stock.get('MA_50_diff', '—'))}%)\n"
        f"MA 200: {escape_md(stock.get('MA_200', '—'))} ({escape_md(stock.get('MA_200_diff', '—'))}%)\n\n"
        f"🎯 الاتجاه: {escape_md(stock.get('الاتجاه', '—'))}\n\n"
        f"━━━ ⚡ *RSI* ━━━\n"
        f"القيمة: {escape_md(stock.get('RSI', '—'))}\n"
        f"الحالة: {escape_md(stock.get('RSI_حالة', '—'))}\n\n"
        f"━━━ 📊 *MACD* ━━━\n"
        f"MACD: {escape_md(stock.get('MACD', '—'))}\n"
        f"Signal: {escape_md(stock.get('MACD_Signal', '—'))}\n"
        f"Histogram: {escape_md(stock.get('MACD_Histogram', '—'))}\n"
        f"الحالة: {escape_md(stock.get('MACD_حالة', '—'))}\n\n"
        f"━━━ 🎯 *Stochastic* ━━━\n"
        f"القيمة: {escape_md(stock.get('Stochastic', '—'))}\n"
        f"الحالة: {escape_md(stock.get('Stochastic_حالة', '—'))}\n\n"
        f"━━━ 📐 *Fibonacci* ━━━\n"
        f"23.6%: {escape_md(stock.get('Fib_236', '—'))}\n"
        f"38.2%: {escape_md(stock.get('Fib_382', '—'))}\n"
        f"50.0%: {escape_md(stock.get('Fib_500', '—'))}\n"
        f"61.8%: {escape_md(stock.get('Fib_618', '—'))}\n"
        f"78.6%: {escape_md(stock.get('Fib_786', '—'))}"
    )
    send_message(chat_id, msg)


def cmd_volume(chat_id, code):
    data = get_bot_data()
    if not data:
        send_message(chat_id, "❌ لا توجد بيانات")
        return

    stock = find_stock(data, code)
    if not stock:
        send_message(chat_id, f"❌ لم يتم العثور على: `{escape_md(code)}`")
        return

    msg = (
        f"📦 *{escape_md(stock.get('الرمز', ''))} — الفوليوم*\n\n"
        f"━━━ 📊 *الحجم* ━━━\n"
        f"🔊 حجم التداول: {escape_md(stock.get('حجم_التداول', '—'))}\n"
        f"💵 القيمة السوقية: {escape_md(stock.get('القيمة_السوقية', '—'))}\n\n"
        f"━━━ 📈 *الجلسة* ━━━\n"
        f"الافتتاح: {escape_md(stock.get('الافتتاح', '—'))}\n"
        f"الأعلى: {escape_md(stock.get('الأعلى', '—'))}\n"
        f"الأدنى: {escape_md(stock.get('الأدنى', '—'))}\n"
        f"إغلاق سابق: {escape_md(stock.get('إغلاق_سابق_Mubasher', '—'))}\n\n"
        f"━━━ 📊 *المالية* ━━━\n"
        f"P/E: {escape_md(stock.get('مكرر_الربحية', '—'))}\n"
        f"EPS: {escape_md(stock.get('ربحية_السهم', '—'))}"
    )
    send_message(chat_id, msg)


def cmd_pure(chat_id):
    data = get_bot_data()
    if not data:
        send_message(chat_id, "❌ لا توجد بيانات")
        return

    stocks = [s for s in data.get("stocks", []) if s.get("عدد المصادر الخضراء") == 6]

    if not stocks:
        send_message(chat_id, "❌ لا توجد أسهم نقية حاليًا")
        return

    lines = [f"✨ *الأسهم النقية (6/6 مصادر)*\n",
             f"📅 {data.get('updated', '')}\n",
             f"📊 *{len(stocks)} سهم نقي تمامًا*\n",
             "━━━━━━━━━━━━━━━━━━━━\n"]

    for s in stocks[:15]:
        lines.append(
            f"✨ *{escape_md(s.get('الرمز', ''))}* — {escape_md(s.get('اسم السهم', '')[:30])}\n"
            f"   💰 {escape_md(s.get('السعر_المعتمد', '—'))} | "
            f"🎯 {escape_md(s.get('الإشارة', '—'))}\n"
        )

    if len(stocks) > 15:
        lines.append(f"\n_... و {len(stocks)-15} سهم آخر_")

    send_message(chat_id, "\n".join(lines))


def cmd_opportunities(chat_id):
    data = get_bot_data()
    if not data:
        send_message(chat_id, "❌ لا توجد بيانات")
        return

    stocks = [s for s in data.get("stocks", []) if "فرصة ممتازة" in str(s.get("الإشارة", ""))]

    if not stocks:
        send_message(chat_id, "❌ لا توجد فرص ممتازة حاليًا")
        return

    lines = [f"🟢🟢 *فرص ممتازة*\n",
             f"📅 {data.get('updated', '')}\n",
             f"📊 *{len(stocks)} سهم*\n",
             "━━━━━━━━━━━━━━━━━━━━\n"]

    for s in stocks[:15]:
        lines.append(
            f"🟢 *{escape_md(s.get('الرمز', ''))}* — {escape_md(s.get('اسم السهم', '')[:30])}\n"
            f"   💰 {escape_md(s.get('السعر_المعتمد', '—'))} | "
            f"📈 R/R: {escape_md(s.get('R/R', '—'))}\n"
        )

    send_message(chat_id, "\n".join(lines))


def cmd_warnings(chat_id):
    data = get_bot_data()
    if not data:
        send_message(chat_id, "❌ لا توجد بيانات")
        return

    stocks = [s for s in data.get("stocks", []) if "مقاومة" in str(s.get("الإشارة", ""))]

    if not stocks:
        send_message(chat_id, "✅ لا توجد تحذيرات حاليًا")
        return

    lines = [f"🔴 *تحذيرات مقاومة*\n",
             f"📊 *{len(stocks)} سهم*\n",
             "━━━━━━━━━━━━━━━━━━━━\n"]

    for s in stocks[:15]:
        lines.append(
            f"🔴 *{escape_md(s.get('الرمز', ''))}* — {escape_md(s.get('اسم السهم', '')[:30])}\n"
            f"   💰 {escape_md(s.get('السعر_المعتمد', '—'))} | "
            f"📊 {escape_md(s.get('% للمقاومة 1', '—'))}%\n"
        )

    send_message(chat_id, "\n".join(lines))


def cmd_top(chat_id):
    data = get_bot_data()
    if not data:
        send_message(chat_id, "❌ لا توجد بيانات")
        return

    stocks = sorted(
        [s for s in data.get("stocks", []) if s.get("R/R")],
        key=lambda x: float(x.get("R/R", 0)) if x.get("R/R") else 0,
        reverse=True
    )[:10]

    lines = [f"🏆 *أفضل 10 أسهم حسب R/R*\n",
             "━━━━━━━━━━━━━━━━━━━━\n"]

    for i, s in enumerate(stocks, 1):
        lines.append(
            f"{i}️⃣ *{escape_md(s.get('الرمز', ''))}*\n"
            f"   📈 R/R: {escape_md(s.get('R/R', '—'))}\n"
            f"   💰 {escape_md(s.get('السعر_المعتمد', '—'))} | "
            f"🎯 {escape_md(s.get('الإشارة', '—'))}\n"
        )

    send_message(chat_id, "\n".join(lines))


def cmd_sector(chat_id, sector_name):
    data = get_bot_data()
    if not data:
        send_message(chat_id, "❌ لا توجد بيانات")
        return

    sector_name = sector_name.strip()
    stocks = [s for s in data.get("stocks", [])
              if sector_name in str(s.get("التصنيف", ""))]

    if not stocks:
        send_message(chat_id, f"❌ لا يوجد قطاع: `{escape_md(sector_name)}`")
        return

    lines = [f"🏭 *قطاع: {escape_md(sector_name)}*\n",
             f"📊 *{len(stocks)} سهم*\n",
             "━━━━━━━━━━━━━━━━━━━━\n"]

    for s in stocks[:20]:
        lines.append(
            f"• *{escape_md(s.get('الرمز', ''))}* — "
            f"{escape_md(s.get('اسم السهم', '')[:25])}\n"
            f"  💰 {escape_md(s.get('السعر_المعتمد', '—'))} | "
            f"✨ {s.get('عدد المصادر الخضراء', 0)}/6\n"
        )

    send_message(chat_id, "\n".join(lines))


def cmd_history(chat_id, code):
    send_message(chat_id,
        f"📅 *تاريخ السهم*\n\n"
        f"⏳ الميزة دي هتكون متاحة قريبًا\n"
        f"📊 هنضيفها في التحديث القادم"
    )


def cmd_stats(chat_id):
    data = get_bot_data()
    if not data:
        send_message(chat_id, "❌ لا توجد بيانات")
        return

    stats = data.get("stats", {})

    msg = (
        f"📊 *إحصائيات السوق*\n\n"
        f"📅 {escape_md(data.get('updated', ''))}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🎯 *الإجمالي:* {stats.get('total', 0)} سهم\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"✨ نقية (6/6): {stats.get('pure', 0)}\n"
        f"🥈 قوية جدًا (5/6): {stats.get('strong', 0)}\n"
        f"🥉 قوية (4/6): {stats.get('good', 0)}\n"
        f"✅ مقبولة (3/6): {stats.get('ok', 0)}\n\n"
        f"━━━ 📈 *الإشارات* ━━━\n"
        f"🟢🟢 فرص ممتازة: {stats.get('excellent', 0)}\n"
        f"🟢 قريب من الدعم: {stats.get('near_support', 0)}\n"
        f"🔴 تحذير مقاومة: {stats.get('warning', 0)}\n\n"
        f"━━━ 📊 *مؤشرات* ━━━\n"
        f"📈 متوسط R/R: {stats.get('avg_rr', 0)}\n"
        f"🏭 القطاعات: {stats.get('sectors', 0)}\n"
        f"⚡ RSI تشبع شرائي: {stats.get('rsi_overbought', 0)}\n"
        f"⚡ RSI تشبع بيعي: {stats.get('rsi_oversold', 0)}\n"
        f"📊 MACD صاعد: {stats.get('macd_bullish', 0)}\n"
        f"📊 MACD هابط: {stats.get('macd_bearish', 0)}"
    )
    send_message(chat_id, msg)


def cmd_about(chat_id):
    send_message(chat_id,
        "ℹ️ *عن المشروع*\n\n"
        "🎯 *Sharayia Stocks*\n"
        "تحليل الأسهم الشرعية في البورصة المصرية\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "✨ *المميزات:*\n"
        "• 84 سهم × 6 مصادر شرعية\n"
        "• سعر من مصدرين (EGXBot + Mubasher)\n"
        "• دعوم ومقاومات + R/R\n"
        "• مؤشرات فنية: RSI, MACD, MA\n"
        "• تقييم فني\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "🔧 *التقنية:*\n"
        "• GitHub Actions (يوميًا 5 مساءً)\n"
        "• Telegram Bot (Vercel)\n"
        "• Google Drive (تخزين)\n\n"
        "📌 *الإصدار:* 1.0\n"
        "📅 *آخر تحديث للمشروع:* 2026-09"
    )


# ============================================================
# Webhook Handler
# ============================================================
class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length)
            update = json.loads(body.decode("utf-8"))

            if "message" not in update:
                self.send_response(200)
                self.end_headers()
                return

            msg = update["message"]
            chat_id = msg["chat"]["id"]
            text = msg.get("text", "").strip()

            if not text:
                self.send_response(200)
                self.end_headers()
                return

            # معالجة الأوامر
            parts = text.split(maxsplit=1)
            command = parts[0].lower() if parts else ""
            arg = parts[1] if len(parts) > 1 else ""

            if command == "/start":
                cmd_start(chat_id)
            elif command == "/help":
                cmd_help(chat_id)
            elif command == "/search":
                if arg:
                    cmd_search(chat_id, arg)
                else:
                    send_message(chat_id, "❌ الصيغة: `/search BIOC`")
            elif command == "/price":
                if arg:
                    cmd_price(chat_id, arg)
                else:
                    send_message(chat_id, "❌ الصيغة: `/price BIOC`")
            elif command == "/stock":
                if arg:
                    cmd_stock(chat_id, arg)
                else:
                    send_message(chat_id, "❌ الصيغة: `/stock BIOC`")
            elif command == "/tech":
                if arg:
                    cmd_tech(chat_id, arg)
                else:
                    send_message(chat_id, "❌ الصيغة: `/tech BIOC`")
            elif command == "/volume":
                if arg:
                    cmd_volume(chat_id, arg)
                else:
                    send_message(chat_id, "❌ الصيغة: `/volume BIOC`")
            elif command == "/pure":
                cmd_pure(chat_id)
            elif command == "/opportunities":
                cmd_opportunities(chat_id)
            elif command == "/warnings":
                cmd_warnings(chat_id)
            elif command == "/top":
                cmd_top(chat_id)
            elif command == "/sector":
                if arg:
                    cmd_sector(chat_id, arg)
                else:
                    send_message(chat_id, "❌ الصيغة: `/sector أدوية`")
            elif command == "/history":
                if arg:
                    cmd_history(chat_id, arg)
                else:
                    send_message(chat_id, "❌ الصيغة: `/history BIOC`")
            elif command == "/stats":
                cmd_stats(chat_id)
            elif command == "/update":
                trigger_update(chat_id)
            elif command == "/about":
                cmd_about(chat_id)
            else:
                send_message(chat_id,
                    "❓ أمر غير معروف\n\n"
                    "اكتب `/help` لعرض الأوامر"
                )

            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")

        except Exception as e:
            print(f"❌ Handler error: {e}")
            import traceback
            traceback.print_exc()
            self.send_response(200)
            self.end_headers()

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Sharayia Bot is running!")