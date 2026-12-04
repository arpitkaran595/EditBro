# Craft Module — Audio Engineering & Foley Design

Half of "premium editing" is invisible sound design. EditBro mixes deterministically using real math and FFmpeg EBU R128 measurements—never guessing.

## 1. Free Voiceover Stack (`scripts/tts_free.py`)
- **Offline Primary:** **Piper TTS** or **Kokoro** (100% offline ONNX/local synthesis, supports English & Hindi when models are present).
- **Zero-Config Free Neural Fallback:** **Edge-TTS** (`hi-IN-MadhurNeural`, `hi-IN-SwaraNeural`, `en-IN-PrabhatNeural`, `en-US-AndrewNeural`, `en-US-AriaNeural`) — free, multilingual, crisp pronunciation for Hinglish & Hindi, and writes exact SRT/VTT word/sentence timings automatically!

## 2. Curated Real CC0 Kit & Stereo Studio Sound Design (`scripts/sfx_forge.py`, `assets/sfx_cc0/`)
Combines **30 real-world `CC0 1.0` Freesound & Kenney takes** (`assets/sfx_cc0/`, decoded cleanly via FFmpeg to `48 kHz` stereo WAVs) with studio DSP stereo crystal chimes, silk air whooshes, tuned pentatonic pops, and `pick_variation(sfx_dir, family, index)` so adjacent hits **never repeat identically**:
- `whoosh_satin_1..4.wav` / `swipe_clean.wav` / `whoosh_quick.wav` / `whoosh_organic.wav` (zero-grit air movement on velocity transitions & whip cuts)
- `chime_crystal_1..4.wav` / `chime_bell.wav` / `sparkle_shimmer_1..2.wav` (warm glass/bell chords — never dry oscillator beeps)
- `pop_in.wav` / `pop_plop.wav` / `pop_mouth.wav` / `pop_warm_1..5.wav` (organic cork/bubble pops climbing in pitch across multi-card reveals)
- `tick_crisp.wav` / `select_1..2.wav` / `ui_tap_1..4.wav` / `click_classic.wav` (subtle MacBook glass trackpad ticks)
- `impact_soft.wav` / `impact_cine.wav` / `sub_drop_deep.wav` / `riser_short.wav` / `riser_chromatic.wav` (deep cinema impacts & pre-drop risers)

## 3. Mixing, Restraint, Phone Clarity & Vocal-Pocket Ducking
- **SFX Level & Restraint:** Let energetic music carry ~85% of hard cuts. Keep SFX soft (`gain 0.08–0.18` typical, `0.22–0.28` hero impacts), mono-centered on UI taps and wide only on whooshes/risers, gently sidechained under VO so dialogue consonants never clash.
- **Music Ducking:** Sidechain-duck music sharply under speech (`threshold=0.024:ratio=5.5:attack=15:release=165`) + gentle `2.5 kHz` (`-2.8 dB`) pocket carving during speech so Hinglish/English vocals sit crisp in front while beats stay punchy in pauses.
- **Master Targets (Measured via FFmpeg `ebur128`):**
  - **Instagram Reels / TikTok / YouTube Shorts:** `-14.0` to `-14.5 LUFS` integrated, True Peak `<= -1.5 dBTP`, LRA `4–8 LU`.
  - **YouTube Long-Form / Documentary:** `-16.0 LUFS` integrated, True Peak `<= -1.5 dBTP`, LRA `5–9 LU`.
