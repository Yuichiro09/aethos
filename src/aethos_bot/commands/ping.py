from __future__ import annotations

import discord
from discord import app_commands

from ..config import Settings


def register(tree: app_commands.CommandTree, settings: Settings) -> None:
    @tree.command(name="ping", description="Répond Pong!")
    async def ping(interaction: discord.Interaction) -> None:
        await interaction.response.send_message("Pong!", ephemeral=settings.discord_ephemeral)
