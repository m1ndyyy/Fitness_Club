from fastapi import HTTPException
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from app.core.clock import club_now
from app.repositories import attendance as repo
from app.repositories import workflows as workflow_repo
from app.repositories.bookings import transaction
from app.schemas.attendance import ManagerBooking, Review, ReviewInput, ReviewPatch


def mark(engine: Engine, key: int, manager: int, outcome: str) -> ManagerBooking:
    with transaction(engine) as db:
        initial = db.get(db.t.booking, key)
        if initial is None:
            raise HTTPException(404, "Запись не найдена")
        workflow, history, _, notifications = workflow_repo.tables(engine)
        state = db.conn.execute(
            workflow.select().where(workflow.c.booking_id == key)
        ).mappings().one_or_none()
        if state is not None and state.status not in {"confirmed", "completed", "no_show"}:
            raise HTTPException(409, "Сначала подтвердите запись")
        session = db.get(db.t.session, initial.session_id, lock=True)
        booking = db.get(db.t.booking, key, lock=True)
        if session is None or booking is None or booking.session_id != initial.session_id:
            raise HTTPException(409, "Запись изменилась")
        if booking.status == "confirmed" and booking.attendance == outcome:
            return ManagerBooking.model_validate(booking)
        if session.start_at > club_now():
            raise HTTPException(409, "Занятие ещё не началось")
        if not repo.mark_visited(db, key, manager, outcome):
            raise HTTPException(409, "Посещение нельзя отметить")
        if state is not None and state.status == "confirmed":
            next_status = "completed" if outcome == "attended" else "no_show"
            db.conn.execute(workflow.update().where(
                workflow.c.booking_id == key
            ).values(status=next_status, updated_at=club_now()))
            db.conn.execute(history.insert().values(
                booking_id=key, actor_id=manager, old_status="confirmed",
                new_status=next_status, details=None, created_at=club_now(),
            ))
            db.conn.execute(notifications.insert().values(
                user_id=booking.user_id, category="booking",
                title="Посещение завершено" if outcome == "attended" else "Зафиксирована неявка",
                message="Администратор отметил посещение тренировки."
                if outcome == "attended" else "Администратор отметил неявку на тренировку.",
                booking_id=key, membership_request_id=None,
                created_at=club_now(), read_at=None,
            ))
        return ManagerBooking.model_validate(db.get(db.t.booking, key, lock=True))


def add_review(engine: Engine, owner: int, key: int, data: ReviewInput) -> Review:
    reviews = repo.review_table(engine)
    duplicate = HTTPException(409, "Отзыв уже существует")
    try:
        with transaction(engine) as db:
            booking = db.get(db.t.booking, key, owner, lock=True)
            if booking is None:
                raise HTTPException(404, "Запись не найдена")
            if booking.status != "confirmed" or booking.attendance != "attended":
                raise HTTPException(409, "Сначала менеджер должен подтвердить посещение")
            if repo.already_reviewed(db, reviews, key):
                raise duplicate
            row = db.insert(reviews, dict(booking_id=key, created_at=club_now(), **data.model_dump()))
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
