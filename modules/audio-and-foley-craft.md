# Craft Module — Audio Engineering & Foley Design

Half of "premium editing" is invisible sound design. EditBro mixes deterministically using real math and FFmpeg EBU R128 measurements—never guessing.

## 1. Free Voiceover Stack (`scripts/tts_free.py`)
- **Offline Primary:** **Piper TTS** or **Kokoro** (100% offline ONNX/local synthesis, supports English & Hindi when models are present).
- **Zero-Config Free Neural Fallback:** **Edge-TTS** (`hi-IN-MadhurNeural`, `hi-IN-SwaraNeural`, `en-IN-PrabhatNeural`, `en-US-AndrewNeural`, `en-US-AriaNeural`) — free, multilingual, crisp pronunciation for Hinglish & Hindi, and writes exact SRT/VTT word/sentence timings automatically!

## 2. Procedural CC0 Sound Design (`scripts/sfx_forge.py`)
Generates pure-Python zero-copyright `48kHz 16-bit PCM` WAV effects:
- `whoosh_soft.wav` (filtered pink/white noise sweep — smooth B-roll slides)
- `whoosh_whip.wav` (fast high-velocity pan transition — speed ramps & whip cuts)
- `sub_impact.wav` (60Hz -> 32Hz exponential pitch-drop thump — chapter/hook hits)
- `riser_tension.wav` (1.2s upward swept harmonic + noise swell — pre-reveal anticipation)
- `pop_bubble.wav` (snappy 420Hz -> 780Hz sine transient — word pops & badge reveals)
- `ui_click.wav` & `ui_chime.wav` (crisp tactile micro-click & warm dual-harmonic chime)
- `shutter_snap.wav` (crisp 35ms transient click — polaroids, newspaper cutouts)

## 3. Mixing, Phone-Speaker Clarity & Loudness Ceiling Rules
- **Voice Chain:** High-pass `85Hz` -> light compression (`threshold=-18dB:ratio=3:1`) -> clean clarity.
- **Phone-Speaker Translation (`1–8 kHz` Rule):** Small mobile speakers roll off below `~200 Hz`, so sub-only whooshes vanish on reels. Layer crisp mid-high air/transient textures (`2–8 kHz`) onto whooshes and typing clicks, keeping SFX summed peak under `-10 dBFS` before dialogue mix.
- **Music Ducking:** Target `-18 dB` to `-22 dB` relative under dialogue; avoid competing mid-frequency instruments (`1kHz–3kHz`) during speech.
- **Master Targets (Measured via FFmpeg `ebur128`):**
  - **Instagram Reels / TikTok / YouTube Shorts:** `-14.0` to `-14.5 LUFS` integrated, True Peak `<= -1.5 dBTP`, LRA `4–8 LU`.
  - **YouTube Long-Form / Documentary:** `-16.0 LUFS` integrated, True Peak `<= -1.5 dBTP`, LRA `5–9 LU`.
