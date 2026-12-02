# Workflow 08 — Next-Level Sound Design & Mastering (`/sound`)

Agents can't "hear" by instinct—so EditBro treats audio like engineering: **every cut lands on a cue or beat, every graphic earns one purposeful SFX, music ducks cleanly behind voice, and every export is measured in LUFS & True Peak**.

## Step 1: Voice Cleanup & Enhancement (Free Local FFmpeg Chain)
When raw microphone/phone audio has rumble, room hum, or uneven volume:
- High-pass rumble filter (`highpass=f=85`)
- Gentle presence clarity + de-harshing (`equalizer` gentle dip at `350Hz` boxiness, gentle boost `+2dB` at `3.5kHz`)
- Broadcast voice dynamics (`acompressor` 3:1 gentle leveling + `loudnorm` pass)

## Step 2: Procedural Zero-Copyright SFX Pack (`CC0`)
Never ship silent animations or search sketchy sites for SFX. Generate crisp studio WAVs locally anytime:
```bash
python scripts/sfx_forge.py --out-dir "<project>/assets/sfx"
```
Produces **12 original `48kHz 16-bit PCM` WAV files**:
- `whoosh_soft.wav` / `whoosh_whip.wav` / `paper_slide.wav` (scene transitions, B-roll entrances, Vox slides)
- `sub_impact.wav` / `sub_drop_deep.wav` (chapter cards, dramatic hooks, Zack/Dhruv drops)
- `riser_tension.wav` (pre-drop build-ups, `1.2s`)
- `pop_bubble.wav` / `digital_blip.wav` (word captions, kinetic hits, code/UI typing pops)
- `ui_click.wav` / `ui_chime.wav` / `sparkle_chord.wav` (software cards, notifications, luxury badge reveals)
- `shutter_snap.wav` (polaroid/document flash reveals)

## Step 3: Beat-Grid Sync, 3-Track Ducking & Stems
- **Detect Beats Automatically:** Run pure-NumPy onset & BPM analysis before snapping montage cuts:
  ```bash
  python scripts/beat_sync.py "<project>/assets/music.mp3" --out "<project>/work/beats.json"
  ```
- **Transition Whoosh/Whip:** Center peak `2 frames` before visual cut (`~60ms` lead-in feels natural!).
- **Sub Impact:** Land exact `frame 0` of headline/reveal.
- **3-Track Sidechain Mastering + Stems:** Combine dialog/VO + `sidechaincompress`-ducked music + timestamped SFX JSON and export isolated stems:
  ```bash
  python scripts/audio_master.py \
    --video "<project>/renders/motion_base.mp4" \
    --vo "<project>/assets/audio/voiceover.wav" \
    --music "<project>/assets/music.mp3" \
    --sfx-cues "<project>/work/sfx_cues.json" \
    --stems-dir "<project>/deliverables/stems" \
    --out "<project>/deliverables/final.mp4"
  ```
- **No Machine-Gun SFX:** Max 1 SFX per beat event; leave breathing room so voice stays 100% intelligible.

## Step 4: Measure & Prove (Never Guess)
Verify final audio metrics with `ffmpeg -af ebur128=peak=true` (built into `analyze_reference.py` and `edit_pipeline.py`):
- **Social Reels/Shorts/TikTok Target:** `-14.5 LUFS (±1.0 LU)`, True Peak `<= -1.5 dBTP`
- **YouTube Long-Form Target:** `-16.0 LUFS (±1.0 LU)`, True Peak `<= -1.5 dBTP`
- Hand the user 3–5 exact timestamps (`0:02`, `0:08`, `0:15`) to spot-check with headphones!
