"""Watch builder: a wristwatch buckled into a loop, standing on its strap, dial to camera.

Built in a "wrist frame" in millimetres (dial normal +Z, 12 o'clock +Y, 3 o'clock +X, case
back on z = 0, the strap loop below), converted to metres as meshes are made, then stood up
so the dial faces -Y, tilted back toward a camera that looks down a little.

Everything is procedural and original: case outlines, bezels, hands and markers are generic
watchmaking forms, never a copy of a particular model.
"""
from __future__ import annotations

import bisect
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import geo
import shaders
from taste_engine.materials import MATERIALS
from taste_engine.palette import lightness, linear_rgb

CAMERA = {"lens": 100, "elevation": 17, "azimuth": 17}
MM = 0.001
TILT = 19.0          # dial normal above horizontal, degrees
SEG = 192            # ring resolution for the case

# ---------------------------------------------------------------------------------------------
# mesh plumbing (all inputs in mm)


class Acc:
    """Accumulates verts/faces (mm) with per-face material slots, then makes one object."""

    def __init__(self):
        self.v: list[tuple] = []
        self.f: list[tuple] = []
        self.m: list[int] = []

    def add(self, verts, faces, mat: int = 0) -> None:
        o = len(self.v)
        self.v.extend(tuple(p) for p in verts)
        self.f.extend(tuple(i + o for i in f) for f in faces)
        self.m.extend([mat] * len(faces))

    def obj(self, name: str, mats: list, sharp_deg: float | None = 40, recalc: bool = True):
        if not self.f:
            return None
        return mk(name, self.v, self.f, mats, self.m, sharp_deg, recalc)


def mk(name, verts, faces, mats, mat_idx=None, sharp_deg=40, recalc=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x * MM, y * MM, z * MM) for x, y, z in verts], [], faces)
    if mat_idx:
        me.polygons.foreach_set("material_index", mat_idx)
    me.validate(clean_customdata=False)
    if recalc:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    for m in mats:
        me.materials.append(m)
    me.shade_smooth()
    if sharp_deg is not None:
        me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    me.update()
    return geo.link(bpy.data.objects.new(name, me))


def loft_faces(n_rings: int, N: int, close_start=False, close_end=False):
    faces = []
    for i in range(n_rings - 1):
        for j in range(N):
            a, b = i * N + j, i * N + (j + 1) % N
            faces.append((a, b, b + N, a + N))
    if close_start:
        faces.append(tuple(reversed(range(N))))
    if close_end:
        faces.append(tuple(range((n_rings - 1) * N, n_rings * N)))
    return faces


def band_mats(n_rings: int, N: int, mats_per_band: list[int], caps: int = 0) -> list[int]:
    out = []
    for i in range(n_rings - 1):
        out += [mats_per_band[i]] * N
    return out + [mats_per_band[0]] * caps


# ---------------------------------------------------------------------------------------------
# case outlines


