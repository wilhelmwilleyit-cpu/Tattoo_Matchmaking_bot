"""InkFlow — бот для тату-мастеров и клиентов (v3.4 + звездные цены)."""
import asyncio
import logging
import os
import re
from datetime import datetime, timedelta
from html import escape as _html_escape
from io import BytesIO
from pathlib import Path

import qrcode
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.types import (InlineKeyboardMarkup, InlineKeyboardButton,
                            ReplyKeyboardMarkup, KeyboardButton,
                            BufferedInputFile, InputMediaPhoto, LabeledPrice)
import db

# ============ CONFIG ============
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()]
CONTACT = os.getenv("CONTACT", "@admin")
PROXY_URL = os.getenv("PROXY_URL", "").strip() or None
BOT_USERNAME = os.getenv("BOT_USERNAME", "").strip().lstrip("@")
YOOKASSA_ENABLED = os.getenv("YOOKASSA_ENABLED", "false").lower() == "true"
YOOKASSA_SHOP_ID = os.getenv("YOOKASSA_SHOP_ID", "").strip()
YOOKASSA_SECRET_KEY = os.getenv("YOOKASSA_SECRET_KEY", "").strip()
YOOKASSA_RETURN_URL = os.getenv("YOOKASSA_RETURN_URL", "").strip()

if not BOT_TOKEN: raise ValueError("BOT_TOKEN не задан")
if not ADMIN_IDS: raise ValueError("ADMIN_IDS не задан")

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger(__name__)

if PROXY_URL:
    bot = Bot(token=BOT_TOKEN, session=AiohttpSession(proxy=PROXY_URL),
              default=DefaultBotProperties(parse_mode="HTML"))
else:
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher(storage=MemoryStorage())

WEEKDAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
HELP_TEXT = ("📖 <b>InkFlow — помощь</b>\n\n"
             "🤖 <b>Клиенту:</b> 🔍 найти мастера, ❤️ избранное, 📅 записаться, ⭐ отзыв, /my_bookings\n\n"
             "👨‍🎨 <b>Мастеру:</b> 🎨 стать мастером → кабинет, ссылка, записи, 💎 Pro, 🚀 Boost\n\n"
             "📄 Условия и оферта: /offer\n\n"
             f"💬 Поддержка: {CONTACT}")

def esc(s):
    return _html_escape(str(s or ""), quote=False)

def build_offer_text(part: int = 1):
    sn = db.get_setting("service_name", "InkFlow")
    owner = db.get_setting("owner_name", "[ФИО не указано]")
    inn = db.get_setting("owner_inn", "[ИНН не указан]")
    email = db.get_setting("owner_email", "[email не указан]")
    ver = db.get_setting("offer_version", "1.0")
    upd = db.get_setting("offer_updated_at", "2026-10-20")
    header = (f"📄 <b>Публичная оферта</b>\n<b>{esc(sn)}</b> · версия {esc(ver)} · обновлено {esc(upd)}\n"
              f"Исполнитель: {esc(owner)} · ИНН {esc(inn)}\nКонтакт: {esc(email)}\n\n")
    body1 = """<b>1. Общие положения</b>
1.1. Настоящий документ является публичной офертой (ст. 435, 437 ГК РФ) и определяет условия использования сервиса «{sn}» — Telegram-бота, доступного по адресу @{bot}.
1.2. Исполнитель: {owner}, ИНН {inn}, применяющий специальный налоговый режим «Налог на профессиональный доход» (ФЗ-422 от 27.11.2018).
1.3. Акцептом оферты (полным и безоговорочным принятием) является любое из действий: команда /start, регистрация в боте, оплата платных услуг.
1.4. С момента акцепта между Пользователем и Исполнителем заключается договор на условиях настоящей оферты.

<b>2. Термины</b>
2.1. <b>Сервис</b> — Telegram-бот «{sn}», доступный через @{bot}.
2.2. <b>Пользователь</b> — любое лицо, использующее Сервис (клиент или мастер).
2.3. <b>Мастер</b> — пользователь, предоставляющий услуги татуировки и прошедший регистрацию в качестве мастера.
2.4. <b>Клиент</b> — пользователь, ищущий мастера и/или записывающийся на консультацию.
2.5. <b>Платные услуги</b> — Boost (продвижение в поиске) и Pro (подписка с расширенными возможностями).

<b>3. Предмет оферты</b>
3.1. Исполнитель предоставляет Пользователю доступ к функционалу Сервиса:
    • Поиск мастеров по городу;
    • Запись на консультацию;
    • Ведение профиля мастера (портфолио, расписание, отзывы);
    • Приём отзывов и ответы на них;
    • Платное продвижение (Boost) и подписка (Pro).
3.2. Исполнитель оказывает только <b>информационно-технические услуги</b>. Он не является стороной сделки между Мастером и Клиентом, не несёт ответственности за качество услуг татуировки.
3.3. Все расчёты за услуги татуировки происходят напрямую между Мастером и Клиентом, минуя Сервис.""".format(
        sn=esc(sn), bot=esc(BOT_USERNAME or "bot"), owner=esc(owner), inn=esc(inn))
    body2 = """<b>4. Порядок оказания услуг</b>
4.1. Доступ к базовому функционалу предоставляется бесплатно.
4.2. Платные услуги активируются после оплаты:
    • Через Telegram Stars — автоматически в течение 1 минуты;
    • Через ЮKassa (если включена) — автоматически после подтверждения платежа.
4.3. Срок действия платных услуг:
    • Boost — 7 или 30 дней с момента активации;
    • Pro — 30 дней с момента активации;
    • VIP — бессрочно (выдаётся только администратором).
4.4. Услуги считаются оказанными надлежащим образом с момента активации.

<b>5. Цены и оплата</b>
5.1. Стоимость услуг указана в интерфейсе бота до момента оплаты.
5.2. Исполнитель вправе изменять цены. Изменение не влияет на уже оплаченные услуги.
5.3. Все платежи — в рублях или Telegram Stars.

<b>6. Возврат средств</b>
6.1. Возврат за услуги, оплаченные через Telegram Stars, <b>не производится</b> — согласно правилам Telegram цифровые товары возврату не подлежат.
6.2. Возврат за услуги, оплаченные через ЮKassa, возможен в течение 24 часов с момента оплаты, если услуга не была фактически использована (не активирована).
6.3. Заявка на возврат — на {email} с указанием номера платежа и причины.

<b>7. Права и обязанности сторон</b>
7.1. <b>Исполнитель обязуется:</b>
    • Обеспечивать работоспособность Сервиса (за исключением техработ);
    • Не передавать персональные данные третьим лицам;
    • Своевременно активировать оплаченные услуги.
7.2. <b>Исполнитель вправе:</b>
    • Изменять функционал Сервиса;
    • Блокировать аккаунты за нарушение правил;
    • Отказывать в обслуживании без объяснения причин (для новых пользователей).
7.3. <b>Пользователь обязуется:</b>
    • Предоставлять достоверную информацию;
    • Не использовать Сервис для спама, мошенничества, оскорблений;
    • Не пытаться взломать или нарушить работу Сервиса.
7.4. <b>Мастер обязуется:</b>
    • Оказывать услуги качественно и в заявленные сроки;
    • Своевременно подтверждать или отклонять записи;
    • Не передавать личную ссылку третьим лицам.""".format(email=esc(email))
    body3 = """<b>8. Ответственность</b>
8.1. Сервис предоставляется «как есть». Исполнитель не гарантирует бесперебойную работу, но прикладывает разумные усилия для этого.
8.2. Исполнитель не несёт ответственности за:
    • Качество услуг, оказываемых Мастерами;
    • Действия или бездействие Клиентов и Мастеров;
    • Перебои в работе Telegram, платёжных сервисов, интернет-провайдеров;
    • Упущенную выгоду Пользователя.
8.3. Максимальная ответственность Исполнителя ограничена суммой, фактически уплаченной Пользователем за последние 30 дней.

<b>9. Персональные данные</b>
9.1. Обработка персональных данных осуществляется в соответствии с ФЗ-152 «О персональных данных».
9.2. Исполнитель собирает: Telegram ID, имя, username, город, телефон (для мастеров), данные о записях.
9.3. Данные используются исключительно для оказания услуг.
9.4. Данные не передаются третьим лицам, кроме случаев, предусмотренных законом.
9.5. Удаление данных — по запросу на {email}. Срок удаления — до 30 дней.

<b>10. Форс-мажор</b>
10.1. Стороны освобождаются от ответственности при обстоятельствах непреодолимой силы: стихийные бедствия, военные действия, блокировки Telegram, санкции, сбои платёжных систем, действия органов власти.
10.2. При наступлении форс-мажора Исполнитель обязуется уведомить Пользователей через канал бота.

<b>11. Разрешение споров</b>
11.1. Все споры решаются путём переговоров через {email}.
11.2. Срок ответа на претензию — 10 рабочих дней.
11.3. При недостижении согласия — в суде по месту регистрации Исполнителя в соответствии с законодательством РФ.

<b>12. Срок действия и изменение оферты</b>
12.1. Оферта действует бессрочно до момента отзыва Исполнителем.
12.2. Исполнитель вправе изменять оферту. Новая версия публикуется в боте с указанием версии и даты.
12.3. Продолжение использования Сервиса после публикации новой версии = принятие новых условий.

<b>13. Заключительные положения</b>
13.1. Во всём, что не предусмотрено офертой, стороны руководствуются законодательством РФ.
13.2. Если какое-либо положение оферты будет признано недействительным, остальные положения продолжают действовать.

<b>14. Реквизиты Исполнителя</b>
{owner}
ИНН: {inn}
Email: {email}
Сервис: {sn} (@{bot})

📅 Версия {ver} от {upd}""".format(owner=esc(owner), inn=esc(inn), email=esc(email), sn=esc(sn), bot=esc(BOT_USERNAME or "bot"), ver=esc(ver), upd=esc(upd))
    if part == 1: return header + body1
    elif part == 2: return body2 + "\n\n<i>⏩ Продолжение ниже</i>"
    elif part == 3: return body3
    else: return header + body1 + "\n\n" + body2 + "\n\n" + body3

# ============ FSM ============
class MasterApp(StatesGroup):
    city, phone, experience, about, confirm = [State() for _ in range(5)]

class ScheduleForm(StatesGroup):
    set_start, set_end = State(), State()

class DurationForm(StatesGroup):
    set_duration = State()

class BlockForm(StatesGroup):
    set_date, set_start, set_end, set_reason = [State() for _ in range(4)]

class WorkForm(StatesGroup):
    set_title, set_description, upload_photos = [State() for _ in range(3)]

class BookingForm(StatesGroup):
    pick_date, set_name, set_phone, set_comment, confirm = [State() for _ in range(5)]

class ProfileForm(StatesGroup):
    set_name, set_address, set_phone, set_about, set_avatar = [State() for _ in range(5)]

class CityForm(StatesGroup):
    set_city = State()

class ReviewForm(StatesGroup):
    set_text = State()

class ReviewReplyForm(StatesGroup):
    set_text = State()

class AdminForm(StatesGroup):
    set_limit, set_pro_price, set_boost_week, set_boost_month, broadcast = [State() for _ in range(5)]
    search_master = State()
    set_owner_name = State()
    set_owner_inn = State()
    set_owner_email = State()
    set_offer_version = State()
    set_pro_price_stars = State()
    set_boost_week_stars = State()
    set_boost_month_stars = State()

# ============ UTILS ============
def is_admin(uid): return uid in ADMIN_IDS
def btn(text, data): return InlineKeyboardButton(text=text, callback_data=data)
def kb(*rows): return InlineKeyboardMarkup(inline_keyboard=list(rows))

def back(target="menu"):
    m = {"menu": ("⬅️ В меню", "back_to_menu"),
         "cabinet": ("⬅️ В кабинет", "master_cabinet"),
         "admin": ("⬅️ В админку", "admin_panel"),
         "schedule": ("⬅️ К расписанию", "mc_schedule"),
         "portfolio": ("⬅️ К работам", "mc_portfolio"),
         "master": ("⬅️ К мастерам", "admin_masters"),
         "favorites": ("⬅️ К избранному", "my_favorites")}
    l, d = m.get(target, m["menu"]); return [btn(l, d)]

def grid(items, cols, prefix, label_fn=str):
    rows, row = [], []
    for x in items:
        row.append(btn(label_fn(x), f"{prefix}{x}"))
        if len(row) == cols:
            rows.append(row); row = []
    if row: rows.append(row)
    return rows

def fmt_date(s):
    months = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
    try: dt = datetime.strptime(s, "%Y-%m-%d"); return f"{dt.day} {months[dt.month-1]}"
    except Exception: return s

def booking_dt(b): return datetime.strptime(f"{b['booking_date']} {b['booking_time']}", "%Y-%m-%d %H:%M")

def can_cancel(b):
    try: return (booking_dt(b) - datetime.now()).total_seconds() / 3600 >= 6
    except Exception: return False

def next14():
    t = datetime.now().date()
    return [(t + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(14)]

def qr_png(data):
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=2)
    qr.add_data(data); qr.make(fit=True)
    buf = BytesIO(); qr.make_image(fill_color="black", back_color="white").save(buf, "PNG")
    return buf.getvalue()

def _parse_time(s):
    try:
        h, m = map(int, s.split(":"))
        if 0 <= h < 24 and 0 <= m < 60: return f"{h:02d}:{m:02d}"
    except Exception: pass
    return None

async def notify_admins(text, markup=None):
    for aid in ADMIN_IDS:
        try: await bot.send_message(aid, text, reply_markup=markup)
        except Exception as e: log.warning(f"adm {aid}: {e}")

async def safe_edit(msg, text, markup=None, no_preview=True):
    try:
        await msg.edit_text(text, reply_markup=markup, disable_web_page_preview=no_preview); return
    except Exception: pass
    try: await msg.delete()
    except Exception: pass
    try: await bot.send_message(msg.chat.id, text, reply_markup=markup, disable_web_page_preview=no_preview)
    except Exception: pass

