"""Модуль работы с БД."""
import os
import sqlite3
import secrets
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DB_PATH = os.getenv("DB_PATH") or str(BASE_DIR.parent / "data" / "common.db")


def get_conn():
    d = Path(DB_PATH).parent
    if not d.exists(): d.mkdir(parents=True, exist_ok=True)
    if Path(DB_PATH).exists() and not os.access(DB_PATH, os.W_OK):
        raise RuntimeError(f"Нет прав на запись в {DB_PATH}")
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=30000")
    c.execute("PRAGMA journal_mode=WAL")
    return c


def _one(sql, args=()):
    c = get_conn(); r = c.execute(sql, args).fetchone(); c.close()
    return dict(r) if r else None


def _all(sql, args=()):
    c = get_conn(); rows = c.execute(sql, args).fetchall(); c.close()
    return [dict(r) for r in rows]


def _exec(sql, args=()):
    c = get_conn(); cur = c.execute(sql, args); rid = cur.lastrowid
    c.commit(); c.close(); return rid


def _update(table, wk, wv, **fields):
    if not fields: return
    keys = ", ".join(f"{k} = ?" for k in fields)
    c = get_conn()
    c.execute(f"UPDATE {table} SET {keys} WHERE {wk} = ?", list(fields.values()) + [wv])
    c.commit(); c.close()


# ============= USERS =============
def get_user(uid): return _one("SELECT * FROM users WHERE user_id = ?", (uid,))

def create_or_update_user(uid, un, fn):
    _exec("""INSERT INTO users (user_id, username, first_name, source_bot)
             VALUES (?, ?, ?, 'masters') ON CONFLICT(user_id) DO UPDATE SET
             username = excluded.username, first_name = excluded.first_name""",
          (uid, un or "", fn or ""))

def update_user(uid, **f): _update("users", "user_id", uid, **f)
def set_user_city(uid, city): _update("users", "user_id", uid, user_city=city)

def get_user_city(uid):
    u = get_user(uid); return u.get("user_city") if u else None


# ============= APPLICATIONS =============
def get_last_application(uid):
    return _one("""SELECT id, status, created_at FROM master_applications
                   WHERE user_id = ? ORDER BY id DESC LIMIT 1""", (uid,))

def get_application(aid):
    return _one("SELECT * FROM master_applications WHERE id = ?", (aid,))

def get_pending_applications(limit=20):
    return _all("""SELECT * FROM master_applications WHERE status = 'pending'
                   ORDER BY id DESC LIMIT ?""", (limit,))

def save_application(uid, un, fn, city, phone, exp, about):
    ex = _one("""SELECT id FROM master_applications
                 WHERE user_id = ? AND status = 'pending'""", (uid,))
    if ex: return ex["id"]
    return _exec("""INSERT INTO master_applications
                    (user_id, username, first_name, city, phone, experience, about)
                    VALUES (?, ?, ?, ?, ?, ?, ?)""",
                 (uid, un or "", fn or "", city, phone, exp, about))

def approve_application(aid, note=""):
    app = get_application(aid)
    if not app: return None
    uid = app["user_id"]; code = secrets.token_urlsafe(6)[:8]
    c = get_conn()
    c.execute("""UPDATE master_applications SET status = 'approved', admin_note = ?,
                 reviewed_at = CURRENT_TIMESTAMP WHERE id = ?""", (note, aid))
    c.execute("""UPDATE users SET is_master = 1, master_username = ?, master_name = ?
                 WHERE user_id = ?""", (app["username"], app["first_name"], uid))
    c.execute("""INSERT INTO masters (user_id, link_code, display_name, address, phone, about, city)
                 VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(user_id) DO UPDATE SET
                 link_code = excluded.link_code, display_name = excluded.display_name,
                 address = excluded.address, phone = excluded.phone,
                 about = excluded.about, city = excluded.city""",
              (uid, code, app["first_name"], app["city"], app["phone"], app["about"], app["city"]))
    for d in range(7):
        c.execute("""INSERT OR IGNORE INTO master_schedule
                     (master_id, weekday, start_time, end_time, is_active)
                     VALUES (?, ?, '10:00', '20:00', ?)""",
                  (uid, d, 0 if d == 6 else 1))
    c.commit(); c.close()
    return {"user_id": uid, "link_code": code}

