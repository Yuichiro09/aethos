from __future__ import annotations

import discord

from .config import Settings


def effective_ephemeral(settings: Settings, interaction: discord.Interaction) -> bool:
    # Ephemeral messages are intended for guild interactions; disable in DMs/private channels.
    return bool(settings.discord_ephemeral and interaction.guild is not None)

