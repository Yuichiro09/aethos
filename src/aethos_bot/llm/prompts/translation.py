from __future__ import annotations


def build_translate_messages(*, text: str, target_lang: str, source_lang: str | None = None) -> list[dict[str, str]]:
    source = (source_lang or "auto").strip()
    target = target_lang.strip()

    system = (
        "You are a translation engine.\n"
        "- Translate the user's text into the target language.\n"
        "- Keep meaning, tone, and formatting.\n"
        "- Return ONLY the translated text (no quotes, no explanation).\n"
        "- You must detect the source language, and use it in the response.\n"
        "- If the source language equals the target language, return the original text without translation."
        "- If the source language cannot be detected, return the original text without translation."
        "- Always keep all the word of the sentences."
    )

    user = f"Target language: {target}\n\n{text}"

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]

