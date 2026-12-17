"""Mug builder. Reference implementation for product builders.

Contract for every builder module in this folder:
    CAMERA = {"lens": mm, "elevation": deg, "azimuth": deg}   # optional overrides
    def build(design: dict) -> list[bpy.types.Object]          # objects in metres, resting near z=0
Use `geo` for geometry and `shaders.get(material_id, colour)` for materials.
"""
from __future__ import annotations

import math

import bpy
from mathutils import Vector

import geo
import shaders

CAMERA = {"lens": 95, "elevation": 12, "azimuth": -18}

CM = 0.01


def _radius_fn(p: dict):
    H = p["height"] * CM
    R = p["diameter"] * CM / 2
    taper, belly, prof = p["taper"], p["belly"], p["profile"]
    ribs = p["ribs"]

    def r(z: float) -> float:
        t = max(0.0, min(1.0, z / H))
        base = R
        if prof == "cylinder":
            k = 1.0
        elif prof == "tapered":
            k = 1.0
        elif prof == "belly":
            k = 0.86 + 0.14 * (0.4 + 0.6 * belly) * math.sin(math.pi * min(1.0, t * 1.05)) ** 0.8
        elif prof == "flared":
            k = 0.82 + 0.18 * t ** 2.2
        elif prof == "tulip":
            k = 0.8 + 0.16 * math.sin(math.pi * min(1.0, t * 0.85 + 0.05)) + 0.06 * max(0.0, t - 0.75) / 0.25
        else:  # faceted
            k = 1.0
        k *= 1.0 + taper * (t - 0.5) * 2 * (0.6 if prof in ("belly", "tulip") else 1.0)
        # throwing lines: irregular, strongest mid-body, never mechanical
        ph = z / (0.0062 + 0.0018 * ribs) * math.tau
        wave = 0.65 * math.sin(ph) + 0.25 * math.sin(ph * 1.73 + 0.9) + 0.1 * math.sin(ph * 0.41 + 2.1)
        rib = (ribs ** 1.5) * 0.00032 * wave * (0.25 + 0.75 * math.sin(math.pi * t) ** 0.7)
        return base * k + rib

    return r, H, R


def _profiles(p: dict):
    r, H, R = _radius_fn(p)
    wall = p["wall"] * CM
    base_t = max(0.55 * CM, wall * 1.2)
    steps = 140
    outer: list[tuple[float, float]] = []
    # foot
    rb = r(0.0)
    fr = min(0.35 * CM, rb * 0.08)
    outer.append((0.0, 0.0 if p["foot"] != "ring" else 0.25 * CM))
    if p["foot"] == "ring":
        ring_r = rb * 0.82
        outer += [(ring_r - 0.3 * CM, 0.25 * CM), (ring_r - 0.15 * CM, 0.05 * CM), (ring_r, 0.0),
                  (ring_r + 0.25 * CM, 0.0), (ring_r + 0.4 * CM, 0.04 * CM)]
        z0 = 0.35 * CM
    elif p["foot"] == "bevel":
        bev = 0.55 * CM
        outer += [(rb - bev, 0.0), (rb - bev * 0.15, bev * 0.75)]
        z0 = bev
    else:
        for i in range(7):
            a = math.pi / 2 * i / 6
            outer.append((rb - fr + math.sin(a) * fr, fr - math.cos(a) * fr))
        z0 = fr
    # outer wall up to the rim
    rim_r = wall / 2 if p["rim"] != "thin" else wall * 0.3
    top = H - rim_r
    for i in range(1, steps + 1):
        z = z0 + (top - z0) * i / steps
        outer.append((r(z), z))
    # rim: semicircle from outer to inner
    rt = r(top)
    rim: list[tuple[float, float]] = []
    if p["rim"] == "rolled":
        bead = wall * 0.85
        cx = rt - wall / 2 + bead * 0.25
        for i in range(1, 22):
            a = math.pi * i / 21
            rim.append((cx + math.cos(a) * bead * 0.75 + bead * 0.0, top + math.sin(a) * bead * 0.9))
        inner_top = (rt - wall, top)
    else:
        thick = wall if p["rim"] == "plain" else wall * 0.6
        cx = rt - thick / 2
        for i in range(1, 22):
            a = math.pi * i / 21
            rim.append((cx + math.cos(a) * thick / 2, top + math.sin(a) * rim_r))
        inner_top = (rt - thick, top)
    split = len(rim) // 2
    outer += rim[:split]
    inner = rim[split:]
    # inner wall down to the floor
    for i in range(1, steps + 1):
        z = top - (top - base_t) * i / steps
        wz = wall if p["rim"] != "thin" else wall * (0.6 + 0.4 * (1 - (z - base_t) / (top - base_t)))
        ri = r(z) - wz
        if i == 1:
            ri = min(ri, inner_top[0])
        inner.append((ri, z))
    # floor with fillet
    rf = inner[-1][0]
    f = min(0.6 * CM, rf * 0.3)
    inner[-1] = (rf, base_t + f)
    for i in range(1, 7):
        a = math.pi / 2 * i / 6
        inner.append((rf - f + math.cos(a) * f, base_t + f - math.sin(a) * f))
    inner.append((0.0, base_t))
    return outer, inner, r, H, wall