def reject_application(aid, note=""):
    _exec("""UPDATE master_applications SET status = 'rejected', admin_note = ?,
             reviewed_at = CURRENT_TIMESTAMP WHERE id = ?""", (note, aid))


# ============= MASTERS =============
def get_master(uid): return _one("SELECT * FROM masters WHERE user_id = ?", (uid,))

def get_master_by_link(code):
    return _one("SELECT * FROM masters WHERE link_code = ? AND is_active = 1", (code,))

def update_master(uid, **f): _update("masters", "user_id", uid, **f)

def get_master_settings(mid):
    m = get_master(mid)
    if not m: return {"slot_duration_min": 60, "consultation_note": ""}
    return {"slot_duration_min": m.get("slot_duration_min") or 60,
            "consultation_note": m.get("consultation_note") or ""}

def get_master_clients(mid):
    return _all("""SELECT * FROM master_clients WHERE master_id = ?
                   ORDER BY last_visit DESC NULLS LAST, id DESC""", (mid,))

def get_master_bookings(mid, status=None):
    if status:
        return _all("""SELECT * FROM bookings WHERE master_id = ? AND status = ?
                       ORDER BY booking_date ASC, booking_time ASC""", (mid, status))
    return _all("""SELECT * FROM bookings WHERE master_id = ?
                   ORDER BY booking_date DESC, booking_time ASC LIMIT 100""", (mid,))

def get_all_masters(limit=100):
    return _all("""SELECT m.user_id, m.link_code, m.display_name, m.city, m.is_active,
                   m.is_pro, m.pro_until, m.is_promoted, m.promoted_until, m.is_vip,
                   m.bonus_days, m.created_at, u.username, u.first_name,
                   (SELECT COUNT(*) FROM bookings WHERE master_id = m.user_id) as bookings_count,
                   (SELECT COUNT(*) FROM master_works WHERE master_id = m.user_id) as works_count,
                   (SELECT COUNT(*) FROM master_reviews WHERE master_id = m.user_id) as reviews_count
                   FROM masters m LEFT JOIN users u ON u.user_id = m.user_id
                   ORDER BY m.created_at DESC LIMIT ?""", (limit,))

def search_masters(query, limit=30):
    q = (query or "").strip().lstrip("@").lower()
    if not q: return []
    like = f"%{q}%"
    return _all("""SELECT m.user_id, m.link_code, m.display_name, m.city, m.is_active,
                   m.is_pro, m.pro_until, m.is_promoted, m.promoted_until, m.is_vip,
                   m.bonus_days, m.created_at, u.username, u.first_name,
                   (SELECT COUNT(*) FROM bookings WHERE master_id = m.user_id) as bookings_count,
                   (SELECT COUNT(*) FROM master_works WHERE master_id = m.user_id) as works_count,
                   (SELECT COUNT(*) FROM master_reviews WHERE master_id = m.user_id) as reviews_count
                   FROM masters m LEFT JOIN users u ON u.user_id = m.user_id
                   WHERE LOWER(m.display_name) LIKE ? OR LOWER(u.username) LIKE ?
                      OR LOWER(u.first_name) LIKE ? OR LOWER(m.link_code) LIKE ?
                   ORDER BY m.created_at DESC LIMIT ?""",
                (like, like, like, like, limit))

def deactivate_master(uid):
    c = get_conn()
    c.execute("UPDATE masters SET is_active = 0 WHERE user_id = ?", (uid,))
    c.execute("UPDATE users SET is_master = 0 WHERE user_id = ?", (uid,))
    c.commit(); c.close()

def activate_master(uid):
    c = get_conn()
    c.execute("UPDATE masters SET is_active = 1 WHERE user_id = ?", (uid,))
    c.execute("UPDATE users SET is_master = 1 WHERE user_id = ?", (uid,))
    c.commit(); c.close()

