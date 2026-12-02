# Security, Privacy & Safe-Execution Policy

EditBro runs **local-first** on the user's machine by default.

## Core Privacy & Security Guarantees

1. **Zero Unsolicited Uploads / Zero Telemetry:** EditBro scripts never upload user videos, audio, transcripts, brand files, or personal assets to any external server unless the user explicitly chooses an optional cloud service and confirms the upload.
2. **Zero Secret Exposure:** EditBro never prints, logs, echoes, or commits `.env` files, API keys, OAuth tokens, or credentials.
3. **Non-Destructive Media Handling:** Original files inside `raw/` are treated as read-only inputs. All edits write to `work/`, `renders/`, and `deliverables/`.
4. **No Arbitrary Code Execution from Untrusted Media:** Subtitles, transcripts, and filenames retrieved from media metadata or external paths are sanitized before passing to FFmpeg/HTML/JSON templates.
5. **Approval Gates Before Heavy Renders or External Actions:** EditBro generates a lightweight edit plan and preview contact sheet before executing full high-resolution renders or external publishes.

## Reporting Security Issues

If you discover a vulnerability or unsafe behavior in EditBro scripts, please open an issue on GitHub (`https://github.com/arpitkaran595/EditBro/issues`) or message **Arpit Ak** directly on Instagram (`https://instagram.com/i_am__arpittt`).
