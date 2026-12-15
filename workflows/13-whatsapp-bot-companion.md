# Workflow 13 — EditBro WhatsApp Companion Bot (`/whatsapp`)

Use this workflow whenever a user asks to:
- Create or set up a **WhatsApp bot** to control EditBro / Antigravity from their phone
- Send rendered videos, mood boards, or 6-frame previews to WhatsApp and get approvals remotely
- Edit raw videos or Reels sent from their phone via WhatsApp

The complete, portable, zero-personal-data bot template lives in:
`extensions/whatsapp-bot/`

---

## 1. Explain Clearly to Beginners First

Before touching files, briefly explain in the user's language (English / Hindi / Hinglish):
- **What it does:** Turns your own PC into a private WhatsApp Linked Device so you can text or send voice notes/raw videos from your phone, run EditBro edits or Antigravity tasks on your PC, inspect 6-frame previews (`frames latest`), burn Reels captions (`burnsubs latest`), auto-receive finished renders, and back up personal work to Google Drive.
- **Privacy:** 100% local on the user's PC. Recommend creating a **solo WhatsApp group** (e.g. `Antigravity Boii` — create a group with 1 person and remove them) so the bot never touches their personal "Message Yourself" chat.

---

## 2. Automated Setup Procedure (Do Everything for the User)

1. **Choose target folder:** Copy `extensions/whatsapp-bot/` into a clean local folder (e.g. `My-WhatsApp-Bot` in the user's workspace). Never commit `.env` or `auth_info/`.
2. **Install dependencies:**
   ```bash
   npm install
   ```
   *(On Windows PowerShell with restricted execution policy, use `npm.cmd install`.)*
3. **Collect user settings (ask only what wasn't already provided):**
   - WhatsApp phone number with country code (digits only, e.g. `919876543210`)
   - Dedicated solo group name (e.g. `Antigravity Boii`, or empty for "Message Yourself")
   - Default video output folder path
   - Optional: Google Drive cloud folder IDs if they have the `gdrive` CLI connected
4. **Create `.env`** from `.env.example` with their values (or run `npm run setup` for the interactive wizard).
5. **One-time WhatsApp login:** Run `node login.js` (shows QR code in terminal, or `node login.js --pair` for an 8-digit phone pairing code).
6. **Start the bot:** Run `node bot.js` (and on Windows, optionally add a Startup shortcut pointing to `start-bot.bat` minimized).
7. **Verify:** Run `node send.js --health` and confirm `{"ok":true,"connected":true}`.

---

## 3. Pushing Mood Boards / Renders from ANY EditBro Chat to WhatsApp

When the user says *"send the mood board / final video to my WhatsApp and wait for my approval"*, call the bot's local bridge helper:

```bash
# Send a finished render (no wait)
node "<bot-folder>/send.js" --text "Render complete! Here is your video:" --file "<abs-path-to-video.mp4>"

# Send a mood board / 6-frame preview and wait for WhatsApp reply
node "<bot-folder>/send.js" --text "Mood board ready! Reply 'Approved' to render or tell me changes." --file "<abs-path-to-moodboard.png>" --wait-reply
```

`--wait-reply` prints the user's exact WhatsApp reply to stdout so the EditBro session can continue seamlessly.
