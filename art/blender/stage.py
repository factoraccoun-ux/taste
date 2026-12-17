"""The gallery: surface, light, lens and render settings shared by every product.

Builders only make the object. The stage scales everything to the object's size, so a
ring and a chair get the same photograph: one big soft key, dim fill, a rim, darkness above.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Vector

import geo
import shaders
from taste_engine.palette import SURFACES, linear_rgb

LOOK_PATH = Path(__file__).with_name("look.json")


def load_look() -> dict:
    """look.json, optionally deep-merged with $TASTE_LOOK_OVERRIDE (JSON) for experiments."""
    import os
    look = json.loads(LOOK_PATH.read_text())
    over = os.environ.get("TASTE_LOOK_OVERRIDE")
    if over:
        for k, v in json.loads(over).items():
            if isinstance(v, dict):
                look.setdefault(k, {}).update(v)
            else:
                look[k] = v
    return look


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    shaders.reset()


def render_settings(look: dict, w: int, h: int, samples: int, threads: int = 0) -> None:
    s = bpy.context.scene
    r = look["render"]
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = r["adaptive_threshold"]
    s.cycles.use_denoising = True
    s.cycles.denoiser = "OPENIMAGEDENOISE"
    s.cycles.max_bounces = 10
    s.cycles.diffuse_bounces = 3
    s.cycles.glossy_bounces = r["glossy_bounces"]
    s.cycles.transmission_bounces = r["transmission_bounces"]
    s.cycles.transparent_max_bounces = 8
    s.cycles.caustics_reflective = False
    s.cycles.caustics_refractive = False
    s.cycles.blur_glossy = 0.6
    s.cycles.sample_clamp_indirect = 6.0
    s.render.resolution_x = w
    s.render.resolution_y = h
    s.render.resolution_percentage = 100
    s.render.film_transparent = False
    if threads:
        s.render.threads_mode = "FIXED"
        s.render.threads = threads
    s.view_settings.view_transform = "AgX"
    try:
        s.view_settings.look = r.get("look", "None")
    except TypeError:
        pass
    s.view_settings.exposure = r.get("exposure", 0.0)
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_depth = "16"


def build_surface(look: dict, surface: str, S: float) -> bpy.types.Object:
    sc = look["surface"]
    W = sc["width"] * S
    plane = sweep_mesh(W, back=sc.get("sweep_back", 1.4) * S, radius=sc.get("sweep_radius", 1.6) * S,
                       front=40 * S, height=20 * S)
    mat = bpy.data.materials.new("surface")
    nb = shaders.NB(mat)
    base = (*linear_rgb(SURFACES[surface]), 1.0)
    nb.set(Roughness=sc["roughness"], **{"Specular IOR Level": sc.get("specular", 0.2)})
    nz = nb.noise(6 / S, 3, 0.5)
    v = sc["variation"]
    lo = tuple(c * (1 - v) for c in base[:3]) + (1,)
    hi = tuple(c * (1 + v) for c in base[:3]) + (1,)
    r = nb.ramp(nz, "Fac", [(0.25, lo), (0.75, hi)])
    # falloff into darkness: albedo fades with distance from the object (like a flagged backdrop)
    tc = nb.coord()
    sep = nb.n("ShaderNodeSeparateXYZ", -1000, 600)
    nb.link(tc, "Object", sep, "Vector")
    comb = nb.n("ShaderNodeCombineXYZ", -850, 600)
    nb.link(sep, "X", comb, "X")
    ymul = nb.n("ShaderNodeMath", -900, 450, operation="MULTIPLY")
    nb.link(sep, "Y", ymul, 0)
    ymul.inputs[1].default_value = sc.get("falloff_y_squash", 0.7)
    nb.link(ymul, "Value", comb, "Y")
    zmul = nb.n("ShaderNodeMath", -900, 300, operation="MULTIPLY")
    nb.link(sep, "Z", zmul, 0)
    zmul.inputs[1].default_value = sc.get("falloff_z_stretch", 3.5)
    nb.link(zmul, "Value", comb, "Z")
    ln = nb.n("ShaderNodeVectorMath", -700, 600, operation="LENGTH")
    nb.link(comb, "Vector", ln, 0)
    fo = nb.maprange(ln, "Value", sc.get("falloff_start", 1.2) * S, sc.get("falloff_end", 6.0) * S, 1.0, 0.0, x=-550, y=600)
    fo.interpolation_type = "SMOOTHSTEP"
    mul = nb.n("ShaderNodeMix", -200, 300)
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 1.0
    nb.link(r, "Color", mul, 6)
    comb2 = nb.n("ShaderNodeCombineColor", -350, 600)
    for ch in ("Red", "Green", "Blue"):
        nb.link(fo, "Result", comb2, ch)
    nb.link(comb2, "Color", mul, 7)
    nb.link(mul, 2, nb.bsdf, "Base Color")
    # fade reflections too, or the far floor glints at grazing angles and draws a hard horizon
    black = nb.n("ShaderNodeBsdfDiffuse", 300, -250)
    black.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    mix = nb.n("ShaderNodeMixShader", 500, -100)
    fo2 = nb.maprange(ln, "Value", sc.get("falloff_start", 1.2) * S, sc.get("falloff_end", 6.0) * S * 1.3, 1.0, 0.0, x=-550, y=800)
    fo2.interpolation_type = "SMOOTHSTEP"
    nb.link(fo2, "Result", mix, "Fac")
    nb.link(black, 0, mix, 1)
    nb.link(nb.bsdf, 0, mix, 2)
    nb.link(mix, 0, nb.out, "Surface")
    fine = nb.noise(900 / S * 0.1, 6, 0.7, x=-900, y=-400)
    nb.bump(fine, "Fac", 0.05, 0.0002 * S * 10)
    geo.assign(plane, mat)
    return plane


def sweep_mesh(W: float, back: float, radius: float, front: float, height: float) -> bpy.types.Object:
    """Floor that curves up into a back wall (a photographer's sweep), extruded along X."""
    import bmesh
    prof = [(-front, 0.0), (-front * 0.3, 0.0), (0.0, 0.0), (back * 0.5, 0.0), (back, 0.0)]
    for i in range(1, 25):
        a = math.pi / 2 * i / 24
        prof.append((back + math.sin(a) * radius, radius - math.cos(a) * radius))
    for h in (radius * 1.5, radius * 3, height):
        prof.append((back + radius, h))
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for (y, z) in prof] for x in (-W / 2, 0.0, W / 2)]
    for a, b in zip(rows, rows[1:]):
        for i in range(len(prof) - 1):
            bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = geo.mesh_object("surface", bm)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def _area(name: str, cfg: dict, S: float, target: Vector, shape: str = "RECTANGLE", aspect: float = 1.0,
          az_offset: float = 0.0, temp_offset: float = 0.0) -> bpy.types.Object:
    if cfg.get("type") == "SPOT":
        ld = bpy.data.lights.new(name, "SPOT")
        ld.shadow_soft_size = cfg["size"] * S
        ld.spot_size = math.radians(cfg.get("cone", 45))
        ld.spot_blend = cfg.get("blend", 0.9)
        ld.energy = cfg["power"] * S * S
    else:
        ld = bpy.data.lights.new(name, "AREA")
        ld.shape = shape
        ld.size = cfg["size"] * S
        ld.size_y = cfg["size"] * S * aspect
        ld.energy = cfg["power"] * S * S
        if "spread" in cfg:
            ld.spread = math.radians(cfg["spread"])
    ld.use_temperature = True
    ld.temperature = cfg.get("temperature", 5500) + temp_offset
    ob = geo.link(bpy.data.objects.new(name, ld))
    az = math.radians(cfg["azimuth"] + az_offset)
    el = math.radians(cfg["elevation"])
    d = cfg["distance"] * S
    # azimuth 0 = camera side (-Y), positive = to the right (+X)
    ob.location = target + Vector((math.sin(az) * math.cos(el) * d, -math.cos(az) * math.cos(el) * d, math.sin(el) * d))
    direction = target - ob.location
    ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return ob


