# MAYA — J.A.R.V.I.S. personal assistant

A local-first, voice-oriented personal assistant with a futuristic dashboard, browser speech recognition, English/Hindi/Hinglish-friendly chat, live CPU/RAM/disk monitoring, reminders, web search links, a private workspace, optional OpenAI responses, and an optional Home Assistant light integration.

## Run locally

Python 3.10+ is recommended. From the repository directory:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # optional; add integrations only if you configure them
python app.py
```

Open http://127.0.0.1:5000 in Chrome or Edge. Allow microphone access for browser speech recognition. Recognition uses the browser's speech service and needs network access in most browsers; typing works without it. The wake-word toggle keeps the browser recognizer active and reacts to “Hey Jarvis.” Treat wake-word recognition as best-effort browser functionality, not a dedicated always-on/offline wake-word engine.

## What works

- Local Flask dashboard and API, live CPU/RAM/disk and available temperature/battery readings.
- Browser mic, multilingual recognition configured for Hindi/English-India, speech synthesis, wake-word filtering, and typed chat.
- Safe local intents: status/time/date, Google web-search links, opening a short fixed list of websites and apps, and workspace file listing/search.
- Reminder create/list/delete, stored in the assistant workspace; recent conversation history stays in the browser's local storage.
- Optional OpenAI-compatible chat-completions API (the key stays server-side).
- Optional Home Assistant light on/off service, constrained to one configured entity.
- Private workspace in `~/JarvisWorkspace` by default.

## Optional integrations

Copy `.env.example` to `.env`. Set `OPENAI_API_KEY` to enable online model answers. This sends the user prompt and a small recent chat context to the configured provider. Without a key, built-in local intents still work and the assistant explains its limits. Set `HOME_ASSISTANT_URL`, `HOME_ASSISTANT_TOKEN`, and `HA_LIGHT_ENTITY` to enable the limited light intent. Use a Home Assistant long-lived token with only the permissions you need. Never commit `.env` or share tokens.

## Security and scope

The server binds to loopback only, rejects non-local Host headers and cross-origin writes, caps request bodies, and never executes user-supplied shell commands. App launches are a fixed allowlist; file operations are confined to the configured workspace. This starter intentionally does **not** provide unrestricted mouse/keyboard control, arbitrary terminal commands, email inbox access/sending, file deletion, screen capture, image/PDF analysis, GPU telemetry, or guaranteed offline speech/model operation. Those need explicit operating-system permissions, platform-specific implementations, and additional consent/security review; do not expose this service to the public internet. Smart-home integration is off until explicitly configured.

## Limitations

Browser speech recognition availability and language quality vary by browser/OS. The first release handles simple local intents and delegates open-ended conversation to an optional online model. Web search opens a search-results page rather than scraping sites. Temperature/GPU sensors are platform-dependent. This is a working starter application, not a fully autonomous system-wide PC agent.

## Tests

```bash
pytest -q
```
