from getpass import getpass

from sqlalchemy.exc import IntegrityError

from app.repositories.users import get_engine
from app.schemas.staff import UserCreate
from app.services.staff import create_user


def main() -> None:
    engine = get_engine()
    if engine is None:
        raise SystemExit("Сначала настройте DATABASE_URL в backend/.env")

    print("Создание дополнительной учётной записи администратора Fitness Club.")
    login = input("Логин (латиница): ").strip()
    full_name = input("Имя и фамилия: ").strip()
    email = input("Электронная почта: ").strip()
    phone = input("Телефон: ").strip()
    password = getpass("Пароль (не менее 8 символов): ")
    if password != getpass("Повторите пароль: "):
        raise SystemExit("Пароли не совпадают.")
    if input("Введите CREATE для подтверждения: ").strip() != "CREATE":
        raise SystemExit("Создание отменено.")

    try:
        data = UserCreate(
            login=login,
            full_name=full_name,
            email=email,
            phone=phone,
            password=password,
            role="admin",
        )
    except ValueError:
        raise SystemExit("Проверьте логин, имя, email, телефон и требования к паролю.") from None

    try:
        user = create_user(engine, data)
    except IntegrityError:
        raise SystemExit("Логин или электронная почта уже используются.") from None
    print(f"Администратор создан (ID {user['user_id']}, {email}). Пароль не сохранён в файлах.")


if __name__ == "__main__":
    main()
