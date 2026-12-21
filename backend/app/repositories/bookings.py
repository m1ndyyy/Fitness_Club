from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import MetaData, Table, func, select
from sqlalchemy.engine import Connection, Engine, RowMapping
from sqlalchemy.exc import SQLAlchemyError



class Tables:
    def __init__(self, engine: Engine) -> None:
        metadata = MetaData()
        self.plan = Table("MEMBERSHIP", metadata, autoload_with=engine, resolve_fks=False)
        self.card = Table("CLIENT_MEMBERSHIP", metadata, autoload_with=engine, resolve_fks=False)
        self.payment = Table("PAYMENT", metadata, autoload_with=engine, resolve_fks=False)
        self.session = Table("CLASS_SESSION", metadata, autoload_with=engine, resolve_fks=False)
        self.hall = Table("HALL", metadata, autoload_with=engine, resolve_fks=False)
        self.booking = Table("BOOKING", metadata, autoload_with=engine, resolve_fks=False)
        self.workflow = Table("BOOKING_WORKFLOW", metadata, autoload_with=engine, resolve_fks=False)


@lru_cache(maxsize=1)
def tables(engine: Engine) -> Tables:
    return Tables(engine)


@contextmanager
def transaction(engine: Engine, write: bool = True) -> Iterator["Repository"]:
    schema = tables(engine)
    with engine.begin() as conn:
        if write and engine.dialect.name == "sqlite":
            conn.exec_driver_sql("BEGIN IMMEDIATE")
        elif write and engine.dialect.name not in {"postgresql", "mysql", "mariadb", "mssql"}:
            raise SQLAlchemyError("Нет стратегии блокировки")
        yield Repository(conn, schema)


class Repository:
    def __init__(self, conn: Connection, schema: Tables) -> None:
        self.conn = conn
        self.t = schema

    def get(self, table: Table, key: int, owner: int | None = None,
            lock: bool = False) -> RowMapping | None:
        pk = table.primary_key.columns[0]
        query = select(table).where(pk == key)
        if owner is not None:
            query = query.where(table.c.user_id == owner)
        if lock:
            query = query.with_for_update().with_hint(table, "WITH (UPDLOCK, HOLDLOCK)", "mssql")
        return self.conn.execute(query).mappings().one_or_none()

    def history(self, table: Table, owner: int) -> list[RowMapping]:
        query = select(table).where(table.c.user_id == owner).order_by(table.primary_key.columns[0].desc())
        return list(self.conn.execute(query).mappings())

    def insert(self, table: Table, values: dict) -> RowMapping:
        key = self.conn.execute(table.insert().values(**values)).inserted_primary_key[0]
        row = self.get(table, key)
        if row is None:
            raise SQLAlchemyError("Не удалось прочитать запись")
        return row

    def occupancy(self, session_id: int, owner: int) -> tuple[int, bool]:
        b = self.t.booking
        workflow = self.t.workflow
        query = select(
            func.count(b.c.booking_id),
            func.count(func.nullif(b.c.user_id, owner)),
        ).select_from(b.outerjoin(
            workflow, workflow.c.booking_id == b.c.booking_id,
        )).where(
            b.c.status != "cancelled",
            (b.c.session_id == session_id)
            | (
                (workflow.c.status == "reschedule_offered")
                & (workflow.c.proposed_session_id == session_id)
            ),
        )
        total, others = self.conn.execute(query).one()
        return total, total != others

    def book(self, values: dict) -> RowMapping:
        b = self.t.booking
        key = self.conn.scalar(select(b.c.booking_id).where(
            b.c.user_id == values["user_id"], b.c.session_id == values["session_id"],
            b.c.status == "cancelled",
        ))
        if key is None:
            return self.insert(b, values)
        self.conn.execute(b.update().where(b.c.booking_id == key).values(**values))
        return self.get(b, key, lock=True)

    def change_balance(self, key: int, delta: int) -> None:
        c = self.t.card
        query = c.update().where(c.c.client_membership_id == key)
        if delta < 0:
            query = query.where(c.c.remaining_visits > 0)
        result = self.conn.execute(query.values(remaining_visits=c.c.remaining_visits + delta))
        if result.rowcount != 1:
            raise SQLAlchemyError("Баланс не обновлён")

    def membership_paid(self, card: RowMapping) -> bool:
        c = self.t.card
        plan = self.t.plan
        price = self.conn.scalar(select(plan.c.price).where(
            plan.c.membership_id == card.membership_id,
        ))
        if price is None or price <= 0:
            return True
        paid = self.conn.scalar(select(func.count()).select_from(self.t.payment).where(
            self.t.payment.c.client_membership_id == card.client_membership_id,
            self.t.payment.c.status == "paid",
        )) or 0
        return paid > 0

    def cancel(self, key: int) -> None:
        b = self.t.booking
        result = self.conn.execute(b.update().where(
            b.c.booking_id == key, b.c.status == "confirmed"
        ).values(status="cancelled", attendance="not_applicable", marked_by=None))
        if result.rowcount != 1:
            raise SQLAlchemyError("Запись не обновлена")
