import os
import sqlite3
import threading
from flask import Flask
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ContextTypes, filters
)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = os.getenv("ADMIN_ID")

app = Flask(__name__)

@app.route("/")
def home():
    return "QabulMarkazBot is running!"

@app.route("/health")
def health():
    return "OK", 200

def run_web():
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 10000)))

db = sqlite3.connect("qabul.db", check_same_thread=False)
db.execute("""
CREATE TABLE IF NOT EXISTS centers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    courses TEXT,
    address TEXT,
    contact TEXT
)
""")
db.commit()

menu = [
    ["🏫 O‘quv markazlari", "🔎 Markaz qidirish"],
    ["📚 Fanlar va kurslar", "📝 Qabul uchun ariza"],
    ["➕ Markazni katalogga qo‘shish"],
    ["ℹ️ Bot haqida", "📞 Aloqa"]
]

keyboard = ReplyKeyboardMarkup(
    menu, resize_keyboard=True
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Assalomu alaykum!\n\n"
        "QabulMarkazBot platformasiga xush kelibsiz.\n"
        "Bu yerda o‘quv markazlari va kurslarni topishingiz mumkin.",
        reply_markup=keyboard
    )

async def send_admin(context, text):
    if ADMIN_ID:
        try:
            await context.bot.send_message(
                chat_id=int(ADMIN_ID), text=text
            )
        except Exception:
            pass

async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not msg.text:
        return

    text = msg.text.strip()
    user = msg.from_user

    # Ariza yoki markaz ma'lumotlarini qabul qilish
    state = context.user_data.get("state")

    if state == "application":
        await send_admin(
            context,
            "📝 YANGI QABUL ARIZASI\n"
            f"Ism: {user.full_name}\n"
            f"Telegram: @{user.username or 'yo‘q'}\n"
            f"Ma'lumot: {text}"
        )
        context.user_data.clear()
        await msg.reply_text(
            "✅ Arizangiz qabul qilindi. Tez orada bog‘lanishadi.",
            reply_markup=keyboard
        )
        return

    if state == "center":
        context.user_data.setdefault("center_data", []).append(text)
        data = context.user_data["center_data"]

        if len(data) < 4:
            questions = [
                "Markaz nomini kiriting:",
                "Qaysi kurslar mavjud?",
                "Manzilini kiriting:",
                "Telefon raqamini kiriting:"
            ]
            await msg.reply_text(questions[len(data)])
            return

        name, courses, address, contact = data
        db.execute(
            "INSERT INTO centers (name,courses,address,contact) VALUES (?,?,?,?)",
            (name, courses, address, contact)
        )
        db.commit()

        await send_admin(
            context,
            "➕ YANGI MARKAZ QO‘SHILDI\n"
            f"Nomi: {name}\nFanlar: {courses}\n"
            f"Manzil: {address}\nAloqa: {contact}"
        )
        context.user_data.clear()
        await msg.reply_text(
            "✅ Markaz katalogga qo‘shildi!",
            reply_markup=keyboard
        )
        return

    if text == "🏫 O‘quv markazlari":
        rows = db.execute(
            "SELECT name,courses,address,contact FROM centers"
        ).fetchall()

        if not rows:
            await msg.reply_text(
                "Hozircha katalogda markazlar yo‘q.",
                reply_markup=keyboard
            )
            return

        result = "🏫 O‘QUV MARKAZLARI\n\n"
        for row in rows:
            result += (
                f"📌 {row[0]}\n"
                f"📚 {row[1]}\n"
                f"📍 {row[2]}\n"
                f"☎️ {row[3]}\n\n"
            )
        await msg.reply_text(result, reply_markup=keyboard)

    elif text == "🔎 Markaz qidirish":
        context.user_data["state"] = "search"
        await msg.reply_text("Markaz nomini yoki kursni yozing:")

    elif context.user_data.get("state") == "search":
        rows = db.execute(
            "SELECT name,courses,address,contact FROM centers "
            "WHERE name LIKE ? OR courses LIKE ?",
            (f"%{text}%", f"%{text}%")
        ).fetchall()
        context.user_data.clear()

        if rows:
            for r in rows:
                await msg.reply_text(
                    f"🏫 {r[0]}\n📚 {r[1]}\n"
                    f"📍 {r[2]}\n☎️ {r[3]}"
                )
        else:
            await msg.reply_text("❌ Mos markaz topilmadi.")
        await msg.reply_text("Asosiy menyu:", reply_markup=keyboard)

    elif text == "📚 Fanlar va kurslar":
        await msg.reply_text(
            "📚 FANLAR VA KURSLAR\n\n"
            "🇩🇪 Nemis tili\n🇬🇧 Ingliz tili\n"
            "🇷🇺 Rus tili\n🇸🇦 Arab tili\n"
            "➗ Matematika\n🧪 Kimyo\n🧬 Biologiya\n"
            "📜 Tarix\n⚖️ Huquq\n✍️ Ona tili",
            reply_markup=keyboard
        )

    elif text == "📝 Qabul uchun ariza":
        context.user_data["state"] = "application"
        await msg.reply_text(
            "Ism-familiyangiz, telefon raqamingiz, "
            "qiziqqan faningiz va yashash joyingizni yozing."
        )

    elif text == "➕ Markazni katalogga qo‘shish":
        context.user_data["state"] = "center"
        context.user_data["center_data"] = []
        await msg.reply_text("O‘quv markazi nomini kiriting:")

    elif text == "ℹ️ Bot haqida":
        await msg.reply_text(
            "QabulMarkazBot — O‘zbekiston bo‘ylab "
            "o‘quv markazlari va kurslarni topish platformasi.\n\n"
            "Bot hozir bepul ishlaydi.",
            reply_markup=keyboard
        )

    elif text == "📞 Aloqa":
        await msg.reply_text(
            "Savol va takliflar uchun bot administratoriga murojaat qiling.",
            reply_markup=keyboard
        )

    else:
        await msg.reply_text(
            "Kerakli bo‘limni menyudan tanlang.",
            reply_markup=keyboard
        )

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not ADMIN_ID or update.effective_user.id != int(ADMIN_ID):
        await update.message.reply_text("Bu buyruq faqat admin uchun.")
        return

    count = db.execute("SELECT COUNT(*) FROM centers").fetchone()[0]
    await update.message.reply_text(
        f"👑 ADMIN PANEL\n\n"
        f"Markazlar soni: {count}\n"
        f"Bot faol ishlamoqda."
    )

def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN sozlanmagan!")

    threading.Thread(target=run_web, daemon=True).start()

    bot = Application.builder().token(TOKEN).build()
    bot.add_handler(CommandHandler("start", start))
    bot.add_handler(CommandHandler("admin", admin))
    bot.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))

    print("QabulMarkazBot ishga tushdi!")
    bot.run_polling()

if __name__ == "__main__":
    main()
  
