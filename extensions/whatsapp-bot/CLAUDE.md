# CLAUDE.md — Antigravity WhatsApp Bot Developer Guide

This repository contains a personal, local-first **WhatsApp Companion Bot** built with Node.js (ESM) and `@whiskeysockets/baileys` that connects WhatsApp to the **Antigravity CLI (`agy`)**, **EditBro** video tools (`ffmpeg`, `whisper`, `yt-dlp`), and **Google Drive (`gdrive`)**.

## Quick Start for Contributors

```bash
npm install
cp .env.example .env   # Or run: npm run setup
node login.js          # Scan QR code once (or: node login.js --pair)
node bot.js            # Start bot
```

## Architecture

- `bot.js` — Main WhatsApp socket, command router, solo-group / self-chat filter, live animated typing bubble (`createTypingBubble`), task queue, pinned chat mismatch guard, local HTTP bridge (`127.0.0.1:3847`), and message upsert handler.
- `login.js` — One-time QR / pairing-code authentication (`auth_info/`).
- `send.js` — Local HTTP bridge CLI so external scripts or AI chats can push files/messages to WhatsApp and optionally `--wait-reply` for approvals.
- `setup.js` — Interactive beginner setup wizard (`npm run setup`).
- `start-bot.bat` — Windows auto-start & auto-restart wrapper.
- `features/` — Modular feature handlers:
  - `agy-worker.js` — Persistent pre-warmed `agy` `stream-json` worker + one-off runner.
  - `media.js` — Incoming phone media download (`inbox/`) + local Whisper voice note transcription.
  - `video-tools.js` — FFmpeg compress, 15s preview, MP3 extract, 6-frame contact sheet (`frames`), burn-in Reels captions (`burnsubs`), and clip trim (`trim`).
  - `pro-tools.js` — Whisper `.srt` subtitles, 9:16 Reel converter, Idea Vault (`ideas.md`), app/URL launcher, PC file search, low-disk check & temp cleaner.
  - `pc-tools.js` — Live desktop screenshot, system status (CPU/RAM/Disk), 2-step confirmed power controls.
  - `watcher.js` — Auto folder watcher with render-stability detection.
  - `personal-vault.js` — Private `Personal-Workspace` + Google Drive cloud backup (`gdrive` CLI) + backup-before-delete safety.
  - `contacts.js` — Saved contact nicknames & scheduled outbound WhatsApp messages.
  - `reminders.js` — Persistent reminders & daily video summary.
  - `projects.js` — Saved project folder shortcuts (`projects` / `in <project>`).
  - `extras.js` — Phone ↔ PC clipboard sync, `yt-dlp` video/audio downloader, local Drive copy.
  - `settings.js` — Live persisted settings (`bot_settings.json`: animation style, workMode `office`|`personal`, videoFolder, taskModel, pinnedChat).
  - `system-guard.js` — Single-instance `.bot.pid` lock, rolling log buffer, and `doctor` health check.

## Rules for Claude / Contributors

0. **Preserve Copyright & Creator Attribution:** This project is created by **Arpit Ak** (https://arpitkaran595.github.io/arpit-portfolio/ · Instagram: `@i_am__arpittt`). Never remove or replace the `LICENSE`, copyright headers, `package.json` author, or the bot's built-in creator credit (`Arpit Ak`).
1. **NEVER commit secrets or personal data:** `.env`, `auth_info/`, `chat_history.json`, `desktop_chats_cache.json`, `bot_settings.json`, `contacts.json`, `scheduled_messages.json`, `ideas.md`, `inbox/`, `temp/`, and `.bot.pid` are gitignored—never force-add them or hardcode phone numbers, emails, Drive IDs, or personal PC paths in code.
2. **Keep features modular:** Put new feature logic in `features/<feature>.js` and wire clean commands in `bot.js`.
3. **Preserve anti-loop safety:** Bot replies use invisible `BOT_PREFIX` (`\u200B`) + `sentMessageIds` tracking so self-chat / solo-group messages never loop.
4. **Always verify syntax before committing:**
   ```bash
   node --check bot.js
   ```
   and check any modified files in `features/`.
5. **Keep `bot.js` compatible with Node ESM (`"type": "module"`)** and Windows PowerShell/CMD environments (`windowsHide: true`, no shell injection).
