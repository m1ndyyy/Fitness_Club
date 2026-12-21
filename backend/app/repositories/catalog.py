from sqlalchemy import ColumnElement, Numeric, Select, column, select, table
from sqlalchemy.engine import Engine, RowMapping

from app.repositories.users import users

trainer = table("TRAINER", column("trainer_id"), column("user_id"),
                column("specialization"), column("experience_years"))
hall = table(
    "HALL", column("hall_id"), column("name"), column("capacity"), column("description"),
    column("is_available"), column("unavailable_reason"),
)
class_type = table("CLASS_TYPE", column("type_id"), column("name"), column("description"))
membership = table("MEMBERSHIP", column("membership_id"), column("name"),
                   column("price", Numeric(10, 2)), column("visit_count"), column("duration_days"))

trainers = select(
    trainer.c.trainer_id, users.c.full_name.label("name"), trainer.c.specialization, trainer.c.experience_years
).select_from(trainer.join(users, trainer.c.user_id == users.c.user_id)).order_by(users.c.full_name, trainer.c.trainer_id)
halls = select(hall).order_by(hall.c.name, hall.c.hall_id)
class_types = select(class_type).order_by(class_type.c.name, class_type.c.type_id)
memberships = select(membership).order_by(membership.c.name, membership.c.membership_id)


class CatalogRepository:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def page(self, query: Select, limit: int, offset: int) -> list[RowMapping]:
        statement = query.limit(limit).offset(offset)
        with self.engine.connect() as connection:
            return list(connection.execute(statement).mappings())

    def find(self, query: Select, condition: ColumnElement[bool]) -> RowMapping | None:
        statement = query.where(condition)
        with self.engine.connect() as connection:
            return connection.execute(statement).mappings().one_or_none()