def reset_master_pro(uid):
    _exec("UPDATE masters SET is_pro = 0, pro_until = NULL WHERE user_id = ?", (uid,))

def reset_master_boost(uid):
    _exec("UPDATE masters SET is_promoted = 0, promoted_until = NULL WHERE user_id = ?", (uid,))

def set_master_vip(uid, enabled=True):
    _update("masters", "user_id", uid, is_vip=1 if enabled else 0)


# ============= SCHEDULE =============
def get_master_schedule(mid):
    rows = {r["weekday"]: r for r in _all(
        "SELECT * FROM master_schedule WHERE master_id = ? ORDER BY weekday ASC", (mid,))}
    return [rows.get(d) or {"id": None, "master_id": mid, "weekday": d,
                             "start_time": "10:00", "end_time": "20:00", "is_active": 0}
            for d in range(7)]

def update_schedule_day(mid, wd, s, e, active):
    _exec("""INSERT INTO master_schedule (master_id, weekday, start_time, end_time, is_active)
             VALUES (?, ?, ?, ?, ?) ON CONFLICT(master_id, weekday) DO UPDATE SET
             start_time = excluded.start_time, end_time = excluded.end_time,
             is_active = excluded.is_active""", (mid, wd, s, e, int(active)))


# ============= BLOCKS =============
def get_master_blocks(mid, block_date=None):
    if block_date:
        return _all("""SELECT * FROM master_blocks WHERE master_id = ? AND block_date = ?
                       ORDER BY start_time""", (mid, block_date))
    return _all("""SELECT * FROM master_blocks WHERE master_id = ?
                   ORDER BY block_date DESC, start_time LIMIT 50""", (mid,))

def create_block(mid, bd, s, e, reason=""):
    return _exec("""INSERT INTO master_blocks (master_id, block_date, start_time, end_time, reason)
                    VALUES (?, ?, ?, ?, ?)""", (mid, bd, s, e, reason))

def delete_block(bid, mid):
    _exec("DELETE FROM master_blocks WHERE id = ? AND master_id = ?", (bid, mid))


# ============= WORKS =============
def get_master_works(mid):
    return _all("""SELECT w.id, w.title, w.description, w.created_at,
                   (SELECT COUNT(*) FROM master_work_photos WHERE work_id = w.id) as photos_count
                   FROM master_works w WHERE w.master_id = ? ORDER BY w.id DESC""", (mid,))

def get_work_photos(wid):
    return _all("""SELECT id, image_bytes FROM master_work_photos
                   WHERE work_id = ? ORDER BY sort_order ASC, id ASC""", (wid,))

def get_master_all_photos(mid):
    return _all("""SELECT p.id, p.image_bytes, p.work_id, p.sort_order, w.title, w.description
                   FROM master_work_photos p JOIN master_works w ON w.id = p.work_id
                   WHERE w.master_id = ?
                   ORDER BY w.id DESC, p.sort_order ASC, p.id ASC""", (mid,))

def create_work(mid, title, desc, photos):
    c = get_conn()
    cur = c.execute("""INSERT INTO master_works (master_id, title, description)
                       VALUES (?, ?, ?)""", (mid, title, desc))
    wid = cur.lastrowid
    for i, img in enumerate(photos):
        c.execute("""INSERT INTO master_work_photos (work_id, image_bytes, sort_order)
                     VALUES (?, ?, ?)""", (wid, img, i))
    c.commit(); c.close(); return wid

def delete_work(wid, mid):
    c = get_conn()
    c.execute("DELETE FROM master_work_photos WHERE work_id = ?", (wid,))
    c.execute("DELETE FROM master_works WHERE id = ? AND master_id = ?", (wid, mid))
    c.commit(); c.close()


# ============= SLOTS =============
def time_to_minutes(t): h, m = map(int, t.split(":")); return h * 60 + m
def minutes_to_time(m): return f"{m // 60:02d}:{m % 60:02d}"

