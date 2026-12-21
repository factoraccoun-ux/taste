"""Sunglasses builder.

The front is designed in 2D as a signed distance field (two rims, a bridge, end pieces, all
smooth-unioned like a front cut from one acetate sheet), contoured with marching squares and
extruded as a Blender curve with a real edge profile. Metal fronts are lofted wire. Lenses are
curved glass with a groove edge, tinted (solid or gradient) and optionally mirrored; their
shadows carry the tint. Temples taper and bend behind the ear.

Posed like a product photograph: temples open, resting on the bottom of the rims and the
temple tips, front facing -Y. Built in millimetres, converted to metres at the end.
"""
from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import geo
import shaders
from taste_engine.palette import linear_rgb

CAMERA = {"lens": 100, "elevation": 11, "azimuth": -26}

MM = 0.001
METALS = {"gold_18k", "silver", "gunmetal", "steel_polished", "brass_aged", "blackened_steel", "rose_gold"}
MIRROR_RGB = {"silver": (0.80, 0.82, 0.84), "gold": (0.95, 0.70, 0.30), "blue": (0.10, 0.32, 0.95),
              "rose": (0.95, 0.42, 0.50)}


# ----------------------------------------------------------------------------- 2D outline

def _resample(pts: np.ndarray, n: int) -> np.ndarray:
    closed = np.vstack([pts, pts[:1]])
    seg = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, s[-1], n, endpoint=False)
    return np.stack([np.interp(t, s, closed[:, 0]), np.interp(t, s, closed[:, 1])], axis=1)


def _area(pts: np.ndarray) -> float:
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def _rounded_polygon(verts: list[tuple[float, float]], r, steps: int = 24) -> np.ndarray:
    """Polygon with filleted corners; r is one radius or one per corner (clamped to fit)."""
    out = []
    n = len(verts)
    radii = list(r) if isinstance(r, (list, tuple)) else [r] * n
    for i in range(n):
        p0, p1, p2 = np.array(verts[i - 1], float), np.array(verts[i], float), np.array(verts[(i + 1) % n], float)
        d1, d2 = p0 - p1, p2 - p1
        l1, l2 = np.linalg.norm(d1), np.linalg.norm(d2)
        d1 /= l1
        d2 /= l2
        ang = math.acos(max(-1.0, min(1.0, float(d1 @ d2))))
        t = min(radii[i] / math.tan(ang / 2), 0.49 * l1, 0.49 * l2)
        r = t * math.tan(ang / 2)
        a, b = p1 + d1 * t, p1 + d2 * t
        bis = d1 + d2
        bis /= np.linalg.norm(bis)
        c = p1 + bis * (r / math.sin(ang / 2))
        a0, a1 = math.atan2(*(a - c)[::-1]), math.atan2(*(b - c)[::-1])
        da = (a1 - a0 + math.pi) % math.tau - math.pi
        for k in range(steps + 1):
            th = a0 + da * k / steps
            out.append((c[0] + r * math.cos(th), c[1] + r * math.sin(th)))
    return np.array(out)


def _smooth_loop(pts: np.ndarray, sigma_mm: float) -> np.ndarray:
    """Gaussian smoothing along a closed outline (removes fillet tangency kinks)."""
    pts = _resample(pts, 720)
    step = float(np.mean(np.linalg.norm(np.diff(pts, axis=0), axis=1)))
    k = max(1, int(3 * sigma_mm / step))
    x = np.arange(-k, k + 1) * step
    g = np.exp(-0.5 * (x / sigma_mm) ** 2)
    g /= g.sum()
    out = np.empty_like(pts)
    for c in range(2):
        ext = np.concatenate([pts[-k:, c], pts[:, c], pts[:k, c]])
        out[:, c] = np.convolve(ext, g, mode="valid")
    return out


