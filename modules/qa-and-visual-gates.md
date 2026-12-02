# Craft Module — Visual QA & Pre-Delivery Gates

Never hand a broken, clipped, out-of-sync, or blurry video to the user. Every EditBro render passes these 5 verification checks before final delivery.

## The 5 Mandatory QA Gates

1. **Frame-0 Sanity Check:**
   - First frame must NEVER be pure black, unstyled fallback text, or an awkward half-blink frame.
2. **Contact Sheet Inspection (Visual Eyes):**
   - Generate a `4x2` or `4x3` contact sheet (`work/qa_sheet.jpg`) across the timeline and read it directly to verify:
     - Captions stay 100% inside the platform Safe Box (`workflows/07-reframe-and-delivery.md`)
     - Text never covers the speaker's eyes or mouth
     - Contrast & readability hold on both bright and dark B-roll shots
     - No broken assets, clipped borders, or aspect-ratio stretching
3. **A/V Duration & Sync Check:**
   - Run `ffprobe` on output video and audio streams: `abs(video_duration - audio_duration) <= 0.15s`, constant FPS, `yuv420p`, `+faststart`.
4. **Measured Loudness Check (`ebur128`):**
   - Confirm integrated LUFS matches target (`-14.5` social / `-16.0` YouTube `±1.5 LU`) and True Peak `< -1.0 dBTP` (no clipping!).
5. **User Preview Gate:**
   - For multi-minute or heavy motion-graphic renders, show the lightweight preview or `qa_sheet.jpg` first so the user can approve pacing/copy before spending time on final high-bitrate mastering.