def get_available_slots(mid, date, dur=None):
    if dur is None: dur = get_master_settings(mid)["slot_duration_min"]
    try: dt = datetime.strptime(date, "%Y-%m-%d")
    except ValueError: return []
    wd = dt.weekday()
    c = get_conn()
    row = c.execute("""SELECT start_time, end_time, is_active FROM master_schedule
                       WHERE master_id = ? AND weekday = ?""", (mid, wd)).fetchone()
    if not row or not row["is_active"]:
        c.close(); return []
    ws, we = time_to_minutes(row["start_time"]), time_to_minutes(row["end_time"])
    bl = c.execute("""SELECT start_time, end_time FROM master_blocks
                      WHERE master_id = ? AND block_date = ?""", (mid, date)).fetchall()
    bk = c.execute("""SELECT booking_time, duration_min FROM bookings
                      WHERE master_id = ? AND booking_date = ?
                      AND status IN ('pending','confirmed')""", (mid, date)).fetchall()
    c.close()
    busy = [(time_to_minutes(b["start_time"]), time_to_minutes(b["end_time"])) for b in bl]
    busy += [(time_to_minutes(b["booking_time"]),
              time_to_minutes(b["booking_time"]) + (b["duration_min"] or dur))
             for b in bk]
    out, cur = [], ws
    while cur + dur <= we:
        end = cur + dur
        if all(end <= s or cur >= e for s, e in busy): out.append(minutes_to_time(cur))
        cur += dur
    return out

def create_booking(mid, cid, name, phone, date, time, comment="", dur=60):
    c = get_conn()
    try:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("""SELECT id FROM bookings WHERE master_id = ? AND booking_date = ?
                        AND booking_time = ? AND status IN ('pending','confirmed')""",
                     (mid, date, time)).fetchone():
            c.rollback(); c.close(); return None
        cur = c.execute("""INSERT INTO bookings (master_id, client_id, client_name, client_phone,
                            booking_date, booking_time, comment, duration_min, status)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
                        (mid, cid, name, phone, date, time, comment, dur))
        bid = cur.lastrowid
        c.execute("""INSERT INTO master_clients (master_id, client_id, first_visit, last_visit, visits_count)
                     VALUES (?, ?, ?, ?, 1) ON CONFLICT(master_id, client_id) DO UPDATE SET
                     last_visit = excluded.last_visit,
                     visits_count = master_clients.visits_count + 1""", (mid, cid, date, date))
        c.commit(); c.close(); return bid
    except Exception:
        c.rollback(); c.close(); raise

def get_booking(bid): return _one("SELECT * FROM bookings WHERE id = ?", (bid,))

def update_booking_status(bid, status, mid=None):
    if mid:
        _exec("""UPDATE bookings SET status = ?, updated_at = CURRENT_TIMESTAMP
                 WHERE id = ? AND master_id = ?""", (status, bid, mid))
    else:
        _exec("""UPDATE bookings SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
              (status, bid))

def get_client_future_bookings(cid):
    today = datetime.now().strftime("%Y-%m-%d")
    return _all("""SELECT * FROM bookings WHERE client_id = ? AND booking_date >= ?
                   AND status IN ('pending','confirmed')
                   ORDER BY booking_date ASC, booking_time ASC LIMIT 20""", (cid, today))


# ============= NOTIFICATIONS =============
def save_admin_notification(ntype, title, body, rid=None):
    _exec("""INSERT INTO admin_notifications (type, title, body, related_id)
             VALUES (?, ?, ?, ?)""", (ntype, title, body, rid))

def get_stats():
    c = get_conn()
    s = {"users": c.execute("SELECT COUNT(*) FROM users").fetchone()[0],
         "masters": c.execute("SELECT COUNT(*) FROM masters").fetchone()[0],
         "pending": c.execute("SELECT COUNT(*) FROM master_applications WHERE status='pending'").fetchone()[0],
         "bookings": c.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]}
    c.close(); return s

