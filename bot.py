import asyncio
import logging
import re
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.cron import CronTrigger
import aiosqlite

# --- КОНФИГУРАЦИЯ ---
TOKEN = "8679248352:AAGqX1-L_iOR18-MlbsgNmIIgXDrPoR2R2k"
DB_NAME = "reminders.db"

logging.basicConfig(level=logging.INFO)

bot = Bot(token=TOKEN)
dp = Dispatcher()
scheduler = AsyncIOScheduler()

# --- МАШИНА СОСТОЯНИЙ ---
class ReminderState(StatesGroup):
    waiting_for_language = State()
    waiting_for_timezone = State()
    waiting_for_text = State()
    waiting_for_date = State()
    waiting_for_time = State()
    waiting_for_repeat = State()
    editing_reminder = State()

# --- ЛОКАЛИЗАЦИЯ ---
LANGUAGES = {
    'ru': {
        'welcome': "👋 Привет! Я PushReminders — твой персональный помощник для напоминаний.",
        'choose_timezone': "🌍 Для начала выбери свой часовой пояс, чтобы напоминания приходили вовремя:",
        'timezone_set': "✅ Часовой пояс установлен!\n\n🌍 {city} ({timezone})\n\nТеперь все напоминания будут приходить по этому времени.",
        'main_menu': "👋 Привет! Я PushReminders.\n\n🌍 Твой часовой пояс: {timezone}\n📝 Язык: {language}\n\nВыбери действие:",
        'create_reminder': "📝 Введите текст напоминания:\n\nНапример: «Выпить лекарство» или «Звонок клиенту»",
        'enter_date': "📅 Введите дату напоминания:\n\nФормат: ДД.ММ.ГГГГ\nПример: 15.12.2025\n\nИли введите «сегодня» или «завтра»",
        'enter_time': "🕐 Введите время напоминания:\n\nФормат: ЧЧ:ММ\nПример: 18:30",
        'choose_repeat': "🔄 Выберите тип повторения:",
        'reminder_created': "✅ НАПОМИНАНИЕ СОЗДАНО!\n\n📝 Текст: {text}\n📅 Дата: {date}\n🕐 Время: {time}\n🔄 Повторение: {repeat}\n🌍 Часовой пояс: {timezone}\n\nID напоминания: #{id}",
        'no_reminders': "📋 У вас нет активных напоминаний.\n\nСоздайте первое напоминание!",
        'your_reminders': "📋 ВАШИ НАПОМИНАНИЯ:\n\n",
        'reminder_view': "📌 НАПОМИНАНИЕ #{id}\n\n📝 Текст: {text}\n📅 Дата: {date}\n🕐 Время: {time}\n🔄 Повторение: {repeat}",
        'reminder_deleted': "❌ Напоминание #{id} удалено.",
        'cancel': "❌ Действие отменено. Выберите команду:",
        'help': "ℹ️ ПОМОЩЬ\n\n🌍 Твой часовой пояс: {timezone}\n📝 Язык: {language}\n\n📌 Как создать напоминание:\n1. Нажми «Создать напоминание»\n2. Введи текст напоминания\n3. Введи дату в формате ДД.ММ.ГГГГ (например, 15.12.2025)\n4. Введи время в формате ЧЧ:ММ (например, 18:30)\n5. Выбери тип повторения\n\n📌 Команды:\n/start — Главное меню\n/m, /home, /menu — Быстрый возврат домой\n/help — Эта справка\n/cancel — Отменить текущее действие\n\n💡 Советы:\n• Можно использовать кнопку «Отмена» на любом этапе\n• Повторяющиеся напоминания не удаляются после отправки",
        'settings': "⚙️ НАСТРОЙКИ\n\n🌍 Текущий часовой пояс: {timezone}\n📝 Язык: {language}\n\nВыберите действие:",
        'change_timezone': "🌍 ВЫБЕРИТЕ ЧАСОВОЙ ПОЯС:\n\nНапоминания будут приходить по этому времени:",
        'change_language': "📝 ВЫБЕРИТЕ ЯЗЫК:\n\nВсе сообщения бота будут на этом языке:",
        'text_too_long': "⚠️ Текст слишком длинный (макс. 100 символов). Введите короче:",
        'invalid_date': "❌ Неверный формат даты. Используйте ДД.ММ.ГГГГ (например, 15.12.2025):",
        'invalid_time': "❌ Неверный формат времени. Используйте ЧЧ:ММ (например, 18:30):",
        'past_date': "❌ Нельзя создать напоминание в прошлом. Введите дату сегодня или позже:",
        'past_time': "⚠️ Это время уже прошло. Выберите время в будущем:",
        'edit_what': "✏️ ЧТО ИЗМЕНИТЬ В НАПОМИНАНИИ #{id}?",
        'edit_text': "📝 Введите новый текст напоминания:",
        'edit_time': "🕐 Введите новое время (ЧЧ:ММ):",
        'text_updated': "✅ Текст напоминания изменён!",
        'time_updated': "✅ Время напоминания изменено!",
        'reminder_not_found': "❌ Напоминание не найдено.",
        'daily': "Каждый день",
        'weekly': "Каждую неделю",
        'none': "Однократно",
        'btn_create': "➕ Создать напоминание",
        'btn_list': "📋 Мои напоминания",
        'btn_settings': "⚙️ Настройки",
        'btn_help': "ℹ️ Помощь",
        'btn_cancel': "❌ Отмена",
        'btn_back': "🔙 Назад",
        'btn_home': "🏠 Домой",
        'btn_delete': "❌ Удалить",
        'btn_edit': "✏️ Редактировать",
        'btn_edit_text': "📝 Изменить текст",
        'btn_edit_time': "🕐 Изменить время",
        'btn_change_timezone': "🌍 Изменить часовой пояс",
        'btn_change_language': "📝 Изменить язык",
        'today': "сегодня",
        'tomorrow': "завтра",
        'reminder_notification': "⏰ НАПОМИНАНИЕ\n\n{text}\n\n📅 {date}\n🌍 Часовой пояс: {timezone}"
    },
    'en': {
        'welcome': "👋 Hello! I'm PushReminders — your personal reminder assistant.",
        'choose_timezone': "🌍 To start, select your timezone so reminders arrive on time:",
        'timezone_set': "✅ Timezone set!\n\n🌍 {city} ({timezone})\n\nAll reminders will now use this time.",
        'main_menu': "👋 Hello! I'm PushReminders.\n\n🌍 Your timezone: {timezone}\n📝 Language: {language}\n\nChoose an action:",
        'create_reminder': "📝 Enter reminder text:\n\nExample: «Take medicine» or «Client call»",
        'enter_date': "📅 Enter reminder date:\n\nFormat: DD.MM.YYYY\nExample: 15.12.2025\n\nOr type «today» or «tomorrow»",
        'enter_time': "🕐 Enter reminder time:\n\nFormat: HH:MM\nExample: 18:30",
        'choose_repeat': "🔄 Select repeat type:",
        'reminder_created': "✅ REMINDER CREATED!\n\n📝 Text: {text}\n📅 Date: {date}\n🕐 Time: {time}\n🔄 Repeat: {repeat}\n🌍 Timezone: {timezone}\n\nReminder ID: #{id}",
        'no_reminders': "📋 You have no active reminders.\n\nCreate your first reminder!",
        'your_reminders': "📋 YOUR REMINDERS:\n\n",
        'reminder_view': "📌 REMINDER #{id}\n\n📝 Text: {text}\n📅 Date: {date}\n🕐 Time: {time}\n🔄 Repeat: {repeat}",
        'reminder_deleted': "❌ Reminder #{id} deleted.",
        'cancel': "❌ Action cancelled. Choose a command:",
        'help': "ℹ️ HELP\n\n🌍 Your timezone: {timezone}\n📝 Language: {language}\n\n📌 How to create a reminder:\n1. Press «Create reminder»\n2. Enter reminder text\n3. Enter date in DD.MM.YYYY format (e.g., 15.12.2025)\n4. Enter time in HH:MM format (e.g., 18:30)\n5. Select repeat type\n\n📌 Commands:\n/start — Main menu\n/m, /home, /menu — Quick return home\n/help — This help\n/cancel — Cancel current action\n\n💡 Tips:\n• You can use «Cancel» button at any step\n• Repeating reminders are not deleted after sending",
        'settings': "⚙️ SETTINGS\n\n🌍 Current timezone: {timezone}\n📝 Language: {language}\n\nChoose an action:",
        'change_timezone': "🌍 SELECT TIMEZONE:\n\nReminders will arrive at this time:",
        'change_language': "📝 SELECT LANGUAGE:\n\nAll bot messages will be in this language:",
        'text_too_long': "⚠️ Text too long (max 100 characters). Enter shorter:",
        'invalid_date': "❌ Invalid date format. Use DD.MM.YYYY (e.g., 15.12.2025):",
        'invalid_time': "❌ Invalid time format. Use HH:MM (e.g., 18:30):",
        'past_date': "❌ Cannot create reminder in the past. Enter today's date or later:",
        'past_time': "⚠️ This time has already passed. Select a future time:",
        'edit_what': "✏️ WHAT TO CHANGE IN REMINDER #{id}?",
        'edit_text': "📝 Enter new reminder text:",
        'edit_time': "🕐 Enter new time (HH:MM):",
        'text_updated': "✅ Reminder text updated!",
        'time_updated': "✅ Reminder time updated!",
        'reminder_not_found': "❌ Reminder not found.",
        'daily': "Daily",
        'weekly': "Weekly",
        'none': "Once",
        'btn_create': "➕ Create reminder",
        'btn_list': "📋 My reminders",
        'btn_settings': "⚙️ Settings",
        'btn_help': "ℹ️ Help",
        'btn_cancel': "❌ Cancel",
        'btn_back': "🔙 Back",
        'btn_home': "🏠 Home",
        'btn_delete': "❌ Delete",
        'btn_edit': "✏️ Edit",
        'btn_edit_text': "📝 Edit text",
        'btn_edit_time': "🕐 Edit time",
        'btn_change_timezone': "🌍 Change timezone",
        'btn_change_language': "📝 Change language",
        'today': "today",
        'tomorrow': "tomorrow",
        'reminder_notification': "⏰ REMINDER\n\n{text}\n\n📅 {date}\n🌍 Timezone: {timezone}"
    }
}

