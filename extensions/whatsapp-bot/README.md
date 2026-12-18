# EditBro WhatsApp Companion Bot 🤖🎬

> **Created by [Arpit Ak](https://arpitkaran595.github.io/arpit-portfolio/)** (Instagram: [@i_am__arpittt](https://instagram.com/i_am__arpittt)) · **Copyright © 2026 Arpit Ak** · **MIT License** *(attribution required on all copies/forks)*

Control **EditBro** and **Antigravity** directly from your phone on WhatsApp! Send voice notes, raw videos, reference Reels, or plain-language messages (English / Hindi / Hinglish) from anywhere, get rendered videos & 6-frame previews sent straight to WhatsApp, approve mood boards remotely, and back up personal work to Google Drive.

> **100% Local & Private:** Everything runs on your own PC via WhatsApp Linked Devices (`@whiskeysockets/baileys`). No third-party cloud server ever sees your messages or files.

---

## How It Works (Simple Flow)

```text
Your Phone (WhatsApp)
   ↓  (Solo Group "Antigravity Boii" or "Message Yourself")
Your PC (bot.js)  ←── Local Bridge (http://127.0.0.1:3847) ←── Any Antigravity / EditBro Chat
   ↓
Antigravity CLI (agy) + EditBro Video Skills + FFmpeg + Whisper + yt-dlp + Google Drive
   ↓
Replies, Videos, 6-Frame Grids, Captioned Reels & Mood Boards sent back to your WhatsApp!
```

---

## Quick 3-Step Beginner Setup

### Step 1: Copy & Install
Copy `extensions/whatsapp-bot/` to a folder on your PC (for example `My-WhatsApp-Bot`), then open a terminal inside it:

```bash
npm install
```

### Step 2: Run the One-Click Setup Wizard
```bash
npm run setup
```
The wizard checks your tools (`agy`, `ffmpeg`, `whisper`, `yt-dlp`), asks for your WhatsApp number, dedicated group name, and video output folder, creates `.env`, optionally sets up Windows auto-start (`start-bot.bat`), and launches the one-time QR code login!

> **Pro Tip — Keep Your Personal "Message Yourself" Chat Private!**
> Create a **solo WhatsApp group** (add 1 friend, name it `Antigravity Boii`, then remove that friend so only you remain). Set `BOT_GROUP_NAME=Antigravity Boii` during setup. Now your bot has its own dedicated pinned chat and never touches your personal notes/passwords!

### Step 3: Start the Bot
```bash
npm start
```
*(On Windows, you can also double-click `start-bot.bat` — it auto-restarts if disconnected and runs minimized on Windows startup.)*

---

## Complete Feature & Command Guide

### 💬 Natural Chat, Voice Notes & Phone Media
- **Just text naturally** in English, Hindi, or Hinglish — no strict commands required!
- **🎤 Voice Notes:** Send a WhatsApp voice message → automatically transcribed locally with Whisper and executed.
- **📸 Send Media from Phone:** Send any raw photo, video, or PDF → saved to `inbox/`. Add a caption (e.g. *"Edit this raw clip in the style of this Reel"*) and Antigravity starts working immediately!
- **`new chat`** — Clear WhatsApp chat memory for a fresh start.

### 🧠 Smart AI Routing + Live Waiting Animations
- **Fast Chat:** Pre-warmed `gemini-4-hydrogen-low` for snappy casual replies.
- **Auto Task Upgrade:** Real editing/coding/file tasks automatically upgrade to `gemini-4-neon-medium` (with automatic fallback to `gemini-4-hydrogen-high` → `gemini-4-hydrogen-medium`).
- **Live Waiting Animations:** Choose from `pacman` (👾 `ᗧ · · · 🍒`), `wave`, `rocket`, `cinema`, or `minimal` via `set animation <style>`!

### 🎬 Video & EditBro Creator Tools (FFmpeg + Whisper)
- **`videos`** — List videos in your Output Folder (newest first).
- **`latest`** / **`video 1`** / **`video <name>`** — Send video straight to WhatsApp (inline if ≤ 16 MB, document if larger).
- **`frames latest`** — Extract a **6-frame visual contact sheet grid** (`3×2` PNG) to inspect quality before downloading a large video!
- **`burnsubs latest`** — Generate Whisper captions and **burn styled Reels subtitles** directly onto the video!
- **`trim latest 0:05 0:25`** — Trim any clip by start & end timestamp.
- **`reel latest`** — Convert a 16:9 video into a 9:16 vertical Reel/Short (1080×1920, max 60s).
- **`compress latest`** / **`preview latest`** / **`audio latest`** / **`subs latest`** — Fast compress, 15s preview clip, MP3 extract, or `.srt` export.

### 👀 Auto Folder Watcher & Cross-Chat Approvals
- **`watch status`** / **`watch on`** / **`watch off`** / **`watch add <folder>`** — Automatically sends newly rendered videos to WhatsApp as soon as rendering finishes!
- **Cross-Chat Push & Approval (`send.js`):** Any Antigravity / EditBro chat on your PC can push mood boards or finished renders to your WhatsApp and wait for your approval:
  ```bash
  node send.js --text "Mood board ready! Reply Approved or changes." --file "/path/to/moodboard.png" --wait-reply
  ```

### 🏢 Office Mode vs 🔐 Personal Vault + Google Drive Cloud Backup
- **`mode office`** — Full access to all PC folders, saved project shortcuts (`projects` / `in <project> <task>`), and Antigravity chats (`chats` / `chat 1 <message>`).
- **`mode personal`** — Strictly sandboxed to your organized `Personal-Workspace/` (`Videos/`, `References/`, `Notes/`, `Projects/`, `Downloads/`).
- **`personal`** — List all items in your Personal Workspace.
- **`personal backup`** — Upload personal files directly to Google Drive cloud (`gdrive` CLI — no Drive desktop app required!).
- **`personal delete 1`** / **`personal clean`** — **Uploads to Google Drive FIRST**, verifies backup, asks for `confirm delete`, and safely clears local PC copies!

### 🖥️ PC Monitor, Controls & Power Extras
- **`screenshot`** (or **`ss`**) — Live PC desktop screenshot.
- **`pc status`** — CPU, RAM, disk space, uptime, and top apps.
- **`lock pc`** / **`sleep pc`** / **`shutdown pc`** — 2-step confirmed remote power controls.
- **`dl <URL>`** / **`dl audio <URL>`** — Download YouTube / Instagram Reel via `yt-dlp`.
- **`clip <text>`** / **`get clip`** — Phone ↔ PC clipboard sync.
- **`idea <thought>`** / **`ideas [search]`** — Personal Markdown Idea Vault (`ideas.md`).
- **`find <name>`** → **`sendfile <num>`** — Instant PC file search.
- **`remind in 15m <msg>`** / **`remind at 21:00 <msg>`** / **`daily summary on 21:00`** — Persistent reminders & daily video summary.
- **`contact add <name> <number>`** / **`msg <name> <text>`** / **`schedulemsg <YYYY-MM-DD HH:MM> <name> <text>`** — Send or schedule WhatsApp messages (like midnight birthday wishes!).

### 🎛️ Queue, Live Settings & Self-Diagnostics
- **`queue`** / **`cancel`** / **`cancel all`** — Smart task queue so you can send multiple tasks back-to-back.
- **`settings`** / **`set animation <style>`** / **`set folder <path>`** / **`set model <fast|medium|high|neon>`**
- **`usage`** — Check your current Antigravity account & remaining quota.
- **`doctor`** / **`logs`** / **`restart`** — Instant health check, recent logs, and remote restart.
