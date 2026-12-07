"""EditBro Manim Community Edition wrapper (renders math/theorem MP4 normalized to bt709)."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair, get_venv_python

QUALITY_FLAGS = {"l": "-ql", "m": "-qm", "h": "-qh", "p": "-qp", "k": "-qk"}


def render_manim_scene(
    script_path: Path,
    scene_name: str,
    out_mp4: Path,
    quality: str = "h",
    fps: int | None = None,
) -> Path:
    """Render a Manim Scene cleanly and normalize pixel format / bt709 metadata."""
    py_exe = get_venv_python() or Path(sys.executable)
    ffmpeg, _ = find_ffmpeg_pair()
    q_flag = QUALITY_FLAGS.get(quality, "-qh")

    with tempfile.TemporaryDirectory(prefix="eb_manim_") as td:
        media_dir = Path(td) / "media"
        raw_name = "manim_raw.mp4"
        cmd = [str(py_exe), "-m", "manim", q_flag, "--media_dir", str(media_dir), "-o", raw_name, str(script_path.resolve()), scene_name]
        if fps:
            cmd.extend(["--fps", str(fps)])
        subprocess.run(cmd, check=True)

        candidates = list(media_dir.rglob(raw_name))
        if not candidates:
            raise FileNotFoundError(f"Manim did not produce {raw_name} under {media_dir}")
        rendered = candidates[0]
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        if ffmpeg:
            subprocess.run(
                [
                    ffmpeg, "-y", "-v", "error", "-i", str(rendered),
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-movflags", "+faststart", str(out_mp4),
                ],
                check=True,
            )
        else:
            out_mp4.write_bytes(rendered.read_bytes())
    return out_mp4


def main() -> int:
    parser = argparse.ArgumentParser(description="Render Manim Community scene normalized for EditBro timelines")
    parser.add_argument("--script", required=True, help="Manim Python scene file")
    parser.add_argument("--scene", required=True, help="Scene class name")
    parser.add_argument("--out", required=True, help="Output MP4 path")
    parser.add_argument("--quality", default="h", choices=tuple(QUALITY_FLAGS.keys()))
    parser.add_argument("--fps", type=int, default=60)
    args = parser.parse_args()

    out = render_manim_scene(Path(args.script), args.scene, Path(args.out), quality=args.quality, fps=args.fps)
    print(f"MANIM_OK -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