# --- ЧАСОВЫЕ ПОЯСА РОССИИ ---
RUSSIA_TIMEZONES = {
    "🏰 Калининград (UTC+2)": "Europe/Kaliningrad",
    "🏛️ Москва (UTC+3)": "Europe/Moscow",
    "🏭 Санкт-Петербург (UTC+3)": "Europe/Moscow",
    "🌊 Самара (UTC+4)": "Europe/Samara",
    "🏔️ Екатеринбург (UTC+5)": "Asia/Yekaterinburg",
    "🌲 Омск (UTC+6)": "Asia/Omsk",
    "🏔️ Красноярск (UTC+7)": "Asia/Krasnoyarsk",
    "🏔️ Новосибирск (UTC+7)": "Asia/Novosibirsk",
    "🏔️ Иркутск (UTC+8)": "Asia/Irkutsk",
    "❄️ Якутск (UTC+9)": "Asia/Yakutsk",
    "🌊 Владивосток (UTC+10)": "Asia/Vladivostok",
    "🌋 Магадан (UTC+11)": "Asia/Magadan",
    "🌋 Камчатка (UTC+12)": "Asia/Kamchatka",
    "🏝️ Сахалин (UTC+11)": "Asia/Sakhalin"
}

# --- БАЗА ДАННЫХ ---
async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                timezone TEXT DEFAULT 'Europe/Moscow',
                language TEXT DEFAULT 'ru',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                text TEXT,
                remind_time DATETIME,
                repeat_type TEXT DEFAULT 'none',
                is_sent INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)
        # Миграция: добавляем колонки если их нет
        try:
            await db.execute("ALTER TABLE reminders ADD COLUMN repeat_type TEXT DEFAULT 'none'")
        except aiosqlite.OperationalError:
            pass
        try:
            await db.execute("ALTER TABLE users ADD COLUMN language TEXT DEFAULT 'ru'")
        except aiosqlite.OperationalError:
            pass
        await db.commit()

