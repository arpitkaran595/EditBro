# Workflow 09 — Thumbnails & Cover Frame Studio (`/thumbnail`)

Great editing dies if nobody clicks. Build scroll-stopping YouTube Thumbnails (`1280x720`) and Reel/Short Covers (`1080x1920`) that match the video's `brand/design.json`.

## High-CTR Thumbnail Principles
1. **3-Element Rule:** One clear focal subject (face/product/object) + maximum `2–4` huge readable words + one visual curiosity gap (arrow, highlight, contrast split, or number). Never cram a paragraph!
2. **Mobile Squint Test:** Shrink thumbnail to `200px` wide—if the subject emotion and headline aren't instantly readable in 0.5 seconds, increase contrast and scale.
3. **Color & Contrast Separation:** Separate subject from background using rim glow, soft dark vignette, or complementary background color (`#FAF3E8` cream vs `#1A1A1A` charcoal + `#FACC15` yellow / `#EF4444` red / `#C4943A` gold).
4. **Square-Grid Safe Reel Covers (`1080x1920`):** Keep the cover title centered inside the middle `1080x1080` square (`y: 420..1500`) so it looks clean on BOTH the Reels tab (`9:16`) AND Instagram profile grid (`1:1` / `4:5`)!

## Generate Locally
```bash
python scripts/thumbnail_gen.py \
  --video "<project>/deliverables/final.mp4" \
  --title "HOW IT WORKS" \
  --subtitle "No Paid AI Needed" \
  --style "<style_id>" \
  --format youtube \
  --out "<project>/deliverables/thumbnail_v1.png"
```
Always generate **2 distinct variants** (e.g., high-contrast dark vs warm editorial) and inspect both visually before handing over to the user.
