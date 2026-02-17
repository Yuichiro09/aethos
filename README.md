# Aethos Discord Bot

Slash-command Discord bot with a local LLM backend (LM Studio).

## Prereqs

- Python 3.10+
- A Discord application + bot token
- LM Studio running an OpenAI-compatible server (default: `http://127.0.0.1:11434/v1`)

## Setup

Create a virtualenv and install dependencies:

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install -U pip
python -m pip install -r requirements.txt
```
To deactivate the virtualenv:

```bash
deactivate
```

Install the local package (so `python -m aethos_bot` works):

```bash
python -m pip install -e .
```

## Configuration

Create `.env` (see `.env.example`). Minimum required:

- `DISCORD_TOKEN`
- `LLM_MODEL`

Recommended (faster command registration during development):

- `DISCORD_GUILD_ID`
- `DISCORD_SYNC_MODE=guild`

Common optional settings:

- `LLM_BASE_URL` (default `http://127.0.0.1:11434/v1`)
- `DISCORD_EPHEMERAL` (default `true`)
- `TRANSLATE_DEFAULT_TO` (default `en`, used as default selection for message context menu)
- `TRANSLATE_DEFAULT_SOURCE` (default `auto`)
- `CHAT_ENABLED` (default `false`, enables mention/reply chat; requires Message Content Intent)
- `CHAT_ALLOW_DMS` (default `false`, allows chat in DMs)
- `CHAT_MAX_CONTEXT_CHARS` (default `8000`, limits how much chat history is sent to the LLM)
- `CHAT_MAX_MESSAGE_CHARS` (default `2000`, refuses overly long messages)

Dev-only (run once if you see duplicate commands, then set back to `false`):

- `DISCORD_PRUNE_GLOBAL_COMMANDS=true`
- `DISCORD_PRUNE_GUILD_COMMANDS=true`

## Run

```bash
python -m aethos_bot
```

## Run with Docker Compose

If LM Studio runs on your host, set (in `.env`):

- `LLM_BASE_URL=http://host.docker.internal:11434/v1`

Start:

```bash
docker compose up --build
```

## Commands

- `/ping`
- `/trad text:<...> to:<lang>` (source auto-detect)
- Message context menu: `Trad (message)` (asks target language; source uses `TRANSLATE_DEFAULT_SOURCE`)
- Mention/reply chat: mention the bot (`@Aethos ...`) or reply to the bot (requires enabling **Message Content Intent**)

### DMs / Group DMs

- For slash commands to show up in DMs, use `DISCORD_SYNC_MODE=global` (global propagation can take a while).
- Group DM support may require enabling user-install + DM/private channel contexts in the Discord Developer Portal (Installation settings).

## Troubleshooting

If `/trad` doesn't show up:

- Check `DISCORD_SYNC_MODE`:
  - `guild`: immediate, server-only (recommended for dev)
  - `global`: can take a while to propagate, but works in DMs
- If using `guild`, make sure you set `DISCORD_GUILD_ID`.
- Make sure the bot was invited with scopes: `bot` **and** `applications.commands`.
- Restart the bot after changes.
- Make sure you're testing inside the server (guild commands won't show in DMs).

If `/trad` errors:

- Ensure LM Studio server is running and `LLM_BASE_URL` is correct.
- Ensure `LLM_MODEL` matches the model name LM Studio expects.
