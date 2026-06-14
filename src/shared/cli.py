from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from rich.console import Console

cli_console = Console(stderr=True)
ERROR_LOG_PATH = Path("logs/error.log")
APP_LOG_PATH = Path("logs/app.log")


class CliError(Exception):
    pass


def log_error(tool_name: str, message: str) -> None:
    ERROR_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    with ERROR_LOG_PATH.open("a", encoding="utf-8") as log_file:
        log_file.write(f"[{timestamp}] {tool_name}: {message}\n")


def log_app(tool_name: str, message: str) -> None:
    APP_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    with APP_LOG_PATH.open("a", encoding="utf-8") as log_file:
        log_file.write(f"[{timestamp}] {tool_name}: {message}\n")
