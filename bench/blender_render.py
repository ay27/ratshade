#!/usr/bin/env python3
"""Headless Blender 3.6+ / 5.x renderer for benchmarking against ratshade."""

from __future__ import annotations

import argparse
import math
import pathlib
import sys
import time

import bpy  # type: ignore
from mathutils import Vector  # type: ignore


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input_mesh", type=pathlib.Path)
    p.add_argument("output_png", type=pathlib.Path)
    p.add_argument("--width", type=int, default=800)
    p.add_argument("--height", type=int, default=600)
    p.add_argument(
        "--engine",
        choices=["CYCLES", "BLENDER_WORKBENCH", "BLENDER_EEVEE"],
        default="CYCLES",
    )
    p.add_argument("--samples", type=int, default=1)
    p.add_argument("--shadows", choices=["auto", "on", "off"], default="auto")
    p.add_argument("--gtao", action="store_true", help="Enable EEVEE GTAO (3.6) / raytracing (5.x)")
    p.add_argument("--wb-aa", default="OFF", help="Workbench render AA: OFF, FXAA, 5, 8, 11, 16, 32")
    p.add_argument("--wb-color", default="MATERIAL", help="Workbench shading color_type")
    p.add_argument("--wb-cavity", action="store_true", help="Enable Workbench cavity shading")
    p.add_argument("--denoise", action="store_true", help="Enable Cycles denoising")
    p.add_argument("--bounces", type=int, default=0, help="0 = legacy default (2 gltf/blend, 1 clay)")
    p.add_argument("--device", choices=["CPU", "CUDA", "OPTIX"], default="CPU")
    p.add_argument("--is-blend", action="store_true", help="Input is already opened as a .blend scene")
    p.add_argument("--second-frame", action="store_true", help="Render a second frame in-process")
    p.add_argument("--print-stages", action="store_true", help="Print stage timings and GPU backend")
    p.add_argument("--threads", type=int, default=0, help="0 = AUTO")
    p.add_argument("--yaw", type=float, default=35.0)
    p.add_argument("--pitch", type=float, default=25.0)
    p.add_argument("--fov", type=float, default=45.0)
    return p.parse_args(argv)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_mesh(path: pathlib.Path) -> list[bpy.types.Object]:
    ext = path.suffix.lower()
    if ext == ".obj":
        if hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=str(path))
        else:
            bpy.ops.import_scene.obj(filepath=str(path))
    elif ext == ".ply":
        if hasattr(bpy.ops.wm, "ply_import"):
            bpy.ops.wm.ply_import(filepath=str(path))
        else:
            bpy.ops.import_mesh.ply(filepath=str(path))
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    else:
        raise ValueError(f"unsupported mesh extension: {ext}")
    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def world_bbox(objects: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    bmin = Vector((math.inf, math.inf, math.inf))
    bmax = Vector((-math.inf, -math.inf, -math.inf))
    for obj in objects:
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            bmin.x = min(bmin.x, wc.x)
            bmin.y = min(bmin.y, wc.y)
            bmin.z = min(bmin.z, wc.z)
            bmax.x = max(bmax.x, wc.x)
            bmax.y = max(bmax.y, wc.y)
            bmax.z = max(bmax.z, wc.z)
    if not math.isfinite(bmin.x):
        return Vector((-1.0, -1.0, -1.0)), Vector((1.0, 1.0, 1.0))
    return bmin, bmax


def apply_clay_material(objects: list[bpy.types.Object]) -> None:
    mat = bpy.data.materials.new(name="DiagnosticClay")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.55, 0.56, 0.59, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.72
        if "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.25
    for obj in objects:
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
        if hasattr(obj.data, "shade_smooth"):
            obj.data.shade_smooth()
        else:
            n_polys = len(obj.data.polygons)
            if n_polys > 0:
                obj.data.polygons.foreach_set("use_smooth", [True] * n_polys)


def add_sun(
    name: str,
    direction: Vector,
    energy: float,
    color: tuple[float, float, float],
    use_shadow: bool = True,
) -> None:
    light_data = bpy.data.lights.new(name=name, type="SUN")
    light_data.energy = energy
    light_data.color = color
    light_data.use_shadow = use_shadow
    light_obj = bpy.data.objects.new(name=name, object_data=light_data)
    bpy.context.collection.objects.link(light_obj)
    # Sun shines along local -Z.
    light_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def setup_camera_and_lights(
    bmin: Vector,
    bmax: Vector,
    aspect: float,
    yaw_deg: float,
    pitch_deg: float,
    fov_y_deg: float,
    is_blend: bool = False,
    shadows_enabled: bool = True,
) -> None:
    center = (bmin + bmax) * 0.5
    radius = max((bmax - bmin).length * 0.5, 1.0e-3)

    fov_y = math.radians(max(5.0, min(170.0, fov_y_deg)))
    tan_y = max(math.tan(fov_y * 0.5), 0.05)
    sin_y = max(math.sin(fov_y * 0.5), 0.05)
    tan_x = tan_y * max(aspect, 0.01)
    sin_x = max(tan_x / math.sqrt(1.0 + tan_x * tan_x), 0.05)
    dist = max(radius / (0.75 * min(sin_y, sin_x)), radius * 1.25)

    yaw = math.radians(yaw_deg)
    pitch = math.radians(max(-89.0, min(89.0, pitch_deg)))
    # Blender uses Z-up; match ratshade's Y-up framing after OBJ Z-up import.
    dir_vec = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    eye = center + dir_vec * dist

    cam_data = bpy.data.cameras.new(name="Camera")
    cam_data.lens_unit = "FOV"
    cam_data.sensor_fit = "VERTICAL"
    cam_data.angle = fov_y
    cam_data.clip_start = max(radius * 0.02, 1.0e-3)
    cam_data.clip_end = max(dist + radius * 4.0, cam_data.clip_start + 10.0)
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = eye
    cam_obj.rotation_euler = (center - eye).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam_obj

    if not is_blend:
        world = bpy.data.worlds.new("DiagnosticWorld")
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg is not None:
            bg.inputs["Color"].default_value = (0.015, 0.018, 0.026, 1.0)
            bg.inputs["Strength"].default_value = 0.85
        bpy.context.scene.world = world

    # Three-point studio clay lighting matching ratshade's clay.rsl intent.
    add_sun("Key", Vector((-0.55, 0.45, -0.78)).normalized(), 2.8, (1.0, 0.99, 0.97), use_shadow=shadows_enabled)
    add_sun("Fill", Vector((0.70, 0.55, -0.25)).normalized(), 1.1, (0.88, 0.93, 1.0), use_shadow=shadows_enabled)
    add_sun("Rim", Vector((0.20, -0.85, -0.45)).normalized(), 1.2, (0.85, 0.90, 1.0), use_shadow=shadows_enabled)


def configure_render(
    args: argparse.Namespace,
    is_gltf: bool = False,
    is_blend: bool = False,
    shadows_enabled: bool = True,
) -> None:
    scene = bpy.context.scene
    scene.render.engine = args.engine
    scene.render.resolution_x = args.width
    scene.render.resolution_y = args.height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = str(args.output_png)

    if args.threads > 0:
        scene.render.threads_mode = "FIXED"
        scene.render.threads = args.threads
    else:
        scene.render.threads_mode = "AUTO"

    if args.engine == "CYCLES":
        if args.device == "CPU":
            scene.cycles.device = "CPU"
        else:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = args.device
            prefs.get_devices()
            for dev in prefs.devices:
                dev.use = dev.type == args.device
            scene.cycles.device = "GPU"
        scene.cycles.samples = args.samples
        scene.cycles.use_adaptive_sampling = False
        scene.cycles.use_denoising = args.denoise
        if args.bounces > 0:
            scene.cycles.max_bounces = args.bounces
            scene.cycles.diffuse_bounces = args.bounces
            scene.cycles.glossy_bounces = args.bounces
        else:
            scene.cycles.max_bounces = 2 if (is_gltf or is_blend) else 1
            scene.cycles.diffuse_bounces = 1
            scene.cycles.glossy_bounces = 2 if (is_gltf or is_blend) else 0
        scene.cycles.transmission_bounces = 0
        scene.cycles.transparent_max_bounces = 2 if (is_gltf or is_blend) else 0
    elif args.engine == "BLENDER_EEVEE":
        scene.eevee.taa_render_samples = args.samples
        if hasattr(scene.eevee, "use_shadows"):
            scene.eevee.use_shadows = shadows_enabled
        if hasattr(scene.eevee, "use_gtao"):
            scene.eevee.use_gtao = args.gtao
        if hasattr(scene.eevee, "use_raytracing"):
            scene.eevee.use_raytracing = args.gtao
    else:
        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = args.wb_color
        scene.display.render_aa = args.wb_aa
        scene.display.shading.show_cavity = args.wb_cavity


def resolve_shadows(args: argparse.Namespace) -> bool:
    if args.shadows == "on":
        return True
    if args.shadows == "off":
        return False
    return args.engine == "CYCLES"


def main() -> int:
    args = parse_args()
    args.output_png.parent.mkdir(parents=True, exist_ok=True)
    is_blend = args.is_blend or args.input_mesh.suffix.lower() == ".blend"
    is_gltf = args.input_mesh.suffix.lower() in (".glb", ".gltf")
    shadows_enabled = resolve_shadows(args)

    import_ms = 0.0
    if is_blend:
        objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    else:
        clear_scene()
        t0 = time.perf_counter()
        objects = import_mesh(args.input_mesh)
        import_ms = (time.perf_counter() - t0) * 1000.0
    if not objects:
        raise RuntimeError(f"no mesh objects imported from {args.input_mesh}")

    bmin, bmax = world_bbox(objects)
    smooth_ms = 0.0
    if not is_gltf and not is_blend:
        t0 = time.perf_counter()
        apply_clay_material(objects)
        smooth_ms = (time.perf_counter() - t0) * 1000.0

    setup_camera_and_lights(
        bmin,
        bmax,
        args.width / max(args.height, 1),
        args.yaw,
        args.pitch,
        args.fov,
        is_blend=is_blend,
        shadows_enabled=shadows_enabled,
    )
    configure_render(args, is_gltf=is_gltf, is_blend=is_blend, shadows_enabled=shadows_enabled)

    t0 = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    render_ms = (time.perf_counter() - t0) * 1000.0

    if args.second_frame:
        t1 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        frame2_ms = (time.perf_counter() - t1) * 1000.0
        print(f"FRAME1_MS={render_ms:.2f} FRAME2_MS={frame2_ms:.2f}", flush=True)

    if args.print_stages:
        print(
            f"STAGES import_ms={import_ms:.2f} smooth_ms={smooth_ms:.2f} render_ms={render_ms:.2f}",
            flush=True,
        )
        if args.engine == "CYCLES":
            print(f"GPU_BACKEND=CYCLES_{args.device} RENDERER={args.device}", flush=True)
        else:
            try:
                import gpu  # type: ignore

                print(
                    f"GPU_BACKEND={gpu.platform.backend_type_get()} "
                    f"RENDERER={gpu.platform.renderer_get()} "
                    f"VENDOR={gpu.platform.vendor_get()} "
                    f"VERSION={gpu.platform.version_get()}",
                    flush=True,
                )
            except Exception as exc:
                print(f"GPU_BACKEND=NONE RENDERER=UNAVAILABLE ERR={exc}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