def lens_outline(p: dict, n: int = 320) -> np.ndarray:
    """Right-hand lens (viewer's right) centred on its bounding box, in mm. u outward, v up."""
    s = p["lens_shape"]
    lw, lh = p["lens_width"], p["lens_height"]
    corner, up = p["corner"], p["upsweep"]
    t = np.linspace(0, math.tau, 1440, endpoint=False)
    c, sn = np.cos(t), np.sin(t)

    def se(nu, nv=None):
        nv = nv or nu
        return np.sign(c) * np.abs(c) ** (2 / nu), np.sign(sn) * np.abs(sn) ** (2 / nv)

    if s == "cat_eye":
        a, b = lw / 2, lh / 2
        wing = 0.72 + 0.4 * up
        verts = [(-1.0, 0.5), (-0.55, 0.9), (1.04, wing), (0.97, -0.1), (0.42, -1.0), (-0.72, -0.86)]
        radii = [0.5, 0.9, 0.06 + 0.22 * (1 - up) + 0.12 * corner, 0.55, 0.75, 0.6]
        pts = _smooth_loop(_rounded_polygon([(x * a, y * b) for x, y in verts], [r * b for r in radii]), 1.2)
        u, v = pts[:, 0] / a, pts[:, 1] / b
    elif s == "aviator":
        a, b = lw / 2, lh / 2
        verts = [(-1.0, 0.82), (0.9, 1.0), (1.0, 0.15), (0.6, -0.68), (-0.3, -1.0), (-1.0, -0.5)]
        radii = [0.3 + 0.2 * corner, 0.5, 0.8, 1.4, 1.0, 0.7]
        pts = _smooth_loop(_rounded_polygon([(x * a, y * b) for x, y in verts], [r * b for r in radii]), 1.6)
        u, v = pts[:, 0] / a, pts[:, 1] / b
    elif s == "hexagon":
        a, b = lw / 2, lh / 2
        k = 0.5
        verts = [(a, 0), (a * k, b), (-a * k, b), (-a, 0), (-a * k, -b), (a * k, -b)]
        pts = _rounded_polygon(verts, 1.0 + corner * 7.0)
        u, v = pts[:, 0] / a, pts[:, 1] / b
        lift = 0.1 * up
        v = v + lift * ((u + 1) / 2) ** 2 * (0.6 + 0.4 * v)
    else:
        if s == "round":
            u, v = se(2.0)
        elif s == "panto":
            u, v = se(2.0, 2.0)
            top = sn > 0
            u2, v2 = se(2.0, 2.3 + 0.6 * (1 - corner))
            u, v = np.where(top, u2, u), np.where(top, v2, v)
            u = u * (1 - 0.05 * np.maximum(0, -v))
        elif s in ("square", "rectangle"):
            u, v = se(2.6 + (1 - corner) * 5.0)
        elif s == "oversized":
            u, v = se(2.3 + (1 - corner) * 3.0)
            u = u * (1 - 0.1 * np.maximum(0, -v))
        elif s == "d_frame":
            nt = 3.2 + (1 - corner) * 4.5
            ut, vt = se(nt)
            ub, vb = se(2.3, 2.1)
            top = sn > 0
            u, v = np.where(top, ut, ub), np.where(top, vt, vb)
            u = u * (1 - 0.08 * np.maximum(0, -v))
        elif s == "cat_eye":
            u, v = se(2.4)  # replaced below by a drawn outline
        elif s == "aviator":
            ut, vt = se(2.3, 3.2)
            ub, vb = se(2.1)
            top = sn > 0
            u, v = np.where(top, ut, ub), np.where(top, vt, vb)
            inner = np.clip((1 - u) / 2, 0, 1)
            v = np.where(v < 0, v * (1 + 0.3 * inner ** 1.4), v * (1 - 0.14 * np.maximum(0, -u)))
            u = u * (1 + 0.05 * v)
        else:
            u, v = se(2.2)
        # common: outer-top lift (cat-eye wing, trapezoid brow)
        lift = (0.42 if s == "cat_eye" else 0.12) * up
        w = np.clip((u + 1) / 2, 0, 1) ** 2.6
        v = v + lift * w * (0.55 + 0.45 * v)
        if s == "cat_eye":
            u = u + 0.1 * up * np.maximum(0, v) * np.maximum(0, u) ** 2
        # nasal cut: lower inner corner clears the nose
        if s not in ("round", "aviator"):
            u = u + 0.07 * np.maximum(0, -u) * np.maximum(0, -v) ** 1.5
    pts = np.stack([u, v], axis=1)
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    pts = (pts - (lo + hi) / 2) / (hi - lo) * np.array([lw, lh])
    pts = _resample(pts, n)
    if _area(pts) < 0:
        pts = pts[::-1].copy()
    return pts


def edge_x(poly: np.ndarray, z: float, inner: bool = True) -> float:
    """x where a horizontal line at z meets the outline; inner = smallest x."""
    a, b = poly, np.roll(poly, -1, axis=0)
    m = (a[:, 1] - z) * (b[:, 1] - z) <= 0
    a, b = a[m], b[m]
    if len(a) == 0:
        return float(poly[:, 0].min() if inner else poly[:, 0].max())
    t = (z - a[:, 1]) / np.where(np.abs(b[:, 1] - a[:, 1]) < 1e-9, 1e-9, b[:, 1] - a[:, 1])
    xs = a[:, 0] + t * (b[:, 0] - a[:, 0])
    return float(xs.min() if inner else xs.max())


def offset_outline(poly: np.ndarray, d: float) -> np.ndarray:
    """Offset a CCW outline outward by d along vertex normals (fine for smooth outlines)."""
    tng = np.roll(poly, -1, axis=0) - np.roll(poly, 1, axis=0)
    tng /= np.linalg.norm(tng, axis=1, keepdims=True)
    nrm = np.stack([tng[:, 1], -tng[:, 0]], axis=1)
    return poly + nrm * d


# ----------------------------------------------------------------------------- SDF front

def poly_sdf(poly: np.ndarray, X: np.ndarray, Z: np.ndarray) -> np.ndarray:
    d2 = np.full(X.shape, np.inf, dtype=np.float64)
    inside = np.zeros(X.shape, dtype=bool)
    a, b = poly, np.roll(poly, -1, axis=0)
    for (ax, az), (bx, bz) in zip(a, b):
        ex, ez = bx - ax, bz - az
        wx, wz = X - ax, Z - az
        tt = np.clip((wx * ex + wz * ez) / (ex * ex + ez * ez + 1e-12), 0, 1)
        dx, dz = wx - ex * tt, wz - ez * tt
        np.minimum(d2, dx * dx + dz * dz, out=d2)
        if (az <= Z.max() or bz <= Z.max()):
            cond = ((az <= Z) != (bz <= Z))
            xc = ax + (Z - az) * ex / (ez if abs(ez) > 1e-12 else 1e-12)
            inside ^= cond & (X < xc)
    d = np.sqrt(d2)
    return np.where(inside, -d, d)


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def box_sdf(X, Z, cx, cz, hx, hz, r=0.0):
    qx, qz = np.abs(X - cx) - hx + r, np.abs(Z - cz) - hz + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - r


