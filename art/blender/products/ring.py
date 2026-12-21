"""Ring builder: fine jewellery at real size.

Everything is modelled in millimetres in a ring-local frame (finger axis = Y, head up = +Z),
then baked into metres, tilted a few degrees toward the camera, turned, and stood upright
on its shank like a jewellery photograph. Parts:

- shank: a section (superellipse halves, so edges are rounded, never knife-sharp CG edges)
  swept round the finger; width, thickness and centre drift change along the way
  (taper, shoulders, domes, molten noise, bypass spiral, tension gap)
- stones: real facet layouts (brilliant for round/oval/pear/marquise, step cut for emerald,
  domed cabochon), a dispersive gem shader (three glass lobes at split IORs + volume
  absorption) so they sparkle with fire instead of glowing
- settings: claws with a basket, bezel cups, tension seats, flush (gypsy) holes cut by
  boolean so light can get under the stone, halo plates with beads, milgrain beads
- reflector cards visible only to glossy/transmission rays: metal needs a world to mirror
"""
from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import geo
import shaders
from taste_engine.materials import MATERIALS
from taste_engine.palette import lightness, linear_rgb

CAMERA = {"lens": 110, "elevation": 16, "azimuth": 0}

MM = 0.001
TAU = math.tau
COLOURLESS = {"paper", "chalk", "fog"}

# section shape per profile: (outer exponent, inner exponent, inner share of thickness)
PROF = {
    "flat": (9.0, 9.0, 0.5),
    "court": (2.3, 9.0, 0.38),
    "comfort": (3.6, 2.4, 0.3),
    "knife": (1.25, 7.0, 0.42),
    "square": (12.0, 12.0, 0.5),
}


# ----------------------------------------------------------------------------- utilities

def _sstep(a: float, b: float, x: float) -> float:
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def _spow(x: float, p: float) -> float:
    return math.copysign(abs(x) ** p, x)


def _mesh(name: str, verts, faces, smooth: bool = True) -> bpy.types.Object:
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate(clean_customdata=False)
    me.update()
    for p in me.polygons:
        p.use_smooth = smooth
    return geo.link(bpy.data.objects.new(name, me))


def _fix_normals(obj: bpy.types.Object) -> None:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


def _join(name: str, objs: list[bpy.types.Object]) -> bpy.types.Object | None:
    objs = [o for o in objs if o is not None]
    if not objs:
        return None
    for o in objs:
        if o.modifiers:
            geo.apply_modifiers(o)
    bm = bmesh.new()
    mats: list = []
    for o in objs:
        tmp = bmesh.new()
        tmp.from_mesh(o.data)
        tmp.transform(o.matrix_world)
        me = bpy.data.meshes.new("_tmp")
        tmp.to_mesh(me)
        tmp.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    out = geo.mesh_object(name, bm)
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)
    return out


def _onoise(seed: int, ks=(1, 2, 3, 5)):
    rng = random.Random(seed)
    terms = [(k, rng.uniform(0, TAU), rng.uniform(0.5, 1.0) / k ** 0.7) for k in ks]
    norm = sum(a for _, _, a in terms)
    return lambda th: sum(a * math.sin(k * th + ph) for k, ph, a in terms) / norm


def _frame(normal: Vector, up_hint: Vector = Vector((0, 1, 0))) -> Matrix:
    """Rotation matrix whose Z is `normal`."""
    z = normal.normalized()
    x = up_hint.cross(z)
    if x.length < 1e-6:
        x = Vector((1, 0, 0)).cross(z)
    x.normalize()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed()
    return m.to_4x4()


# ----------------------------------------------------------------------------- shank