def get_detailed_stats():
    c = get_conn()
    today = datetime.now().strftime("%Y-%m-%d")
    ms = datetime.now().strftime("%Y-%m-01")
    def q(sql, a=()): return c.execute(sql, a).fetchone()[0]
    s = {"users": q("SELECT COUNT(*) FROM users"),
         "masters": q("SELECT COUNT(*) FROM masters WHERE is_active = 1"),
         "masters_blocked": q("SELECT COUNT(*) FROM masters WHERE is_active = 0"),
         "pro": q("SELECT COUNT(*) FROM masters WHERE is_pro = 1 AND pro_until >= ?", (today,)),
         "boosted": q("SELECT COUNT(*) FROM masters WHERE is_promoted = 1 AND promoted_until >= ?", (today,)),
         "pending_apps": q("SELECT COUNT(*) FROM master_applications WHERE status='pending'"),
         "bookings_total": q("SELECT COUNT(*) FROM bookings"),
         "bookings_month": q("SELECT COUNT(*) FROM bookings WHERE booking_date >= ?", (ms,)),
         "reviews_total": q("SELECT COUNT(*) FROM master_reviews"),
         "payments_pending": q("SELECT COUNT(*) FROM master_payments WHERE status='pending'")}
    c.close(); return s


# ============= REMINDERS =============
def get_bookings_pending_reminder():
    now = datetime.now()
    ws, we = now + timedelta(hours=23), now + timedelta(hours=25)
    out = []
    for b in _all("SELECT * FROM bookings WHERE status='confirmed' AND reminder_sent=0"):
        try:
            dt = datetime.strptime(f"{b['booking_date']} {b['booking_time']}", "%Y-%m-%d %H:%M")
            if ws <= dt <= we: out.append(b)
        except Exception: continue
    return out

def mark_reminder_sent(bid):
    _exec("UPDATE bookings SET reminder_sent = 1 WHERE id = ?", (bid,))


# ============= SEARCH =============
def get_masters_by_city(city, limit=20):
    today = datetime.now().strftime("%Y-%m-%d")
    return _all("""SELECT m.user_id, m.link_code, m.display_name, m.address, m.about,
                   m.avatar_bytes, m.city, m.is_promoted, m.promoted_until, m.is_vip,
                   (SELECT COUNT(*) FROM master_works WHERE master_id = m.user_id) as works_count,
                   (SELECT COUNT(*) FROM master_reviews WHERE master_id = m.user_id) as reviews_count,
                   (SELECT AVG(rating) FROM master_reviews WHERE master_id = m.user_id) as avg_rating
                   FROM masters m WHERE m.is_active = 1 AND (LOWER(m.city) LIKE ? OR ? = '')
                   ORDER BY CASE WHEN (m.is_vip = 1 OR (m.is_promoted = 1 AND m.promoted_until >= ?)) THEN 0 ELSE 1 END,
                            works_count DESC, reviews_count DESC LIMIT ?""",
                (f"%{city.lower()}%", city, today, limit))

def get_all_masters_for_search(limit=20): return get_masters_by_city("", limit)


# ============= REVIEWS =============
def get_master_reviews(mid, limit=50):
    return _all("""SELECT r.id, r.rating, r.review_text, r.created_at, r.client_id,
                   r.master_reply, r.replied_at, u.first_name as client_name
                   FROM master_reviews r LEFT JOIN users u ON u.user_id = r.client_id
                   WHERE r.master_id = ? ORDER BY r.id DESC LIMIT ?""", (mid, limit))

def get_master_review_stats(mid):
    r = _one("""SELECT COUNT(*) as cnt, AVG(rating) as avg FROM master_reviews
                WHERE master_id = ?""", (mid,))
    return {"count": r["cnt"] or 0, "avg": r["avg"] or 0}

def add_review(mid, cid, bid, rating, text=""):
    rid = _exec("""INSERT INTO master_reviews (master_id, client_id, booking_id, rating, review_text)
                   VALUES (?, ?, ?, ?, ?)""", (mid, cid, bid, rating, text))
    m = get_master(mid)
    if m: _update("masters", "user_id", mid, bonus_days=(m.get("bonus_days") or 0) + 2)
    return rid