def marching_squares(f: np.ndarray, xs: np.ndarray, zs: np.ndarray, level: float) -> list[np.ndarray]:
    """Closed iso-contours of f (rows = z, cols = x) at `level`, inside = f < level."""
    ins = (f < level).astype(np.int8)
    c = (ins[:-1, :-1] | (ins[:-1, 1:] << 1) | (ins[1:, 1:] << 2) | (ins[1:, :-1] << 3))
    js, is_ = np.nonzero((c != 0) & (c != 15))
    dx, dz = xs[1] - xs[0], zs[1] - zs[0]

    def pt(e):
        kind, j, i = e
        if kind == 0:  # horizontal edge (j,i)-(j,i+1)
            f0, f1 = f[j, i], f[j, i + 1]
            return (xs[i] + (level - f0) / (f1 - f0) * dx, zs[j])
        f0, f1 = f[j, i], f[j + 1, i]
        return (xs[i], zs[j] + (level - f0) / (f1 - f0) * dz)

    # edges of a cell: 0 bottom, 1 right, 2 top, 3 left
    table = {1: [(3, 0)], 2: [(0, 1)], 3: [(3, 1)], 4: [(1, 2)], 6: [(0, 2)], 7: [(3, 2)], 8: [(2, 3)],
             9: [(2, 0)], 11: [(2, 1)], 12: [(1, 3)], 13: [(1, 0)], 14: [(0, 3)]}
    adj: dict = {}
    for j, i in zip(js.tolist(), is_.tolist()):
        k = int(c[j, i])
        eid = [(0, j, i), (1, j, i + 1), (0, j + 1, i), (1, j, i)]
        if k in (5, 10):
            centre = (f[j, i] + f[j, i + 1] + f[j + 1, i] + f[j + 1, i + 1]) / 4 < level
            if k == 5:
                segs = [(3, 2), (1, 0)] if centre else [(3, 0), (1, 2)]
            else:
                segs = [(0, 3), (2, 1)] if centre else [(0, 1), (2, 3)]
        else:
            segs = table[k]
        for a, b in segs:
            ea, eb = eid[a], eid[b]
            adj.setdefault(ea, []).append(eb)
            adj.setdefault(eb, []).append(ea)
    loops = []
    seen = set()
    for start in adj:
        if start in seen:
            continue
        loop = [start]
        seen.add(start)
        prev, cur = None, start
        while True:
            nxt = [e for e in adj[cur] if e != prev and e not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            seen.add(cur)
            loop.append(cur)
        if len(loop) > 8:
            loops.append(np.array([pt(e) for e in loop]))
    return loops


# ----------------------------------------------------------------------------- mesh helpers

def mesh_from(name: str, verts, faces, smooth: bool = True) -> bpy.types.Object:
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate()
    if smooth:
        me.shade_smooth()
    return geo.link(bpy.data.objects.new(name, me))


def loft(name: str, path: list, section, closed: bool = False, seg: int = 20, caps: bool = True,
         side_ref: Vector | None = None) -> bpy.types.Object:
    """Sweep a superellipse section along a polyline (mm).

    section(t) -> (w, h, n): width along the side axis, height along the up axis, roundness exponent.
    side_ref: a vector the section's width follows (default: horizontal, perpendicular to the path).
    """
    P = [Vector(p) for p in path]
    N = len(P)
    verts, faces = [], []
    rings = []
    for k in range(N):
        if closed:
            T = (P[(k + 1) % N] - P[k - 1]).normalized()
        else:
            T = (P[min(k + 1, N - 1)] - P[max(k - 1, 0)]).normalized()
        if side_ref is None:
            S = T.cross(Vector((0, 0, 1)))
            if S.length < 1e-6:
                S = Vector((1, 0, 0))
        else:
            S = side_ref - T * side_ref.dot(T)
        S.normalize()
        U = S.cross(T).normalized()
        t = k / (N if closed else max(1, N - 1))
        w, h, ex = section(t)
        ring = []
        for j in range(seg):
            a = math.tau * j / seg
            ca, sa = math.cos(a), math.sin(a)
            x = math.copysign(abs(ca) ** (2 / ex), ca) * w / 2
            y = math.copysign(abs(sa) ** (2 / ex), sa) * h / 2
            ring.append(len(verts))
            verts.append(P[k] + S * x + U * y)
        rings.append(ring)
    for k in range(N if closed else N - 1):
        a, b = rings[k], rings[(k + 1) % N]
        for j in range(seg):
            faces.append((a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j]))
    if caps and not closed:
        for end, sgn in ((0, -1), (N - 1, 1)):
            T = (P[end] - P[end - sgn]).normalized() * sgn if N > 1 else Vector((0, 1, 0))
            ring = rings[end]
            ctr = sum((verts[i] for i in ring), Vector()) / seg
            w, h, _ = section(0.0 if end == 0 else 1.0)
            depth = min(w, h) * 0.5
            prev = ring
            steps = 4
            for q in range(1, steps):
                ang = math.pi / 2 * q / steps
                sc, fw = math.cos(ang), math.sin(ang) * depth
                new = []
                for i in ring:
                    new.append(len(verts))
                    verts.append(ctr + (verts[i] - ctr) * sc + T * fw)
                for j in range(seg):
                    f = (prev[j], prev[(j + 1) % seg], new[(j + 1) % seg], new[j])
                    faces.append(f if sgn > 0 else f[::-1])
                prev = new
            tip = len(verts)
            verts.append(ctr + T * depth)
            for j in range(seg):
                f = (prev[j], prev[(j + 1) % seg], tip)
                faces.append(f if sgn > 0 else f[::-1])
    obj = mesh_from(name, verts, faces)
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return obj


def ellipsoid(name: str, centre, radii, rot: Matrix | None = None, seg: int = 24, rings: int = 12) -> bpy.types.Object:
    verts, faces = [], []
    rot = rot or Matrix.Identity(3)
    for i in range(rings + 1):
        th = math.pi * i / rings
        for j in range(seg):
            ph = math.tau * j / seg
            v = Vector((math.sin(th) * math.cos(ph) * radii[0], math.sin(th) * math.sin(ph) * radii[1], math.cos(th) * radii[2]))
            verts.append(Vector(centre) + rot @ v)
    for i in range(rings):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    obj = mesh_from(name, verts, faces)
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return obj


def transform_verts(obj: bpy.types.Object, fn) -> None:
    me = obj.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = fn(co.reshape(-1, 3))
    me.vertices.foreach_set("co", co.ravel())
    me.update()


# ----------------------------------------------------------------------------- materials

def _mat(name: str) -> tuple[bpy.types.Material, shaders.NB]:
    m = bpy.data.materials.new(name)
    return m, shaders.NB(m)


