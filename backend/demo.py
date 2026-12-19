"""Демонстрационные данные для локальной копии импортированной базы Fitness Club."""
import json
import secrets
from datetime import datetime, time, timedelta
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.clock import club_now
from app.core.security import hash_password, verify_password
from app.repositories.users import get_engine

FILE = Path(__file__).with_name("demo-accounts.json")
NAMES = {"client": "Анна Демо", "manager": "Михаил Демо", "admin": "Ирина Демо"}
SCHEDULE = "Демонстрационная неделя"


def accounts(conn: Connection, database: str) -> dict[str, int]:
    if not FILE.exists():
        data = {role: {"email": f"{role}@demo.example.test", "password": secrets.token_urlsafe(18)}
                for role in NAMES}
        with FILE.open("x", encoding="utf-8") as file:
            json.dump({"database": database, "accounts": data}, file, indent=2)
    saved = json.loads(FILE.read_text(encoding="utf-8"))
    if saved["database"] != database:
        raise RuntimeError("Файл аккаунтов принадлежит другой базе")
    ids = {}
    for role, name in NAMES.items():
        account = saved["accounts"][role]
        email = f"{role}@demo.example.test"
        if account["email"] != email:
            raise RuntimeError("Неверный адрес демоаккаунта")
        existing = conn.execute(text("""
            SELECT user_id, role, password_hash FROM USERS WHERE email=:email
        """), {"email": email}).one_or_none()
        if existing:
            if existing.role != role or not verify_password(account["password"], existing.password_hash):
                raise RuntimeError("Существующая учётная запись не совпадает с демонстрационной")
            ids[role] = existing.user_id
        else:
            ids[role] = conn.execute(text("""
                INSERT INTO USERS(login, full_name, email, password_hash, phone, role, created_at)
                OUTPUT inserted.user_id VALUES (:login,:name,:email,:pwd,:phone,:role,:created)
            """), dict(login="demo_" + role, name=name, email=email,
                       pwd=hash_password(account["password"]), phone="demo-" + role,
                       role=role, created=club_now().date() - timedelta(days=1))).scalar_one()
    return ids


def populate(conn: Connection, database: str) -> None:
    now = club_now()
    today = now.date()
    owner = accounts(conn, database)["client"]
    schedule = conn.execute(text("SELECT schedule_id FROM SCHEDULE WHERE name=:name"),
                            {"name": SCHEDULE}).scalar_one_or_none()
    if schedule is None:
        schedule = conn.execute(text("INSERT INTO SCHEDULE(name) OUTPUT inserted.schedule_id VALUES (:name)"),
                                {"name": SCHEDULE}).scalar_one()
    templates = conn.execute(text("""
        SELECT TOP 6 * FROM CLASS_SESSION WHERE schedule_id<>:id ORDER BY session_id
    """), {"id": schedule}).mappings().all()
    if len(templates) != 6:
        raise RuntimeError("Сначала загрузите шесть занятий из Excel")
    cards = []
    for visits in (8, 12):
        plan = conn.execute(text("SELECT * FROM MEMBERSHIP WHERE visit_count=:n ORDER BY membership_id"),
                            {"n": visits}).first()
        if not plan:
            raise RuntimeError("Не найден тариф")
        card = conn.execute(text("""
            SELECT TOP 1 client_membership_id FROM CLIENT_MEMBERSHIP WHERE user_id=:u
            AND membership_id=:m AND status='active' AND remaining_visits>0
            AND start_date<=:day AND end_date>=:last ORDER BY client_membership_id DESC
        """), dict(u=owner, m=plan.membership_id, day=today, last=today + timedelta(days=7))).scalar()
        if card is None:
            card = conn.execute(text("""
                INSERT INTO CLIENT_MEMBERSHIP(user_id,membership_id,start_date,end_date,remaining_visits,status)
                OUTPUT inserted.client_membership_id VALUES (:u,:m,:start,:end,:n,'active')
            """), dict(u=owner, m=plan.membership_id, start=today - timedelta(days=1),
                       end=today + timedelta(days=plan.duration_days - 2), n=visits)).scalar_one()
        cards.append(card)

    def lesson(start: datetime, index: int) -> int:
        existing = conn.execute(text("""
            SELECT session_id FROM CLASS_SESSION WHERE schedule_id=:id AND start_at=:start
        """), dict(id=schedule, start=start)).scalar_one_or_none()
        if existing is not None:
            return existing
        row = templates[index % len(templates)]
        params = dict(row) | {"schedule_id": schedule, "start_at": start,
                              "finish": start + timedelta(minutes=row.duration_min)}
        if conn.execute(text("""
            SELECT TOP 1 session_id FROM CLASS_SESSION WHERE (trainer_id=:trainer_id OR hall_id=:hall_id)
            AND start_at<:finish AND DATEADD(minute,duration_min,start_at)>:start_at
        """), params).scalar():
            raise RuntimeError(f"Пересечение расписания {start}")
        return conn.execute(text("""
            INSERT INTO CLASS_SESSION(schedule_id,trainer_id,hall_id,type_id,title,description,
                                      photo_url,start_at,duration_min)
            OUTPUT inserted.session_id VALUES (:schedule_id,:trainer_id,:hall_id,:type_id,:title,
                                                :description,:photo_url,:start_at,:duration_min)
        """), params).scalar_one()

    first = today if now.time() < time(9) else today + timedelta(days=1)
    for i in range(14):
        lesson(datetime.combine(first + timedelta(days=i // 2), time(9 if i % 2 == 0 else 18)), i)
    if not conn.execute(text("""
        SELECT TOP 1 booking_id FROM BOOKING WHERE user_id=:u
    """), {"u": owner}).scalar():
        start = datetime.combine(today - timedelta(days=1), time(16))
        key = lesson(start, 0)
        conn.execute(text("""
            INSERT INTO BOOKING(user_id,session_id,client_membership_id,booking_date,status,attendance)
            VALUES (:u,:sid,:card,:booked,'confirmed','pending')
        """), dict(u=owner, sid=key, card=cards[0], booked=start - timedelta(hours=1)))
        conn.execute(text("""
            UPDATE CLIENT_MEMBERSHIP SET remaining_visits=remaining_visits-1 WHERE client_membership_id=:id
        """), {"id": cards[0]})
    print(f"Клиент {owner}, расписание {schedule}, период {first} — {first + timedelta(days=6)}")


if __name__ == "__main__":
    engine = get_engine()
    if engine is None or engine.dialect.name != "mssql":
        raise RuntimeError("Требуется SQL Server LocalDB")
    with engine.begin() as conn:
        database, local = conn.exec_driver_sql("SELECT DB_NAME(), CAST(SERVERPROPERTY('IsLocalDB') AS int)").one()
        if not local or not database.startswith("FitnessClub_Test_"):
            raise RuntimeError("Разрешена только тестовая LocalDB FitnessClub_Test_*")
        conn.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        populate(conn, database)
    print("Готово. Данные для входа в demo-accounts.json")