def has_review_for_booking(bid):
    return _one("SELECT id FROM master_reviews WHERE booking_id = ? LIMIT 1", (bid,)) is not None

def get_bookings_to_review(cid):
    return _all("""SELECT b.* FROM bookings b WHERE b.client_id = ? AND b.status = 'done'
                   AND NOT EXISTS (SELECT 1 FROM master_reviews r WHERE r.booking_id = b.id)
                   ORDER BY b.booking_date DESC LIMIT 10""", (cid,))

def add_review_reply(rid, mid, text):
    c = get_conn()
    if not c.execute("SELECT id FROM master_reviews WHERE id = ? AND master_id = ?",
                     (rid, mid)).fetchone():
        c.close(); return False
    c.execute("""UPDATE master_reviews SET master_reply = ?, replied_at = CURRENT_TIMESTAMP
                 WHERE id = ?""", (text[:1000], rid))
    c.commit(); c.close(); return True


# ============= ANALYTICS =============
def get_master_analytics(mid):
    c = get_conn()
    today = datetime.now()
    ms = today.strftime("%Y-%m-01")
    wk = (today - timedelta(days=7)).strftime("%Y-%m-%d")
    def q(sql, a=()): return c.execute(sql, a).fetchone()[0]
    s = {"bookings_total": q("SELECT COUNT(*) FROM bookings WHERE master_id = ?", (mid,)),
         "bookings_month": q("SELECT COUNT(*) FROM bookings WHERE master_id = ? AND booking_date >= ?", (mid, ms)),
         "bookings_week": q("SELECT COUNT(*) FROM bookings WHERE master_id = ? AND booking_date >= ?", (mid, wk)),
         "done_month": q("""SELECT COUNT(*) FROM bookings WHERE master_id = ?
                            AND status = 'done' AND booking_date >= ?""", (mid, ms)),
         "cancelled_month": q("""SELECT COUNT(*) FROM bookings WHERE master_id = ?
                                 AND status = 'cancelled' AND booking_date >= ?""", (mid, ms)),
         "clients_total": q("SELECT COUNT(*) FROM master_clients WHERE master_id = ?", (mid,)),
         "reviews_count": q("SELECT COUNT(*) FROM master_reviews WHERE master_id = ?", (mid,))}
    avg = c.execute("SELECT AVG(rating) FROM master_reviews WHERE master_id = ?", (mid,)).fetchone()[0]
    s["avg_rating"] = round(avg, 1) if avg else 0
    s["top_clients"] = [dict(r) for r in c.execute("""SELECT c.client_id, c.visits_count,
                              c.last_visit, u.first_name, u.username
                              FROM master_clients c LEFT JOIN users u ON u.user_id = c.client_id
                              WHERE c.master_id = ? ORDER BY c.visits_count DESC LIMIT 5""", (mid,)).fetchall()]
    c.close(); return s


# ============= MONETIZATION =============
def get_setting(key, default=""):
    r = _one("SELECT value FROM app_settings WHERE key = ?", (key,))
    return r["value"] if r else default

def set_setting(key, value):
    _exec("""INSERT INTO app_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET
             value = excluded.value""", (key, str(value)))

def get_free_booking_limit(): return int(get_setting("free_booking_limit", "15"))

def count_master_bookings_this_month(mid):
    ms = datetime.now().strftime("%Y-%m-01")
    r = _one("""SELECT COUNT(*) as c FROM bookings WHERE master_id = ? AND booking_date >= ?
                AND status IN ('pending','confirmed','done')""", (mid, ms))
    return r["c"] if r else 0

def master_is_pro(mid):
    m = get_master(mid)
    if not m: return False
    if m.get("is_vip"): return True
    if not m.get("is_pro") or not m.get("pro_until"): return False
    try: return datetime.strptime(m["pro_until"], "%Y-%m-%d") >= datetime.now()
    except Exception: return False

def master_can_accept_booking(mid):
    if master_is_pro(mid): return True, ""
    used = count_master_bookings_this_month(mid)
    limit = get_free_booking_limit()
    if used >= limit: return False, f"Лимит {limit} записей/мес исчерпан"
    return True, ""

