"""Three-track broadcast audio masterer: VO + sidechain-ducked Music + frame-locked SFX cues + LUFS normalization + stem export."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair, measure_loudness, probe_media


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

    # 1. Dialog / VO track
    if use_vo:
        inputs.extend(["-i", str(vo_wav)])
        vo_ms = max(0, int(round(vo_offset_sec * 1000)))
        if use_music:
            chains.append(
                f"[{in_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"highpass=f=85,acompressor=threshold=-18dB:ratio=2.5:attack=5:release=60,"
                f"volume=1.35,adelay={vo_ms}|{vo_ms},apad=whole_dur={duration:.3f},"
                f"asplit=3[vo_mix][vo_sc][vo_sfx_sc]"
            )
            vo_sc_label = "[vo_sc]"
        else:
            chains.append(
                f"[{in_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"highpass=f=85,acompressor=threshold=-18dB:ratio=2.5:attack=5:release=60,"
                f"volume=1.35,adelay={vo_ms}|{vo_ms},apad=whole_dur={duration:.3f}"
                + (",asplit=2[vo_mix][vo_sfx_sc]" if cues else "[vo_mix]")
            )
        vo_label = "[vo_mix]"
        mix_labels.append(vo_label)
        in_idx += 1
    elif has_video_audio:
        if use_music:
            chains.append(
                f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"highpass=f=85,acompressor=threshold=-18dB:ratio=2.8:attack=5:release=60,"
                f"apad=whole_dur={duration:.3f},asplit=3[vo_mix][vo_sc][vo_sfx_sc]"
            )
            vo_sc_label = "[vo_sc]"
        else:
            chains.append(
                f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"highpass=f=85,acompressor=threshold=-18dB:ratio=2.8:attack=5:release=60,"
                f"apad=whole_dur={duration:.3f}"
                + (",asplit=2[vo_mix][vo_sfx_sc]" if cues else "[vo_mix]")
            )
        vo_label = "[vo_mix]"
        mix_labels.append(vo_label)

    # 2. Music Score (energetic in pauses, responsive sidechain + vocal-pocket dip under speech)
    music_label: str | None = None
    if use_music:
        inputs.extend(["-stream_loop", "-1", "-i", str(music_wav)])
        fade_st = max(0.15, duration - 0.85)
        pocket_eq = ",equalizer=f=2500:t=q:w=1.3:g=-2.8,equalizer=f=310:t=q:w=1.1:g=-1.5" if vo_sc_label else ""
        chains.append(
            f"[{in_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
            f"atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:d=0.12,afade=t=out:st={fade_st:.3f}:d=0.75"
            f"{pocket_eq},volume={music_volume:.2f}[music_raw]"
        )
        if vo_sc_label:
            chains.append(
                f"[music_raw]{vo_sc_label}sidechaincompress=threshold=0.024:ratio=5.5:attack=15:release=165:makeup=1.0[music_final]"
            )
            music_label = "[music_final]"
        else:
            music_label = "[music_raw]"
        mix_labels.append(music_label)
        in_idx += 1

    # 3. Timestamped SFX cues (tucked softly below VO and gently sidechained to protect clarity)
    sfx_sub_labels: list[str] = []
    for ci, cue in enumerate(cues):
        sf_path = Path(cue["path"])
        gain = float(cue.get("gain", 0.16))
        ts_ms = max(0, int(round(float(cue.get("time_sec", 0.0)) * 1000)))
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
                ts_ms = max(0, int(round(float(cue.get("time_sec", 0.0)) * 1000)))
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
