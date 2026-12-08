# Workflow 08 — Next-Level Sound Design & Mastering (`/sound`)

Agents can't "hear" by instinct—so EditBro treats audio like engineering: **every cut lands on a cue or beat, every graphic earns one purposeful SFX, music ducks cleanly behind voice, and every export is measured in LUFS & True Peak**.

## Step 1: Voice Cleanup & Enhancement (Free Local FFmpeg Chain)
When raw microphone/phone audio has rumble, room hum, or uneven volume:
- High-pass rumble filter (`highpass=f=85`)
- Gentle presence clarity + de-harshing (`equalizer` gentle dip at `350Hz` boxiness, gentle boost `+2dB` at `3.5kHz`)
- Broadcast voice dynamics (`acompressor` 3:1 gentle leveling + `loudnorm` pass)

## Step 2: Real CC0 SFX Library + Studio DSP Variations (`CC0 1.0`)
Never ship silent animations, papery noise bursts, or identical repeating clicks. Generate a hybrid **Real CC0 + Stereo Studio DSP** pack locally:
```bash
python scripts/sfx_forge.py --out-dir "<project>/assets/sfx"
```
Decodes **30 curated real-world `CC0 1.0` Freesound & Kenney takes** (`assets/sfx_cc0/`, `LICENSES.md`) cleanly to `48 kHz` stereo WAV alongside stereo DSP crystal chimes, silk air whooshes, and tuned pentatonic pops:
- **Whooshes & Air Swipes (`pick_variation(..., "whoosh", idx)`):** `swipe_clean.wav`, `whoosh_quick.wav`, `whoosh_air.wav`, `whoosh_organic.wav`, `whoosh_chop.wav`, `whoosh_sweep.wav`, `whoosh_satin_1..4.wav`, `whoosh_reverse_1..2.wav` (use on velocity moves/swipes — ~85% of hard cuts need zero SFX)
- **Chimes & Sparkles (`"chime"`, `"sparkle"`):** `chime_bell.wav`, `chime_triangle.wav`, `chime_crystal_1..4.wav`, `sparkle_shimmer_1..2.wav`
- **Real & Tuned Musical Pops (`"pop"`):** `pop_in.wav`, `pop_plop.wav`, `pop_mouth.wav`, `pop_drop1..3.wav`, `pop_warm_1..5.wav` (climb across progressive card/row reveals)
- **Tactile Micro-Clicks & Taps (`"tap"`):** `tick_crisp.wav`, `select_1..2.wav`, `tick_ui.wav`, `click_classic.wav`, `ui_tap_1..4.wav`
- **Impacts & Risers (`"impact"`, `"riser"`):** `impact_soft.wav`, `impact_cine.wav`, `sub_impact_1..2.wav`, `sub_drop_deep.wav`, `riser_short.wav`, `riser_chromatic.wav` (end risers `30–250 ms` before hero hit)
- **Companion Skill Bridge:** When `earshot` (`Leonxlnx/earshot`, MIT — installed isolated in `~/.editbro/venv` via `doctor.py --install-companions`) or `sound-effects` (`Barty-Bart/motion-graphics`) are available, use `earshot make "WORDS" -o ...` / `earshot sfx` for custom zero-model Foley/SFX or `earshot critique` audio checks, while `sfx_forge.py` + `audio_master.py` run zero-setup on any OS.

## Step 3: Beat-Grid Sync, CC0 Music Bed, Restrained SFX Level & Vocal-Pocket Ducking
- **Instant Zero-Copyright Backing Track (When User Has No Music File):** Generate a 48 kHz stereo CC0 groove cleanly offline (`tech_house_groove`, `saas_synth_uplift`, `doc_pulse_warm`, `lofi_creator_chill`):
  ```bash
  python scripts/music_bed.py --mood tech_house_groove --duration 45 --out "<project>/assets/music.wav"
  ```
- **Mix Hierarchy (`VO > Music > SFX`):** Keep SFX restrained (`gain 0.08–0.18` typical, `0.20–0.28` hero drops) and gently ducked under dialogue. Carve `2.5 kHz` (`-2.8 dB`) on the music bus during speech with fast sidechain recovery (`attack=15ms`, `release=165ms`) so dialogue cuts through clearly while beats pump back up energetically in pauses.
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