def master_is_promoted(mid):
    m = get_master(mid)
    if not m: return False
    if m.get("is_vip"): return True
    if not m.get("is_promoted") or not m.get("promoted_until"): return False
    try: return datetime.strptime(m["promoted_until"], "%Y-%m-%d") >= datetime.now()
    except Exception: return False

def activate_boost(mid, days, plan="week"):
    now = datetime.now(); m = get_master(mid) or {}; base = now
    if m.get("promoted_until") and master_is_promoted(mid):
        try: base = max(datetime.strptime(m["promoted_until"], "%Y-%m-%d"), now)
        except Exception: pass
    until = (base + timedelta(days=days)).strftime("%Y-%m-%d")
    _update("masters", "user_id", mid, is_promoted=1, promoted_until=until, promote_plan=plan)
    return until

def activate_pro(mid, days=30):
    now = datetime.now(); m = get_master(mid) or {}; base = now
    if m.get("pro_until") and master_is_pro(mid):
        try: base = max(datetime.strptime(m["pro_until"], "%Y-%m-%d"), now)
        except Exception: pass
    until = (base + timedelta(days=days)).strftime("%Y-%m-%d")
    _update("masters", "user_id", mid, is_pro=1, pro_until=until)
    return until

def create_payment(mid, kind, amount, days, note=""):
    return _exec("""INSERT INTO master_payments (master_id, kind, amount, days, note)
                    VALUES (?, ?, ?, ?, ?)""", (mid, kind, amount, days, note))

def get_payment(pid): return _one("SELECT * FROM master_payments WHERE id = ?", (pid,))

def mark_payment_paid(pid):
    _exec("""UPDATE master_payments SET status='paid', paid_at=CURRENT_TIMESTAMP WHERE id = ?""", (pid,))

def mark_payment_cancelled(pid):
    _exec("UPDATE master_payments SET status='cancelled' WHERE id = ?", (pid,))

def get_pending_payments(limit=30):
    return _all("""SELECT * FROM master_payments WHERE status='pending'
                   ORDER BY id DESC LIMIT ?""", (limit,))

def get_recent_payments(limit=50):
    return _all("""SELECT p.*, m.display_name, u.username FROM master_payments p
                   LEFT JOIN masters m ON m.user_id = p.master_id
                   LEFT JOIN users u ON u.user_id = p.master_id
                   ORDER BY p.id DESC LIMIT ?""", (limit,))

def get_payments_stats():
    r = _one("""SELECT COALESCE(SUM(CASE WHEN status='paid' THEN amount ELSE 0 END),0) as total_paid,
                COUNT(CASE WHEN status='paid' THEN 1 END) as count_paid,
                COUNT(CASE WHEN status='pending' THEN 1 END) as count_pending
                FROM master_payments""")
    return {"total_paid": r["total_paid"], "count_paid": r["count_paid"],
            "count_pending": r["count_pending"]}

def get_all_settings():
    return {r["key"]: r["value"] for r in _all("SELECT key, value FROM app_settings ORDER BY key")}


# ============= ЮKASSA =============
def save_yookassa_payment(pid, ykid, url):
    _exec("""UPDATE master_payments SET yookassa_id = ?, confirmation_url = ?
             WHERE id = ?""", (ykid, url, pid))

def get_payment_by_yookassa(ykid):
    return _one("SELECT * FROM master_payments WHERE yookassa_id = ?", (ykid,))


# ============= ИЗБРАННОЕ (КЛИЕНТ) =============
def add_favorite(client_id: int, master_id: int):
    _exec("""INSERT OR IGNORE INTO client_favorites (client_id, master_id)
             VALUES (?, ?)""", (client_id, master_id))


def remove_favorite(client_id: int, master_id: int):
    _exec("""DELETE FROM client_favorites
             WHERE client_id = ? AND master_id = ?""", (client_id, master_id))


