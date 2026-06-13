from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler
import requests
from dotenv import load_dotenv
import json
import os

load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN")
WEATHER_API_KEY = os.getenv("WEATHER_API_KEY")

WAITING_FOR_CITY = 1
DB_FILE = "users.json" 


def load_db():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r") as f:
            return json.load(f)
    return {}

def save_db(db):
    with open(DB_FILE, "w") as f:
        json.dump(db, f)

def get_last_city(user_id):
    db = load_db()
    return db.get(str(user_id))  # возвращает город или None

def save_last_city(user_id, city):
    db = load_db()
    db[str(user_id)] = city
    save_db(db)

# --- Погода ---

def fetch_weather(city):
    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={WEATHER_API_KEY}&units=metric&lang=ru"
    response = requests.get(url)
    data = response.json()

    if response.status_code == 200:
        name = data["name"]
        temp = data["main"]["temp"]
        feels_like = data["main"]["feels_like"]
        description = data["weather"][0]["description"]
        humidity = data["main"]["humidity"]
        wind = data["wind"]["speed"]

        return (
            f"🌍 Погода в {name}:\n\n"
            f"🌡 Температура: {temp}°C\n"
            f"🤔 Ощущается как: {feels_like}°C\n"
            f"☁️ {description.capitalize()}\n"
            f"💧 Влажность: {humidity}%\n"
            f"💨 Ветер: {wind} м/с"
        )
    elif response.status_code == 404:
        return "❌ Город не найден. Проверь название!"
    else:
        return "❌ Что-то пошло не так. Попробуй позже."

# --- Handlers ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [["🌤 Погода", "🔄 Последний город"], ["ℹ️ О боте"]]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    await update.message.reply_text("Привет! Выбери действие:", reply_markup=reply_markup)

async def ask_city(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Напиши название города:")
    return WAITING_FOR_CITY

async def get_weather(update: Update, context: ContextTypes.DEFAULT_TYPE):
    city = update.message.text
    user_id = update.message.from_user.id

    save_last_city(user_id, city)  # запоминаем город
    text = fetch_weather(city)
    await update.message.reply_text(text)
    return ConversationHandler.END

async def last_city(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    city = get_last_city(user_id)

    if city:
        text = fetch_weather(city)
        await update.message.reply_text(f"🔄 Последний запрос: {city}\n\n{text}")
    else:
        await update.message.reply_text("Ты ещё не запрашивал погоду. Нажми 🌤 Погода!")

async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Бот погоды на Python 🤖\nДанные: OpenWeatherMap")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text == "🔄 Последний город":
        await last_city(update, context)
    elif text == "ℹ️ О боте":
        await about(update, context)

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Отменено.")
    return ConversationHandler.END

# --- Сборка ---

app = ApplicationBuilder().token(TOKEN).build()

conv_handler = ConversationHandler(
    entry_points=[
        CommandHandler("weather", ask_city),
        MessageHandler(filters.Regex("^🌤 Погода$"), ask_city)
    ],
    states={
        WAITING_FOR_CITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_weather)]
    },
    fallbacks=[CommandHandler("cancel", cancel)]
)

app.add_handler(CommandHandler("start", start))
app.add_handler(conv_handler)
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

app.run_polling()