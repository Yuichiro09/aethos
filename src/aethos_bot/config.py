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


def _parse_choice(value: str, *, allowed: set[str]) -> str:
    normalized = value.strip().lower()
    if normalized in allowed:
        return normalized
    raise ValueError(f"Invalid value: {value!r}. Allowed: {sorted(allowed)}")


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
    discord_sync_mode: str

    llm_base_url: str
    llm_model: str
    llm_timeout_sec: float
    llm_api_key: str | None

    discord_ephemeral: bool

    translate_default_to: str
    translate_default_source: str

    chat_enabled: bool
    chat_system_prompt: str
    chat_allow_dms: bool
    chat_trigger_mention: bool
    chat_trigger_reply: bool
    chat_max_turns: int
    chat_temperature: float
    chat_max_tokens: int
    chat_max_context_chars: int
    chat_max_message_chars: int
    chat_debug: bool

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

        discord_sync_mode = os.getenv("DISCORD_SYNC_MODE", "").strip()
        if discord_sync_mode:
            discord_sync_mode = _parse_choice(discord_sync_mode, allowed={"guild", "global"})
        else:
            discord_sync_mode = "guild" if discord_guild_id else "global"

        llm_base_url = os.getenv("LLM_BASE_URL", "http://127.0.0.1:11434/v1")
        llm_timeout_sec = float(os.getenv("LLM_TIMEOUT_SEC", "60"))
        llm_api_key = os.getenv("LLM_API_KEY") or None

        ephemeral_raw = os.getenv("DISCORD_EPHEMERAL", "true")
        discord_ephemeral = _parse_bool(ephemeral_raw)

        translate_default_to = os.getenv("TRANSLATE_DEFAULT_TO", "en").strip() or "en"
        translate_default_source = os.getenv("TRANSLATE_DEFAULT_SOURCE", "auto").strip() or "auto"

        chat_enabled = _parse_bool(os.getenv("CHAT_ENABLED", "false"))
        chat_system_prompt = os.getenv(
            "CHAT_SYSTEM_PROMPT",
            "Tu es Aethos, un assistant utile dans un serveur Discord. Réponds en français, de façon concise et correcte.",
        ).strip()
        chat_allow_dms = _parse_bool(os.getenv("CHAT_ALLOW_DMS", "false"))
        chat_trigger_mention = _parse_bool(os.getenv("CHAT_TRIGGER_MENTION", "true"))
        chat_trigger_reply = _parse_bool(os.getenv("CHAT_TRIGGER_REPLY", "true"))
        chat_max_turns = int(os.getenv("CHAT_MAX_TURNS", "8"))
        chat_temperature = float(os.getenv("CHAT_TEMPERATURE", "0.4"))
        chat_max_tokens = int(os.getenv("CHAT_MAX_TOKENS", "500"))
        chat_max_context_chars = int(os.getenv("CHAT_MAX_CONTEXT_CHARS", "8000"))
        chat_max_message_chars = int(os.getenv("CHAT_MAX_MESSAGE_CHARS", "2000"))
        chat_debug = _parse_bool(os.getenv("CHAT_DEBUG", "false"))

        return cls(
            discord_token=discord_token,
            discord_guild_id=discord_guild_id,
            discord_prune_global_commands=discord_prune_global_commands,
            discord_prune_guild_commands=discord_prune_guild_commands,
            discord_sync_mode=discord_sync_mode,
            llm_base_url=llm_base_url,
            llm_model=llm_model,
            llm_timeout_sec=llm_timeout_sec,
            llm_api_key=llm_api_key,
            discord_ephemeral=discord_ephemeral,
            translate_default_to=translate_default_to,
            translate_default_source=translate_default_source,
            chat_enabled=chat_enabled,
            chat_system_prompt=chat_system_prompt,
            chat_allow_dms=chat_allow_dms,
            chat_trigger_mention=chat_trigger_mention,
            chat_trigger_reply=chat_trigger_reply,
            chat_max_turns=chat_max_turns,
            chat_temperature=chat_temperature,
            chat_max_tokens=chat_max_tokens,
            chat_max_context_chars=chat_max_context_chars,
            chat_max_message_chars=chat_max_message_chars,
            chat_debug=chat_debug,
        )