async def get_user_timezone(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT timezone FROM users WHERE user_id = ?", (user_id,))
        result = await cursor.fetchone()
        return result[0] if result else 'Europe/Moscow'

async def get_user_language(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT language FROM users WHERE user_id = ?", (user_id,))
        result = await cursor.fetchone()
        return result[0] if result else 'ru'

async def set_user_timezone(user_id, timezone):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR REPLACE INTO users (user_id, timezone) VALUES (?, ?)", (user_id, timezone))
        await db.commit()

async def set_user_language(user_id, language):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR REPLACE INTO users (user_id, language) VALUES (?, ?)", (user_id, language))
        await db.commit()

async def user_exists(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT 1 FROM users WHERE user_id = ?", (user_id,))
        return await cursor.fetchone() is not None

async def add_reminder_db(user_id, text, remind_time, repeat_type='none'):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "INSERT INTO reminders (user_id, text, remind_time, repeat_type) VALUES (?, ?, ?, ?)",
            (user_id, text, remind_time, repeat_type)
        )
        await db.commit()
        return cursor.lastrowid

async def get_reminders_db(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT id, text, remind_time, repeat_type FROM reminders WHERE user_id = ? AND is_sent = 0",
            (user_id,)
        )
        return await cursor.fetchall()

async def delete_reminder_db(reminder_id):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        await db.commit()

async def update_reminder_db(reminder_id, text=None, remind_time=None, repeat_type=None):
    async with aiosqlite.connect(DB_NAME) as db:
        if text:
            await db.execute("UPDATE reminders SET text = ? WHERE id = ?", (text, reminder_id))
        if remind_time:
            await db.execute("UPDATE reminders SET remind_time = ? WHERE id = ?", (remind_time, reminder_id))
        if repeat_type:
            await db.execute("UPDATE reminders SET repeat_type = ? WHERE id = ?", (repeat_type, reminder_id))
        await db.commit()

# --- КЛАВИАТУРЫ ---
def get_language_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang_ru")],
        [InlineKeyboardButton(text="🇬🇧 English", callback_data="lang_en")]
    ])

