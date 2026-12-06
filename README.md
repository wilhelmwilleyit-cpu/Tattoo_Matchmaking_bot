# 🎨 InkFlow — Telegram-бот для тату-мастеров и клиентов

**Запись к мастерам в Telegram.** Один бот — все тату-мастера города. Клиент ищет, записывается, оставляет отзыв. Мастер получает записи, ведёт расписание, платит за продвижение.

**Версия:** 3.3 (favorites + VIP + оферта)  
**Стек:** Python 3.11 · aiogram 3 · SQLite (WAL) · Pillow · qrcode  
**Бот:** `@InkFlowBot`  
**Дата:** 2026-10-20

---

## 📑 Содержание

1. [Возможности](#-возможности)
2. [Архитектура](#-архитектура)
3. [Структура проекта](#-структура-проекта)
4. [Установка](#-установка)
5. [База данных](#-база-данных)
6. [Все функции db.py](#-все-функции-dbpy)
7. [Все функции bot_main.py](#-все-функции-bot_mainpy)
8. [Все хендлеры](#-все-хендлеры)
9. [FSM-состояния](#-fsm-состояния)
10. [Монетизация](#-монетизация)
11. [Оферта](#-оферта)
12. [Как добавить фичу](#-как-добавить-фичу)
13. [Troubleshooting](#-troubleshooting)

---

## ✨ Возможности

### 🤖 Для клиента

- **Город** — при `/start` спрашивает, сохраняет в профиль
- **🔍 Поиск мастеров** — Tinder-браузер: одна карточка, листание ⬅️➡️
- **❤️ Избранное** — сохраняй любимых мастеров, отдельный список
- **Карточка мастера** — аватар, рейтинг, работы, отзывы, кнопка записи
- **📸 Портфолио** — плоское листание фото без накопления
- **⭐ Отзывы** — листание отзывов, с ответами мастера
- **📅 Запись** — дата → время → имя → телефон → подтверждение
- **📋 Мои записи** — карточки со статусами (активные → на отзыв → завершённые → отменённые)
- **⏰ Напоминание** — за 24 часа до визита
- **📄 Оферта** — в любой момент через кнопку или `/offer`

### 👨‍🎨 Для мастера

- **Заявка** — 4 шага: город, контакт, опыт, о себе
- **👤 Кабинет** — статистика: работы, рейтинг, тариф, Boost
- **🔗 Личная ссылка** + QR-код для визитки
- **🗓 Расписание** — по дням недели, гибкое время
- **⏱ Длительность слота** — от 15 до 480 минут
- **🚫 Быстрое закрытие** — тапнул слот → 🔒, ещё раз → открыт
- **🚫 Блокировки** — обед, отпуск, личное
- **📸 Портфолио** — до 10 фото на работу, листание
- **📅 Записи** — карточки с ⬅️➡️, действия прямо в карточке
- **📜 История** — завершённые + отменённые
- **👥 Клиенты** — список с визитами
- **⭐ Отзывы** — просмотр + **ответ** на отзыв (клиент получит уведомление)
- **📊 Аналитика** — записи/30д/7д, отмены, топ-5 клиентов, рейтинг, **избранное**
- **👤 Профиль** — имя, адрес, телефон, о себе, аватар
- **💎 Тарифы** — Pro (безлимит) + Boost (топ поиска)
- **👑 VIP** — безлимит навсегда (выдаёт админ)

### 👑 Для админа

- **Кнопка «👑 Админка»** в главном меню
- **📩 Заявки** — одобрить/отклонить
- **🎨 Мастера** — список с метками 👑💎🚀🚫
- **🔍 Поиск мастера** — по имени / @username / link_code
- **Карточка мастера** — Pro / Boost / VIP / бан в один тап
- **💰 Платежи** — подтвердить/отклонить
- **💳 ЮKassa toggle** — включить/скрыть показ оплаты картой
- **⚙️ Настройки** — лимит записей, цены
- **📄 Реквизиты оферты** — ФИО, ИНН, email, версия
- **📢 Рассылка** — всем пользователям
- **📊 Статистика** — юзеры, мастера, Pro/Boost, платежи, **избранное**

---

## 🏗 Архитектура
┌────────────────────────────────────────────────┐
│ TELEGRAM CLIENT │
│ (мастер / клиент / админ) │
└───────────────────────┬────────────────────────┘
│ HTTPS
▼
┌────────────────────────────────────────────────┐
│ BOT (aiogram 3) │
│ │
│ bot_main.py (~2000 строк): │
│ CONFIG → FSM → UTILS → KEYBOARDS → HANDLERS │
│ │
│ Reply-кнопки · Inline-кнопки │
│ Команды · Callback-хендлеры │
│ FSM-шаги · Фоновые задачи │
└───────────────────────┬────────────────────────┘
│ sqlite3 (WAL)
▼
┌────────────────────────────────────────────────┐
│ SQLite (common.db) │
│ users / masters / bookings / favorites / ... │
└────────────────────────────────────────────────┘

Платёжные системы:
⭐ Telegram Stars — включён
💳 ЮKassa — заготовка (флаг в админке)

text

---

## 📁 Структура проекта
D:\Projects\siteBots
├── data
│ ├── common.db # SQLite
│ ├── common.db-wal # WAL
│ ├── migrate.py # v1
│ ├── migrate_v2.py … v11.py # миграции
│
└── masters
├── bot_main.py # Логика бота (~2000 строк)
├── db.py # Работа с БД (~700 строк)
├── requirements.txt
├── .env
├── README.md # Этот файл
├── ROADMAP.md # План развития
├── make_logo.py # Генератор логотипов
└── venv\

text

---

## 🚀 Установка

### 1. Клонирование

```powershell
cd D:\Projects\siteBots\masters
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
2. .env
env
BOT_TOKEN=1234567890:AAxxxxxxxxxxxx
ADMIN_IDS=123456789
BOT_USERNAME=InkFlowBot
CONTACT=@your_username

# ЮKassa (пока false, включается через админку)
YOOKASSA_ENABLED=false
YOOKASSA_SHOP_ID=
YOOKASSA_SECRET_KEY=
YOOKASSA_RETURN_URL=
3. Миграции
powershell
cd D:\Projects\siteBots\data
python migrate.py       # v1
python migrate_v2.py    # v2
# ... до v11 (избранное)
python migrate_v11.py
Все миграции идемпотентны — можно запускать много раз.

4. Реквизиты оферты
В боте: /admin → 📄 Реквизиты оферты → заполни ФИО, ИНН, email.

5. Запуск
powershell
cd D:\Projects\siteBots\masters
venv\Scripts\activate
python bot_main.py
🗄 База данных
Таблицы
Таблица	Назначение	Средний размер
users	Все юзеры TG	~1k
masters	Профили мастеров	~100
master_applications	Заявки	~200
master_schedule	Расписание	~700
master_blocks	Блокировки	~500
master_works	Работы	~500
master_work_photos	Фото работ	~3k
master_clients	Связь мастер↔клиент	~2k
bookings	Записи	~5k
master_reviews	Отзывы + ответы	~1k
master_payments	Платежи	~500
client_favorites	❤️ Избранное	~1k
admin_notifications	Лог уведомлений	~100
app_settings	Настройки	~15
Миграции
Версия	Что добавила
v1	users, masters, applications, bookings, master_clients
v2	master_schedule, master_blocks, slot_duration_min
v3	master_works, master_work_photos
v4	bookings.reminder_sent
v5	masters.avatar_bytes, consultation_note
v6	users.user_city, masters.city, bonus_days, master_reviews
v7	Boost, Pro, master_payments, app_settings
v8	Отзывы (master_reply), ЮKassa (yookassa_id)
v9	masters.is_vip
v10	Настройки сервиса (service_name, owner_, offer_)
v11	client_favorites
📦 Все функции db.py
⚙️ Ядро
Функция	Что делает
get_conn()	Открывает БД, WAL + busy_timeout
_one/_all/_exec/_update	Универсальные обёртки
👥 Пользователи
Функция	Что делает
get_user	Профиль юзера
create_or_update_user	При /start
set_user_city	Сохранить город
get_user_city	Получить город
📩 Заявки
Функция	Что делает
save_application	Создать заявку
approve_application	Одобрить → создаёт мастера + расписание
reject_application	Отклонить
get_pending_applications	Все pending
🎨 Мастера
Функция	Что делает
get_master	Профиль
get_master_by_link	Найти по link_code
update_master	Обновить поля
get_all_masters	Список для админки
search_masters(query)	Поиск по имени/@/коду
deactivate_master/activate_master	Бан/разбан
set_master_vip	Выдать/снять VIP
reset_master_pro/boost	Снять Pro/Boost
🗓 Расписание и блокировки
Функция	Что делает
get_master_schedule	7 дней недели
update_schedule_day	Обновить день
get_master_blocks	Блокировки
create_block / delete_block	Управление
📸 Портфолио
Функция	Что делает
get_master_works	Работы + кол-во фото
get_master_all_photos	Плоский список фото (для листания)
create_work / delete_work	Управление
🕐 Слоты и запись
Функция	Что делает
get_available_slots(mid, date)	Свободные слоты
create_booking	Транзакционно (не даст дубль)
update_booking_status	pending/confirmed/done/cancelled
get_client_future_bookings	Будущие записи клиента
⭐ Отзывы
Функция	Что делает
get_master_reviews	Отзывы + ответы
get_master_review_stats	Средний рейтинг
add_review	Добавить + +2 бонусных дня мастеру
add_review_reply	Ответ мастера
has_review_for_booking	Есть ли отзыв
get_bookings_to_review	Записи done без отзыва
📊 Аналитика
Функция	Что делает
get_master_analytics(mid)	Записи/30д/7д, отмены, топ-5 клиентов, рейтинг
💰 Монетизация
Функция	Что делает
master_is_pro / master_is_promoted	Активны ли Pro/Boost (учитывает VIP)
master_can_accept_booking	Проверка лимита (VIP/Pro — безлимит)
activate_pro / activate_boost	Активировать
create_payment / mark_payment_paid / mark_payment_cancelled	Платежи
get_pending_payments	Ожидающие
get_payments_stats	Сумма + счётчики
get_setting / set_setting / get_all_settings	Настройки
❤️ Избранное
Функция	Что делает
add_favorite(cid, mid)	Добавить (idempotent)
remove_favorite(cid, mid)	Убрать
is_favorite(cid, mid)	True/False
get_favorites(cid)	Все избранные (с актуальными данными)
count_favorites(cid)	Сколько в избранном
💳 ЮKassa
Функция	Что делает
save_yookassa_payment	Сохранить yookassa_id + URL
get_payment_by_yookassa	Найти платёж (для webhook)
📦 Все функции bot_main.py
⚙️ Утилиты
Функция	Что делает
esc(s)	HTML-escape (защита от инъекций)
btn(text, data)	Создать кнопку
kb(*rows)	Клавиатура из рядов
back(target)	Кнопка «назад»
grid(items, cols, prefix)	Сетка кнопок
fmt_date(date)	«15 октября»
can_cancel(booking)	>6ч до записи
qr_png(data)	PNG QR-кода
_parse_time(str)	Валидация «HH:MM»
notify_admins(text)	Уведомить админов
safe_edit(msg, text, kb)	edit → delete+send (чистота)
build_offer_text(part)	Оферта: 1/2/3/0
🎨 Клавиатуры
Функция	Что рисует
make_reply_kb(is_master, is_adm)	Reply-клавиатура
menu_inline(is_master, is_adm)	Главное меню
client_menu()	Меню клиента (с ❤️ Избранное)
master_cabinet()	12 кнопок кабинета
client_master_card(code)	Карточка мастера (со старой ❤️)
client_master_card_with_fav(code, is_fav)	Карточка с учётом избранного
master_browser_kb(code, idx, total, is_fav)	Tinder-браузер с ❤️
favorites_list_kb(favorites)	Список избранных
billing_kb / payment_methods_kb	Тарифы и способы оплаты
admin_panel()	Админ-панель (с 💳 ЮKassa toggle)
admin_offer_kb()	Реквизиты оферты
favorites_list_kb / offer_download_kb	Прочее
(полный список см. в разделе Все хендлеры)

🎯 Все хендлеры
📱 Reply-кнопки
Декоратор	Функция	Что делает
📋 Меню	rk_menu	Главное меню
👑 Админка	rk_admin	Админ-панель
🔍 Найти мастера	rk_find	Tinder-браузер
📊 Статус	rk_status	Статус
🎨 Стать мастером	rk_become	Заявка
👤 Кабинет	rk_cab	Кабинет
❓ Помощь	rk_help	/help
💻 Команды
Команда	Функция	Что делает
/start	cmd_start	Старт (+ m_XXX, offer)
/menu	cmd_menu	Меню
/help	cmd_help	Помощь
/offer	cmd_offer	3 части + .txt
/cancel	cmd_cancel	Сброс FSM
/my_bookings	cmd_my_bookings	Мои записи
/admin	cmd_admin	Админка
❤️ Избранное
Декоратор	Функция	Что делает
my_favorites	show_favorites	Список избранных
fav_add_{code}	fav_add	Добавить + обновить кнопку
fav_del_{code}	fav_del	Убрать + обновить кнопку
mbr_from_fav_{code}	open_from_favorites	Карточка из избранного
📅 Записи мастера
Декоратор	Функция	Что делает
mc_bookings	mb_open	Активные
mc_history	mh_open	История
bk_confirm/reject/done/cancel	bk_*	Действия
bk_msg_{id}	bk_msg	Написать клиенту
⭐ Отзывы мастера
Декоратор	Функция	Что делает
mc_reviews	mr_open	Список + кнопки ответа
rev_reply_{id}	rev_reply_start	Начать ответ
ReviewReplyForm.set_text	rev_reply_save	Сохранить + уведомить
💎 Тарифы и оплата
Декоратор	Функция	Что делает
mc_billing	bill_open	Экран тарифов
bill_choose_{product}	bill_choose	Выбор способа (карта/звёзды)
bill_buy_pro / _stars	buy_pro*	Купить Pro
bill_buy_boost_week/month	buy_bw/bm	Купить Boost
bill_history	bill_hist	История платежей
stars_payment	—	Авто-активация после Stars
admin_pay_ok/no	apay_ok/no	Админ подтверждает
🔍 Поиск
Декоратор	Функция	Что делает
find_master	cb_find	Tinder-браузер
mbr_prev/next	mbr_nav	Листание
👑 Админка
Декоратор	Функция	Что делает
admin_apps	adm_apps	Заявки
app_approve/reject	adm_*	Одобрить/отклонить
admin_masters	adm_masters	Мастера
adm_m_{uid}	adm_master_card	Карточка мастера
adm_vip/unvip_{uid}	adm_vip/unvip	VIP
adm_pro30/unpro_{uid}	adm_*	Pro
adm_boost30/unboost_{uid}	adm_*	Boost
adm_block/unblock_{uid}	adm_*	Бан
admin_search	adm_search_start	Поиск
AdminForm.search_master	adm_search_run	Результаты
admin_payments	adm_payments	Платежи
admin_stats_bot	adm_stats	Статистика
admin_settings	adm_settings	Настройки
adm_toggle_yk	adm_toggle_yk	💳 ЮKassa toggle
adm_offer	adm_offer	📄 Реквизиты оферты
admin_broadcast	adm_bc	Рассылка
🔄 FSM-состояния
Класс	Когда используется
MasterApp	Заявка на мастера (4 шага)
ScheduleForm	Время работы
DurationForm	Длительность слота
BlockForm	Блокировка (4 шага)
WorkForm	Новая работа (название→описание→фото)
BookingForm	Запись клиента (дата→время→имя→телефон)
ProfileForm	Профиль (5 полей)
CityForm	Ввод города
ReviewForm	Текст отзыва
ReviewReplyForm	Ответ мастера
AdminForm	Настройки, рассылка, поиск, реквизиты
💰 Монетизация
Тариф	Цена	Что даёт
Free	0₽	15 записей/мес
Boost 7д	500₽ / 400⭐	Топ-1 в поиске на неделю
Boost 30д	1200₽ / 1000⭐	На месяц (−20%)
Pro 30д	490₽ / 400⭐	Безлимит + приоритет
VIP	—	Безлимит + Boost навсегда (выдаёт админ)
Оплата
⭐ Telegram Stars — работает, авто-активация

💳 ЮKassa — заготовка, включается в админке (adm_toggle_yk)

Перевод админу — старая схема (без ЮKassa/Stars)

📄 Оферта
Открывается через /offer или 📄 Оферта в меню

3 части (по 2000 символов каждая — влезает в 4096 Telegram)

Кнопка 📥 Скачать полную версию → .txt файл

14 разделов: общие положения, термины, предмет, порядок, цены, возврат, права/обязанности, ответственность, персданные, форс-мажор, споры, изменения, реквизиты

Реквизиты редактируются через админку: /admin → 📄 Реквизиты оферты

🔨 Как добавить фичу
Пример: «Instagram мастера»
1. Миграция v12

python
# migrate_v12.py
conn.execute("ALTER TABLE masters ADD COLUMN instagram TEXT")
2. db.py — ничего менять не надо (update_master универсальный)

3. bot_main.py — расширить словарь

python
PROFILE_FIELDS = {
    "name":    (...),
    "address": (...),
    "phone":   (...),
    "about":   (...),
    "instagram": ("set_instagram", "instagram", "📷 Instagram:", 2, 100),  # новое
}
4. ProfileForm

python
class ProfileForm(StatesGroup):
    ...
    set_instagram = State()  # новое
5. Декоратор к prof_save

python
@dp.message(ProfileForm.set_instagram)  # новый
async def prof_save(m, state): ...      # тот же хендлер
6. settings_kb — кнопка

python
[btn(f"📷 Instagram: {m.get('instagram') or 'не задано'}", "prof_instagram")]
Готово. Всё остальное — автоматически.

🚑 Troubleshooting
Бот падает на старте
no such table — не прогнана миграция:

powershell
cd D:\Projects\siteBots\data
python migrate.py && python migrate_v2.py  # ... до v11
BOT_TOKEN не задан — нет .env или опечатка.

unable to open database file — убери DB_PATH из .env (возьмётся из db.py).

Бот молчит на кнопку
Проверь callback_data — совпадает ли с декоратором

Перезапусти бота (aiogram кеширует хендлеры)

Сообщения копятся
Правило: для карточек используй safe_edit, для reply-кнопок — await m.delete().

Ошибка message is too long
Telegram ограничивает 4096 символов. Оферта разбита на 3 части. Для новых длинных текстов:

Разделяй на несколько сообщений

Или используй .txt файл

Или используй send_long (если есть)

no such column: is_vip
Не прогнана v9:

powershell
python migrate_v9.py
no such table: client_favorites
Не прогнана v11:

powershell
python migrate_v11.py
Reply-клавиатура не отображается
Отправь /start заново

Или тапни иконку ⌨️ слева от поля ввода (Telegram Desktop)

Свайп вверх (мобильный)

Бот падает при /start — TypeError
Проверь cmd_start(m, command: CommandObject, state) — параметр должен называться command, а не cmd. Aiogram 3 передаёт по имени.

💾 Бэкапы
Раз в день:

powershell
$date = Get-Date -Format 'yyyy-MM-dd'
Copy-Item "D:\Projects\siteBots\data\common.db" `
          "D:\Projects\siteBots\data\common.$date.db"
Храни 7 дней, старые удаляй.

📞 Контакты
Бот: @InkFlowBot

Документация: этот файл + ROADMAP.md

Версия: 3.3

Дата обновления: 2026-10-20





