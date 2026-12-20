from __future__ import annotations

import logging
import os
import time
from pathlib import Path

import uvicorn

from desktop_runtime import configure_runtime, show_error, verify_database
from service_config import API_HOST, API_PORT


def main() -> int:
    log_directory = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "FORMA"
    log_directory.mkdir(parents=True, exist_ok=True)
    log_path = log_directory / "api.log"
    logging.basicConfig(
        filename=log_path,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )

    try:
        configure_runtime()
        from app.core.config import settings

        if not settings.database_url:
            raise RuntimeError("В backend\\.env не задан DATABASE_URL.")

        deadline = time.monotonic() + 30
        while True:
            try:
                verify_database()
                break
            except RuntimeError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(1)

        from app.main import app

        uvicorn.run(
            app,
            host=API_HOST,
            port=API_PORT,
            log_level="info" if settings.debug else "warning",
            access_log=False,
            log_config=None,
        )
        return 0
    except Exception as error:
        logging.exception("FORMA API startup failed")
        message = str(error) or error.__class__.__name__
        show_error(message, log_path)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