def _handle_path(p: dict, r, H: float):
    kind = p["handle"]
    size = p["handle_size"]
    span = H * (0.35 + 0.4 * size)
    z_hi = H * 0.86 if kind != "ear" else H * 0.82
    z_lo = z_hi - span if kind != "ear" else z_hi - span * 0.6
    reach = (2.2 + 2.6 * size) * CM
    sink = 0.25 * CM
    a = (r(z_hi) - sink, z_hi)
    b = (r(z_lo) - sink, z_lo)
    if kind == "loop":
        pts = [a, (a[0] + reach * 0.55, z_hi + 0.25 * CM), (a[0] + reach, z_hi - span * 0.3),
               (b[0] + reach * 0.85, z_lo + span * 0.18), (b[0] + reach * 0.35, z_lo - 0.1 * CM), b]
        smooth = True
    elif kind == "ear":
        pts = [a, (a[0] + reach * 0.7, z_hi + 0.2 * CM), (a[0] + reach * 0.85, (z_hi + z_lo) / 2),
               (b[0] + reach * 0.4, z_lo - 0.05 * CM), b]
        smooth = True
    elif kind == "d":
        pts = [a, (a[0] + reach * 0.75, z_hi), (a[0] + reach, z_hi - span * 0.18),
               (b[0] + reach, z_lo + span * 0.18), (b[0] + reach * 0.75, z_lo), b]
        smooth = True
    elif kind == "angular":
        pts = [a, (a[0] + reach, z_hi), (b[0] + reach, z_lo), b]
        smooth = False
    else:  # ring
        return None
    return [(x, 0.0, z) for x, z in pts], smooth


def build(design: dict) -> list[bpy.types.Object]:
    p = design["params"]
    outer_prof, inner_prof, r, H, wall = _profiles(p)
    facets = int(p["facets"]) if p["profile"] == "faceted" else 0

    glaze = shaders.get(p["glaze"], p["glaze_color"] if p["glaze"] != "raw_clay" else p["clay"])
    inner_glaze = shaders.get(p["glaze"] if p["glaze"] != "raw_clay" else "raw_clay",
                              p["inner_color"] if p["glaze"] != "raw_clay" else p["clay"])
    clay = shaders.get("raw_clay", p["clay"])

    body = geo.lathe("mug_outer", outer_prof, segments=160, facets=facets)
    inner = geo.lathe("mug_inner", inner_prof, segments=160, facets=facets)
    geo.smooth(body, 35 if facets else None)
    geo.smooth(inner, 35 if facets else None)
    geo.assign(inner, inner_glaze)

    if p["dip"]:
        geo.assign(body, glaze, clay)
        line = H * p["dip_height"]
        for poly in body.data.polygons:
            c = poly.center
            ang = math.atan2(c.y, c.x)
            wob = 0.18 * CM * math.sin(ang * 3 + 1.3) + 0.08 * CM * math.sin(ang * 7)
            poly.material_index = 1 if c.z < line + wob else 0
    else:
        geo.assign(body, glaze)

    objs = [body, inner]
    th = p["handle_thick"] * CM
    hp = _handle_path(p, r, H)
    if hp is None:
        z = H * (0.45 + 0.2 * p["handle_size"])
        ring_r = (1.4 + 1.6 * p["handle_size"]) * CM
        handle = geo.torus("handle", ring_r, th / 2, 96, 24, (0.85, 1.25))
        handle.rotation_euler = (math.pi / 2, 0, 0)
        handle.location = (r(z) + ring_r - 0.15 * CM, 0, z)
    else:
        pts, smooth_path = hp
        handle = geo.sweep("handle", pts, th / 2, profile_scale=(0.8, 1.35), smooth_path=smooth_path)
        if not smooth_path:
            geo.bevel(handle, th * 0.18, 3)
    geo.smooth(handle)
    hm = glaze
    if p["dip"] and handle.location.z + 0.0 < H * p["dip_height"]:
        hm = clay
    geo.assign(handle, hm)
    objs.append(handle)
    return objs