def get_timezone_keyboard():
    kb = []
    for city, tz in RUSSIA_TIMEZONES.items():
        kb.append([InlineKeyboardButton(text=city, callback_data=f"tz_{tz}")])
    kb.append([InlineKeyboardButton(text="🔙 Назад / Back", callback_data="back_to_language")])
    return InlineKeyboardMarkup(inline_keyboard=kb)

def get_main_menu(lang='ru'):
    texts = LANGUAGES[lang]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=texts['btn_create'], callback_data="add_reminder")],
        [InlineKeyboardButton(text=texts['btn_list'], callback_data="list_reminders")],
        [InlineKeyboardButton(text=texts['btn_settings'], callback_data="settings")],
        [InlineKeyboardButton(text=texts['btn_help'], callback_data="help")]
    ])

def get_cancel_keyboard(lang='ru'):
    texts = LANGUAGES[lang]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=texts['btn_cancel'], callback_data="cancel")]
    ])

def get_repeat_keyboard(lang='ru'):
    texts = LANGUAGES[lang]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 " + texts['daily'], callback_data="repeat_daily")],
        [InlineKeyboardButton(text="📅 " + texts['weekly'], callback_data="repeat_weekly")],
        [InlineKeyboardButton(text="⏹️ " + texts['none'], callback_data="repeat_none")]
    ])

def get_reminder_list_keyboard(reminders, lang='ru'):
    texts = LANGUAGES[lang]
    kb = []
    for r_id, r_text, r_time, r_repeat in reminders:
        repeat_emoji = "🔄" if r_repeat != 'none' else "⏹️"
        kb.append([InlineKeyboardButton(text=f"{repeat_emoji} #{r_id} — {r_text[:25]}", callback_data=f"view_{r_id}")])
    kb.append([
        InlineKeyboardButton(text=texts['btn_back'], callback_data="back_menu"),
        InlineKeyboardButton(text=texts['btn_home'], callback_data="back_menu")
    ])
    return InlineKeyboardMarkup(inline_keyboard=kb)

