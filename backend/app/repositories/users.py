from functools import lru_cache

from sqlalchemy import Integer, column, create_engine, event, func, select, table
from sqlalchemy.engine import Engine

from app.core.config import settings
from app.schemas.auth import Profile, Role

users = table(
    "USERS", column("user_id", Integer), column("full_name"), column("email"),
    column("phone"), column("role"), column("created_at"), column("password_hash"),
)


@lru_cache(maxsize=1)
def get_engine() -> Engine | None:
    if not settings.database_url:
        return None
    engine = create_engine(settings.database_url, pool_pre_ping=True, hide_parameters=True)
    if engine.dialect.name == "sqlite":
        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, _record) -> None:
            connection.execute("PRAGMA foreign_keys = ON")
    return engine


class UserRepository:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def email_exists(self, email: str) -> bool:
        c = users.c
        query = select(c.user_id).where(func.lower(c.email) == email.casefold()).limit(1)
        with self.engine.connect() as connection:
            return connection.execute(query).first() is not None

    def credentials(self, email: str) -> tuple[int, str, str] | None:
        c = users.c
        query = select(c.user_id, c.password_hash, c.role).where(
            func.lower(c.email) == email.casefold()
        )
        with self.engine.connect() as connection:
            row = connection.execute(query).one_or_none()
        if row is None:
            return None
        return row.user_id, row.password_hash, str(row.role).casefold()

    def profile(self, user_id: int) -> Profile | None:
        c = users.c
        query = select(c.user_id, c.full_name.label("name"), c.email, c.phone, c.role, c.created_at)
        with self.engine.connect() as connection:
            row = connection.execute(query.where(c.user_id == user_id)).mappings().one_or_none()
        if row is None:
            return None
        data = dict(row)
        data["role"] = str(data["role"]).casefold()
        if data["role"] not in Role:
            return None
        return Profile.model_validate(data)
