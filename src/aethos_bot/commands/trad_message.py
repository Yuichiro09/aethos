from __future__ import annotations

import discord
from discord import app_commands

from ..config import Settings
from ..discord_utils import effective_ephemeral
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


class _OtherLanguageModal(discord.ui.Modal, title="Choisir la langue cible"):
    def __init__(self, *, on_lang: callable) -> None:  # type: ignore[valid-type]
        super().__init__()
        self._on_lang = on_lang

        self.lang = discord.ui.TextInput(
            label="Code langue (ex: fr, en, es)",
            placeholder="ex: fr",
            required=True,
            max_length=16,
        )
        self.add_item(self.lang)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        await self._on_lang(interaction, str(self.lang.value).strip())


class _LanguageSelect(discord.ui.Select):
    def __init__(self, *, default: str, on_lang: callable) -> None:  # type: ignore[valid-type]
        self._on_lang = on_lang

        options: list[discord.SelectOption] = []
        for code, label in COMMON_LANGUAGES:
            options.append(
                discord.SelectOption(
                    label=label,
                    value=code,
                    default=(code == default),
                )
            )

        options.append(discord.SelectOption(label="Autre…", value="__other__"))

        super().__init__(
            placeholder="Langue cible",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        value = self.values[0]
        if value == "__other__":
            await interaction.response.send_modal(_OtherLanguageModal(on_lang=self._on_lang))
            return

        await self._on_lang(interaction, value)


class _LanguageView(discord.ui.View):
    def __init__(
        self,
        *,
        requester_id: int,
        default_to: str,
        on_lang: callable,  # type: ignore[valid-type]
        timeout: float = 60,
    ) -> None:
        super().__init__(timeout=timeout)
        self._requester_id = requester_id
        self.add_item(_LanguageSelect(default=default_to, on_lang=on_lang))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user and interaction.user.id == self._requester_id:
            return True

        await interaction.response.send_message(
            "Cette action n'est pas pour toi.",
            ephemeral=interaction.guild is not None,
        )
        return False


async def _translate_and_reply(
    *,
    interaction: discord.Interaction,
    settings: Settings,
    llm: LLMService,
    text: str,
    target_lang: str,
) -> None:
    ephemeral = effective_ephemeral(settings, interaction)
    await interaction.response.defer(thinking=True, ephemeral=ephemeral)

    try:
        translated = await llm.translate(
            text=text,
            target_lang=target_lang,
            source_lang=settings.translate_default_source,
        )
    except LMStudioTimeout:
        await interaction.followup.send(
            "LM Studio ne répond pas (timeout). Vérifie que le serveur est démarré et que `LLM_BASE_URL` est correct.",
            ephemeral=ephemeral,
        )
        return
    except LMStudioError as exc:
        await interaction.followup.send(
            f"Erreur LM Studio: {exc}",
            ephemeral=ephemeral,
        )
        return

    translated = translated.strip()
    if not translated:
        await interaction.followup.send("Le modèle n'a rien renvoyé.", ephemeral=ephemeral)
        return

    header = f"Traduction → `{target_lang}`"
    chunks = _split_message(translated)
    await interaction.followup.send(f"{header}\n\n{chunks[0]}", ephemeral=ephemeral)
    for chunk in chunks[1:]:
        await interaction.followup.send(chunk, ephemeral=ephemeral)


def register(tree: app_commands.CommandTree, settings: Settings, llm: LLMService) -> None:
    @tree.context_menu(name="Trad (message)")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @app_commands.allowed_installs(guilds=True, users=True)
    async def trad_message(interaction: discord.Interaction, message: discord.Message) -> None:
        ephemeral = effective_ephemeral(settings, interaction)
        content = (message.content or "").strip()
        if not content:
            await interaction.response.send_message(
                "Ce message n'a pas de texte à traduire (seulement embed/attachment).",
                ephemeral=ephemeral,
            )
            return

        async def on_lang(inner_interaction: discord.Interaction, target_lang: str) -> None:
            # Remove the view so we can't click twice.
            try:
                await inner_interaction.message.edit(view=None)
            except Exception:
                pass

            await _translate_and_reply(
                interaction=inner_interaction,
                settings=settings,
                llm=llm,
                text=content,
                target_lang=target_lang,
            )

        view = _LanguageView(
            requester_id=interaction.user.id if interaction.user else 0,
            default_to=settings.translate_default_to,
            on_lang=on_lang,
        )
        await interaction.response.send_message("Choisis la langue cible :", view=view, ephemeral=ephemeral)