def build_lights(look: dict, S: float, centre: Vector, key_az_offset: float = 0.0, warm_offset: float = 0.0) -> dict:
    lights = {
        "key": _area("key", look["key"], S, centre, az_offset=key_az_offset, temp_offset=warm_offset),
        "fill": _area("fill", look["fill"], S, centre),
        "rim": _area("rim", look["rim"], S, centre + Vector((0, 0, 0.3 * S)), aspect=0.25),
    }
    # overhead reflector card: invisible to camera, gives metals and glazes something to reflect
    top = geo.box("top_card", (4 * S, 2.5 * S, 0.001), (0, 0.6 * S, 4.5 * S))
    top.rotation_euler = (math.radians(12), 0, 0)
    geo.assign(top, shaders.emission("top_card", (1.0, 0.96, 0.9, 1), look["top"]["power"] / 10))
    top.visible_camera = False
    top.visible_diffuse = False
    top.visible_shadow = False
    lights["top"] = top
    w = bpy.data.worlds.new("night")
    bpy.context.scene.world = w
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*look["world"]["colour"], 1.0)
    bg.inputs["Strength"].default_value = look["world"]["strength"]
    return lights


def _sample_world_points(objs: list[bpy.types.Object], limit: int = 30000) -> list[Vector]:
    dg = bpy.context.evaluated_depsgraph_get()
    pts: list[Vector] = []
    for o in objs:
        if o.type != "MESH":
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        n = len(me.vertices)
        step = max(1, n // max(1, limit // max(1, len(objs))))
        mw = o.matrix_world
        pts.extend(mw @ me.vertices[i].co for i in range(0, n, step))
        ev.to_mesh_clear()
    return pts


def frame_camera(look: dict, objs: list[bpy.types.Object], cam_cfg: dict) -> tuple[bpy.types.Object, dict]:
    s = bpy.context.scene
    fr = look["frame"]
    lens = cam_cfg.get("lens", 85)
    elev = math.radians(cam_cfg.get("elevation", look["camera"]["elevation"]))
    az = math.radians(cam_cfg.get("azimuth", 0))
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.sensor_fit = "AUTO"
    cd.sensor_width = 36
    cam = geo.link(bpy.data.objects.new("cam", cd))
    s.camera = cam
    lo, hi = geo.world_bbox(objs)
    centre = (lo + hi) / 2
    size = hi - lo
    pts = _sample_world_points(objs)
    vfov = 2 * math.atan(18 / lens)
    dist = (size.z / fr["fill_height"]) / (2 * math.tan(vfov / 2)) + max(size.x, size.y) / 2
    direction = Vector((math.sin(az) * math.cos(elev), -math.cos(az) * math.cos(elev), math.sin(elev)))
    aim = centre.copy()
    stats = {}
    for _ in range(4):
        cam.location = aim + direction * dist
        cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
        cd.shift_x = cd.shift_y = 0
        bpy.context.view_layer.update()
        proj = [world_to_camera_view(s, cam, p) for p in pts]
        xs = [p.x for p in proj]
        ys = [p.y for p in proj]
        fh, fw = max(ys) - min(ys), max(xs) - min(xs)
        ratio = max(fh / fr["fill_height"], fw / fr["fill_width"])
        dist *= ratio ** 0.85
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        stats = {"fill_h": fh, "fill_w": fw, "cx": cx, "cy": cy}
    # put the object's centre at `object_centre_from_top`
    want_y = 1 - fr["object_centre_from_top"]
    aspect = s.render.resolution_y / s.render.resolution_x
    cd.shift_y = (stats["cy"] - want_y) * (1.0 if aspect >= 1 else aspect)
    cd.shift_x = (stats["cx"] - 0.5) * (1 / aspect if aspect >= 1 else 1.0)
    bpy.context.view_layer.update()
    proj = [world_to_camera_view(s, cam, p) for p in pts]
    xs = [p.x for p in proj]
    ys = [p.y for p in proj]
    stats = {"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys), "dist": dist}
    # depth of field: keep the whole object sharp, let the surface soften behind it
    near = min((p - cam.location).length for p in pts)
    far = max((p - cam.location).length for p in pts)
    focus = near + (far - near) * 0.35
    cd.dof.use_dof = True
    cd.dof.focus_distance = focus
    depth_mm = max(1.0, (far - near) * 1000 * 1.6)
    coc = 0.03
    n = depth_mm * lens * lens / (2 * coc * (focus * 1000) ** 2)
    cd.dof.aperture_fstop = max(2.8, min(32.0, n * look["camera"]["dof_fstop_scale"]))
    stats["fstop"] = cd.dof.aperture_fstop
    return cam, stats


def stage(design: dict, objs: list[bpy.types.Object], cam_cfg: dict, look: dict | None = None,
          key_az_offset: float = 0.0, warm_offset: float = 0.0) -> dict:
    look = look or load_look()
    geo.rest_on_ground(objs)
    lo, hi = geo.world_bbox(objs)
    size = hi - lo
    S = max(size.x, size.y, size.z)
    centre = (lo + hi) / 2
    build_surface(look, design["surface"], S)
    lights = build_lights(look, S, centre, key_az_offset, warm_offset)
    cam, stats = frame_camera(look, objs, cam_cfg)
    stats["S"] = S
    stats["lights"] = list(lights)
    return stats


def render_to(path: str | Path) -> float:
    s = bpy.context.scene
    s.render.filepath = str(path)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t


def turn_root(objs: list[bpy.types.Object]) -> bpy.types.Object:
    root = geo.link(bpy.data.objects.new("turn_root", None))
    for o in objs:
        if o.parent is None:
            o.parent = root
    return root


def set_turn(root: bpy.types.Object, degrees: float) -> None:
    root.rotation_euler = Euler((0, 0, math.radians(degrees)))
    bpy.context.view_layer.update()
