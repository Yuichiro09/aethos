from __future__ import annotations

from contextlib import asynccontextmanager
import re

import discord
from discord import app_commands

from .chat.history import ChatHistoryStore, ChatKey
from .config import Settings
from .llm.lmstudio import LMStudioClient
from .llm.lmstudio import LMStudioError, LMStudioTimeout
from .llm.service import LLMService


class AethosClient(discord.Client):
    def __init__(self, settings: Settings) -> None:
        intents = discord.Intents.default()
        if settings.chat_enabled:
            intents.message_content = True
            intents.messages = True
        super().__init__(intents=intents)

        self.settings = settings
        self.tree = app_commands.CommandTree(self)
        llm_client = LMStudioClient(
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            timeout_sec=settings.llm_timeout_sec,
            api_key=settings.llm_api_key,
        )
        self.llm = LLMService(llm_client)
        self.chat_history = ChatHistoryStore(
            max_turns=settings.chat_max_turns,
            max_message_chars=settings.chat_max_message_chars,
        )

        self._mention_regex = None

    async def setup_hook(self) -> None:
        from .commands.ping import register as register_ping
        from .commands.trad import register as register_trad
        from .commands.trad_message import register as register_trad_message

        if self.settings.discord_guild_id and self.settings.discord_prune_global_commands:
            await self._prune_global_commands()

        if self.settings.discord_guild_id and self.settings.discord_prune_guild_commands:
            await self._prune_guild_commands(self.settings.discord_guild_id)

        register_ping(self.tree, self.settings)
        register_trad(self.tree, self.settings, self.llm)
        register_trad_message(self.tree, self.settings, self.llm)

        await self._sync_commands()

    async def _prune_global_commands(self) -> None:
        print(
            "Pruning GLOBAL application commands (DISCORD_PRUNE_GLOBAL_COMMANDS=true). "
            "This removes duplicates when you are developing with guild sync."
        )
        try:
            existing = await self.tree.fetch_commands()
            print(f"Global commands before prune: {len(existing)}")
        except Exception as exc:
            print(f"Could not fetch global commands before prune: {exc}")

        # At this point (called before registering commands), the local tree is empty.
        # Syncing globally with an empty tree bulk-overwrites and deletes global commands.
        self.tree.clear_commands(guild=None)
        await self.tree.sync()

        try:
            remaining = await self.tree.fetch_commands()
            print(f"Global commands after prune: {len(remaining)}")
        except Exception as exc:
            print(f"Could not fetch global commands after prune: {exc}")

    async def _prune_guild_commands(self, guild_id: int) -> None:
        print(
            "Pruning GUILD application commands (DISCORD_PRUNE_GUILD_COMMANDS=true). "
            "This removes duplicates in the current server."
        )
        guild = discord.Object(id=guild_id)

        try:
            existing = await self.tree.fetch_commands(guild=guild)
            print(f"Guild commands before prune: {len(existing)} (guild {guild_id})")
        except Exception as exc:
            print(f"Could not fetch guild commands before prune: {exc}")

        # Called before registering commands: local tree has no guild-specific commands.
        # Syncing with an empty guild tree deletes all guild-scoped commands for this app.
        self.tree.clear_commands(guild=guild)
        await self.tree.sync(guild=guild)

        try:
            remaining = await self.tree.fetch_commands(guild=guild)
            print(f"Guild commands after prune: {len(remaining)} (guild {guild_id})")
        except Exception as exc:
            print(f"Could not fetch guild commands after prune: {exc}")

    async def _sync_commands(self) -> None:
        mode = self.settings.discord_sync_mode
        guild_id = self.settings.discord_guild_id

        if mode == "guild":
            if not guild_id:
                raise RuntimeError("DISCORD_SYNC_MODE=guild requires DISCORD_GUILD_ID.")
            print(f"Using DISCORD_GUILD_ID={guild_id} for guild sync")
            guild = discord.Object(id=guild_id)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            print(f"Slash commands sync: {len(synced)} (guild {guild_id})")
        else:
            synced = await self.tree.sync()
            print(f"Slash commands sync: {len(synced)} (global)")

        print(f"LLM base URL: {self.settings.llm_base_url} | model: {self.settings.llm_model}")
        print(
            "Chat mode: "
            f"{'enabled' if self.settings.chat_enabled else 'disabled'} "
            f"(CHAT_ENABLED={self.settings.chat_enabled} CHAT_DEBUG={self.settings.chat_debug})"
        )
        print(f"Discord sync mode: {mode}")
        if self.settings.chat_enabled:
            print(
                "Chat mode enabled (mention/reply). "
                "Requires 'Message Content Intent' enabled in the Discord Developer Portal."
            )
            print(
                "Chat settings: "
                f"allow_dms={self.settings.chat_allow_dms} "
                f"mention={self.settings.chat_trigger_mention} "
                f"reply={self.settings.chat_trigger_reply} "
                f"max_turns={self.settings.chat_max_turns} "
                f"debug={self.settings.chat_debug}"
            )
            print(
                "Intents: "
                f"message_content={self.intents.message_content} "
                f"messages={self.intents.messages}"
            )

    async def on_ready(self) -> None:
        print(f"Le bot est connecté en tant que {self.user}")
        if self.user and self._mention_regex is None:
            user_id = self.user.id
            self._mention_regex = re.compile(rf"<@!?{user_id}>\s*")

    def _chat_debug(self, message: discord.Message, event: str, **extra: object) -> None:
        if not self.settings.chat_debug:
            return
        base = {
            "event": event,
            "msg_id": message.id,
            "guild_id": getattr(message.guild, "id", None),
            "channel_id": getattr(message.channel, "id", None),
            "author_id": getattr(message.author, "id", None),
            "is_bot": getattr(message.author, "bot", None),
            "mentions_bot": self.user in (message.mentions or []) if self.user else None,
            "has_reference": bool(message.reference and message.reference.message_id),
            "content_len": len(message.content or ""),
        }
        base.update(extra)
        print(f"[chat-debug] {base}")

    def _history_with_budget(self, *, history: list[dict[str, str]], budget_chars: int) -> list[dict[str, str]]:
        if budget_chars <= 0 or not history:
            return []

        kept_reversed: list[dict[str, str]] = []
        remaining = budget_chars
        for item in reversed(history):
            content = str(item.get("content", ""))
            if not content:
                continue
            size = len(content)
            if size > remaining:
                continue
            kept_reversed.append(item)
            remaining -= size
            if remaining <= 0:
                break

        kept_reversed.reverse()
        return kept_reversed

    def _strip_bot_mention(self, content: str) -> str:
        if not content:
            return ""
        if self._mention_regex is None:
            return content.strip()
        return self._mention_regex.sub("", content, count=1).strip()

    async def _is_reply_to_me(self, message: discord.Message) -> bool:
        if not message.reference or not message.reference.message_id:
            return False
        if not self.user:
            return False

        referenced = message.reference.resolved
        if isinstance(referenced, discord.Message):
            return referenced.author.id == self.user.id

        try:
            fetched = await message.channel.fetch_message(message.reference.message_id)
            return fetched.author.id == self.user.id
        except Exception:
            return False

    async def on_message(self, message: discord.Message) -> None:
        if not self.settings.chat_enabled:
            self._chat_debug(message, "ignored_chat_disabled")
            return
        if not self.user:
            self._chat_debug(message, "ignored_no_self_user")
            return
        if message.author.bot:
            self._chat_debug(message, "ignored_author_bot")
            return
        if message.guild is None and not self.settings.chat_allow_dms:
            self._chat_debug(message, "ignored_dm_not_allowed")
            return

        is_reply = self.settings.chat_trigger_reply and await self._is_reply_to_me(message)
        is_mention = self.settings.chat_trigger_mention and (self.user in (message.mentions or []))
        if not is_reply and not is_mention:
            self._chat_debug(message, "ignored_no_trigger", is_reply=is_reply, is_mention=is_mention)
            return

        self._chat_debug(message, "triggered", is_reply=is_reply, is_mention=is_mention)

        user_text = message.content or ""
        if is_mention:
            user_text = self._strip_bot_mention(user_text)
        user_text = user_text.strip()

        if len(user_text) > self.settings.chat_max_message_chars:
            self._chat_debug(message, "message_too_long", user_len=len(user_text))
            await message.reply(
                f"Ton message est trop long ({len(user_text)} caractères). "
                f"Max: {self.settings.chat_max_message_chars}. Résume ou envoie en plusieurs messages.",
                mention_author=False,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return

        if not user_text:
            self._chat_debug(message, "empty_content_after_strip", is_reply=is_reply, is_mention=is_mention)
            if message.attachments:
                await message.reply(
                    "Je vois une pièce jointe (image/fichier), mais je ne peux pas encore l'analyser. "
                    "Ajoute du texte avec ta question.",
                    mention_author=False,
                    allowed_mentions=discord.AllowedMentions.none(),
                )
                return
            await message.reply(
                "Je ne vois pas le contenu de ton message (ou tu n'as envoyé que la mention). "
                "Active le **Message Content Intent** dans le Developer Portal et écris du texte après la mention.",
                mention_author=False,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return

        channel_id = message.channel.id
        key = ChatKey(channel_id=channel_id, user_id=message.author.id)
        raw_history = self.chat_history.get(key)

        self.chat_history.append_user(key, user_text)

        @asynccontextmanager
        async def _typing_indicator():
            typing = getattr(message.channel, "typing", None)
            if callable(typing):
                async with typing():
                    yield
            else:
                yield

        history_budget = self.settings.chat_max_context_chars - len(self.settings.chat_system_prompt) - len(user_text)
        history = self._history_with_budget(history=raw_history, budget_chars=history_budget)
        self._chat_debug(
            message,
            "history_budget",
            raw_history_len=len(raw_history),
            kept_history_len=len(history),
            budget_chars=history_budget,
        )

        try:
            async with _typing_indicator():
                response = await self.llm.chat(
                    system_prompt=self.settings.chat_system_prompt,
                    history=history,
                    user_text=user_text,
                    temperature=self.settings.chat_temperature,
                    max_tokens=self.settings.chat_max_tokens,
                )
        except LMStudioTimeout:
            self._chat_debug(message, "llm_timeout")
            await message.reply(
                "LM Studio ne répond pas (timeout). Vérifie que le serveur est démarré et que `LLM_BASE_URL` est correct.",
                mention_author=False,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return
        except LMStudioError as exc:
            self._chat_debug(message, "llm_error", error=str(exc))
            await message.reply(
                "La réponse n'a pas pu être générée. (Erreur LLM)",
                mention_author=False,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return
        except Exception as exc:
            self._chat_debug(message, "unexpected_error", error=str(exc))
            await message.reply(
                "La réponse n'a pas pu être générée.",
                mention_author=False,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return

        response = (response or "").strip()
        if not response:
            self._chat_debug(message, "empty_llm_response")
            return

        self.chat_history.append_assistant(key, response)
        self._chat_debug(message, "replying", response_len=len(response))

        # Basic split to avoid 2000 char limit
        chunks = [response[i : i + 1900] for i in range(0, len(response), 1900)]
        for i, chunk in enumerate(chunks):
            if i == 0:
                await message.reply(
                    chunk,
                    mention_author=False,
                    allowed_mentions=discord.AllowedMentions.none(),
                )
            else:
                await message.channel.send(
                    chunk,
                    allowed_mentions=discord.AllowedMentions.none(),
                )

    async def close(self) -> None:
        await self.llm.close()
        await super().close()


def run_bot(settings: Settings) -> None:
    client = AethosClient(settings)
    client.run(settings.discord_token)
