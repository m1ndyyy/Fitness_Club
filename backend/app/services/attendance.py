from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from app.repositories import attendance as repo
from app.repositories.bookings import transaction
from app.schemas.attendance import ManagerBooking, Review, ReviewInput, ReviewPatch


def mark(engine: Engine, key: int) -> ManagerBooking:
    with transaction(engine) as db:
        initial = db.get(db.t.booking, key)
        if initial is None:
            raise HTTPException(404, "Запись не найдена")
        session = db.get(db.t.session, initial.session_id, lock=True)
        booking = db.get(db.t.booking, key, lock=True)
        if session is None or booking is None or booking.session_id != initial.session_id:
            raise HTTPException(409, "Запись изменилась")
        if booking.status == "visited" and booking.attendance_marked:
            return ManagerBooking.model_validate(booking)
        if session.start_at > datetime.now():
            raise HTTPException(409, "Занятие ещё не началось")
        if not repo.mark_visited(db, key):
            raise HTTPException(409, "Посещение нельзя отметить")
        return ManagerBooking.model_validate(db.get(db.t.booking, key, lock=True))


def add_review(engine: Engine, owner: int, key: int, data: ReviewInput) -> Review:
    reviews = repo.review_table(engine)
    duplicate = HTTPException(409, "Отзыв уже существует")
    try:
        with transaction(engine) as db:
            booking = db.get(db.t.booking, key, owner, lock=True)
            if booking is None:
                raise HTTPException(404, "Запись не найдена")
            if booking.status != "visited" or not booking.attendance_marked:
                raise HTTPException(409, "Сначала менеджер должен подтвердить посещение")
            if repo.already_reviewed(db, reviews, key):
                raise duplicate
            row = db.insert(reviews, dict(booking_id=key, created_at=datetime.now(), **data.model_dump()))
            return Review.model_validate(row)
    except IntegrityError:
        with transaction(engine, write=False) as db:
            if repo.already_reviewed(db, reviews, key):
                raise duplicate from None
        raise


def edit_review(engine: Engine, owner: int, key: int, patch: ReviewPatch | None) -> Review:
    reviews = repo.review_table(engine)
    with transaction(engine) as db:
        changes = patch.model_dump(exclude_unset=True) if patch is not None else None
        row = repo.change_review(db, reviews, key, owner, changes)
        if row is None:
            raise HTTPException(404, "Отзыв не найден")
        return Review.model_validate(row)
