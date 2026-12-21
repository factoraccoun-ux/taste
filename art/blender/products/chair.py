"""Chair builder: dining chairs, stools, lounge chairs, armchairs and slipper chairs.

Everything is built in world coordinates (metres, resting on z = 0, front toward -Y), so
procedural textures that use Object coordinates line up across parts. Wood pieces pick a
grain axis from their dominant direction. Upholstery is a dense rounded box deformed into a
crowned, slightly sagging cushion with corner creases, seams and piping that follow it.
"""
from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

import geo
import shaders
from taste_engine.materials import MATERIALS
from taste_engine.palette import linear_rgb

CAMERA = {"lens": 55, "elevation": 13, "azimuth": -32}

CM = 0.01
WOODS = {"oak", "walnut", "ash", "ebonised", "cherry"}
METALS = {"steel_brushed", "steel_polished", "blackened_steel", "brass_aged", "brass_polished", "bronze",
          "aluminium_anodised"}


def _ss(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------ materials

_wood_cache: dict[tuple, bpy.types.Material] = {}

# species look: (ring scale, ring contrast, pore strength, figure distortion, coat roughness)
_SPECIES = {
    "oak": (70, 0.42, 0.55, 0.9, 0.42),
    "ash": (60, 0.38, 0.45, 0.7, 0.45),
    "walnut": (85, 0.45, 0.3, 1.3, 0.34),
    "cherry": (95, 0.28, 0.12, 0.8, 0.3),
    "ebonised": (70, 0.15, 0.5, 0.9, 0.4),
}


def wood_mat(mid: str, axis: str = "z", var: int = 0) -> bpy.types.Material:
    key = (mid, axis, var)
    if key in _wood_cache and _wood_cache[key].name in bpy.data.materials:
        return _wood_cache[key]
    m = MATERIALS[mid]
    ring_scale, contrast, pores, distort, rough = _SPECIES.get(mid, _SPECIES["oak"])
    mat = bpy.data.materials.new(f"wood:{mid}:{axis}:{var}")
    nb = shaders.NB(mat)
    base = shaders.rgba(m.base_color)
    rot = {"z": (0, 0, 0), "x": (0, -math.pi / 2, 0), "y": (math.pi / 2, 0, 0)}[axis]
    m1 = nb.n("ShaderNodeMapping", -1500, 0)
    m1.inputs["Rotation"].default_value = rot
    nb.link(nb.coord(), "Object", m1, "Vector")
    # wavy figure: low-frequency noise added to the coordinate
    fig = nb.n("ShaderNodeTexNoise", -1500, -300)
    fig.inputs["Scale"].default_value = 3.0
    fig.inputs["Detail"].default_value = 2.0
    nb.link(m1, "Vector", fig, "Vector")
    figv = nb.n("ShaderNodeVectorMath", -1300, -300, operation="SCALE")
    figv.inputs["Scale"].default_value = 0.012 * distort
    nb.link(fig, "Color", figv, 0)
    add = nb.n("ShaderNodeVectorMath", -1250, 0, operation="ADD")
    nb.link(m1, "Vector", add, 0)
    nb.link(figv, "Vector", add, 1)
    rng = random.Random(hash((mid, var)) & 0xFFFF)
    m2 = nb.n("ShaderNodeMapping", -1100, 0)
    m2.inputs["Location"].default_value = (0.11 + 0.09 * rng.random(), -0.06 - 0.08 * rng.random(), 0.0)
    m2.inputs["Scale"].default_value = (1.0, 1.0, 0.035)
    nb.link(add, "Vector", m2, "Vector")
    wave = nb.n("ShaderNodeTexWave", -900, 0)
    wave.wave_type = "RINGS"
    wave.rings_direction = "SPHERICAL"
    wave.wave_profile = "SAW"
    wave.inputs["Scale"].default_value = ring_scale
    wave.inputs["Distortion"].default_value = 1.5
    wave.inputs["Detail"].default_value = 2.0
    wave.inputs["Detail Scale"].default_value = 1.0
    nb.link(m2, "Vector", wave, "Vector")
    light = tuple(min(1, c * (1 + contrast * 0.45)) for c in base[:3]) + (1,)
    dark = tuple(c * (1 - contrast) for c in base[:3]) + (1,)
    rr = nb.ramp(wave, "Fac", [(0.0, light), (0.55, base), (0.9, dark), (1.0, light)], x=-650, y=0)
    # pores: fine streaks along the grain
    m3 = nb.n("ShaderNodeMapping", -1100, -500)
    m3.inputs["Scale"].default_value = (1.0, 1.0, 0.025)
    nb.link(m1, "Vector", m3, "Vector")
    pz = nb.n("ShaderNodeTexNoise", -900, -500)
    pz.inputs["Scale"].default_value = 900.0
    pz.inputs["Detail"].default_value = 3.0
    nb.link(m3, "Vector", pz, "Vector")
    pm = nb.maprange(pz, "Fac", 0.58, 0.72, 0.0, 1.0, x=-650, y=-500)
    # board-to-board tone drift
    tone = nb.noise(2.5, 2, 0.5, x=-900, y=300)
    tm = nb.maprange(tone, "Fac", 0.3, 0.7, 0.9, 1.1, x=-650, y=300)
    mixp = nb.n("ShaderNodeMix", -350, 0)
    mixp.data_type = "RGBA"
    mixp.blend_type = "MULTIPLY"
    nb.link(pm, "Result", mixp, 0)
    mixp.inputs[0].default_value = 0.0
    nb.link(rr, "Color", mixp, 6)
    mixp.inputs[7].default_value = tuple(1 - pores * 0.55 for _ in range(3)) + (1,)
    fac = nb.n("ShaderNodeMath", -500, -300, operation="MULTIPLY")
    nb.link(pm, "Result", fac, 0)
    fac.inputs[1].default_value = 1.0
    nb.link(fac, "Value", mixp, 0)
    mixt = nb.n("ShaderNodeMix", -150, 0)
    mixt.data_type = "RGBA"
    mixt.blend_type = "MULTIPLY"
    mixt.inputs[0].default_value = 1.0
    nb.link(mixp, 2, mixt, 6)
    ctm = nb.n("ShaderNodeCombineColor", -350, 300)
    for ch in ("Red", "Green", "Blue"):
        nb.link(tm, "Result", ctm, ch)
    nb.link(ctm, "Color", mixt, 7)
    nb.link(mixt, 2, nb.bsdf, "Base Color")
    nb.set(Roughness=rough + 0.15, **{"Coat Weight": 0.35, "Coat Roughness": rough * 0.6,
                                      "Specular IOR Level": 0.4})
    rmr = nb.maprange(pz, "Fac", 0.5, 0.75, rough + 0.05, rough + 0.3, x=-300, y=-300)
    nb.link(rmr, "Result", nb.bsdf, "Roughness")
    bsum = nb.n("ShaderNodeMath", -350, -650, operation="ADD")
    nb.link(pm, "Result", bsum, 0)
    nb.link(wave, "Fac", bsum, 1)
    nb.bump(bsum, "Value", 0.06, 0.0004)
    _wood_cache[key] = mat
    return mat


def axis_of(v: Vector) -> str:
    a = [abs(v.x), abs(v.y), abs(v.z)]
    return "xyz"[a.index(max(a))]


class Mats:
    def __init__(self, p: dict):
        self.p = p
        self.frame_id = p["frame"]
        self.metal = p["frame"] in METALS
        self.wood_frame = p["frame"] in WOODS
        self.cover = shaders.get(p["cover"], p["cover_color"])
        pip_col = p["accent_color"] if p["piping"] == "contrast" else p["cover_color"]
        self.piping = shaders.get(p["cover"], pip_col)
        self.button = shaders.get(p["cover"], p["accent_color"] if p["tufting"] == "buttons" and p["piping"] == "contrast"
                                  else p["cover_color"])
        self.glide = shaders.get("rubber", "graphite")

    def frame(self, axis: str = "z", var: int = 0) -> bpy.types.Material:
        if self.wood_frame:
            return wood_mat(self.frame_id, axis, var)
        return shaders.get(self.frame_id, self.p["frame_color"])

    def seat(self, axis: str = "x", var: int = 0) -> bpy.types.Material:
        """Bare seat boards, slats and shells."""
        if self.metal:
            return wood_mat(self.p["wood"], axis, var)
        return self.frame(axis, var)


# ------------------------------------------------------------------------------------ geometry

def rrect(w: float, h: float, r: float, n: int = 6) -> list[tuple[float, float]]:
    """Rounded rectangle centred on 0, counter-clockwise, with support points beside each corner."""
    r = max(0.0003, min(r, w / 2 - 1e-5, h / 2 - 1e-5))
    hw, hh = w / 2, h / 2
    pts = []
    corners = [(hw - r, hh - r, 0), (-hw + r, hh - r, 90), (-hw + r, -hh + r, 180), (hw - r, -hh + r, 270)]
    sup = min(r * 0.35, 0.002)
    for cx, cy, a0 in corners:
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        # support point just past the corner on the next straight side
        a = math.radians(a0 + 90)
        dx, dy = -math.sin(a), math.cos(a)
        ex, ey = cx + math.cos(a) * r, cy + math.sin(a) * r
        pts.append((ex + dx * sup, ey + dy * sup))
    # add support before each corner (i.e. rotate list so supports are symmetric)
    out = []
    for i, p in enumerate(pts):
        out.append(p)
    return out


def circle(r: float, n: int = 28) -> list[tuple[float, float]]:
    return [(math.cos(math.tau * i / n) * r, math.sin(math.tau * i / n) * r) for i in range(n)]


def fillet(points: list[Vector], radius: float, n: int = 8, closed: bool = False) -> list[Vector]:
    """Polyline with circular-ish fillets at the inner corners."""
    pts = [Vector(p) for p in points]
    out: list[Vector] = []
    m = len(pts)
    for i in range(m):
        if not closed and (i == 0 or i == m - 1):
            out.append(pts[i])
            continue
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % m]
        d1, d2 = (a - b), (c - b)
        l1, l2 = d1.length, d2.length
        if l1 < 1e-6 or l2 < 1e-6:
            out.append(b)
            continue
        ang = d1.angle(d2)
        if ang > math.radians(175):
            out.append(b)
            continue
        t = min(radius / math.tan(ang / 2), l1 * 0.48, l2 * 0.48)
        p0 = b + d1.normalized() * t
        p1 = b + d2.normalized() * t
        for k in range(n + 1):
            s = k / n
            # quadratic bezier approximates the arc
            q = (1 - s) ** 2 * p0 + 2 * (1 - s) * s * b + s * s * p1
            out.append(q)
    return out