def acetate_material(kind: str, colour: str) -> bpy.types.Material:
    mat, nb = _mat(f"sun_{kind}_{colour}")
    base = shaders.rgba(colour)
    if kind == "tortoise":
        mp = nb.n("ShaderNodeMapping", -1250, 200)
        mp.inputs["Scale"].default_value = (0.45, 1.0, 1.0)
        nb.link(nb.coord(), "Object", mp, "Vector")
        n1 = nb.n("ShaderNodeTexNoise", -1050, 250)
        n1.inputs["Scale"].default_value = 95
        n1.inputs["Detail"].default_value = 2.5
        n1.inputs["Roughness"].default_value = 0.5
        n1.inputs["Distortion"].default_value = 2.2
        nb.link(mp, "Vector", n1, "Vector")
        n2 = nb.n("ShaderNodeTexNoise", -1050, -50)
        n2.inputs["Scale"].default_value = 380
        n2.inputs["Detail"].default_value = 2
        n2.inputs["Distortion"].default_value = 0.8
        nb.link(mp, "Vector", n2, "Vector")
        mix = nb.n("ShaderNodeMix", -850, 150)
        mix.data_type = "FLOAT"
        mix.inputs["Factor"].default_value = 0.3
        nb.link(n1, "Fac", mix, "A")
        nb.link(n2, "Fac", mix, "B")
        r = nb.ramp(mix, "Result", [(0.36, (0.62, 0.30, 0.06, 1)), (0.45, (0.40, 0.15, 0.03, 1)),
                                    (0.52, (0.11, 0.035, 0.008, 1)), (0.58, (0.025, 0.009, 0.003, 1)),
                                    (0.66, (0.008, 0.003, 0.0015, 1))], x=-600, y=150)
        nb.link(r, "Color", nb.bsdf, "Base Color")
        nb.set(Roughness=0.06, **{"Coat Weight": 1.0, "Coat Roughness": 0.025, "Transmission Weight": 0.45,
                                  "Subsurface Weight": 0.3, "Subsurface Scale": 0.002, "IOR": 1.49})
    elif kind == "acetate_clear":
        tint = tuple(0.55 + 0.45 * c ** 0.6 for c in base[:3]) + (1,)
        nb.set(**{"Base Color": tint, "Roughness": 0.03, "Transmission Weight": 0.96, "IOR": 1.49,
                  "Coat Weight": 0.6, "Coat Roughness": 0.02})
    else:
        nb.set(**{"Base Color": base, "Roughness": 0.1, "Coat Weight": 1.0, "Coat Roughness": 0.03, "IOR": 1.49,
                  "Subsurface Weight": 0.4, "Subsurface Scale": 0.0015,
                  "Subsurface Radius": tuple(min(1.0, 0.3 + c * 2) for c in base[:3])})
    # polish ripple: acetate is hand-polished, reflections ripple slightly
    nz = nb.noise(60, 2, 0.4, x=-900, y=-500)
    nb.bump(nz, "Fac", 0.03, 0.0005)
    return mat


def lens_material(p: dict) -> bpy.types.Material:
    mat, nb = _mat("sun_lens")
    c = linear_rgb(p["lens_color"])
    mx = max(c) or 1.0
    hue = [ci / mx for ci in c]
    d = p["lens_density"]

    def surf(dens):
        # transmittance through the whole lens, then per surface (light crosses two)
        tot = [(1 - 0.97 * dens) * (1 - 0.85 + 0.85 * h) for h in hue]
        return tuple(max(0.0, t) ** 0.5 for t in tot) + (1.0,)

    nt = nb.nt
    glass = nb.bsdf
    nb.set(Roughness=0.0, IOR=1.52, **{"Transmission Weight": 1.0, "Coat Weight": 0.0})
    shadow = nb.n("ShaderNodeBsdfTransparent", 300, -300)
    if p["lens_tint"] == "gradient":
        gen = nb.n("ShaderNodeSeparateXYZ", -900, 200)
        nb.link(nb.coord(), "Generated", gen, "Vector")
        fac = nb.maprange(gen, "Z", 0.12, 0.88, 0.0, 1.0, x=-700, y=200)
        fac.interpolation_type = "SMOOTHSTEP"
        mix = nb.n("ShaderNodeMix", -450, 200)
        mix.data_type = "RGBA"
        nb.link(fac, "Result", mix, "Factor")
        mix.inputs[6].default_value = surf(d * 0.18)
        mix.inputs[7].default_value = surf(d)
        nb.link(mix, 2, glass, "Base Color")
        nb.link(mix, 2, shadow, "Color")
    else:
        glass.inputs["Base Color"].default_value = surf(d)
        shadow.inputs["Color"].default_value = surf(d)
    out_shader = (glass, 0)
    if p["lens_mirror"] != "none":
        mirror = nb.n("ShaderNodeBsdfPrincipled", 300, 350)
        mirror.inputs["Base Color"].default_value = (*MIRROR_RGB[p["lens_mirror"]], 1)
        mirror.inputs["Metallic"].default_value = 1.0
        mirror.inputs["Roughness"].default_value = 0.035
        geo_n = nb.n("ShaderNodeNewGeometry", 0, 600)
        inv = nb.n("ShaderNodeMath", 200, 600, operation="SUBTRACT")
        inv.inputs[0].default_value = 0.62
        mulb = nb.n("ShaderNodeMath", 100, 700, operation="MULTIPLY")
        nb.link(geo_n, "Backfacing", mulb, 0)
        mulb.inputs[1].default_value = 0.62
        nb.link(mulb, "Value", inv, 1)
        mm = nb.n("ShaderNodeMixShader", 500, 200)
        nb.link(inv, "Value", mm, "Fac")
        nb.link(glass, 0, mm, 1)
        nb.link(mirror, 0, mm, 2)
        out_shader = (mm, 0)
    lp = nb.n("ShaderNodeLightPath", 300, 600)
    fin = nb.n("ShaderNodeMixShader", 700, 0)
    nb.link(lp, "Is Shadow Ray", fin, "Fac")
    nt.links.new(out_shader[0].outputs[out_shader[1]], fin.inputs[1])
    nb.link(shadow, 0, fin, 2)
    nb.link(fin, 0, nb.out, "Surface")
    return mat