def get_reminder_action_keyboard(reminder_id, lang='ru'):
    texts = LANGUAGES[lang]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=texts['btn_edit'], callback_data=f"edit_{reminder_id}")],
        [InlineKeyboardButton(text=texts['btn_delete'], callback_data=f"del_{reminder_id}")],
        [InlineKeyboardButton(text=texts['btn_back'], callback_data="list_reminders")],
        [InlineKeyboardButton(text=texts['btn_home'], callback_data="back_menu")]
    ])

def get_edit_choice_keyboard(reminder_id, lang='ru'):
    texts = LANGUAGES[lang]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=texts['btn_edit_text'], callback_data=f"edit_text_{reminder_id}")],
        [InlineKeyboardButton(text=texts['btn_edit_time'], callback_data=f"edit_time_{reminder_id}")],
        [InlineKeyboardButton(text=texts['btn_back'], callback_data=f"view_{reminder_id}")]
    ])

def get_settings_keyboard(lang='ru'):
    texts = LANGUAGES[lang]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=texts['btn_change_timezone'], callback_data="change_timezone")],
        [InlineKeyboardButton(text=texts['btn_change_language'], callback_data="change_language")],
        [InlineKeyboardButton(text=texts['btn_home'], callback_data="back_menu")]
    ])

# --- ПЛАНИРОВЩИК ---
async def send_reminder(user_id, text, reminder_id, repeat_type, timezone, language):
    try:
        now = datetime.now()
        texts = LANGUAGES.get(language, LANGUAGES['ru'])
        
        await bot.send_message(
            user_id,
            texts['reminder_notification'].format(
                text=text,
                date=now.strftime('%d.%m.%Y %H:%M'),
                timezone=timezone
            )
        )
        
        if repeat_type == 'none':
            async with aiosqlite.connect(DB_NAME) as db:
                await db.execute("UPDATE reminders SET is_sent = 1 WHERE id = ?", (reminder_id,))
                await db.commit()
        else:
            next_run = datetime.now()
            if repeat_type == 'daily':
                next_run += timedelta(days=1)
            elif repeat_type == 'weekly':
                next_run += timedelta(weeks=1)
            
            async with aiosqlite.connect(DB_NAME) as db:
                await db.execute("UPDATE reminders SET remind_time = ? WHERE id = ?", 
                               (next_run.isoformat(), reminder_id))
                await db.commit()
            
            add_job_to_scheduler(user_id, text, next_run, reminder_id, repeat_type, timezone, language)
            
    except Exception as e:
        logging.error(f"Ошибка отправки: {e}")

def add_job_to_scheduler(user_id, text, remind_time, reminder_id, repeat_type, timezone, language):
    job_id = f"reminder_{reminder_id}"
    
    try:
        scheduler.remove_job(job_id)
    except:
        pass
    
    if repeat_type == 'daily':
        trigger = CronTrigger(hour=remind_time.hour, minute=remind_time.minute, timezone=timezone)
    elif repeat_type == 'weekly':
        trigger = CronTrigger(hour=remind_time.hour, minute=remind_time.minute, 
                            day_of_week=remind_time.weekday(), timezone=timezone)
    else:
        trigger = DateTrigger(run_date=remind_time, timezone=timezone)
    
    scheduler.add_job(
        send_reminder,
        trigger=trigger,
        args=[user_id, text, reminder_id, repeat_type, timezone, language],
        id=job_id
    )

async def load_jobs_from_db():
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("""
            SELECT r.id, r.user_id, r.text, r.remind_time, r.repeat_type, u.timezone, u.language 
            FROM reminders r 
            JOIN users u ON r.user_id = u.user_id 
            WHERE r.is_sent = 0
        """)
        rows = await cursor.fetchall()
        for row in rows:
            r_id, user_id, text, r_time, r_repeat, tz, lang = row
            remind_dt = datetime.fromisoformat(r_time)
            if remind_dt > datetime.now():
                add_job_to_scheduler(user_id, text, remind_dt, r_id, r_repeat, tz, lang)

# --- ХЕНДЛЕРЫ ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    
    if not await user_exists(user_id):
        lang = LANGUAGES['ru']
        await message.answer(
            f"{lang['welcome']}\n\n{lang['choose_timezone']}",
            reply_markup=get_language_keyboard()
        )
        await state.set_state(ReminderState.waiting_for_language)
        return
    
    await state.clear()
    timezone = await get_user_timezone(user_id)
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    await message.answer(
        texts['main_menu'].format(timezone=timezone, language=language.upper()),
        reply_markup=get_main_menu(language)
    )

