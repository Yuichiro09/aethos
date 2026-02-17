from __future__ import annotations

import discord
from discord import app_commands

from ..config import Settings
from ..llm.lmstudio import LMStudioError, LMStudioTimeout
from ..llm.service import LLMService
from ..llm.languages import COMMON_LANGUAGES


_MAX_DISCORD_MESSAGE = 2000
_SAFE_CHUNK = 1900


def _split_message(text: str) -> list[str]:
    if len(text) <= _MAX_DISCORD_MESSAGE:
        return [text]

    chunks: list[str] = []
    remaining = text
    while remaining:
        chunk = remaining[:_SAFE_CHUNK]
        remaining = remaining[_SAFE_CHUNK:]
        chunks.append(chunk)

    if chunks:
        chunks[-1] = f"{chunks[-1]}\n…(tronqué)"
    return chunks


def register(tree: app_commands.CommandTree, settings: Settings, llm: LLMService) -> None:
    @tree.command(name="trad", description="Traduire un texte")
    @app_commands.describe(
        text="Texte à traduire",
        to="Langue cible (ex: en, fr, es)",
    )
    async def trad(interaction: discord.Interaction, text: str, to: str) -> None:
        await interaction.response.defer(thinking=True, ephemeral=settings.discord_ephemeral)

        try:
            translated = await llm.translate(text=text, target_lang=to)
        except LMStudioTimeout:
            await interaction.followup.send(
                "LM Studio ne répond pas (timeout). Vérifie que le serveur est démarré et que `LLM_BASE_URL` est correct.",
                ephemeral=settings.discord_ephemeral,
            )
            return
        except LMStudioError as exc:
            await interaction.followup.send(
                f"Erreur LM Studio: {exc}",
                ephemeral=settings.discord_ephemeral,
            )
            return

        translated = translated.strip()
        if not translated:
            await interaction.followup.send(
                "Le modèle n'a rien renvoyé.",
                ephemeral=settings.discord_ephemeral,
            )
            return

        for chunk in _split_message(translated):
            await interaction.followup.send(chunk, ephemeral=settings.discord_ephemeral)

    @trad.autocomplete("to")
    async def to_autocomplete(
        interaction: discord.Interaction, current: str
    ) -> list[app_commands.Choice[str]]:
        current_norm = (current or "").strip().lower()
        results: list[app_commands.Choice[str]] = []
        for code, label in COMMON_LANGUAGES:
            if not current_norm or current_norm in code or current_norm in label.lower():
                results.append(app_commands.Choice(name=label, value=code))
            if len(results) >= 25:
                break
        return results
