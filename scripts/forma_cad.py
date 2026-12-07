"""EditBro Forma CAD wrapper (invokes standalone external Forma CLI -> GLB/STL/PNG/SVG)."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_forma_command


def eval_forma(
    script_code: str,
    out_model: Path | None = None,
    render_png: Path | None = None,
    draw_svg: Path | None = None,
    view: str = "iso",
    size: int = 1024,
    unit: str = "m",
    scene: bool = True,
) -> str:
    """Execute Forma-Pipe script via external `forma` CLI (strict manifold check enabled)."""
    cmd_base = find_forma_command()
    if not cmd_base:
        raise RuntimeError("Forma CLI not found. Install forma-3d into ~/.editbro/forma or PATH.")

    cmd = [*cmd_base, "eval", "--strict", "--critique", "--unit", unit, "--view", view, "--size", str(size)]
    if scene:
        cmd.append("--scene")
    if out_model:
        out_model.parent.mkdir(parents=True, exist_ok=True)
        cmd.extend(["--out", str(out_model.resolve())])
    if render_png:
        render_png.parent.mkdir(parents=True, exist_ok=True)
        cmd.extend(["--render", str(render_png.resolve())])
    if draw_svg:
        draw_svg.parent.mkdir(parents=True, exist_ok=True)
        cmd.extend(["--draw", str(draw_svg.resolve())])
    cmd.append("-")

    proc = subprocess.run(cmd, input=script_code, text=True, capture_output=True, check=True)
    return proc.stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build 3D CAD assets via external Forma CLI")
    parser.add_argument("script", help="Path to .forma script")
    parser.add_argument("--out", help="Output model (.glb/.stl/.obj)")
    parser.add_argument("--render", help="Studio preview PNG output")
    parser.add_argument("--draw", help="Orthographic blueprint SVG output")
    parser.add_argument("--view", default="iso", choices=("quad", "front", "back", "right", "left", "top", "iso"))
    parser.add_argument("--size", type=int, default=1024)
    parser.add_argument("--unit", default="m")
    args = parser.parse_args()

    code = Path(args.script).read_text(encoding="utf-8")
    out = eval_forma(
        code,
        out_model=Path(args.out) if args.out else None,
        render_png=Path(args.render) if args.render else None,
        draw_svg=Path(args.draw) if args.draw else None,
        view=args.view,
        size=args.size,
        unit=args.unit,
    )
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
