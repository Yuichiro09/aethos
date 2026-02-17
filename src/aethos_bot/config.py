from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

try:
    from dotenv import find_dotenv, load_dotenv
except Exception:  # pragma: no cover
    find_dotenv = None
    load_dotenv = None


def _parse_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "y", "on"}:
        return True
    if normalized in {"0", "false", "no", "n", "off"}:
        return False
    raise ValueError(f"Invalid boolean value: {value!r}")


def _load_env() -> None:
    if load_dotenv is None:
        return

    env_path = None
    if find_dotenv is not None:
        env_path = find_dotenv(usecwd=True)

    if env_path:
        load_dotenv(env_path)
        return

    load_dotenv(Path.cwd() / ".env")


@dataclass(frozen=True)
class Settings:
    discord_token: str
    discord_guild_id: int | None
    discord_prune_global_commands: bool
    discord_prune_guild_commands: bool

    llm_base_url: str
    llm_model: str
    llm_timeout_sec: float
    llm_api_key: str | None

    discord_ephemeral: bool

    translate_default_to: str
    translate_default_source: str

    @classmethod
    def load(cls) -> "Settings":
        _load_env()

        missing: list[str] = []

        discord_token = os.getenv("DISCORD_TOKEN")
        if not discord_token:
            missing.append("DISCORD_TOKEN")

        llm_model = os.getenv("LLM_MODEL")
        if not llm_model:
            missing.append("LLM_MODEL")

        if missing:
            missing_list = ", ".join(missing)
            raise RuntimeError(
                f"Missing required environment variable(s): {missing_list}. "
                "Create a .env file or export them in your shell."
            )

        guild_id_raw = os.getenv("DISCORD_GUILD_ID")
        discord_guild_id = int(guild_id_raw) if guild_id_raw else None

        prune_global_raw = os.getenv("DISCORD_PRUNE_GLOBAL_COMMANDS", "false")
        discord_prune_global_commands = _parse_bool(prune_global_raw)

        prune_guild_raw = os.getenv("DISCORD_PRUNE_GUILD_COMMANDS", "false")
        discord_prune_guild_commands = _parse_bool(prune_guild_raw)

        llm_base_url = os.getenv("LLM_BASE_URL", "http://127.0.0.1:11434/v1")
        llm_timeout_sec = float(os.getenv("LLM_TIMEOUT_SEC", "60"))
        llm_api_key = os.getenv("LLM_API_KEY") or None

        ephemeral_raw = os.getenv("DISCORD_EPHEMERAL", "true")
        discord_ephemeral = _parse_bool(ephemeral_raw)

        translate_default_to = os.getenv("TRANSLATE_DEFAULT_TO", "en").strip() or "en"
        translate_default_source = os.getenv("TRANSLATE_DEFAULT_SOURCE", "auto").strip() or "auto"

        return cls(
            discord_token=discord_token,
            discord_guild_id=discord_guild_id,
            discord_prune_global_commands=discord_prune_global_commands,
            discord_prune_guild_commands=discord_prune_guild_commands,
            llm_base_url=llm_base_url,
            llm_model=llm_model,
            llm_timeout_sec=llm_timeout_sec,
            llm_api_key=llm_api_key,
            discord_ephemeral=discord_ephemeral,
            translate_default_to=translate_default_to,
            translate_default_source=translate_default_source,
        )