def is_favorite(client_id: int, master_id: int) -> bool:
    return _one("""SELECT id FROM client_favorites
                   WHERE client_id = ? AND master_id = ? LIMIT 1""",
                (client_id, master_id)) is not None


def get_favorites(client_id: int, limit: int = 50):
    """Все избранные мастера клиента (с актуальными данными профиля)."""
    return _all("""
        SELECT f.master_id, f.created_at,
               m.user_id, m.link_code, m.display_name, m.address, m.about,
               m.avatar_bytes, m.city, m.is_promoted, m.promoted_until, m.is_vip,
               (SELECT COUNT(*) FROM master_works WHERE master_id = m.user_id) as works_count,
               (SELECT COUNT(*) FROM master_reviews WHERE master_id = m.user_id) as reviews_count,
               (SELECT AVG(rating) FROM master_reviews WHERE master_id = m.user_id) as avg_rating
        FROM client_favorites f
        JOIN masters m ON m.user_id = f.master_id
        WHERE f.client_id = ? AND m.is_active = 1
        ORDER BY f.created_at DESC
        LIMIT ?
    """, (client_id, limit))


def count_favorites(client_id: int) -> int:
    r = _one("""SELECT COUNT(*) as c FROM client_favorites
                WHERE client_id = ?""", (client_id,))
    return r["c"] if r else 0


# ============= АНАЛИТИКА ПЕРЕХОДОВ =============
def log_visit(source, kind, master_id, user_id, is_new_user):
    """kind: 'ad' | 'master' | 'qr'."""
    _exec("""INSERT INTO link_visits (source, kind, master_id, user_id, is_new_user)
             VALUES (?, ?, ?, ?, ?)""",
          (source, kind, master_id, user_id, 1 if is_new_user else 0))


def get_ad_visits(days=30):
    """Все рекламные переходы по источникам."""
    return _all("""SELECT source,
                          COUNT(*) as total,
                          COUNT(DISTINCT user_id) as unique_users,
                          SUM(CASE WHEN is_new_user = 1 THEN 1 ELSE 0 END) as new_users,
                          MAX(created_at) as last_visit
                   FROM link_visits
                   WHERE kind = 'ad' AND created_at >= datetime('now', ?)
                   GROUP BY source
                   ORDER BY total DESC""", (f'-{days} days',))


def get_master_visits(mid, days=30):
    """Переходы на личную ссылку и QR мастера."""
    rows = _all("""SELECT kind,
                          COUNT(*) as total,
                          COUNT(DISTINCT user_id) as unique_users,
                          SUM(CASE WHEN is_new_user = 1 THEN 1 ELSE 0 END) as new_users
                   FROM link_visits
                   WHERE master_id = ? AND created_at >= datetime('now', ?)
                   GROUP BY kind""", (mid, f'-{days} days'))
    result = {"master_link": 0, "master_link_unique": 0, "master_link_new": 0,
              "qr": 0, "qr_unique": 0, "qr_new": 0}
    for r in rows:
        if r["kind"] == "master":
            result["master_link"] = r["total"]
            result["master_link_unique"] = r["unique_users"]
            result["master_link_new"] = r["new_users"]
        elif r["kind"] == "qr":
            result["qr"] = r["total"]
            result["qr_unique"] = r["unique_users"]
            result["qr_new"] = r["new_users"]
    return result


def get_total_ad_visits(days=30):
    r = _one("""SELECT COUNT(*) as total, COUNT(DISTINCT user_id) as unique_users,
                       SUM(CASE WHEN is_new_user = 1 THEN 1 ELSE 0 END) as new_users
                FROM link_visits
                WHERE kind = 'ad' AND created_at >= datetime('now', ?)""",
             (f'-{days} days',))
    return {"total": r["total"] or 0, "unique_users": r["unique_users"] or 0,
            "new_users": r["new_users"] or 0}


def get_total_master_visits(days=30):
    r = _one("""SELECT COUNT(*) as total FROM link_visits
                WHERE kind IN ('master','qr') AND created_at >= datetime('now', ?)""",
             (f'-{days} days',))
    return r["total"] if r else 0