def densify(points: list[Vector], step: float) -> list[Vector]:
    out = [Vector(points[0])]
    for a, b in zip(points, points[1:]):
        a, b = Vector(a), Vector(b)
        n = max(1, int((b - a).length / step))
        for k in range(1, n + 1):
            out.append(a.lerp(b, k / n))
    return out


def loft(name: str, path: list, section, up=(0, 0, 1), closed: bool = False, caps: bool = True,
         round_ends: float = 0.0) -> bpy.types.Object:
    """Sweep a 2D section along a path with parallel-transport frames.

    `section(t) -> [(s, u), ...]` gives the cross-section at path parameter t (0..1), all with the
    same point count. s runs along the frame's side vector, u along its normal (starting near `up`).
    `round_ends` adds quarter-round rings at open ends.
    """
    P = [Vector(p) for p in path]
    n = len(P)
    # cumulative length
    L = [0.0]
    for a, b in zip(P, P[1:]):
        L.append(L[-1] + (b - a).length)
    tot = L[-1] or 1.0
    T = []
    for i in range(n):
        if closed:
            t = P[(i + 1) % n] - P[i - 1]
        else:
            t = P[min(n - 1, i + 1)] - P[max(0, i - 1)]
        T.append(t.normalized())
    upv = Vector(up)
    N0 = upv - upv.dot(T[0]) * T[0]
    if N0.length < 1e-4:
        alt = Vector((0, 1, 0)) if abs(T[0].y) < 0.9 else Vector((1, 0, 0))
        N0 = alt - alt.dot(T[0]) * T[0]
    N = [N0.normalized()]
    for i in range(1, n):
        q = T[i - 1].rotation_difference(T[i])
        v = q @ N[-1]
        v = (v - v.dot(T[i]) * T[i]).normalized()
        N.append(v)
    rings_spec = []  # (point, T, N, section pts)
    for i in range(n):
        rings_spec.append((P[i], T[i], N[i], section(L[i] / tot), 1.0))
    if round_ends > 0 and not closed:
        steps = 5
        pre, post = [], []
        for k in range(1, steps + 1):
            a = math.pi / 2 * k / steps
            back = round_ends * math.sin(a)
            shrink = round_ends * (1 - math.cos(a))
            sec0 = section(0.0)
            sec1 = section(1.0)
            pre.insert(0, (P[0] - T[0] * back, T[0], N[0], _shrink(sec0, shrink), 1.0))
            post.append((P[-1] + T[-1] * back, T[-1], N[-1], _shrink(sec1, shrink), 1.0))
        rings_spec = pre + rings_spec + post
    bm = bmesh.new()
    rings = []
    for p, t, nn, sec, _ in rings_spec:
        side = t.cross(nn).normalized()
        rings.append([bm.verts.new(p + side * s + nn * u) for s, u in sec])
    m = len(rings[0])
    pairs = list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if closed else [])
    for a, b in pairs:
        for j in range(m):
            bm.faces.new((a[j], a[(j + 1) % m], b[(j + 1) % m], b[j]))
    if caps and not closed:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            c = sum((v.co for v in ring), Vector()) / m
            cv = bm.verts.new(c)
            for j in range(m):
                f = (ring[j], ring[(j + 1) % m], cv)
                bm.faces.new(f if not rev else f[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = geo.mesh_object(name, bm)
    geo.smooth(obj)
    return obj


def _shrink(sec, d):
    out = []
    for s, u in sec:
        l = math.hypot(s, u)
        k = max(0.05, (l - d) / l) if l > 1e-9 else 1.0
        out.append((s * k, u * k))
    return out


def _axis_coords(h: float, r: float, nb: int, nm: int) -> list[float]:
    inner = h - r
    band = [inner + r * math.tan(math.radians(45 * i / nb)) for i in range(nb + 1)]
    if inner < 1e-5:
        return [-b for b in reversed(band)] + band[1:]
    mid = [-inner + 2 * inner * i / nm for i in range(nm + 1)]
    return [-b for b in reversed(band)] + mid[1:-1] + band


class Soft:
    """A soft rounded box in local coordinates (X width, Y depth/height, Z thickness = outer face +Z).

    All shaping is a function of the local point, so seams, piping and buttons can follow the surface.
    """

    def __init__(self, size, r, crown=0.0, bulge=0.0, sag=0.0, wrinkle=0.0, seed=0, bend=0.0, arch=0.0,
                 taper=0.0, channels=0, buttons=0, tuft_depth=0.012, lumps=0.0, crown_bottom=0.0, res=1.0):
        self.hx, self.hy, self.hz = size[0] / 2, size[1] / 2, size[2] / 2
        self.r = max(0.0015, min(r, self.hx * 0.98, self.hy * 0.98, self.hz * 0.98))
        self.crown, self.bulge, self.sag, self.wrinkle = crown, bulge, sag, wrinkle
        self.bend, self.arch, self.taper = bend, arch, taper
        self.channels, self.buttons, self.tuft_depth = channels, buttons, tuft_depth
        self.lumps, self.crown_bottom = lumps, crown_bottom
        self.res = res
        rng = random.Random(seed)
        self.ph = [rng.uniform(0, math.tau) for _ in range(16)]
        self.button_pts: list[tuple[float, float]] = []
        if buttons:
            rows = buttons
            cols = max(2, round(rows * self.hx / max(1e-3, self.hy)))
            for j in range(rows):
                vv = -0.78 + 1.56 * (j + 0.5) / rows
                off = 0.5 if j % 2 else 0.0
                for i in range(cols + (1 if j % 2 == 0 else 0)):
                    uu = -0.8 + 1.6 * (i + off) / cols
                    if abs(uu) <= 0.82:
                        self.button_pts.append((uu, vv))

    # ---- shape
    def base_point(self, x: float, y: float, z: float) -> tuple[Vector, Vector]:
        ix, iy, iz = self.hx - self.r, self.hy - self.r, self.hz - self.r
        q = Vector((max(-ix, min(ix, x)), max(-iy, min(iy, y)), max(-iz, min(iz, z))))
        n = Vector((x, y, z)) - q
        if n.length < 1e-9:
            n = Vector((0, 0, 1))
        n.normalize()
        return q + n * self.r, n

    def deform(self, p: Vector, n: Vector) -> Vector:
        hx, hy, hz = self.hx, self.hy, self.hz
        u, v, w = p.x / hx, p.y / hy, p.z / hz
        fu, fv = max(0.0, 1 - u * u), max(0.0, 1 - v * v)
        top = _ss(-0.3, 1.0, w)
        bot = _ss(-0.3, 1.0, -w)
        d = Vector(p)
        dz = self.crown * (fu ** 0.85) * (fv ** 0.85) * top
        dz -= self.crown_bottom * (fu ** 0.85) * (fv ** 0.85) * bot
        dz -= self.sag * math.exp(-(u * u / 0.35 + (v + 0.15) ** 2 / 0.45)) * top
        side = (1 - min(1.0, w * w))
        d.x += self.bulge * hz * side * n.x * fv ** 0.5
        d.y += self.bulge * hz * side * n.y * fu ** 0.5
        disp = 0.0
        if self.wrinkle > 0:
            # creases fanning from the corners, strongest on the faces near the corner
            for k, (su, sv) in enumerate(((1, 1), (-1, 1), (1, -1), (-1, -1))):
                dx = (u - su * 0.97) * hx
                dy = (v - sv * 0.97) * hy
                dist = math.hypot(dx, dy)
                th = math.atan2(dy * sv, dx * su)
                fall = math.exp(-dist / 0.07) * (1 - math.exp(-(dist / 0.012) ** 2))
                disp += self.wrinkle * fall * math.sin(13 * th + self.ph[k]) * (0.4 + 0.6 * top)
            # gentle lengthwise creases on the faces
            disp += self.wrinkle * 0.35 * math.sin(u * 7.0 + self.ph[5]) * math.sin(v * 5.0 + self.ph[6]) * top
        if self.lumps > 0:
            disp += self.lumps * (math.sin(u * 2.3 + self.ph[7]) * math.sin(v * 1.9 + self.ph[8])
                                  + 0.5 * math.sin(u * 4.1 + self.ph[9]) * math.sin(v * 3.7 + self.ph[10]))
        if self.channels and top > 0:
            nc = self.channels
            g = 0.0
            for i in range(1, nc):
                uc = -1 + 2 * i / nc
                g += math.exp(-(((u - uc) * hx) / 0.006) ** 2)
            fade = _ss(0.0, 0.25, fv)
            dz -= self.tuft_depth * min(1.0, g) * fade * top
            # each channel puffs a little
            dz += self.tuft_depth * 0.35 * (math.sin(math.pi * ((u + 1) / 2 * nc)) ** 2) * fade * top
        if self.button_pts and top > 0:
            g = 0.0
            for bu, bv in self.button_pts:
                dd = math.hypot((u - bu) * hx, (v - bv) * hy)
                g = max(g, math.exp(-(dd / 0.022) ** 2))
            # pleats between neighbouring buttons
            pl = 0.0
            for a in self.button_pts:
                for b in self.button_pts:
                    if b <= a:
                        continue
                    ax, ay, bx, by = a[0] * hx, a[1] * hy, b[0] * hx, b[1] * hy
                    seg = math.hypot(bx - ax, by - ay)
                    if seg > 0.24 or abs(by - ay) < 1e-4:
                        continue
                    px, py = u * hx, v * hy
                    t = max(0.0, min(1.0, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / (seg * seg)))
                    dd = math.hypot(px - (ax + t * (bx - ax)), py - (ay + t * (by - ay)))
                    pl = max(pl, math.exp(-(dd / 0.006) ** 2) * math.sin(math.pi * t) ** 0.5)
            dz -= self.tuft_depth * (g + 0.35 * pl) * top
            dz += self.tuft_depth * 0.45 * top * fu * fv
        d.z += dz
        d += n * disp
        # global shaping
        if self.arch:
            d.y += self.arch * fu * _ss(0.2, 1.0, v)
        if self.taper:
            d.x *= 1 - self.taper * (v + 1) / 2
        if self.bend:
            d.z += self.bend * (d.x ** 2)
        return d

    def point(self, x, y, z) -> tuple[Vector, Vector]:
        p, n = self.base_point(x, y, z)
        return self.deform(p, n), n

    # ---- mesh
    def mesh(self, name: str) -> bpy.types.Object:
        res = self.res
        nbn = max(4, int(7 * res))
        def nmid(h):
            return max(2, int(res * (2 * (h - self.r)) / 0.012))
        dense = 1.6 if (self.channels or self.buttons) else 1.0
        cx = _axis_coords(self.hx, self.r, nbn, int(nmid(self.hx) * dense))
        cy = _axis_coords(self.hy, self.r, nbn, int(nmid(self.hy) * dense))
        cz = _axis_coords(self.hz, self.r, nbn, nmid(self.hz))
        C = [cx, cy, cz]
        H = [self.hx, self.hy, self.hz]
        bm = bmesh.new()
        cache: dict[tuple, bmesh.types.BMVert] = {}

        def vert(x, y, z):
            k = (round(x, 7), round(y, 7), round(z, 7))
            v = cache.get(k)
            if v is None:
                p, n = self.point(x, y, z)
                v = bm.verts.new(p)
                cache[k] = v
            return v

        for a in range(3):
            b, c = [i for i in range(3) if i != a]
            for s in (-1, 1):
                grid = []
                for vb in C[b]:
                    row = []
                    for vc in C[c]:
                        co = [0.0, 0.0, 0.0]
                        co[a] = s * H[a]
                        co[b] = vb
                        co[c] = vc
                        row.append(vert(*co))
                    grid.append(row)
                for i in range(len(C[b]) - 1):
                    for j in range(len(C[c]) - 1):
                        try:
                            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
                        except ValueError:
                            pass
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        obj = geo.mesh_object(name, bm)
        geo.smooth(obj)
        return obj

    def seam(self, top: bool = True, step: float = 0.006, at: float = 45.0) -> list[Vector]:
        """Closed seam loop around the box where the face meets the sides (angle `at` from horizontal)."""
        ix, iy = self.hx - self.r, self.hy - self.r
        iz = self.hz - self.r
        a = math.radians(at)
        hz = math.sin(a) * (1 if top else -1)
        hr = math.cos(a)
        pts: list[Vector] = []

        def add(qx, qy, dx, dy):
            q = Vector((qx, qy, iz if top else -iz))
            n = Vector((dx * hr, dy * hr, hz))
            p = q + n * self.r
            pts.append(self.deform(p, n) + n * 0.0)

        corners = [(ix, iy, 0), (-ix, iy, 90), (-ix, -iy, 180), (ix, -iy, 270)]
        for k, (cx, cy, a0) in enumerate(corners):
            for i in range(7):
                ang = math.radians(a0 + 90 * i / 6)
                add(cx, cy, math.cos(ang), math.sin(ang))
            nx_, ny_ = corners[(k + 1) % 4][:2]
            ang = math.radians(a0 + 90)
            dx, dy = math.cos(ang), math.sin(ang)
            seg = math.hypot(nx_ - cx, ny_ - cy)
            ns = max(1, int(seg / step))
            for i in range(1, ns):
                t = i / ns
                add(cx + (nx_ - cx) * t, cy + (ny_ - cy) * t, dx, dy)
        return pts


def place_local(objs: list[bpy.types.Object], M: Matrix) -> None:
    for o in objs:
        o.matrix_world = M @ o.matrix_world


def piping(name: str, pts: list[Vector], radius: float) -> bpy.types.Object:
    return loft(name, pts + [], lambda t: circle(radius, 10), closed=True, caps=False)


def soft_part(name: str, soft: Soft, M: Matrix, mats: Mats, pipe: str, seams=("top",), pipe_r: float = 0.0035,
              cover: bpy.types.Material | None = None) -> list[bpy.types.Object]:
    out = [soft.mesh(name)]
    geo.assign(out[0], cover or mats.cover)
    if pipe != "none":
        for s in seams:
            pp = piping(name + "_pipe_" + s, soft.seam(top=(s == "top")), pipe_r)
            geo.assign(pp, mats.piping)
            out.append(pp)
    else:
        # a sewn seam still shows as a small welt line
        for s in seams:
            pp = piping(name + "_seam_" + s, soft.seam(top=(s == "top")), 0.0011)
            geo.assign(pp, cover or mats.cover)
            out.append(pp)
    for bu, bv in soft.button_pts:
        x, y = bu * soft.hx, bv * soft.hy
        p, n = soft.point(x, y, soft.hz)
        b = geo.lathe(name + "_btn", [(0.0, 0.006), (0.006, 0.0055), (0.0085, 0.003), (0.009, 0.0), (0.0, -0.001)],
                      segments=20)
        b.location = p - Vector((0, 0, soft.tuft_depth * 0.6))
        geo.smooth(b)
        geo.assign(b, mats.button)
        out.append(b)
    place_local(out, M)
    return out


def frame_matrix(origin, ex, ey, ez) -> Matrix:
    ex, ey, ez = Vector(ex).normalized(), Vector(ey).normalized(), Vector(ez).normalized()
    M = Matrix((
        (ex.x, ey.x, ez.x, origin[0]),
        (ex.y, ey.y, ez.y, origin[1]),
        (ex.z, ey.z, ez.z, origin[2]),
        (0, 0, 0, 1)))
    return M


# ------------------------------------------------------------------------------------ members

def leg_profile(style: str, t: float) -> float:
    """Radius multiplier along a leg, t = 0 at the foot, 1 at the top."""
    if style == "tapered":
        return 0.62 + 0.38 * t ** 0.85
    if style == "splayed":
        return 0.7 + 0.3 * t
    if style == "turned":
        # foot, vase, bead, neck, bead, block
        keys = [(0.0, 0.66), (0.04, 0.7), (0.07, 0.62), (0.12, 0.62), (0.5, 0.82), (0.6, 0.9), (0.64, 0.74),
                (0.67, 1.02), (0.7, 0.76), (0.74, 0.96), (0.77, 0.98), (1.0, 1.0)]
        for (t0, r0), (t1, r1) in zip(keys, keys[1:]):
            if t <= t1:
                s = (t - t0) / max(1e-6, t1 - t0)
                s = s * s * (3 - 2 * s)
                return r0 + (r1 - r0) * s
        return 1.0
    return 1.0


def member(name: str, path: list, size: float, mat_fn, square: bool, style: str = "straight", corner: float = 0.25,
           depth: float | None = None, round_ends: float = 0.0, taper_top: float = 1.0) -> bpy.types.Object:
    """A leg, post, rail or rung. `size` is width (diameter for round); `depth` for flat sections."""
    depth = depth or size
    turned = style == "turned"
    P = [Vector(p) for p in path]
    if turned or style in ("tapered", "splayed"):
        P = densify(P, 0.012 if turned else 0.05)

    def sec(t):
        k = leg_profile(style, t) if style in ("tapered", "splayed", "turned") else 1.0
        k *= 1.0 + (taper_top - 1.0) * t
        if square and not (turned and 0.05 < t < 0.76):
            return rrect(size * k, depth * k, min(size, depth) * k * corner, 5)
        return circle(size * k / 2, 32 if turned else 28)

    if turned and square:
        # keep the point count constant: use round sections everywhere for turned legs
        def sec(t):  # noqa: F811
            k = leg_profile(style, t)
            return circle(size * k / 2, 32)
    o = loft(name, P, sec, round_ends=round_ends)
    ax = axis_of(P[-1] - P[0])
    geo.assign(o, mat_fn(ax))
    return o


def tube(name: str, path: list, radius: float, mat, closed: bool = False, fr: float = 0.06) -> bpy.types.Object:
    P = fillet([Vector(p) for p in path], fr, 10, closed=closed)
    P = densify(P, 0.03) if not closed else P
    o = loft(name, P, lambda t: circle(radius, 24), closed=closed, round_ends=radius * 0.35 if not closed else 0.0)
    geo.assign(o, mat)
    return o


# ------------------------------------------------------------------------------------ build

class Chair:
    def __init__(self, design: dict):
        self.d = design
        p = self.p = design["params"]
        self.rng = random.Random(design.get("seed", 0))
        self.mats = Mats(p)
        self.arch = p["archetype"]
        self.H = p["seat_height"] * CM
        self.W = p["seat_width"] * CM
        self.D = p["seat_depth"] * CM
        self.BH = p["back_height"] * CM
        self.BA = math.radians(p["back_angle"])
        self.R = p["roundness"]
        self.lt = p["leg_thick"] * CM
        self.c = p["cushion"] * CM
        self.soft = p["softness"]
        self.metal = self.mats.metal
        self.square = (not self.metal) and (p["leg_style"] in ("block",) or (self.R < 0.4 and p["leg_style"] != "turned"))
        self.objs: list[bpy.types.Object] = []
        self.var = 0

    # helpers
    def add(self, *objs):
        for o in objs:
            if isinstance(o, list):
                self.objs.extend(o)
            else:
                self.objs.append(o)

    def fmat(self):
        self.var = (self.var + 1) % 3
        v = self.var
        return lambda ax: self.mats.frame(ax, v)

    def tube_r(self) -> float:
        return max(0.008, min(self.lt, 0.034)) / 2

    def soft_params(self, kind: str) -> dict:
        s = self.soft
        cover = self.p["cover"]
        stiff = 0.6 if cover in ("calf_smooth", "leather_pebbled") else 1.0
        return {
            "crown": {"seat": 0.006 + 0.022 * s, "back": 0.004 + 0.014 * s, "pad": 0.003 + 0.008 * s,
                      "body": 0.002 + 0.004 * s, "arm": 0.003 + 0.01 * s}[kind] * (0.8 + 0.4 * self.R),
            "bulge": {"seat": 0.08 + 0.18 * s, "back": 0.06 + 0.14 * s, "pad": 0.05 + 0.1 * s, "body": 0.03 + 0.05 * s,
                      "arm": 0.04 + 0.08 * s}[kind],
            "sag": {"seat": 0.002 + 0.006 * s, "back": 0.0, "pad": 0.001 * s, "body": 0.0, "arm": 0.0}[kind],
            "wrinkle": (0.0006 + 0.0022 * s) * stiff * (0.5 if kind == "body" else 1.0),
            "lumps": (0.0004 + 0.0012 * s) * (0.5 if kind == "body" else 1.0),
        }

    def radius(self, thick: float, k: float = 1.0) -> float:
        return max(0.003, thick * (0.18 + 0.32 * self.R) * k)

    # ---------------------------------------------------------------- seat for frame chairs
    def round_seat(self) -> bool:
        return self.arch == "stool" and self.R > 0.55

    def seat_layers(self) -> tuple[float, float]:
        """(board thickness, cushion thickness) for frame chairs."""
        u = self.p["upholstery"]
        board = 0.038 if self.arch == "stool" else 0.03
        if u == "none":
            return board, 0.0
        if u == "seat_pad":
            return 0.022, self.c
        return 0.016, max(0.04, min(self.c, 0.1) + 0.015)

    def build_seat_frame_chair(self) -> float:
        """Seat for dining/stool/lounge frame chairs. Returns the underside height."""
        p, H, W, D = self.p, self.H, self.W, self.D
        board, cush = self.seat_layers()
        u = p["upholstery"]
        top_board = H - cush * (0.92 if u == "seat_pad" else 1.0)
        under = top_board - board
        if self.arch == "lounge":
            return self.build_lounge_seat()
        if self.round_seat():
            rad = max(W, D) / 2
            if u in ("none", "seat_pad"):
                e = min(board * 0.45, 0.004 + 0.012 * self.R)
                dish = 0.006 if u == "none" else 0.0
                prof = [(0.0, top_board - dish)]
                for i in range(1, 13):
                    rr = (rad - e) * i / 12
                    prof.append((rr, top_board - dish * (1 - (rr / rad) ** 2) ** 1.5))
                for i in range(1, 9):
                    a = math.pi / 2 * i / 8
                    prof.append((rad - e + math.sin(a) * e, top_board - e + math.cos(a) * e))
                prof.append((rad - e * 0.4, under + e * 0.3))
                prof += [(rad - e - 0.004, under), (0.0, under)]
                o = geo.lathe("seat", prof, segments=96)
                geo.smooth(o)
                geo.assign(o, self.mats.seat("x", 0))
                self.add(o)
                if u == "seat_pad":
                    self.add(self.disc_cushion("pad", rad - 0.012, cush, top_board))
            else:
                self.add(self.disc_cushion("seat", rad, cush, H - cush, piping=True))
                o = geo.lathe("seat_base", [(0.0, under + board), (rad * 0.94, under + board), (rad * 0.94, under),
                                             (0.0, under)], segments=64)
                geo.assign(o, self.mats.seat("x", 0))
                self.add(o)
            return under
        # rectangular seat
        if u in ("none", "seat_pad"):
            bw, bd = W, D
            s = Soft((bw, bd, board), self.radius(board, 1.3) if u == "none" else self.radius(board),
                     crown=-0.006 if u == "none" else 0.0, crown_bottom=0.0, res=0.8, seed=1)
            s.arch = 0.0
            o = s.mesh("seat")
            o.location = (0, 0, under + board / 2)
            # the front corners of a saddle seat are eased; taper the back slightly
            geo.assign(o, self.mats.seat("x", 0))
            self.add(o)
            if u == "seat_pad":
                sp = self.soft_params("pad")
                pad = Soft((W - 0.025, D - 0.03, cush), self.radius(cush, 1.6), seed=2, **sp)
                self.add(soft_part("pad", pad, Matrix.Translation((0, -0.005, top_board + cush / 2 - 0.001)),
                                   self.mats, p["piping"], seams=("top",)))
        else:
            sp = self.soft_params("seat")
            st = Soft((W + 0.004, D + 0.004, cush), self.radius(cush, 1.1), seed=3, **sp)
            self.add(soft_part("seat", st, Matrix.Translation((0, 0, H - cush / 2)), self.mats, p["piping"],
                               seams=("top",)))
        return under

    def disc_cushion(self, name: str, rad: float, h: float, z0: float, piping: bool = False):
        s = self.soft
        e = min(h * 0.48, 0.012 + 0.02 * self.R)
        crown = (0.004 + 0.016 * s)
        prof = [(0.0, z0)]
        prof += [(rad - e, z0)]
        for i in range(1, 9):
            a = math.pi / 2 * i / 8
            prof.append((rad - e + math.sin(a) * e, z0 + e - math.cos(a) * e))
        prof.append((rad + 0.002, z0 + h / 2))
        for i in range(0, 9):
            a = math.pi / 2 * i / 8
            prof.append((rad - e + math.cos(a) * e, z0 + h - e + math.sin(a) * e))
        for i in range(1, 16):
            rr = (rad - e) * (1 - i / 15)
            prof.append((rr, z0 + h + crown * (1 - (rr / rad) ** 2) ** 1.2))
        o = geo.lathe(name, prof, segments=128)
        # creases toward the rim
        rng = random.Random(7)
        ph = [rng.uniform(0, 6.28) for _ in range(4)]
        for v in o.data.vertices:
            r = math.hypot(v.co.x, v.co.y)
            if r < 1e-6:
                continue
            a = math.atan2(v.co.y, v.co.x)
            f = _ss(rad * 0.55, rad, r)
            amp = (0.0005 + 0.0018 * s) * f
            v.co.z += amp * math.sin(a * 11 + ph[0]) * (0.6 + 0.4 * math.sin(a * 3 + ph[1]))
        geo.smooth(o)
        geo.assign(o, self.mats.cover)
        out = [o]
        if piping and self.p["piping"] != "none":
            pts = [Vector((math.cos(t) * (rad - e * 0.25), math.sin(t) * (rad - e * 0.25), z0 + h - e * 0.25))
                   for t in [math.tau * i / 160 for i in range(160)]]
            pp = loft(name + "_pipe", pts, lambda t: circle(0.0035, 10), closed=True, caps=False)
            geo.assign(pp, self.mats.piping)
            out.append(pp)
        return out

    # ---------------------------------------------------------------- legs for frame chairs
    def leg_points(self, under: float):
        """(top, foot) points for each leg."""
        p, W, D = self.p, self.W, self.D
        lt = self.lt if not self.metal else self.tube_r() * 2
        style = p["leg_style"]
        if self.round_seat() or (self.arch == "stool" and p["leg_count"] == 3):
            rad = max(W, D) / 2
            n = p["leg_count"]
            ring = rad * (0.62 if style == "splayed" else 0.72)
            splay = math.radians(9 if style == "splayed" else 3)
            out = []
            for i in range(n):
                a = math.pi / 2 + math.tau * (i + 0.5) / n if n == 4 else -math.pi / 2 + math.tau * i / n + math.pi
                d = Vector((math.cos(a), math.sin(a), 0))
                top = d * ring + Vector((0, 0, under))
                foot = d * (ring + math.tan(splay) * under)
                out.append((top, foot))
            return out
        inset = lt / 2 + (0.012 if self.arch != "stool" else 0.01)
        if style == "splayed":
            inset = max(inset, 0.05)
        out = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                top = Vector((sx * (W / 2 - inset), sy * (D / 2 - inset), under))
                if style == "splayed":
                    s = math.tan(math.radians(9 if self.arch == "stool" else 7)) * under
                    foot = Vector((top.x + sx * s, top.y + sy * s * (1.25 if sy > 0 else 0.8), 0))
                elif sy > 0 and self.arch != "stool" and p["back_shape"] in ("spindle", "ladder", "rail"):
                    foot = Vector((top.x, top.y + 0.025, 0))
                else:
                    foot = Vector((top.x, top.y, 0))
                out.append((top, foot))
        return out

    def build_frame_legs(self, under: float, posts: bool) -> dict:
        """Legs, aprons and stretchers. Returns info about rear posts for the back."""
        p = self.p
        style = p["leg_style"]
        info = {"post_tops": []}
        if style == "sled":
            return self.build_sled(under)
        lp = self.leg_points(under)
        metal = self.metal
        lt = self.lt
        r_t = self.tube_r()
        for i, (top, foot) in enumerate(lp):
            rear = top.y > 0 and len(lp) == 4 and not self.round_seat() and not (self.arch == "stool" and p["leg_count"] == 3)
            if rear and posts:
                # rear leg continues up as a back post
                tip = Vector((top.x * 0.97, top.y + math.tan(self.BA) * (self.H + self.BH - under) * 0.95,
                              self.H + self.BH))
                if p["back_shape"] == "rail" and self.R > 0.55:
                    tip.z -= 0.02
                path = [foot, top, tip]
                if metal:
                    o = tube(f"post{i}", path, r_t, self.mats.frame(), fr=0.08)
                else:
                    P = fillet(path, 0.12, 10)
                    P = densify(P, 0.03)
                    o = member(f"post{i}", P, lt, self.fmat(), self.square, "straight", corner=0.28,
                               round_ends=0.0, taper_top=0.82 if style in ("tapered", "turned", "splayed") else 0.92)
                info["post_tops"].append(tip)
                self.add(o)
                continue
            if metal:
                k = 0.75 if style == "tapered" else 1.0
                if style == "tapered":
                    o = member(f"leg{i}", [foot, top], r_t * 2, lambda ax: self.mats.frame(), False, "tapered")
                else:
                    o = tube(f"leg{i}", [foot, top], r_t * k, self.mats.frame())
            else:
                o = member(f"leg{i}", [foot, top + Vector((0, 0, 0.004))], lt, self.fmat(), self.square, style,
                           corner=0.3 if style != "block" else 0.18 + 0.3 * self.R, round_ends=min(0.003, lt * 0.1))
            self.add(o)
        self.lp = lp
        # glides on metal legs
        if metal:
            for i, (top, foot) in enumerate(lp if not posts else lp):
                g = geo.cylinder(f"glide{i}", r_t * 0.95, 0.006, 24, loc=(foot.x, foot.y, 0.003))
                geo.bevel(g, 0.0015, 2)
                geo.assign(g, self.mats.glide)
                self.add(g)
        # aprons for wooden four-leg chairs (splayed legs go straight into the seat)
        apron = (not metal and style != "splayed" and not self.round_seat()
                 and not (self.arch == "stool" and p["leg_count"] == 3))
        if apron or (metal and not self.round_seat() and p["upholstery"] in ("none", "seat_pad")):
            ah = 0.065 if self.arch == "dining" else 0.05
            if metal:
                ah = r_t * 2
            ins = (lt / 2 if not metal else r_t) * 0.6
            th = 0.022 if not metal else r_t * 2
            tops = [t for t, _ in lp]
            xs = sorted({round(t.x, 4) for t in tops})
            ys = sorted({round(t.y, 4) for t in tops})
            x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
            z = under - ah / 2 + 0.001
            rails = [
                ((x0, y0 - ins + th / 2, z), (x1, y0 - ins + th / 2, z), "x"),
                ((x0, y1 + ins - th / 2, z), (x1, y1 + ins - th / 2, z), "x"),
                ((x0 - ins + th / 2, y0, z), (x0 - ins + th / 2, y1, z), "y"),
                ((x1 + ins - th / 2, y0, z), (x1 + ins - th / 2, y1, z), "y"),
            ]
            for j, (a, b, ax) in enumerate(rails):
                if metal:
                    o = tube(f"apron{j}", [a, b], r_t * 0.8, self.mats.frame())
                else:
                    o = loft(f"apron{j}", [a, b], lambda t: rrect(th, ah, 0.003 + 0.004 * self.R, 4), up=(0, 0, 1),
                             round_ends=0.0)
                    geo.assign(o, self.mats.frame(ax, j % 3))
                self.add(o)
        if p["stretchers"]:
            self.build_stretchers(lp, under)
        return info

    def build_stretchers(self, lp, under: float):
        p = self.p
        metal = self.metal
        r = (self.tube_r() * 0.8) if metal else max(0.008, self.lt * 0.32)
        if self.arch == "stool":
            z = max(0.16, self.H - 0.47) if self.H > 0.55 else 0.15
        else:
            z = 0.16
        pts = []
        for top, foot in lp:
            t = z / max(1e-6, top.z)
            pts.append(foot.lerp(top, t))
        if self.round_seat() or (self.arch == "stool" and p["leg_count"] == 3):
            order = sorted(pts, key=lambda q: math.atan2(q.y, q.x))
            if metal and self.H > 0.55:
                # a foot ring
                cen = sum(order, Vector()) / len(order)
                rad = sum(((q - cen).length for q in order)) / len(order) + r * 0.3
                ring = [Vector((cen.x + math.cos(a) * rad, cen.y + math.sin(a) * rad, z))
                        for a in [math.tau * i / 96 for i in range(96)]]
                o = loft("footring", ring, lambda t: circle(r, 20), closed=True, caps=False)
                geo.assign(o, self.mats.frame())
                self.add(o)
                return
            for i in range(len(order)):
                a, b = order[i], order[(i + 1) % len(order)]
                zz = z + (0.035 if i % 2 else 0.0)
                a, b = Vector((a.x, a.y, zz)), Vector((b.x, b.y, zz))
                o = member(f"rung{i}", [a, b], r * 2, self.fmat(), False) if not metal else tube(f"rung{i}", [a, b], r, self.mats.frame())
                self.add(o)
            return
        # four legs: side rungs, plus a front rung on stools (foot rest) or a middle H rung on chairs
        fl = [q for q, (t, _) in zip(pts, lp) if t.y < 0]
        rl = [q for q, (t, _) in zip(pts, lp) if t.y > 0]
        fl.sort(key=lambda q: q.x)
        rl.sort(key=lambda q: q.x)
        segs = [(fl[0], rl[0]), (fl[1], rl[1])]
        if self.arch == "stool":
            segs.append((fl[0] + Vector((0, 0, 0.02)), fl[1] + Vector((0, 0, 0.02))))
            segs.append((rl[0] + Vector((0, 0, 0.05)), rl[1] + Vector((0, 0, 0.05))))
        else:
            m0, m1 = fl[0].lerp(rl[0], 0.5), fl[1].lerp(rl[1], 0.5)
            segs.append((m0, m1))
        for i, (a, b) in enumerate(segs):
            if metal:
                o = tube(f"rung{i}", [a, b], r, self.mats.frame())
            else:
                o = member(f"rung{i}", [a, b], r * 2, self.fmat(), False, "straight", round_ends=0.0)
            self.add(o)

    def build_sled(self, under: float) -> dict:
        p = self.p
        r = self.tube_r()
        W, D = self.W, self.D
        x = W / 2 - r - 0.01
        y0, y1 = -D / 2 + 0.03, D / 2 - 0.02
        info = {"post_tops": []}
        arms = p["arms"] == "rail"
        za = self.H + 0.2 if arms else under - r
        for sx in (-1, 1):
            if arms:
                path = [(sx * x, y1 + 0.04, r), (sx * x, y0 - 0.02, r), (sx * x, y0 - 0.02, za), (sx * x, y1 - 0.02, za),
                        (sx * x, y1 - 0.02, under - r)]
                o = tube(f"sled{sx}", path, r, self.mats.frame(), closed=False, fr=0.07)
            else:
                path = [(sx * x, y1 + 0.05, r), (sx * x, y0 - 0.03, r), (sx * x, y0 + 0.02, under - r),
                        (sx * x, y1, under - r)]
                o = tube(f"sled{sx}", path, r, self.mats.frame(), closed=True, fr=0.07)
            self.add(o)
            # floor glide pads
            for yy in (y0, y1):
                g = geo.box(f"pad{sx}{yy}", (r * 1.6, 0.03, 0.003), (sx * x, yy, 0.0015))
                geo.bevel(g, 0.001, 2)
                geo.assign(g, self.mats.glide)
                self.add(g)
        # cross tubes under the seat
        for yy in (y0 + 0.04, y1 - 0.02):
            o = tube(f"cross{yy}", [(-x, yy, under - r), (x, yy, under - r)], r * 0.85, self.mats.frame())
            self.add(o)
        if self.arch not in ("stool",) and p["back_shape"] in ("spindle", "ladder", "rail"):
            for sx in (-1, 1):
                base = Vector((sx * x, y1 - 0.01, under - r))
                tip = Vector((sx * x * 0.97, y1 + math.tan(self.BA) * (self.BH + self.H - under), self.H + self.BH))
                o = tube(f"spost{sx}", [base, tip], r, self.mats.frame())
                info["post_tops"].append(tip)
                self.add(o)
        self.lp = [(Vector((sx * x, yy, under)), Vector((sx * x, yy, 0))) for sx in (-1, 1) for yy in (y0, y1)]
        return info

    # ---------------------------------------------------------------- backs for frame chairs
    def back_frame(self, info: dict, seat_top: float):
        p = self.p
        shape = p["back_shape"]
        tops = sorted(info["post_tops"], key=lambda v: v.x)
        if len(tops) < 2:
            return
        L, Rt = tops[0], tops[-1]
        BH = self.BH
        # direction up the back
        up = Vector((0, math.sin(self.BA), math.cos(self.BA)))
        post_w = self.lt if not self.metal else self.tube_r() * 2
        sag = 0.035 + 0.02 * self.R  # plan curvature of rails

        def rail_path(z_off: float, extend: float = 0.0) -> list[Vector]:
            a = L - up * z_off
            b = Rt - up * z_off
            pts = []
            n = 24
            for i in range(n + 1):
                t = i / n
                x = (a.x - extend) + (b.x - a.x + 2 * extend) * t
                q = a.lerp(b, t)
                q.x = x
                q.y += sag * (1 - (2 * t - 1) ** 2) - 0.0
                pts.append(q)
            return pts

        wood_bits = self.mats.seat if self.metal else (lambda ax, v=0: self.mats.frame(ax, v))
        if shape == "spindle":
            rh, rt = 0.05 + 0.02 * (1 - self.R), 0.026
            path = rail_path(rh / 2 - 0.004, extend=post_w * 0.3)
            o = loft("crest", path, lambda t: rrect(rt, rh, 0.006 + 0.008 * self.R, 5), up=tuple(up))
            geo.assign(o, wood_bits("x", 1))
            self.add(o)
            n = max(5, int((self.W - 0.08) / 0.055))
            span_top = rail_path(rh)
            for i in range(1, n):
                t = i / n
                tp = span_top[int(round(t * (len(span_top) - 1)))]
                bt = Vector((L.x + (Rt.x - L.x) * t, self.D / 2 - 0.035, seat_top - 0.005))
                rr = 0.0075 if not self.metal else 0.004
                if self.metal:
                    o = tube(f"spindle{i}", [bt, tp], rr, self.mats.frame())
                else:
                    o = member(f"spindle{i}", [bt, tp], rr * 2, self.fmat(), False, "straight", taper_top=0.75)
                self.add(o)
        elif shape == "ladder":
            k = 4 if BH > 0.42 else 3
            for j in range(k):
                off = 0.03 + j * (BH * 0.62) / k
                path = rail_path(off)
                o = loft(f"slat{j}", path, lambda t: rrect(0.018, 0.048, 0.004 + 0.006 * self.R, 5), up=tuple(up))
                geo.assign(o, wood_bits("x", j % 3))
                self.add(o)
        elif shape == "rail":
            rh = max(0.07, min(0.17, BH * 0.32))
            ext = post_w * (0.5 + 1.0 * self.R) if self.R > 0.45 else 0.0
            path = rail_path(rh / 2 - 0.002, extend=ext)
            o = loft("crest", path, lambda t: rrect(0.03, rh, 0.006 + 0.012 * self.R, 6), up=tuple(up),
                     round_ends=0.006 + 0.01 * self.R if ext else 0.0)
            geo.assign(o, wood_bits("x", 1))
            self.add(o)
            if BH > 0.36 and self.arch != "stool":
                path = rail_path(BH * 0.62)
                o = loft("midrail", path, lambda t: rrect(0.022, 0.03, 0.006, 5), up=tuple(up))
                geo.assign(o, wood_bits("x", 2))
                self.add(o)
        elif shape == "panel":
            if p["upholstery"] == "full":
                ph = max(0.18, BH * 0.78)
                th = 0.05 + 0.02 * self.soft
                sp = self.soft_params("back")
                s = Soft((self.W - 0.01, ph, th), self.radius(th, 1.2), bend=0.55 + 0.4 * self.R, seed=11, **sp)
                centre = (L + Rt) / 2 - up * (ph / 2 - 0.01) + Vector((0, -post_w / 2 - th / 2 + 0.008, 0))
                ez = Vector((0, -math.cos(self.BA), math.sin(self.BA)))
                M = frame_matrix(centre, (1, 0, 0), up, ez)
                self.add(soft_part("backpad", s, M, self.mats, p["piping"], seams=("top", "bottom")))
            else:
                ph = max(0.14, min(0.3, BH * 0.5))
                th = 0.014
                s = Soft((self.W + 0.02, ph, th), 0.006, bend=0.9 + 0.5 * self.R, seed=12)
                o = s.mesh("backpanel")
                centre = (L + Rt) / 2 - up * (ph / 2 + 0.01) + Vector((0, -post_w / 2 - th / 2, 0))
                ez = Vector((0, -math.cos(self.BA), math.sin(self.BA)))
                o.matrix_world = frame_matrix(centre, (1, 0, 0), up, ez)
                geo.assign(o, wood_bits("x", 2))
                self.add(o)

    def wrap_shell(self, seat_top: float, bottom: float, thick: float, upholstered: bool, arm_h: float,
                   width: float, depth: float):
        """A horseshoe tub that wraps from one arm round the back to the other."""
        p = self.p
        hw = width / 2 - thick / 2
        y_front = -depth / 2 + (0.06 if upholstered else 0.1)
        y_back = depth / 2 - thick / 2
        # superellipse U in plan
        pts = []
        n = 72
        ex = 2.0 + 2.5 * (1 - self.R)
        for i in range(n + 1):
            a = math.pi * i / n  # 0 at right front .. pi left front
            c, s = math.cos(a), math.sin(a)
            x = hw * math.copysign(abs(c) ** (2 / ex), c)
            yy = y_front + (y_back - y_front) * (abs(s) ** (2 / ex))
            pts.append(Vector((x, yy, bottom)))
        # extend straight forward at both ends
        pts = [pts[0] + Vector((0, -0.0, 0))] + pts[1:]
        back_top = seat_top + self.BH
        tilt = math.tan(self.BA)
        cr = thick * 0.5 * (0.6 + 0.4 * self.R)

        def height_at(t):
            s = math.sin(math.pi * t)
            k = _ss(0.0, 1.0, s) ** 0.8
            return (arm_h - bottom) + (back_top - arm_h) * k

        def sec(t):
            h = height_at(t)
            return rrect(thick, h, min(cr, h / 2 - 1e-3), 7)

        # build with section centred, then shift: we want bottom at `bottom`, so offset u by h/2
        def sec_off(t):
            h = height_at(t)
            lean = tilt * h * math.sin(math.pi * t) ** 2
            out = []
            for s_, u_ in sec(t):
                frac = (u_ + h / 2) / h
                out.append((s_ - lean * frac * 0.9, u_ + h / 2))
            return out

        o = loft("tub", pts, sec_off, up=(0, 0, 1), caps=True)
        if upholstered:
            geo.assign(o, self.mats.cover)
            # deform for softness: gentle lumps
            rng = random.Random(5)
            ph = [rng.uniform(0, 6.28) for _ in range(4)]
            amp = 0.001 + 0.003 * self.soft
            for v in o.data.vertices:
                v.co.z += amp * math.sin(v.co.x * 23 + ph[0]) * math.sin(v.co.y * 19 + ph[1]) * _ss(bottom + 0.05, bottom + 0.2, v.co.z)
            # top piping along the rim
            if p["piping"] != "none":
                rim = []
                for i in range(len(pts)):
                    t = i / (len(pts) - 1)
                    h = height_at(t)
                    rim.append(None)
                # (piping on the tub follows the loft's top centre line)
                top_pts = []
                for v in o.data.vertices:
                    pass
            if p["tufting"] == "channels":
                self.tub_channels(o, pts, bottom)
        else:
            geo.assign(o, self.mats.seat("x", 1))
        self.add(o)
        return o

    def tub_channels(self, o, pts, bottom):
        """Vertical channel grooves on the inside face of the tub."""
        n = 9
        depth = 0.008
        # parametrise by angle around the U centre
        cy = sum(p.y for p in pts) / len(pts) - 0.05
        for v in o.data.vertices:
            a = math.atan2(v.co.y - cy, v.co.x)
            if v.co.z < bottom + 0.06:
                continue
            ph = (a / math.pi) * n
            g = math.exp(-((ph - round(ph)) / 0.08) ** 2)
            # only on the inner face: points nearer the centre than the path
            r = math.hypot(v.co.x, v.co.y - cy)
            v.co.x -= depth * g * (v.co.x / max(1e-6, r)) * -1 * 0.0
            v.co.z -= 0.0
            k = depth * g
            v.co.x += -k * (v.co.x / max(1e-6, r)) * 0.0

    def arm_rails(self, info: dict, under: float):
        """Wood or metal arm rails on front posts (dining and lounge)."""
        p = self.p
        tops = sorted(info.get("post_tops", []), key=lambda v: v.x)
        Ha = self.H + (0.2 if self.arch == "dining" else 0.18)
        lt = self.lt if not self.metal else self.tube_r() * 2
        for sx in (-1, 1):
            x = sx * (self.W / 2 + (0.0 if self.arch == "dining" else 0.015))
            yb = self.D / 2 + math.tan(self.BA) * (Ha - under) * 0.9
            yf = -self.D / 2 + 0.02
            if self.metal:
                path = [(x, yb, Ha), (x, yf, Ha), (x, yf + 0.03, under)]
                self.add(tube(f"arm{sx}", path, self.tube_r(), self.mats.frame(), fr=0.05))
                continue
            aw = 0.05 + 0.025 * (self.arch == "lounge")
            path = [Vector((x, yb, Ha)), Vector((x + sx * 0.012, (yb + yf) / 2, Ha + 0.005)), Vector((x, yf - 0.03, Ha - 0.004))]
            path = [Vector(q) for q in path]
            P = densify(path, 0.02)
            o = loft(f"arm{sx}", P, lambda t: rrect(aw * (1 - 0.2 * t) if self.R < 0.5 else aw, 0.026, 0.006 + 0.008 * self.R, 6),
                     up=(0, 0, 1), round_ends=0.008)
            geo.assign(o, self.mats.frame("y", 1))
            self.add(o)
            if self.arch == "dining" or p["leg_style"] in ("sled",):
                post = member(f"armpost{sx}", [Vector((x, yf + 0.03, under + 0.01)), Vector((x, yf + 0.03, Ha - 0.01))],
                              lt * 0.8, self.fmat(), self.square, "straight", taper_top=0.85)
                self.add(post)

    # ---------------------------------------------------------------- lounge (frame)
    def build_lounge_seat(self) -> float:
        p = self.p
        H, W, D = self.H, self.W, self.D
        c = self.c if p["upholstery"] != "none" else 0.0
        deck = H - c
        rail_h = 0.06 + 0.02 * (self.lt > 0.04)
        under = deck - rail_h * 0.5
        # side and front/back rails (the seat frame)
        th = max(0.028, min(0.05, self.lt * 0.9)) if not self.metal else self.tube_r() * 2
        if not self.metal and p["leg_style"] != "sled":
            for sx in (-1, 1):
                a = Vector((sx * (W / 2 - th / 2), -D / 2 + 0.01, deck - rail_h / 2))
                b = Vector((sx * (W / 2 - th / 2), D / 2 - 0.01, deck - rail_h / 2))
                o = loft(f"siderail{sx}", [a, b], lambda t: rrect(th, rail_h, 0.004 + 0.01 * self.R, 5),
                         round_ends=0.004)
                geo.assign(o, self.mats.frame("y", 1))
                self.add(o)
            for sy in (-1, 1):
                a = Vector((-W / 2 + th, sy * (D / 2 - 0.03), deck - rail_h / 2))
                b = Vector((W / 2 - th, sy * (D / 2 - 0.03), deck - rail_h / 2))
                o = loft(f"xrail{sy}", [a, b], lambda t: rrect(0.024, rail_h * 0.8, 0.004, 4))
                geo.assign(o, self.mats.frame("x", 2))
                self.add(o)
        if c > 0:
            sp = self.soft_params("seat")
            s = Soft((W - 0.01, D - 0.015, c), self.radius(c, 1.0), seed=21, **sp)
            self.add(soft_part("seat", s, Matrix.Translation((0, -0.01, deck + c / 2)), self.mats, p["piping"],
                               seams=("top", "bottom")))
        else:
            # woven deck look: a thin board
            o = Soft((W - 0.02, D - 0.02, 0.02), 0.006, crown=-0.01, seed=2).mesh("seatboard")
            o.location = (0, 0, deck - 0.01)
            geo.assign(o, self.mats.seat("x", 0))
            self.add(o)
        return under

    def lounge_back_cushion(self, info, deck_top):
        p = self.p
        tops = sorted(info.get("post_tops", []), key=lambda v: v.x)
        if len(tops) < 2:
            return
        up = Vector((0, math.sin(self.BA), math.cos(self.BA)))
        ez = Vector((0, -math.cos(self.BA), math.sin(self.BA)))
        bh = (self.H + self.BH - deck_top) * 0.86
        th = 0.09 + 0.06 * self.soft
        base = Vector((0, self.D / 2 - 0.02, deck_top + 0.01))
        centre = base + up * (bh / 2) + ez * (th / 2 - 0.0)
        centre.y -= 0.035
        sp = self.soft_params("back")
        s = Soft((self.W - 0.03, bh, th), self.radius(th, 1.0), seed=23, bend=0.15, **sp)
        self.add(soft_part("backcushion", s, frame_matrix(centre, (1, 0, 0), up, ez), self.mats, p["piping"],
                           seams=("top", "bottom")))

    # ---------------------------------------------------------------- upholstered bodies
    def build_body(self):
        p = self.p
        H, W, D = self.H, self.W, self.D
        c = self.c
        deck = H - c
        style = p["leg_style"]
        plinth = style == "plinth"
        arms = p["arms"]
        wrap = p["back_shape"] == "wrap"
        aw = max(0.09, min(0.17, 0.08 + 0.12 * self.R * (W / 0.7))) if arms in ("panel", "roll") else 0.0
        if arms == "rail":
            aw = 0.0
        bt = 0.12 + 0.06 * self.soft if not wrap else 0.0
        Wt = W + 2 * aw
        Dt = D + bt * 0.7
        if wrap:
            wall = 0.1 + 0.06 * self.R
            Wt = W + 2 * wall * 0.8
            Dt = D + wall * 0.6
        if plinth:
            leg_h = 0.07
        elif style == "sled":
            leg_h = 0.16
        else:
            leg_h = max(0.08, min(0.22, deck * 0.5))
        bottom = leg_h
        base_t = max(0.06, deck - bottom)
        yc = (Dt - D) / 2  # body centre shift backwards
        # base / deck box
        sp = self.soft_params("body")
        rb = self.radius(base_t, 0.9)
        base = Soft((Wt, Dt, base_t), rb, seed=31, **sp)
        self.add(soft_part("base", base, Matrix.Translation((0, yc, bottom + base_t / 2)), self.mats, p["piping"],
                           seams=("top",) if not wrap else ()))
        # seat cushion
        sp = self.soft_params("seat")
        seat_w = W if not wrap else W - 0.02
        seat_d = D - (0.0 if not wrap else 0.04)
        s = Soft((seat_w, seat_d, c), self.radius(c, 1.0), seed=32, **sp)
        self.add(soft_part("seat", s, Matrix.Translation((0, -0.012 + (0.0 if not wrap else 0.01), deck + c / 2)),
                           self.mats, p["piping"], seams=("top", "bottom")))
        back_top = H + self.BH
        up = Vector((0, math.sin(self.BA), math.cos(self.BA)))
        ez = Vector((0, -math.cos(self.BA), math.sin(self.BA)))
        if wrap:
            arm_h = H + 0.17
            self.wrap_shell(H, bottom + 0.01, wall, True, arm_h, Wt, Dt + 0.0)
        else:
            # back panel: from the base top to the back top, leaning back
            bw = Wt if arms in ("panel", "roll") else W + 0.02
            bh = back_top - (bottom + 0.02)
            bh = bh / max(0.5, math.cos(self.BA))
            spb = self.soft_params("back")
            nbut = 0
            nch = 0
            if p["tufting"] == "buttons":
                nbut = 3 if bh > 0.55 else 2
            elif p["tufting"] == "channels":
                nch = max(5, int(bw / 0.09))
            s = Soft((bw, bh, bt), self.radius(bt, 0.9), seed=33, bend=0.25 + 0.35 * self.R,
                     arch=0.02 * self.R if self.arch == "slipper" else 0.0,
                     channels=nch, buttons=nbut, tuft_depth=0.01 + 0.006 * self.soft, **spb)
            pivot = Vector((0, yc + Dt / 2 - bt / 2, bottom + 0.02))
            centre = pivot + up * (bh / 2) + Vector((0, 0, 0))
            M = frame_matrix(centre, (1, 0, 0), up, ez)
            self.add(soft_part("back", s, M, self.mats, p["piping"], seams=("top",)))
            # loose back cushion for deep soft chairs
            if self.arch == "lounge" and p["tufting"] == "none" and self.soft > 0.5:
                cb = (back_top - H) * 0.82
                ct = 0.1 + 0.06 * self.soft
                cs = Soft((W - 0.02, cb, ct), self.radius(ct, 1.0), seed=34, bend=0.1, **self.soft_params("back"))
                cc = Vector((0, yc + Dt / 2 - bt - ct / 2 + 0.03, H + 0.005)) + up * (cb / 2) + ez * 0.0
                self.add(soft_part("backcush", cs, frame_matrix(cc, (1, 0, 0), up, ez), self.mats, p["piping"],
                                   seams=("top", "bottom")))
            # arms
            if arms in ("panel", "roll"):
                Ha = H + 0.17 + 0.03 * (self.arch == "armchair")
                ah = Ha - bottom
                ad = Dt - bt * 0.6
                for sx in (-1, 1):
                    sa = Soft((aw, ad, ah), self.radius(aw, 0.9 if arms == "panel" else 1.6), seed=35 + sx,
                              **self.soft_params("arm"))
                    # local Z must be up for the crown: use identity frame
                    M = Matrix.Translation((sx * (W / 2 + aw / 2), yc - Dt / 2 + ad / 2 - 0.004, bottom + ah / 2))
                    self.add(soft_part(f"arm{sx}", sa, M, self.mats, p["piping"], seams=("top",)))
                    if arms == "roll":
                        rr = aw * 0.62
                        roll = Soft((ad + 0.01, rr * 2, rr * 2), rr * 0.98, seed=37 + sx, **self.soft_params("arm"))
                        # axis along Y, flared outward
                        M = frame_matrix((sx * (W / 2 + aw * 0.62), yc - Dt / 2 + ad / 2 - 0.006, Ha - rr * 0.65),
                                         (0, 1, 0), (sx * -1, 0, 0) if sx > 0 else (1, 0, 0), (0, 0, 1))
                        M = frame_matrix((sx * (W / 2 + aw * 0.62), yc - Dt / 2 + ad / 2 - 0.006, Ha - rr * 0.65),
                                         (0, 1, 0), (0, 0, 1) if False else (-sx, 0, 0), (0, 0, 1))
                        M = Matrix.Translation((sx * (W / 2 + aw * 0.62), yc - Dt / 2 + ad / 2 - 0.006, Ha - rr * 0.65)) @ \
                            Matrix.Rotation(math.pi / 2, 4, "Z")
                        self.add(soft_part(f"roll{sx}", roll, M, self.mats, p["piping"], seams=("top", "bottom")))
            elif arms == "rail":
                self.body_arm_rails(bottom, Dt, yc)
        # legs or plinth
        self.body_base(bottom, Wt, Dt, yc)

    def body_arm_rails(self, bottom, Dt, yc):
        Ha = self.H + 0.18
        for sx in (-1, 1):
            x = sx * (self.W / 2 + 0.03)
            yf, yb = yc - Dt / 2 + 0.02, yc + Dt / 2 - 0.1
            if self.metal:
                self.add(tube(f"armr{sx}", [(x, yb, Ha), (x, yf, Ha), (x, yf, bottom + 0.05)], self.tube_r(), self.mats.frame(),
                              fr=0.05))
            else:
                o = loft(f"armr{sx}", densify([Vector((x, yb, Ha)), Vector((x, yf - 0.02, Ha))], 0.03),
                         lambda t: rrect(0.055, 0.028, 0.008 + 0.008 * self.R, 6), round_ends=0.008)
                geo.assign(o, self.mats.frame("y", 1))
                self.add(o)
                for yy in (yf + 0.03,):
                    self.add(member(f"armpost{sx}", [Vector((x, yy, bottom + 0.04)), Vector((x, yy, Ha - 0.01))], 0.032,
                                    self.fmat(), self.square, "straight"))

    def body_base(self, bottom, Wt, Dt, yc):
        p = self.p
        style = p["leg_style"]
        if style == "plinth":
            ins = 0.035
            s = Soft((Wt - 2 * ins, Dt - 2 * ins, bottom + 0.005), 0.004 + 0.01 * self.R, seed=41)
            o = s.mesh("plinth")
            o.location = (0, yc, (bottom + 0.005) / 2)
            geo.assign(o, self.mats.frame("x", 0))
            self.add(o)
            return
        if style == "sled":
            r = self.tube_r()
            x = Wt / 2 - 0.05
            for sx in (-1, 1):
                path = [(sx * x, yc + Dt / 2 - 0.05, r), (sx * x, yc - Dt / 2 + 0.03, r), (sx * x, yc - Dt / 2 + 0.06, bottom + 0.01),
                        (sx * x, yc + Dt / 2 - 0.08, bottom + 0.01)]
                self.add(tube(f"sled{sx}", path, r, self.mats.frame(), closed=True, fr=0.06))
            return
        lt = self.lt if not self.metal else self.tube_r() * 2
        ins = 0.03 + lt / 2
        for sx in (-1, 1):
            for sy in (-1, 1):
                top = Vector((sx * (Wt / 2 - ins), yc + sy * (Dt / 2 - ins), bottom + 0.01))
                if style == "splayed":
                    k = math.tan(math.radians(14)) * bottom
                    foot = Vector((top.x + sx * k, top.y + sy * k, 0))
                elif style == "tapered" and sy > 0:
                    foot = Vector((top.x, top.y + math.tan(math.radians(7)) * bottom, 0))
                else:
                    foot = Vector((top.x, top.y, 0))
                if self.metal:
                    o = member(f"bleg{sx}{sy}", [foot, top], lt, lambda ax: self.mats.frame(), False,
                               "tapered" if style == "tapered" else "straight")
                else:
                    o = member(f"bleg{sx}{sy}", [foot, top], lt, self.fmat(), self.square or style == "block",
                               style, corner=0.3, round_ends=min(0.003, lt * 0.1))
                self.add(o)

    # ---------------------------------------------------------------- dispatch
    def build(self) -> list[bpy.types.Object]:
        p = self.p
        arch = self.arch
        body = arch in ("armchair", "slipper") or (arch == "lounge" and p["back_shape"] in ("panel", "wrap"))
        if body:
            self.build_body()
            return self.objs
        under = self.build_seat_frame_chair()
        posts = p["back_shape"] in ("spindle", "ladder", "rail", "panel") and (arch != "stool" or p["back_shape"] == "rail")
        if p["back_shape"] == "wrap":
            posts = False
        info = self.build_frame_legs(under, posts)
        seat_top = self.H - (self.c if (arch == "lounge" and p["upholstery"] != "none") else 0.0)
        if arch == "lounge":
            seat_top = self.H - self.c
        self.back_frame(info, seat_top if arch != "lounge" else self.H)
        if p["back_shape"] == "wrap":
            th = 0.016 if p["upholstery"] != "full" else 0.05
            self.wrap_shell(self.H, self.H - 0.012, th, p["upholstery"] == "full", self.H + 0.19, self.W + 0.02,
                            self.D)
        if arch == "lounge" and p["upholstery"] == "full" and p["back_shape"] in ("rail", "spindle", "ladder"):
            self.lounge_back_cushion(info, self.H - self.c)
        if p["arms"] == "rail":
            self.arm_rails(info, under)
        return self.objs


def build(design: dict) -> list[bpy.types.Object]:
    _wood_cache.clear()
    return Chair(design).build()
