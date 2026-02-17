from __future__ import annotations

from .config import Settings
from .discord_app import run_bot


def main() -> None:
    settings = Settings.load()
    run_bot(settings)


if __name__ == "__main__":
    main()
