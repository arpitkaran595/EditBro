"""Blender 5.x Hybrid 3D Short & Animated Outro Generator (MIT).

Supports two cleanly isolated CLI paths:
1. Run via regular Python to locate Blender (`--detect` or `--outro` launcher)
2. Run inside Blender (`blender --background --python-exit-code 1 --python blender_outro.py -- ...`)
to render either a Beat-1 RealPhoto Hook + Cyan X-Ray Scanner OR a 3D Branded Subscribe Outro
atop a procedural Blueprint Grid stage (inspired by pandeymynk/hybrid-3d-explainer-shorts).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


def _inside_blender() -> bool:
    try:
        import bpy  # noqa: F401
        return True
    except ImportError:
        return False


def _parse_args(argv: list[str]) -> argparse.Namespace:
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = argv[1:]
    p = argparse.ArgumentParser(description="Render Blender 5.x Blueprint Hook / 3D Subscribe Outro")
    p.add_argument("--mode", choices=("outro", "hook"), default="outro", help="Scene mode to render")
    p.add_argument("--out-dir", required=True, help="Output directory for rendered PNG sequence / MP4")
    p.add_argument("--image", help="9:16 photo image for --mode hook")
    p.add_argument("--brand", default="EDITBRO", help="Channel or brand nameplate text")
    p.add_argument("--tagline", default="3D EXPLAINERS", help="Secondary badge tagline")
    p.add_argument("--cta", default="SUBSCRIBE NOW", help="Primary CTA pill text")
    p.add_argument("--frames", type=int, default=90, help="Frame count (30 fps)")
    p.add_argument("--aspect", choices=("9:16", "16:9"), default="9:16", help="Render resolution aspect ratio")
    p.add_argument("--samples", type=int, default=16, help="BLENDER_EEVEE samples")
    p.add_argument("--preview-only", action="store_true", help="Render 3 check stills cleanly instead of full sequence")
    return p.parse_args(argv)


def _run_blender_scene(args: argparse.Namespace) -> int:
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = max(4, args.samples)
    w, h = (1080, 1920) if args.aspect == "9:16" else (1920, 1080)
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = max(12, args.frames)
    scene.render.image_settings.file_format = "PNG"

    # Camera rig pointed gently onto studio stage
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 44.0
    cam_obj = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, -4.6, 0.25)
    scene.camera = cam_obj

    tgt = bpy.data.objects.new("CamTarget", None)
    scene.collection.objects.link(tgt)
    tgt.location = (0.0, 0.0, 0.0)
    trk = cam_obj.constraints.new("TRACK_TO")
    trk.target = tgt
    trk.track_axis = "TRACK_NEGATIVE_Z"
    trk.up_axis = "UP_Y"

    # Key + Rim light
    key_l = bpy.data.lights.new("KeyLight", type="AREA")
    key_l.energy = 160.0
    key_l.size = 3.0
    k_obj = bpy.data.objects.new("KeyLight", key_l)
    k_obj.location = (2.8, -3.4, 3.2)
    scene.collection.objects.link(k_obj)

    # Procedural Blueprint Floor
    bp_mat = bpy.data.materials.new("BlueprintGrid")
    nt = bp_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.72
    tc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 14.0
    brick.inputs["Mortar Size"].default_value = 0.025
    brick.inputs["Color1"].default_value = (0.11, 0.22, 0.44, 1.0)
    brick.inputs["Color2"].default_value = (0.10, 0.20, 0.41, 1.0)
    brick.inputs["Mortar"].default_value = (0.35, 0.58, 0.92, 1.0)
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0.0, 1.0, -1.4))
    floor = bpy.context.active_object
    floor.data.materials.append(bp_mat)

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.mode == "hook" and args.image and Path(args.image).exists():
        # Beat 1: Unlit 9:16 Photo Plane + Animated Cyan X-Ray Scanner Bar
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, 0.0), rotation=(1.5708, 0.0, 0.0))
        plane = bpy.context.active_object
        plane.scale = (2.14, 3.80, 1.0) if args.aspect == "9:16" else (3.80, 2.14, 1.0)
        pm = bpy.data.materials.new("RealPhotoHookMat")
        pnt = pm.node_tree
        pnt.nodes.clear()
        p_out = pnt.nodes.new("ShaderNodeOutputMaterial")
        p_emit = pnt.nodes.new("ShaderNodeEmission")
        p_emit.inputs["Strength"].default_value = 1.0
        p_tex = pnt.nodes.new("ShaderNodeTexImage")
        p_tex.image = bpy.data.images.load(os.path.abspath(args.image))
        pnt.links.new(p_tex.outputs["Color"], p_emit.inputs["Color"])
        pnt.links.new(p_emit.outputs["Emission"], p_out.inputs["Surface"])
        plane.data.materials.append(pm)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.05, 1.5))
        bar = bpy.context.active_object
        bar.scale = (2.3, 0.04, 0.06)
        bm = bpy.data.materials.new("XRayBarMat")
        bm_nt = bm.node_tree
        bm_nt.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (0.12, 0.90, 1.0, 1.0)
        bm_nt.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 3.2
        bar.data.materials.append(bm)
        bar.location.z = 1.4
        bar.keyframe_insert("location", frame=max(1, scene.frame_end - 24))
        bar.location.z = -1.4
        bar.keyframe_insert("location", frame=scene.frame_end)
    else:
        # Animated 3D Chrome/Gold Emblem + Brand Text + Subscribe Pill Plate
        bpy.ops.mesh.primitive_torus_add(major_radius=0.58, minor_radius=0.12, location=(0.0, 0.0, 0.55))
        ring = bpy.context.active_object
        ring.rotation_euler = (1.5708, 0.0, 0.0)
        gmat = bpy.data.materials.new("GoldEmblem")
        g_bsdf = gmat.node_tree.nodes["Principled BSDF"]
        g_bsdf.inputs["Base Color"].default_value = (0.90, 0.66, 0.22, 1.0)
        g_bsdf.inputs["Metallic"].default_value = 0.88
        g_bsdf.inputs["Roughness"].default_value = 0.20
        ring.data.materials.append(gmat)

        ring.scale = (0.2, 0.2, 0.2)
        ring.keyframe_insert("scale", frame=1)
        ring.scale = (1.0, 1.0, 1.0)
        ring.rotation_euler = (1.5708, 0.0, 6.283)
        ring.keyframe_insert("scale", frame=24)
        ring.keyframe_insert("rotation_euler", frame=scene.frame_end)

        bpy.ops.object.text_add(location=(0.0, -0.05, -0.35), rotation=(1.5708, 0.0, 0.0))
        txt = bpy.context.active_object
        txt.data.body = str(args.brand)[:24]
        txt.data.align_x = "CENTER"
        txt.data.extrude = 0.06
        txt.data.size = 0.34
        txt.data.materials.append(gmat)

        bpy.ops.object.text_add(location=(0.0, -0.05, -0.78), rotation=(1.5708, 0.0, 0.0))
        cta = bpy.context.active_object
        cta.data.body = str(args.cta)[:24]
        cta.data.align_x = "CENTER"
        cta.data.extrude = 0.04
        cta.data.size = 0.20

    if args.preview_only:
        for fr in (1, max(2, scene.frame_end // 2), scene.frame_end):
            scene.frame_set(fr)
            scene.render.filepath = str(out_dir / f"preview_{fr:04d}.png")
            bpy.ops.render.render(write_still=True)
    else:
        scene.render.filepath = str(out_dir / "frame_")
        bpy.ops.render.render(animation=True)
    return 0


def launch_blender_render(
    out_dir: Path,
    mode: str = "outro",
    brand: str = "EDITBRO",
    cta: str = "SUBSCRIBE NOW",
    image: Path | None = None,
    aspect: str = "9:16",
    frames: int = 90,
    samples: int = 16,
    preview_only: bool = True,
) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from _common import find_blender_executable

    blender = find_blender_executable()
    if not blender:
        raise RuntimeError("Blender not found on system. Install Blender 4+/5+ to render 3D shorts/outros.")
    cmd = [
        blender, "--background", "--python-exit-code", "1",
        "--python", str(Path(__file__).resolve()), "--",
        "--mode", mode, "--out-dir", str(out_dir),
        "--brand", brand, "--cta", cta,
        "--aspect", aspect, "--frames", str(frames), "--samples", str(samples),
    ]
    if image:
        cmd.extend(["--image", str(image)])
    if preview_only:
        cmd.append("--preview-only")
    subprocess.run(cmd, check=True)
    return {"status": "ok", "mode": mode, "out_dir": str(out_dir), "blender": blender}


if __name__ == "__main__":
    args = _parse_args(sys.argv)
    if _inside_blender():
        raise SystemExit(_run_blender_scene(args))
    res = launch_blender_render(
        Path(args.out_dir),
        mode=args.mode,
        brand=args.brand,
        cta=args.cta,
        image=Path(args.image) if args.image else None,
        aspect=args.aspect,
        frames=args.frames,
        samples=args.samples,
        preview_only=args.preview_only,
    )
    import json
    print(json.dumps(res, indent=2))
