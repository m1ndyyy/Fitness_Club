"""Создаёт SQLite-базу и переносит в неё данные заказчика. Запуск: python database/import.py"""
import os, re, sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from openpyxl import load_workbook

ROOT = Path(__file__).parent
BACKEND = ROOT.parent / "backend"

DB = Path(os.environ.get("DB_PATH", BACKEND / "fitness_club.sqlite3"))
MEMBERSHIP_DAYS = 90  # в исходных данных срока действия нет
ROLES = {"авторизованный клиент": "client", "тренер": "trainer",
         "менеджер": "manager", "администратор": "admin"}
MARKS = {"Посетил": "attended", "Неявка": "no_show",
         "Ожидает занятия": "pending", "Не применимо": "not_applicable"}

def rows(name, sheet):
    ws = load_workbook(ROOT / "data" / f"Fitness_{name}_import.xlsx", data_only=True)[sheet]
    for row in ws.iter_rows(min_row=2, values_only=True):
        if isinstance(row[0], int) or name == "Users_Memberships" and row[0] and "@" in str(row[1]):
            yield [v.strip() if isinstance(v, str) else v for v in row]

def stamp(value):
    value = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    return value.strftime("%Y-%m-%d %H:%M:%S.%f")

def add(db, table, key, **data):
    """Возвращает id строки с такими key, при отсутствии создаёт её (без дублей)."""
    where = " AND ".join(f"{k} = ?" for k in key)
    found = db.execute(f"SELECT rowid FROM {table} WHERE {where}", list(key.values())).fetchone()
    if found:
        return found[0]
    data = {**key, **data}
    marks = ",".join("?" * len(data))
    return db.execute(f"INSERT INTO {table} ({','.join(data)}) VALUES ({marks})",
                      list(data.values())).lastrowid

def load(db):
    users, cards, halls, sessions = {}, {}, {}, {}
    schedule = add(db, "SCHEDULE", {"name": "Расписание клуба"})
    for login, email, pwd_hash, name, phone, role, created, trainer, card, status in rows("Users_Memberships", "Users"):
        uid = users[login] = add(db, "USERS", {"login": login}, email=email, full_name=name,
            phone=phone, role="trainer" if trainer else ROLES[role],
            password_hash=pwd_hash, created_at=str(created)[:10])
        if trainer:
            spec, experience = trainer.split(" / ")
            add(db, "TRAINER", {"user_id": uid}, specialization=spec,
                experience_years=int(re.search(r"\d+", experience)[0]))
        if card:
            title, total, left, price, end = card.rsplit(" - ", 4)
            mid = add(db, "MEMBERSHIP", {"name": title}, price=float(price),
                      visit_count=int(total), duration_days=MEMBERSHIP_DAYS)
            end = date.fromisoformat(end)
            cards[login] = add(db, "CLIENT_MEMBERSHIP", {"user_id": uid, "membership_id": mid},
                start_date=str(end - timedelta(MEMBERSHIP_DAYS)), end_date=str(end),
                remaining_visits=int(left), status="active" if status == "Активен" else "expired")
    for _, title, kind, text, coach, _, hall, capacity, _, _, start, minutes, photo, _ in rows("Schedule", "Schedule"):
        hall_name, hall_text = hall.split(" - ", 1)
        halls[hall_name] = add(db, "HALL", {"name": hall_name}, capacity=int(capacity), description=hall_text)
        coach_id = db.execute("SELECT trainer_id FROM TRAINER WHERE user_id = ?",
                              (users[coach.split(" (")[0]],)).fetchone()[0]
        sessions[title, stamp(start)] = add(db, "CLASS_SESSION",
            {"title": title, "start_at": stamp(start), "hall_id": halls[hall_name]},
            schedule_id=schedule, trainer_id=coach_id, type_id=add(db, "CLASS_TYPE", {"name": kind}),
            description=text, photo_url=photo, duration_min=int(minutes))
    booked = {}
    for _, client, _, title, _, _, start, _, _, status, mark, manager, created in rows("Bookings_Attendance", "Bookings"):
        login = client.split(" (")[0]
        booked[login, title] = add(db, "BOOKING",
            {"user_id": users[login], "session_id": sessions[title, stamp(start)]},
            client_membership_id=cards[login], booking_date=stamp(created),
            status={"Подтверждена": "confirmed", "Отменена": "cancelled"}[status],
            attendance=MARKS[mark], marked_by=users.get(manager))
    for _, title, _, _, _, login, _, rating, text, created in rows("Reviews", "Reviews"):
        if (login, title) not in booked:
            raise ValueError(f"Отзыв без записи на занятие: {login}, {title}")
        add(db, "REVIEW", {"booking_id": booked[login, title]}, rating=int(rating),
            comment=text, created_at=stamp(created))

db = sqlite3.connect(DB)
db.execute("PRAGMA foreign_keys = ON")
db.executescript((ROOT / "schema.sql").read_text(encoding="utf-8-sig"))
with db:  # одна транзакция: при ошибке ничего не запишется
    load(db)
assert not db.execute("PRAGMA foreign_key_check").fetchall()
for t in ("USERS", "TRAINER", "HALL", "CLASS_SESSION", "CLIENT_MEMBERSHIP", "BOOKING", "REVIEW"):
    print(t, db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
db.close()
