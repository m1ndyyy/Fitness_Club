from contextlib import contextmanager
from functools import lru_cache
from collections.abc import Iterator
from datetime import datetime

from sqlalchemy import MetaData, Table, func, or_, select
from sqlalchemy.engine import Connection, Engine, RowMapping
from sqlalchemy.exc import SQLAlchemyError


@lru_cache(maxsize=64)
def table(engine: Engine, name: str) -> Table:
    return Table(name, MetaData(), autoload_with=engine, resolve_fks=False)


# Ключи задаются только в коде маршрутов.
REFERENCES = {
    "TRAINER": ("CLASS_SESSION", "trainer_id"),
    "HALL": ("CLASS_SESSION", "hall_id"),
    "CLASS_TYPE": ("CLASS_SESSION", "type_id"),
    "SCHEDULE": ("CLASS_SESSION", "schedule_id"),
    "MEMBERSHIP": ("CLIENT_MEMBERSHIP", "membership_id"),
    "CLASS_SESSION": ("BOOKING", "session_id"),
}


@contextmanager
def write(engine: Engine, name: str) -> Iterator["Store"]:
    names = {name, REFERENCES[name][0]}
    if name == "CLASS_SESSION":
        names.update(["TRAINER", "HALL", "CLASS_TYPE", "SCHEDULE"])
    if name == "HALL":
        names.update(["BOOKING", "BOOKING_WORKFLOW", "CLASS_SESSION", "NOTIFICATION"])
    if name == "TRAINER":
        names.add("USERS")
    for item in names:
        table(engine, item)
    with engine.begin() as conn:
        if engine.dialect.name == "sqlite":
            conn.exec_driver_sql("BEGIN IMMEDIATE")
        elif engine.dialect.name not in {"postgresql", "mysql", "mariadb", "mssql"}:
            raise SQLAlchemyError("Нет стратегии блокировки")
        yield Store(conn)


class Store:
    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def get(self, name: str, key: int, lock: bool = True) -> RowMapping | None:
        t = table(self.conn.engine, name)
        query = select(t).where(t.primary_key.columns[0] == key)
        if lock:
            query = query.with_for_update().with_hint(t, "WITH (UPDLOCK, HOLDLOCK)", "mssql")
        return self.conn.execute(query).mappings().one_or_none()

    def linked(self, name: str, key: int, active: bool = False) -> int:
        target, field = REFERENCES[name]
        t = table(self.conn.engine, target)
        q = select(func.count()).select_from(t).where(t.c[field] == key)
        if active:
            q = q.where(t.c.status != "cancelled")
        return self.conn.scalar(q) or 0

    def trainer_exists(self, user_id: int) -> bool:
        t = table(self.conn.engine, "TRAINER")
        return self.conn.scalar(select(t.c.trainer_id).where(t.c.user_id == user_id)) is not None

    def hall_limit(self, key: int) -> int:
        t = table(self.conn.engine, "CLASS_SESSION")
        b = table(self.conn.engine, "BOOKING")
        workflow = table(self.conn.engine, "BOOKING_WORKFLOW")
        session_id = func.coalesce(workflow.c.proposed_session_id, b.c.session_id)
        counts = select(func.count().label("occupied")).select_from(
            b.outerjoin(workflow, workflow.c.booking_id == b.c.booking_id)
            .join(t, t.c.session_id == session_id)
        ).where(
            t.c.hall_id == key,
            b.c.status != "cancelled",
        ).group_by(t.c.session_id).subquery()
        return self.conn.scalar(select(func.max(counts.c.occupied))) or 0

    def candidates(self, values: dict, end: datetime, key: int | None) -> list[RowMapping]:
        c = table(self.conn.engine, "CLASS_SESSION").c
        query = select(c.start_at, c.duration_min).where(
            c.session_id != key, c.start_at < end,
            or_(c.hall_id == values["hall_id"], c.trainer_id == values["trainer_id"]),
        )
        return list(self.conn.execute(query).mappings())

    def save(self, name: str, key: int | None, fields: dict) -> RowMapping:
        t = table(self.conn.engine, name)
        if key is None:
            key = self.conn.execute(t.insert().values(**fields)).inserted_primary_key[0]
        else:
            self.conn.execute(t.update().where(t.primary_key.columns[0] == key).values(**fields))
        result = self.get(name, key)
        if result is None:
            raise SQLAlchemyError("Нет результата записи")
        return result

    def delete(self, name: str, key: int) -> None:
        t = table(self.conn.engine, name)
        self.conn.execute(t.delete().where(t.primary_key.columns[0] == key))


def page(engine: Engine, name: str, offset: int, limit: int,
         user_id: int | None = None, session_id: int | None = None) -> list[RowMapping]:
    t = table(engine, name)
    q = select(t).order_by(t.primary_key.columns[0]).limit(limit).offset(offset)
    if user_id is not None:
        q = q.where(t.c.user_id == user_id)
    if session_id is not None:
        q = q.where(t.c.session_id == session_id)
    with engine.connect() as conn:
        return list(conn.execute(q).mappings())
