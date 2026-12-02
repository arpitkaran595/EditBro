# Workflow 07 — Multi-Format Reframe, Safe Margins & Delivery QC (`/reframe`, `/export`)

Convert any master video cleanly across **16:9 Landscape**, **9:16 Vertical (Reels/Shorts/TikTok)**, **4:5 Feed**, and **1:1 Square**—while guaranteeing zero clipped captions, buttons, or cut-off faces.

## Platform Safe-Zone Specifications (`1080x1920` Vertical Reference)

| Platform | Top Unsafe Zone | Bottom Unsafe Zone | Right Edge Unsafe (Icons) | Left Margin |
| :--- | :--- | :--- | :--- | :--- |
| **Instagram Reels** | Top `220px` | Bottom `420px` | Right `140px` | Left `60px` |
| **TikTok** | Top `180px` | Bottom `460px` | Right `160px` | Left `60px` |
| **YouTube Shorts** | Top `190px` | Bottom `440px` | Right `150px` | Left `60px` |
| **Universal 9:16 Safe Box** | `y >= 240px` | `y <= 1440px` | `x <= 920px` | `x >= 72px` |

*Rule: All captions, lower-thirds, and key HUD graphics MUST stay strictly inside the **Universal Safe Box** (`x: 72..920`, `y: 240..1440`) unless the user picks a platform-specific override.*

## Commands

1. **Smart Reframe (Crop or Blurred Background Pad):**
   ```bash
   python scripts/reframe_safe.py --input "<video>" --target 9:16 --mode smart-crop --out "<project>/deliverables/vertical.mp4"
   python scripts/reframe_safe.py --input "<video>" --target 9:16 --mode blur-pad --out "<project>/deliverables/vertical_blur.mp4"
   python scripts/reframe_safe.py --input "<video>" --target 1:1 --mode smart-crop --out "<project>/deliverables/square.mp4"
   ```
2. **Visual Safe-Zone QA Overlay (Inspect Before Shipping!):**
   ```bash
   python scripts/reframe_safe.py --input "<project>/deliverables/vertical.mp4" --guide-overlay "<project>/work/safe_check.png" --platform universal
   ```
   Open `safe_check.png` visually and confirm zero text or faces sit inside the red platform HUD zones.

## Delivery Encoding Standards
- **Codec:** H.264 (`libx264` High Profile or `h264_nvenc` / `h264_videotoolbox` if available), `yuv420p`, `+faststart`
- **FPS:** `30` or `60` constant frame rate (CFR)
- **Audio:** AAC-LC `192–320 kbps`, `48 kHz`, stereo, `-14.5 LUFS` (Reels/Shorts/TikTok) or `-16.0 LUFS` (YouTube), True Peak `<= -1.5 dBTP`