# ============ KEYBOARDS ============
def make_reply_kb(is_master, is_adm=False):
    second = ([KeyboardButton(text="👤 Кабинет"), KeyboardButton(text="📊 Статус")] if is_master
              else [KeyboardButton(text="🔍 Найти мастера"), KeyboardButton(text="📊 Статус")])
    rows = [[KeyboardButton(text="📋 Меню"), second[0]]]
    rows.append([second[1], KeyboardButton(text="❓ Помощь")])
    if is_adm:
        rows.append([KeyboardButton(text="👑 Админка")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True, is_persistent=True)

def menu_inline(is_master, is_adm=False):
    rows = []
    if is_master:
        rows += [[btn("👤 Мой кабинет", "master_cabinet")],
                 [btn("🔗 Моя ссылка", "mc_link")],
                 [btn("💎 Тариф и Boost", "mc_billing")]]
    else:
        rows.append([btn("🎨 Стать мастером", "become_master")])
    if is_adm: rows.append([btn("👑 Админка", "admin_panel")])
    rows.append([btn("📄 Оферта", "offer"), btn("❓ Помощь", "help")])
    return kb(*rows)

def client_menu():
    return kb([btn("🔍 Найти мастера", "find_master")],
              [btn("❤️ Избранное", "my_favorites")],
              [btn("📅 Мои записи", "my_bookings_menu")],
              [btn("🏙 Сменить город", "change_city")],
              [btn("📄 Оферта", "offer"), btn("❓ Помощь", "help")])

def master_cabinet():
    return kb(
        [btn("📅 Записи", "mc_bookings"), btn("📜 История", "mc_history")],
        [btn("👥 Клиенты", "mc_clients"), btn("⭐ Отзывы", "mc_reviews")],
        [btn("📊 Аналитика", "mc_analytics"), btn("📈 Переходы", "mc_traffic")],
        [btn("🗓 Расписание", "mc_schedule")],
        [btn("🚫 Закрыть слот", "mc_quick_close")],
        [btn("📸 Портфолио", "mc_portfolio"), btn("🚫 Блокировки", "mc_blocks")],
        [btn("👤 Профиль", "mc_settings"), btn("🔗 Моя ссылка", "mc_link")],
        [btn("💎 Тариф и Boost", "mc_billing")],
        # 👇 НОВАЯ КНОПКА
        [InlineKeyboardButton(text="🖨 InkFlow Stencil", url="https://t.me/InkFlowStencil_bot?start=from_master")],
        back("menu")
    )

def back_menu(): return kb(back("menu"))
def back_cabinet(): return kb(back("cabinet"))
def back_favorites(): return kb(back("favorites"))

def app_confirm(): return kb([btn("✅ Отправить", "ma_send"), btn("❌ Отмена", "ma_cancel")])
def link_kb(): return kb([btn("📸 QR-код", "mc_qr")], back("cabinet"))
def booking_confirm_kb(): return kb([btn("✅ Подтвердить", "bk_user_confirm"), btn("❌ Отмена", "bk_cancel_flow")])

def rating_kb(bid):
    return kb([btn(f"{i}⭐", f"rate_{bid}_{i}") for i in range(1, 6)],
              [btn("❌ Пропустить", f"rate_{bid}_skip")])

def work_upload_kb(): return kb([btn("✅ Готово", "wk_done"), btn("❌ Отмена", "wk_cancel")])

def work_view_kb(wid, idx, total):
    return kb([btn("⬅️ Работа", f"wk_nav_{idx-1}") if idx > 0 else btn(" ", "wk_noop"),
               btn(f"{idx+1}/{total}", "wk_noop"),
               btn("Работа ➡️", f"wk_nav_{idx+1}") if idx < total-1 else btn(" ", "wk_noop")],
              [btn("🗑 Удалить", f"wk_del_{wid}")], [btn("⬅️ К списку", "mc_portfolio")])

def portfolio_list_kb(works):
    rows = [[btn(f"🖼 {(w['title'] or 'Работа')[:40]} · {w.get('photos_count',0)} фото",
                 f"wk_view_{w['id']}")] for w in works[:20]]
    rows.append([btn("➕ Добавить работу", "wk_add")]); rows.append(back("cabinet"))
    return kb(*rows)

def dates_kb(dates, prefix="bkdate_", cols=3, cancel="bk_cancel_flow"):
    rows = grid(dates, cols, prefix, lambda d: datetime.strptime(d, "%Y-%m-%d").strftime("%d.%m"))
    if cancel: rows.append([btn("❌ Отмена", cancel)])
    return kb(*rows)

def slots_kb(slots, prefix="bktime_"):
    rows = grid(slots, 4, prefix); rows.append([btn("⬅️ Другая дата", "bk_back_dates")])
    return kb(*rows)

def schedule_kb(schedule):
    names = ["Пн","Вт","Ср","Чт","Пт","Сб","Вс"]
    rows = [[btn(f"✅ {names[d['weekday']]} {d['start_time']}-{d['end_time']}"
                 if d["is_active"] else f"❌ {names[d['weekday']]} выходной",
                 f"sch_edit_{d['weekday']}")] for d in schedule]
    rows.append([btn("⏱ Длительность", "sch_duration")]); rows.append(back("cabinet"))
    return kb(*rows)

def day_edit_kb(wd, active):
    rows = []
    if active:
        rows.append([btn("❌ Сделать выходным", f"sch_toggle_{wd}")])
        rows.append([btn("🕐 Изменить время", f"sch_settime_{wd}")])
    else:
        rows.append([btn("✅ Сделать рабочим", f"sch_toggle_{wd}")])
    rows.append(back("schedule")); return kb(*rows)

def qc_dates_kb(dates):
    rows = grid(dates, 4, "qc_date_", lambda d: datetime.strptime(d, "%Y-%m-%d").strftime("%d.%m"))
    rows.append(back("cabinet")); return kb(*rows)

def qc_slots_kb(date, slots, blocked):
    rows, row = [], []
    for s in slots:
        row.append(btn(f"🔒 {s}" if s in blocked else f"🚫 {s}",
                       f"qc_unblock_{date}_{s}" if s in blocked else f"qc_block_{date}_{s}"))
        if len(row) == 4: rows.append(row); row = []
    if row: rows.append(row)
    rows.append([btn("🔄 Обновить", f"qc_date_{date}")])
    rows.append([btn("⬅️ Другая дата", "mc_quick_close")])
    return kb(*rows)

def blocks_kb(blocks):
    rows = []
    for b in blocks[:20]:
        lbl = f"🚫 {b['block_date']} {b['start_time']}-{b['end_time']}"
        if b.get("reason"): lbl += f" · {b['reason'][:20]}"
        rows.append([btn(lbl, f"blk_view_{b['id']}")])
    rows.append([btn("➕ Добавить", "blk_add")]); rows.append(back("cabinet"))
    return kb(*rows)

def block_actions_kb(bid): return kb([btn("🗑 Удалить", f"blk_del_{bid}")])

def settings_kb(m):
    return kb([btn(f"👤 Имя: {(m.get('display_name') or 'не задано')[:25]}", "prof_name")],
              [btn(f"📍 Адрес: {(m.get('address') or 'не задано')[:25]}", "prof_address")],
              [btn(f"📞 Телефон: {(m.get('phone') or 'не задано')[:25]}", "prof_phone")],
              [btn(f"💬 О себе: {(m.get('about') or 'не задано')[:25]}", "prof_about")],
              [btn("📷 Фото профиля" + (" ✅" if m.get("avatar_bytes") else ""), "prof_avatar_menu")],
              back("cabinet"))

def profile_edit_kb(has):
    rows = []
    if has: rows += [[btn("🔄 Обновить", "prof_avatar")], [btn("🗑 Удалить", "prof_avatar_del")]]
    else: rows.append([btn("📷 Загрузить", "prof_avatar")])
    rows.append([btn("⬅️ К профилю", "mc_settings")]); return kb(*rows)

def master_booking_kb(bid, status, idx, total):
    rows = []
    if status == "pending":
        rows.append([btn("✅ Подтвердить", f"bk_confirm_{bid}"),
                     btn("❌ Отклонить", f"bk_reject_{bid}")])
    if status in ("pending", "confirmed"):
        rows.append([btn("💬 Написать", f"bk_msg_{bid}")])
        rows.append([btn("🏁 Завершено", f"bk_done_{bid}"),
                     btn("🚫 Отменить", f"bk_cancel_{bid}")])
    rows.append([btn("⬅️", f"mbb_nav_{idx-1}") if idx > 0 else btn(" ", "mbb_noop"),
                 btn(f"{idx+1}/{total}", "mbb_noop"),
                 btn("➡️", f"mbb_nav_{idx+1}") if idx < total-1 else btn(" ", "mbb_noop")])
    rows.append(back("cabinet")); return kb(*rows)

def master_history_kb(idx, total):
    return kb([btn("⬅️", f"mbh_nav_{idx-1}") if idx > 0 else btn(" ", "mbh_noop"),
               btn(f"{idx+1}/{total}", "mbh_noop"),
               btn("➡️", f"mbh_nav_{idx+1}") if idx < total-1 else btn(" ", "mbh_noop")],
              back("cabinet"))

def client_booking_kb(bid, status, has_rev, can_c, idx, total):
    rows = []
    if status in ("pending", "confirmed") and can_c:
        rows.append([btn("❌ Отменить", f"cl_cancel_{bid}")])
    if status == "done" and not has_rev:
        rows.append([btn("⭐ Оставить отзыв", f"leave_review_{bid}")])
    rows.append([btn("⬅️", f"clb_nav_{idx-1}") if idx > 0 else btn(" ", "clb_noop"),
                 btn(f"{idx+1}/{total}", "clb_noop"),
                 btn("➡️", f"clb_nav_{idx+1}") if idx < total-1 else btn(" ", "clb_noop")])
    rows.append(back("menu")); return kb(*rows)

def client_master_card(code):
    return kb([btn("📅 Записаться", f"client_book_{code}")],
              [btn("📸 Работы", f"client_portfolio_{code}"),
               btn("⭐ Отзывы", f"client_reviews_{code}")],
              [btn("ℹ️ О мастере", f"client_about_{code}")],
              [btn("❤️ В избранное", f"fav_add_{code}")])

def client_master_card_with_fav(code, is_fav):
    fav_btn = (btn("💔 Убрать из избранного", f"fav_del_{code}") if is_fav
               else btn("❤️ В избранное", f"fav_add_{code}"))
    return kb([btn("📅 Записаться", f"client_book_{code}")],
              [btn("📸 Работы", f"client_portfolio_{code}"),
               btn("⭐ Отзывы", f"client_reviews_{code}")],
              [btn("ℹ️ О мастере", f"client_about_{code}")],
              [fav_btn])

def master_browser_kb(code, idx, total, is_fav=False):
    fav_btn = (btn("💔 Убрать из избранного", f"fav_del_{code}") if is_fav
               else btn("❤️ В избранное", f"fav_add_{code}"))
    return kb([btn("⬅️", f"mbr_prev_{idx-1}") if idx > 0 else btn(" ", "mbr_noop"),
               btn(f"{idx+1}/{total}", "mbr_noop"),
               btn("➡️", f"mbr_next_{idx+1}") if idx < total-1 else btn(" ", "mbr_noop")],
              [btn("📅 Записаться", f"client_book_{code}")],
              [btn("📸 Работы", f"client_portfolio_{code}"),
               btn("⭐ Отзывы", f"client_reviews_{code}")],
              [btn("ℹ️ О мастере", f"client_about_{code}")],
              [fav_btn],
              back("menu"))

def favorites_list_kb(favorites):
    rows = []
    today = datetime.now().strftime("%Y-%m-%d")
    for f in favorites[:30]:
        mark = ""
        if f.get("is_vip"): mark += "👑"
        if f.get("is_promoted") and (f.get("promoted_until") or "") >= today:
            mark += "🚀"
        name = f.get("display_name") or "Мастер"
        city = f.get("city") or "—"
        rows.append([btn(f"{mark} {name} · {city}"[:60], f"mbr_from_fav_{f['link_code']}")])
    rows.append(back("menu"))
    return kb(*rows)

def portfolio_browser_kb(code, idx, total):
    return kb([btn("⬅️", f"portf_nav_{code}_{idx-1}") if idx > 0 else btn(" ", "portf_noop"),
               btn(f"{idx+1}/{total}", "portf_noop"),
               btn("➡️", f"portf_nav_{code}_{idx+1}") if idx < total-1 else btn(" ", "portf_noop")],
              [btn("⬅️ К карточке", f"client_about_{code}")])

def reviews_browser_kb(code, idx, total):
    return kb([btn("⬅️", f"rev_nav_{code}_{idx-1}") if idx > 0 else btn(" ", "rev_noop"),
               btn(f"{idx+1}/{total}", "rev_noop"),
               btn("➡️", f"rev_nav_{code}_{idx+1}") if idx < total-1 else btn(" ", "rev_noop")],
              [btn("⬅️ К карточке", f"client_about_{code}")])

def master_review_actions_kb(rid, has_reply):
    return None if has_reply else kb([btn("💬 Ответить", f"rev_reply_{rid}")])

def analytics_kb(): return kb([btn("🔄 Обновить", "mc_analytics")], back("cabinet"))

PRODUCTS = {"pro": ("💎 Pro — 30 дней", 490, 400, "pro", 30),
            "boost_week": ("🚀 Boost — 7 дней", 500, 400, "boost", 7),
            "boost_month": ("🚀 Boost — 30 дней", 1200, 1000, "boost", 30)}

def billing_kb(m, is_pro, is_boost, is_vip=False):
    rows = []
    if is_vip:
        rows.append([btn("👑 VIP — безлимит навсегда ✅", "bill_noop")])
    else:
        rows.append([btn(f"💎 Pro до {m.get('pro_until')} ✅", "bill_noop") if is_pro
                     else btn("💎 Pro — 30 дней", "bill_choose_pro")])
        if is_boost:
            rows.append([btn(f"🚀 Boost до {m.get('promoted_until')} ✅", "bill_noop")])
        else:
            rows.append([btn("🚀 Boost — 7 дней", "bill_choose_boost_week")])
            rows.append([btn("🚀 Boost — 30 дней", "bill_choose_boost_month")])
    rows.append([btn("📋 Мои платежи", "bill_history")]); rows.append(back("cabinet"))
    return kb(*rows)

def payment_methods_kb(product, price_rub, price_stars):
    show_yk = db.get_setting("yookassa_visible", "0") == "1"
    rows = []
    if show_yk:
        rows.append([btn(f"💳 Картой — {price_rub}₽", f"bill_buy_{product}")])
    rows.append([btn(f"⭐ Звёздами — {price_stars}⭐", f"bill_buy_{product}_stars")])
    rows.append([btn("⬅️ Назад", "mc_billing")])
    return kb(*rows)

def payment_kb(pid): return kb([btn("✅ Оплачено", f"pay_paid_{pid}")], [btn("❌ Отменить", f"pay_cancel_{pid}")])
def app_action_kb(aid): return kb([btn("✅ Одобрить", f"app_approve_{aid}"), btn("❌ Отклонить", f"app_reject_{aid}")])

def admin_panel():
    yk = db.get_setting("yookassa_visible", "0") == "1"
    yk_btn = btn("💳 ЮKassa: ✅ вкл" if yk else "💳 ЮKassa: ❌ выкл", "adm_toggle_yk")
    return kb([btn("📩 Заявки", "admin_apps"), btn("🎨 Мастера", "admin_masters")],
              [btn("🔍 Поиск мастера", "admin_search")],
              [btn("💰 Платежи", "admin_payments"), btn("📈 Реклама", "admin_ad_stats")],
              [yk_btn],
              [btn("📊 Статистика", "admin_stats_bot")],
              [btn("⚙️ Настройки", "admin_settings")],
              [btn("📄 Реквизиты оферты", "adm_offer")],
              [btn("📢 Рассылка", "admin_broadcast")],
              back("menu"))

def admin_masters_kb(masters):
    today = datetime.now().strftime("%Y-%m-%d")
    rows = []
    for m in masters[:30]:
        mark = ""
        if m.get("is_vip"): mark += "👑"
        if m.get("is_pro") and (m.get("pro_until") or "") >= today: mark += "💎"
        if m.get("is_promoted") and (m.get("promoted_until") or "") >= today: mark += "🚀"
        if not m.get("is_active", 1): mark += "🚫"
        rows.append([btn(f"{mark} {m.get('display_name') or 'Мастер'} · {m.get('bookings_count',0)} записей"[:60],
                         f"adm_m_{m['user_id']}")])
    rows.append(back("admin")); return kb(*rows)

def admin_master_card_kb(uid, active, is_pro, is_boost, is_vip=False):
    return kb(
        [btn("❌ Снять VIP" if is_vip else "👑 Выдать VIP (навсегда)",
             f"adm_unvip_{uid}" if is_vip else f"adm_vip_{uid}")],
        [btn("❌ Снять Pro" if is_pro else "💎 Выдать Pro 30д",
             f"adm_unpro_{uid}" if is_pro else f"adm_pro30_{uid}")],
        [btn("❌ Снять Boost" if is_boost else "🚀 Выдать Boost 30д",
             f"adm_unboost_{uid}" if is_boost else f"adm_boost30_{uid}")],
        [btn("🚫 Деактивировать" if active else "✅ Активировать",
             f"adm_block_{uid}" if active else f"adm_unblock_{uid}")],
        back("master"))

def admin_settings_kb(s):
    return kb(
        [btn(f"📊 Лимит записей: {s.get('free_booking_limit','15')}", "adm_set_limit")],
        [btn(f"💎 Pro (₽): {s.get('pro_price_rub','490')}", "adm_set_pro_price")],
        [btn(f"💎 Pro (⭐): {s.get('pro_price_stars','400')}", "adm_set_pro_stars")],
        [btn(f"🚀 Boost 7д (₽): {s.get('boost_week_price_rub','500')}", "adm_set_boost_week")],
        [btn(f"🚀 Boost 7д (⭐): {s.get('boost_week_price_stars','400')}", "adm_set_boost_week_stars")],
        [btn(f"🚀 Boost 30д (₽): {s.get('boost_month_price_rub','1200')}", "adm_set_boost_month")],
        [btn(f"🚀 Boost 30д (⭐): {s.get('boost_month_price_stars','1000')}", "adm_set_boost_month_stars")],
        back("admin"))

def admin_payment_kb(pid): return kb([btn("✅ Подтвердить", f"admin_pay_ok_{pid}")], [btn("❌ Отклонить", f"admin_pay_no_{pid}")])
def admin_offer_kb():
    s = db.get_all_settings()
    return kb(
        [btn(f"👤 ФИО: {s.get('owner_name') or '—'}", "adm_edit_owner_name")],
        [btn(f"🆔 ИНН: {s.get('owner_inn') or '—'}", "adm_edit_owner_inn")],
        [btn(f"📧 Email: {s.get('owner_email') or '—'}", "adm_edit_owner_email")],
        [btn(f"📄 Версия: {s.get('offer_version') or '1.0'}", "adm_edit_offer_version")],
        back("admin"))

def offer_download_kb():
    return kb([btn("📥 Скачать полную версию", "offer_download")],
              [btn("⬅️ Назад", "back_to_menu")])





# ============ REPLY-КНОПКИ ============
@dp.message(F.text == "📋 Меню")
async def rk_menu(m: types.Message):
    db.create_or_update_user(m.from_user.id, m.from_user.username, m.from_user.first_name)
    u = db.get_user(m.from_user.id) or {}
    try: await m.delete()
    except Exception: pass
    if u.get("is_master"):
        await m.answer("📋 <b>Меню</b>", reply_markup=menu_inline(True, is_admin(m.from_user.id)))
    else:
        await m.answer(f"🏙 Город: <b>{esc(u.get('user_city')) or '—'}</b>", reply_markup=client_menu())

@dp.message(F.text == "👑 Админка")
async def rk_admin(m: types.Message):
    if not is_admin(m.from_user.id): return
    try: await m.delete()
    except Exception: pass
    await m.answer("👑 <b>Админ-панель</b>", reply_markup=admin_panel())

@dp.message(F.text == "🔍 Найти мастера")
async def rk_find(m: types.Message):
    u = db.get_user(m.from_user.id) or {}
    try: await m.delete()
    except Exception: pass
    if u.get("is_master"):
        await m.answer("Ты мастер — кабинет в «👤 Кабинет»."); return
    await find_master_show(m.chat.id)

@dp.message(F.text == "📊 Статус")
async def rk_status(m: types.Message):
    try: await m.delete()
    except Exception: pass
    u = db.get_user(m.from_user.id) or {}
    if u.get("is_master"):
        master = db.get_master(m.from_user.id) or {}
        link = f"https://t.me/{BOT_USERNAME}?start=m_{master.get('link_code','')}" if BOT_USERNAME else ""
        st = f'👑 <b>Мастер</b>\n\n🔗 <a href="{link}">{link}</a>' if link else "👑 <b>Мастер</b>"
    else:
        app = db.get_last_application(m.from_user.id)
        st = {"pending": "⏳ <b>Заявка на рассмотрении</b>",
              "approved": "✅ <b>Заявка одобрена</b>",
              "rejected": "❌ <b>Заявка отклонена</b>"}.get(
              app and app["status"], f"👤 <b>Клиент</b>\n🏙 {esc(u.get('user_city')) or 'не указан'}")
    await m.answer(f"📊 <b>Статус</b>\n\n{st}", disable_web_page_preview=False)

@dp.message(F.text == "🎨 Стать мастером")
async def rk_become(m: types.Message, state: FSMContext):
    try: await m.delete()
    except Exception: pass
    db.create_or_update_user(m.from_user.id, m.from_user.username, m.from_user.first_name)
    await _start_app(m, state)

@dp.message(F.text == "👤 Кабинет")
async def rk_cab(m: types.Message):
    try: await m.delete()
    except Exception: pass
    u = db.get_user(m.from_user.id)
    if not u or not u.get("is_master"):
        await m.answer("Сначала стань мастером: 🎨"); return
    await m.answer("👤 <b>Кабинет мастера</b>", reply_markup=master_cabinet())

@dp.message(F.text == "❓ Помощь")
async def rk_help(m: types.Message):
    try: await m.delete()
    except Exception: pass
    await m.answer(HELP_TEXT)


# ============ КОМАНДЫ ============
@dp.message(Command("start"))
async def cmd_start(m: types.Message, command: CommandObject, state: FSMContext):
    await state.clear()
    args = command.args or ""
    
    existing_user = db.get_user(m.from_user.id)
    is_new_user = existing_user is None
    db.create_or_update_user(m.from_user.id, m.from_user.username, m.from_user.first_name)

    if args.startswith("ad_"):
        db.log_visit(args, "ad", None, m.from_user.id, is_new_user)
        args = ""
    elif args.startswith("m_"):
        master = db.get_master_by_link(args[2:])
        if master:
            db.log_visit(args, "master", master["user_id"], m.from_user.id, is_new_user)
            return await show_master_card(m, master, state)
        return await m.answer("❌ <b>Мастер не найден</b>")
    elif args.startswith("qr_"):
        master = db.get_master_by_link(args[3:])
        if master:
            db.log_visit(args, "qr", master["user_id"], m.from_user.id, is_new_user)
            return await show_master_card(m, master, state)
        return await m.answer("❌ <b>Мастер не найден</b>")

    if args == "offer":
        await m.answer(build_offer_text(1), disable_web_page_preview=True)
        await m.answer(build_offer_text(2), disable_web_page_preview=True)
        await m.answer(build_offer_text(3), reply_markup=offer_download_kb(), disable_web_page_preview=True)
        return

    u = db.get_user(m.from_user.id)
    is_m = bool(u and u.get("is_master")); is_a = is_admin(m.from_user.id)
    if is_m or is_a:
        await m.answer(f"👋 Привет, {esc(m.from_user.first_name)}!\n\n"
                       f"<b>InkFlow</b> · ты — <b>{'мастер' if is_m else 'админ'}</b>.",
                       reply_markup=make_reply_kb(is_m, is_a)); return
    if not (u and u.get("user_city")):
        await m.answer(f"👋 Привет, {esc(m.from_user.first_name)}!\n\n"
                       f"Это <b>InkFlow</b> — запись к тату-мастерам.\n\n"
                       f"🏙 <b>Из какого ты города?</b>")
        return await state.set_state(CityForm.set_city)
    await m.answer(f"👋 Привет!\n\n🏙 Город: <b>{esc(u['user_city'])}</b>", reply_markup=make_reply_kb(False))
    await m.answer(
        f"📋 Меню:\n\n<i>Используя бот, ты принимаешь </i>📄 <a href=\"https://t.me/{BOT_USERNAME}?start=offer\">оферту</a>.",
        reply_markup=client_menu(), disable_web_page_preview=True)

@dp.message(Command("menu"))
async def cmd_menu(m: types.Message):
    db.create_or_update_user(m.from_user.id, m.from_user.username, m.from_user.first_name)
    u = db.get_user(m.from_user.id) or {}
    if u.get("is_master"):
        await m.answer("📋 <b>Меню мастера</b>", reply_markup=menu_inline(True, is_admin(m.from_user.id)))
    else:
        await m.answer("📋 Меню:", reply_markup=client_menu())

@dp.message(Command("help"))
async def cmd_help(m: types.Message): await m.answer(HELP_TEXT)

@dp.message(Command("offer"))
async def cmd_offer(m: types.Message):
    await m.answer(build_offer_text(1), disable_web_page_preview=True)
    await m.answer(build_offer_text(2), disable_web_page_preview=True)
    await m.answer(build_offer_text(3), reply_markup=offer_download_kb(), disable_web_page_preview=True)

@dp.callback_query(F.data == "offer")
async def cb_offer(c: types.CallbackQuery):
    await safe_edit(c.message, build_offer_text(1))
    await c.message.answer(build_offer_text(2), disable_web_page_preview=True)
    await c.message.answer(build_offer_text(3), reply_markup=offer_download_kb(), disable_web_page_preview=True)
    await c.answer()

@dp.callback_query(F.data == "offer_download")
async def cb_offer_download(c: types.CallbackQuery):
    full = build_offer_text(0)
    plain = re.sub(r"<[^>]+>", "", full)
    file_bytes = plain.encode("utf-8")
    filename = f"offer_{db.get_setting('offer_version', '1.0')}.txt"
    await c.message.answer_document(BufferedInputFile(file_bytes, filename=filename),
        caption=f"📄 Публичная оферта InkFlow — версия {db.get_setting('offer_version', '1.0')}")
    await c.answer("Скачано")

@dp.message(Command("cancel"))
async def cmd_cancel(m: types.Message, state: FSMContext):
    cur = await state.get_state(); await state.clear()
    await m.answer("Отменено." if cur else "Нечего отменять.", reply_markup=back_cabinet() if cur else None)

@dp.message(Command("my_bookings"))
async def cmd_my_bookings(m: types.Message):
    try: await m.delete()
    except Exception: pass
    db.create_or_update_user(m.from_user.id, m.from_user.username, m.from_user.first_name)
    bookings = _client_bookings(m.from_user.id)
    if not bookings:
        return await m.answer("📭 <b>Записей нет</b>\n\nНайти: /start", reply_markup=client_menu())
    await _render_client_booking(m.chat.id, bookings, 0)

# ============ CITY ============
@dp.message(CityForm.set_city)
async def city_set(m: types.Message, state: FSMContext):
    city = (m.text or "").strip()[:100]
    if len(city) < 2: return await m.answer("Полное название.")
    db.set_user_city(m.from_user.id, city); await state.clear()
    await m.answer(f"✅ Город: <b>{esc(city)}</b>", reply_markup=make_reply_kb(False, is_admin(m.from_user.id)))
    await m.answer("📋 Меню:", reply_markup=client_menu())

@dp.callback_query(F.data == "change_city")
async def cb_change_city(c: types.CallbackQuery, state: FSMContext):
    await c.message.answer("🏙 Напиши новый город:")
    await state.set_state(CityForm.set_city); await c.answer()

# ============ INLINE MENU ============
@dp.callback_query(F.data == "help")
async def cb_help(c: types.CallbackQuery):
    await safe_edit(c.message, HELP_TEXT, back_menu()); await c.answer()

@dp.callback_query(F.data == "back_to_menu")
async def cb_back(c: types.CallbackQuery):
    u = db.get_user(c.from_user.id) or {}
    if u.get("is_master"):
        await safe_edit(c.message, "📋 <b>Меню</b>", menu_inline(True, is_admin(c.from_user.id)))
    else: await safe_edit(c.message, "📋 Меню:", client_menu())
    await c.answer()

# ============ APPLICATION ============
async def _start_app(m: types.Message, state: FSMContext):
    ex = db.get_last_application(m.from_user.id)
    if ex and ex["status"] == "pending": return await m.answer("⏳ <b>Заявка уже на рассмотрении</b>")
    u = db.get_user(m.from_user.id)
    if u and u.get("is_master"): return await m.answer("✅ Ты уже мастер.")
    await m.answer("🎨 <b>Заявка на мастера</b>\n\n<b>Шаг 1/4:</b> Город?")
    await state.set_state(MasterApp.city)

@dp.callback_query(F.data == "become_master")
async def cb_become(c: types.CallbackQuery, state: FSMContext):
    await c.message.answer("Начинаем..."); await _start_app(c.message, state); await c.answer()

@dp.message(MasterApp.city)
async def app_city(m: types.Message, state: FSMContext):
    v = (m.text or "").strip()[:100]
    if len(v) < 2: return await m.answer("Полное название.")
    await state.update_data(city=v)
    await m.answer("📞 <b>Шаг 2/4:</b> Телефон или @ник?")
    await state.set_state(MasterApp.phone)

@dp.message(MasterApp.phone)
async def app_phone(m: types.Message, state: FSMContext):
    v = (m.text or "").strip()[:100]
    if len(v) < 4: return await m.answer("Корректный контакт.")
    await state.update_data(phone=v)
    await m.answer("⭐ <b>Шаг 3/4:</b> Опыт?")
    await state.set_state(MasterApp.experience)

@dp.message(MasterApp.experience)
async def app_exp(m: types.Message, state: FSMContext):
    v = (m.text or "").strip()[:50]
    if not v: return await m.answer("Что-нибудь.")
    await state.update_data(experience=v)
    await m.answer("💬 <b>Шаг 4/4:</b> О себе:")
    await state.set_state(MasterApp.about)

@dp.message(MasterApp.about)
async def app_about(m: types.Message, state: FSMContext):
    v = (m.text or "").strip()[:1000]
    if len(v) < 5: return await m.answer("Чуть больше.")
    await state.update_data(about=v); d = await state.get_data()
    await m.answer(f"📋 <b>Проверь:</b>\n\n🏙 <b>{esc(d['city'])}</b>\n📞 <b>{esc(d['phone'])}</b>\n"
                   f"⭐ <b>{esc(d['experience'])}</b>\n💬 {esc(v)}\n\nВсё верно?", reply_markup=app_confirm())
    await state.set_state(MasterApp.confirm)

@dp.callback_query(F.data == "ma_send", MasterApp.confirm)
async def app_send(c: types.CallbackQuery, state: FSMContext):
    d = await state.get_data(); u = c.from_user
    aid = db.save_application(u.id, u.username or "", u.first_name or "", d["city"], d["phone"], d["experience"], d["about"])
    await notify_admins(f"🔔 <b>Новая заявка #{aid}</b>\n\n👤 {esc(u.first_name) or '—'} (@{esc(u.username) or 'нет'})\n"
                        f"🆔 <code>{u.id}</code>\n\n🏙 {esc(d['city'])}\n📞 {esc(d['phone'])}\n⭐ {esc(d['experience'])}\n\n💬 {esc(d['about'])}")
    await state.clear()
    await c.message.edit_text(f"✅ <b>Отправлено</b>\n\nНомер: <code>#{aid}</code>")
    await c.answer("OK")

@dp.callback_query(F.data == "ma_cancel")
async def app_cancel(c: types.CallbackQuery, state: FSMContext):
    await state.clear(); await c.message.edit_text("❌ Отменено."); await c.answer()

# ============ CABINET ============
@dp.callback_query(F.data == "master_cabinet")
async def cab_open(c: types.CallbackQuery, state: FSMContext):
    await state.clear()
    u = db.get_user(c.from_user.id)
    if not u or not u.get("is_master"): return await c.answer("Ты не мастер", show_alert=True)
    m = db.get_master(c.from_user.id)
    if not m: return await c.answer("Нет профиля", show_alert=True)
    name = m.get("display_name") or u.get("first_name") or "Мастер"
    stats = db.get_master_review_stats(c.from_user.id)
    works = db.get_master_works(c.from_user.id)
    stars = "⭐" * int(round(stats["avg"])) if stats["count"] else "—"
    rat = f"⭐ {stars} ({stats['count']})" if stats["count"] else "⭐ Нет отзывов"
    if m.get("is_vip"):
        t_line = "👑 <b>VIP</b> — безлимит записей"
        b_line = "👑 <b>VIP</b> — всегда в топе поиска"
    else:
        if db.master_is_pro(c.from_user.id): t_line = f"💎 <b>Pro</b> до {m.get('pro_until')}"
        else: t_line = f"📊 Записей: <b>{db.count_master_bookings_this_month(c.from_user.id)}/{db.get_free_booking_limit()}</b>"
        b_line = (f"🚀 <b>Boost</b> до {m.get('promoted_until')}" if db.master_is_promoted(c.from_user.id) else "🚀 Boost: нет")
    txt = (f"👤 <b>Кабинет мастера</b>\n\nПривет, <b>{esc(name)}</b>!\n\n"
           f"📸 Работ: <b>{len(works)}</b>\n{rat}\n{t_line}\n{b_line}\n\nУправление:")
    await safe_edit(c.message, txt, master_cabinet()); await c.answer()

# ============ LINK & QR ============
@dp.callback_query(F.data == "mc_link")
async def cb_link(c: types.CallbackQuery):
    m = db.get_master(c.from_user.id)
    if not m: return await c.answer("Нет мастера", show_alert=True)
    if not BOT_USERNAME: return await safe_edit(c.message, "⚠️ Ссылка не настроена", back_cabinet())
    link = f"https://t.me/{BOT_USERNAME}?start=m_{m['link_code']}"
    stats = db.get_master_visits(c.from_user.id, days=30)
    await safe_edit(c.message,
        f"🔗 <b>Твоя ссылка для клиентов</b>\n\n<a href=\"{link}\">{link}</a>\n\n"
        f"<i>Тапни чтобы открыть или скопируй.</i>\n\n"
        f"👀 <b>За 30 дней:</b>\n• Переходов: <b>{stats['master_link']}</b> (уник: {stats['master_link_unique']})\n"
        f"• Новых: <b>{stats['master_link_new']}</b>\n\n"
        f"📸 <b>QR-код:</b> {stats['qr']} переходов",
        link_kb(), no_preview=False)
    await c.answer()

@dp.callback_query(F.data == "mc_qr")
async def cb_qr(c: types.CallbackQuery):
    m = db.get_master(c.from_user.id)
    if not m: return await c.answer("Нет", show_alert=True)
    link = f"https://t.me/{BOT_USERNAME}?start=qr_{m['link_code']}"
    stats = db.get_master_visits(c.from_user.id, days=30)
    await c.bot.send_photo(c.from_user.id, photo=BufferedInputFile(qr_png(link), filename="qr.png"),
                            caption=(f"📸 <b>QR-код записи</b>\n\nРаспечатай и повесь в студии.\n\n"
                                     f"👀 Переходов по QR: <b>{stats['qr']}</b>"),
                            reply_markup=back_cabinet())
    await c.answer()

@dp.callback_query(F.data == "mc_traffic")
async def mc_traffic(c: types.CallbackQuery):
    if not db.get_master(c.from_user.id): return await c.answer("Нет мастера", show_alert=True)
    m = db.get_master(c.from_user.id) or {}
    v = db.get_master_visits(c.from_user.id, days=30)
    link = f"https://t.me/{BOT_USERNAME}?start=m_{m.get('link_code','')}" if BOT_USERNAME else "—"
    qr_link = f"https://t.me/{BOT_USERNAME}?start=qr_{m.get('link_code','')}" if BOT_USERNAME else "—"
    txt = (f"📈 <b>Переходы по ссылкам</b> (30 дней)\n\n"
           f"🔗 <b>Личная ссылка</b>\n<code>{esc(link)}</code>\n"
           f"• Всего: <b>{v['master_link']}</b>\n• Уникальных: <b>{v['master_link_unique']}</b>\n• Новых: <b>{v['master_link_new']}</b>\n\n"
           f"📸 <b>QR-код</b>\n<code>{esc(qr_link)}</code>\n"
           f"• Всего: <b>{v['qr']}</b>\n• Уникальных: <b>{v['qr_unique']}</b>\n• Новых: <b>{v['qr_new']}</b>\n\n"
           f"<i>Уникальные — разные люди. Новые — впервые в боте.</i>")
    await safe_edit(c.message, txt, kb([btn("📸 Открыть QR", "mc_qr"), btn("🔗 Ссылка", "mc_link")], back("cabinet")), no_preview=False)
    await c.answer()

# ============ PROFILE ============
PROFILE_FIELDS = {
    "name":    ("set_name",    "display_name", "👤 Новое имя:", 2, 100),
    "address": ("set_address", "address",      "📍 Адрес:",    2, 200),
    "phone":   ("set_phone",   "phone",        "📞 Телефон:",  4, 50),
    "about":   ("set_about",   "about",        "💬 О себе:",   5, 1000),
}

@dp.callback_query(F.data == "mc_settings")
async def prof_open(c: types.CallbackQuery, state: FSMContext):
    await state.clear()
    m = db.get_master(c.from_user.id)
    if not m: return await c.answer("Нет", show_alert=True)
    await safe_edit(c.message, "👤 <b>Профиль</b>\n\nЧто изменить?", settings_kb(m)); await c.answer()

@dp.callback_query(F.data.in_({"prof_name", "prof_address", "prof_phone", "prof_about"}))
async def prof_edit(c: types.CallbackQuery, state: FSMContext):
    key = c.data.replace("prof_", "")
    if key not in PROFILE_FIELDS: return await c.answer()
    fsm, _, prompt, _, _ = PROFILE_FIELDS[key]
    await c.message.answer(prompt); await state.set_state(getattr(ProfileForm, fsm))
    await state.update_data(prof_key=key); await c.answer()

@dp.message(ProfileForm.set_name)
@dp.message(ProfileForm.set_address)
@dp.message(ProfileForm.set_phone)
@dp.message(ProfileForm.set_about)
async def prof_save(m: types.Message, state: FSMContext):
    d = await state.get_data(); key = d.get("prof_key")
    if not key or key not in PROFILE_FIELDS: await state.clear(); return
    _, col, _, minl, maxl = PROFILE_FIELDS[key]
    v = (m.text or "").strip()[:maxl]
    if len(v) < minl: return await m.answer("Слишком коротко.")
    db.update_master(m.from_user.id, **{col: v}); await state.clear()
    await m.answer("✅ Обновлено.", reply_markup=back_cabinet())

@dp.callback_query(F.data == "prof_avatar_menu")
async def prof_av_menu(c: types.CallbackQuery):
    m = db.get_master(c.from_user.id); has = bool(m and m.get("avatar_bytes"))
    await safe_edit(c.message, "📷 <b>Фото профиля</b>", profile_edit_kb(has)); await c.answer()

@dp.callback_query(F.data == "prof_avatar")
async def prof_av_start(c: types.CallbackQuery, state: FSMContext):
    m = db.get_master(c.from_user.id); has = bool(m and m.get("avatar_bytes"))
    await c.message.answer("📷 Пришли фото.\n\n❌ /cancel", reply_markup=profile_edit_kb(has))
    await state.set_state(ProfileForm.set_avatar); await c.answer()

@dp.callback_query(F.data == "prof_avatar_del")
async def prof_av_del(c: types.CallbackQuery):
    db.update_master(c.from_user.id, avatar_bytes=None)
    await c.answer("Удалено"); await prof_open(c, None)

@dp.message(ProfileForm.set_avatar, F.photo)
async def prof_av_save(m: types.Message, state: FSMContext):
    p = m.photo[-1]; f = await bot.get_file(p.file_id)
    b = (await bot.download_file(f.file_path)).read()
    try:
        from PIL import Image
        img = Image.open(BytesIO(b)); img.thumbnail((512, 512), Image.Resampling.LANCZOS)
        if img.mode != "RGB": img = img.convert("RGB")
        out = BytesIO(); img.save(out, "JPEG", quality=85); b = out.getvalue()
    except Exception as e: log.warning(f"av: {e}")
    db.update_master(m.from_user.id, avatar_bytes=b); await state.clear()
    await m.answer("✅ Фото обновлено.", reply_markup=back_cabinet())

@dp.message(ProfileForm.set_avatar)
async def prof_av_wait(m: types.Message): await m.answer("Пришли фото (/cancel).")

# ============ SCHEDULE ============
@dp.callback_query(F.data == "mc_schedule")
async def sch_open(c: types.CallbackQuery, state: FSMContext):
    await state.clear()
    if not db.get_master(c.from_user.id): return await c.answer("Нет")
    schedule = db.get_master_schedule(c.from_user.id)
    st = db.get_master_settings(c.from_user.id)
    lines = ["🗓 <b>Расписание</b>\n"]
    for d in schedule:
        if d["is_active"]: lines.append(f"✅ <b>{WEEKDAYS[d['weekday']]}</b>: {d['start_time']}-{d['end_time']}")
        else: lines.append(f"❌ <b>{WEEKDAYS[d['weekday']]}</b>: выходной")
    lines.append(f"\n⏱ Слот: <b>{st['slot_duration_min']} мин</b>")
    await safe_edit(c.message, "\n".join(lines), schedule_kb(schedule)); await c.answer()

@dp.callback_query(F.data.startswith("sch_edit_"))
async def sch_edit(c: types.CallbackQuery):
    try: wd = int(c.data.replace("sch_edit_", ""))
    except ValueError: return
    d = next((x for x in db.get_master_schedule(c.from_user.id) if x["weekday"] == wd), None)
    if not d: return
    txt = (f"🗓 <b>{WEEKDAYS[wd]}</b>\n\n<b>{d['start_time']}-{d['end_time']}</b>" if d["is_active"] else f"🗓 <b>{WEEKDAYS[wd]}</b>\n\nВыходной")
    await safe_edit(c.message, txt, day_edit_kb(wd, bool(d["is_active"]))); await c.answer()

@dp.callback_query(F.data.startswith("sch_toggle_"))
async def sch_toggle(c: types.CallbackQuery):
    try: wd = int(c.data.replace("sch_toggle_", ""))
    except ValueError: return
    d = next((x for x in db.get_master_schedule(c.from_user.id) if x["weekday"] == wd), None)
    if not d: return
    db.update_schedule_day(c.from_user.id, wd, d["start_time"], d["end_time"], not d["is_active"])
    await c.answer("OK"); await sch_open(c, None)

@dp.callback_query(F.data.startswith("sch_settime_"))
async def sch_time(c: types.CallbackQuery, state: FSMContext):
    try: wd = int(c.data.replace("sch_settime_", ""))
    except ValueError: return
    await state.update_data(wd=wd)
    await c.message.answer(f"🕐 <b>{WEEKDAYS[wd]}</b>\n\nНачало <b>ЧЧ:ММ</b>:")
    await state.set_state(ScheduleForm.set_start); await c.answer()

@dp.message(ScheduleForm.set_start)
async def sch_start(m: types.Message, state: FSMContext):
    t = _parse_time((m.text or "").strip())
    if not t: return await m.answer("Формат ЧЧ:ММ.")
    await state.update_data(start=t)
    await m.answer("Конец <b>ЧЧ:ММ</b>:"); await state.set_state(ScheduleForm.set_end)

@dp.message(ScheduleForm.set_end)
async def sch_end(m: types.Message, state: FSMContext):
    t = _parse_time((m.text or "").strip())
    if not t: return await m.answer("Формат ЧЧ:ММ.")
    d = await state.get_data(); wd = d["wd"]; s = d["start"]
    if db.time_to_minutes(s) >= db.time_to_minutes(t): return await m.answer("Конец позже.")
    db.update_schedule_day(m.from_user.id, wd, s, t, True); await state.clear()
    await m.answer(f"✅ {WEEKDAYS[wd]}: {s}-{t}", reply_markup=back_cabinet())

@dp.callback_query(F.data == "sch_duration")
async def sch_dur(c: types.CallbackQuery, state: FSMContext):
    st = db.get_master_settings(c.from_user.id)
    await c.message.answer(f"⏱ Сейчас: <b>{st['slot_duration_min']} мин</b>\n\nНовое (15-480):")
    await state.set_state(DurationForm.set_duration); await c.answer()

@dp.message(DurationForm.set_duration)
async def sch_dur_set(m: types.Message, state: FSMContext):
    try: v = int((m.text or "").strip())
    except ValueError: return await m.answer("Число.")
    if not 15 <= v <= 480: return await m.answer("15-480.")
    db.update_master(m.from_user.id, slot_duration_min=v); await state.clear()
    await m.answer(f"✅ {v} мин", reply_markup=back_cabinet())

# ============ QUICK CLOSE ============
@dp.callback_query(F.data == "mc_quick_close")
async def qc_start(c: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await safe_edit(c.message, "🚫 <b>Закрыть слот</b>\n\nВыбери дату:", qc_dates_kb(next14()))
    await c.answer()

async def _qc_render(m, uid, date):
    try: dt = datetime.strptime(date, "%Y-%m-%d")
    except ValueError: return
    d = next((x for x in db.get_master_schedule(uid) if x["weekday"] == dt.weekday()), None)
    if not d or not d["is_active"]: return
    dur = db.get_master_settings(uid)["slot_duration_min"]
    ws, we = db.time_to_minutes(d["start_time"]), db.time_to_minutes(d["end_time"])
    slots, cur = [], ws
    while cur + dur <= we: slots.append(db.minutes_to_time(cur)); cur += dur
    blocked = set()
    for b in db.get_master_blocks(uid, block_date=date):
        bs, be = db.time_to_minutes(b["start_time"]), db.time_to_minutes(b["end_time"])
        for s in slots:
            ss = db.time_to_minutes(s)
            if not (ss + dur <= bs or ss >= be): blocked.add(s)
    try: await m.edit_reply_markup(reply_markup=qc_slots_kb(date, slots, blocked))
    except Exception: pass

@dp.callback_query(F.data.startswith("qc_date_"))
async def qc_show(c: types.CallbackQuery, state: FSMContext):
    date = c.data.replace("qc_date_", "")
    if not db.get_master(c.from_user.id): return await c.answer("Нет")
    try: dt = datetime.strptime(date, "%Y-%m-%d")
    except ValueError: return await c.answer("Ошибка")
    d = next((x for x in db.get_master_schedule(c.from_user.id) if x["weekday"] == dt.weekday()), None)
    if not d or not d["is_active"]: return await c.answer("Выходной")
    dur = db.get_master_settings(c.from_user.id)["slot_duration_min"]
    ws, we = db.time_to_minutes(d["start_time"]), db.time_to_minutes(d["end_time"])
    slots, cur = [], ws
    while cur + dur <= we: slots.append(db.minutes_to_time(cur)); cur += dur
    blocked = set()
    for b in db.get_master_blocks(c.from_user.id, block_date=date):
        bs, be = db.time_to_minutes(b["start_time"]), db.time_to_minutes(b["end_time"])
        for s in slots:
            ss = db.time_to_minutes(s)
            if not (ss + dur <= bs or ss >= be): blocked.add(s)
    await safe_edit(c.message, f"🚫 <b>{fmt_date(date)}</b>\n\n🚫 — свободен, 🔒 — закрыт", qc_slots_kb(date, slots, blocked))
    await c.answer()

@dp.callback_query(F.data.startswith("qc_block_"))
async def qc_block(c: types.CallbackQuery):
    try: date, slot = c.data.replace("qc_block_", "").split("_", 1)
    except ValueError: return await c.answer("Ошибка")
    dur = db.get_master_settings(c.from_user.id)["slot_duration_min"]
    s0 = db.time_to_minutes(slot)
    db.create_block(c.from_user.id, date, db.minutes_to_time(s0), db.minutes_to_time(s0 + dur), reason="Закрыт вручную")
    await c.answer("🔒"); await _qc_render(c.message, c.from_user.id, date)

@dp.callback_query(F.data.startswith("qc_unblock_"))
async def qc_unblock(c: types.CallbackQuery):
    try: date, slot = c.data.replace("qc_unblock_", "").split("_", 1)
    except ValueError: return await c.answer("Ошибка")
    dur = db.get_master_settings(c.from_user.id)["slot_duration_min"]
    s0 = db.time_to_minutes(slot); s1 = s0 + dur
    for b in db.get_master_blocks(c.from_user.id, block_date=date):
        if db.time_to_minutes(b["start_time"]) <= s0 and db.time_to_minutes(b["end_time"]) >= s1:
            db.delete_block(b["id"], c.from_user.id); break
    await c.answer("🔓"); await _qc_render(c.message, c.from_user.id, date)

# ============ BLOCKS ============
@dp.callback_query(F.data == "mc_blocks")
async def bl_open(c: types.CallbackQuery, state: FSMContext):
    await state.clear()
    blocks = db.get_master_blocks(c.from_user.id)
    txt = "🚫 <b>Блокировки</b>\n\nПока нет." if not blocks else f"🚫 <b>Блокировки</b> ({len(blocks)})"
    await safe_edit(c.message, txt, blocks_kb(blocks)); await c.answer()

@dp.callback_query(F.data == "blk_add")
async def bl_add(c: types.CallbackQuery, state: FSMContext):
    await c.message.answer("🚫 Дата <b>ГГГГ-ММ-ДД</b>:")
    await state.set_state(BlockForm.set_date); await c.answer()

@dp.message(BlockForm.set_date)
async def bl_date(m: types.Message, state: FSMContext):
    v = (m.text or "").strip()
    try: datetime.strptime(v, "%Y-%m-%d")
    except ValueError: return await m.answer("ГГГГ-ММ-ДД.")
    await state.update_data(bd=v); await m.answer("🕐 Начало ЧЧ:ММ:")
    await state.set_state(BlockForm.set_start)

@dp.message(BlockForm.set_start)
async def bl_start(m: types.Message, state: FSMContext):
    t = _parse_time((m.text or "").strip())
    if not t: return await m.answer("ЧЧ:ММ.")
    await state.update_data(bs=t); await m.answer("Конец ЧЧ:ММ:")
    await state.set_state(BlockForm.set_end)

@dp.message(BlockForm.set_end)
async def bl_end(m: types.Message, state: FSMContext):
    t = _parse_time((m.text or "").strip())
    if not t: return await m.answer("ЧЧ:ММ.")
    d = await state.get_data()
    if db.time_to_minutes(d["bs"]) >= db.time_to_minutes(t): return await m.answer("Конец позже.")
    await state.update_data(be=t); await m.answer("Причина или «-»:")
    await state.set_state(BlockForm.set_reason)

@dp.message(BlockForm.set_reason)
async def bl_reason(m: types.Message, state: FSMContext):
    r = (m.text or "").strip()
    if r == "-": r = ""
    d = await state.get_data()
    db.create_block(m.from_user.id, d["bd"], d["bs"], d["be"], r); await state.clear()
    await m.answer(f"✅ {d['bd']} {d['bs']}-{d['be']}", reply_markup=back_cabinet())

@dp.callback_query(F.data.startswith("blk_view_"))
async def bl_view(c: types.CallbackQuery):
    try: bid = int(c.data.replace("blk_view_", ""))
    except ValueError: return
    b = next((x for x in db.get_master_blocks(c.from_user.id) if x["id"] == bid), None)
    if not b: return await c.answer("Нет")
    r = f"\n💬 {esc(b['reason'])}" if b.get("reason") else ""
    await safe_edit(c.message, f"🚫 <b>#{bid}</b>\n\n📅 {fmt_date(b['block_date'])}\n🕐 {b['start_time']}-{b['end_time']}{r}", block_actions_kb(bid))
    await c.answer()

@dp.callback_query(F.data.startswith("blk_del_"))
async def bl_del(c: types.CallbackQuery):
    try: bid = int(c.data.replace("blk_del_", ""))
    except ValueError: return
    db.delete_block(bid, c.from_user.id)
    await c.answer("Удалено"); await bl_open(c, None)

# ============ PORTFOLIO (master) ============
@dp.callback_query(F.data == "mc_portfolio")
async def pf_open(c: types.CallbackQuery, state: FSMContext):
    await state.clear()
    works = db.get_master_works(c.from_user.id)
    txt = "📸 <b>Портфолио пусто</b>" if not works else f"📸 <b>Работы</b> ({len(works)})"
    await safe_edit(c.message, txt, portfolio_list_kb(works)); await c.answer()

async def _render_work(c, work, idx, total):
    photos = db.get_work_photos(work["id"])
    if not photos: return await c.answer("Нет фото")
    try: await c.message.delete()
    except Exception: pass
    media = []
    for i, p in enumerate(photos[:10]):
        cap = None
        if i == 0:
            cap = f"🖼 <b>{esc(work['title']) or 'Работа'}</b>"
            if work.get("description"): cap += f"\n\n{esc(work['description'])}"
            cap += f"\n\n📷 {len(photos)} фото"
        media.append(InputMediaPhoto(media=BufferedInputFile(p["image_bytes"], filename=f"w{work['id']}_{i}.jpg"), caption=cap, parse_mode="HTML"))
    if len(media) == 1: await c.bot.send_photo(c.from_user.id, photo=media[0].media, caption=media[0].caption, parse_mode="HTML")
    else: await c.bot.send_media_group(c.from_user.id, media=media)
    await c.bot.send_message(c.from_user.id, f"👆 {idx + 1} из {total}", reply_markup=work_view_kb(work["id"], idx, total))
    await c.answer()

@dp.callback_query(F.data.startswith("wk_view_"))
async def w_view(c: types.CallbackQuery):
    try: wid = int(c.data.replace("wk_view_", ""))
    except ValueError: return
    works = db.get_master_works(c.from_user.id)
    idx = next((i for i, w in enumerate(works) if w["id"] == wid), None)
    if idx is None: return await c.answer("Нет")
    await _render_work(c, works[idx], idx, len(works))

@dp.callback_query(F.data.startswith("wk_nav_"))
async def w_nav(c: types.CallbackQuery):
    try: idx = int(c.data.replace("wk_nav_", ""))
    except ValueError: return
    works = db.get_master_works(c.from_user.id)
    if not (0 <= idx < len(works)): return
    await _render_work(c, works[idx], idx, len(works))

@dp.callback_query(F.data == "wk_noop")
async def w_noop(c: types.CallbackQuery): await c.answer()

@dp.callback_query(F.data == "wk_add")
async def w_add(c: types.CallbackQuery, state: FSMContext):
    await state.clear(); await state.update_data(work_photos=[])
    await c.message.answer("📸 <b>Новая работа</b>\n\n<b>1:</b> Название:")
    await state.set_state(WorkForm.set_title); await c.answer()

@dp.message(WorkForm.set_title)
async def w_title(m: types.Message, state: FSMContext):
    v = (m.text or "").strip()[:100]
    if len(v) < 2: return await m.answer("Подлиннее.")
    await state.update_data(wt=v); await m.answer("💬 <b>2:</b> Описание или «-»:")
    await state.set_state(WorkForm.set_description)

@dp.message(WorkForm.set_description)
async def w_desc(m: types.Message, state: FSMContext):
    v = (m.text or "").strip()[:500]
    if v == "-": v = ""
    await state.update_data(wd=v)
    await m.answer("📷 <b>3:</b> Фото. Потом ✅ Готово.", reply_markup=work_upload_kb())
    await state.set_state(WorkForm.upload_photos)

@dp.message(WorkForm.upload_photos, F.photo)
async def w_photo(m: types.Message, state: FSMContext):
    d = await state.get_data(); ph = d.get("work_photos", [])
    if len(ph) >= 10: return await m.answer("Максимум 10.")
    f = await bot.get_file(m.photo[-1].file_id)
    ph.append((await bot.download_file(f.file_path)).read())
    await state.update_data(work_photos=ph)
    await m.answer(f"📷 {len(ph)}", reply_markup=work_upload_kb())

@dp.message(WorkForm.upload_photos)
async def w_wait(m: types.Message): await m.answer("Фото или ✅ Готово.", reply_markup=work_upload_kb())

@dp.callback_query(F.data == "wk_done", WorkForm.upload_photos)
async def w_done(c: types.CallbackQuery, state: FSMContext):
    d = await state.get_data(); ph = d.get("work_photos", [])
    if not ph: return await c.answer("Нужно фото", show_alert=True)
    db.create_work(c.from_user.id, d.get("wt", "Работа"), d.get("wd", ""), ph); await state.clear()
    await c.message.edit_text(f"✅ <b>Добавлено</b>\n\n📷 {len(ph)}", reply_markup=back_cabinet())
    await c.answer("OK")

@dp.callback_query(F.data == "wk_cancel")
async def w_cancel(c: types.CallbackQuery, state: FSMContext):
    await state.clear(); await c.message.edit_text("❌ Отменено.", reply_markup=back_cabinet()); await c.answer()

@dp.callback_query(F.data.startswith("wk_del_"))
async def w_del(c: types.CallbackQuery, state: FSMContext):
    try: wid = int(c.data.replace("wk_del_", ""))
    except ValueError: return
    db.delete_work(wid, c.from_user.id); await c.answer("Удалено")
    try: await c.message.delete()
    except Exception: pass
    await pf_open(c, state)

# ============ ЗАПИСИ МАСТЕРА ============
async def _render_master_booking(chat_id, bookings, idx, edit_msg=None):
    if not bookings:
        txt = "📅 <b>Активных записей нет</b>\n\nСмотри 📜 Историю"
        if edit_msg:
            try: await edit_msg.delete()
            except Exception: pass
        return await bot.send_message(chat_id, txt, reply_markup=back_cabinet())
    idx = max(0, min(idx, len(bookings) - 1))
    b = bookings[idx]; total = len(bookings)
    em = {"pending": "⏳", "confirmed": "✅"}.get(b["status"], "•")
    st = {"pending": "Ожидает", "confirmed": "Подтверждена"}.get(b["status"], b["status"])
    txt = (f"{em} <b>{st}</b>   <i>{idx+1}/{total}</i>\n\n"
           f"📅 <b>{fmt_date(b['booking_date'])}</b> в <b>{b['booking_time']}</b>\n\n"
           f"👤 <b>{esc(b['client_name']) or '—'}</b>\n📞 {esc(b['client_phone']) or '—'}\n")
    if b.get("comment"): txt += f"\n💬 {esc(b['comment'])[:300]}"
    if edit_msg:
        try: await edit_msg.delete()
        except Exception: pass
    await bot.send_message(chat_id, txt, reply_markup=master_booking_kb(b["id"], b["status"], idx, total))

async def _render_master_history(chat_id, history, idx, edit_msg=None):
    if not history:
        txt = "📜 <b>История пуста</b>"
        if edit_msg:
            try: await edit_msg.delete()
            except Exception: pass
        return await bot.send_message(chat_id, txt, reply_markup=back_cabinet())
    idx = max(0, min(idx, len(history) - 1))
    b = history[idx]; total = len(history)
    em = {"cancelled": "❌", "done": "🏁"}.get(b["status"], "•")
    st = {"cancelled": "Отменена", "done": "Завершена"}.get(b["status"], b["status"])
    txt = (f"{em} <b>{st}</b>   <i>{idx+1}/{total}</i>\n\n"
           f"📅 <b>{fmt_date(b['booking_date'])}</b> в <b>{b['booking_time']}</b>\n\n"
           f"👤 <b>{esc(b['client_name']) or '—'}</b>\n📞 {esc(b['client_phone']) or '—'}\n")
    if b.get("comment"): txt += f"\n💬 {esc(b['comment'])[:300]}"
    if edit_msg:
        try: await edit_msg.delete()
        except Exception: pass
    await bot.send_message(chat_id, txt, reply_markup=master_history_kb(idx, total))

@dp.callback_query(F.data == "mc_bookings")
async def mb_open(c: types.CallbackQuery, state: FSMContext):
    await state.clear()
    if not db.get_master(c.from_user.id): return
    active = [b for b in db.get_master_bookings(c.from_user.id) if b["status"] in ("pending","confirmed")]
    active.sort(key=lambda b: (b["booking_date"], b["booking_time"]))
    try: await c.message.delete()
    except Exception: pass
    await _render_master_booking(c.from_user.id, active, 0); await c.answer()

@dp.callback_query(F.data == "mc_history")
async def mh_open(c: types.CallbackQuery, state: FSMContext):
    await state.clear()
    if not db.get_master(c.from_user.id): return
    hist = [b for b in db.get_master_bookings(c.from_user.id) if b["status"] in ("done","cancelled")]
    hist.sort(key=lambda b: (b["booking_date"], b["booking_time"]), reverse=True)
    try: await c.message.delete()
    except Exception: pass
    await _render_master_history(c.from_user.id, hist, 0); await c.answer()

@dp.callback_query(F.data == "mbb_noop")
async def mbb_noop(c: types.CallbackQuery): await c.answer()

@dp.callback_query(F.data.startswith("mbb_nav_"))
async def mbb_nav(c: types.CallbackQuery):
    try: idx = int(c.data.replace("mbb_nav_", ""))
    except ValueError: return
    active = [b for b in db.get_master_bookings(c.from_user.id) if b["status"] in ("pending","confirmed")]
    active.sort(key=lambda b: (b["booking_date"], b["booking_time"]))
    await _render_master_booking(c.from_user.id, active, idx, edit_msg=c.message); await c.answer()

@dp.callback_query(F.data == "mbh_noop")
async def mbh_noop(c: types.CallbackQuery): await c.answer()

@dp.callback_query(F.data.startswith("mbh_nav_"))
async def mbh_nav(c: types.CallbackQuery):
    try: idx = int(c.data.replace("mbh_nav_", ""))
    except ValueError: return
    hist = [b for b in db.get_master_bookings(c.from_user.id) if b["status"] in ("done","cancelled")]
    hist.sort(key=lambda b: (b["booking_date"], b["booking_time"]), reverse=True)
    await _render_master_history(c.from_user.id, hist, idx, edit_msg=c.message); await c.answer()

async def _refresh_mb(c):
    active = [b for b in db.get_master_bookings(c.from_user.id) if b["status"] in ("pending","confirmed")]
    active.sort(key=lambda b: (b["booking_date"], b["booking_time"]))
    await _render_master_booking(c.from_user.id, active, 0, edit_msg=c.message)

@dp.callback_query(F.data.startswith("bk_confirm_"))
async def bk_confirm(c: types.CallbackQuery):
    try: bid = int(c.data.replace("bk_confirm_", ""))
    except ValueError: return
    b = db.get_booking(bid)
    if not b or b["master_id"] != c.from_user.id: return
    db.update_booking_status(bid, "confirmed", master_id=c.from_user.id)
    try: await bot.send_message(b["client_id"], f"✅ <b>Мастер подтвердил</b>\n\n📅 {fmt_date(b['booking_date'])} в <b>{b['booking_time']}</b>")
    except Exception: pass
    await _refresh_mb(c); await c.answer("✅")

@dp.callback_query(F.data.startswith("bk_reject_"))
async def bk_reject(c: types.CallbackQuery):
    try: bid = int(c.data.replace("bk_reject_", ""))
    except ValueError: return
    b = db.get_booking(bid)
    if not b or b["master_id"] != c.from_user.id: return
    db.update_booking_status(bid, "cancelled", master_id=c.from_user.id)
    try: await bot.send_message(b["client_id"], f"❌ <b>Мастер отклонил</b>\n\n📅 {fmt_date(b['booking_date'])}")
    except Exception: pass
    await _refresh_mb(c); await c.answer("❌")

@dp.callback_query(F.data.startswith("bk_done_"))
async def bk_done(c: types.CallbackQuery):
    try: bid = int(c.data.replace("bk_done_", ""))
    except ValueError: return
    b = db.get_booking(bid)
    if not b or b["master_id"] != c.from_user.id: return
    db.update_booking_status(bid, "done", master_id=c.from_user.id)
    try: await bot.send_message(b["client_id"], f"🏁 <b>Сеанс завершён</b>\n\n📅 {fmt_date(b['booking_date'])}\n\n/my_bookings")
    except Exception: pass
    await _refresh_mb(c); await c.answer("🏁")

@dp.callback_query(F.data.startswith("bk_cancel_"))
async def bk_cancel(c: types.CallbackQuery):
    try: bid = int(c.data.replace("bk_cancel_", ""))
    except ValueError: return
    b = db.get_booking(bid)
    if not b or b["master_id"] != c.from_user.id: return
    db.update_booking_status(bid, "cancelled", master_id=c.from_user.id)
    try: await bot.send_message(b["client_id"], f"⚠️ <b>Мастер отменил</b>\n\n📅 {fmt_date(b['booking_date'])}")
    except Exception: pass
    await _refresh_mb(c); await c.answer("⚠️")

@dp.callback_query(F.data.startswith("bk_msg_"))
async def bk_msg(c: types.CallbackQuery):
    try: bid = int(c.data.replace("bk_msg_", ""))
    except ValueError: return
    b = db.get_booking(bid)
    if not b: return
    cl = db.get_user(b["client_id"]) or {}
    un = f"@{cl.get('username')}" if cl.get("username") else f"ID {b['client_id']}"
    await c.message.answer(f"💬 <b>Написать</b>\n\n👤 {esc(b['client_name']) or '—'}\n🔗 {esc(un)}")
    await c.answer()

# ============ ОТЗЫВЫ МАСТЕРА ============
@dp.callback_query(F.data == "mc_reviews")
async def mr_open(c: types.CallbackQuery):
    reviews = db.get_master_reviews(c.from_user.id)
    if not reviews: return await safe_edit(c.message, "⭐ <b>Отзывов нет</b>", back_cabinet())
    st = db.get_master_review_stats(c.from_user.id)
    await safe_edit(c.message, f"⭐ <b>Отзывы</b>\n\nСредний: {'⭐' * int(round(st['avg']))} <b>{st['avg']:.1f}</b>\nВсего: <b>{st['count']}</b>", back_cabinet())
    for r in reviews[:10]:
        txt = (f"{'⭐' * r['rating']}\n👤 {esc(r.get('client_name')) or 'Клиент'}\n<i>{r['created_at'][:10]}</i>\n\n{esc(r.get('review_text'))[:500] or '—'}")
        if r.get("master_reply"): txt += f"\n\n💬 <b>Твой ответ:</b>\n{esc(r['master_reply'])[:300]}"
        await c.bot.send_message(c.from_user.id, txt, reply_markup=master_review_actions_kb(r["id"], bool(r.get("master_reply"))))
    await c.answer()

@dp.callback_query(F.data.startswith("rev_reply_"))
async def rev_reply_start(c: types.CallbackQuery, state: FSMContext):
    try: rid = int(c.data.replace("rev_reply_", ""))
    except ValueError: return
    r = next((x for x in db.get_master_reviews(c.from_user.id) if x["id"] == rid), None)
    if not r: return await c.answer("Нет", show_alert=True)
    if r.get("master_reply"): return await c.answer("Уже ответил", show_alert=True)
    await state.update_data(reply_review_id=rid)
    await c.message.answer("💬 <b>Ответ на отзыв</b>\n\nНапиши текст или /cancel:")
    await state.set_state(ReviewReplyForm.set_text); await c.answer()

@dp.message(ReviewReplyForm.set_text)
async def rev_reply_save(m: types.Message, state: FSMContext):
    txt = (m.text or "").strip()
    if len(txt) < 2: return await m.answer("Подлиннее.")
    d = await state.get_data(); rid = d.get("reply_review_id")
    ok = db.add_review_reply(rid, m.from_user.id, txt[:1000]); await state.clear()
    if not ok: return await m.answer("Не удалось.")
    conn = db.get_conn()
    r = conn.execute("SELECT client_id FROM master_reviews WHERE id = ?", (rid,)).fetchone()
    conn.close()
    if r:
        try: await bot.send_message(r["client_id"], f"💬 <b>Мастер ответил на твой отзыв</b>\n\n{esc(txt)[:500]}")
        except Exception: pass
    await m.answer("✅ Сохранено.", reply_markup=back_cabinet())

# ============ АНАЛИТИКА ============
@dp.callback_query(F.data == "mc_analytics")
async def mc_analytics(c: types.CallbackQuery):
    a = db.get_master_analytics(c.from_user.id)
    stars = "⭐" * int(round(a["avg_rating"])) if a["avg_rating"] else "—"
    cancel_pct = (a["cancelled_month"] / a["bookings_month"] * 100 if a["bookings_month"] else 0)
    try:
        conn = db.get_conn(); fav_count = conn.execute("SELECT COUNT(*) FROM client_favorites WHERE master_id = ?", (c.from_user.id,)).fetchone()[0]; conn.close()
    except Exception: fav_count = 0
    txt = (f"📊 <b>Аналитика</b>\n\n"
           f"📅 Записей всего: <b>{a['bookings_total']}</b>\n📈 За 30 дней: <b>{a['bookings_month']}</b>\n📆 За 7 дней: <b>{a['bookings_week']}</b>\n\n"
           f"🏁 Завершено (30д): <b>{a['done_month']}</b>\n❌ Отмен (30д): <b>{a['cancelled_month']}</b> ({cancel_pct:.0f}%)\n\n"
           f"👥 Клиентов: <b>{a['clients_total']}</b>\n❤️ В избранном: <b>{fav_count}</b>\n⭐ Отзывов: <b>{a['reviews_count']}</b>\n⭐ Рейтинг: {stars} <b>{a['avg_rating']}</b>\n")
    if a["top_clients"]:
        txt += "\n🏆 <b>Топ-5 клиентов:</b>\n"
        for i, cl in enumerate(a["top_clients"], 1):
            name = esc(cl.get("first_name")) or "Клиент"; un = f"@{esc(cl.get('username'))}" if cl.get("username") else ""
            txt += f"{i}. {name} {un} — {cl['visits_count']} визитов\n"
    await safe_edit(c.message, txt, analytics_kb()); await c.answer()

# ============ ТАРИФ / BOOST / PRO ============
@dp.callback_query(F.data == "mc_billing")
async def bill_open(c: types.CallbackQuery, state: FSMContext):
    await state.clear()
    m = db.get_master(c.from_user.id)
    if not m: return await c.answer("Нет мастера", show_alert=True)
    is_p = db.master_is_pro(c.from_user.id); is_b = db.master_is_promoted(c.from_user.id); is_vip = bool(m.get("is_vip"))
    used = db.count_master_bookings_this_month(c.from_user.id); lim = db.get_free_booking_limit()
    if is_vip: p_line, b_line = "👑 <b>VIP</b> — безлимит записей", "👑 <b>VIP</b> — всегда в топе"
    else:
        p_line = (f"💎 <b>Pro активен</b> до <b>{m.get('pro_until')}</b>" if is_p else f"🆓 Бесплатно: <b>{used}/{lim}</b> записей/мес")
        b_line = (f"🚀 <b>Boost активен</b> до <b>{m.get('promoted_until')}</b>" if is_b else "🚀 Boost не активен")
    txt = (f"💎 <b>Тариф и Boost</b>\n\n{p_line}\n{b_line}\n\n<b>Pro:</b> безлимит записей + приоритет\n<b>Boost:</b> топ поиска, 🚀 у имени\n\n<i>Выбери продукт — потом способ оплаты.</i>")
    await safe_edit(c.message, txt, billing_kb(m, is_p, is_b, is_vip)); await c.answer()

@dp.callback_query(F.data == "bill_noop")
async def bill_noop(c: types.CallbackQuery): await c.answer()

@dp.callback_query(F.data.startswith("bill_choose_"))
async def bill_choose(c: types.CallbackQuery):
    product = c.data.replace("bill_choose_", "")
    if product not in PRODUCTS: return await c.answer()
    title, rub, _, _, _ = PRODUCTS[product]
    if product == "pro": stars = int(db.get_setting("pro_price_stars", "400"))
    elif product == "boost_week": stars = int(db.get_setting("boost_week_price_stars", "400"))
    else: stars = int(db.get_setting("boost_month_price_stars", "1000"))
    show_yk = db.get_setting("yookassa_visible", "0") == "1"
    if show_yk:
        approx_rub = int(stars * 1.99)
        txt = (f"<b>{title}</b>\n\nВыбери способ оплаты:\n\n💳 <b>Картой</b> — {rub}₽\n<i>Оплата через ЮKassa</i>\n\n⭐ <b>Звёздами</b> — {stars}⭐\n<i>≈ {approx_rub}₽ · мгновенно</i>")
    else:
        txt = (f"<b>{title}</b>\n\n⭐ <b>Звёздами</b> — {stars}⭐\n<i>Мгновенная активация внутри Telegram</i>")
    await safe_edit(c.message, txt, payment_methods_kb(product, rub, stars)); await c.answer()

@dp.callback_query(F.data == "bill_history")
async def bill_hist(c: types.CallbackQuery):
    conn = db.get_conn(); rows = conn.execute("SELECT * FROM master_payments WHERE master_id = ? ORDER BY id DESC LIMIT 20", (c.from_user.id,)).fetchall(); conn.close()
    if not rows: return await safe_edit(c.message, "📋 <b>Платежей нет</b>", back_cabinet())
    em = {"pending": "⏳", "paid": "✅", "cancelled": "❌"}
    lines = ["📋 <b>Мои платежи</b>\n"]
    for r in rows:
        k = "Pro" if r["kind"] == "pro" else "Boost"; note = (r["note"] or "").lower()
        price = f"{r['amount']}⭐" if "stars" in note else f"{r['amount']}₽"
        lines.append(f"{em.get(r['status'],'•')} #{r['id']} {k} · {price} · {r['days']}д · <i>{r['created_at'][:10]}</i>")
    await safe_edit(c.message, "\n".join(lines), back_cabinet()); await c.answer()

# ============ ПОКУПКА (карта) ============
async def _new_payment(c: types.CallbackQuery, kind: str, price_key: str, days: int, title: str):
    price = int(db.get_setting(price_key, "500"))
    pid = db.create_payment(c.from_user.id, kind, price, days, note=title)
    if YOOKASSA_ENABLED and YOOKASSA_SHOP_ID and YOOKASSA_SECRET_KEY:
        try:
            url = await _create_yookassa_payment(pid, price, title)
            await safe_edit(c.message, f"{title} — <b>{price}₽</b>\n\nЗаявка <code>#{pid}</code>\n\nОплати картой 👇",
                kb([btn("💳 Перейти к оплате", f"yk_go_{pid}")], [btn("❌ Отменить", f"pay_cancel_{pid}")]))
        except Exception as e:
            log.exception(f"ЮKassa: {e}"); await safe_edit(c.message, "⚠️ Не удалось создать платёж.", back_cabinet())
    else:
        txt = (f"{title} — <b>{price}₽</b>\n\nЗаявка <code>#{pid}</code>\n\n1. Переведи {price}₽: {CONTACT}\n2. Нажми «✅ Оплачено»\n3. Админ активирует")
        await safe_edit(c.message, txt, payment_kb(pid))
    await c.answer()

async def _create_yookassa_payment(payment_id, amount, description):
    import aiohttp, uuid
    auth = aiohttp.BasicAuth(YOOKASSA_SHOP_ID, YOOKASSA_SECRET_KEY)
    payload = {"amount": {"value": f"{amount}.00", "currency": "RUB"}, "capture": True,
               "confirmation": {"type": "redirect", "return_url": YOOKASSA_RETURN_URL or f"https://t.me/{BOT_USERNAME}"},
               "description": description[:128], "metadata": {"payment_id": str(payment_id)}}
    async with aiohttp.ClientSession() as s:
        async with s.post("https://api.yookassa.ru/v3/payments", json=payload, auth=auth, headers={"Idempotence-Key": str(uuid.uuid4())}) as resp:
            data = await resp.json()
            if resp.status not in (200, 201): raise RuntimeError(f"ЮKassa: {data}")
            url = data["confirmation"]["confirmation_url"]; db.save_yookassa_payment(payment_id, data["id"], url); return url

@dp.callback_query(F.data.startswith("yk_go_"))
async def yk_go(c: types.CallbackQuery):
    try: pid = int(c.data.replace("yk_go_", ""))
    except ValueError: return
    p = db.get_payment(pid)
    if not p or p["master_id"] != c.from_user.id: return await c.answer("Нет", show_alert=True)
    if p.get("confirmation_url"): await c.message.answer(f"💳 <a href=\"{p['confirmation_url']}\">Оплатить {p['amount']}₽</a>", disable_web_page_preview=False)
    else: await c.message.answer("Ссылка не сформирована.")
    await c.answer()

@dp.callback_query(F.data == "bill_buy_pro")
async def buy_pro(c: types.CallbackQuery): await _new_payment(c, "pro", "pro_price_rub", 30, "💎 <b>Pro — 30 дней</b>")

@dp.callback_query(F.data == "bill_buy_boost_week")
async def buy_bw(c: types.CallbackQuery): await _new_payment(c, "boost", "boost_week_price_rub", 7, "🚀 <b>Boost — 7 дней</b>")

@dp.callback_query(F.data == "bill_buy_boost_month")
async def buy_bm(c: types.CallbackQuery): await _new_payment(c, "boost", "boost_month_price_rub", 30, "🚀 <b>Boost — 30 дней</b>")

# ============ ЗВЁЗДЫ ============
async def _send_stars_invoice(c: types.CallbackQuery, kind: str, days: int, title: str):
    if kind == "pro": stars = int(db.get_setting("pro_price_stars", "400"))
    elif kind == "boost" and days == 7: stars = int(db.get_setting("boost_week_price_stars", "400"))
    else: stars = int(db.get_setting("boost_month_price_stars", "1000"))
    payload = f"stars_{kind}_{days}_{c.from_user.id}"
    try:
        await c.bot.send_invoice(chat_id=c.from_user.id, title=title,
            description="Оплата через Telegram Stars. Активация мгновенная.",
            payload=payload, provider_token="", currency="XTR", prices=[LabeledPrice(label=title, amount=stars)])
    except Exception as e:
        log.exception(f"stars: {e}"); await c.message.answer("⚠️ Не удалось создать счёт.")
    await c.answer()

@dp.callback_query(F.data == "bill_buy_pro_stars")
async def buy_pro_stars(c: types.CallbackQuery): await _send_stars_invoice(c, "pro", 30, "💎 Pro — 30 дней")

@dp.callback_query(F.data == "bill_buy_boost_week_stars")
async def buy_bw_stars(c: types.CallbackQuery): await _send_stars_invoice(c, "boost", 7, "🚀 Boost — 7 дней")

@dp.callback_query(F.data == "bill_buy_boost_month_stars")
async def buy_bm_stars(c: types.CallbackQuery): await _send_stars_invoice(c, "boost", 30, "🚀 Boost — 30 дней")

@dp.pre_checkout_query()
async def stars_pre_checkout(q: types.PreCheckoutQuery): await q.answer(ok=True)

@dp.message(F.successful_payment)
async def stars_payment(m: types.Message):
    sp = m.successful_payment; payload = sp.invoice_payload; stars = sp.total_amount
    try:
        _, kind, days, uid = payload.split("_"); days = int(days); uid = int(uid)
    except ValueError:
        log.error(f"bad payload: {payload}"); return
    pid = db.create_payment(uid, kind, stars, days, note=f"stars_{stars}"); db.mark_payment_paid(pid)
    if kind == "pro":
        until = db.activate_pro(uid, days); nt = f"💎 <b>Pro активирован!</b>\n\nДо <b>{until}</b>."
    else:
        plan = "week" if days <= 7 else "month"
        until = db.activate_boost(uid, days, plan); nt = f"🚀 <b>Boost активирован!</b>\n\nДо <b>{until}</b>."
    try: await bot.send_message(uid, nt)
    except Exception: pass
    await m.answer(nt)

@dp.callback_query(F.data.startswith("pay_paid_"))
async def pay_paid(c: types.CallbackQuery):
    try: pid = int(c.data.replace("pay_paid_", ""))
    except ValueError: return
    p = db.get_payment(pid)
    if not p or p["master_id"] != c.from_user.id: return await c.answer("Нет", show_alert=True)
    if p["status"] != "pending": return await c.answer("Уже обработано", show_alert=True)
    m = db.get_master(c.from_user.id) or {}; name = m.get("display_name") or c.from_user.first_name or "Мастер"; kind = "💎 Pro" if p["kind"] == "pro" else "🚀 Boost"
    txt = f"💰 <b>Заявка #{pid}</b>\n👤 {esc(name)} · <code>{p['master_id']}</code>\n{kind} · {p['amount']}₽ · {p['days']}д"
    for aid in ADMIN_IDS:
        try: await bot.send_message(aid, txt, reply_markup=admin_payment_kb(pid))
        except Exception: pass
    await safe_edit(c.message, f"⏳ <b>Заявка #{pid} отправлена</b>", back_cabinet())
    await c.answer("OK")

@dp.callback_query(F.data.startswith("pay_cancel_"))
async def pay_cancel(c: types.CallbackQuery):
    try: pid = int(c.data.replace("pay_cancel_", ""))
    except ValueError: return
    p = db.get_payment(pid)
    if not p or p["master_id"] != c.from_user.id: return
    db.mark_payment_cancelled(pid); await safe_edit(c.message, "❌ <b>Отменено</b>", back_cabinet()); await c.answer()

@dp.callback_query(F.data.startswith("admin_pay_ok_"))
async def apay_ok(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    try: pid = int(c.data.replace("admin_pay_ok_", ""))
    except ValueError: return
    p = db.get_payment(pid)
    if not p or p["status"] != "pending": return await c.answer("Обработано", show_alert=True)
    if p["kind"] == "pro":
        until = db.activate_pro(p["master_id"], p["days"]); nt = f"💎 <b>Pro активирован</b>\n\nДо <b>{until}</b>."
    else:
        until = db.activate_boost(p["master_id"], p["days"], "week" if p["days"] <= 7 else "month"); nt = f"🚀 <b>Boost активирован</b>\n\nДо <b>{until}</b>."
    db.mark_payment_paid(pid)
    try: await bot.send_message(p["master_id"], nt)
    except Exception: pass
    await c.message.edit_text(c.message.text + f"\n\n✅ <b>Активировано до {until}</b>"); await c.answer("OK")

@dp.callback_query(F.data.startswith("admin_pay_no_"))
async def apay_no(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    try: pid = int(c.data.replace("admin_pay_no_", ""))
    except ValueError: return
    p = db.get_payment(pid)
    if not p: return
    db.mark_payment_cancelled(pid)
    try: await bot.send_message(p["master_id"], f"❌ <b>Платёж #{pid} отклонён</b>\n\n{CONTACT}")
    except Exception: pass
    await c.message.edit_text(c.message.text + "\n\n❌ <b>ОТКЛОНЕНО</b>"); await c.answer()




# ============ ПОИСК МАСТЕРОВ (КЛИЕНТ) ============
async def _render_master_card(chat_id, code, idx, total, edit_msg=None):
    m = db.get_master_by_link(code)
    if not m: return
    st = db.get_master_review_stats(m["user_id"])
    works = db.get_master_works(m["user_id"])
    name = m.get("display_name") or "Мастер"
    addr = m.get("address") or "—"
    about = (m.get("about") or "—")[:400]
    rat = (f"\n⭐ {'⭐' * int(round(st['avg']))} {st['avg']:.1f} ({st['count']})"
           if st["count"] else "\n⭐ Пока нет отзывов")
    boost = ("👑 " if m.get("is_vip") else ("🚀 " if db.master_is_promoted(m["user_id"]) else ""))
    txt = (f"🎨 <b>InkFlow</b>\n\n👨‍🎨 {boost}<b>{esc(name)}</b>   <i>{idx+1} из {total}</i>\n\n"
           f"📍 {esc(addr)}\n📸 Работ: {len(works)}{rat}\n\n💬 {esc(about)}")
    is_fav = db.is_favorite(chat_id, m["user_id"])
    kb_use = master_browser_kb(code, idx, total, is_fav=is_fav)
    av = m.get("avatar_bytes")
    if edit_msg:
        try: await edit_msg.delete()
        except Exception: pass
    if av: await bot.send_photo(chat_id, BufferedInputFile(av, filename="a.jpg"), caption=txt, reply_markup=kb_use)
    else: await bot.send_message(chat_id, txt, reply_markup=kb_use, disable_web_page_preview=True)

async def find_master_show(chat_id):
    u = db.get_user(chat_id) or {}
    city = u.get("user_city")
    if not city: return await bot.send_message(chat_id, "🏙 Сначала укажи город: /start")
    masters = db.get_masters_by_city(city) or db.get_all_masters_for_search()
    if not masters: return await bot.send_message(chat_id, "😕 Пока нет мастеров.")
    await _render_master_card(chat_id, masters[0]["link_code"], 0, len(masters))

@dp.callback_query(F.data == "find_master")
async def cb_find(c: types.CallbackQuery):
    try: await c.message.delete()
    except Exception: pass
    await find_master_show(c.message.chat.id); await c.answer()

@dp.callback_query(F.data == "mbr_noop")
async def mbr_noop(c: types.CallbackQuery): await c.answer()

@dp.callback_query(F.data.startswith("mbr_prev_"))
@dp.callback_query(F.data.startswith("mbr_next_"))
async def mbr_nav(c: types.CallbackQuery):
    d = c.data
    idx = int(d.replace("mbr_prev_", "")) if d.startswith("mbr_prev_") else int(d.replace("mbr_next_", ""))
    u = db.get_user(c.from_user.id) or {}
    masters = db.get_masters_by_city(u.get("user_city") or "") or db.get_all_masters_for_search()
    if not masters: return await c.answer("Пусто")
    idx = max(0, min(idx, len(masters) - 1))
    await _render_master_card(c.from_user.id, masters[idx]["link_code"], idx, len(masters), edit_msg=c.message)
    await c.answer()

# ============ ИЗБРАННОЕ (КЛИЕНТ) ============
async def _refresh_master_card_after_fav(c, code):
    m = db.get_master_by_link(code)
    if not m: return
    is_fav = db.is_favorite(c.from_user.id, m["user_id"])
    try: await c.message.edit_reply_markup(reply_markup=client_master_card_with_fav(code, is_fav))
    except Exception: pass

@dp.callback_query(F.data.startswith("fav_add_"))
async def fav_add(c: types.CallbackQuery):
    code = c.data.replace("fav_add_", "")
    m = db.get_master_by_link(code)
    if not m: return await c.answer("Мастер не найден", show_alert=True)
    db.add_favorite(c.from_user.id, m["user_id"])
    await c.answer("❤️ Добавлено в избранное")
    await _refresh_master_card_after_fav(c, code)

@dp.callback_query(F.data.startswith("fav_del_"))
async def fav_del(c: types.CallbackQuery):
    code = c.data.replace("fav_del_", "")
    m = db.get_master_by_link(code)
    if not m: return await c.answer("Мастер не найден", show_alert=True)
    db.remove_favorite(c.from_user.id, m["user_id"])
    await c.answer("💔 Убрано из избранного")
    await _refresh_master_card_after_fav(c, code)

@dp.callback_query(F.data == "my_favorites")
async def show_favorites(c: types.CallbackQuery):
    favorites = db.get_favorites(c.from_user.id)
    if not favorites:
        return await safe_edit(c.message, "❤️ <b>Избранное пусто</b>\n\nКогда найдёшь мастера — нажми ❤️ на карточке.", 
                               kb([btn("🔍 Найти мастера", "find_master")], back("menu")))
    await safe_edit(c.message, f"❤️ <b>Избранные мастера</b> ({len(favorites)})\n\nТапни на мастера:", favorites_list_kb(favorites))
    await c.answer()

@dp.callback_query(F.data.startswith("mbr_from_fav_"))
async def open_from_favorites(c: types.CallbackQuery, state: FSMContext):
    code = c.data.replace("mbr_from_fav_", "")
    m = db.get_master_by_link(code)
    if not m: return await c.answer("Мастер больше не работает", show_alert=True)
    st = db.get_master_review_stats(m["user_id"]); works = db.get_master_works(m["user_id"])
    name = m.get("display_name") or "Мастер"; addr = m.get("address") or "—"; about = (m.get("about") or "—")[:400]
    rat = (f"\n⭐ {'⭐' * int(round(st['avg']))} {st['avg']:.1f} ({st['count']})" if st["count"] else "\n⭐ Пока нет отзывов")
    boost = ("👑 " if m.get("is_vip") else ("🚀 " if db.master_is_promoted(m["user_id"]) else ""))
    txt = (f"🎨 <b>InkFlow</b>\n\n👨‍🎨 {boost}<b>{esc(name)}</b>\n\n📍 {esc(addr)}\n📸 Работ: {len(works)}{rat}\n\n💬 {esc(about)}")
    is_fav = db.is_favorite(c.from_user.id, m["user_id"])
    kb_card = kb(
        [btn("📅 Записаться", f"client_book_{code}")],
        [btn("📸 Работы", f"client_portfolio_{code}"), btn("⭐ Отзывы", f"client_reviews_{code}")],
        [btn("ℹ️ О мастере", f"client_about_{code}")],
        [btn("💔 Убрать из избранного" if is_fav else "❤️ В избранное", f"fav_del_{code}" if is_fav else f"fav_add_{code}")],
        back("favorites"))
    try: await c.message.delete()
    except Exception: pass
    av = m.get("avatar_bytes")
    if av: await c.bot.send_photo(c.from_user.id, BufferedInputFile(av, filename="a.jpg"), caption=txt, reply_markup=kb_card)
    else: await c.bot.send_message(c.from_user.id, txt, reply_markup=kb_card, disable_web_page_preview=True)
    await c.answer()

# ============ КАРТОЧКА МАСТЕРА (из ссылки) ============
async def show_master_card(m: types.Message, master: dict, state: FSMContext):
    await state.clear()
    await state.update_data(booking_master_id=master["user_id"], link_code=master["link_code"])
    st = db.get_master_review_stats(master["user_id"]); works = db.get_master_works(master["user_id"])
    name = master.get("display_name") or "Мастер"; addr = master.get("address") or "—"; about = (master.get("about") or "—")[:500]
    rat = (f"\n⭐ {'⭐' * int(round(st['avg']))} ({st['count']})" if st["count"] else "\n⭐ Пока нет отзывов")
    txt = (f"🎨 <b>InkFlow</b>\n\n👨‍🎨 <b>{esc(name)}</b>\n\n📍 {esc(addr)}\n📸 Работ: {len(works)}{rat}\n\n💬 {esc(about)}")
    is_fav = db.is_favorite(m.from_user.id, master["user_id"])
    kb_card = client_master_card_with_fav(master["link_code"], is_fav)
    av = master.get("avatar_bytes")
    if av: await m.answer_photo(BufferedInputFile(av, filename="a.jpg"), caption=txt, reply_markup=kb_card)
    else: await m.answer(txt, reply_markup=kb_card)

async def _render_portfolio(chat_id, code, idx, edit_msg=None):
    m = db.get_master_by_link(code)
    if not m: return
    photos = db.get_master_all_photos(m["user_id"])
    if not photos: return
    total = len(photos); idx = max(0, min(idx, total - 1)); p = photos[idx]
    cap = f"🖼 <b>{esc(p['title']) or 'Работа'}</b>"
    if p.get("description") and p.get("sort_order", 0) == 0: cap += f"\n\n{esc(p['description'])}"
    cap += f"\n\n📷 {idx+1} / {total}"
    if edit_msg:
        try: await edit_msg.delete()
        except Exception: pass
    await bot.send_photo(chat_id, BufferedInputFile(p["image_bytes"], filename=f"w{p['work_id']}_{p['id']}.jpg"), caption=cap, reply_markup=portfolio_browser_kb(code, idx, total))

@dp.callback_query(F.data.startswith("client_portfolio_"))
async def cl_pf(c: types.CallbackQuery):
    code = c.data.replace("client_portfolio_", "")
    m = db.get_master_by_link(code)
    if not m: return await c.answer("Не найден", show_alert=True)
    if not db.get_master_all_photos(m["user_id"]): return await c.answer("Пусто", show_alert=True)
    try: await c.message.delete()
    except Exception: pass
    await _render_portfolio(c.from_user.id, code, 0); await c.answer()

@dp.callback_query(F.data.startswith("portf_nav_"))
async def pf_nav(c: types.CallbackQuery):
    payload = c.data.replace("portf_nav_", "")
    try: code, istr = payload.rsplit("_", 1); idx = int(istr)
    except ValueError: return await c.answer()
    await _render_portfolio(c.from_user.id, code, idx, edit_msg=c.message); await c.answer()

@dp.callback_query(F.data == "portf_noop")
async def pf_noop(c: types.CallbackQuery): await c.answer()

@dp.callback_query(F.data.startswith("client_about_"))
async def cl_about(c: types.CallbackQuery):
    code = c.data.replace("client_about_", "")
    m = db.get_master_by_link(code)
    if not m: return await c.answer("Нет", show_alert=True)
    st = db.get_master_review_stats(m["user_id"]); stars = "⭐" * int(round(st["avg"])) if st["count"] else "—"
    txt = (f"ℹ️ <b>О мастере</b>\n\n👤 <b>{esc(m.get('display_name')) or '—'}</b>\n📍 {esc(m.get('address')) or '—'}\n"
           f"📞 {esc(m.get('phone')) or '—'}\n⭐ {stars} ({st['count']})\n\n💬 {esc(m.get('about')) or '—'}")
    is_fav = db.is_favorite(c.from_user.id, m["user_id"])
    try: await c.message.delete()
    except Exception: pass
    await bot.send_message(c.from_user.id, txt, reply_markup=client_master_card_with_fav(code, is_fav), disable_web_page_preview=True)
    await c.answer()

async def _render_review(chat_id, code, idx, edit_msg=None):
    m = db.get_master_by_link(code)
    if not m: return
    reviews = db.get_master_reviews(m["user_id"]); total = len(reviews)
    if total == 0: return
    idx = max(0, min(idx, total - 1)); r = reviews[idx]
    txt = (f"{'⭐' * r['rating']}  <b>{esc(r.get('client_name')) or 'Клиент'}</b>   <i>{idx+1} / {total}</i>\n"
           f"<i>{r['created_at'][:10]}</i>\n\n{esc(r.get('review_text'))[:800] or '—'}")
    if r.get("master_reply"): txt += f"\n\n💬 <b>Ответ мастера:</b>\n{esc(r['master_reply'])[:300]}"
    if edit_msg:
        try: await edit_msg.delete()
        except Exception: pass
    await bot.send_message(chat_id, txt, reply_markup=reviews_browser_kb(code, idx, total), disable_web_page_preview=True)

@dp.callback_query(F.data.startswith("client_reviews_"))
async def cl_rev(c: types.CallbackQuery):
    code = c.data.replace("client_reviews_", "")
    m = db.get_master_by_link(code)
    if not m: return await c.answer("Нет", show_alert=True)
    if not db.get_master_reviews(m["user_id"]): return await c.answer("Отзывов нет", show_alert=True)
    try: await c.message.delete()
    except Exception: pass
    await _render_review(c.from_user.id, code, 0); await c.answer("Загружаю...")

@dp.callback_query(F.data.startswith("rev_nav_"))
async def rev_nav(c: types.CallbackQuery):
    payload = c.data.replace("rev_nav_", "")
    try: code, istr = payload.rsplit("_", 1); idx = int(istr)
    except ValueError: return await c.answer()
    await _render_review(c.from_user.id, code, idx, edit_msg=c.message); await c.answer()

@dp.callback_query(F.data == "rev_noop")
async def rev_noop(c: types.CallbackQuery): await c.answer()

# ============ ЗАПИСЬ КЛИЕНТА ============
@dp.callback_query(F.data.startswith("client_book_"))
async def cb_book(c: types.CallbackQuery, state: FSMContext):
    code = c.data.replace("client_book_", "")
    m = db.get_master_by_link(code)
    if not m: return await c.answer("Не найден", show_alert=True)
    can, reason = db.master_can_accept_booking(m["user_id"])
    if not can: return await c.answer("🚫 Мастер не принимает", show_alert=True)
    await state.clear()
    await state.update_data(booking_master_id=m["user_id"], link_code=code)
    await c.message.answer("📅 <b>Запись</b>\n\nВыбери дату:", reply_markup=dates_kb(next14()))
    await state.set_state(BookingForm.pick_date); await c.answer()

@dp.callback_query(F.data.startswith("bkdate_"), BookingForm.pick_date)
async def cb_bkdate(c: types.CallbackQuery, state: FSMContext):
    date = c.data.replace("bkdate_", "")
    d = await state.get_data(); mid = d.get("booking_master_id")
    if not mid: return await c.answer("Ошибка")
    slots = db.get_available_slots(mid, date)
    if not slots: return await c.answer("Нет времени", show_alert=True)
    await state.update_data(booking_date=date)
    await safe_edit(c.message, f"📅 <b>{fmt_date(date)}</b>\n\nСвободно:", slots_kb(slots)); await c.answer()

@dp.callback_query(F.data == "bk_back_dates")
async def cb_back_dates(c: types.CallbackQuery, state: FSMContext):
    await safe_edit(c.message, "📅 <b>Выбери дату</b>", dates_kb(next14())); await c.answer()

@dp.callback_query(F.data.startswith("bktime_"), BookingForm.pick_date)
async def cb_bktime(c: types.CallbackQuery, state: FSMContext):
    await state.update_data(booking_time=c.data.replace("bktime_", ""))
    await safe_edit(c.message, "✏️ Твоё имя:")
    await state.set_state(BookingForm.set_name); await c.answer()

@dp.message(BookingForm.set_name)
async def cb_name(m: types.Message, state: FSMContext):
    v = (m.text or "").strip()[:100]
    if len(v) < 2: return await m.answer("Полное имя.")
    await state.update_data(client_name=v)
    await m.answer("📞 Телефон:"); await state.set_state(BookingForm.set_phone)

@dp.message(BookingForm.set_phone)
async def cb_phone(m: types.Message, state: FSMContext):
    v = (m.text or "").strip()[:50]
    if len(v) < 4: return await m.answer("Корректный.")
    await state.update_data(client_phone=v)
    await m.answer("💬 Комментарий или «-»:"); await state.set_state(BookingForm.set_comment)

@dp.message(BookingForm.set_comment)
async def cb_comment(m: types.Message, state: FSMContext):
    v = (m.text or "").strip()[:500]
    if v == "-": v = ""
    await state.update_data(comment=v); d = await state.get_data()
    txt = (f"📋 <b>Проверь:</b>\n\n📅 {fmt_date(d['booking_date'])} в <b>{d['booking_time']}</b>\n"
           f"👤 {esc(d['client_name'])}\n📞 {esc(d['client_phone'])}\n")
    if v: txt += f"💬 {esc(v)}\n"
    txt += "\nВсё верно?"
    await m.answer(txt, reply_markup=booking_confirm_kb())
    await state.set_state(BookingForm.confirm)

@dp.callback_query(F.data == "bk_user_confirm", BookingForm.confirm)
async def cb_confirm(c: types.CallbackQuery, state: FSMContext):
    d = await state.get_data(); mid = d.get("booking_master_id")
    if not mid: await state.clear(); return await c.answer("Ошибка", show_alert=True)
    can, reason = db.master_can_accept_booking(mid)
    if not can:
        await state.clear()
        return await c.message.edit_text(f"🚫 <b>Мастер не принимает</b>\n\n<i>{esc(reason)}</i>")
    dur = db.get_master_settings(mid)["slot_duration_min"]
    bid = db.create_booking(mid, c.from_user.id, d["client_name"], d["client_phone"],
                             d["booking_date"], d["booking_time"], d.get("comment", ""), dur)
    if not bid:
        await state.clear(); return await c.message.edit_text("❌ <b>Время занято</b>")
    try: await bot.send_message(mid, f"🔔 <b>Новая запись!</b>\n\n📅 {fmt_date(d['booking_date'])} в <b>{d['booking_time']}</b>\n👤 {esc(d['client_name'])}\n📞 {esc(d['client_phone'])}")
    except Exception: pass
    await state.clear()
    await c.message.edit_text(f"✅ <b>Отправлено</b>\n\n📅 {fmt_date(d['booking_date'])} в <b>{d['booking_time']}</b>\n\n/my_bookings")
    await c.answer("Записано!")

@dp.callback_query(F.data == "bk_cancel_flow")
async def cb_cancel_flow(c: types.CallbackQuery, state: FSMContext):
    await state.clear(); await c.message.edit_text("❌ Отменено."); await c.answer()

# ============ МОИ ЗАПИСИ (КЛИЕНТ) ============
def _client_bookings(cid):
    conn = db.get_conn()
    rows = conn.execute("SELECT * FROM bookings WHERE client_id = ? ORDER BY booking_date DESC, booking_time DESC", (cid,)).fetchall()
    all_b = [dict(r) for r in rows]
    if all_b:
        ids = [b["id"] for b in all_b]; ph = ",".join("?" * len(ids))
        rev = conn.execute(f"SELECT booking_id FROM master_reviews WHERE booking_id IN ({ph})", ids).fetchall()
        review_ids = {r["booking_id"] for r in rev}
        for b in all_b: b["_has_review"] = b["id"] in review_ids
    conn.close()
    active = sorted([b for b in all_b if b["status"] in ("pending","confirmed")], key=lambda b: (b["booking_date"], b["booking_time"]))
    done_no = sorted([b for b in all_b if b["status"] == "done" and not b.get("_has_review")], key=lambda b: (b["booking_date"], b["booking_time"]), reverse=True)
    done_yes = [b for b in all_b if b["status"] == "done" and b.get("_has_review")]
    cancelled = [b for b in all_b if b["status"] == "cancelled"]
    return active + done_no + done_yes + cancelled

async def _render_client_booking(chat_id, bookings, idx, edit_msg=None):
    if not bookings:
        if edit_msg:
            try: await edit_msg.delete()
            except Exception: pass
        return await bot.send_message(chat_id, "📭 <b>Записей нет</b>", reply_markup=client_menu())
    idx = max(0, min(idx, len(bookings) - 1)); b = bookings[idx]; total = len(bookings)
    m = db.get_master(b["master_id"]) or {}
    em = {"pending": "⏳", "confirmed": "✅", "cancelled": "❌", "done": "🏁"}.get(b["status"], "•")
    st = {"pending": "Ожидает", "confirmed": "Подтверждена", "cancelled": "Отменена", "done": "Завершена"}.get(b["status"], b["status"])
    has_r = b.get("_has_review", False); can_c = can_cancel(b) if b["status"] in ("pending","confirmed") else False
    txt = (f"{em} <b>{st}</b>   <i>{idx+1}/{total}</i>\n\n📅 <b>{fmt_date(b['booking_date'])}</b> в <b>{b['booking_time']}</b>\n\n"
           f"👨‍🎨 <b>{esc(m.get('display_name')) or 'Мастер'}</b>\n📍 {esc(m.get('address')) or '—'}\n")
    if b["status"] == "done" and not has_r: txt += "\n⭐ <i>Оставь отзыв!</i>"
    elif b["status"] == "done" and has_r: txt += "\n✅ <i>Спасибо за отзыв!</i>"
    elif b["status"] in ("pending","confirmed") and not can_c: txt += "\n<i>Отмена недоступна (<6ч).</i>"
    if edit_msg:
        try: await edit_msg.delete()
        except Exception: pass
    await bot.send_message(chat_id, txt, reply_markup=client_booking_kb(b["id"], b["status"], has_r, can_c, idx, total))

@dp.callback_query(F.data == "my_bookings_menu")
async def mb_menu(c: types.CallbackQuery):
    try: await c.message.delete()
    except Exception: pass
    await cmd_my_bookings(c.message); await c.answer()

@dp.callback_query(F.data == "clb_noop")
async def clb_noop(c: types.CallbackQuery): await c.answer()

@dp.callback_query(F.data.startswith("clb_nav_"))
async def clb_nav(c: types.CallbackQuery):
    try: idx = int(c.data.replace("clb_nav_", ""))
    except ValueError: return
    bookings = _client_bookings(c.from_user.id)
    await _render_client_booking(c.from_user.id, bookings, idx, edit_msg=c.message); await c.answer()

@dp.callback_query(F.data.startswith("cl_cancel_"))
async def cl_cancel(c: types.CallbackQuery):
    try: bid = int(c.data.replace("cl_cancel_", ""))
    except ValueError: return
    b = db.get_booking(bid)
    if not b or b["client_id"] != c.from_user.id: return await c.answer("Нет", show_alert=True)
    if not can_cancel(b): return await c.answer("Отмена недоступна", show_alert=True)
    db.update_booking_status(bid, "cancelled")
    try: await bot.send_message(b["master_id"], f"⚠️ <b>Клиент отменил</b>\n\n📅 {fmt_date(b['booking_date'])} в {b['booking_time']}\n👤 {esc(b['client_name']) or '—'}")
    except Exception: pass
    bookings = _client_bookings(c.from_user.id)
    await _render_client_booking(c.from_user.id, bookings, 0, edit_msg=c.message); await c.answer("Отменено")

# ============ ОТЗЫВ (ОСТАВЛЕНИЕ) ============
@dp.callback_query(F.data.startswith("leave_review_"))
async def lr_start(c: types.CallbackQuery, state: FSMContext):
    try: bid = int(c.data.replace("leave_review_", ""))
    except ValueError: return
    b = db.get_booking(bid)
    if not b or b["client_id"] != c.from_user.id: return await c.answer("Нет", show_alert=True)
    await c.message.answer(f"⭐ <b>Оцените мастера</b>\n\n📅 {fmt_date(b['booking_date'])}", reply_markup=rating_kb(bid))
    await c.answer()

@dp.callback_query(F.data.startswith("rate_"))
async def rate(c: types.CallbackQuery, state: FSMContext):
    parts = c.data.replace("rate_", "").rsplit("_", 1)
    try: bid = int(parts[0]); raw = parts[1]
    except (ValueError, IndexError): return await c.answer()
    b = db.get_booking(bid)
    if not b or b["client_id"] != c.from_user.id: return await c.answer("Нет", show_alert=True)
    if raw == "skip":
        await state.clear(); await c.message.edit_text("❌ Пропущено."); return await c.answer()
    try: rating = int(raw)
    except ValueError: return await c.answer()
    if not 1 <= rating <= 5: return await c.answer()
    await state.update_data(rbid=bid, rmid=b["master_id"], rrating=rating)
    await c.message.edit_text(f"{'⭐' * rating}\n\n✍️ Пара слов (или «-»):")
    await state.set_state(ReviewForm.set_text); await c.answer()

@dp.message(ReviewForm.set_text)
async def rate_text(m: types.Message, state: FSMContext):
    txt = (m.text or "").strip()[:500]
    if txt == "-": txt = ""
    d = await state.get_data(); bid, mid, rating = d["rbid"], d["rmid"], d["rrating"]
    if db.has_review_for_booking(bid):
        await state.clear(); return await m.answer("Уже оставлен.")
    db.add_review(mid, m.from_user.id, bid, rating, txt); await state.clear()
    try: await bot.send_message(mid, f"🎉 <b>Новый отзыв!</b>\n\n{'⭐' * rating}\n👤 {esc(m.from_user.first_name) or 'Клиент'}\n💬 {esc(txt) or 'Без комментария'}\n\n<i>+2 бонусных дня.</i>")
    except Exception: pass
    await m.answer("✅ <b>Спасибо!</b>", reply_markup=client_menu())

# ============ КЛИЕНТЫ МАСТЕРА ============
@dp.callback_query(F.data == "mc_clients")
async def mc_clients(c: types.CallbackQuery):
    if not db.get_master(c.from_user.id): return
    clients = db.get_master_clients(c.from_user.id)
    if not clients: return await safe_edit(c.message, "👥 <b>Клиентов нет</b>", back_cabinet())
    lines = [f"👥 <b>Клиенты ({len(clients)})</b>\n"]
    for cl in clients[:25]:
        u = db.get_user(cl["client_id"]) or {}
        un = f"@{esc(u.get('username'))}" if u.get("username") else f"ID {cl['client_id']}"
        lines.append(f"• <b>{esc(u.get('first_name')) or 'Клиент'}</b> ({un})\n  Визитов: {cl['visits_count'] or 0} · {cl.get('last_visit') or '—'}")
    await safe_edit(c.message, "\n".join(lines)[:4000], back_cabinet()); await c.answer()

# ============ АДМИНКА ============
@dp.message(Command("admin"))
async def cmd_admin(m: types.Message):
    if not is_admin(m.from_user.id): return
    await m.answer("👑 <b>Админ-панель</b>", reply_markup=admin_panel())

@dp.callback_query(F.data == "admin_panel")
async def adm_panel(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return await c.answer("Нет", show_alert=True)
    await safe_edit(c.message, "👑 <b>Админ-панель</b>", admin_panel()); await c.answer()

@dp.callback_query(F.data == "adm_toggle_yk")
async def adm_toggle_yk(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return await c.answer("Нет", show_alert=True)
    cur = db.get_setting("yookassa_visible", "0"); new = "0" if cur == "1" else "1"
    db.set_setting("yookassa_visible", new)
    msg = ("💳 ЮKassa теперь показывается мастерам" if new == "1" else "💳 ЮKassa скрыта — мастера платят только звёздами")
    await c.answer(msg, show_alert=True); await adm_panel(c)

@dp.callback_query(F.data == "adm_offer")
async def adm_offer(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return await c.answer("Нет", show_alert=True)
    await safe_edit(c.message, "📄 <b>Реквизиты для оферты</b>\n\nЧто изменить?", admin_offer_kb()); await c.answer()

OFFER_FIELDS = {
    "adm_edit_owner_name": (AdminForm.set_owner_name, "owner_name", "👤 ФИО (или ИП/ООО):"),
    "adm_edit_owner_inn": (AdminForm.set_owner_inn, "owner_inn", "🆔 ИНН:"),
    "adm_edit_owner_email": (AdminForm.set_owner_email, "owner_email", "📧 Email для связи:"),
    "adm_edit_offer_version": (AdminForm.set_offer_version, "offer_version", "📄 Версия оферты (например 1.1):"),
}

@dp.callback_query(F.data.in_(OFFER_FIELDS.keys()))
async def adm_edit_offer_field(c: types.CallbackQuery, state: FSMContext):
    if not is_admin(c.from_user.id): return
    fsm, key, prompt = OFFER_FIELDS[c.data]
    await state.update_data(offer_key=key); await c.message.answer(prompt); await state.set_state(fsm); await c.answer()

@dp.message(AdminForm.set_owner_name)
@dp.message(AdminForm.set_owner_inn)
@dp.message(AdminForm.set_owner_email)
@dp.message(AdminForm.set_offer_version)
async def adm_save_offer_field(m: types.Message, state: FSMContext):
    d = await state.get_data(); key = d.get("offer_key")
    if not key: await state.clear(); return
    v = (m.text or "").strip()[:200]
    if len(v) < 2: return await m.answer("Слишком коротко.")
    db.set_setting(key, v)
    if key == "offer_version": db.set_setting("offer_updated_at", datetime.now().strftime("%Y-%m-%d"))
    await state.clear(); await m.answer(f"✅ {key} = {v}", reply_markup=back_menu())

@dp.callback_query(F.data == "admin_apps")
async def adm_apps(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    apps = db.get_pending_applications(20)
    if not apps: return await safe_edit(c.message, "📭 <b>Заявок нет</b>", back_menu())
    await c.message.answer(f"📩 <b>Заявок: {len(apps)}</b>")
    for a in apps:
        txt = (f"<b>#{a['id']}</b> — {esc(a['first_name']) or '—'} (@{esc(a['username']) or 'нет'})\n🏙 {esc(a['city'])} · 📞 {esc(a['phone'])}\n"
               f"⭐ {esc(a['experience'])}\n🆔 <code>{a['user_id']}</code>\n\n💬 {esc(a['about'])[:300]}")
        await c.message.answer(txt, reply_markup=app_action_kb(a["id"]))
    await c.answer()

@dp.callback_query(F.data.startswith("app_approve_"))
async def adm_approve(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    try: aid = int(c.data.replace("app_approve_", ""))
    except ValueError: return
    res = db.approve_application(aid, f"by {c.from_user.id}")
    if not res: return await c.answer("Не удалось", show_alert=True)
    link = f"https://t.me/{BOT_USERNAME}?start=m_{res['link_code']}" if BOT_USERNAME else res['link_code']
    try:
        await bot.send_message(res["user_id"], f"🎉 <b>Заявка одобрена!</b>\n\n🔗 <code>{link}</code>\n\nОткрой «👤 Кабинет».")
        await bot.send_message(res["user_id"], "Клавиатура:", reply_markup=make_reply_kb(True, is_admin(res["user_id"])))
    except Exception: pass
    await c.message.edit_text(f"✅ Одобрено. <code>{res['link_code']}</code>"); await c.answer("OK")

@dp.callback_query(F.data.startswith("app_reject_"))
async def adm_reject(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    try: aid = int(c.data.replace("app_reject_", ""))
    except ValueError: return
    a = db.get_application(aid)
    if not a: return
    db.reject_application(aid, f"by {c.from_user.id}")
    try: await bot.send_message(a["user_id"], "❌ <b>Заявка отклонена</b>")
    except Exception: pass
    await c.message.edit_text("❌ Отклонено."); await c.answer()

@dp.callback_query(F.data == "admin_masters")
async def adm_masters(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    masters = db.get_all_masters(100)
    if not masters: return await safe_edit(c.message, "🎨 Пока нет мастеров.", back_menu())
    await safe_edit(c.message, f"🎨 <b>Мастера ({len(masters)})</b>", admin_masters_kb(masters)); await c.answer()

@dp.callback_query(F.data.startswith("adm_m_"))
async def adm_master_card(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    try: uid = int(c.data.replace("adm_m_", ""))
    except ValueError: return
    m = db.get_master(uid)
    if not m: return await c.answer("Нет", show_alert=True)
    u = db.get_user(uid) or {}; st = db.get_master_review_stats(uid)
    stars = "⭐" * int(round(st["avg"])) if st["count"] else "—"; used = db.count_master_bookings_this_month(uid); is_vip = bool(m.get("is_vip"))
    txt = (f"🎨 <b>{esc(m.get('display_name')) or 'Мастер'}</b>\n\n🆔 <code>{uid}</code>\n👤 @{esc(u.get('username')) or '—'}\n"
           f"🏙 {esc(m.get('city')) or '—'}\n🔗 <code>{esc(m.get('link_code'))}</code>\n\n📅 Записей: {used}\n📸 Работ: {len(db.get_master_works(uid))}\n"
           f"⭐ {stars} ({st['count']})\n🎁 Бонус: {m.get('bonus_days') or 0}д\n{'🚫 Деактивирован' if not m.get('is_active', 1) else '✅ Активен'}")
    if is_vip: txt += "\n👑 <b>VIP — безлимит навсегда</b>"
    await safe_edit(c.message, txt, admin_master_card_kb(uid, bool(m.get("is_active", 1)), db.master_is_pro(uid) and not is_vip, db.master_is_promoted(uid) and not is_vip, is_vip))
    await c.answer()

@dp.callback_query(F.data.startswith("adm_pro30_"))
async def adm_pro30(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    uid = int(c.data.replace("adm_pro30_", "")); until = db.activate_pro(uid, 30)
    try: await bot.send_message(uid, f"💎 <b>Pro активирован</b>\n\nДо <b>{until}</b>.")
    except Exception: pass
    await c.answer(f"💎 до {until}"); await adm_master_card(c)

@dp.callback_query(F.data.startswith("adm_unpro_"))
async def adm_unpro(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    uid = int(c.data.replace("adm_unpro_", "")); db.reset_master_pro(uid); await c.answer("Снят Pro"); await adm_master_card(c)

@dp.callback_query(F.data.startswith("adm_boost30_"))
async def adm_boost30(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    uid = int(c.data.replace("adm_boost30_", "")); until = db.activate_boost(uid, 30, "month")
    try: await bot.send_message(uid, f"🚀 <b>Boost активирован</b>\n\nДо <b>{until}</b>.")
    except Exception: pass
    await c.answer(f"🚀 до {until}"); await adm_master_card(c)

@dp.callback_query(F.data.startswith("adm_unboost_"))
async def adm_unboost(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    uid = int(c.data.replace("adm_unboost_", "")); db.reset_master_boost(uid); await c.answer("Снят Boost"); await adm_master_card(c)

@dp.callback_query(F.data.startswith("adm_block_"))
async def adm_block(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    uid = int(c.data.replace("adm_block_", "")); db.deactivate_master(uid)
    try: await bot.send_message(uid, "🚫 <b>Твой профиль деактивирован админом</b>")
    except Exception: pass
    await c.answer("Деактивирован"); await adm_master_card(c)

@dp.callback_query(F.data.startswith("adm_unblock_"))
async def adm_unblock(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    uid = int(c.data.replace("adm_unblock_", "")); db.activate_master(uid)
    try: await bot.send_message(uid, "✅ <b>Профиль активирован</b>")
    except Exception: pass
    await c.answer("Активирован"); await adm_master_card(c)

@dp.callback_query(F.data.startswith("adm_vip_"))
async def adm_vip(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    uid = int(c.data.replace("adm_vip_", "")); db.set_master_vip(uid, True)
    try: await bot.send_message(uid, "👑 <b>Тебе выдан VIP-статус!</b>\n\nБезлимит записей + приоритет в поиске — навсегда.")
    except Exception: pass
    await c.answer("👑 VIP выдан"); await adm_master_card(c)

@dp.callback_query(F.data.startswith("adm_unvip_"))
async def adm_unvip(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    uid = int(c.data.replace("adm_unvip_", "")); db.set_master_vip(uid, False)
    try: await bot.send_message(uid, "❌ VIP-статус снят админом.")
    except Exception: pass
    await c.answer("VIP снят"); await adm_master_card(c)

@dp.callback_query(F.data == "admin_search")
async def adm_search_start(c: types.CallbackQuery, state: FSMContext):
    if not is_admin(c.from_user.id): return
    await c.message.answer("🔍 <b>Поиск мастера</b>\n\nВведи имя, @username или код:\n\n❌ /cancel — отмена")
    await state.set_state(AdminForm.search_master); await c.answer()

@dp.message(AdminForm.search_master)
async def adm_search_run(m: types.Message, state: FSMContext):
    if not is_admin(m.from_user.id): return
    q = (m.text or "").strip()
    if q.startswith("/"): return
    if len(q) < 2: return await m.answer("Минимум 2 символа.")
    results = db.search_masters(q, limit=30); await state.clear()
    if not results: return await m.answer(f"🔍 По запросу <code>{esc(q)}</code> никого.", reply_markup=kb([btn("🔍 Ещё", "admin_search")], back("admin")))
    today = datetime.now().strftime("%Y-%m-%d"); rows = []
    for r in results[:30]:
        mark = ""
        if r.get("is_vip"): mark += "👑"
        if r.get("is_pro") and (r.get("pro_until") or "") >= today: mark += "💎"
        if r.get("is_promoted") and (r.get("promoted_until") or "") >= today: mark += "🚀"
        if not r.get("is_active", 1): mark += "🚫"
        rows.append([btn(f"{mark} {r.get('display_name') or 'Мастер'} · {r.get('bookings_count',0)} записей"[:60], f"adm_m_{r['user_id']}")])
    rows.append([btn("🔍 Ещё", "admin_search")]); rows.append(back("admin"))
    await m.answer(f"🔍 Найдено: <b>{len(results)}</b>", reply_markup=kb(*rows))

@dp.callback_query(F.data == "admin_payments")
async def adm_payments(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    ps = db.get_pending_payments(30)
    if not ps: return await safe_edit(c.message, "📭 <b>Нет ожидающих</b>", back_menu())
    await c.message.answer(f"💰 <b>Ожидают: {len(ps)}</b>")
    for p in ps:
        m = db.get_master(p["master_id"]) or {}; k = "💎 Pro" if p["kind"] == "pro" else "🚀 Boost"
        await c.message.answer(f"<b>#{p['id']}</b> {k} {p['amount']}₽\n👤 {esc(m.get('display_name')) or 'Мастер'}", reply_markup=admin_payment_kb(p["id"]))
    await c.answer()

@dp.callback_query(F.data == "admin_ad_stats")
async def adm_ad_stats(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return await c.answer("Нет", show_alert=True)
    totals = db.get_total_ad_visits(days=30); master_total = db.get_total_master_visits(days=30); rows = db.get_ad_visits(days=30)
    txt = (f"📈 <b>Аналитика переходов (30 дней)</b>\n\n🔗 <b>Рекламные ссылки:</b>\n• Всего переходов: <b>{totals['total']}</b>\n"
           f"• Уникальных: <b>{totals['unique_users']}</b>\n• Новых пользователей: <b>{totals['new_users']}</b>\n\n"
           f"👨‍🎨 <b>Переходы на мастеров:</b> <b>{master_total}</b>\n\n")
    if rows:
        txt += "<b>По источникам:</b>\n"
        for r in rows[:20]: txt += f"• <code>{esc(r['source'].replace('ad_',''))}</code> — <b>{r['total']}</b> (уник: {r['unique_users']}, новых: {r['new_users']})\n"
        txt += ("\n<i>Формат метки: </i><code>?start=ad_имя_источника</code>")
    else: txt += "<b>Рекламных переходов пока нет.</b>\n\nИспользуй ссылки с метками:\n<code>?start=ad_vk_masters</code>\n<code>?start=ad_tg_channel1</code>"
    await safe_edit(c.message, txt, kb([btn("🔄 Обновить", "admin_ad_stats")], back("admin"))); await c.answer()

@dp.callback_query(F.data == "admin_stats_bot")
async def adm_stats(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    s = db.get_detailed_stats(); ps = db.get_payments_stats()
    try:
        conn = db.get_conn(); fav_total = conn.execute("SELECT COUNT(*) FROM client_favorites").fetchone()[0]; conn.close()
    except Exception: fav_total = 0
    await safe_edit(c.message, f"📊 <b>Статистика</b>\n\n👥 Юзеров: <b>{s['users']}</b>\n🎨 Мастеров: <b>{s['masters']}</b> (🚫 {s['masters_blocked']})\n"
        f"💎 Pro: <b>{s['pro']}</b> · 🚀 Boost: <b>{s['boosted']}</b>\n\n📩 Заявок: <b>{s['pending_apps']}</b>\n📅 Записей: <b>{s['bookings_total']}</b>\n"
        f"⭐ Отзывов: <b>{s['reviews_total']}</b>\n❤️ Избранных: <b>{fav_total}</b>\n\n💰 Оплачено: <b>{ps['count_paid']}</b> ({ps['total_paid']}₽)\n• Ожидают: <b>{ps['count_pending']}</b>", back_menu())
    await c.answer()

@dp.callback_query(F.data == "admin_settings")
async def adm_settings(c: types.CallbackQuery):
    if not is_admin(c.from_user.id): return
    s = db.get_all_settings()
    await safe_edit(c.message, "⚙️ <b>Настройки</b>", admin_settings_kb(s)); await c.answer()

ADMIN_SET_FIELDS = {
    "adm_set_limit": (AdminForm.set_limit, "free_booking_limit", "Лимит записей (число):"),
    "adm_set_pro_price": (AdminForm.set_pro_price, "pro_price_rub", "Цена Pro (₽):"),
    "adm_set_boost_week": (AdminForm.set_boost_week, "boost_week_price_rub", "Boost 7д (₽):"),
    "adm_set_boost_month": (AdminForm.set_boost_month, "boost_month_price_rub", "Boost 30д (₽):"),
    "adm_set_pro_stars": (AdminForm.set_pro_price_stars, "pro_price_stars", "Цена Pro (⭐):"),
    "adm_set_boost_week_stars": (AdminForm.set_boost_week_stars, "boost_week_price_stars", "Boost 7д (⭐):"),
    "adm_set_boost_month_stars": (AdminForm.set_boost_month_stars, "boost_month_price_stars", "Boost 30д (⭐):"),
}

@dp.callback_query(F.data.in_(ADMIN_SET_FIELDS.keys()))
async def adm_set_field(c: types.CallbackQuery, state: FSMContext):
    if not is_admin(c.from_user.id): return
    fsm, key, prompt = ADMIN_SET_FIELDS[c.data]
    await state.update_data(admin_key=key); await c.message.answer(prompt); await state.set_state(fsm); await c.answer()

@dp.message(AdminForm.set_limit)
@dp.message(AdminForm.set_pro_price)
@dp.message(AdminForm.set_boost_week)
@dp.message(AdminForm.set_boost_month)
@dp.message(AdminForm.set_pro_price_stars)
@dp.message(AdminForm.set_boost_week_stars)
@dp.message(AdminForm.set_boost_month_stars)
async def adm_save_field(m: types.Message, state: FSMContext):
    d = await state.get_data(); key = d.get("admin_key")
    if not key: await state.clear(); return
    try: v = int((m.text or "").strip())
    except ValueError: return await m.answer("Число.")
    db.set_setting(key, v); await state.clear()
    await m.answer(f"✅ {key} = {v}", reply_markup=back_menu())

@dp.callback_query(F.data == "admin_broadcast")
async def adm_bc(c: types.CallbackQuery, state: FSMContext):
    if not is_admin(c.from_user.id): return
    await c.message.answer("📢 Текст для рассылки.\n\n❌ /cancel")
    await state.set_state(AdminForm.broadcast); await c.answer()

@dp.message(AdminForm.broadcast)
async def adm_bc_send(m: types.Message, state: FSMContext):
    if not is_admin(m.from_user.id): return
    txt = (m.text or "").strip()
    if not txt: return await m.answer("Пусто.")
    await state.clear()
    conn = db.get_conn(); ids = [r[0] for r in conn.execute("SELECT user_id FROM users").fetchall()]; conn.close()
    ok = 0
    for uid in ids:
        try: await bot.send_message(uid, f"📢 <b>InkFlow</b>\n\n{esc(txt)}"); ok += 1; await asyncio.sleep(0.05)
        except Exception: pass
    await m.answer(f"✅ Отправлено: <b>{ok}/{len(ids)}</b>", reply_markup=back_menu())

# ============ НАПОМИНАНИЯ ============
async def reminders_task():
    await asyncio.sleep(30)
    while True:
        try:
            for b in db.get_bookings_pending_reminder():
                try:
                    m = db.get_master(b["master_id"]) or {}
                    try: await bot.send_message(b["client_id"], f"⏰ <b>Напоминание о записи</b>\n\n📅 Завтра в <b>{b['booking_time']}</b>\n👨‍🎨 {esc(m.get('display_name')) or 'Мастер'}\n📍 {esc(m.get('address')) or '—'}\n\n<i>/my_bookings</i>")
                    except Exception: pass
                    try: await bot.send_message(b["master_id"], f"⏰ <b>Завтра встреча</b>\n\n📅 В <b>{b['booking_time']}</b>\n👤 {esc(b['client_name']) or '—'}\n📞 {esc(b['client_phone']) or '—'}")
                    except Exception: pass
                    db.mark_reminder_sent(b["id"])
                except Exception as e: log.warning(f"reminder #{b['id']}: {e}")
        except Exception as e: log.exception(f"reminders: {e}")
        await asyncio.sleep(1800)

# ============ ЗАПУСК ============
async def main():
    log.info(f"БД: {db.DB_PATH}")
    log.info(f"BOT: @{BOT_USERNAME}" if BOT_USERNAME else "BOT_USERNAME НЕ ЗАДАН")
    log.info(f"ЮKassa: {'✅ вкл' if db.get_setting('yookassa_visible', '0') == '1' else '❌ скрыта'}")
    log.info("🚀 InkFlow запущен")
    asyncio.create_task(reminders_task())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())

