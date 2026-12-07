"""EditBro bridge for talsiach/take-one (MIT License, Copyright 2026 Tal Siach).

Exposes Take One's local Review Room, automated frame/edge/text/audio quality gates,
and studio 12-job launch film craft inside EditBro projects.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_take_one_dir


def status_report() -> dict:
    root = find_take_one_dir()
    if not root:
        return {
            "repo": "https://github.com/talsiach/take-one",
            "license": "MIT",
            "installed": False,
            "path": None,
        }
    return {
        "repo": "https://github.com/talsiach/take-one",
        "license": "MIT",
        "installed": True,
        "path": str(root),
        "review_room": str(root / "scripts" / "review-room" / "server.mjs"),
        "gate_script": str(root / "scripts" / "gate.mjs"),
        "edge_audit_script": str(root / "scripts" / "edge-audit.mjs"),
        "text_audit_script": str(root / "scripts" / "text-audit.mjs"),
        "audio_check_script": str(root / "scripts" / "audio-check.mjs"),
        "launch_film_guide": str(root / "references" / "launch-film.md"),
        "music_engine_dir": str(root / "scripts" / "music"),
    }


def launch_review_room(cuts_dir: Path, port: int = 4400) -> int:
    root = find_take_one_dir()
    node = shutil.which("node")
    if not root or not node:
        raise RuntimeError("take-one skill or Node.js not found. Run `python scripts/doctor.py --install-companions`.")
    srv = root / "scripts" / "review-room" / "server.mjs"
    return subprocess.call([node, str(srv), str(cuts_dir.resolve()), str(port)])


def run_self_tests() -> dict:
    root = find_take_one_dir()
    node = shutil.which("node")
    if not root or not node:
        raise RuntimeError("take-one skill or Node.js not found.")
    results = {}
    for key, rel in (("gate", "scripts/gate.mjs"), ("edge_audit", "scripts/edge-audit.mjs")):
        p = root / rel
        if p.exists():
            proc = subprocess.run([node, str(p), "--self-test"], cwd=str(root), capture_output=True, text=True)
            results[key] = {"returncode": proc.returncode, "output": (proc.stdout or proc.stderr).strip()[:300]}
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="EditBro bridge for talsiach/take-one")
    parser.add_argument("--status", action="store_true", help="Report take-one availability")
    parser.add_argument("--self-test", action="store_true", help="Run take-one gate and edge-audit self-tests")
    parser.add_argument("--review-room", help="Directory containing rendered MP4 cuts to open in interactive Review Room")
    parser.add_argument("--port", type=int, default=4400)
    args = parser.parse_args()

    if args.review_room:
        return launch_review_room(Path(args.review_room), port=args.port)
    if args.self_test:
        print(json.dumps(run_self_tests(), indent=2))
        return 0
    print(json.dumps(status_report(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
