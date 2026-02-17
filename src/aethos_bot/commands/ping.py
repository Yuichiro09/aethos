from __future__ import annotations

import discord
from discord import app_commands

from ..config import Settings
from ..discord_utils import effective_ephemeral


def register(tree: app_commands.CommandTree, settings: Settings) -> None:
    @tree.command(name="ping", description="Répond Pong!")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @app_commands.allowed_installs(guilds=True, users=True)
    async def ping(interaction: discord.Interaction) -> None:
        await interaction.response.send_message("Pong!", ephemeral=effective_ephemeral(settings, interaction))