@dp.message(Command("m", "home", "menu"))
async def cmd_home(message: types.Message, state: FSMContext):
    """Команда для возврата в главное меню"""
    user_id = message.from_user.id
    
    if not await user_exists(user_id):
        lang = LANGUAGES['ru']
        await message.answer(
            f"{lang['welcome']}\n\n{lang['choose_timezone']}",
            reply_markup=get_language_keyboard()
        )
        await state.set_state(ReminderState.waiting_for_language)
        return
    
    await state.clear()
    timezone = await get_user_timezone(user_id)
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    await message.answer(
        texts['main_menu'].format(timezone=timezone, language=language.upper()),
        reply_markup=get_main_menu(language)
    )

@dp.callback_query(F.data.startswith("lang_"))
async def set_language(callback: types.CallbackQuery, state: FSMContext):
    language = callback.data.split("lang_")[1]
    user_id = callback.from_user.id
    
    await set_user_language(user_id, language)
    await state.set_state(ReminderState.waiting_for_timezone)
    
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    await callback.message.edit_text(
        f"✅ Language selected / Язык выбран: {language.upper()}\n\n{texts['choose_timezone']}",
        reply_markup=get_timezone_keyboard()
    )

@dp.callback_query(F.data == "back_to_language")
async def back_to_language(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "📝 SELECT LANGUAGE / ВЫБЕРИТЕ ЯЗЫК:\n\nAll bot messages will be in this language:",
        reply_markup=get_language_keyboard()
    )

@dp.callback_query(F.data.startswith("tz_"))
async def set_timezone(callback: types.CallbackQuery, state: FSMContext):
    timezone = callback.data.split("tz_")[1]
    user_id = callback.from_user.id
    language = await get_user_language(user_id)
    
    await set_user_timezone(user_id, timezone)
    await state.clear()
    
    city_name = "Другой"
    for city, tz in RUSSIA_TIMEZONES.items():
        if tz == timezone:
            city_name = city
            break
    
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    await callback.message.edit_text(
        texts['timezone_set'].format(city=city_name, timezone=timezone),
        reply_markup=get_main_menu(language)
    )

@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    user_id = message.from_user.id
    timezone = await get_user_timezone(user_id)
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    await message.answer(
        texts['help'].format(timezone=timezone, language=language.upper()),
        reply_markup=get_main_menu(language)
    )

