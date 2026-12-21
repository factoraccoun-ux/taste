"""Lamp builder: table lamps that are switched on.

The money shot is the glow: a warm point light sits inside the shade at the bulb, translucent
shades (paper, linen, canvas, opal glass, thin porcelain, smoked glass) carry it through, opaque
shades (metal, lacquer, glaze) throw a pool of light down onto the base and the surface.
Shades are single surfaces with rolled or bound edges, so light passes once and the edge still
reads as a real thickness.

Geometry follows engine/taste_engine/types/lamp.py (derived base height, stem diameter, shade height).
Front faces -Y, everything rests on z = 0. Cord, point light and harp shadows hang off the base.
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Vector

import geo
import shaders
from taste_engine.materials import MATERIALS
from taste_engine.palette import linear_rgb
from taste_engine.types import lamp as L

CAMERA = {"lens": 60, "elevation": 13, "azimuth": -16}

CM = 0.01
GLOWS = L.GLOWS
FABRIC = L.FABRIC


# ====================================================================== geometry helpers
def revolve(name: str, prof: list[tuple[float, float]], segments: int = 128, rmod=None, smooth: bool = True):
    """Revolve a (r, z) profile around Z with an optional r(r, z, theta, t) modifier.

    The profile runs in order; with theta counter-clockwise this orientation gives faces whose
    normals point to the profile's right-hand side (outward for a bottom-to-top outer profile).
    End points with r == 0 become single poles.
    """
    bm = bmesh.new()
    n = len(prof)
    rings = []
    for i, (r, z) in enumerate(prof):
        t = i / max(1, n - 1)
        if r <= 1e-7:
            rings.append([bm.verts.new((0.0, 0.0, z))])
            continue
        ring = []
        for j in range(segments):
            th = math.tau * j / segments
            rr = rmod(r, z, th, t) if rmod else r
            ring.append(bm.verts.new((math.cos(th) * rr, math.sin(th) * rr, z)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            for j in range(segments):
                bm.faces.new((a[0], b[(j + 1) % segments], b[j])[::-1])
        elif len(b) == 1:
            for j in range(segments):
                bm.faces.new((a[j], a[(j + 1) % segments], b[0]))
        else:
            for j in range(segments):
                k = (j + 1) % segments
                bm.faces.new((a[j], a[k], b[k], b[j]))
    ob = geo.mesh_object(name, bm)
    for p in ob.data.polygons:
        p.use_smooth = smooth
    return ob


def spline(pts: list[tuple[float, float]], n: int) -> list[tuple[float, float]]:
    """Catmull-Rom through control points, n samples."""
    P = [pts[0]] + pts + [pts[-1]]
    out = []
    segs = len(pts) - 1
    for k in range(n):
        u = k / (n - 1) * segs
        i = min(segs - 1, int(u))
        f = u - i
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        f2, f3 = f * f, f * f * f
        out.append(tuple(0.5 * (2 * p1[c] + (-p0[c] + p2[c]) * f + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * f2
                                + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * f3) for c in (0, 1)))
    return out


def arc(cx: float, cz: float, rad: float, a0: float, a1: float, n: int) -> list[tuple[float, float]]:
    return [(cx + math.cos(a0 + (a1 - a0) * i / n) * rad, cz + math.sin(a0 + (a1 - a0) * i / n) * rad) for i in range(n + 1)]


def ring(name: str, radius: float, minor: float, z: float, seg: int = 128, scale=(1.0, 1.0)):
    t = geo.torus(name, radius, minor, seg, 14, scale)
    t.location.z = z
    geo.apply_modifiers(t)
    for p in t.data.polygons:
        p.use_smooth = True
    return t


def rod(name: str, a: Vector, b: Vector, radius: float, seg: int = 16):
    d = b - a
    ob = geo.cylinder(name, radius, d.length, seg)
    ob.location = (a + b) / 2
    ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def sphere(name: str, radius: float, loc, seg: int = 24, squash: float = 1.0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(8, seg // 2), radius=radius)
    for v in bm.verts:
        v.co.z *= squash
    ob = geo.mesh_object(name, bm)
    ob.location = loc
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def flutes(n: int, depth: float, z0: float, z1: float, width: float = 0.72):
    """Concave vertical channels with flat lands between; fade out with rounded ends."""
    def mod(r, z, th, t):
        if depth <= 0:
            return r
        ph = (th * n / math.tau) % 1.0
        x = abs(ph - 0.5) / (width / 2)
        g = math.sqrt(max(0.0, 1 - x * x)) if x < 1 else 0.0
        span = max(1e-6, z1 - z0)
        u = (z - z0) / span
        if u <= 0 or u >= 1:
            return r
        e = min(u, 1 - u) / 0.08
        fade = math.sqrt(max(0.0, 1 - (1 - min(1.0, e)) ** 2))
        return r - depth * g * fade
    return mod


# ====================================================================== materials
def _lin(c: str) -> tuple[float, float, float]:
    return linear_rgb(c)


def _nt(name: str):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return mat, nt, out


def _node(nt, kind, **inputs):
    n = nt.nodes.new(kind)
    for k, v in inputs.items():
        if k in n.inputs:
            n.inputs[k].default_value = v
        else:
            setattr(n, k, v)
    return n


def shade_material(p: dict, sm: str, density: float = 1.0) -> bpy.types.Material:
    """Translucent shade: reflective outside, light-carrying, a pale liner inside."""
    m = MATERIALS[sm]
    col = _lin(p["shade_color"]) if m.tinted else _lin(m.base_color)
    mat, nt, out = _nt(f"shade:{sm}:{p['shade_color']}:{density}")
    L_ = nt.links
    tc = _node(nt, "ShaderNodeTexCoord")
    geom = _node(nt, "ShaderNodeNewGeometry")

    if sm == "glass_smoked":
        tint = tuple(min(1.0, c * 2.4 + 0.02) for c in col)
        tr = _node(nt, "ShaderNodeBsdfTransparent", Color=(*tint, 1))
        gl = _node(nt, "ShaderNodeBsdfGlossy", Roughness=0.03, Color=(1, 1, 1, 1))
        lw = _node(nt, "ShaderNodeLayerWeight", Blend=0.12)
        # a faint haze so the glass has body
        hz = _node(nt, "ShaderNodeBsdfDiffuse", Color=(*[c * 0.6 for c in col], 1))
        mx0 = _node(nt, "ShaderNodeMixShader", Fac=0.08)
        L_.new(tr.outputs[0], mx0.inputs[1]); L_.new(hz.outputs[0], mx0.inputs[2])
        mx = _node(nt, "ShaderNodeMixShader")
        L_.new(lw.outputs["Fresnel"], mx.inputs[0])
        L_.new(mx0.outputs[0], mx.inputs[1]); L_.new(gl.outputs[0], mx.inputs[2])
        L_.new(mx.outputs[0], out.inputs["Surface"])
        return mat

    # how much light the material carries, and how much of its own colour it keeps
    trans = {"paper": 0.62, "linen": 0.5, "canvas": 0.4, "glass_opal": 0.62, "porcelain_matte": 0.5}[sm]
    lum = 0.2126 * col[0] + 0.7152 * col[1] + 0.0722 * col[2]
    # dark fabrics block most light; pale ones glow. Keep chroma in the glow.
    tcol = tuple(min(1.0, (c ** 0.75) * 1.05) for c in col)
    if sm in ("paper", "glass_opal"):
        tcol = (0.95, 0.88, 0.76) if sm == "paper" else (0.92, 0.88, 0.82)
    tcol = tuple(c * density for c in tcol)
    front = _node(nt, "ShaderNodeBsdfPrincipled")
    front.inputs["Base Color"].default_value = (*col, 1)
    front.inputs["Roughness"].default_value = {"paper": 0.9, "linen": 0.88, "canvas": 0.92,
                                               "glass_opal": 0.32, "porcelain_matte": 0.42}[sm]
    if sm in FABRIC:
        front.inputs["Sheen Weight"].default_value = 0.35
        front.inputs["Sheen Roughness"].default_value = 0.45
    if sm == "glass_opal":
        front.inputs["Coat Weight"].default_value = 0.8
        front.inputs["Coat Roughness"].default_value = 0.04
    if sm == "porcelain_matte":
        front.inputs["Coat Weight"].default_value = 0.25
        front.inputs["Coat Roughness"].default_value = 0.2

    # fabric texture: slubs (irregular thick threads) that show strongly when backlit, a fine weave in bump
    if sm in ("linen", "canvas"):
        mp = _node(nt, "ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0, 1.0, 0.04)
        L_.new(tc.outputs["Object"], mp.inputs["Vector"])
        slub = _node(nt, "ShaderNodeTexNoise", Scale=420.0, Detail=3.0, Roughness=0.6)
        L_.new(mp.outputs[0], slub.inputs["Vector"])
        mp2 = _node(nt, "ShaderNodeMapping")
        mp2.inputs["Scale"].default_value = (0.05, 0.05, 1.0)
        L_.new(tc.outputs["Object"], mp2.inputs["Vector"])
        slub2 = _node(nt, "ShaderNodeTexNoise", Scale=360.0, Detail=3.0, Roughness=0.6)
        L_.new(mp2.outputs[0], slub2.inputs["Vector"])
        add = _node(nt, "ShaderNodeMath", operation="ADD")
        L_.new(slub.outputs["Fac"], add.inputs[0]); L_.new(slub2.outputs["Fac"], add.inputs[1])
        var = _node(nt, "ShaderNodeMapRange")
        var.inputs["From Min"].default_value = 0.75
        var.inputs["From Max"].default_value = 1.25
        var.inputs["To Min"].default_value = 0.78 if sm == "linen" else 0.88
        var.inputs["To Max"].default_value = 1.12 if sm == "linen" else 1.06
        L_.new(add.outputs[0], var.inputs["Value"])
        weave = _node(nt, "ShaderNodeTexChecker", Scale=1400.0 if sm == "linen" else 1900.0)
        L_.new(tc.outputs["Object"], weave.inputs["Vector"])
        bump = _node(nt, "ShaderNodeBump", Strength=0.18, Distance=0.0002)
        L_.new(weave.outputs["Fac"], bump.inputs["Height"])
        L_.new(bump.outputs[0], front.inputs["Normal"])
        fac_src = var.outputs["Result"]
    elif sm == "paper":
        # washi: long fibres and cloudy density, the fibres glow brighter than the pulp
        nz = _node(nt, "ShaderNodeTexNoise", Scale=60.0, Detail=8.0, Roughness=0.7, Distortion=0.4)
        L_.new(tc.outputs["Object"], nz.inputs["Vector"])
        vor = _node(nt, "ShaderNodeTexWave", wave_type="BANDS", Scale=55.0, Distortion=14.0, Detail=6.0)
        L_.new(tc.outputs["Object"], vor.inputs["Vector"])
        mix = _node(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
        L_.new(vor.outputs["Fac"], mix.inputs[0])
        mix.inputs[1].default_value = 0.25
        L_.new(nz.outputs["Fac"], mix.inputs[2])
        var = _node(nt, "ShaderNodeMapRange")
        var.inputs["From Min"].default_value = 0.4
        var.inputs["From Max"].default_value = 0.9
        var.inputs["To Min"].default_value = 0.8
        var.inputs["To Max"].default_value = 1.15
        L_.new(mix.outputs[0], var.inputs["Value"])
        bump = _node(nt, "ShaderNodeBump", Strength=0.08, Distance=0.0003)
        L_.new(nz.outputs["Fac"], bump.inputs["Height"])
        L_.new(bump.outputs[0], front.inputs["Normal"])
        fac_src = var.outputs["Result"]
    else:
        # glass and porcelain: a soft cloud in the density, very subtle
        nz = _node(nt, "ShaderNodeTexNoise", Scale=12.0, Detail=3.0)
        L_.new(tc.outputs["Object"], nz.inputs["Vector"])
        var = _node(nt, "ShaderNodeMapRange")
        var.inputs["To Min"].default_value = 0.94
        var.inputs["To Max"].default_value = 1.06
        L_.new(nz.outputs["Fac"], var.inputs["Value"])
        fac_src = var.outputs["Result"]

    # translucent colour, modulated by density
    tcol_n = _node(nt, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    tcol_n.inputs[0].default_value = 1.0
    tcol_n.inputs[6].default_value = (*tcol, 1)
    cmb = _node(nt, "ShaderNodeCombineColor")
    for ch in ("Red", "Green", "Blue"):
        L_.new(fac_src, cmb.inputs[ch])
    L_.new(cmb.outputs[0], tcol_n.inputs[7])
    tl = _node(nt, "ShaderNodeBsdfTranslucent")
    L_.new(tcol_n.outputs[2], tl.inputs["Color"])
    outer = _node(nt, "ShaderNodeMixShader", Fac=trans)
    L_.new(front.outputs[0], outer.inputs[1]); L_.new(tl.outputs[0], outer.inputs[2])

    # inside: fabric shades have a pale laminated liner; glass and porcelain are the same both sides
    if sm in FABRIC:
        liner = _node(nt, "ShaderNodeBsdfDiffuse", Color=(0.55, 0.53, 0.5, 1))
        ltl = _node(nt, "ShaderNodeBsdfTranslucent")
        L_.new(tcol_n.outputs[2], ltl.inputs["Color"])
        inner = _node(nt, "ShaderNodeMixShader", Fac=trans)
        L_.new(liner.outputs[0], inner.inputs[1]); L_.new(ltl.outputs[0], inner.inputs[2])
    else:
        inner = outer
    side = _node(nt, "ShaderNodeMixShader")
    L_.new(geom.outputs["Backfacing"], side.inputs[0])
    L_.new(outer.outputs[0], side.inputs[1]); L_.new(inner.outputs[0], side.inputs[2])
    L_.new(side.outputs[0], out.inputs["Surface"])
    return mat


def two_sided(base_mat: bpy.types.Material, inner=(0.62, 0.6, 0.56)) -> bpy.types.Material:
    """Copy of a shared material with a white-enamelled inside (opaque shades)."""
    mat = base_mat.copy()
    mat.name = base_mat.name + ":lined"
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    src = out.inputs["Surface"].links[0].from_socket
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    wh = nt.nodes.new("ShaderNodeBsdfPrincipled")
    wh.inputs["Base Color"].default_value = (*inner, 1)
    wh.inputs["Roughness"].default_value = 0.45
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(geom.outputs["Backfacing"], mx.inputs[0])
    nt.links.new(src, mx.inputs[1])
    nt.links.new(wh.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    return mat


def bulb_material(kelvin: float, strength: float) -> bpy.types.Material:
    mat, nt, out = _nt("bulb")
    bb = _node(nt, "ShaderNodeBlackbody", Temperature=kelvin)
    em = _node(nt, "ShaderNodeEmission", Strength=strength)
    nt.links.new(bb.outputs[0], em.inputs["Color"])
    # frosted glass: a soft falloff to the edge so the bulb is a form, not a flat disc
    lw = _node(nt, "ShaderNodeLayerWeight", Blend=0.45)
    gl = _node(nt, "ShaderNodeBsdfGlossy", Roughness=0.15)
    mx = _node(nt, "ShaderNodeMixShader")
    nt.links.new(lw.outputs["Facing"], mx.inputs[0])
    nt.links.new(em.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    return mat


def cord_material(colour: str) -> bpy.types.Material:
    """Braided textile flex: diagonal braid in bump, a soft sheen."""
    mat, nt, out = _nt(f"cord:{colour}")
    b = _node(nt, "ShaderNodeBsdfPrincipled", Roughness=0.62)
    b.inputs["Base Color"].default_value = (*_lin(colour), 1)
    b.inputs["Sheen Weight"].default_value = 0.5
    tc = _node(nt, "ShaderNodeTexCoord")
    wave = _node(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="DIAGONAL", Scale=900.0, Distortion=0.5)
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    bump = _node(nt, "ShaderNodeBump", Strength=0.5, Distance=0.0004)
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    nt.links.new(b.outputs[0], out.inputs["Surface"])
    return mat


# ====================================================================== parts
def build_base(p: dict, mat) -> tuple[list, float, float]:
    """Returns objects, base top z (m) and the radius of the top face where the stem lands."""
    kind = p["base"]
    W = p["base_width"] * CM
    R = W / 2
    h = L.base_height(p) * CM
    sd = L.stem_diameter(p) * CM
    flute_n = int(14 + 18 * (1 - p["fluting"])) if p["fluting"] > 0.05 else 0
    depth = (0.12 + 0.35 * p["fluting"]) * CM if flute_n else 0.0
    ease = min(0.35 * CM, h * 0.2)
    under = min(0.25 * CM, h * 0.12)  # shadow gap: a small undercut so the base sits on a foot line
    prof: list[tuple[float, float]]
    rmod = None
    if kind == "disc":
        e = min(h * 0.35, 0.5 * CM)
        prof = [(0, 0), (R - under * 2, 0), (R - under * 1.2, under * 0.5), (R - under * 0.6, under)]
        prof += [(R, under + 0.1 * h)] + arc(R - e, h - e, e, 0.0, math.pi / 2, 8)[1:]
        prof += [(R * 0.4, h), (0, h)]
        top_r = R * 0.4
    elif kind == "puck":
        e = h * 0.38
        prof = [(0, 0), (R - under * 2, 0), (R - under, under)]
        prof += [(R - e * 0.3, under + 0.02 * h)]
        prof += arc(R - e, h - e, e, 0.0, math.pi / 2, 10)
        prof += [(R * 0.4, h), (0, h)]
        top_r = R * 0.4
    elif kind == "dome":
        prof = [(0, 0), (R - under * 2, 0), (R - under, under)]
        for i in range(0, 25):
            a = math.pi / 2 * i / 24
            prof.append((max(sd * 0.6, R * math.cos(a)), under + (h - under) * math.sin(a) ** 0.9))
        prof.append((0, h))
        top_r = sd * 0.6
    elif kind == "cone":
        rt = max(sd * 0.75, R * 0.3)
        prof = [(0, 0), (R - under * 2, 0), (R - under, under), (R, under + ease)]
        for i in range(1, 20):
            t = i / 20
            prof.append((R + (rt - R) * t ** 0.85, under + ease + (h - under - ease * 2) * t))
        prof += arc(rt - ease, h - ease, ease, 0, math.pi / 2, 6)[:]
        prof += [(0, h)]
        top_r = rt
        if flute_n:
            rmod = flutes(flute_n, depth, under + ease * 2, h - ease * 2)
    elif kind == "block":
        # squircle plan: a soft square, with eased vertical edges
        e = min(h * 0.15, 0.6 * CM)
        prof = [(0, 0), (R - under * 2, 0), (R - under, under)]
        prof += arc(R - e, under + e, e, -math.pi / 2, 0, 6)[1:]
        prof += [(R, h * 0.5)]
        prof += arc(R - e, h - e, e, 0, math.pi / 2, 6)
        prof += [(0, h)]
        top_r = R * 0.5
        sq = 7.0
        fl = flutes(flute_n, depth, under + e, h - e) if flute_n else None

        def rmod(r, z, th, t, R=R, sq=sq, fl=fl):
            c, s = abs(math.cos(th)), abs(math.sin(th))
            k = (c ** sq + s ** sq) ** (-1 / sq)
            rr = r * k
            return fl(rr, z, th, t) if fl else rr
    elif kind == "gourd":
        neck = max(sd * 0.75, R * 0.32)
        ctrl = [(R * 0.62, 0.0), (R * 0.8, 0.04), (R * 0.97, 0.2), (R * 1.0, 0.4), (R * 0.9, 0.62),
                (R * 0.62, 0.8), (neck * 1.05, 0.93), (neck, 1.0)]
        prof = [(0, 0), (R * 0.58 - under, 0), (R * 0.6, under)]
        for r_, t_ in spline(ctrl, 60)[1:]:
            prof.append((r_, under + (h - under - 0.6 * CM) * t_))
        prof += [(neck * 1.12, h - 0.45 * CM), (neck * 1.12, h - 0.1 * CM), (neck * 0.9, h), (0, h)]
        top_r = neck
        if flute_n:
            rmod = flutes(flute_n, depth, h * 0.12, h * 0.85)
    else:  # sphere
        cut = 0.12
        prof = [(0, 0)]
        a0 = math.asin(-1 + cut * 2)
        top = max(sd * 0.5, R * 0.18)
        a1 = math.asin(math.sqrt(max(0.0, 1 - (top / R) ** 2)))
        zc = -R * math.sin(a0)
        pts = arc(0, zc, R, a0, a1, 40)
        prof += [(pts[0][0] - under, 0.0)] + pts
        prof += [(0, pts[-1][1])]
        scale_z = h / max(1e-6, pts[-1][1])
        prof = [(r_, z_ * scale_z) for r_, z_ in prof]
        top_r = top
        h = prof[-1][1]
        if flute_n:
            rmod = flutes(flute_n, depth, h * 0.1, h * 0.92)
    seg = max(128, flute_n * 12) if flute_n else (160 if kind in ("block",) else 128)
    ob = revolve("lamp_base", prof, seg, rmod)
    geo.assign(ob, mat)
    return [ob], h, top_r


def build_stem(p: dict, z0: float, z1: float, base_mat, metal) -> list:
    kind = p["stem"]
    d = L.stem_diameter(p) * CM
    r = d / 2
    objs = []
    if z1 - z0 < 0.002:
        return objs
    if kind == "rod":
        objs.append(_tube("stem", r, z0, z1, metal))
    elif kind == "twin":
        gap = r * 2.6
        for sx in (-1, 1):
            o = _tube(f"stem{sx}", r, z0, z1 - 0.6 * CM, metal)
            o.location.x = sx * gap
            objs.append(o)
        bridge = revolve("bridge", [(0, z1 - 0.9 * CM), (gap + r * 1.6, z1 - 0.9 * CM),
                                    (gap + r * 1.6, z1), (0, z1)], 64,
                         rmod=lambda rr, z, th, t: rr * (0.35 + 0.65 * abs(math.cos(th))) if rr > 0 else rr)
        geo.assign(bridge, metal)
        objs.append(bridge)
    elif kind == "tapered":
        prof = [(0, z0), (r, z0), (r * 0.98, z0 + 0.2 * CM)]
        for i in range(1, 21):
            t = i / 20
            prof.append((r * (1 - 0.55 * t ** 1.1), z0 + 0.2 * CM + (z1 - z0 - 0.2 * CM) * t))
        prof.append((0, z1))
        o = revolve("stem", prof, 48)
        geo.assign(o, metal)
        objs.append(o)
    elif kind == "turned":
        L_ = z1 - z0
        ctrl = [(r * 1.15, 0.0), (r * 1.2, 0.03), (r * 0.8, 0.07), (r * 0.95, 0.12), (r * 1.25, 0.2),
                (r * 0.95, 0.3), (r * 0.62, 0.45), (r * 0.55, 0.6), (r * 0.62, 0.72), (r * 0.95, 0.8),
                (r * 0.6, 0.86), (r * 0.7, 0.9), (r * 0.5, 0.96), (r * 0.45, 1.0)]
        prof = [(0, z0)] + [(rr, z0 + L_ * t) for rr, t in spline(ctrl, 90)] + [(0, z1)]
        o = revolve("stem", prof, 64)
        geo.assign(o, base_mat)
        objs.append(o)
    else:  # column
        e = min(r * 0.25, 0.5 * CM)
        prof = [(0, z0), (r, z0)] + arc(r - e, z1 - e, e, 0, math.pi / 2, 6) + [(0, z1)]
        fl = flutes(int(10 + 14 * (1 - p["fluting"])), (0.08 + 0.25 * p["fluting"]) * CM, z0 + e, z1 - e * 3) \
            if p["fluting"] > 0.3 else None
        o = revolve("stem", prof, 160 if fl else 96, fl)
        geo.assign(o, base_mat)
        objs.append(o)
    return objs


def _tube(name, r, z0, z1, mat):
    e = min(r * 0.3, 0.12 * CM)
    prof = [(0, z0), (r, z0), (r, z1 - e)] + arc(r - e, z1 - e, e, 0, math.pi / 2, 3)[1:] + [(0, z1)]
    o = revolve(name, prof, 32)
    geo.assign(o, mat)
    return o


def socket(z: float, metal, scale: float = 1.0, knob: bool = False) -> tuple[list, float]:
    """Brass/steel lamp holder with turned rings; returns objects and the top z."""
    s = scale
    h = 5.4 * CM * s
    R = 1.75 * CM * s
    prof = [(0, z), (0.7 * CM * s, z), (0.9 * CM * s, z + 0.3 * CM * s), (R * 0.92, z + 0.9 * CM * s),
            (R, z + 1.0 * CM * s), (R, z + 1.3 * CM * s), (R * 0.95, z + 1.4 * CM * s), (R * 0.95, z + 2.6 * CM * s),
            (R, z + 2.7 * CM * s), (R, z + 3.0 * CM * s), (R * 0.95, z + 3.1 * CM * s), (R * 0.95, z + h - 0.25 * CM * s),
            (R * 1.04, z + h - 0.2 * CM * s), (R * 1.04, z + h), (R * 0.8, z + h), (R * 0.8, z + h - 0.3 * CM), (0, z + h - 0.3 * CM)]
    o = revolve("socket", prof, 48)
    geo.assign(o, metal)
    objs = [o]
    if knob:
        # knurled turn knob through the side of the holder
        k = geo.cylinder("knob_shaft", 0.22 * CM * s, 1.4 * CM * s, 12, loc=(R + 0.6 * CM * s, 0, z + 2.0 * CM * s),
                         rot=(0, math.pi / 2, 0))
        kb = revolve("knob", [(0, 0), (0.85 * CM * s, 0), (0.95 * CM * s, 0.15 * CM * s), (0.95 * CM * s, 0.85 * CM * s),
                              (0.8 * CM * s, 1.0 * CM * s), (0, 1.0 * CM * s)], 40,
                     rmod=lambda rr, zz, th, t: rr * (1 - 0.035 * (0.5 + 0.5 * math.cos(th * 24))) if 0.1 < t < 0.9 else rr)
        kb.rotation_euler = (0, math.pi / 2, 0)
        kb.location = (R + 1.2 * CM * s, 0, z + 2.0 * CM * s)
        geo.assign(k, metal)
        geo.assign(kb, metal)
        objs += [k, kb]
    return objs, z + h


def bulb(centre_z: float, radius: float, mat, globe: bool = False) -> bpy.types.Object:
    """A60-style bulb: frosted globe on a neck; centre_z is the centre of the globe.
    `globe` makes a G-type decorative globe bulb (a sphere on a short neck) for exposed bulbs."""
    R = radius
    if globe:
        a0 = -math.acos(0.32)
        prof = [(0, centre_z - R * 1.22), (R * 0.3, centre_z - R * 1.22), (R * 0.32, centre_z - R * 1.0)]
        prof += arc(0, centre_z, R, a0, math.pi / 2, 28)
        o = revolve("bulb", prof, 48)
        geo.assign(o, mat)
        o.visible_shadow = False
        o.visible_diffuse = False
        return o
    prof = [(0, centre_z - R * 1.95), (R * 0.45, centre_z - R * 1.95), (R * 0.47, centre_z - R * 1.5)]
    prof += spline([(R * 0.47, -1.5), (R * 0.6, -1.05), (R * 0.92, -0.45), (R, 0.0)], 10)[1:]
    prof = prof[:3] + [(r_, centre_z + z_ * R) for r_, z_ in prof[3:]]
    prof += arc(0, centre_z, R, 0.0, math.pi / 2, 12)[1:]
    o = revolve("bulb", prof, 40)
    geo.assign(o, mat)
    o.visible_shadow = False
    o.visible_diffuse = False
    return o


# ====================================================================== shades
def shade_profile(p: dict) -> tuple[list[tuple[float, float]], bool, bool]:
    """(r, z) local to the shade bottom, bottom to top; and whether top / bottom are open."""
    kind = p["shade"]
    R = p["shade_diameter"] * CM / 2
    h = L.shade_height(p) * CM
    tp = p["shade_taper"]
    if kind in ("drum", "cone", "pleated"):
        k = {"drum": 0.35, "cone": 0.95, "pleated": 0.8}[kind]
        rt = R * max(0.32, 1 - k * tp)
        n = 24
        return [(R + (rt - R) * i / n, h * i / n) for i in range(n + 1)], True, True
    if kind == "dome":
        # superellipse quarter: taper makes it a softer, lower shoulder; a short skirt at the rim
        e = 1.6 + 1.6 * (1 - tp)
        skirt = h * 0.08
        pts = [(R, 0.0), (R * 0.998, skirt * 0.5)]
        for i in range(1, 41):
            a = math.pi / 2 * i / 40
            c, s = math.cos(a), math.sin(a)
            r_ = R * (c ** (2 / e))
            z_ = skirt + (h - skirt) * (s ** (2 / e))
            pts.append((r_, z_))
        pts[-1] = (0.0, h)
        return pts, False, True
    if kind == "bell":
        w = 0.5 + 0.25 * (1 - tp)
        ctrl = [(R, 0.0), (R * 0.93, 0.07), (R * (w + 0.12), 0.3), (R * w, 0.55), (R * (w - 0.02), 0.78),
                (R * w * 0.78, 0.93), (R * w * 0.42, 0.995), (0.0, 1.0)]
        pts = [(r_, h * t) for r_, t in spline(ctrl, 48)]
        pts[-1] = (0.0, h)
        return pts, False, True
    if kind == "disc":
        # a shallow hat: convex top, a turned-down lip
        lip = h * 0.22
        pts = [(R, 0.0), (R * 0.995, lip * 0.6), (R * 0.97, lip)]
        for i in range(1, 25):
            t = i / 24
            pts.append((R * 0.97 * (1 - t), lip + (h - lip) * (1 - (1 - t) ** (1.8 + tp))))
        pts[-1] = (0.0, h)
        return pts, False, True
    # globe: sphere (squashed by depth) with a collar opening at the bottom
    hole = max(L.stem_diameter(p) * CM * 0.9, R * 0.2, 2.4 * CM)
    a0 = -math.acos(min(0.95, hole / R))
    pts = []
    for i in range(49):
        a = a0 + (math.pi / 2 - a0) * i / 48
        pts.append((R * math.cos(a), (math.sin(a) - math.sin(a0)) * R))
    sc = h / pts[-1][1]
    pts = [(r_, z_ * sc) for r_, z_ in pts]
    pts[-1] = (0.0, h)
    return pts, False, False


def build_shade(p: dict, zb: float, mats: dict) -> tuple[list, dict]:
    kind = p["shade"]
    sm = p["shade_mat"]
    prof, open_top, open_bottom = shade_profile(p)
    prof = [(r, z + zb) for r, z in prof]
    R = p["shade_diameter"] * CM / 2
    h = L.shade_height(p) * CM
    info = {"open_top": open_top, "zb": zb, "zt": zb + h, "r_top": prof[-1][0], "r_bot": prof[0][0]}
    rmod = None
    seg = 160
    smooth = True
    if kind == "pleated":
        n = int(p["pleats"])
        seg = n * 2

        def rmod(r, z, th, t, n=n):
            ph = (th * n / math.tau) % 1.0
            tri = 1 - abs(ph - 0.5) * 2          # 0 at valleys, 1 at ridges
            return r * (1 - (math.pi / n) * 0.8 * (1 - tri))
        smooth = False
    sh = revolve("shade", prof, seg, rmod, smooth)
    geo.assign(sh, mats["shade"])
    if kind == "pleated" and "shade_alt" in mats:
        # alternate panels face the bulb at different angles: one set reads denser, like real folds
        sh.data.materials.append(mats["shade_alt"])
        for poly in sh.data.polygons:
            c = poly.center
            th = math.atan2(c.y, c.x) % math.tau
            poly.material_index = int(th / math.tau * seg) % 2
    objs = [sh]
    # edges: fabric binding / piping / a rolled metal band; rigid shades get a rolled lip in their own material
    trim = p["trim"]
    if sm in FABRIC:
        edge_mat = mats["piping"] if trim == "piping" else (mats["metal"] if trim == "band" else mats["shade_edge"])
        minor = {"piping": 0.32, "band": 0.18, "none": 0.22}[trim] * CM
        scale = (0.6, 1.0) if trim != "band" else (0.45, 2.4)
        rings = [(prof[0][0], prof[0][1]), (prof[-1][0], prof[-1][1])]
        for i, (rr, zz) in enumerate(rings):
            rmd = (lambda r_, z_, th, t: rmod(r_, z_, th, t)) if rmod else None
            o = ring(f"shade_edge{i}", rr, minor, zz, seg=max(128, seg * 2), scale=scale)
            if kind == "pleated":
                # pleated shades are bound with a straight band at each edge; sit it on the ridges
                o.scale = (1.0, 1.0, 1.0)
            geo.assign(o, edge_mat)
            objs.append(o)
        # the seam: a double layer of fabric that reads as a darker line when the shade is lit
        if kind != "pleated":
            th = math.radians(200)
            pts = [(math.cos(th) * (r_ + 0.05 * CM), math.sin(th) * (r_ + 0.05 * CM), z_) for r_, z_ in prof[1:-1]]
            seam = _strip("seam", pts, th, 0.45 * CM)
            geo.assign(seam, mats["shade"])
            objs.append(seam)
    else:
        lip_r = prof[0][0]
        minor = (0.28 if MATERIALS[sm].family == "metal" else 0.4) * CM
        if sm in ("glass_opal", "glass_smoked", "porcelain_matte"):
            minor = 0.3 * CM
        o = ring("shade_lip", lip_r - minor * 0.4, minor, prof[0][1] + minor * 0.2, seg=160,
                 scale=(0.7, 1.0))
        geo.assign(o, mats["metal"] if trim == "band" else mats["shade_edge"])
        objs.append(o)
    return objs, info


def _strip(name, pts, th, width):
    """A narrow ribbon following points on a surface of revolution (tangent direction = theta)."""
    bm = bmesh.new()
    tx, ty = -math.sin(th), math.cos(th)
    left, right = [], []
    for x, y, z in pts:
        left.append(bm.verts.new((x - tx * width / 2, y - ty * width / 2, z)))
        right.append(bm.verts.new((x + tx * width / 2, y + ty * width / 2, z)))
    for i in range(len(pts) - 1):
        bm.faces.new((left[i], right[i], right[i + 1], left[i + 1]))
    return geo.mesh_object(name, bm)


def fitter(p: dict, info: dict, sock_top: float, mats: dict, bulb_r: float) -> tuple[list, float]:
    """Harp + spider for open shades: two wires from the holder to a hub at the top of the shade."""
    objs = []
    zt = info["zt"]
    rt = info["r_top"]
    hub_z = zt - 0.35 * CM
    wire = 0.14 * CM
    metal = mats["metal"]
    # spider: three spokes to the top ring
    for k in range(3):
        a = math.radians(90 + k * 120)
        objs.append(rod(f"spoke{k}", Vector((0, 0, hub_z)), Vector((math.cos(a) * rt * 0.985, math.sin(a) * rt * 0.985, zt - 0.05 * CM)), wire))
    hub = revolve("hub", [(0, hub_z - 0.3 * CM), (0.7 * CM, hub_z - 0.3 * CM), (0.7 * CM, hub_z), (0, hub_z)], 32)
    objs.append(hub)
    # harp: an inverted U from a saddle under the holder to the hub, clear of the bulb
    span = bulb_r * 1.35
    z_sad = sock_top - 5.2 * CM
    pts = []
    for sx in (-1, 1):
        a = Vector((sx * span, 0, z_sad))
        b = Vector((sx * span, 0, hub_z - span * 0.9))
        objs.append(rod(f"harp{sx}", a, b, wire * 1.1))
        objs.append(rod(f"harp_top{sx}", b, Vector((0, 0, hub_z - 0.3 * CM)), wire * 1.1))
        objs.append(rod(f"saddle{sx}", Vector((0, 0, z_sad)), a, wire * 1.1))
    for o in objs:
        geo.assign(o, metal)
    return objs, hub_z


def finial(kind: str, z: float, metal, scale: float = 1.0) -> list:
    s = scale
    if kind == "none":
        return []
    if kind == "ball":
        o = revolve("finial", [(0, z)] + [(0.25 * CM * s, z), (0.25 * CM * s, z + 0.35 * CM * s)]
                    + [(r_, z_) for r_, z_ in arc(0, z + 1.2 * CM * s, 0.9 * CM * s, -math.pi / 2 + 0.3, math.pi / 2, 20)], 48)
    elif kind == "acorn":
        ctrl = [(0.3, 0.0), (0.3, 0.25), (0.75, 0.35), (0.78, 0.5), (0.55, 0.6), (0.65, 0.68), (0.62, 0.95),
                (0.42, 1.35), (0.16, 1.65), (0.0, 1.75)]
        o = revolve("finial", [(0, z)] + [(r_ * CM * s, z + z_ * CM * s) for r_, z_ in spline(ctrl, 40)], 48)
    else:  # disc
        o = revolve("finial", [(0, z), (0.25 * CM * s, z), (0.25 * CM * s, z + 0.3 * CM * s), (1.2 * CM * s, z + 0.35 * CM * s),
                               (1.25 * CM * s, z + 0.5 * CM * s), (1.1 * CM * s, z + 0.65 * CM * s), (0, z + 0.7 * CM * s)], 48)
    geo.assign(o, metal)
    return [o]


def pull_chain(x: float, y: float, z_top: float, length: float, metal) -> list:
    """Ball chain with a turned pull: small beads, one mesh."""
    bead_r = 0.11 * CM
    pitch = 0.32 * CM
    bm = bmesh.new()
    n = int(length / pitch)
    for i in range(n):
        m = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=5, radius=bead_r)
        for v in m["verts"]:
            v.co += Vector((x, y, z_top - i * pitch))
    o = geo.mesh_object("chain", bm)
    for poly in o.data.polygons:
        poly.use_smooth = True
    zb = z_top - n * pitch
    pull = revolve("pull", [(0, zb - 2.6 * CM), (0.35 * CM, zb - 2.6 * CM), (0.45 * CM, zb - 2.3 * CM), (0.38 * CM, zb - 0.6 * CM),
                            (0.18 * CM, zb - 0.1 * CM), (0, zb)], 32)
    pull.location = (x, y, 0)
    geo.assign(o, metal)
    geo.assign(pull, metal)
    return [o, pull]


def build_cord(p: dict, base_r: float, z_exit: float, mat, switch: bool, metal) -> list:
    """Cord leaves the back of the base and trails across the surface to the right, out of the light."""
    cr = 0.26 * CM
    y0 = base_r * 0.97
    # drops to the floor behind the base, then wanders off sideways in a loose S, staying on the floor
    # (running straight back into the sweep read as a rigid wire climbing into the air)
    pts = [(0.0, y0 - 0.3 * CM, z_exit), (0.0, y0 + 1.2 * CM, max(cr, z_exit * 0.5)), (1.2 * CM, y0 + 3.2 * CM, cr),
           (5 * CM, y0 + 4.5 * CM, cr), (11 * CM, y0 + 2.5 * CM, cr), (18 * CM, y0 - 1.5 * CM, cr),
           (27 * CM, y0 - 3.0 * CM, cr), (38 * CM, y0 - 1.0 * CM, cr), (55 * CM, y0 + 1.5 * CM, cr),
           (90 * CM, y0 - 2.0 * CM, cr)]
    c = geo.sweep("cord", pts, cr, resolution=12)
    for poly in c.data.polygons:
        poly.use_smooth = True
    geo.assign(c, mat)
    objs = [c]
    # strain relief grommet where the cord enters the base
    g = geo.cylinder("grommet", cr * 1.9, 0.7 * CM, 24, loc=(0.0, y0 - 0.05 * CM, z_exit), rot=(math.pi / 2, 0, 0))
    geo.assign(g, mats_rubber())
    objs.append(g)
    if switch:
        # inline rocker switch lying on the cord
        sx, sy = 24 * CM, y0 + 16 * CM
        body = revolve("switch", [(0, 0), (0.75 * CM, 0), (0.85 * CM, 0.15 * CM), (0.85 * CM, 0.9 * CM),
                                  (0.6 * CM, 1.3 * CM), (0, 1.35 * CM)], 48,
                       rmod=lambda r_, z_, th, t: r_ * (1.0 / max(0.45, (abs(math.cos(th)) ** 4 + (abs(math.sin(th)) * 2.4) ** 4) ** 0.25)))
        body.location = (sx, sy, 0)
        body.rotation_euler = (0, 0, math.atan2(6, 12))
        body.scale = (2.4, 1.0, 1.0)
        geo.assign(body, mat_switch(p))
        rock = sphere("rocker", 0.42 * CM, (sx, sy, 1.15 * CM), 20, 0.45)
        rock.rotation_euler = (0, 0, math.atan2(6, 12))
        geo.assign(rock, metal)
        objs += [body, rock]
    return objs


_rubber_cache = {}


def mats_rubber():
    if "r" not in _rubber_cache or _rubber_cache["r"].name not in bpy.data.materials:
        _rubber_cache["r"] = shaders.get("rubber", "graphite")
    return _rubber_cache["r"]


def mat_switch(p):
    return shaders.get("nylon_matte", "soot" if _dark_cord(p) else "paper")


def _dark_cord(p: dict) -> bool:
    from taste_engine.palette import lightness
    from taste_engine.features import colour_of_material
    c = colour_of_material(p["base_mat"], p["base_color"])
    return lightness(c) < 0.55


# ====================================================================== assembly
def build(design: dict) -> list[bpy.types.Object]:
    _rubber_cache.clear()
    p = design["params"]
    sm, bm_id = p["shade_mat"], p["base_mat"]
    metal = shaders.get(p["metal"], None)
    base_mat = shaders.get(bm_id, p["base_color"])
    if sm in GLOWS:
        shade_m = shade_material(p, sm)
    else:
        shade_m = two_sided(shaders.get(sm, p["shade_color"]))
    mats = {
        "shade": shade_m,
        "shade_edge": shade_m if sm in GLOWS and sm not in FABRIC else (
            shaders.get("canvas", p["shade_color"]) if sm in FABRIC and MATERIALS[sm].tinted else
            (shaders.get("canvas", "paper") if sm == "paper" else shaders.get(sm, p["shade_color"]))),
        "piping": shaders.get("canvas", p["base_color"]),
        "metal": metal,
    }
    if p["shade"] == "pleated" and sm in GLOWS:
        mats["shade_alt"] = shade_material(p, sm, 0.7)

    H = p["height"] * CM
    D = p["shade_diameter"] * CM
    sh_h = L.shade_height(p) * CM
    zb = H - sh_h
    kind = p["shade"]

    objs, base_top, top_r = build_base(p, base_mat)
    base = objs[0]

    # bulb size follows the shade
    bulb_r = min(3.0 * CM, max(1.9 * CM, D * 0.085))
    if kind in ("drum", "cone", "pleated"):
        bulb_c = zb + sh_h * 0.5
    elif kind == "globe":
        bulb_c = zb + sh_h * 0.5
    elif kind == "disc":
        bulb_r = min(4.8 * CM, max(3.0 * CM, D * 0.11))
        bulb_c = zb - bulb_r * 0.35
    else:  # dome, bell: the bulb sits up inside, out of sight from the side
        bulb_c = zb + sh_h * (0.42 if kind == "dome" else 0.5)
    sock_scale = 0.85 if bulb_r < 2.4 * CM else 1.0
    sock_h = 5.4 * CM * sock_scale
    sock_z = bulb_c - bulb_r * (1.22 if kind == "disc" else 1.95) - sock_h + 0.5 * CM
    if kind == "globe":
        sock_z = max(sock_z, zb + 0.2 * CM)
    sock_z = max(sock_z, base_top + 1.0 * CM)

    # stem from the base to the holder, with turned collars at each end
    sd = L.stem_diameter(p) * CM
    stem_top = sock_z
    objs += build_stem(p, base_top - 0.1 * CM, stem_top, base_mat, metal)
    collar_r = max(sd / 2 * 1.25, 0.9 * CM) if p["stem"] in ("rod", "tapered", "twin") else sd / 2 * 1.06
    if p["stem"] != "twin":
        c = revolve("collar", [(0, base_top - 0.1 * CM), (collar_r, base_top - 0.1 * CM), (collar_r, base_top + 0.35 * CM),
                               (collar_r * 0.8, base_top + 0.6 * CM), (0, base_top + 0.6 * CM)], 48)
        geo.assign(c, metal)
        objs.append(c)
    else:
        for sx in (-1, 1):
            c = revolve(f"collar{sx}", [(0, base_top - 0.1 * CM), (sd / 2 * 1.5, base_top - 0.1 * CM), (sd / 2 * 1.5, base_top + 0.3 * CM),
                                        (sd / 2 * 1.1, base_top + 0.5 * CM), (0, base_top + 0.5 * CM)], 32)
            c.location.x = sx * sd / 2 * 2.6
            geo.assign(c, metal)
            objs.append(c)

    knob = p["switch"] == "rotary"
    so, sock_top = socket(sock_z, metal, sock_scale, knob)
    objs += so

    # the bulb, and the light that it really is
    kelvin = p["bulb_kelvin"]
    visible_bulb = kind in ("disc",) or sm == "glass_smoked"
    bulb_strength = 3.2 if visible_bulb else 6.0
    b = bulb(bulb_c, bulb_r, bulb_material(kelvin, bulb_strength), globe=kind == "disc")
    objs.append(b)

    sh_objs, info = build_shade(p, zb, mats)
    objs += sh_objs
    if kind in ("drum", "cone", "pleated"):
        fo, hub_z = fitter(p, info, sock_top, mats, bulb_r)
        objs += fo
        objs += finial(p["finial"], hub_z, metal)
        if p["diffuser"]:
            r0 = info["r_bot"] * 0.97 if kind != "pleated" else info["r_bot"] * (1 - math.pi / p["pleats"] * 0.55)
            dif = revolve("diffuser", [(0, zb + 0.4 * CM), (r0, zb + 0.4 * CM)], 96)
            geo.assign(dif, shade_material(dict(p, shade_color="paper"), "glass_opal"))
            objs.append(dif)
    elif kind in ("dome", "bell"):
        objs += finial(p["finial"], info["zt"] - 0.05 * CM, metal, 0.8)
    if kind == "globe":
        # fitter collar where the globe meets the holder
        hole = shade_profile(p)[0][0][0]
        col = revolve("gallery", [(0, zb - 0.6 * CM), (hole * 1.15, zb - 0.6 * CM), (hole * 1.15, zb + 0.25 * CM),
                                  (hole * 0.95, zb + 0.45 * CM), (0, zb + 0.45 * CM)], 64)
        geo.assign(col, metal)
        objs.append(col)

    if p["switch"] == "pull":
        top = sock_z + 0.4 * CM
        length = max(3 * CM, (sock_z - zb) + 6 * CM) if kind not in ("disc",) else 6 * CM
        length = min(length, max(2 * CM, sock_z - base_top - 4 * CM))
        objs += pull_chain(1.9 * CM * sock_scale, -0.3 * CM, top, length, metal)
    if p["switch"] == "push":
        # push button on the base top, at the front right
        r_b = p["base_width"] * CM / 2
        push_r = 0.75 * CM
        px = r_b * 0.62 * math.cos(math.radians(-55))
        py = r_b * 0.62 * math.sin(math.radians(-55))
        if p["base"] in ("gourd", "sphere", "dome", "cone"):
            # no flat top: the switch goes on the cord instead (put it on the cord, like a real one)
            pass
        else:
            ring_ = revolve("push_ring", [(0, base_top - 0.1 * CM), (push_r * 1.35, base_top - 0.1 * CM),
                                          (push_r * 1.35, base_top + 0.12 * CM), (push_r * 1.05, base_top + 0.18 * CM),
                                          (0, base_top + 0.18 * CM)], 40)
            btn = revolve("push", [(0, base_top), (push_r, base_top), (push_r, base_top + 0.35 * CM),
                                   (push_r * 0.85, base_top + 0.45 * CM), (0, base_top + 0.42 * CM)], 40)
            for o in (ring_, btn):
                o.location = (px, py, 0)
                geo.assign(o, metal)
                objs += [o]

    # point light at the bulb: this is the light that reaches the shade, the base and the table
    ld = bpy.data.lights.new("bulb_light", "POINT")
    ld.shadow_soft_size = bulb_r * 0.9
    ld.use_temperature = True
    ld.temperature = kelvin
    area = (D / 0.36) ** 2
    ld.energy = (7.0 if sm in GLOWS else 9.0) * area * {"glass_smoked": 0.7, "glass_opal": 0.6}.get(sm, 1.0)
    lo = geo.link(bpy.data.objects.new("bulb_light", ld))
    lo.location = (0, 0, bulb_c)

    # cord
    cord_c = "soot" if _dark_cord(p) else ("paper" if p["metal"] not in ("bronze", "copper") else "tobacco")
    z_exit = min(L.base_height(p) * CM * 0.35, 1.2 * CM) if p["base"] not in ("disc",) else L.base_height(p) * CM * 0.5
    br = p["base_width"] * CM / 2
    if p["base"] == "gourd":
        br *= 0.6
    elif p["base"] == "sphere":
        br *= 0.45
    cord_objs = build_cord(p, br, max(z_exit, 0.3 * CM), cord_material(cord_c),
                           p["switch"] == "cord" or (p["switch"] == "push" and p["base"] in ("gourd", "sphere", "dome", "cone")),
                           metal)

    # hang the extras off the base so the stage moves and turns them with it, but frames only the lamp
    for o in cord_objs + [lo]:
        o.parent = base
    return objs