class Shank:
    """A section swept around the finger. Angles: theta 0 = top (head), pi = bottom."""

    def __init__(self, R_in: float, w_fn, t_fn, y_fn, profile: str, outer_mod=None, org: float = 0.0,
                 seed: int = 0, r_fn=None):
        self.R_in = R_in
        self.w_fn, self.t_fn, self.y_fn = w_fn, t_fn, y_fn
        self.r_fn = r_fn or (lambda th: 0.0)
        self.e_out, self.e_in, self.hf = PROF[profile]
        self.outer_mod = outer_mod
        self.org = org
        self.ph = random.Random(seed).uniform(0, TAU)

    def v_out(self, th: float, u: float) -> float:
        """Outer surface height (radial, from the inner radius) as a function of axial u."""
        w, t = self.w_fn(th), self.t_fn(th)
        h_in = self.hf * t
        c = min(1.0, abs(u) / (w / 2)) ** (self.e_out / 2)
        s = math.sqrt(max(0.0, 1 - c * c))
        return h_in + (t - h_in) * s ** (2 / self.e_out)

    def uv(self, th: float, phi: float) -> tuple[float, float]:
        w, t = self.w_fn(th), self.t_fn(th)
        h_in = self.hf * t
        h_out = t - h_in
        c, s = math.cos(phi), math.sin(phi)
        if s >= 0:
            e = self.e_out
            u = w / 2 * _spow(c, 2 / e)
            v = h_in + h_out * abs(s) ** (2 / e)
            if self.outer_mod is not None:
                v -= self.outer_mod(th, u, w) * _sstep(0.2, 0.55, s)
            if self.org:
                v += self.org * 0.12 * t * math.sin(2 * phi + 3 * th + self.ph) * s
        else:
            e = self.e_in
            u = w / 2 * _spow(c, 2 / e)
            v = h_in - h_in * abs(s) ** (2 / e)
        return u + self.y_fn(th), v

    def point(self, th: float, phi: float) -> Vector:
        u, v = self.uv(th, phi)
        rho = self.R_in + self.r_fn(th) + v
        return Vector((math.sin(th) * rho, u, math.cos(th) * rho))

    def normal(self, th: float, phi: float) -> Vector:
        e = 1e-3
        a = self.point(th + e, phi) - self.point(th - e, phi)
        b = self.point(th, phi + e) - self.point(th, phi - e)
        n = a.cross(b)
        p = self.point(th, phi)
        radial = Vector((math.sin(th), 0, math.cos(th)))
        if n.dot(radial) < 0 and math.sin(phi) > 0:
            n = -n
        return n.normalized()

    def mesh(self, name: str, th0: float, th1: float, n_th: int, n_phi: int, closed: bool,
             clip_z: float | None = None, inner_split: bool = False) -> bpy.types.Object:
        rows = n_th if closed else n_th + 1
        verts, faces = [], []
        for i in range(rows):
            th = th0 + (th1 - th0) * i / n_th
            for j in range(n_phi):
                p = self.point(th, TAU * j / n_phi)
                if clip_z is not None and p.z > clip_z:
                    p.z = clip_z
                verts.append(p)
        mat_idx = []
        for i in range(n_th if closed else n_th):
            i2 = (i + 1) % rows
            for j in range(n_phi):
                j2 = (j + 1) % n_phi
                faces.append((i * n_phi + j, i * n_phi + j2, i2 * n_phi + j2, i2 * n_phi + j))
                mat_idx.append(1 if inner_split and j >= n_phi // 2 else 0)
        caps = []
        if not closed:
            # flat caps on separate vertices so the smooth shank doesn't smear into them
            for i, sign in ((0, -1), (rows - 1, 1)):
                base = len(verts)
                ring = verts[i * n_phi:(i + 1) * n_phi]
                cen = sum(ring, Vector()) / n_phi
                verts.extend([cen + (q - cen) * 1.0 for q in ring])
                f = tuple(base + j for j in range(n_phi))
                faces.append(f if sign > 0 else tuple(reversed(f)))
                mat_idx.append(0)
                caps.append(len(faces) - 1)
        ob = _mesh(name, verts, faces)
        for k in caps:
            ob.data.polygons[k].use_smooth = False
        for k, m in enumerate(mat_idx):
            ob.data.polygons[k].material_index = m
        _fix_normals(ob)
        return ob


def _groove_mod(width0: float, n: int, depth: float = 0.11, gw: float = 0.32):
    def mod(th, u, w):
        span = w * 0.62
        if n <= 0 or span <= 0:
            return 0.0
        pitch = span / max(1, n - 1) if n > 1 else 0.0
        d = 0.0
        for k in range(n):
            c = -span / 2 + k * pitch if n > 1 else 0.0
            x = abs(u - c) / (gw / 2)
            if x < 1:
                d = max(d, depth * (1 - x * x) ** 0.6)
        return d
    return mod


def _channel_mod(frac: float, depth: float):
    def mod(th, u, w):
        a = w * frac / 2
        return depth * (1 - _sstep(a - 0.12, a + 0.04, abs(u)))
    return mod


def _strip(name: str, sh: Shank, frac: float, depth: float, n_th: int, th0=0.0, th1=TAU, closed=True,
           sink: float = 0.012) -> bpy.types.Object:
    """Inlay that fills a channel cut by _channel_mod, flush with the original outer surface."""
    nu = 20
    verts, faces = [], []
    rows = n_th if closed else n_th + 1
    per = 2 * nu
    for i in range(rows):
        th = th0 + (th1 - th0) * i / n_th
        w = sh.w_fn(th)
        a = w * frac / 2 - 0.03
        ring = []
        for k in range(nu):  # top, -a -> +a
            u = -a + 2 * a * k / (nu - 1)
            ring.append((u, sh.v_out(th, u) - sink))
        for k in range(nu):  # bottom, +a -> -a
            u = a - 2 * a * k / (nu - 1)
            ring.append((u, sh.v_out(th, u) - depth - 0.06))
        for u, v in ring:
            rho = sh.R_in + sh.r_fn(th) + v
            verts.append(Vector((math.sin(th) * rho, u + sh.y_fn(th), math.cos(th) * rho)))
    for i in range(n_th):
        i2 = (i + 1) % rows
        for j in range(per):
            j2 = (j + 1) % per
            faces.append((i * per + j, i * per + j2, i2 * per + j2, i2 * per + j))
    ob = _mesh(name, verts, faces)
    _fix_normals(ob)
    return ob


# ----------------------------------------------------------------------------- stones

def _outline(cut: str, W: float, L: float):
    """Girdle outline f(t) -> (x, y), t in [0, 2pi). x across the finger, y along it."""
    if cut in ("round",):
        return lambda t: (W / 2 * math.cos(t), W / 2 * math.sin(t))
    if cut in ("oval", "cabochon"):
        return lambda t: (W / 2 * math.cos(t), L / 2 * math.sin(t))
    if cut == "pear":
        r = W / 2
        k = (L - r) / r

        def f(t):
            c, s = math.cos(t), math.sin(t)
            if s > 0:
                return (r * c * (1 - s) ** 0.55, r * s * k)
            return (r * c, r * s)
        return lambda t: (lambda p: (p[0], p[1] - (L / 2 - r)))(f(t))
    if cut == "marquise":
        def g(t):
            y = L / 2 * math.sin(t)
            x = W / 2 * (max(0.0, 1 - (y / (L / 2)) ** 2)) ** 0.72
            return (math.copysign(x, math.cos(t)) if abs(math.cos(t)) > 1e-9 else 0.0, y)
        return g
    raise ValueError(cut)


def _emerald_oct(W: float, L: float) -> list[tuple[float, float]]:
    c = 0.17 * W
    a, b = W / 2, L / 2
    return [(a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c), (-a + c, -b), (a - c, -b)]


def _merge_rings(A: list[int], ta: list[float], B: list[int], tb: list[float]) -> list[tuple]:
    """Triangulate between two closed rings ordered by increasing parameter."""
    na, nb = len(A), len(B)
    ua = ta + [ta[0] + TAU]
    ub = tb + [tb[0] + TAU]
    if ub[0] < ua[0]:
        ub = [x + TAU for x in ub]
    tris, i, j = [], 0, 0
    while i < na or j < nb:
        if j >= nb or (i < na and ua[i + 1] <= ub[j + 1]):
            tris.append((A[i % na], A[(i + 1) % na], B[j % nb]))
            i += 1
        else:
            tris.append((A[i % na], B[(j + 1) % nb], B[j % nb]))
            j += 1
    return tris


def gem_mesh(name: str, cut: str, W: float, L: float) -> tuple[bpy.types.Object, dict]:
    """Faceted stone, girdle centred at the origin, table up (+Z). Returns obj and dims."""
    verts: list[Vector] = []
    faces: list[tuple] = []
    smooth = False
    if cut == "cabochon":
        f = _outline("oval", W, L)
        n, k = 64, 14
        h = 0.42 * W
        rings = []
        for i in range(k + 1):
            a = (math.pi / 2) * i / k
            s, z = math.cos(a) ** 0.85, h * math.sin(a)
            if i == k:
                break
            rings.append([len(verts) + q for q in range(n)])
            for q in range(n):
                x, y = f(TAU * q / n)
                verts.append(Vector((x * s, y * s, z)))
        top = len(verts)
        verts.append(Vector((0, 0, h)))
        bot0 = len(verts)
        for q in range(n):
            x, y = f(TAU * q / n)
            verts.append(Vector((x * 0.97, y * 0.97, -0.12)))
        rings.insert(0, list(range(bot0, bot0 + n)))
        for r1, r2 in zip(rings, rings[1:]):
            for q in range(n):
                faces.append((r1[q], r1[(q + 1) % n], r2[(q + 1) % n], r2[q]))
        for q in range(n):
            faces.append((rings[-1][q], rings[-1][(q + 1) % n], top))
        faces.append(tuple(reversed(rings[0])))
        dims = {"crown": h, "pav": 0.12, "girdle": 0.0}
        smooth = True
    elif cut == "emerald":
        oct_ = _emerald_oct(W, L)
        g, cr, pv = 0.03 * W, 0.13 * W, 0.46 * W
        steps = [(1.0, 1.0, g / 2), (0.9, 0.9, g / 2 + cr * 0.5), (0.74, 0.74, g / 2 + cr),
                 (1.0, 1.0, -g / 2), (0.8, 0.82, -g / 2 - pv * 0.36), (0.56, 0.64, -g / 2 - pv * 0.68),
                 (0.3, 0.44, -g / 2 - pv * 0.88), (0.04, 0.3, -g / 2 - pv)]
        rings = []
        for sx, sy, z in steps:
            rings.append([len(verts) + q for q in range(8)])
            verts.extend(Vector((x * sx, y * sy, z)) for x, y in oct_)
        order = [2, 1, 0, 3, 4, 5, 6, 7]
        for a, b in zip(order, order[1:]):
            r1, r2 = rings[a], rings[b]
            for q in range(8):
                faces.append((r1[q], r1[(q + 1) % 8], r2[(q + 1) % 8], r2[q]))
        faces.append(tuple(rings[2]))
        faces.append(tuple(reversed(rings[7])))
        dims = {"crown": g / 2 + cr, "pav": g / 2 + pv, "girdle": g}
    else:
        f = _outline(cut, W, L)
        N = 16
        g, cr, pv = 0.025 * W, 0.155 * W, 0.43 * W

        def ring(n, phase, s, z):
            ids, ts = [], []
            for q in range(n):
                t = (TAU * q / n + phase) % TAU
                x, y = f(t)
                ids.append(len(verts))
                ts.append(t)
                verts.append(Vector((x * s, y * s, z)))
            order = sorted(range(n), key=lambda q: ts[q])
            return [ids[q] for q in order], [ts[q] for q in order]

        A = ring(N, 0.0, 1.0, g / 2)
        Bg = ring(N, 0.0, 1.0, -g / 2)
        C = ring(N, math.pi / N, 0.79, g / 2 + cr * 0.52)
        T = ring(N // 2, 0.0, 0.55, g / 2 + cr)
        P = ring(N // 2, math.pi / N * 1.0, 0.5, -g / 2 - pv * 0.62)
        cul = len(verts)
        verts.append(Vector((0, 0, -g / 2 - pv)))
        for q in range(N):
            faces.append((A[0][q], A[0][(q + 1) % N], Bg[0][(q + 1) % N], Bg[0][q]))
        faces += _merge_rings(A[0], A[1], C[0], C[1])
        faces += _merge_rings(C[0], C[1], T[0], T[1])
        faces.append(tuple(T[0]))
        faces += _merge_rings(Bg[0], Bg[1], P[0], P[1])
        n2 = len(P[0])
        for q in range(n2):
            faces.append((P[0][q], P[0][(q + 1) % n2], cul))
        dims = {"crown": g / 2 + cr, "pav": g / 2 + pv, "girdle": g}
    ob = _mesh(name, verts, faces, smooth=smooth)
    _fix_normals(ob)
    return ob, dims


def stone_dims(cut: str, size: float) -> tuple[float, float]:
    ratio = {"round": 1.0, "oval": 1.35, "emerald": 1.38, "pear": 1.5, "cabochon": 1.25, "marquise": 2.0}[cut]
    return size, size * ratio


def _place(obj: bpy.types.Object, m: Matrix) -> bpy.types.Object:
    obj.data.transform(m)
    obj.data.update()
    return obj


# ----------------------------------------------------------------------------- materials

def _metal_mat(mid: str, finish: str) -> bpy.types.Material:
    m = MATERIALS[mid]
    mat = bpy.data.materials.new(f"ring_metal:{mid}:{finish}")
    nb = shaders.NB(mat)
    base = shaders.rgba(m.base_color)
    rough = {"gold_18k": 0.07, "rose_gold": 0.075, "silver": 0.065, "steel_polished": 0.06, "steel_brushed": 0.22,
             "brass_polished": 0.09, "brass_aged": 0.24, "bronze": 0.28, "copper": 0.13, "gunmetal": 0.15,
             "blackened_steel": 0.3}.get(mid, 0.1)
    if finish == "brushed":
        rough = max(rough, 0.24)
    edge = {"gold_18k": (1.0, 0.86, 0.6, 1), "rose_gold": (1.0, 0.75, 0.66, 1), "copper": (1.0, 0.7, 0.55, 1),
            "brass_polished": (1.0, 0.9, 0.65, 1), "brass_aged": (0.95, 0.85, 0.6, 1), "bronze": (0.95, 0.75, 0.55, 1)
            }.get(mid, (1, 1, 1, 1))
    nb.set(Metallic=1.0, Roughness=rough, **{"Specular Tint": edge})
    # slow colour drift and fingerprint-scale roughness variation (object coords are metres)
    nz = nb.noise(160, 3, 0.5, x=-900, y=300)
    lo = tuple(c * 0.94 for c in base[:3]) + (1,)
    hi = tuple(min(1, c * 1.04) for c in base[:3]) + (1,)
    r = nb.ramp(nz, "Fac", [(0.3, lo), (0.7, hi)], y=300)
    nb.link(r, "Color", nb.bsdf, "Base Color")
    nz2 = nb.noise(900, 5, 0.6, x=-900, y=-150)
    mr = nb.maprange(nz2, "Fac", 0.3, 0.75, rough * 0.7, rough * 1.45, y=-150)
    nb.link(mr, "Result", nb.bsdf, "Roughness")
    if finish == "brushed":
        tg = nb.n("ShaderNodeTangent", -300, -600)
        tg.direction_type = "RADIAL"
        tg.axis = "Y"
        nb.link(tg, "Tangent", nb.bsdf, "Tangent")
        nb.set(Anisotropic=0.8)
        mp = nb.n("ShaderNodeMapping", -1000, -500)
        mp.inputs["Scale"].default_value = (60.0, 9000.0, 60.0)
        nb.link(nb.coord(), "Object", mp, "Vector")
        n3 = nb.n("ShaderNodeTexNoise", -800, -500)
        n3.inputs["Scale"].default_value = 1.0
        n3.inputs["Detail"].default_value = 3
        nb.link(mp, "Vector", n3, "Vector")
        nb.bump(n3, "Fac", 0.25, 0.00002)
    elif finish == "hammered":
        vor = nb.n("ShaderNodeTexVoronoi", -900, -500)
        vor.feature = "SMOOTH_F1"
        vor.inputs["Scale"].default_value = 620
        vor.inputs["Randomness"].default_value = 0.9
        nb.link(nb.coord(), "Object", vor, "Vector")
        pw = nb.n("ShaderNodeMath", -650, -500, operation="POWER")
        nb.link(vor, "Distance", pw, 0)
        pw.inputs[1].default_value = 2.0
        nb.bump(pw, "Value", 0.9, 0.00025)
    return mat


def _gem_mat(colour: str, cut: str, size: float, accent: bool = False) -> bpy.types.Material:
    mat = bpy.data.materials.new(f"gem:{colour}:{cut}:{'a' if accent else 'c'}")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if colour == "soot":
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        b.inputs["Base Color"].default_value = (0.006, 0.006, 0.007, 1)
        b.inputs["Roughness"].default_value = 0.02 if cut != "cabochon" else 0.05
        b.inputs["IOR"].default_value = 2.1
        b.inputs["Coat Weight"].default_value = 0.6 if cut == "cabochon" else 0.0
        nt.links.new(b.outputs[0], out.inputs["Surface"])
        return mat
    colourless = colour in COLOURLESS
    if cut == "cabochon" and colourless:
        # moonstone: milky, a cool glow from inside
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        b.inputs["Base Color"].default_value = (0.82, 0.85, 0.9, 1)
        b.inputs["Roughness"].default_value = 0.05
        b.inputs["Subsurface Weight"].default_value = 1.0
        b.inputs["Subsurface Radius"].default_value = (1.0, 1.1, 1.4)
        b.inputs["Subsurface Scale"].default_value = 0.0015
        b.inputs["Transmission Weight"].default_value = 0.35
        b.inputs["Coat Weight"].default_value = 1.0
        b.inputs["Coat Roughness"].default_value = 0.02
        nt.links.new(b.outputs[0], out.inputs["Surface"])
        return mat
    ior = 2.25 if colourless else (1.76 if cut != "cabochon" else 1.56)
    spread = 0.06 if colourless else 0.025
    if cut == "cabochon":
        spread = 0.0
    add_prev = None
    for k, (rgb, d) in enumerate((((1, 0, 0, 1), -spread), ((0, 1, 0, 1), 0.0), ((0, 0, 1, 1), spread))):
        g = nt.nodes.new("ShaderNodeBsdfGlass")
        g.distribution = "BECKMANN"
        g.inputs["Color"].default_value = rgb
        g.inputs["Roughness"].default_value = 0.0 if cut != "cabochon" else 0.02
        g.inputs["IOR"].default_value = ior + d
        if add_prev is None:
            add_prev = g
        else:
            a = nt.nodes.new("ShaderNodeAddShader")
            nt.links.new(add_prev.outputs[0], a.inputs[0])
            nt.links.new(g.outputs[0], a.inputs[1])
            add_prev = a
    nt.links.new(add_prev.outputs[0], out.inputs["Surface"])
    if not colourless:
        lin = linear_rgb(colour)
        mx = max(lin) or 1.0
        tr = tuple(max(0.02, c / mx) for c in lin)
        # sat boost: palette colours are muted, gems read richer through depth
        avg = sum(tr) / 3
        tr = tuple(max(0.01, min(1.0, avg + (c - avg) * 1.35)) for c in tr)
        L = lightness(colour)
        dens = (1.6 / max(1.5, size)) * 1000 * (0.55 + 1.3 * (1 - L))
        if accent:
            dens *= 1.8
        va = nt.nodes.new("ShaderNodeVolumeAbsorption")
        va.inputs["Color"].default_value = (*tr, 1)
        va.inputs["Density"].default_value = dens
        nt.links.new(va.outputs[0], out.inputs["Volume"])
    return mat


def _pearl_mat() -> bpy.types.Material:
    mat = bpy.data.materials.new("ring_pearl")
    nb = shaders.NB(mat)
    nb.set(**{"Base Color": shaders.rgba("#EDE6DA"), "Roughness": 0.22, "Subsurface Weight": 0.5,
              "Subsurface Radius": (1.0, 0.85, 0.7), "Subsurface Scale": 0.0012, "Coat Weight": 1.0,
              "Coat Roughness": 0.06, "Thin Film Thickness": 420.0, "Thin Film IOR": 1.55,
              "Sheen Weight": 0.25, "Sheen Roughness": 0.3})
    nz = nb.noise(700, 4, 0.6, x=-900, y=-300)
    nb.bump(nz, "Fac", 0.06, 0.0001)
    nz2 = nb.noise(300, 2, 0.5, x=-900, y=300)
    r = nb.ramp(nz2, "Fac", [(0.3, shaders.rgba("#E9E0D2")), (0.7, shaders.rgba("#F2EDE4"))], y=300)
    nb.link(r, "Color", nb.bsdf, "Base Color")
    return mat


def _card_mat(name: str, strength: float, warm=(1.0, 0.97, 0.93)) -> bpy.types.Material:
    """Softbox: bright centre falling off to the edges (generated coords)."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*warm, 1)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    gr = nt.nodes.new("ShaderNodeTexGradient")
    gr.gradient_type = "SPHERICAL"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (-1.0, -1.0, 0)
    mp.inputs["Scale"].default_value = (2.0, 2.0, 1.0)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], gr.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 0.6
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = strength
    nt.links.new(gr.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], em.inputs["Strength"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return mat


# ----------------------------------------------------------------------------- parts

def _sphere(bm: bmesh.types.BMesh, loc: Vector, r: float, seg: int = 10, rings: int = 6) -> None:
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r,
                              matrix=Matrix.Translation(loc))


def _sweep_path(name: str, pts: list[Vector], r: float, closed: bool = False, res: int = 10) -> bpy.types.Object:
    """Round wire along a polyline (Catmull-Rom smoothed), own mesh: fast and tidy."""
    # smooth the path
    P = pts[:]
    n_seg = 6
    path = []
    count = len(P)
    rng_ = range(count if closed else count - 1)
    for i in rng_:
        p0 = P[(i - 1) % count] if (closed or i > 0) else P[i] - (P[i + 1] - P[i])
        p1, p2 = P[i], P[(i + 1) % count]
        p3 = P[(i + 2) % count] if (closed or i + 2 < count) else p2 + (p2 - p1)
        for s in range(n_seg):
            t = s / n_seg
            t2, t3 = t * t, t * t * t
            path.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                               + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    if not closed:
        path.append(P[-1])
    verts, faces = [], []
    n = len(path)
    prev_x = None
    for i, p in enumerate(path):
        a = path[(i + 1) % n] if (closed or i + 1 < n) else p + (p - path[i - 1])
        b = path[(i - 1) % n] if (closed or i > 0) else p - (path[i + 1] - p)
        tng = (a - b).normalized()
        ref = prev_x if prev_x is not None else (Vector((0, 0, 1)) if abs(tng.z) < 0.9 else Vector((1, 0, 0)))
        x = (ref - tng * ref.dot(tng)).normalized()
        y = tng.cross(x)
        prev_x = x
        for j in range(res):
            a_ = TAU * j / res
            verts.append(p + (x * math.cos(a_) + y * math.sin(a_)) * r)
    rows = n
    for i in range(rows if closed else rows - 1):
        i2 = (i + 1) % rows
        for j in range(res):
            j2 = (j + 1) % res
            faces.append((i * res + j, i * res + j2, i2 * res + j2, i2 * res + j))
    if not closed:
        c0 = len(verts)
        verts.append(path[0])
        c1 = len(verts)
        verts.append(path[-1])
        for j in range(res):
            faces.append((c0, (j + 1) % res, j))
            faces.append((c1, (rows - 1) * res + j, (rows - 1) * res + (j + 1) % res))
    ob = _mesh(name, verts, faces)
    _fix_normals(ob)
    return ob


def _beads_obj(name: str, centres: list[Vector], r: float, seg=10, rings=6) -> bpy.types.Object | None:
    if not centres:
        return None
    bm = bmesh.new()
    for c in centres:
        _sphere(bm, c, r, seg, rings)
    ob = geo.mesh_object(name, bm)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def _outline_pts(cut: str, W: float, L: float, n: int = 96) -> list[tuple[float, float]]:
    if cut == "emerald":
        oct_ = _emerald_oct(W, L)
        pts = []
        per = n // 8
        for k in range(8):
            a, b = oct_[k], oct_[(k + 1) % 8]
            for s in range(per):
                t = s / per
                pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        return pts
    f = _outline(cut, W, L)
    return [f(TAU * k / n) for k in range(n)]


def _normals2d(pts):
    n = len(pts)
    out = []
    for k in range(n):
        a, b = pts[(k - 1) % n], pts[(k + 1) % n]
        tx, ty = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(tx, ty) or 1.0
        out.append((ty / ln, -tx / ln))
    # make them point outward
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    if sum((p[0] - cx) * nn[0] + (p[1] - cy) * nn[1] for p, nn in zip(pts, out)) < 0:
        out = [(-a, -b) for a, b in out]
    return out


def _loft_outline(name: str, pts, section: list[tuple[float, float, float]]) -> bpy.types.Object:
    """Loft a closed (scale, outward offset, z) section along a closed 2D outline.

    A section entry with scale 0 and offset 0 collapses to one centre vertex (a cap)."""
    nrm = _normals2d(pts)
    n, m = len(pts), len(section)
    verts, faces = [], []
    idx = [[0] * m for _ in range(n)]
    centre = {}
    for j, (s, o, z) in enumerate(section):
        if s == 0 and o == 0:
            centre[j] = len(verts)
            verts.append(Vector((0.0, 0.0, z)))
    for i, ((x, y), (nx, ny)) in enumerate(zip(pts, nrm)):
        for j, (s, o, z) in enumerate(section):
            if j in centre:
                idx[i][j] = centre[j]
            else:
                idx[i][j] = len(verts)
                verts.append(Vector((x * s + nx * o, y * s + ny * o, z)))
    for i in range(n):
        i2 = (i + 1) % n
        for j in range(m):
            j2 = (j + 1) % m
            f = [idx[i][j], idx[i][j2], idx[i2][j2], idx[i2][j]]
            f = [v for k, v in enumerate(f) if v not in f[:k]]
            if len(f) >= 3:
                faces.append(tuple(f))
    ob = _mesh(name, verts, faces)
    _fix_normals(ob)
    return ob


def _bezel(cut: str, W: float, L: float, dims: dict, z_g: float, z_base: float, waist: float,
           milgrain: bool) -> tuple[bpy.types.Object, list[Vector]]:
    D = W
    wt = min(0.8, max(0.42, 0.075 * D))
    zt = z_g + dims["girdle"] / 2 + min(0.35, 0.22 * dims["crown"])
    zl = z_g - dims["pav"] * 0.45
    pts = _outline_pts(cut, W * 1.015, L * 1.015 if cut != "round" else W * 1.015)
    s_b = waist
    sec = [(1.0, -0.14, zt - 0.06), (1.0, -0.06, zt + 0.02), (1.0, wt * 0.35, zt + 0.06), (1.0, wt * 0.8, zt + 0.02),
           (1.0, wt, zt - 0.12), (1.0, wt, zl), (s_b, wt * 0.7, z_base + 0.25), (s_b, wt * 0.55, z_base),
           (s_b * 0.6, 0.0, z_base), (0.92, -0.05, zl + 0.1), (1.0, -0.06, z_g - 0.15)]
    ob = _loft_outline("bezel", pts, sec)
    beads = []
    if milgrain:
        nrm = _normals2d(pts)
        per = 0.42
        acc = 0.0
        for k in range(len(pts)):
            a, b = pts[k], pts[(k + 1) % len(pts)]
            seg = math.hypot(b[0] - a[0], b[1] - a[1])
            acc += seg
            if acc >= per:
                acc -= per
                nx, ny = nrm[k]
                beads.append(Vector((a[0] + nx * wt * 0.82, a[1] + ny * wt * 0.82, zt - 0.05)))
    return ob, beads


def _prongs(cut: str, W: float, L: float, dims: dict, z_g: float, count: int, base_fn, r: float):
    """Claws + a basket wire. base_fn(x, y) -> base point on the shank."""
    if cut == "emerald":
        oct_ = _emerald_oct(W, L)
        corners = [((oct_[k][0] + oct_[(k + 1) % 8][0]) / 2, (oct_[k][1] + oct_[(k + 1) % 8][1]) / 2)
                   for k in (1, 3, 5, 7)]
        pos = corners if count == 4 else corners + [(W / 2, 0.0), (-W / 2, 0.0)]
    else:
        f = _outline(cut, W, L)
        if cut == "pear":
            ts = [math.pi / 2, math.pi + 0.25, 1.5 * math.pi, TAU - 0.25] if count == 4 else \
                [math.pi / 2, 0.3, math.pi - 0.3, math.pi + 0.6, TAU - 0.6, 1.5 * math.pi]
        elif cut == "marquise":
            ts = [math.pi / 2, 1.5 * math.pi, 0.0, math.pi] if count == 4 else \
                [math.pi / 2, 1.5 * math.pi, 0.35, math.pi - 0.35, math.pi + 0.35, TAU - 0.35]
        else:
            ts = [math.pi / 4 + k * math.pi / 2 for k in range(4)] if count == 4 else \
                [math.pi / 6 + k * math.pi / 3 for k in range(6)]
        pos = [f(t) for t in ts]
    objs, tips = [], []
    zc = z_g + dims["crown"]
    for x, y in pos:
        d = math.hypot(x, y) or 1.0
        ox, oy = x / d, y / d
        top = Vector((x - ox * r * 0.7, y - oy * r * 0.7, z_g + dims["girdle"] / 2 + dims["crown"] * 0.28))
        gird = Vector((x + ox * r * 0.55, y + oy * r * 0.55, z_g))
        mid = Vector((x * 0.82 + ox * r * 0.6, y * 0.82 + oy * r * 0.6, z_g - dims["pav"] * 0.55))
        base = base_fn(x * 0.5, y * 0.5)
        pts = [base, (base + mid) / 2 + Vector((ox, oy, 0)) * 0.15, mid, gird, top]
        objs.append(_sweep_path("prong", pts, r, res=12))
        tips.append(top + Vector((0, 0, -r * 0.1)))
    tip_obj = _beads_obj("prong_tips", tips, r * 1.08, 14, 8)
    # basket wire under the girdle
    bp = _outline_pts(cut, W * 0.8, L * 0.8 if cut != "round" else W * 0.8, 48)
    basket = _sweep_path("basket", [Vector((x, y, z_g - dims["pav"] * 0.55)) for x, y in bp], r * 0.62,
                         closed=True, res=10)
    return objs + [tip_obj, basket], zc


# ----------------------------------------------------------------------------- build

def build(design: dict) -> list[bpy.types.Object]:
    p = design["params"]
    seed = int(design.get("seed", 0))
    rng = random.Random(seed * 31 + 7)
    arch = p["archetype"]
    R_in = p["inner_d"] / 2
    w0, t0 = p["band_width"], p["band_thick"]
    taper, org = p["taper"], p["organic"]
    finish = p["finish"]
    profile = p["profile"]
    stone = p["setting"] != "none" and not p["pearl"]
    two = p["two_tone"]

    metal = _metal_mat(p["metal"], finish)
    metal2 = _metal_mat(p["metal2"], "polished" if finish in ("grooves", "milgrain") else finish) if two else metal
    enamel = shaders.get("enamel", p["enamel_color"]) if p["enamel"] else None
    head_metal = metal2 if two and arch in ("solitaire", "cluster") else metal

    parts: list[tuple[bpy.types.Object, list]] = []   # (object, materials)
    cutters: list[bpy.types.Object] = []
    gems: list[tuple[bpy.types.Object, str, str, float, bool]] = []
    beads: list[Vector] = []
    bead_r = 0.17

    # ---- shank shape along theta
    hw_pow = {"signet": 3.0, "dome": 2.0, "solitaire": 3.0, "cluster": 3.0}.get(arch, 2.0)

    def k_head(th):
        return ((1 + math.cos(th)) / 2) ** hw_pow

    n1, n2, n3 = _onoise(seed + 1), _onoise(seed + 2), _onoise(seed + 3, (1, 2, 3))
    tb = {"dome": 0.5 + 1.5 * max(0.0, taper), "signet": 0.0, "band": 0.25 * max(0.0, taper),
          "double": 0.0, "sculptural": 0.4 * max(0.0, taper)}.get(arch, 0.3 * taper)

    def w_fn(th):
        w = w0 * (1 + taper * k_head(th))
        if arch == "sculptural":
            w *= 1 + 0.55 * org * n1(th)
        return max(1.0, w)

    def t_fn(th):
        t = t0 * (1 + tb * k_head(th))
        if arch == "sculptural":
            t *= 1 + 0.45 * org * n2(th)
        return max(0.9, t)

    def y_fn(th):
        return 0.35 * w0 * org * n3(th) if arch == "sculptural" else 0.0

    outer_mod = None
    inlay = p["enamel"] or (two and arch in ("band", "dome"))
    ch_frac, ch_depth = 0.46, 0.35
    if finish == "grooves":
        outer_mod = _groove_mod(w0, max(2, min(5, int(w0 / 1.5))))
    if inlay and arch in ("band", "dome", "double"):
        cm = _channel_mod(ch_frac, ch_depth)
        gm = outer_mod
        outer_mod = (lambda th, u, w: max(cm(th, u, w), gm(th, u, w))) if gm else cm
    n_phi = 160 if finish == "grooves" else (72 if inlay else 56)
    n_th = 240

    R_top = R_in + t_fn(0.0)
    shank_objs = []
    head_xyz = Vector((0, 0, R_top))
    head_normal = Vector((0, 0, 1))

    # ------------------------------------------------------------------ archetypes
    if arch == "chain":
        rw = max(0.42, t0 * 0.36)
        inner_w = 2 * rw * 1.25
        b = inner_w / 2 + rw
        Rc = R_in + b + rw * 0.2
        pitch_nom = 2 * rw * 2.35
        Nl = max(10, 2 * round(math.pi * Rc / pitch_nom))
        pitch = TAU * Rc / Nl
        a = pitch / 2 + 2 * rw * 0.55
        links = []
        for k in range(Nl):
            th = TAU * k / Nl
            pts = []
            for q in range(28):
                u = TAU * q / 28
                cu, su = math.cos(u), math.sin(u)
                pts.append((a * _spow(cu, 0.8), b * _spow(su, 0.8)))
            path = []
            for x_t, y_c in pts:
                if k % 2 == 0:   # lying in the tangent-axis plane
                    loc = Vector((x_t, y_c, 0))
                else:            # standing in the tangent-radial plane
                    loc = Vector((x_t, 0, y_c))
                # tangent direction at th is (cos th, 0, -sin th); radial (sin th, 0, cos th)
                tg = Vector((math.cos(th), 0, -math.sin(th)))
                rd = Vector((math.sin(th), 0, math.cos(th)))
                path.append(rd * Rc + tg * loc.x + Vector((0, 1, 0)) * loc.y + rd * loc.z)
            lk = _sweep_path(f"link{k}", path, rw, closed=True, res=14)
            links.append(lk)
        chain_a = _join("chain_a", links[0::2])
        chain_b = _join("chain_b", links[1::2])
        parts.append((chain_a, [metal]))
        parts.append((chain_b, [metal2 if two else metal]))
        R_top = Rc + b + rw
    elif arch in ("tension", ) or p["setting"] == "tension":
        W, L = stone_dims(p["cut"], p["stone_size"])
        z_g = R_in + t_fn(0.0) * 0.58
        half = (W / 2 - 0.45)
        thg = math.asin(min(0.9, half / z_g))
        sh = Shank(R_in, w_fn, t_fn, y_fn, profile, outer_mod, org, seed)
        so = sh.mesh("shank", thg, TAU - thg, n_th, n_phi, closed=False)
        shank_objs.append(so)
        g, dims = gem_mesh("stone", p["cut"], W, L)
        _place(g, Matrix.Translation((0, 0, z_g)))
        gems.append((g, p["stone_color"], p["cut"], W, False))
        head_xyz = Vector((0, 0, z_g + dims["crown"]))
    elif arch == "bypass":
        D = p["stone_size"] if (stone or p["pearl"]) else max(w0, t0) * 1.6
        Rt = R_in + t0
        beta = math.asin(min(0.72, max(0.3, (D * 0.62 + 0.6) / Rt)))
        Delta = max((w0 + 0.5) / 2, (D * 0.5 + w0 * 0.5 + 0.3) / 2)
        th0, th1 = -beta, TAU + beta

        def y_by(th):
            s = (th - th0) / (th1 - th0)
            return Delta * (2 * s - 1)

        def w_by(th):
            s = (th - th0) / (th1 - th0)
            e = min(s, 1 - s) * (th1 - th0) * Rt
            return w0 * (0.78 + 0.22 * _sstep(0.0, 4.0, e))

        sh = Shank(R_in, w_by, lambda th: t0, y_by, profile, outer_mod, org, seed)
        shank_objs.append(sh.mesh("shank", th0, th1, n_th + 40, n_phi, closed=False))
        for end, (th, scale) in enumerate(((th0, 1.0), (th1, 0.8))):
            pos = sh.point(th, math.pi / 2)
            nrm = Vector((math.sin(th), 0, math.cos(th)))
            if p["pearl"]:
                rp = D * scale / 2
                cup = geo.lathe("cup", [(0.0, -0.4), (rp * 0.38, -0.4), (rp * 0.52, rp * 0.1),
                                        (rp * 0.47, rp * 0.18), (0.0, 0.0)], segments=48)
                pr = _pearl_obj(rp)
                m = Matrix.Translation(pos) @ _frame(nrm)
                _place(cup, m @ Matrix.Translation((0, 0, -0.1)))
                _place(pr, m @ Matrix.Translation((0, 0, rp * 0.92)))
                parts.append((cup, [metal]))
                parts.append((pr, [_pearl_mat()]))
            elif stone:
                W, L = stone_dims(p["cut"], D * scale)
                W, L = (W, L)
                g, dims = gem_mesh("stone", p["cut"], W, L)
                lift = dims["pav"] * 0.9 + 0.2
                hd = _head(p, W, L, dims, 0.0, -lift - 0.3,
                           lambda x, y, lift=lift: Vector((x * 0.3, y * 0.3, -lift - 0.3)),
                           finish == "milgrain", head_metal)
                m = Matrix.Translation(pos) @ _frame(nrm) @ Matrix.Translation((0, 0, lift))
                _place(g, m)
                gems.append((g, p["stone_color"], p["cut"], W, False))
                for o, mats in hd:
                    _place(o, m)
                    parts.append((o, mats))
            else:
                rb = max(w0, t0) * 0.62 * scale + 0.3
                bm = bmesh.new()
                _sphere(bm, pos + nrm * (rb * 0.55), rb, 40, 24)
                ball = geo.mesh_object("terminal", bm)
                for pp in ball.data.polygons:
                    pp.use_smooth = True
                parts.append((ball, [metal2 if (two and end == 1) else metal]))
        head_xyz = Vector((0, 0, Rt + D * 0.6))
    else:
        clip = None
        sh = Shank(R_in, w_fn, t_fn, y_fn, profile, outer_mod, org, seed)
        if arch == "double":
            gap = 0.28
            w_b = max(1.4, w0 * 0.62)
            sh_b = Shank(R_in, lambda th: w_b, lambda th: t0 * 0.92, lambda th: w0 / 2 + gap + w_b / 2,
                         "court" if profile in ("flat", "square") else profile, None, 0.0, seed)
            yA = -(w_b + gap) / 2
            sh = Shank(R_in, w_fn, t_fn, lambda th: -(w_b / 2 + gap / 2), profile, outer_mod, org, seed)
            sh_b.y_fn = lambda th: w0 / 2 + gap / 2
            ob_b = sh_b.mesh("shank_b", 0.0, TAU, n_th, 56, closed=True)
            parts.append((ob_b, [metal2]))
            if finish == "milgrain":
                beads += _milgrain(sh_b, 0.0, R_in + t0, bead_r)
        if arch == "signet":
            face = p["face"]
            hw = w_fn(0.0)
            ratio = {"round": 1.0, "oval": 0.8, "cushion": 0.94, "octagon": 0.9}[face]
            fx, fy = hw * ratio, hw
            need_top = math.sqrt((fx / 2 + 0.4) ** 2 + (R_in + 2.2) ** 2)
            t_top = max(t0 * 1.8, need_top - R_in + 0.4)
            base_t = t_fn

            def t_sig(th, base_t=base_t, t_top=t_top):
                return base_t(th) + (t_top - t0) * k_head(th)
            sh.t_fn = t_sig
            R_out = R_in + t_top
            z_face = math.sqrt(max(0.0, R_out ** 2 - (fx / 2 - 0.25) ** 2))
            z_face = max(z_face, R_in + 2.0)
            clip = z_face - 0.03
            R_top = z_face
            plate_pts = _face_outline(face, fx, fy)
            pd = 1.6
            sec = [(0.0, 0.0, z_face - pd), (1.0, -0.05, z_face - pd), (1.0, 0.0, z_face - 0.35),
                   (1.0, -0.06, z_face - 0.08), (1.0, -0.2, z_face), (0.0, 0.0, z_face)]
            plate = _lathe_outline("signet_face", plate_pts, sec)
            plate_mat = metal2 if two else metal
            parts.append((plate, [plate_mat]))
            if p["enamel"]:
                inl = _lathe_outline("face_enamel", [(x * 0.72, y * 0.72) for x, y in plate_pts],
                                     [(0.0, 0.0, z_face - 0.4), (1.0, 0.0, z_face - 0.4), (1.0, 0.0, z_face + 0.012),
                                      (0.0, 0.0, z_face + 0.012)])
                parts.append((inl, [enamel]))
                # a thin bright border line: the cut edge of the champlevé
                ring_pts = [Vector((x * 0.725, y * 0.725, z_face + 0.004)) for x, y in plate_pts[::2]]
                parts.append((_sweep_path("face_rim", ring_pts, 0.07, closed=True, res=8), [plate_mat]))
            head_xyz = Vector((0, 0, z_face))
        ob = sh.mesh("shank", 0.0, TAU, n_th, n_phi, closed=True, clip_z=clip,
                     inner_split=(two and arch == "sculptural"))
        shank_objs.append(ob)
        if inlay and arch in ("band", "dome", "double"):
            st = _strip("inlay", sh, ch_frac, ch_depth, n_th)
            parts.append((st, [enamel if p["enamel"] else metal2]))
        R_top = R_in + sh.t_fn(0.0) if arch != "signet" else R_top
        if finish == "milgrain":
            skip = 0.0
            if arch in ("solitaire", "cluster"):
                skip = (p["stone_size"] * 0.7 + 1.0) / R_top
            elif arch == "signet":
                skip = (w_fn(0.0) * 0.5 + 0.6) / R_top
            beads += _milgrain(sh, skip, R_top, bead_r)

        # ---- heads
        if arch in ("solitaire", "cluster", "sculptural") and (stone or p["pearl"]) and p["setting"] != "flush":
            hh = p["head_height"]
            if p["pearl"]:
                rp = max(2.6, p["stone_size"] / 2)
                zc = R_top + rp * 0.82 + 0.4 + hh * 1.2
                cup = geo.lathe("cup", [(0.0, R_top - 0.6), (rp * 0.32, R_top - 0.6), (rp * 0.3, zc - rp * 0.95),
                                        (rp * 0.5, zc - rp * 0.8), (rp * 0.47, zc - rp * 0.74), (0.0, zc - rp * 0.9)],
                                segments=56)
                parts.append((cup, [head_metal]))
                pr = _pearl_obj(rp)
                _place(pr, Matrix.Translation((0, 0, zc)))
                parts.append((pr, [_pearl_mat()]))
                head_xyz = Vector((0, 0, zc + rp))
            else:
                W, L = stone_dims(p["cut"], p["stone_size"])
                g, dims = gem_mesh("stone", p["cut"], W, L)
                if p["setting"] == "bezel":
                    z_g = R_top + dims["pav"] * 0.55 + 0.5 + hh * 1.4
                else:
                    z_g = R_top + dims["pav"] * 0.8 + 0.35 + hh * 2.0
                _place(g, Matrix.Translation((0, 0, z_g)))
                gems.append((g, p["stone_color"], p["cut"], W, False))
                w_top = w_fn(0.0)

                def base_fn(x, y, R_top=R_top, w_top=w_top):
                    yy = max(-w_top * 0.32, min(w_top * 0.32, y))
                    xx = x
                    zz = math.sqrt(max(0.0, (R_top - 0.25) ** 2 - xx * xx))
                    return Vector((xx, yy, zz))

                for o, mats in _head(p, W, L, dims, z_g, R_top - 0.35, base_fn, finish == "milgrain", head_metal):
                    parts.append((o, mats))
                head_xyz = Vector((0, 0, z_g + dims["crown"]))
                if arch == "cluster":
                    for o, mats, gl in _halo(p, W, L, dims, z_g, R_top, head_metal):
                        parts.append((o, mats))
                        gems.extend(gl)
        elif p["setting"] == "flush" and stone:
            W, L = stone_dims(p["cut"], p["stone_size"])
            pos = sh.point(0.0, math.pi / 2)
            if arch == "signet":
                pos = Vector((0, 0, R_top))
            nrm = Vector((0, 0, 1))
            g, cut_o, lip = _flush_stone(p["cut"], W, L, pos, nrm, seed)
            gems.append((g, p["stone_color"], p["cut"], W, False))
            cutters.append(cut_o)
            parts.append((lip, [metal2 if (two and arch == "signet") else metal]))

        # ---- accents
        lay, nacc = p["accent_layout"], int(p["accents"])
        if lay == "shoulders" and nacc:
            half = max(1, nacc // 2)
            th_s = ((p["stone_size"] * 0.62 + 0.9) if (stone or p["pearl"]) else (w_fn(0) * 0.55 + 0.6)) / R_top
            th = th_s
            for k in range(half):
                w_here = sh.w_fn(th)
                ds = max(1.0, min(2.0, w_here * 0.55))
                for sgn in (1, -1):
                    t_ = sgn * th
                    pos = sh.point(t_, math.pi / 2)
                    nrm = sh.normal(t_, math.pi / 2)
                    g, cut_o, lip = _flush_stone("round", ds, ds, pos, nrm, seed + k)
                    gems.append((g, "paper", "round", ds, True))
                    cutters.append(cut_o)
                    parts.append((lip, [metal]))
                th += (ds + 0.3) / (R_top)
        elif lay == "scatter" and nacc:
            placed: list[tuple[Vector, float]] = []
            tries = 0
            while len(placed) < nacc and tries < 600:
                tries += 1
                t_ = rng.uniform(-1.25, 1.25) * (1.0 if arch != "sculptural" else 1.4)
                ph = math.pi / 2 + rng.uniform(-0.75, 0.75)
                ds = rng.choice([1.1, 1.3, 1.5, 1.8, 2.1])
                pos = sh.point(t_, ph)
                if any((pos - q).length < (ds + d2) / 2 + 0.45 for q, d2 in placed):
                    continue
                w_here = sh.w_fn(t_)
                u, _ = sh.uv(t_, ph)
                if abs(u - sh.y_fn(t_)) > w_here / 2 - ds / 2 - 0.35:
                    continue
                nrm = sh.normal(t_, ph)
                placed.append((pos, ds))
                g, cut_o, lip = _flush_stone("round", ds, ds, pos, nrm, seed + tries)
                colour = p["stone_color"] if (stone and rng.random() < 0.35) else "paper"
                gems.append((g, colour, "round", ds, True))
                cutters.append(cut_o)
                parts.append((lip, [metal]))

    # ---- join shank, cut holes, milgrain
    shank = _join("shank", shank_objs) if shank_objs else None
    if shank is not None:
        if cutters:
            cut = _join("cutters", cutters)
            mod = shank.modifiers.new("holes", "BOOLEAN")
            mod.operation = "DIFFERENCE"
            mod.object = cut
            try:
                mod.solver = "MANIFOLD"
            except TypeError:
                mod.solver = "EXACT"
            geo.apply_modifiers(shank)
            if len(shank.data.polygons) < 100:  # manifold solver refused: retry exact
                pass
            bpy.data.objects.remove(cut, do_unlink=True)
        mats = [metal, metal2] if (two and arch == "sculptural") else [metal]
        parts.insert(0, (shank, mats))
    if beads:
        parts.append((_beads_obj("milgrain", beads, bead_r), [metal]))

    # ---- materials, gem shaders
    out: list[bpy.types.Object] = []
    for o, mats in parts:
        if o is None:
            continue
        geo.assign(o, *mats)
        out.append(o)
    gem_cache: dict = {}
    for g, colour, cut, size, accent in gems:
        key = (colour, cut, round(size, 1), accent)
        if key not in gem_cache:
            gem_cache[key] = _gem_mat(colour, cut, size, accent)
        geo.assign(g, gem_cache[key])
        out.append(g)

    # ---- pose: mm -> m, tilt head toward camera, turn, stand on z = 0
    tilt = math.radians(9.0)
    turn = math.radians(rng.uniform(24.0, 38.0))
    M = Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(tilt, 4, "X") @ Matrix.Scale(MM, 4)
    for o in out:
        o.data.transform(M)
        o.data.update()
    lo, hi = geo.world_bbox(out)
    shift = Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    for o in out:
        o.data.transform(Matrix.Translation(shift))
        o.data.update()
    lo, hi = geo.world_bbox(out)
    _reflectors(lo, hi)
    _focus_stack(hi - lo)
    return out


# ----------------------------------------------------------------------------- helpers used by build

def _face_outline(face: str, fx: float, fy: float, n: int = 96) -> list[tuple[float, float]]:
    pts = []
    for k in range(n):
        t = TAU * k / n
        c, s = math.cos(t), math.sin(t)
        if face in ("round", "oval"):
            pts.append((fx / 2 * c, fy / 2 * s))
        elif face == "cushion":
            pts.append((fx / 2 * _spow(c, 0.55), fy / 2 * _spow(s, 0.55)))
        else:  # octagon
            pts = None
            break
    if pts is None:
        oct_ = _emerald_oct(fx, fy)
        c = 0.29 * fx
        a, b = fx / 2, fy / 2
        oct_ = [(a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c), (-a + c, -b), (a - c, -b)]
        pts = []
        per = n // 8
        for k in range(8):
            p0, p1 = oct_[k], oct_[(k + 1) % 8]
            for q in range(per):
                t = q / per
                pts.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))
    return pts


def _lathe_outline(name: str, pts, section) -> bpy.types.Object:
    """Like _loft_outline but section scale 0 collapses to the centre (closed caps)."""
    return _loft_outline(name, pts, section)


def _pearl_obj(r: float) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=r)
    # pearls are never perfect spheres
    for v in bm.verts:
        v.co.z *= 0.97
        v.co.x *= 1.01
    ob = geo.mesh_object("pearl", bm)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def _head(p: dict, W: float, L: float, dims: dict, z_g: float, z_base: float, base_fn, milgrain: bool,
          head_metal) -> list[tuple[bpy.types.Object, list]]:
    out = []
    setting = p["setting"]
    if setting in ("bezel",) or (setting == "tension"):
        waist = 0.55
        bz, beads = _bezel(p["cut"], W, L, dims, z_g, z_base, waist, milgrain)
        out.append((bz, [head_metal]))
        if beads:
            out.append((_beads_obj("bezel_milgrain", beads, 0.15), [head_metal]))
    else:
        count = 6 if setting == "prong6" else 4
        r = min(0.62, max(0.34, 0.055 * W))
        objs, _ = _prongs(p["cut"], W, L, dims, z_g, count, base_fn, r)
        for o in objs:
            if o is not None:
                out.append((o, [head_metal]))
    return out


def _halo(p: dict, W: float, L: float, dims: dict, z_g: float, R_top: float, head_metal):
    n = int(p["accents"])
    ds = 1.5
    for _ in range(3):
        pts = _outline_pts(p["cut"], W + 2 * (ds / 2 + 0.55), (L if p["cut"] != "round" else W) + 2 * (ds / 2 + 0.55), 192)
        per = sum(math.hypot(pts[(k + 1) % len(pts)][0] - pts[k][0], pts[(k + 1) % len(pts)][1] - pts[k][1])
                  for k in range(len(pts)))
        ds = max(0.9, min(2.2, per / n - 0.38))
    z_h = z_g - dims["pav"] * 0.25
    plate_sec = [(1.0, -ds / 2 - 0.3, z_h - 0.05), (1.0, -ds / 2 - 0.3, z_h - 0.75), (1.0, ds / 2 + 0.3, z_h - 0.75),
                 (1.0, ds / 2 + 0.34, z_h - 0.2), (1.0, ds / 2 + 0.22, z_h - 0.02)]
    inner = _outline_pts(p["cut"], W + 2 * (ds / 2 + 0.55), (L if p["cut"] != "round" else W) + 2 * (ds / 2 + 0.55), 192)
    plate = _loft_outline("halo_plate", inner, plate_sec)
    # stones evenly by arc length
    cum = [0.0]
    for k in range(len(inner)):
        a, b = inner[k], inner[(k + 1) % len(inner)]
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    per = cum[-1]
    gl, cut_objs, bead_pts = [], [], []
    nrm = _normals2d(inner)
    for k in range(n):
        target = per * k / n
        idx = max(i for i in range(len(inner)) if cum[i] <= target)
        x, y = inner[idx]
        g, dd = gem_mesh("halo_stone", "round", ds, ds)
        _place(g, Matrix.Translation((x, y, z_h + 0.02)))
        gl.append((g, "paper", "round", ds, True))
        c = _cone_cutter(ds, dd, Vector((x, y, z_h + 0.02)), Vector((0, 0, 1)))
        cut_objs.append(c)
        # beads between stones, on both edges
        t2 = per * (k + 0.5) / n
        j = max(i for i in range(len(inner)) if cum[i] <= t2)
        bx, by = inner[j]
        nx, ny = nrm[j]
        for o in (-ds / 2 - 0.08, ds / 2 + 0.08):
            bead_pts.append(Vector((bx + nx * o, by + ny * o, z_h + 0.1)))
    cutter = _join("halo_cut", cut_objs)
    mod = plate.modifiers.new("holes", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    mod.solver = "EXACT"
    geo.apply_modifiers(plate)
    bpy.data.objects.remove(cutter, do_unlink=True)
    # gallery posts down to the shank
    posts = []
    for x, y in [inner[len(inner) // 4], inner[3 * len(inner) // 4]]:
        top = Vector((x * 0.92, y * 0.92, z_h - 0.6))
        yy = max(-1.0, min(1.0, y * 0.3))
        base = Vector((x * 0.55, yy, math.sqrt(max(0.0, (R_top - 0.3) ** 2 - (x * 0.55) ** 2))))
        posts.append(_sweep_path("post", [base, (base + top) / 2 + Vector((x, 0, 0)) * 0.08, top], 0.42, res=12))
    res = [(plate, [head_metal], gl), (_beads_obj("halo_beads", bead_pts, 0.2), [head_metal], [])]
    res += [(o, [head_metal], []) for o in posts]
    return res


def _cone_cutter(D: float, dims: dict, pos: Vector, nrm: Vector) -> bpy.types.Object:
    rr = D / 2 * 0.9
    prof = [(0.0, -dims["pav"] * 1.05 - 0.1), (rr * 0.25, -dims["pav"] * 1.05 - 0.1), (rr, -0.05),
            (rr, 3.0), (0.0, 3.0)]
    c = geo.lathe("cutter", prof, segments=24)
    _place(c, Matrix.Translation(pos) @ _frame(nrm))
    return c


def _flush_stone(cut: str, W: float, L: float, pos: Vector, nrm: Vector, seed: int):
    """Gypsy set stone: table just under the surface, hole below for light, burnished lip."""
    g, dims = gem_mesh("flush_stone", cut, W, L)
    sink = dims["crown"] + 0.04 if cut != "cabochon" else 0.12
    m = Matrix.Translation(pos) @ _frame(nrm) @ Matrix.Translation((0, 0, -sink))
    _place(g, m)
    if cut == "round":
        c = _cone_cutter(W, dims, pos - nrm * sink, nrm)
        lip_pts = [Vector((W / 2 * 0.93 * math.cos(a), W / 2 * 0.93 * math.sin(a), -0.02))
                   for a in [TAU * k / 32 for k in range(32)]]
    else:
        pts = _outline_pts(cut, W * 0.95, L * 0.95, 48)
        sec = [(1.0, 0.0, -dims["pav"] - 0.15), (1.0, 0.0, 3.0), (0.0, 0.0, 3.0), (0.0, 0.0, -dims["pav"] - 0.15)]
        c = _loft_outline("cutter", pts, sec)
        _place(c, m)
        lip_pts = [Vector((x * 0.97, y * 0.97, -0.02)) for x, y in _outline_pts(cut, W, L, 48)]
        lip_pts = [lp + Vector((0, 0, 0)) for lp in lip_pts]
    lip = _sweep_path("lip", lip_pts, max(0.08, min(0.16, W * 0.045)), closed=True, res=8)
    _place(lip, Matrix.Translation(pos) @ _frame(nrm))
    return g, c, lip


def _milgrain(sh: Shank, skip: float, R_top: float, r: float) -> list[Vector]:
    out = []
    pitch = r * 2.5
    th = skip
    end = TAU - skip
    while th < end:
        for ph in (0.42, math.pi - 0.42):
            p = sh.point(th, ph)
            n = sh.normal(th, ph)
            out.append(p + n * (r * 0.35))
        th += pitch / (R_top + 0.0)
    return out


def _reflectors(lo: Vector, hi: Vector) -> None:
    """Softboxes only metal and stones can see: a jeweller's light tent."""
    S = max(hi - lo)
    c = (lo + hi) / 2
    cards = [
        # (name, centre offset in S, size (x, y) in S, strength)
        ("tent_top", Vector((0.0, 0.4, 3.2)), (3.2, 2.2), 2.6),
        ("tent_left", Vector((-2.6, -1.0, 0.9)), (0.7, 2.6), 3.2),
        ("tent_right", Vector((2.4, -0.2, 0.8)), (0.5, 2.2), 1.6),
        ("tent_front", Vector((0.3, -3.2, 0.2)), (2.2, 0.5), 0.9),
        ("tent_back", Vector((0.0, 3.0, 1.4)), (2.6, 0.6), 1.4),
    ]
    for name, off, (sx, sy), strength in cards:
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        ob = geo.mesh_object(name, bm)
        ob.scale = (sx * S, sy * S, 1)
        ob.location = c + off * S
        d = (c - ob.location)
        ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        geo.assign(ob, _card_mat(name, strength))
        ob.visible_camera = False
        ob.visible_diffuse = False
        ob.visible_shadow = False
        ob.visible_volume_scatter = False


def _focus_stack(size: Vector) -> None:
    """Rings are photographed focus-stacked. The shared stage picks an aperture for the depth
    of the object but caps it at f/32, which at 1:2 macro leaves ~3 mm sharp. Widen it at render."""
    sc = bpy.context.scene
    sc["ring_depth_mm"] = max(size.x, size.y) * 1000.0
    for h in list(bpy.app.handlers.render_pre):
        if getattr(h, "__name__", "") == "_ring_dof":
            bpy.app.handlers.render_pre.remove(h)
    bpy.app.handlers.render_pre.append(_ring_dof)


def _ring_dof(scene, *args) -> None:
    depth = scene.get("ring_depth_mm")
    cam = scene.camera
    if not depth or cam is None or not cam.data.dof.use_dof:
        return
    f = cam.data.lens
    s = cam.data.dof.focus_distance * 1000.0
    coc = 0.03
    # total depth of field ~ 0.9 x object depth: the front is crisp, the back just softens
    n = 0.9 * depth * f * f / (2 * coc * s * s)
    cam.data.dof.aperture_fstop = max(cam.data.dof.aperture_fstop, min(400.0, n))