def _resample(pts, M):
    L = [0.0]
    for i in range(1, len(pts) + 1):
        a, b = pts[i - 1], pts[i % len(pts)]
        L.append(L[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = L[-1]
    out = []
    j = 0
    for k in range(M):
        s = total * k / M
        while L[j + 1] < s:
            j += 1
        a, b = pts[j], pts[(j + 1) % len(pts)]
        t = (s - L[j]) / max(1e-12, L[j + 1] - L[j])
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def _rounded_poly(verts, r, per_arc=40):
    pts = []
    n = len(verts)
    for i in range(n):
        p0, p1, p2 = Vector(verts[i - 1]), Vector(verts[i]), Vector(verts[(i + 1) % n])
        d1, d2 = (p0 - p1).normalized(), (p2 - p1).normalized()
        ang = math.acos(max(-1.0, min(1.0, d1.dot(d2))))
        t = r / math.tan(ang / 2)
        a, b = p1 + d1 * t, p1 + d2 * t
        c = p1 + (d1 + d2).normalized() * (r / math.sin(ang / 2))
        a0 = math.atan2(a.y - c.y, a.x - c.x)
        a1 = math.atan2(b.y - c.y, b.x - c.x)
        da = (a1 - a0 + math.pi) % math.tau - math.pi
        for k in range(per_arc + 1):
            aa = a0 + da * k / per_arc
            pts.append((c.x + r * math.cos(aa), c.y + r * math.sin(aa)))
    return pts


def _superellipse(a, b, n, K=1440, pinch=0.0):
    pts = []
    for k in range(K):
        t = math.tau * k / K
        c, s = math.cos(t), math.sin(t)
        x = a * math.copysign(abs(c) ** (2 / n), c)
        y = b * math.copysign(abs(s) ** (2 / n), s)
        x *= 1 - pinch * (y / b) ** 2
        pts.append((x, y))
    return pts


_DENSE: dict = {}


def _dense(shape: str, R: float):
    key = (shape, round(R, 5))
    if key in _DENSE:
        return _DENSE[key]
    if shape == "round":
        base = [(R * math.cos(math.tau * k / 1440), R * math.sin(math.tau * k / 1440)) for k in range(1440)]
    elif shape == "cushion":
        base = _superellipse(0.98 * R, 1.0 * R, 3.4)
    elif shape == "square":
        h = 0.86 * R
        base = _rounded_poly([(h, -h), (h, h), (-h, h), (-h, -h)], 0.3 * R)
    elif shape == "octagon":
        rho = 0.97 * R / math.cos(math.pi / 8)
        base = _rounded_poly([(rho * math.cos(math.pi / 8 + k * math.pi / 4), rho * math.sin(math.pi / 8 + k * math.pi / 4))
                              for k in range(8)], 0.07 * R)
    elif shape == "tonneau":
        base = _superellipse(0.86 * R, 1.12 * R, 3.0, pinch=0.16)
    else:
        raise ValueError(shape)
    pts = _resample(base, 2048)
    M = len(pts)
    nrm = []
    for i in range(M):
        a, b = pts[i - 1], pts[(i + 1) % M]
        tx, ty = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(tx, ty) or 1
        nrm.append((ty / ln, -tx / ln))   # outward for CCW
    _DENSE[key] = (pts, nrm)
    return _DENSE[key]


_POLAR: dict = {}


def outline_r(shape: str, R: float, d: float):
    """Polar radius function of the case outline offset by d (mm), as (sorted angles, radii)."""
    key = (shape, round(R, 5), round(d, 5))
    if key in _POLAR:
        return _POLAR[key]
    pts, nrm = _dense(shape, R)
    pol = sorted((math.atan2(y + d * ny, x + d * nx) % math.tau, math.hypot(x + d * nx, y + d * ny))
                 for (x, y), (nx, ny) in zip(pts, nrm))
    th = [p[0] for p in pol]
    rr = [p[1] for p in pol]
    _POLAR[key] = (th, rr)
    return th, rr


def radius_at(shape, R, d, theta):
    if shape == "circle":
        return R + d
    th, rr = outline_r(shape, R, d)
    t = theta % math.tau
    i = bisect.bisect_left(th, t)
    i0, i1 = (i - 1) % len(th), i % len(th)
    t0, t1 = th[i0], th[i1]
    span = (t1 - t0) % math.tau or 1e-9
    f = ((t - t0) % math.tau) / span
    return rr[i0] + (rr[i1] - rr[i0]) * f


def ring(shape, R, d, z, N, scale=1.0, radial=None):
    """N points at height z around the outline of `shape` (or 'circle' of radius R) offset by d."""
    out = []
    for j in range(N):
        t = math.tau * j / N
        r = radius_at(shape, R, d, t) * scale
        if radial:
            r += radial[j]
        out.append((r * math.cos(t), r * math.sin(t), z))
    return out


# ---------------------------------------------------------------------------------------------
# materials (watch-specific; shared metals/leathers come from shaders.get)


def _mat(name):
    m = bpy.data.materials.new(name)
    return m, shaders.NB(m)


def polished(metal: str):
    base = shaders.rgba(MATERIALS[metal].base_color or "#C8CACC")
    m, nb = _mat(f"polished:{metal}")
    nb.set(**{"Base Color": base, "Metallic": 1.0, "Roughness": 0.07 if metal not in ("bronze", "brass_aged", "blackened_steel") else 0.16})
    nz = nb.noise(300, 4, 0.6, x=-900, y=-200)
    mr = nb.maprange(nz, "Fac", 0.3, 0.8, 0.05, 0.11)
    nb.link(mr, "Result", nb.bsdf, "Roughness")
    return m


def brushed(metal: str):
    """Case flanks: the catalogue metal, but brushed ones get a finer grain at watch scale."""
    if metal in ("steel_polished", "silver", "gold_18k", "rose_gold", "brass_polished"):
        base = shaders.rgba(MATERIALS[metal].base_color)
        m, nb = _mat(f"satin:{metal}")
        nb.set(**{"Base Color": base, "Metallic": 1.0, "Roughness": 0.17, "Anisotropic": 0.6})
        tg = nb.n("ShaderNodeTangent", -400, -600)
        tg.direction_type = "RADIAL"
        tg.axis = "Z"
        nb.link(tg, "Tangent", nb.bsdf, "Tangent")
        return m
    return shaders.get(metal)


def paint(name, rgb, rough=0.35, metallic=0.0, coat=0.0):
    m, nb = _mat(name)
    nb.set(**{"Base Color": rgb, "Roughness": rough, "Metallic": metallic, "Coat Weight": coat, "Coat Roughness": 0.03})
    return m


def tone_mat(tone: str, metal: str):
    if tone == "metal":
        return polished(metal)
    if tone == "black":
        return paint("hand_black", (0.006, 0.006, 0.006, 1), 0.12, 0.0, 1.0)
    if tone == "white":
        return paint("hand_white", (0.78, 0.76, 0.7, 1), 0.32)
    m, nb = _mat("blued")
    nb.set(**{"Base Color": (0.02, 0.05, 0.32, 1), "Metallic": 1.0, "Roughness": 0.1})
    return m


def dial_mat(colour: str, finish: str, centre=(0.0, 0.0), name="dial"):
    base = shaders.rgba(colour)
    m, nb = _mat(f"{name}:{colour}:{finish}")
    L = lightness(colour)
    if finish == "sunburst":
        nb.set(**{"Base Color": tuple(min(1, c * 1.05) for c in base[:3]) + (1,), "Metallic": 0.55,
                  "Roughness": 0.3, "Anisotropic": 0.85, "Coat Weight": 0.35, "Coat Roughness": 0.04})
        tg = nb.n("ShaderNodeTangent", -400, -600)
        tg.direction_type = "RADIAL"
        tg.axis = "Z"
        nb.link(tg, "Tangent", nb.bsdf, "Tangent")
        # very fine radial lines catch the light
        sep = nb.n("ShaderNodeSeparateXYZ", -1000, -300)
        nb.link(nb.coord(), "Object", sep, "Vector")
        at = nb.n("ShaderNodeMath", -850, -300, operation="ARCTAN2")
        nb.link(sep, "Y", at, 0)
        nb.link(sep, "X", at, 1)
        mul = nb.n("ShaderNodeMath", -700, -300, operation="MULTIPLY")
        nb.link(at, "Value", mul, 0)
        mul.inputs[1].default_value = 900
        nz = nb.n("ShaderNodeTexNoise", -550, -300)
        nz.noise_dimensions = "1D"
        nz.inputs["Scale"].default_value = 1.0
        nb.link(mul, "Value", nz, "W")
        nb.bump(nz, "Fac", 0.05, 0.00002)
    elif finish == "grained":
        nb.set(**{"Base Color": base, "Roughness": 0.62, "Sheen Weight": 0.25, "Sheen Roughness": 0.4})
        nz = nb.noise(9000, 6, 0.8)
        nb.bump(nz, "Fac", 0.18, 0.00003)
    elif finish == "lacquer":
        nb.set(**{"Base Color": base, "Roughness": 0.25, "Coat Weight": 1.0, "Coat Roughness": 0.015,
                  "Coat IOR": 1.55})
    else:  # linen: cross-hatched emboss
        nb.set(**{"Base Color": base, "Roughness": 0.45, "Metallic": 0.15})
        w1 = nb.n("ShaderNodeTexWave", -800, -300)
        w1.bands_direction = "X"
        w1.inputs["Scale"].default_value = 260
        w1.inputs["Distortion"].default_value = 0.6
        w2 = nb.n("ShaderNodeTexWave", -800, -500)
        w2.bands_direction = "Y"
        w2.inputs["Scale"].default_value = 260
        w2.inputs["Distortion"].default_value = 0.6
        for w in (w1, w2):
            nb.link(nb.coord(), "Object", w, "Vector")
        mx = nb.n("ShaderNodeMath", -600, -400, operation="MAXIMUM")
        nb.link(w1, "Fac", mx, 0)
        nb.link(w2, "Fac", mx, 1)
        nb.bump(mx, "Value", 0.12, 0.00002)
    if name == "subdial":
        # concentric azurage rings around the subdial centre
        mp = nb.n("ShaderNodeMapping", -1000, -800)
        mp.inputs["Location"].default_value = (-centre[0] * MM, -centre[1] * MM, 0)
        nb.link(nb.coord(), "Object", mp, "Vector")
        wv = nb.n("ShaderNodeTexWave", -800, -800)
        wv.wave_type = "RINGS"
        wv.rings_direction = "Z"
        wv.inputs["Scale"].default_value = 1100
        nb.link(mp, "Vector", wv, "Vector")
        nb.bump(wv, "Fac", 0.25, 0.00002)
    del L
    return m


def crystal_mat():
    m, nb = _mat("crystal")
    # sapphire with an anti-reflective coat: low specular so the dial reads through it
    nb.set(**{"Base Color": (1, 1, 1, 1), "Roughness": 0.0, "Transmission Weight": 1.0, "IOR": 1.5,
              "Specular IOR Level": 0.22})
    return m


def edge_paint(colour: str):
    base = shaders.rgba(colour, 0.5)
    return paint(f"edge:{colour}", base, 0.22, 0.0, 0.6)


def stitch_mat(colour_rgb):
    m, nb = _mat("stitch")
    nb.set(**{"Base Color": colour_rgb, "Roughness": 0.6, "Sheen Weight": 0.6, "Sheen Roughness": 0.3})
    nz = nb.noise(6000, 2, 0.5)
    nb.bump(nz, "Fac", 0.3, 0.00005)
    return m


def milanese(metal: str):
    base = shaders.rgba(MATERIALS[metal].base_color)
    m, nb = _mat(f"milanese:{metal}")
    nb.set(**{"Metallic": 1.0, "Roughness": 0.22})
    w = nb.n("ShaderNodeTexWave", -800, -300)
    w.bands_direction = "DIAGONAL"
    w.inputs["Scale"].default_value = 2600
    w.inputs["Distortion"].default_value = 0.3
    nb.link(nb.coord(), "Object", w, "Vector")
    r = nb.ramp(w, "Fac", [(0.0, tuple(c * 0.35 for c in base[:3]) + (1,)), (0.45, base), (1.0, base)])
    nb.link(r, "Color", nb.bsdf, "Base Color")
    nb.bump(w, "Fac", 0.6, 0.00008)
    return m


# ---------------------------------------------------------------------------------------------
# small solids


def blade(stations, th, ridge=0.0):
    """A hand/marker blade along +Y: stations [(u, half_width)], thickness th, centre ridge height."""
    verts, faces = [], []
    for u, hw in stations:
        verts += [(-hw, u, th), (0.0, u, th + ridge), (hw, u, th), (-hw, u, 0.0), (hw, u, 0.0)]
    n = len(stations)
    for i in range(n - 1):
        a, b = i * 5, (i + 1) * 5
        faces += [(a, a + 1, b + 1, b), (a + 1, a + 2, b + 2, b + 1),  # top facets
                  (a + 3, b + 3, b + 4, a + 4),                        # bottom
                  (a, b, b + 3, a + 3), (a + 2, a + 4, b + 4, b + 2)]  # sides
    e = (n - 1) * 5
    faces += [(0, 3, 4, 2, 1), (e, e + 1, e + 2, e + 4, e + 3)]
    return verts, faces


def xform(verts, angle_cw=0.0, at=(0, 0, 0), up=(0.0,)):
    """Rotate verts about Z clockwise by angle (radians, from +Y) then translate."""
    c, s = math.cos(-angle_cw), math.sin(-angle_cw)
    return [(x * c - y * s + at[0], x * s + y * c + at[1], z + at[2]) for x, y, z in verts]


def disc(r, h, seg=24, dome=0.0):
    verts = [(0.0, 0.0, h + dome)]
    k = 3 if dome else 1
    for i in range(1, k + 1):
        rr = r * i / k
        zz = h + dome * (1 - (i / k) ** 2)
        verts += [(rr * math.cos(math.tau * j / seg), rr * math.sin(math.tau * j / seg), zz) for j in range(seg)]
    base = len(verts)
    verts += [(r * math.cos(math.tau * j / seg), r * math.sin(math.tau * j / seg), 0.0) for j in range(seg)]
    faces = [(0, 1 + j, 1 + (j + 1) % seg) for j in range(seg)]
    for i in range(k - 1):
        a, b = 1 + i * seg, 1 + (i + 1) * seg
        faces += [(a + j, b + j, b + (j + 1) % seg, a + (j + 1) % seg) for j in range(seg)]
    top = 1 + (k - 1) * seg
    faces += [(top + j, base + j, base + (j + 1) % seg, top + (j + 1) % seg) for j in range(seg)]
    faces.append(tuple(reversed(range(base, base + seg))))
    return verts, faces


def quad(cx, cy, z, ang_cw, length, width, u0=0.0):
    """Flat printed rectangle starting at radius offset u0 along the direction ang_cw."""
    v = [(-width / 2, u0, z), (width / 2, u0, z), (width / 2, u0 + length, z), (-width / 2, u0 + length, z)]
    return xform(v, ang_cw, (cx, cy, 0)), [(0, 1, 2, 3)]


def box_frame(P, T, B, N, L, W, H):
    """Box centred at P with axes T (length), B (width), N (height)."""
    vs = []
    for sn in (-1, 1):
        for sb in (-1, 1):
            for st in (-1, 1):
                q = P + T * (st * L / 2) + B * (sb * W / 2) + N * (sn * H / 2)
                vs.append(tuple(q))
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return vs, faces


def tube(points, radius, closed=False, seg=12, b0=Vector((1, 0, 0)), squash=(1.0, 1.0)):
    """Sweep a round (or squashed) section along 3D points with parallel-transport frames."""
    P = [Vector(p) for p in points]
    n = len(P)
    verts, faces = [], []
    B = b0.copy()
    for i in range(n):
        if closed:
            T = (P[(i + 1) % n] - P[i - 1]).normalized()
        else:
            T = (P[min(n - 1, i + 1)] - P[max(0, i - 1)]).normalized()
        Bp = B - T * B.dot(T)
        if Bp.length < 1e-6:
            Bp = Vector((0, 0, 1)) - T * T.z
            if Bp.length < 1e-6:
                Bp = Vector((0, 1, 0)) - T * T.y
        B = Bp.normalized()
        Nn = T.cross(B)
        r = radius(i / max(1, n - 1)) if callable(radius) else radius
        for j in range(seg):
            a = math.tau * j / seg
            verts.append(tuple(P[i] + B * (math.cos(a) * r * squash[0]) + Nn * (math.sin(a) * r * squash[1])))
    rings = n if not closed else n + 1
    for i in range(rings - 1):
        i0, i1 = i % n, (i + 1) % n
        for j in range(seg):
            faces.append((i0 * seg + j, i0 * seg + (j + 1) % seg, i1 * seg + (j + 1) % seg, i1 * seg + j))
    if not closed:
        faces.append(tuple(reversed(range(seg))))
        faces.append(tuple(range((n - 1) * seg, n * seg)))
    return verts, faces


def capsule(P, T, B, N, lt, lb, ln, seg=6, rings=4):
    verts, faces = [], []
    verts.append(tuple(P - T * lt))
    for i in range(1, rings):
        a = math.pi * i / rings
        for j in range(seg):
            b = math.tau * j / seg
            q = P + T * (-math.cos(a) * lt) + B * (math.sin(a) * math.cos(b) * lb) + N * (math.sin(a) * math.sin(b) * ln)
            verts.append(tuple(q))
    verts.append(tuple(P + T * lt))
    last = len(verts) - 1
    for j in range(seg):
        faces.append((0, 1 + (j + 1) % seg, 1 + j))
    for i in range(rings - 2):
        a, b = 1 + i * seg, 1 + (i + 1) * seg
        for j in range(seg):
            faces.append((a + j, a + (j + 1) % seg, b + (j + 1) % seg, b + j))
    a = 1 + (rings - 2) * seg
    for j in range(seg):
        faces.append((a + j, a + (j + 1) % seg, last))
    return verts, faces


# ---------------------------------------------------------------------------------------------
# the strap loop


class Loop:
    """Strap centre line: a superellipse in the YZ plane through both spring bars."""

    def __init__(self, a, b, n, y_sb, z_sb):
        self.a, self.b, self.n = a, b, n
        psi12 = math.asin(min(0.999, (y_sb / a) ** (n / 2)))
        self.zc = z_sb - b * math.cos(psi12) ** (2 / n)
        K = 2400
        self.pts = [self._pt(psi12 + (math.tau - 2 * psi12) * k / K) for k in range(K + 1)]
        self.s = [0.0]
        for i in range(1, len(self.pts)):
            self.s.append(self.s[-1] + (self.pts[i] - self.pts[i - 1]).length)
        self.L = self.s[-1]

    def _pt(self, psi):
        s, c = math.sin(psi), math.cos(psi)
        y = self.a * math.copysign(abs(s) ** (2 / self.n), s)
        z = self.zc + self.b * math.copysign(abs(c) ** (2 / self.n), c)
        return Vector((0.0, y, z))

    def at(self, s):
        """(point, tangent, outward normal) at arc length s; extrapolates past the ends."""
        if s <= 0:
            T = (self.pts[1] - self.pts[0]).normalized()
            P = self.pts[0] + T * s
        elif s >= self.L:
            T = (self.pts[-1] - self.pts[-2]).normalized()
            P = self.pts[-1] + T * (s - self.L)
        else:
            i = max(1, bisect.bisect_left(self.s, s))
            f = (s - self.s[i - 1]) / max(1e-9, self.s[i] - self.s[i - 1])
            P = self.pts[i - 1].lerp(self.pts[i], f)
            T = (self.pts[min(len(self.pts) - 1, i + 1)] - self.pts[max(0, i - 2)]).normalized()
        N = Vector((0.0, -T.z, T.y))
        if N.dot(P - Vector((0, 0, self.zc))) < 0:
            N = -N
        return P, T, N


X = Vector((1.0, 0.0, 0.0))


def strap_section(w, t, crown=0.0, M=10):
    """Closed (b, n, is_edge) section of a strap: rounded edges, slightly domed faces."""
    rr = min(0.48 * t, 0.3 * w)
    pts = []
    # right edge (b = +w/2), going up, then top, left edge, bottom: CCW in (b, n)
    for k in range(M + 1):
        a = -math.pi / 2 + math.pi * k / M
        pts.append((w / 2 - rr + rr * math.cos(a), (t / 2 - rr) * math.sin(a) + rr * math.sin(a), True))
    for k in range(1, 8):
        b = w / 2 - rr - (w - 2 * rr) * k / 8
        pts.append((b, t / 2 + crown * (1 - (2 * b / w) ** 2), False))
    for k in range(M + 1):
        a = math.pi / 2 + math.pi * k / M
        pts.append((-w / 2 + rr + rr * math.cos(a), (t / 2 - rr) * math.sin(a) + rr * math.sin(a), True))
    for k in range(1, 8):
        b = -w / 2 + rr + (w - 2 * rr) * k / 8
        pts.append((b, -t / 2 - crown * 0.4 * (1 - (2 * b / w) ** 2), False))
    return pts


def strap_piece(acc: Acc, loop: Loop, s_from, s_to, width, thick, offset, steps, crown=0.0, mat=0, edge_mat=1):
    secs = []
    for i in range(steps + 1):
        s = s_from + (s_to - s_from) * i / steps
        P, T, N = loop.at(s)
        sec = strap_section(max(0.4, width(s)), thick(s), crown)
        o = offset(s)
        secs.append([(tuple(P + X * b + N * (n + o)), e) for b, n, e in sec])
    M = len(secs[0])
    verts = [v for sec in secs for v, _ in sec]
    faces, mats = [], []
    for i in range(steps):
        for j in range(M):
            a, b = i * M + j, i * M + (j + 1) % M
            faces.append((a, b, b + M, a + M))
            mats.append(edge_mat if (secs[i][j][1] and secs[i][(j + 1) % M][1]) else mat)
    faces.append(tuple(reversed(range(M))))
    faces.append(tuple(range(steps * M, (steps + 1) * M)))
    mats += [edge_mat, edge_mat]
    o = len(acc.v)
    acc.v.extend(verts)
    acc.f.extend(tuple(i + o for i in f) for f in faces)
    acc.m.extend(mats)


# ---------------------------------------------------------------------------------------------
# build


def _smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def build(design: dict) -> list[bpy.types.Object]:
    p = design["params"]
    D, Th = p["diameter"], p["thickness"]
    R = D / 2
    shape = p["case_shape"]
    metal = p["case_metal"]
    objs: list[bpy.types.Object] = []

    m_brushed = brushed(metal)
    m_polished = polished(metal)

    # ---- heights -------------------------------------------------------------------------
    dome = p["dome"]
    h_dome = 0.25 + 0.075 * R * dome
    zb = Th - h_dome - 0.35 - 0.8 * dome          # bezel top
    rot = p["bezel"] == "rotating"
    bez_h = max(0.9, 0.11 * Th) + (0.9 if rot else 0.0) + (0.3 if p["bezel"] in ("fluted", "coin") else 0)
    zc = zb - bez_h                               # case top, where the bezel sits
    bw = p["bezel_width"] * R

    # ---- case body -----------------------------------------------------------------------
    band_top = zc - max(0.9, 0.1 * Th)
    band_bot = max(0.32 * Th, 0.38 * zc)
    prof = [  # (offset from outline, z, material of band above: 0 brushed, 1 polished)
        (-0.3 * R, 0.0, 0), (-0.27 * R, 0.0, 0), (-0.255 * R, 0.02 * Th, 0), (-0.25 * R, 0.05 * Th, 1),
        (-0.2 * R, 0.07 * Th, 1), (-0.13 * R, 0.1 * Th, 1), (-0.07 * R, 0.15 * Th, 1), (-0.035 * R, 0.21 * Th, 1),
        (-0.012 * R, band_bot - 0.25 * (band_bot - 0.21 * Th), 1), (-0.002 * R, band_bot, 0),
        (0.0, band_bot + 0.2, 0), (0.0, band_top - 0.2, 0), (-0.002 * R, band_top, 1),
        (-0.012 * R, band_top + 0.35 * (zc - band_top), 1), (-0.03 * R, zc - 0.12, 1), (-0.045 * R, zc, 0),
        (-0.07 * R, zc, 0), (-0.2 * R, zc, 0),
    ]
    rings = [ring(shape, R, d, z, SEG) for d, z, _ in prof]
    verts = [v for r_ in rings for v in r_]
    faces = loft_faces(len(rings), SEG, close_start=True, close_end=True)
    mats = band_mats(len(rings), SEG, [m for _, _, m in prof], caps=2)
    objs.append(mk("case", verts, faces, [m_brushed, m_polished], mats, sharp_deg=50))

    # ---- bezel ----------------------------------------------------------------------------
    if shape in ("round", "octagon", "square", "tonneau"):
        b_shape, b_R, b_d0 = shape, R, -0.04 * R
    else:  # cushion: round bezel on a cushion case
        b_shape, b_R, b_d0 = "circle", 0.0, 0.9 * R
    open_circle = shape in ("octagon",)
    # opening (inner) outline
    if open_circle:
        o_shape, o_R, o_d = "circle", 0.0, 0.97 * R * math.cos(0) - bw - 0.04 * R
    elif b_shape == "circle":
        o_shape, o_R, o_d = "circle", 0.0, b_d0 - bw
    else:
        o_shape, o_R, o_d = shape, R, b_d0 - bw

    z_dial = zb - 2.0 - 0.04 * R
    N_b = {"fluted": 384, "coin": 480, "rotating": 360}.get(p["bezel"], SEG)
    H = zb - zc
    kind = p["bezel"]
    # profile in (u from outer edge inward, z, material, modulation weight)
    if kind == "plain":
        bp = [(0, zc, 0, 0), (0, zc + 0.45 * H, 1, 0), (0.03, zc + 0.78 * H, 1, 0), (0.12, zc + 0.95 * H, 1, 0),
              (0.3, zb, 1, 0), (0.7, zb - 0.06 * H, 1, 0), (0.93, zb - 0.16 * H, 1, 0), (1.0, zb - 0.3 * H, 1, 0)]
    elif kind == "stepped":
        bp = [(0, zc, 0, 0), (0, zc + 0.4 * H, 1, 0), (0.02, zc + 0.55 * H, 1, 0), (0.06, zc + 0.6 * H, 0, 0),
              (0.38, zc + 0.62 * H, 1, 0), (0.42, zc + 0.85 * H, 1, 0), (0.47, zb, 1, 0), (0.9, zb, 1, 0),
              (1.0, zb - 0.25 * H, 1, 0)]
    elif kind == "fluted":
        bp = [(0, zc, 1, 0), (0, zc + 0.15 * H, 1, 0.3), (0.04, zc + 0.45 * H, 1, 1), (0.16, zc + 0.75 * H, 1, 1),
              (0.36, zc + 0.94 * H, 1, 1), (0.58, zb, 1, 0.7), (0.72, zb, 1, 0), (0.9, zb - 0.05 * H, 1, 0),
              (1.0, zb - 0.25 * H, 1, 0)]
    elif kind == "coin":
        bp = [(0, zc, 1, 0), (0, zc + 0.08 * H, 1, 1), (0, zc + 0.62 * H, 1, 1), (0.0, zc + 0.7 * H, 1, 0),
              (0.06, zc + 0.86 * H, 1, 0), (0.2, zb, 1, 0), (0.85, zb - 0.04 * H, 1, 0), (1.0, zb - 0.2 * H, 1, 0)]
    else:  # rotating: knurled grip ring; the coloured insert is a separate part
        bp = [(0, zc, 0, 0), (0, zc + 0.1 * H, 0, 1), (0, zc + 0.68 * H, 0, 1), (0.03, zc + 0.86 * H, 1, 0),
              (0.1, zb, 1, 0), (0.17, zb - 0.04 * H, 1, 0), (0.2, zb - 0.12 * H, 1, 0)]
    bp.append((1.0, z_dial + 0.3, 1, 0))  # inner wall down to the dial

    def bez_ring(u, z, wgt, N, rad_mod=None, z_mod=None):
        # interpolate between outer bezel outline and the opening outline
        out = []
        for j in range(N):
            t = math.tau * j / N
            r_out = radius_at(b_shape, b_R, b_d0, t)
            r_in = radius_at(o_shape, o_R, o_d, t)
            r = r_out + (r_in - r_out) * u
            zz = z
            if wgt and rad_mod is not None:
                r += rad_mod[0] * wgt * rad_mod[1][j]
                zz += z_mod[0] * wgt * rad_mod[1][j] if z_mod else 0
            out.append((r * math.cos(t), r * math.sin(t), zz))
        return out

    if kind == "fluted":
        nfl = 36 if D < 36 else 48
        g = [-(abs(math.sin(nfl * math.tau * j / N_b / 2)) ** 0.85) for j in range(N_b)]
    elif kind == "coin":
        g = [-(0.5 + 0.5 * math.cos(120 * math.tau * j / N_b)) for j in range(N_b)]
    elif kind == "rotating":
        g = [-(abs(math.sin(60 * math.tau * j / N_b / 2)) ** 0.6) for j in range(N_b)]
    else:
        g = [0.0] * N_b
    amp = {"fluted": 0.42, "coin": 0.13, "rotating": 0.32}.get(kind, 0.0)
    rings = []
    for i, (u, z, _, wgt) in enumerate(bp):
        # modulation along the profile normal (radial for walls, vertical for flats)
        if wgt:
            a = bp[max(0, i - 1)]
            b_ = bp[min(len(bp) - 1, i + 1)]
            du, dz = (b_[0] - a[0]) * bw, b_[1] - a[1]
            ln = math.hypot(du, dz) or 1
            nr, nz = dz / ln, du / ln  # outward-up normal in (r, z)
            rings.append(bez_ring(u, z, wgt, N_b, (amp * nr, g), (amp * nz,)))
        else:
            rings.append(bez_ring(u, z, 0, N_b))
    verts = [v for r_ in rings for v in r_]
    faces = loft_faces(len(rings), N_b)
    mats = band_mats(len(rings), N_b, [m for _, _, m, _ in bp])
    objs.append(mk("bezel", verts, faces, [m_brushed, m_polished], mats, sharp_deg=55))

    accent_rgb = shaders.rgba(p["accent_color"])
    dial_L = lightness(p["dial_color"])
    print_rgb = (0.012, 0.012, 0.012, 1) if dial_L > 0.55 else (0.8, 0.77, 0.7, 1)
    m_print = paint("print", print_rgb, 0.5)

    if rot:
        # sloped insert ring in the dial colour (glossy), with printed minute scale
        ins_u0, ins_u1 = 0.2, 0.96
        ins_rgb = shaders.rgba(p["dial_color"])
        m_ins = paint("insert", ins_rgb, 0.08, 0.0, 1.0)
        z0, z1 = zb - 0.12 * H, zb - 0.45 * H
        ins_rings = [bez_ring(ins_u0, z0 + 0.02, 0, SEG), bez_ring(ins_u1, z1 + 0.02, 0, SEG),
                     bez_ring(ins_u1 + 0.02, z1 - 0.3, 0, SEG)]
        verts = [v for r_ in ins_rings for v in r_]
        objs.append(mk("insert", verts, loft_faces(3, SEG), [m_ins], sharp_deg=30))
        acc = Acc()
        acc_l = Acc()
        for k in range(60):
            t = math.pi / 2 - math.tau * k / 60
            r_o = radius_at(b_shape, b_R, b_d0, t)
            r_i = radius_at(o_shape, o_R, o_d, t)

            def on_slope(f, _ro=r_o, _ri=r_i):
                u = ins_u0 + (ins_u1 - ins_u0) * f
                return _ro + (_ri - _ro) * u, z0 + (z1 - z0) * f + 0.05

            if k == 0:
                # triangle pointing to centre with a lume pip
                fa, fb = 0.12, 0.8
                ra, za = on_slope(fa)
                rb, zb2 = on_slope(fb)
                half = 1.0 + 0.025 * R
                vv = [(-half, ra, za), (half, ra, za), (0.0, rb, zb2)]
                acc.add(vv, [(0, 1, 2)])
                rl, zl = on_slope(0.35)
                dv, df = disc(0.45 + 0.012 * R, 0.06, 16)
                acc_l.add([(x, y + rl, z + zl) for x, y, z in dv], df)
                continue
            big = k % 5 == 0
            if k < 15 or big:
                fa, fb = (0.12, 0.86) if big else (0.55, 0.86)
                ra, za = on_slope(fa)
                rb, zb2 = on_slope(fb)
                wdt = (0.55 if big else 0.22) * (0.6 + 0.012 * R)
                if big and k in (15, 30, 45):
                    wdt *= 1.8
                vv = [(-wdt / 2, ra, za), (wdt / 2, ra, za), (wdt / 2, rb, zb2), (-wdt / 2, rb, zb2)]
                acc.add(xform(vv, math.tau * k / 60), [(0, 1, 2, 3)])
            else:
                ra, za = on_slope(0.75)
                dv, df = disc(0.18 + 0.006 * R, 0.03, 10)
                acc.add(xform([(x, y + ra, z + za) for x, y, z in dv], math.tau * k / 60), df)
        # the printed scale tilts with the insert; rotate each item about the ring tangent
        mprint_ins = paint("insert_print", (0.82, 0.8, 0.74, 1) if lightness(p["dial_color"]) < 0.55 else (0.02, 0.02, 0.02, 1), 0.4)
        o = acc.obj("insert_print", [mprint_ins], sharp_deg=None, recalc=False)
        if o:
            objs.append(o)
        ol = acc_l.obj("insert_pip", [paint("lume", (0.75, 0.78, 0.66, 1), 0.4)], sharp_deg=None)
        if ol:
            objs.append(ol)

    # ---- dial ----------------------------------------------------------------------------
    N_d = SEG
    d_rings = [ring(o_shape, o_R, o_d + 0.4, z_dial - 0.4, N_d), ring(o_shape, o_R, o_d + 0.4, z_dial, N_d),
               ring(o_shape, o_R, o_d + 0.4, z_dial, N_d, scale=0.5), ring(o_shape, o_R, o_d + 0.4, z_dial, N_d, scale=0.02)]
    verts = [v for r_ in d_rings for v in r_]
    objs.append(mk("dial", verts, loft_faces(4, N_d, close_start=True, close_end=True),
                   [dial_mat(p["dial_color"], p["dial_finish"])], sharp_deg=30))

    def r_dial(theta):
        return radius_at(o_shape, o_R, o_d, theta)

    r_min = min(r_dial(math.tau * k / 72) for k in range(72))
    zd = z_dial

    # printed minute track
    acc = Acc()
    track = 0.04 * r_min + 0.35
    for k in range(60):
        a = math.tau * k / 60
        rr = r_dial(math.pi / 2 - a) - 0.35
        big = k % 5 == 0
        ln = track * (1.0 if big else 0.55)
        wd = (0.16 if big else 0.08) * (0.5 + r_min / 30)
        if p["indices"] == "none" and big:
            ln, wd = track * 2.2, wd * 2.4
        v, f = quad(0, 0, zd + 0.012, a, ln, wd, rr - ln)
        acc.add(v, f)
    # a fine ring inside the track
    rr_ring = []
    for j in range(SEG):
        t = math.tau * j / SEG
        r1 = r_dial(t) - 0.35 - track - 0.05
        rr_ring.append((r1, t))
    vv = []
    for r1, t in rr_ring:
        vv.append((r1 * math.cos(t), r1 * math.sin(t), zd + 0.012))
        vv.append(((r1 - 0.07) * math.cos(t), (r1 - 0.07) * math.sin(t), zd + 0.012))
    ff = [(2 * j, 2 * ((j + 1) % SEG), 2 * ((j + 1) % SEG) + 1, 2 * j + 1) for j in range(SEG)]
    acc.add(vv, ff)
    objs.append(acc.obj("dial_print", [m_print], sharp_deg=None, recalc=False))

    # ---- applied indices -------------------------------------------------------------------
    m_tone = tone_mat(p["hand_tone"], metal)
    m_idx = m_polished if p["hand_tone"] in ("metal", "blued") else m_tone
    acc = Acc()
    ind = p["indices"]
    skip = set()
    if p["date"]:
        skip.add(3)
    if p["subdial"] != "none":
        skip.add(6)
    margin = 0.35 + track + 0.45
    ih = 0.3 + 0.004 * R   # applied height
    for h in range(12):
        if h in skip or ind == "none":
            continue
        a = math.tau * h / 12
        r_out = r_dial(math.pi / 2 - a) - margin
        if ind == "batons" or (ind == "roman" and h % 3):
            ln = (0.2 if ind == "batons" else 0.12) * r_min
            hw = 0.034 * r_min * (1.0 if ind == "batons" else 0.7)
            st = [(0, hw), (ln, hw)]
            if h == 0 and ind == "batons":
                for sx in (-1, 1):
                    v, f = blade(st, ih, 0.12)
                    v = [(x + sx * hw * 1.6, y, z) for x, y, z in v]
                    acc.add(xform([(x, y + r_out - ln, z + zd) for x, y, z in v], a), f)
            else:
                v, f = blade(st, ih, 0.12 if ind == "batons" else 0.06)
                acc.add(xform([(x, y + r_out - ln, z + zd) for x, y, z in v], a), f)
        elif ind == "dots":
            rd = 0.05 * r_min * (1.35 if h % 3 == 0 else 1.0)
            v, f = disc(rd, ih * 0.7, 20, dome=rd * 0.35)
            acc.add(xform([(x, y + r_out - rd, z + zd) for x, y, z in v], a), f)
            if h == 0:
                v, f = disc(rd * 0.6, ih * 0.7, 16, dome=rd * 0.25)
                acc.add(xform([(x, y + r_out - 3.3 * rd, z + zd) for x, y, z in v], a), f)
        else:  # roman numerals at 12, 3, 6, 9 built from bars, with rules above and below
            glyph = {0: "XII", 3: "III", 6: "VI", 9: "IX"}[h]
            gh = 0.17 * r_min
            sw = 0.13 * gh
            bars = []
            x = 0.0
            for ch in glyph:
                if ch == "I":
                    bars.append(((x + sw / 2, 0.0), (x + sw / 2, gh)))
                    x += sw + 0.22 * gh
                elif ch == "V":
                    bars += [((x, gh), (x + 0.28 * gh, 0.0)), ((x + 0.56 * gh, gh), (x + 0.28 * gh, 0.0))]
                    x += 0.56 * gh + 0.22 * gh
                else:  # X
                    bars += [((x, gh), (x + 0.56 * gh, 0.0)), ((x + 0.56 * gh, gh), (x, 0.0))]
                    x += 0.56 * gh + 0.22 * gh
            width = x - 0.22 * gh
            bars += [((-0.08 * gh, gh + 0.07 * gh), (width + 0.08 * gh, gh + 0.07 * gh)),
                     ((-0.08 * gh, -0.07 * gh), (width + 0.08 * gh, -0.07 * gh))]
            for (x0, y0), (x1, y1) in bars:
                L = math.hypot(x1 - x0, y1 - y0)
                ang = math.atan2(x1 - x0, y1 - y0)
                thin = sw * (0.45 if y0 == y1 else 1.0)
                v, f = blade([(0, thin / 2), (L, thin / 2)], ih * 0.8)
                v = xform(v, ang, (x0 - width / 2, y0 - gh / 2, 0))
                # glyph upright when read from the centre: local +y points outward
                acc.add(xform([(x, y + r_out - gh / 2 - 0.1 * gh, z + zd) for x, y, z in v], a), f)
    if acc.f:
        objs.append(acc.obj("indices", [m_idx], sharp_deg=30))

    # ---- date window ------------------------------------------------------------------------
    if p["date"]:
        rdw = r_dial(0.0) - margin - 0.06 * r_min
        wwin, hwin = 0.2 * r_min + 0.6, 0.15 * r_min + 0.5
        cx = rdw - wwin / 2
        acc = Acc()
        v, f = box_frame(Vector((cx, 0, zd + 0.02)), X, Vector((0, 1, 0)), Vector((0, 0, 1)), wwin, hwin, 0.04)
        acc.add(v, f)
        objs.append(acc.obj("date_disc", [paint("date_white", (0.78, 0.76, 0.72, 1), 0.45)], sharp_deg=None))
        fr = Acc()
        for (x0, y0, x1, y1) in [(-1, -1, 1, -1), (1, -1, 1, 1), (1, 1, -1, 1), (-1, 1, -1, -1)]:
            pa = Vector((cx + x0 * wwin / 2, y0 * hwin / 2, zd))
            pb = Vector((cx + x1 * wwin / 2, y1 * hwin / 2, zd))
            T = (pb - pa).normalized()
            Bv = Vector((0, 0, 1)).cross(T)
            v, f = box_frame((pa + pb) / 2 + Bv * 0.18, T, Bv, Vector((0, 0, 1)), (pb - pa).length + 0.72, 0.36, ih * 1.2)
            fr.add([(x, y, z + ih * 0.6) for x, y, z in v], f)
        objs.append(fr.obj("date_frame", [m_polished], sharp_deg=30))
        cu = bpy.data.curves.new("date_txt", "FONT")
        cu.body = str(1 + (design.get("seed", 7) % 28))
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
        cu.size = hwin * 0.78 * MM
        cu.extrude = 0.01 * MM
        to = geo.link(bpy.data.objects.new("date_txt", cu))
        to.location = (cx * MM, 0, (zd + 0.07) * MM)
        tm = geo.to_mesh(to, "date_digits")
        tm.data.materials.append(paint("date_ink", (0.01, 0.01, 0.01, 1), 0.5))
        objs.append(tm)

    # ---- subdial ----------------------------------------------------------------------------
    sub_c = None
    if p["subdial"] != "none":
        sy = -0.48 * r_min
        rs = 0.25 * r_min
        sub_c = (0.0, sy)
        v, f = disc(rs, 0.03, 96)
        sm = dial_mat(p["dial_color"], "grained", (0.0, sy), name="subdial")
        objs.append(mk("subdial", [(x, y + sy, z + zd) for x, y, z in v], f, [sm], sharp_deg=None))
        acc = Acc()
        for k in range(60):
            a = math.tau * k / 60
            big = k % 5 == 0
            if not big and k % 1:
                continue
            ln = rs * (0.2 if big else 0.1)
            v, f = quad(0, sy, zd + 0.045, a, ln, 0.1 if big else 0.05, rs * 0.92 - ln)
            acc.add(v, f)
        # fine ring
        vv = []
        for j in range(96):
            t = math.tau * j / 96
            for rr in (rs * 0.98, rs * 0.94):
                vv.append((rr * math.cos(t), sy + rr * math.sin(t), zd + 0.045))
        acc.add(vv, [(2 * j, 2 * ((j + 1) % 96), 2 * ((j + 1) % 96) + 1, 2 * j + 1) for j in range(96)])
        objs.append(acc.obj("subdial_print", [m_print], sharp_deg=None, recalc=False))

    # ---- hands at 10:10 ---------------------------------------------------------------------
    style = p["hands"]
    hour_L, min_L = 0.6 * r_min, 0.9 * r_min
    th = 0.22

    def stations(kind, L, w):
        if kind == "baton":
            return [(-0.1 * L, 0.75 * w), (0.0, 0.75 * w), (0.02 * L, w * 0.6), (L * 0.98, w * 0.6), (L, w * 0.45)], 0.0
        if kind == "dauphine":
            return [(-0.12 * L, 0.55 * w), (0.0, 0.9 * w), (0.16 * L, 1.2 * w), (L, 0.02)], 0.16
        if kind == "leaf":
            st = []
            for i in range(13):
                f = i / 12
                st.append((f * L, max(0.02, 1.15 * w * math.sin(math.pi * min(1.0, 0.04 + f) ** 0.75) ** 0.9)))
            return [(-0.1 * L, 0.35 * w)] + st, 0.06
        # sword
        return [(-0.1 * L, 0.45 * w), (0.0, 0.6 * w), (0.12 * L, w), (0.86 * L, 0.82 * w), (L, 0.02)], 0.1

    hw_h = 0.07 * r_min if style != "baton" else 0.06 * r_min
    hw_m = 0.05 * r_min if style != "baton" else 0.045 * r_min
    acc = Acc()
    st, ridge = stations(style, hour_L, hw_h)
    v, f = blade(st, th, ridge)
    acc.add(xform(v, math.radians(305), (0, 0, zd + 0.55)), f)
    st, ridge = stations(style, min_L, hw_m)
    v, f = blade(st, th, ridge)
    acc.add(xform(v, math.radians(60), (0, 0, zd + 0.95)), f)
    v, f = disc(0.9 + 0.02 * r_min, 0.3, 24)
    acc.add([(x, y, z + zd + 0.5) for x, y, z in v], f)
    objs.append(acc.obj("hands", [m_tone], sharp_deg=30))

    # seconds
    sec_mat = paint("seconds", accent_rgb, 0.3, 0.0, 0.5) if p["accent_seconds"] else m_tone
    acc = Acc()
    if sub_c is None:
        Ls = 0.95 * r_min
        st = [(-0.3 * Ls, 0.1), (-0.29 * Ls, 0.5), (-0.18 * Ls, 0.5), (-0.17 * Ls, 0.13), (0.0, 0.16), (Ls, 0.06)]
        v, f = blade(st, 0.15)
        acc.add(xform(v, math.radians(222), (0, 0, zd + 1.3)), f)
        v, f = disc(0.55, 0.25, 20)
        acc.add([(x, y, z + zd + 1.42) for x, y, z in v], f)
    else:
        Ls = 0.85 * rs
        st = [(-0.25 * Ls, 0.12), (0.0, 0.12), (Ls, 0.05)]
        v, f = blade(st, 0.12)
        acc.add(xform(v, math.radians(235), (0, sub_c[1], zd + 0.25)), f)
        v, f = disc(0.4, 0.22, 16)
        acc.add([(x, y + sub_c[1], z + zd + 0.2) for x, y, z in v], f)
    objs.append(acc.obj("seconds", [sec_mat], sharp_deg=30))

    # ---- crystal --------------------------------------------------------------------------
    z_cb = zb - 0.55
    z_ce = Th - h_dome
    c_rings = [ring(o_shape, o_R, o_d + 0.05, z_cb, SEG), ring(o_shape, o_R, o_d + 0.05, z_ce - 0.12, SEG),
               ring(o_shape, o_R, o_d - 0.1, z_ce, SEG)]
    for k in range(1, 9):
        sc = 1 - k / 9
        c_rings.append(ring(o_shape, o_R, o_d - 0.1, z_ce + h_dome * (1 - sc ** 2), SEG, scale=sc))
    verts = [v for r_ in c_rings for v in r_]
    cr = mk("crystal", verts, loft_faces(len(c_rings), SEG, close_start=True, close_end=True), [crystal_mat()],
            sharp_deg=60)
    cr.visible_shadow = False
    objs.append(cr)

    # ---- crown ----------------------------------------------------------------------------
    cz = (band_bot + band_top) / 2
    xr = radius_at(shape, R, 0.0, 0.0)
    ck = p["crown"]
    cr_r, cr_l, ngro = {"small": (1.9 + 0.02 * D, 2.0, 28), "onion": (2.4 + 0.03 * D, 2.8, 14),
                        "flat": (2.6 + 0.04 * D, 1.5, 44), "large": (2.9 + 0.045 * D, 3.0, 24)}[ck]
    cr_r = min(cr_r, 0.42 * (band_top - band_bot) + 1.6)
    segc = 4 * ngro if ck != "onion" else 6 * ngro
    a_prof = []  # (axial, radius, groove weight)
    if ck == "onion":
        for i in range(13):
            f = i / 12
            a_prof.append((f * cr_l, max(0.05, cr_r * (0.55 + 0.45 * math.sin(math.pi * min(1, f * 0.95 + 0.05)) ** 0.7)), 1.0))
        a_prof.append((cr_l + 0.01, 0.05, 0))
    else:
        a_prof = [(0.0, 1.1, 0), (0.25, cr_r * 0.8, 0), (0.45, cr_r, 1), (cr_l - 0.45, cr_r, 1),
                  (cr_l - 0.2, cr_r * 0.9, 0), (cr_l, cr_r * 0.72, 0), (cr_l, 0.05, 0)]
    gro_amp = 0.12 + 0.02 * cr_r if ck != "onion" else 0.22
    verts = []
    x0 = xr + 0.7
    for a, rr, wgt in a_prof:
        for j in range(segc):
            phi = math.tau * j / segc
            gg = (abs(math.sin(ngro * phi / 2)) ** 0.7) if ck != "onion" else (0.5 - 0.5 * math.cos(ngro * phi))
            r2 = rr - gro_amp * wgt * gg
            verts.append((x0 + a, r2 * math.cos(phi), cz + r2 * math.sin(phi)))
    faces = loft_faces(len(a_prof), segc, close_end=True)
    objs.append(mk("crown", verts, faces, [m_polished], sharp_deg=50))
    tv, tf = tube([(xr - 1.5, 0, cz), (x0 + 0.1, 0, cz)], 1.05, seg=20)
    objs.append(mk("crown_tube", tv, tf, [m_polished], sharp_deg=50))
    if ck == "large" and rot:
        # crown guards
        acc = Acc()
        for sy in (-1, 1):
            v, f = box_frame(Vector((xr + 0.4, sy * (cr_r + 1.0), cz)), X, Vector((0, 1, 0)), Vector((0, 0, 1)),
                             2.8, 1.6, min(4.0, band_top - band_bot + 1.0))
            acc.add(v, f)
        g_ = acc.obj("crown_guards", [m_brushed], sharp_deg=None)
        bev = g_.modifiers.new("bevel", "BEVEL")
        bev.width = 0.5 * MM
        bev.segments = 3
        objs.append(g_)

    # ---- lugs -----------------------------------------------------------------------------
    strap = p["strap"]
    lw = max(12.0, min(24.0, round(0.5 * D if shape not in ("tonneau",) else 0.56 * D)))
    if shape == "square":
        lw = min(lw, 2 * 0.86 * R - 4.0)
    lt = max(2.2, 0.08 * D)
    xl = lw / 2 + lt / 2
    L_lug = (0.11 * D + 0.5) * p["lug_length"]
    y_edge_c = radius_at(shape, R, 0.0, math.pi / 2)
    y_tip = y_edge_c + L_lug
    lugk = p["lugs"]
    h0 = max(2.4, 0.42 * zc)
    if lugk == "wire":
        z_sb = max(1.6, 0.3 * zc)
    else:
        drop = (0.45 * h0 + 0.1 * L_lug) if lugk in ("curved", "hooded") else 0.2 * h0
        z1 = zc - 0.25 - h0 / 2 - drop
        z_sb = z1 - 0.1
    y_sb = y_tip - 1.5

    def y_edge(x):
        # outline y extent at |x|
        best = 0.0
        for k in range(720):
            t = math.tau * k / 720
            r_ = radius_at(shape, R, 0.0, t)
            if abs(abs(r_ * math.cos(t)) - x) < 0.25 and r_ * math.sin(t) > 0:
                best = max(best, r_ * math.sin(t))
        return best or y_edge_c * 0.8

    acc = Acc()
    for sgn in (1, -1):  # 12 o'clock and 6 o'clock ends
        if lugk == "wire":
            xw = lw / 2 + 0.75
            ye = y_edge(xw) - 1.0
            zt = max(1.6, 0.35 * zc)
            pts = []
            for i in range(9):
                f = i / 8
                pts.append((xw, sgn * (ye + (y_tip - 0.8 - ye) * f), zt - (zt - z_sb) * f ** 2))
            for i in range(1, 12):
                a = math.pi * i / 12
                pts.append((xw * math.cos(a), sgn * (y_tip - 0.8 + 0.8 * math.sin(a)), z_sb))
            for i in range(9):
                f = 1 - i / 8
                pts.append((-xw, sgn * (ye + (y_tip - 0.8 - ye) * f), zt - (zt - z_sb) * f ** 2))
            v, f = tube(pts, 0.62, seg=12)
            acc.add(v, f, 1)
            continue
        for sx in ((1, -1) if lugk != "hooded" else (0,)):
            x = sx * xl
            wid = lt if lugk != "hooded" else lw + 2 * lt
            ye = y_edge(abs(x) if lugk != "hooded" else xl) - 2.2
            z0 = zc - 0.25 - h0 / 2
            z1 = z_sb + 0.1
            steps = 16
            P0, P2 = Vector((x, sgn * ye, z0)), Vector((x, sgn * y_tip, z1))
            P1 = Vector((x, sgn * (ye + (y_tip - ye) * (0.75 if lugk in ("curved", "hooded") else 0.5)),
                         z0 if lugk != "straight" else (z0 + z1) / 2))
            verts_l, secs = [], []
            M = 0
            for i in range(steps + 1):
                f = i / steps
                Pp = P0 * (1 - f) ** 2 + P1 * 2 * f * (1 - f) + P2 * f * f
                T = (P1 - P0) * 2 * (1 - f) + (P2 - P1) * 2 * f
                T.normalize()
                Nn = X.cross(T)
                if Nn.z < 0:
                    Nn = -Nn
                hh = h0 * (1 - 0.3 * f) if lugk != "hooded" else h0 * (1 - 0.25 * f)
                if lugk == "hooded":
                    hh = min(hh, 0.6 * h0 + 0.4)
                ww = wid * (1 - 0.06 * f)
                # rounded-rect section with chamfered top edges (polished bevels)
                ch = min(0.35 * ww, 0.3 * hh, 0.9)
                sec = [(ww / 2, -hh / 2), (ww / 2, hh / 2 - ch), (ww / 2 - ch * 0.35, hh / 2 - ch * 0.2),
                       (ww / 2 - ch, hh / 2), (-ww / 2 + ch, hh / 2), (-ww / 2 + ch * 0.35, hh / 2 - ch * 0.2),
                       (-ww / 2, hh / 2 - ch), (-ww / 2, -hh / 2)]
                if lugk == "hooded":
                    sec = [(ww / 2, hh / 2 - ch * 2), (ww / 2 - ch * 0.5, hh / 2 - ch * 0.4), (ww / 2 - ch * 2, hh / 2),
                           (-ww / 2 + ch * 2, hh / 2), (-ww / 2 + ch * 0.5, hh / 2 - ch * 0.4), (-ww / 2, hh / 2 - ch * 2),
                           (-ww / 2, -hh / 2 + 0.6), (ww / 2, -hh / 2 + 0.6)]
                M = len(sec)
                for b, n in sec:
                    verts_l.append(tuple(Pp + X * b + Nn * (n + (0.25 * hh if lugk == "hooded" else 0))))
            faces = []
            for i in range(steps):
                for j in range(M):
                    a, b = i * M + j, i * M + (j + 1) % M
                    faces.append((a, b, b + M, a + M))
            faces.append(tuple(reversed(range(M))))
            faces.append(tuple(range(steps * M, (steps + 1) * M)))
            # material: top facets polished, flanks brushed
            mats_l = []
            for i in range(steps):
                for j in range(M):
                    mats_l.append(1 if j in (1, 2, 4, 5) else 0)
            mats_l += [0, 0]
            o = len(acc.v)
            acc.v.extend(verts_l)
            acc.f.extend(tuple(q + o for q in f_) for f_ in faces)
            acc.m.extend(mats_l)
    lugs_obj = acc.obj("lugs", [m_brushed, m_polished], sharp_deg=50)
    if lugs_obj:
        objs.append(lugs_obj)
    # spring bars (visible as a thin line between lugs when the strap is lifted)
    if lugk != "wire":
        acc = Acc()
        for sgn in (1, -1):
            v, f = tube([(-lw / 2 - 0.3, sgn * y_sb, z_sb), (lw / 2 + 0.3, sgn * y_sb, z_sb)], 0.7, seg=12)
            acc.add(v, f)
        objs.append(acc.obj("spring_bars", [m_brushed], sharp_deg=None))

    # ---- strap ------------------------------------------------------------------------------
    a_loop = y_sb + 3.5 + 0.04 * D
    b_loop = 15.0 + 0.1 * D
    loop = Loop(a_loop, b_loop, 2.7, y_sb, z_sb)
    Ls = loop.L
    objs += build_strap(p, loop, lw, metal, m_brushed, m_polished)

    # ---- stand it up: dial to camera ---------------------------------------------------------
    rot_m = Matrix.Rotation(math.radians(90 - TILT), 4, "X")
    for o in objs:
        o.matrix_world = rot_m @ o.matrix_world
    del Ls
    return objs


def build_strap(p, loop: Loop, lw: float, metal: str, m_brushed, m_polished) -> list:
    strap = p["strap"]
    Ls = loop.L
    objs = []
    w0 = lw - 0.3
    if strap == "bracelet":
        acc_b, acc_p = Acc(), Acc()
        pitch_target = 6.0 + 0.04 * lw
        s0, s1 = 2.2, Ls - 2.2
        n = max(8, round((s1 - s0) / pitch_target))
        pitch = (s1 - s0) / n
        thick = 3.4 + 0.04 * lw
        wc = 0.36 * w0
        wo = (w0 - wc) / 2 - 0.35
        for i in range(n):
            sm = s0 + pitch * (i + 0.5)
            P, T, N = loop.at(sm)
            v, f = box_frame(P + N * 0.25, T, X, N, pitch - 0.35, wc, thick + 0.5)
            acc_p.add(v, f)
            # outer links are offset by half a pitch, like a real three-row bracelet
            P2, T2, N2 = loop.at(sm + pitch / 2 if i < n - 1 else sm)
            for sx in (-1, 1):
                v, f = box_frame(P2 + X * (sx * (wc / 2 + 0.35 + wo / 2)), T2, X, N2,
                                 pitch - 0.3 if i < n - 1 else pitch * 0.5, wo, thick)
                acc_b.add(v, f)
        # end links filling the lug gap
        for sm in (0.2, Ls - 0.2):
            P, T, N = loop.at(sm)
            v, f = box_frame(P + N * 0.15, T, X, N, 4.2, w0, thick + 0.4)
            acc_b.add(v, f)
        # fold-over clasp on the back
        P, T, N = loop.at(Ls * 0.56)
        v, f = box_frame(P + N * (thick / 2 + 0.55), T, X, N, 24.0, w0 * 0.88, 1.2)
        acc_p.add(v, f)
        for acc, m, name in ((acc_b, m_brushed, "links_brushed"), (acc_p, m_polished, "links_polished")):
            o = acc.obj(name, [m], sharp_deg=None, recalc=True)
            bev = o.modifiers.new("bevel", "BEVEL")
            bev.width = 0.55 * MM
            bev.segments = 3
            bev.limit_method = "ANGLE"
            objs.append(o)
        return objs

    if strap == "mesh":
        acc = Acc()
        strap_piece(acc, loop, -1.5, Ls + 1.5, lambda s: w0, lambda s: 2.3, lambda s: 0.0, 260, 0.0, 0, 0)
        objs.append(acc.obj("mesh_strap", [milanese(metal)], sharp_deg=None))
        acc = Acc()
        for sm, ln in ((0.6, 3.2), (Ls - 0.6, 3.2), (Ls * 0.56, 22.0)):
            P, T, N = loop.at(sm)
            v, f = box_frame(P + N * (0.3 if ln > 5 else 0.0), T, X, N, ln, w0 + 0.4, 3.0 if ln < 5 else 3.2)
            acc.add(v, f)
        o = acc.obj("mesh_ends", [m_polished], sharp_deg=None)
        bev = o.modifiers.new("bevel", "BEVEL")
        bev.width = 0.5 * MM
        bev.segments = 3
        objs.append(o)
        return objs

    # two-piece strap with a tang buckle
    col = p["strap_color"]
    mat_id = {"leather": "calf_smooth", "pebbled": "leather_pebbled", "suede": "suede", "nylon": "nylon_tech",
              "rubber": "rubber"}[strap]
    m_strap = shaders.get(mat_id, col)
    m_edge = edge_paint(col) if strap in ("leather", "pebbled") else m_strap
    t_lug, t_end, crown = {"leather": (3.6, 2.7, 0.35), "pebbled": (3.6, 2.8, 0.3), "suede": (3.2, 2.6, 0.3),
                           "nylon": (1.5, 1.4, 0.05), "rubber": (4.2, 3.5, 0.4)}[strap]
    wb = 0.8 * w0 if strap != "nylon" else w0
    sA = 0.4 * Ls                     # buckle end of the short piece
    tail = 0.24 * Ls                  # how far the long piece runs back over the short one
    s_tail = sA - tail

    def wA(s):
        return w0 + (wb - w0) * max(0.0, min(1.0, s / sA))

    def wB(s):
        base = w0 + (wb - w0) * max(0.0, min(1.0, (Ls - s) / (Ls - sA)))
        # rounded tip
        r = base / 2
        if s < s_tail + r:
            q = (s_tail + r - s) / r
            base = base * math.sqrt(max(0.0, 1 - q * q))
        return base

    def tA(s):
        return t_lug + (t_end - t_lug) * max(0.0, min(1.0, s / sA))

    def tB(s):
        return t_lug + (t_end - t_lug) * max(0.0, min(1.0, (Ls - s) / (Ls - sA)))

    def oB(s):
        return _smoothstep(sA + 7.0, sA - 1.0, s) * (tA(s) / 2 + tB(s) / 2 + 0.1)

    acc = Acc()
    strap_piece(acc, loop, -1.8, sA, wA, tA, lambda s: 0.0, 120, crown, 0, 1)
    strap_piece(acc, loop, s_tail, Ls + 1.8, wB, tB, oB, 300, crown, 0, 1)
    objs.append(acc.obj("strap", [m_strap, m_edge], sharp_deg=60))

    # stitching
    if p["stitch"] != "none" and strap in ("leather", "pebbled", "suede"):
        if p["stitch"] == "contrast":
            srgb = shaders.rgba(p["dial_color"])
            if abs(lightness(p["dial_color"]) - lightness(col)) < 0.15:
                srgb = (0.75, 0.7, 0.6, 1) if lightness(col) < 0.5 else (0.05, 0.04, 0.03, 1)
        else:
            srgb = shaders.rgba(col, 1.35 if lightness(col) < 0.5 else 0.75)
        acc = Acc()
        step = 2.7

        def stitch_row(s_a, s_b, wfn, nfn):
            s = s_a
            sgn = 1 if s_b > s_a else -1
            while (s - s_b) * sgn < 0:
                P, T, N = loop.at(s)
                for sx in (-1, 1):
                    b = sx * (wfn(s) / 2 - 1.25)
                    Tt = (T * math.cos(0.35) + X * math.sin(0.35) * sx).normalized()
                    v, f = capsule(P + X * b + N * nfn(s), Tt, X, N, 0.85, 0.3, 0.2)
                    acc.add(v, f)
                s += step * sgn

        stitch_row(2.0, sA - 3.0, wA, lambda s: tA(s) / 2 + 0.02)
        stitch_row(Ls - 2.0, s_tail + w0 * 0.5 + 1.5, wB, lambda s: oB(s) + tB(s) / 2 + 0.02)
        so = acc.obj("stitches", [stitch_mat(srgb)], sharp_deg=None, recalc=False)
        objs.append(so)

    # holes in the long piece, beyond the buckle
    acc = Acc()
    for k in range(1, 6):
        s = sA - 1.5 - 6.5 * k
        if s < s_tail + w0 * 0.6:
            break
        P, T, N = loop.at(s)
        v, f = disc(0.85, 0.06, 16)
        n = oB(s) + tB(s) / 2 + 0.03
        frame = Matrix((T, X, N)).transposed()
        acc.add([tuple(P + N * n + frame @ Vector((x, y, z))) for x, y, z in v], f)
    if acc.f:
        objs.append(acc.obj("holes", [paint("hole", (0.004, 0.003, 0.003, 1), 0.8)], sharp_deg=None, recalc=False))

    # keepers around both layers
    acc = Acc()
    for sk in (sA - 6.0, sA - 17.0):
        if sk < s_tail + 6:
            continue
        P, T, N = loop.at(sk)
        wk = wA(sk) / 2 + 0.6
        n_lo, n_hi = -tA(sk) / 2 - 0.45, oB(sk) + tB(sk) / 2 + 0.45
        pts = []
        rc = 0.9
        corners = [(wk - rc, n_hi - rc, 0), (-wk + rc, n_hi - rc, 1), (-wk + rc, n_lo + rc, 2), (wk - rc, n_lo + rc, 3)]
        for cb, cn, q in corners:
            for i in range(5):
                a = math.pi / 2 * (q + i / 4)
                pts.append((cb + rc * math.cos(a), cn + rc * math.sin(a), math.cos(a), math.sin(a)))
        M = len(pts)
        verts = []
        kt, kw = 0.75, 3.6 if strap != "nylon" else 2.4
        for ds in (-kw / 2, kw / 2):
            for b, n, cb, cn in pts:
                for off in (0.0, kt):
                    verts.append(tuple(P + T * ds + X * (b + cb * off) + N * (n + cn * off)))
        faces = []
        for half in (0, 1):
            o = half * M * 2
            for j in range(M):
                j2 = (j + 1) % M
                faces.append((o + 2 * j, o + 2 * j2, o + 2 * j2 + 1, o + 2 * j + 1))
        for j in range(M):
            j2 = (j + 1) % M
            for off in (0, 1):
                faces.append((2 * j + off, 2 * j2 + off, 2 * M + 2 * j2 + off, 2 * M + 2 * j + off))
        acc.add(verts, faces)
    if acc.f:
        objs.append(acc.obj("keepers", [m_strap], sharp_deg=50))

    # tang buckle
    shape_b = p["buckle"]
    bw_ = wb / 2 + 1.7
    s_lo, s_hi = sA - 1.0, sA + (9.0 if shape_b != "bar" else 7.0)
    n_f = tA(sA) / 2 + tB(sA) + 0.5
    rc = {"round": 3.2, "square": 1.0, "bar": 0.6}[shape_b]
    pts = []
    corners = [(bw_ - rc, s_hi - rc, 0), (-bw_ + rc, s_hi - rc, 1), (-bw_ + rc, s_lo + rc, 2), (bw_ - rc, s_lo + rc, 3)]
    for cb, cs, q in corners:
        for i in range(7):
            a = math.pi / 2 * (q + i / 6)
            pts.append((cb + rc * math.cos(a), cs + rc * math.sin(a)))
    pts3 = []
    for b, s in pts:
        P, T, N = loop.at(s)
        pts3.append(tuple(P + X * b + N * n_f))
    rad = {"round": 0.85, "square": 0.75, "bar": 0.7}[shape_b]
    sq = (1.0, 1.0) if shape_b == "round" else (1.35, 0.75)
    v, f = tube(pts3, rad, closed=True, seg=14, b0=X, squash=sq)
    acc = Acc()
    acc.add(v, f)
    # tang
    tp = []
    for i in range(10):
        s = s_lo + 0.2 + (s_hi - s_lo - 0.3) * i / 9
        P, T, N = loop.at(s)
        lift = 0.25 + 0.3 * math.sin(math.pi * i / 9)
        tp.append(tuple(P + N * (n_f + lift)))
    v, f = tube(tp, lambda f_: 0.55 * (1 - 0.35 * f_), seg=10, b0=X)
    acc.add(v, f)
    objs.append(acc.obj("buckle", [m_polished], sharp_deg=None))
    return objs