def silicone_material() -> bpy.types.Material:
    mat, nb = _mat("sun_pad")
    nb.set(**{"Base Color": (0.92, 0.9, 0.86, 1), "Roughness": 0.28, "Transmission Weight": 1.0, "IOR": 1.42})
    return mat


# ----------------------------------------------------------------------------- the build

class Frame:
    """All the derived dimensions (mm) the parts agree on."""

    def __init__(self, p: dict):
        self.p = p
        self.metal = p["frame_material"] in METALS
        self.browline = (not self.metal) and p["brow_bar"]
        self.lw, self.lh = p["lens_width"], p["lens_height"]
        self.a, self.b = self.lw / 2, self.lh / 2
        self.rim = p["rim"]
        self.dbl = p["bridge_width"]
        self.cx = self.dbl / 2 + self.a
        self.outline = lens_outline(p)
        self.right = self.outline + np.array([self.cx, 0.0])
        if self.metal:
            self.depth = max(1.6, self.rim * 1.35)
        else:
            self.depth = min(9.0, 3.4 + 0.42 * self.rim + 0.8 * p["brow"])
        top_extra = (self.rim * (1 + 0.55 * p["brow"]) if not self.metal else self.rim)
        self.top = float(self.outline[:, 1].max()) + top_extra
        self.hinge_z = self.b * 0.5 if not self.metal else self.b * 0.42
        self.outer_x = float(self.right[:, 0].max())
        self.wrap_sag = 1.5 + 11.0 * p["wrap"]
        self.half_w = self.outer_x + (self.rim + 3.0 if not self.metal else 3.0)
        self.c_bend = self.wrap_sag / (self.half_w ** 2)
        t = p["temple"]
        self.temple_h0 = 4.2 + 6.5 * t if not self.metal else 1.1 + 0.8 * t
        self.temple_w0 = 2.4 + 2.4 * t if not self.metal else 1.1 + 0.8 * t

    def bend(self, co: np.ndarray) -> np.ndarray:
        co = co.copy()
        co[:, 1] += self.c_bend * co[:, 0] ** 2
        return co

    def bend_pt(self, x: float, y: float, z: float) -> tuple[float, float, float]:
        return (x, y + self.c_bend * x * x, z)


def _front_field(F: Frame, xs: np.ndarray, zs: np.ndarray) -> np.ndarray:
    p = F.p
    X, Z = np.meshgrid(xs, zs)
    d = poly_sdf(F.right, X, Z)
    u = (X - F.cx) / F.a
    v = Z / F.b
    rim = F.rim
    top = sstep(-0.15, 0.85, v)
    outer = sstep(0.15, 1.0, u)
    w = rim * (1 + 0.6 * p["brow"] * top + 0.9 * p["upsweep"] * top * outer * (1.0 if p["lens_shape"] == "cat_eye" else 0.35))
    if F.browline:
        w = w * sstep(-0.05, 0.45, v) * 1.15
        w = np.where(w < 0.4, -1.0, w)
    ring = np.maximum(d - w, -d)
    # end piece (lug) carrying the hinge
    lug_h = max(F.temple_h0 + 1.5, rim * 1.4)
    lug_x0 = F.outer_x - rim * 0.3
    lug_x1 = F.outer_x + rim + 2.2
    lug = box_sdf(X, Z, (lug_x0 + lug_x1) / 2, F.hinge_z, (lug_x1 - lug_x0) / 2, lug_h / 2, min(1.5, lug_h * 0.3))
    f = smin(ring, lug, 1.2)
    if not F.browline:
        # bridge (x = 0 is the centre of the face; the field is mirrored)
        xi = F.dbl / 2
        kind = p["bridge"]
        band = max(rim * 1.1, 3.0)
        if kind == "saddle":
            ztop = F.b * 0.55 + 0.4 * rim
            blk = box_sdf(X, Z, 0, ztop - band * 1.1, xi + rim * 0.6, band * 1.1, 0.5)
            arch = (np.hypot(X / (xi * 0.95), (Z - (ztop - band * 2.2)) / (band * 1.2)) - 1) * min(xi, band)
            br = smax(blk, -arch, 0.8)
        elif kind == "keyhole":
            ztop = F.b * 0.82 + 0.45 * rim
            low = -F.b * 0.15
            blk = box_sdf(X, Z, 0, (ztop + low) / 2, xi + rim * 0.6, (ztop - low) / 2, 0.5)
            rk = xi * 0.62
            zc = ztop - band - rk
            hole = np.hypot(X, Z - zc) - rk
            flare = rk + (xi * 1.05 - rk) * np.clip((zc - Z) / max(1e-3, zc - low), 0, 1)
            trap = np.where(Z < zc, np.abs(X) - flare, 1e3)
            br = smax(blk, -np.minimum(hole, trap), 0.9)
        else:  # straight (and double bar on acetate, which is repaired away)
            ztop = F.b * 0.78 + 0.45 * rim
            br = box_sdf(X, Z, 0, ztop - band / 2, xi + rim * 0.6, band / 2, band * 0.35)
        f = smin(f, br, 1.4)
    return f


