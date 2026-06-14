from __future__ import annotations

from rich.console import Console

cli_console = Console(stderr=True)


class CliError(Exception):
    pass