@dp.message(Command("cancel"))
async def cmd_cancel(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    await state.clear()
    await message.answer(texts['cancel'], reply_markup=get_main_menu(language))

@dp.callback_query(F.data == "cancel")
async def cancel_callback(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    await state.clear()
    await callback.message.edit_text(texts['cancel'], reply_markup=get_main_menu(language))

@dp.callback_query(F.data == "add_reminder")
async def start_add(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    await callback.message.edit_text(
        texts['create_reminder'],
        reply_markup=get_cancel_keyboard(language)
    )
    await state.set_state(ReminderState.waiting_for_text)

@dp.message(ReminderState.waiting_for_text)
async def process_text(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    if len(message.text) > 100:
        await message.answer(texts['text_too_long'])
        return
    
    await state.update_data(text=message.text)
    await message.answer(
        texts['enter_date'],
        reply_markup=get_cancel_keyboard(language)
    )
    await state.set_state(ReminderState.waiting_for_date)

@dp.message(ReminderState.waiting_for_date)
async def process_date(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    date_text = message.text.strip().lower()
    now = datetime.now()
    
    if date_text in [texts['today'], 'today']:
        remind_date = now
    elif date_text in [texts['tomorrow'], 'tomorrow']:
        remind_date = now + timedelta(days=1)
    else:
        match = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", date_text)
        if not match:
            await message.answer(texts['invalid_date'])
            return
        
        day, month, year = map(int, match.groups())
        try:
            remind_date = datetime(year, month, day, now.hour, now.minute)
        except ValueError:
            await message.answer(texts['invalid_date'])
            return
    
    if remind_date.date() < now.date():
        await message.answer(texts['past_date'])
        return
    
    await state.update_data(remind_date=remind_date)
    await message.answer(
        texts['enter_time'],
        reply_markup=get_cancel_keyboard(language)
    )
    await state.set_state(ReminderState.waiting_for_time)

@dp.message(ReminderState.waiting_for_time)
async def process_time(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    time_str = message.text.strip()
    match = re.match(r"^([0-1]?[0-9]|2[0-3]):[0-5][0-9]$", time_str)
    
    if not match:
        await message.answer(texts['invalid_time'])
        return
    
    user_data = await state.get_data()
    remind_date = user_data['remind_date']
    hour, minute = map(int, time_str.split(':'))
    
    remind_time = remind_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
    
    if remind_time <= datetime.now():
        await message.answer(texts['past_time'])
        return
    
    await state.update_data(remind_time=remind_time)
    await message.answer(
        texts['choose_repeat'],
        reply_markup=get_repeat_keyboard(language)
    )
    await state.set_state(ReminderState.waiting_for_repeat)

@dp.callback_query(F.data.startswith("repeat_"))
async def process_repeat(callback: types.CallbackQuery, state: FSMContext):
    repeat_type = callback.data.split("_")[1]
    user_id = callback.from_user.id
    language = await get_user_language(user_id)
    timezone = await get_user_timezone(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    user_data = await state.get_data()
    text = user_data['text']
    remind_time = user_data['remind_time']
    
    repeat_names = {'daily': texts['daily'], 'weekly': texts['weekly'], 'none': texts['none']}
    
    r_id = await add_reminder_db(user_id, text, remind_time.isoformat(), repeat_type)
    add_job_to_scheduler(user_id, text, remind_time, r_id, repeat_type, timezone, language)
    
    await callback.message.edit_text(
        texts['reminder_created'].format(
            text=text,
            date=remind_time.strftime('%d.%m.%Y'),
            time=remind_time.strftime('%H:%M'),
            repeat=repeat_names.get(repeat_type, 'Нет'),
            timezone=timezone,
            id=r_id
        ),
        reply_markup=get_main_menu(language)
    )
    await state.clear()

@dp.callback_query(F.data == "list_reminders")
async def show_reminders(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    reminders = await get_reminders_db(user_id)
    
    if not reminders:
        await callback.message.edit_text(
            texts['no_reminders'],
            reply_markup=get_main_menu(language)
        )
        return
    
    text = texts['your_reminders']
    for r_id, r_text, r_time, r_repeat in reminders:
        dt = datetime.fromisoformat(r_time)
        repeat_emoji = "🔄" if r_repeat != 'none' else "⏹️"
        repeat_text = texts['daily'] if r_repeat == 'daily' else texts['weekly'] if r_repeat == 'weekly' else texts['none']
        text += f"{repeat_emoji} #{r_id} | {dt.strftime('%d.%m %H:%M')} | {r_text[:30]}\n"
        text += f"   {repeat_text}\n\n"
    
    await callback.message.edit_text(text, reply_markup=get_reminder_list_keyboard(reminders, language))

@dp.callback_query(F.data.startswith("view_"))
async def view_reminder(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    r_id = int(callback.data.split("_")[1])
    reminders = await get_reminders_db(user_id)
    reminder = next((r for r in reminders if r[0] == r_id), None)
    
    if not reminder:
        await callback.message.edit_text(texts['reminder_not_found'], reply_markup=get_main_menu(language))
        return
    
    _, r_text, r_time, r_repeat = reminder
    dt = datetime.fromisoformat(r_time)
    repeat_text = texts['daily'] if r_repeat == 'daily' else texts['weekly'] if r_repeat == 'weekly' else texts['none']
    
    await callback.message.edit_text(
        texts['reminder_view'].format(
            id=r_id,
            text=r_text,
            date=dt.strftime('%d.%m.%Y'),
            time=dt.strftime('%H:%M'),
            repeat=repeat_text
        ),
        reply_markup=get_reminder_action_keyboard(r_id, language)
    )

@dp.callback_query(F.data.startswith("edit_"))
async def edit_reminder(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    action = callback.data.split("_")
    
    if len(action) == 2:
        r_id = int(action[1])
        await callback.message.edit_text(
            texts['edit_what'].format(id=r_id),
            reply_markup=get_edit_choice_keyboard(r_id, language)
        )
    elif len(action) == 3:
        r_id = int(action[2])
        if action[1] == "text":
            await callback.message.edit_text(texts['edit_text'])
            await state.update_data(edit_id=r_id, edit_type='text')
            await state.set_state(ReminderState.editing_reminder)
        elif action[1] == "time":
            await callback.message.edit_text(texts['edit_time'])
            await state.update_data(edit_id=r_id, edit_type='time')
            await state.set_state(ReminderState.editing_reminder)

@dp.message(ReminderState.editing_reminder)
async def process_edit(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    user_data = await state.get_data()
    r_id = user_data.get('edit_id')
    edit_type = user_data.get('edit_type')
    
    if edit_type == 'text':
        await update_reminder_db(r_id, text=message.text)
        await message.answer(texts['text_updated'], reply_markup=get_main_menu(language))
    elif edit_type == 'time':
        match = re.match(r"^([0-1]?[0-9]|2[0-3]):[0-5][0-9]$", message.text.strip())
        if not match:
            await message.answer(texts['invalid_time'])
            return
        
        hour, minute = map(int, message.text.strip().split(':'))
        reminders = await get_reminders_db(user_id)
        reminder = next((r for r in reminders if r[0] == r_id), None)
        
        if reminder:
            _, _, r_time, r_repeat = reminder
            remind_dt = datetime.fromisoformat(r_time)
            new_time = remind_dt.replace(hour=hour, minute=minute)
            timezone = await get_user_timezone(user_id)
            
            await update_reminder_db(r_id, remind_time=new_time.isoformat())
            
            async with aiosqlite.connect(DB_NAME) as db:
                cursor = await db.execute("SELECT text FROM reminders WHERE id = ?", (r_id,))
                result = await cursor.fetchone()
                text = result[0] if result else "Reminder"
            
            add_job_to_scheduler(user_id, text, new_time, r_id, r_repeat, timezone, language)
            await message.answer(texts['time_updated'], reply_markup=get_main_menu(language))
    
    await state.clear()

@dp.callback_query(F.data.startswith("del_"))
async def delete_reminder(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    r_id = int(callback.data.split("_")[1])
    await delete_reminder_db(r_id)
    
    try:
        scheduler.remove_job(f"reminder_{r_id}")
    except:
        pass
    
    await callback.message.edit_text(
        texts['reminder_deleted'].format(id=r_id),
        reply_markup=get_main_menu(language)
    )

@dp.callback_query(F.data == "settings")
async def settings_menu(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    language = await get_user_language(user_id)
    timezone = await get_user_timezone(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    await callback.message.edit_text(
        texts['settings'].format(timezone=timezone, language=language.upper()),
        reply_markup=get_settings_keyboard(language)
    )

@dp.callback_query(F.data == "change_timezone")
async def change_timezone(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    language = await get_user_language(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    await callback.message.edit_text(
        texts['change_timezone'],
        reply_markup=get_timezone_keyboard()
    )

@dp.callback_query(F.data == "change_language")
async def change_language(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "📝 SELECT LANGUAGE / ВЫБЕРИТЕ ЯЗЫК:\n\nAll bot messages will be in this language:",
        reply_markup=get_language_keyboard()
    )

@dp.callback_query(F.data == "back_menu")
async def back_menu(callback: types.CallbackQuery):
    """Возврат в главное меню из любого места"""
    user_id = callback.from_user.id
    language = await get_user_language(user_id)
    timezone = await get_user_timezone(user_id)
    texts = LANGUAGES.get(language, LANGUAGES['ru'])
    
    await callback.message.edit_text(
        texts['main_menu'].format(timezone=timezone, language=language.upper()),
        reply_markup=get_main_menu(language)
    )

@dp.callback_query(F.data == "help")
async def help_callback(callback: types.CallbackQuery):
    await cmd_help(callback.message)

# --- ЗАПУСК ---
async def main():
    await init_db()
    scheduler.start()
    await load_jobs_from_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен")