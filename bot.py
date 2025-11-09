import os
import json
import telebot
from telebot import types
import gspread
from dotenv import load_dotenv
from datetime import datetime

# Загружаем .env
load_dotenv()

TOKEN = os.getenv("8066083519:AAEhGsD_a9a_UGC-tgyC6i8LZ1lIKgnbErI")
SHEET_ID = os.getenv("SHEET_ID")
ADMIN_ID = int(os.getenv("2128942968"))

bot = telebot.TeleBot("8066083519:AAEhGsD_a9a_UGC-tgyC6i8LZ1lIKgnbErI")

# Подключение к Google Sheets
if os.getenv("GOOGLE_CREDENTIALS"):
    creds = json.loads(os.getenv("GOOGLE_CREDENTIALS"))
    gc = gspread.service_account_from_dict(creds)
else:
    gc = gspread.service_account(filename="data/service_account.json")

sh = gc.open_by_key(SHEET_ID)

# Создаём листы, если их нет
def get_or_create_worksheet(title, cols):
    try:
        return sh.worksheet(title)
    except:
        return sh.add_worksheet(title=title, rows=1000, cols=cols)

reg_sheet = get_or_create_worksheet("Записи", 5)
feedback_sheet = get_or_create_worksheet("Отзывы", 3)

# Список подписчиков
subscribers = set()

# ============================
# /start
# ============================
@bot.message_handler(commands=['start'])
def start(message):
    subscribers.add(message.chat.id)
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("📝 Записаться", "💬 Оставить отзыв")
    if message.chat.id == ADMIN_ID:
        markup.add("🔐 Админ-панель")
    bot.send_message(
        message.chat.id,
        "👋 Привет! Это бот проекта *Время и Место*.\nВыберите действие 👇",
        parse_mode="Markdown",
        reply_markup=markup
    )

# ============================
# Запись на мероприятие
# ============================
@bot.message_handler(func=lambda m: m.text == "📝 Записаться")
def start_registration(message):
    msg = bot.send_message(message.chat.id, "Введите своё *имя и фамилию* 👇", parse_mode="Markdown")
    bot.register_next_step_handler(msg, get_name)

def get_name(message):
    name = message.text.strip()
    msg = bot.send_message(message.chat.id, "Введите *номер телефона* 📞", parse_mode="Markdown")
    bot.register_next_step_handler(msg, get_phone, name)

def get_phone(message, name):
    phone = message.text.strip()
    msg = bot.send_message(message.chat.id, "Введите *название мероприятия* 🎟", parse_mode="Markdown")
    bot.register_next_step_handler(msg, save_registration, name, phone)

def save_registration(message, name, phone):
    event = message.text.strip()
    reg_sheet.append_row([datetime.now().strftime("%Y-%m-%d %H:%M"), name, phone, event])
    bot.send_message(message.chat.id, f"✅ Спасибо, {name}! Вы записаны на *{event}*.", parse_mode="Markdown")

# ============================
# Отзывы
# ============================
@bot.message_handler(func=lambda m: m.text == "💬 Оставить отзыв")
def ask_feedback(message):
    msg = bot.send_message(message.chat.id, "Напишите ваш отзыв о мероприятии 👇")
    bot.register_next_step_handler(msg, save_feedback)

def save_feedback(message):
    feedback = message.text.strip()
    feedback_sheet.append_row([datetime.now().strftime("%Y-%m-%d %H:%M"), message.from_user.first_name, feedback])
    bot.send_message(message.chat.id, "💌 Спасибо за отзыв! Нам это очень важно ❤️")

# ============================
# Админ-панель
# ============================
@bot.message_handler(func=lambda m: m.text == "🔐 Админ-панель" and m.chat.id == ADMIN_ID)
def admin_panel(message):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("📋 Список записей", "💬 Посмотреть отзывы", "📢 Рассылка анонса", "⬅️ Назад")
    bot.send_message(message.chat.id, "🔧 Админ-панель", reply_markup=markup)

# Список записей
@bot.message_handler(func=lambda m: m.text == "📋 Список записей" and m.chat.id == ADMIN_ID)
def show_registrations(message):
    records = reg_sheet.get_all_values()
    if len(records) <= 1:
        bot.send_message(message.chat.id, "Пока нет записей.")
    else:
        text = "\n".join([f"{r[1]} — {r[3]} ({r[2]})" for r in records[1:]])
        bot.send_message(message.chat.id, f"📋 *Список записей:*\n\n{text}", parse_mode="Markdown")

# Отзывы
@bot.message_handler(func=lambda m: m.text == "💬 Посмотреть отзывы" and m.chat.id == ADMIN_ID)
def show_feedbacks(message):
    feedbacks = feedback_sheet.get_all_values()
    if len(feedbacks) <= 1:
        bot.send_message(message.chat.id, "Пока нет отзывов.")
    else:
        text = "\n\n".join([f"{f[1]}:\n_{f[2]}_" for f in feedbacks[1:]])
        bot.send_message(message.chat.id, f"💌 *Отзывы участников:*\n\n{text}", parse_mode="Markdown")

# Рассылка
@bot.message_handler(func=lambda m: m.text == "📢 Рассылка анонса" and m.chat.id == ADMIN_ID)
def send_announcement(message):
    msg = bot.send_message(message.chat.id, "Введите текст анонса для рассылки 👇")
    bot.register_next_step_handler(msg, broadcast_message)

def broadcast_message(message):
    text = message.text
    sent, failed = 0, 0
    for user_id in list(subscribers):
        try:
            bot.send_message(user_id, f"📢 *Анонс:*\n\n{text}", parse_mode="Markdown")
            sent += 1
        except:
            failed += 1
    bot.send_message(ADMIN_ID, f"✅ Рассылка завершена.\nУспешно: {sent}, Ошибок: {failed}")

# Назад
@bot.message_handler(func=lambda m: m.text == "⬅️ Назад")
def go_back(message):
    start(message)

# ============================
# Запуск
# ============================
if __name__ == "__main__":
    print("🤖 Бот запущен и слушает обновления...")
    bot.polling(none_stop=True)# vremyamesto-bot1
