from __future__ import annotations

import argparse
import sys

from client_app import api_is_available, main as run_client
from desktop_runtime import find_env_file


def main() -> int:
    parser = argparse.ArgumentParser(description="Запуск клиента FORMA.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="проверить доступность отдельно запущенного API",
    )
    args = parser.parse_args()
    if args.check:
        if not api_is_available():
            print("API недоступно. Запустите БД и API через FORMA Server Control.", file=sys.stderr)
            return 1
        print("OK: отдельное API FORMA доступно.")
        return 0
    return run_client()


if __name__ == "__main__":
    raise SystemExit(main())
