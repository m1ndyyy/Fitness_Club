from functools import lru_cache

from sqlalchemy import MetaData, Table, select
from sqlalchemy.engine import Engine, RowMapping

from app.repositories.bookings import Repository


@lru_cache(maxsize=1)
def review_table(engine: Engine) -> Table:
    return Table("REVIEW", MetaData(), autoload_with=engine, resolve_fks=False)


def mark_visited(db: Repository, key: int, manager: int, outcome: str) -> bool:
    b = db.t.booking
    statement = b.update().where(
        b.c.booking_id == key, b.c.status == "confirmed", b.c.attendance == "pending"
    ).values(attendance=outcome, marked_by=manager)
    return db.conn.execute(statement).rowcount == 1


def owned_reviews(db: Repository, reviews: Table, owner: int,
                  key: int | None = None) -> list[RowMapping]:
    b = db.t.booking
    query = select(reviews).select_from(
        reviews.join(b, b.c.booking_id == reviews.c.booking_id)
    ).where(b.c.user_id == owner)
    if key is not None:
        query = query.where(reviews.c.review_id == key)
    return list(db.conn.execute(query.order_by(reviews.c.review_id.desc())).mappings())


def already_reviewed(db: Repository, reviews: Table, booking_id: int) -> bool:
    query = select(reviews.c.review_id).where(reviews.c.booking_id == booking_id)
    return db.conn.scalar(query) is not None


def change_review(db: Repository, reviews: Table, key: int, owner: int,
                  changes: dict | None) -> RowMapping | None:
    if not owned_reviews(db, reviews, owner, key):
        return None
    row = db.get(reviews, key, lock=True)
    if row is None or db.get(db.t.booking, row.booking_id, owner) is None:
        return None
    if changes is None:
        db.conn.execute(reviews.delete().where(reviews.c.review_id == key))
        return row
    db.conn.execute(reviews.update().where(reviews.c.review_id == key).values(**changes))
    return db.get(reviews, key, lock=True)
