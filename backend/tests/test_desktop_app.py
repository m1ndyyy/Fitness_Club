from pathlib import Path

from desktop_app import find_env_file


def test_packaged_app_finds_backend_environment_file(tmp_path: Path) -> None:
    backend = tmp_path / "backend"
    application = backend / "dist" / "FORMA"
    application.mkdir(parents=True)
    env_file = backend / ".env"
    env_file.write_text("SECRET_KEY=example", encoding="utf-8")

    assert find_env_file(application) == env_file


def test_nearest_environment_file_takes_precedence(tmp_path: Path) -> None:
    backend = tmp_path / "backend"
    application = backend / "dist" / "FORMA"
    application.mkdir(parents=True)
    ancestor_env = backend / ".env"
    local_env = application / ".env"
    ancestor_env.write_text("SECRET_KEY=ancestor", encoding="utf-8")
    local_env.write_text("SECRET_KEY=local", encoding="utf-8")

    assert find_env_file(application) == local_env
