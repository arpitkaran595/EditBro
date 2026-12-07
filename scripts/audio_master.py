"""Three-track broadcast audio masterer: VO + sidechain-ducked Music + frame-locked SFX cues + LUFS normalization + stem export."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair, measure_loudness, probe_media


def _duck_music_envelope(
    ffmpeg: str,
    vo_src: Path | None,
    has_video_audio: bool,
    video_in: Path,
    vo_offset_sec: float,
    music_src: Path,
    duration: float,
    out_wav: Path,
    base_volume: float = 0.52,
    duck_floor: float = 0.22,
) -> Path | None:
    """Compute true 50 Hz speech-RMS envelope via NumPy & automate music volume (-17 dB under speech, swells in pauses)."""
    if np is None or (vo_src is None and not has_video_audio):
        return None
    sr = 48000
    n_samples = max(sr // 5, int(round(duration * sr)))
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        vo_pcm_p = td_p / "vo.wav"
        mus_pcm_p = td_p / "mus.wav"
        vo_in = str(vo_src if vo_src is not None else video_in)
        vo_ms = max(0, int(round(vo_offset_sec * 1000))) if vo_src is not None else 0
        vo_af = f"aformat=sample_rates={sr}:channel_layouts=stereo,highpass=f=90" + (
            f",adelay={vo_ms}|{vo_ms}" if vo_ms else ""
        ) + f",apad=whole_dur={duration:.3f}"
        subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-i", vo_in, "-vn", "-af", vo_af, "-t", f"{duration:.3f}", "-ar", str(sr), "-ac", "2", "-c:a", "pcm_s16le", str(vo_pcm_p)],
            check=True,
        )
        fade_st = max(0.15, duration - 0.85)
        mus_af = (
            f"aformat=sample_rates={sr}:channel_layouts=stereo,atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,"
            f"highpass=f=70,equalizer=f=2200:t=q:w=1.0:g=-5.5,lowpass=f=10500,"
            f"afade=t=in:d=0.14,afade=t=out:st={fade_st:.3f}:d=0.80"
        )
        subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-stream_loop", "-1", "-i", str(music_src), "-af", mus_af, "-t", f"{duration:.3f}", "-ar", str(sr), "-ac", "2", "-c:a", "pcm_s16le", str(mus_pcm_p)],
            check=True,
        )
        with wave.open(str(vo_pcm_p), "rb") as wf:
            vo_arr = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").reshape(-1, 2).astype(np.float32) / 32768.0
        with wave.open(str(mus_pcm_p), "rb") as wf:
            mus_arr = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").reshape(-1, 2).astype(np.float32) / 32768.0

    m_len = len(mus_arr)
    v_mono = np.mean(np.abs(vo_arr), axis=1)
    hop = 960  # 20 ms blocks (50 Hz)
    pad_v = (-len(v_mono)) % hop
    if pad_v:
        v_mono = np.pad(v_mono, (0, pad_v))
    rms_50hz = np.sqrt(np.mean(v_mono.reshape(-1, hop) ** 2, axis=1) + 1e-9)
    active_vals = rms_50hz[rms_50hz > 0.008]
    if len(active_vals) == 0:
        return None
    thresh = max(0.012, float(np.percentile(active_vals, 18)) * 0.45)
    speech_bin = (rms_50hz > thresh).astype(np.float32)
    # 220 ms forward breath-hold + 80 ms lookahead so syllables never chop!
    hold_mask = np.zeros_like(speech_bin)
    k_pre, k_post = 4, 12
    for idx in np.flatnonzero(speech_bin > 0.5):
        hold_mask[max(0, idx - k_pre):min(len(hold_mask), idx + k_post + 1)] = 1.0
    # Smooth exponential envelope (fast 35ms attack down, smooth 360ms glide back up)
    env_50hz = np.zeros_like(hold_mask)
    cur = 0.0
    atk_a, rel_a = 0.45, 0.055
    for i, target in enumerate(hold_mask):
        cur += (atk_a if target > cur else rel_a) * (target - cur)
        env_50hz[i] = cur
    gain_50hz = base_volume * ((1.0 - env_50hz) + duck_floor * env_50hz)
    x_grid = np.linspace(0, len(gain_50hz) - 1, len(gain_50hz))
    x_samp = np.linspace(0, len(gain_50hz) - 1, m_len)
    gain_audio = np.interp(x_samp, x_grid, gain_50hz).astype(np.float32)

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(mus_arr * gain_audio[:, None], -0.98, 0.98) * 32767.0).astype("<i2")
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav


def mix_and_master(
    video_in: Path,
    out_mp4: Path,
    vo_wav: Path | None = None,
    vo_offset_sec: float = 0.0,
    music_wav: Path | None = None,
    sfx_cues: list[dict] | None = None,
    target_lufs: float = -14.5,
    true_peak_dbtp: float = -1.5,
    music_volume: float = 0.38,
    stems_dir: Path | None = None,
) -> dict:
    """Mux and master audio tracks onto video_in, optionally writing separated stems (VO, Music, SFX)."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")

    vmeta = probe_media(video_in)
    duration = max(0.2, float(vmeta.get("duration") or 1.0))
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    has_video_audio = bool(vmeta.get("audio_codec"))
    use_vo = vo_wav is not None and vo_wav.exists()
    use_music = music_wav is not None and music_wav.exists()
    cues = [c for c in (sfx_cues or []) if c.get("path") and Path(c["path"]).exists()]

    if not use_vo and not has_video_audio and not use_music and not cues:
        raise ValueError("No audio sources provided and source video contains no audio stream.")

    inputs: list[str] = ["-i", str(video_in)]
    chains: list[str] = []
    mix_labels: list[str] = []
    in_idx = 1

    vo_label: str | None = None
    vo_sc_label: str | None = None

    # 1. Dialog / VO track (warmth + vocal presence clarity front-and-center)
    if use_vo:
        inputs.extend(["-i", str(vo_wav)])
        vo_ms = max(0, int(round(vo_offset_sec * 1000)))
        chains.append(
            f"[{in_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
            f"highpass=f=90,equalizer=f=3200:t=q:w=1.2:g=2.5,equalizer=f=160:t=q:w=1.0:g=1.5,"
            f"acompressor=threshold=-18dB:ratio=2.8:attack=5:release=60,"
            f"volume=1.42,adelay={vo_ms}|{vo_ms},apad=whole_dur={duration:.3f}"
            + (",asplit=2[vo_mix][vo_sfx_sc]" if cues else "[vo_mix]")
        )
        vo_label = "[vo_mix]"
        mix_labels.append(vo_label)
        in_idx += 1
    elif has_video_audio:
        chains.append(
            f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,"
            f"highpass=f=90,equalizer=f=3200:t=q:w=1.2:g=2.5,"
            f"acompressor=threshold=-18dB:ratio=2.8:attack=5:release=60,"
            f"apad=whole_dur={duration:.3f}"
            + (",asplit=2[vo_mix][vo_sfx_sc]" if cues else "[vo_mix]")
        )
        vo_label = "[vo_mix]"
        mix_labels.append(vo_label)

    # 2. Music Score (True NumPy vocal envelope ducking when VO exists so speech never merges with music)
    music_label: str | None = None
    ducked_music_tmp: Path | None = None
    if use_music:
        ducked_path = out_mp4.parent / f"_ducked_{out_mp4.stem}.wav"
        ducked_music_tmp = _duck_music_envelope(
            ffmpeg, vo_wav if use_vo else None, has_video_audio, video_in, vo_offset_sec,
            music_wav, duration, ducked_path, base_volume=max(0.42, music_volume * 1.25), duck_floor=0.22,
        )
        if ducked_music_tmp is not None:
            inputs.extend(["-i", str(ducked_music_tmp)])
            chains.append(f"[{in_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{duration:.3f}[music_final]")
            music_label = "[music_final]"
        else:
            inputs.extend(["-stream_loop", "-1", "-i", str(music_wav)])
            fade_st = max(0.15, duration - 0.85)
            chains.append(
                f"[{in_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:d=0.12,afade=t=out:st={fade_st:.3f}:d=0.75,"
                f"volume={music_volume:.2f}[music_raw]"
            )
            music_label = "[music_raw]"
        mix_labels.append(music_label)
        in_idx += 1

    # 3. Timestamped SFX cues (tucked softly below VO and gently sidechained to protect clarity)
    sfx_sub_labels: list[str] = []
    for ci, cue in enumerate(cues):
        sf_path = Path(cue["path"])
        gain = float(cue.get("gain", 0.16))
        ts_ms = max(0, int(round(float(cue.get("time_sec", cue.get("at_sec", 0.0))) * 1000)))
        inputs.extend(["-i", str(sf_path)])
        lbl = f"[sx{ci}]"
        chains.append(
            f"[{in_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
            f"highpass=f=38,lowpass=f=12500,volume={gain:.2f},adelay={ts_ms}|{ts_ms},apad=whole_dur={duration:.3f}{lbl}"
        )
        sfx_sub_labels.append(lbl)
        in_idx += 1

    if sfx_sub_labels:
        sfx_bus_raw = "[sfx_bus_raw]"
        if len(sfx_sub_labels) == 1:
            chains.append(f"{sfx_sub_labels[0]}acopy{sfx_bus_raw}")
        else:
            chains.append(f"{''.join(sfx_sub_labels)}amix=inputs={len(sfx_sub_labels)}:duration=first:dropout_transition=0:normalize=0{sfx_bus_raw}")
        if vo_label:
            chains.append(
                f"{sfx_bus_raw}[vo_sfx_sc]sidechaincompress=threshold=0.045:ratio=2.2:attack=12:release=140:makeup=1.0[sfx_bus]"
            )
            mix_labels.append("[sfx_bus]")
        else:
            mix_labels.append(sfx_bus_raw)

    # Build final master mix
    if len(mix_labels) == 1:
        chains.append(f"{mix_labels[0]}loudnorm=I={target_lufs:.1f}:TP={true_peak_dbtp:.1f}:LRA=7[aout]")
    else:
        chains.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0,"
            f"alimiter=limit=0.94,loudnorm=I={target_lufs:.1f}:TP={true_peak_dbtp:.1f}:LRA=7[aout]"
        )

    cmd = [
        ffmpeg, "-y", "-v", "error",
        *inputs,
        "-filter_complex", ";".join(chains),
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{duration:.3f}",
        "-movflags", "+faststart", str(out_mp4),
    ]
    subprocess.run(cmd, check=True)

    exported_stems: dict[str, str] = {}
    if stems_dir is not None:
        stems_dir.mkdir(parents=True, exist_ok=True)
        # Render individual clean WAV stems cleanly for NLE export
        if use_vo:
            vo_stem = stems_dir / "stem_vo.wav"
            vo_ms = max(0, int(round(vo_offset_sec * 1000)))
            subprocess.run(
                [ffmpeg, "-y", "-v", "error", "-i", str(vo_wav), "-af", f"aformat=sample_rates=48000:channel_layouts=stereo,highpass=f=85,adelay={vo_ms}|{vo_ms},apad=whole_dur={duration:.3f}", "-t", f"{duration:.3f}", str(vo_stem)],
                check=True,
            )
            exported_stems["vo"] = str(vo_stem)
        elif has_video_audio:
            vo_stem = stems_dir / "stem_vo.wav"
            subprocess.run(
                [ffmpeg, "-y", "-v", "error", "-i", str(video_in), "-vn", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(vo_stem)],
                check=True,
            )
            exported_stems["vo"] = str(vo_stem)

        if use_music:
            m_stem = stems_dir / "stem_music.wav"
            if ducked_music_tmp is not None and ducked_music_tmp.exists():
                import shutil
                shutil.copy2(ducked_music_tmp, m_stem)
            else:
                fade_st = max(0.15, duration - 0.85)
                subprocess.run(
                    [ffmpeg, "-y", "-v", "error", "-stream_loop", "-1", "-i", str(music_wav), "-af", f"aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.12,afade=t=out:st={fade_st:.3f}:d=0.75,volume={music_volume:.2f}", "-t", f"{duration:.3f}", str(m_stem)],
                    check=True,
                )
            exported_stems["music"] = str(m_stem)

        if cues:
            s_stem = stems_dir / "stem_sfx.wav"
            s_inputs: list[str] = []
            s_chains: list[str] = []
            s_lbls: list[str] = []
            for ci, cue in enumerate(cues):
                ts_ms = max(0, int(round(float(cue.get("time_sec", cue.get("at_sec", 0.0))) * 1000)))
                gain = float(cue.get("gain", 0.16))
                s_inputs.extend(["-i", str(cue["path"])])
                s_chains.append(f"[{ci}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={gain:.2f},adelay={ts_ms}|{ts_ms},apad=whole_dur={duration:.3f}[sf{ci}]")
                s_lbls.append(f"[sf{ci}]")
            s_chains.append(f"{''.join(s_lbls)}amix=inputs={len(s_lbls)}:duration=first:normalize=0[sout]" if len(s_lbls) > 1 else f"{s_lbls[0]}acopy[sout]")
            subprocess.run(
                [ffmpeg, "-y", "-v", "error", *s_inputs, "-filter_complex", ";".join(s_chains), "-map", "[sout]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", "-t", f"{duration:.3f}", str(s_stem)],
                check=True,
            )
            exported_stems["sfx"] = str(s_stem)

    if ducked_music_tmp is not None and ducked_music_tmp.exists():
        ducked_music_tmp.unlink(missing_ok=True)

    loud = measure_loudness(out_mp4)
    return {
        "status": "mastered",
        "output": str(out_mp4),
        "duration": duration,
        "loudness": loud,
        "stems": exported_stems,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="3-track broadcast audio master & stem exporter")
    parser.add_argument("--video", required=True, help="Input video file")
    parser.add_argument("--out", required=True, help="Final muxed & mastered MP4 output")
    parser.add_argument("--vo", help="Optional voiceover WAV/MP3 path")
    parser.add_argument("--vo-offset", type=float, default=0.0, help="Voiceover delay offset in seconds")
    parser.add_argument("--music", help="Optional music track path")
    parser.add_argument("--music-volume", type=float, default=0.38, help="Music gain before sidechain ducking")
    parser.add_argument("--sfx-cues", help="Optional JSON array file: [{time_sec, path, gain}]")
    parser.add_argument("--lufs", type=float, default=-14.5, help="Target integrated LUFS")
    parser.add_argument("--tp", type=float, default=-1.5, help="Target True Peak dBTP")
    parser.add_argument("--stems-dir", help="Optional output folder for separated VO/Music/SFX WAV stems")
    args = parser.parse_args()

    cues = json.loads(Path(args.sfx_cues).read_text(encoding="utf-8")) if args.sfx_cues else []
    res = mix_and_master(
        Path(args.video).resolve(),
        Path(args.out).resolve(),
        vo_wav=Path(args.vo).resolve() if args.vo else None,
        vo_offset_sec=args.vo_offset,
        music_wav=Path(args.music).resolve() if args.music else None,
        sfx_cues=cues,
        target_lufs=args.lufs,
        true_peak_dbtp=args.tp,
        music_volume=args.music_volume,
        stems_dir=Path(args.stems_dir).resolve() if args.stems_dir else None,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