def build_front_acetate(F: Frame, mat) -> list[bpy.types.Object]:
    p = F.p
    h = 0.11
    xmax = F.half_w + 3
    zmin = -F.b - F.rim * 1.6 - 3
    zmax = F.top + F.rim * 1.2 + 6
    xs_r = np.arange(0, xmax, h)
    zs = np.arange(zmin, zmax, h)
    xs_full = np.concatenate([-xs_r[:0:-1], xs_r])
    if F.browline:
        # two separate brows: field mirrored without anything at the centre
        fr = _front_field(F, xs_r, zs)
    else:
        fr = _front_field(F, xs_r, zs)
    f = np.concatenate([fr[:, :0:-1], fr], axis=1)
    f[:, 0] = f[:, -1] = f[0, :] = f[-1, :] = 10.0
    depth = F.depth
    prof = p["rim_profile"]
    thin = max(1.0, F.rim * (0.55 if F.browline else 1.0))
    if prof == "rounded":
        rb = min(depth * 0.48, thin * 0.42, 2.6)
        res = 5
    elif prof == "bevelled":
        rb = min(depth * 0.3, thin * 0.35, 1.2)
        res = 0
    else:
        rb = min(0.45, thin * 0.2)
        res = 3
    loops = marching_squares(f, xs_full, zs, -rb)
    cu = bpy.data.curves.new("front", "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = max(0.05, depth / 2 - rb)
    cu.bevel_mode = "ROUND"
    cu.bevel_depth = rb
    cu.bevel_resolution = res
    for lp in loops:
        n = max(24, int(np.sum(np.linalg.norm(np.diff(lp, axis=0), axis=1)) / 0.28))
        lp = _resample(lp, n)
        sp = cu.splines.new("POLY")
        sp.points.add(len(lp) - 1)
        co = np.zeros((len(lp), 4))
        co[:, 0], co[:, 1], co[:, 3] = lp[:, 0], lp[:, 1], 1.0
        sp.points.foreach_set("co", co.ravel())
        sp.use_cyclic_u = True
    ob = geo.link(bpy.data.objects.new("front_curve", cu))
    front = geo.to_mesh(ob, "front")
    # curve local (x, y=z_face, z=depth) -> (x, y=depth, z)
    transform_verts(front, lambda co: np.stack([co[:, 0], co[:, 2], co[:, 1]], axis=1))
    front.data.flip_normals()
    geo.assign(front, mat)
    geo.smooth(front, 38)
    return [front]


def build_lens(F: Frame, side: int, mat, groove: float, y_edge: float) -> bpy.types.Object:
    outline = offset_outline(F.outline, groove)
    M = len(outline)
    R = 105.0  # base curve radius (mm), ~5 base
    thick = 1.9
    rings = [0.0, 0.18, 0.36, 0.52, 0.66, 0.78, 0.87, 0.93, 0.97, 1.0]
    verts, faces = [], []

    def sag(x, z):
        r2 = x * x + z * z
        return -(r2 / (2 * R))

    centre_idx = {}
    for surf, yoff in (("front", -thick / 2), ("back", thick / 2)):
        base = len(verts)
        centre_idx[surf] = base
        verts.append((0.0, 0.0, 0.0, yoff))
        for k, s in enumerate(rings[1:]):
            for i in range(M):
                x, z = outline[i] * s
                verts.append((x, z, 0.0, yoff))
        # fan centre
        for i in range(M):
            a, b = base + 1 + i, base + 1 + (i + 1) % M
            faces.append((base, a, b) if surf == "back" else (base, b, a))
        for k in range(len(rings) - 2):
            r0 = base + 1 + k * M
            r1 = r0 + M
            for i in range(M):
                q = (r0 + i, r0 + (i + 1) % M, r1 + (i + 1) % M, r1 + i)
                faces.append(q if surf == "back" else q[::-1])
    # side wall
    fo = centre_idx["front"] + 1 + (len(rings) - 2) * M
    bo = centre_idx["back"] + 1 + (len(rings) - 2) * M
    for i in range(M):
        faces.append((fo + i, fo + (i + 1) % M, bo + (i + 1) % M, bo + i))
    es = float(np.mean([sag(*q) for q in outline]))
    out = [(side * (x + F.cx), y_edge + yoff + sag(x, z) - es, z) for x, z, _, yoff in verts]
    obj = mesh_from("lens_r" if side > 0 else "lens_l", out, faces)
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    geo.assign(obj, mat)
    return obj


def build_metal_front(F: Frame, mat, pad_mat, rim_mat=None) -> list[bpy.types.Object]:
    p = F.p
    objs = []
    rim = F.rim if F.metal else 1.0
    depth = F.depth if F.metal else 1.7
    rim_mat = rim_mat or mat
    centre_line = offset_outline(F.outline, rim * 0.32)
    for side in (1, -1):
        path = [(side * (x + F.cx), 0.0, z) for x, z in _resample(centre_line, 260)]
        if side < 0:
            path = path[::-1]
        w = loft("rim_wire", path, lambda t: (rim, depth, 3.2), closed=True, seg=16,
                 side_ref=None)
        objs.append(geo.assign(w, rim_mat))
    return objs


def _wire(name, pts, r, mat, ex=2.0, h=None):
    ob = loft(name, pts, lambda t: (2 * r, 2 * (h or r), ex), seg=14)
    return geo.assign(ob, mat)


def build_bridge_metal(F: Frame, mat) -> list[bpy.types.Object]:
    p = F.p
    objs = []
    r = max(0.75, F.rim * 0.5) if F.metal else 0.9
    kind = p["bridge"]

    def arch(z_end, z_mid, y_mid=0.0, n=40, power=2.0):
        xe = edge_x(F.right, z_end) - 0.2
        pts = []
        for i in range(n + 1):
            t = i / n
            x = -xe + 2 * xe * t
            k = 1 - abs(2 * t - 1) ** power
            pts.append((x, y_mid * k, z_end + (z_mid - z_end) * k))
        return pts

    if kind == "double_bar":
        objs.append(_wire("bridge_top", arch(F.b * 0.78, F.b * 0.82, 0.0, power=2), r, mat))
        objs.append(_wire("bridge_low", arch(F.b * 0.2, F.b * 0.5, 1.0, power=1.6), r, mat))
    elif kind == "saddle":
        objs.append(_wire("bridge", arch(F.b * 0.0, F.b * 0.62, 2.0, power=1.4), r * 1.1, mat))
    elif kind == "keyhole":
        objs.append(_wire("bridge", arch(F.b * 0.05, F.b * 0.7, 1.0, power=1.25), r * 1.1, mat))
    else:
        objs.append(_wire("bridge", arch(F.b * 0.45, F.b * 0.5, 0.0, power=2), r * 1.1, mat, ex=3.0, h=r * 1.3))
    return objs


def build_brow_bar(F: Frame, mat) -> list[bpy.types.Object]:
    z = float(F.outline[:, 1].max()) + F.rim * 0.9
    x0 = F.outer_x + 1.0
    pts = [(x, -0.4, z + 0.25 * (1 - (x / x0) ** 2)) for x in np.linspace(-x0, x0, 60)]
    ob = loft("brow_bar", pts, lambda t: (2.6, 1.5, 4.0), seg=16, side_ref=Vector((0, 0, 1)))
    return [geo.assign(ob, mat)]


def build_end_pieces_metal(F: Frame, mat) -> list[bpy.types.Object]:
    objs = []
    z = F.hinge_z
    for side in (1, -1):
        xo = edge_x(F.right, z, inner=False) + F.rim * 0.3
        pts = [(side * (xo - 0.5), 0.0, z), (side * (xo + 1.6), 0.4, z + 0.2), (side * (xo + 2.6), 1.6, z + 0.2),
               (side * (xo + 2.9), 3.2, z + 0.2)]
        objs.append(geo.assign(loft("endpiece", pts, lambda t: (1.6, 2.4, 3.0), seg=14), mat))
        objs.append(geo.assign(geo.cylinder("hinge_barrel", 0.75, 3.4, 16, loc=(side * (xo + 2.9), 3.4, z + 0.2)), mat))
    return objs


def build_nose_pads(F: Frame, wire_mat, pad_mat) -> list[bpy.types.Object]:
    objs = []
    z0 = -F.b * 0.05
    for side in (1, -1):
        xi = edge_x(F.right, z0) + 0.5
        arm = [(side * xi, 0.6, z0), (side * (xi - 1.5), 3.0, z0 - 1.0), (side * (xi - 2.6), 5.5, z0 - 3.5),
               (side * (xi - 3.0), 6.6, z0 - 5.5)]
        objs.append(_wire("pad_arm", arm, 0.4, wire_mat))
        rot = Matrix.Rotation(side * math.radians(-28), 3, "Z") @ Matrix.Rotation(math.radians(8), 3, "X")
        pad = ellipsoid("nose_pad", (side * (xi - 4.2), 7.0, z0 - 7.0), (0.9, 3.4, 5.4), rot, 20, 10)
        objs.append(geo.assign(pad, pad_mat))
    return objs


def build_temples(F: Frame, frame_mat, tip_mat, accent_mat, core: bool) -> list[bpy.types.Object]:
    p = F.p
    objs = []
    wire = F.metal or p["temple_style"] == "wire"
    L1 = 100.0
    drop0 = 3.0
    bend_r = 26.0
    bend_a = math.radians(44)
    tip_len = 34.0
    n1, n2, n3 = 50, 22, 18
    pts2 = []
    for i in range(n1):
        s = L1 * i / n1
        pts2.append((s, -drop0 * (s / L1) ** 1.4))
    cy, cz = L1, -drop0 - bend_r
    slope = math.atan2(-drop0 * 1.4 / L1, 1)
    for i in range(n2):
        a = slope + bend_a * i / (n2 - 1)
        pts2.append((L1 + bend_r * math.sin(a) - bend_r * math.sin(slope), -drop0 - bend_r * (1 - math.cos(a)) + bend_r * (1 - math.cos(slope))))
    ex_, ez_ = pts2[-1]
    ang = slope + bend_a
    for i in range(1, n3 + 1):
        s = tip_len * i / n3
        pts2.append((ex_ + s * math.cos(ang) * 0.98, ez_ - s * math.sin(ang) * (1 - 0.15 * i / n3)))
    total = len(pts2)
    i_bend = n1
    splay = math.radians(4.0)
    for side in (1, -1):
        if F.metal:
            xo = edge_x(F.right, F.hinge_z, inner=False) + F.rim * 0.3 + 2.9
            hx, hy = xo, 3.4
        else:
            hx = F.outer_x + F.rim + 2.2 - F.temple_w0 / 2 - 0.4
            hy = F.depth / 2
        hx, hy, hz = F.bend_pt(hx, hy, F.hinge_z + (0.2 if F.metal else 0))
        path = []
        for s, z in pts2:
            path.append((side * (hx + s * math.sin(splay)), hy + s * math.cos(splay), hz + z))
        if wire:
            r0 = (0.75 + 0.45 * p["temple"]) if F.metal else 0.95
            sleeve_start = i_bend - 12
            wpath = path[: sleeve_start + 4]
            wpath[0] = (wpath[0][0], wpath[0][1] + (0 if F.metal else 0.6), wpath[0][2])
            objs.append(geo.assign(loft("temple_wire", wpath, lambda t: (2 * r0, 2 * r0 * 1.25, 2.2), seg=12),
                                   frame_mat if F.metal else accent_mat))
            tpath = path[sleeve_start:]
            tw = 2.8 + 0.8 * p["temple"]
            objs.append(geo.assign(loft("temple_tip", tpath,
                                        lambda t: (tw * (0.82 + 0.18 * t), tw * (1.25 + 0.15 * math.sin(math.pi * t)), 2.6),
                                        seg=18), tip_mat))
            if not F.metal:
                # hinge block on the back of the acetate lug
                hb = geo.cylinder("hinge_barrel", 0.9, 4.0, 16, loc=(side * hx, hy + 0.9, hz))
                objs.append(geo.assign(hb, accent_mat))
        else:
            h0, w0 = F.temple_h0, F.temple_w0
            h1, w1 = max(3.3, h0 * 0.45), max(2.3, w0 * 0.72)
            ib = i_bend / total

            def sec(t, h0=h0, w0=w0, h1=h1, w1=w1, ib=ib):
                k = sstep(0.0, ib * 0.85, t)
                h = h0 + (h1 - h0) * float(k)
                w = w0 + (w1 - w0) * float(k)
                if t > ib:
                    q = (t - ib) / (1 - ib)
                    h *= 1 + 0.25 * math.sin(math.pi * min(1.0, q * 1.1))
                return w, h, 3.2

            ob = loft("temple", path, sec, seg=22)
            objs.append(geo.assign(ob, frame_mat))
            # hinge barrel peeks out between lug and temple
            hb = geo.cylinder("hinge_barrel", 0.95, min(5.0, h0 * 0.7), 16, loc=(side * (hx - w0 * 0.25), hy + 0.5, hz))
            objs.append(geo.assign(hb, accent_mat))
            if core:
                cpath = path[2: int(i_bend * 0.95)]
                objs.append(_wire("core", cpath, 0.42, accent_mat, ex=2.0, h=1.1))
            if p["hinge"] == "rivets":
                for dz in (-1, 1):
                    zz = hz + dz * min(h0 * 0.22, 2.2)
                    pos = (side * (hx + w0 / 2 + 0.05), hy + 6.0, zz)
                    rv = ellipsoid("rivet", pos, (0.35, 0.9, 0.9), None, 16, 8)
                    objs.append(geo.assign(rv, accent_mat))
            elif p["hinge"] == "studs":
                pos = (side * (hx + w0 / 2 + 0.05), hy + 9.0, hz)
                st = ellipsoid("stud", pos, (0.4, 5.0, 0.9), None, 20, 8)
                objs.append(geo.assign(st, accent_mat))
    return objs


def build_front_studs(F: Frame, mat) -> list[bpy.types.Object]:
    p = F.p
    objs = []
    if F.metal or p["hinge"] == "hidden":
        return objs
    y = -F.depth / 2 - 0.05
    xc = F.outer_x + F.rim * 0.45
    zc = F.hinge_z
    if p["hinge"] == "rivets":
        for dz in (-1, 1):
            zz = zc + dz * min(F.temple_h0 * 0.22, 2.2)
            for side in (1, -1):
                objs.append(geo.assign(ellipsoid("rivet_f", (side * xc, y, zz), (0.9, 0.35, 0.9), None, 16, 8), mat))
    else:
        for side in (1, -1):
            for k, dx in enumerate((-1.3, 1.3)):
                objs.append(geo.assign(ellipsoid("stud_f", (side * (xc + dx), y, zc + 0.6 * (k - 0.5)), (0.8, 0.4, 0.8), None, 16, 8), mat))
    return objs


def pose(objs: list[bpy.types.Object]) -> None:
    """Rotate about X so the rim bottoms and the temple tips touch the same ground plane."""
    cos = []
    for o in objs:
        me = o.data
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        cos.append(co.reshape(-1, 3))
    allv = np.vstack(cos)
    front = allv[allv[:, 1] < 20]
    back = allv[allv[:, 1] > 90]

    def gap(th):
        s, c = math.sin(th), math.cos(th)
        fz = (front[:, 1] * s + front[:, 2] * c).min()
        bz = (back[:, 1] * s + back[:, 2] * c).min()
        return fz - bz

    lo, hi = math.radians(-45), math.radians(45)
    for _ in range(50):
        mid = (lo + hi) / 2
        if gap(lo) * gap(mid) <= 0:
            hi = mid
        else:
            lo = mid
    th = (lo + hi) / 2
    R = Matrix.Rotation(th, 4, "X")
    for o in objs:
        o.data.transform(R)
        o.data.update()


def build(design: dict) -> list[bpy.types.Object]:
    p = design["params"]
    F = Frame(p)
    accent = shaders.get(p["accent_metal"])
    lens_mat = lens_material(p)
    objs: list[bpy.types.Object] = []
    if F.metal:
        frame_mat = shaders.get(p["frame_material"])
        tip_mat = acetate_material("acetate", p["frame_color"])
        objs += build_metal_front(F, frame_mat, None)
        objs += build_bridge_metal(F, frame_mat)
        objs += build_end_pieces_metal(F, frame_mat)
        objs += build_nose_pads(F, frame_mat, silicone_material())
        if p["brow_bar"]:
            objs += build_brow_bar(F, frame_mat)
        groove, y_edge = F.rim * 0.32, 0.0
    else:
        frame_mat = acetate_material(p["frame_material"], p["frame_color"])
        tip_mat = frame_mat
        objs += build_front_acetate(F, frame_mat)
        if F.browline:
            objs += build_metal_front(F, accent, None, rim_mat=accent)
            objs += build_bridge_metal(F, accent)
            objs += build_nose_pads(F, accent, silicone_material())
            groove, y_edge = 0.32, 0.0
        else:
            groove, y_edge = 0.7, F.depth * 0.08
            # moulded nose pads on the back of the rim
            for side in (1, -1):
                xi = edge_x(F.right, -F.b * 0.15) - 0.6
                pad = ellipsoid("nose_pad_a", (side * xi, F.depth / 2 + 0.4, -F.b * 0.15), (1.4, 1.6, 4.5),
                                Matrix.Rotation(side * math.radians(-20), 3, "Z"), 16, 8)
                objs.append(geo.assign(pad, frame_mat))
        objs += build_front_studs(F, accent)
    for side in (1, -1):
        objs.append(build_lens(F, side, lens_mat, groove, y_edge))
    # wrap the whole front
    for o in objs:
        transform_verts(o, F.bend)
    core = (not F.metal) and p["frame_material"] == "acetate_clear"
    objs += build_temples(F, frame_mat, tip_mat, accent, core)
    # apply any object transforms into the mesh, then mm -> m
    for o in objs:
        o.data.transform(o.matrix_world)
        o.matrix_world = Matrix.Identity(4)
    pose(objs)
    S = Matrix.Scale(MM, 4)
    for o in objs:
        o.data.transform(S)
        o.data.update()
    return objs
