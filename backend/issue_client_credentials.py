import argparse
import secrets

from sqlalchemy import func, select
from sqlalchemy.engine import Engine

from app.core.security import hash_password
from app.repositories.admin import table
from app.repositories.users import get_engine

CONFIRMATION = "RESET_CLIENT_PASSWORDS"


def issue_credentials(engine: Engine) -> list[dict[str, str]]:
    users = table(engine, "USERS")
    credentials = []
    with engine.begin() as connection:
        clients = list(connection.execute(
            select(users.c.user_id, users.c.full_name, users.c.email)
            .where(func.lower(users.c.role) == "client")
            .order_by(users.c.user_id)
        ).mappings())
        for client in clients:
            password = secrets.token_urlsafe(18)
            connection.execute(
                users.update()
                .where(users.c.user_id == client["user_id"])
                .values(password_hash=hash_password(password))
            )
            credentials.append({
                "email": client["email"],
                "password": password,
            })
    return credentials


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Issue new login passwords for existing client accounts."
    )
    parser.add_argument(
        "--confirm",
        choices=(CONFIRMATION,),
        help="required to replace every existing client's current password",
    )
    args = parser.parse_args()

    engine = get_engine()
    if engine is None:
        raise SystemExit("Сначала настройте DATABASE_URL в backend/.env")

    users = table(engine, "USERS")
    with engine.connect() as connection:
        count = connection.scalar(
            select(func.count()).select_from(users).where(
                func.lower(users.c.role) == "client"
            )
        ) or 0
    if not args.confirm:
        print(f"Client accounts in database: {count}. No passwords were changed.")
        print(f"Issue new passwords only with --confirm {CONFIRMATION}.")
        return 0
    if count == 0:
        print("No client accounts found; no changes were made.")
        return 0

    credentials = issue_credentials(engine)
    print("New passwords were saved in the database as Argon2 hashes.")
    print("Keep this output private and deliver each credential to its owner.")
    print("Email\tPassword")
    for credential in credentials:
        print(f"{credential['email']}\t{credential['password']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
