from __future__ import annotations

import discord
from discord import app_commands

from .config import Settings
from .llm.lmstudio import LMStudioClient
from .llm.service import LLMService


class AethosClient(discord.Client):
    def __init__(self, settings: Settings) -> None:
        intents = discord.Intents.default()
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
        guild_id = self.settings.discord_guild_id
        if guild_id:
            print(f"Using DISCORD_GUILD_ID={guild_id} for guild sync")
            guild = discord.Object(id=guild_id)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            print(f"Slash commands sync: {len(synced)} (guild {guild_id})")
        else:
            synced = await self.tree.sync()
            print(f"Slash commands sync: {len(synced)} (global)")

        print(f"LLM base URL: {self.settings.llm_base_url} | model: {self.settings.llm_model}")

    async def on_ready(self) -> None:
        print(f"Le bot est connecté en tant que {self.user}")

    async def close(self) -> None:
        await self.llm.close()
        await super().close()


def run_bot(settings: Settings) -> None:
    client = AethosClient(settings)
    client.run(settings.discord_token)
