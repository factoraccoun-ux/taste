"""Procedural materials for every id in engine/taste_engine/materials.py.

`get(material_id, colour)` returns a cached bpy material. Colours are palette names or hex.
All textures use Object coordinates in metres, so detail is physically scaled.
"""
from __future__ import annotations

import bpy

from taste_engine.materials import MATERIALS
from taste_engine.palette import linear_rgb

_cache: dict[tuple, bpy.types.Material] = {}


def reset() -> None:
    _cache.clear()


def rgba(c: str, mul: float = 1.0) -> tuple[float, float, float, float]:
    r, g, b = linear_rgb(c)
    return (r * mul, g * mul, b * mul, 1.0)


class NB:
    """Tiny node-building helper."""

    def __init__(self, mat: bpy.types.Material):
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.out = self.n("ShaderNodeOutputMaterial", 600, 0)
        self.bsdf = self.n("ShaderNodeBsdfPrincipled", 300, 0)
        self.link(self.bsdf, 0, self.out, "Surface")
        self._coord = None

    def n(self, kind: str, x: float = 0, y: float = 0, **inputs):
        node = self.nt.nodes.new(kind)
        node.location = (x, y)
        for k, v in inputs.items():
            if k in node.inputs:
                node.inputs[k].default_value = v
            else:
                setattr(node, k, v)
        return node

    def link(self, a, a_out, b, b_in) -> None:
        self.nt.links.new(a.outputs[a_out], b.inputs[b_in])

    def coord(self):
        if self._coord is None:
            tc = self.n("ShaderNodeTexCoord", -1200, 0)
            self._coord = tc
        return self._coord

    def noise(self, scale: float, detail: float = 4, rough: float = 0.55, distortion: float = 0.0, x=-900, y=0, dims="3D"):
        nz = self.n("ShaderNodeTexNoise", x, y)
        nz.noise_dimensions = dims
        nz.inputs["Scale"].default_value = scale
        nz.inputs["Detail"].default_value = detail
        nz.inputs["Roughness"].default_value = rough
        nz.inputs["Distortion"].default_value = distortion
        self.link(self.coord(), "Object", nz, "Vector")
        return nz

    def ramp(self, src, src_out, stops: list[tuple[float, tuple]], x=-600, y=0):
        r = self.n("ShaderNodeValToRGB", x, y)
        els = r.color_ramp.elements
        while len(els) > 1:
            els.remove(els[-1])
        els[0].position = stops[0][0]
        els[0].color = stops[0][1]
        for pos, col in stops[1:]:
            e = els.new(pos)
            e.color = col
        self.link(src, src_out, r, "Fac")
        return r

    def bump(self, src, src_out, strength: float, distance: float = 0.001, x=0, y=-400):
        b = self.n("ShaderNodeBump", x, y)
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = distance
        self.link(src, src_out, b, "Height")
        self.link(b, "Normal", self.bsdf, "Normal")
        return b

    def maprange(self, src, src_out, fmin, fmax, tmin, tmax, x=-300, y=-200):
        m = self.n("ShaderNodeMapRange", x, y)
        m.inputs["From Min"].default_value = fmin
        m.inputs["From Max"].default_value = fmax
        m.inputs["To Min"].default_value = tmin
        m.inputs["To Max"].default_value = tmax
        self.link(src, src_out, m, "Value")
        return m

    def set(self, **kw) -> None:
        for k, v in kw.items():
            self.bsdf.inputs[k].default_value = v


def _colour_var(nb: NB, base: tuple, amount: float, scale: float):
    """Subtle low-frequency colour variation so nothing is perfectly uniform."""
    nz = nb.noise(scale, 2, 0.5, x=-900, y=300)
    lo = tuple(min(1, c * (1 - amount)) for c in base[:3]) + (1,)
    hi = tuple(min(1, c * (1 + amount)) for c in base[:3]) + (1,)
    r = nb.ramp(nz, "Fac", [(0.3, lo), (0.7, hi)], y=300)
    nb.link(r, "Color", nb.bsdf, "Base Color")
    return r


def _metal(nb: NB, m, colour):
    base = rgba(m.base_color or colour)
    if m.id == "aluminium_anodised" and colour:
        base = rgba(colour, 0.9)
    rough = {"brass_polished": 0.09, "gold_18k": 0.07, "silver": 0.08, "steel_polished": 0.06, "rose_gold": 0.08,
             "steel_brushed": 0.26, "gunmetal": 0.2, "brass_aged": 0.32, "bronze": 0.38, "copper": 0.18,
             "aluminium_anodised": 0.3, "blackened_steel": 0.42}.get(m.id, 0.2)
    nb.set(Metallic=1.0, Roughness=rough)
    _colour_var(nb, base, 0.06 if rough < 0.2 else 0.14, 40)
    # roughness variation: fingerprints and wear
    nz = nb.noise(120, 6, 0.6, x=-900, y=-200)
    mr = nb.maprange(nz, "Fac", 0.3, 0.8, rough * 0.75, rough * 1.35)
    nb.link(mr, "Result", nb.bsdf, "Roughness")
    if m.id in ("steel_brushed", "aluminium_anodised", "gunmetal"):
        nb.set(**{"Anisotropic": 0.55})
        # brushed lines: stretched noise
        mp = nb.n("ShaderNodeMapping", -1000, -500)
        mp.inputs["Scale"].default_value = (1.0, 1.0, 120.0)
        nb.link(nb.coord(), "Object", mp, "Vector")
        nz2 = nb.n("ShaderNodeTexNoise", -800, -500)
        nz2.inputs["Scale"].default_value = 900
        nz2.inputs["Detail"].default_value = 2
        nb.link(mp, "Vector", nz2, "Vector")
        nb.bump(nz2, "Fac", 0.04, 0.0002)
    elif m.id in ("bronze", "brass_aged", "blackened_steel"):
        nz3 = nb.noise(800, 8, 0.7, x=-900, y=-700)
        nb.bump(nz3, "Fac", 0.08, 0.0003)


def _ceramic(nb: NB, m, colour):
    base = rgba(colour or m.base_color or "#ccc")
    if m.id == "raw_clay":
        base = rgba(colour or m.base_color)
        nb.set(Roughness=0.88)
        _colour_var(nb, base, 0.12, 60)
        nz = nb.noise(900, 8, 0.75, x=-900, y=-400)
        nb.bump(nz, "Fac", 0.25, 0.0004)
        return
    rough = {"glaze_gloss": 0.06, "glaze_satin": 0.32, "glaze_speckle": 0.18, "porcelain_matte": 0.55}.get(m.id, 0.2)
    nb.set(Roughness=rough, **{"Subsurface Weight": 0.08 if m.id == "porcelain_matte" else 0.0,
                               "Coat Weight": 0.5 if m.id == "glaze_gloss" else 0.0, "Coat Roughness": 0.03})
    # glaze breaking at edges: lighter where the glaze runs thin (pointiness), richer in hollows
    geo = nb.n("ShaderNodeNewGeometry", -1200, 600)
    edge = nb.maprange(geo, "Pointiness", 0.48, 0.56, 0.0, 1.0, x=-900, y=600)
    pool = tuple(c * 0.72 for c in base[:3]) + (1,)
    thin = tuple(min(1, c * 1.25 + 0.04) for c in base[:3]) + (1,)
    mix1 = nb.n("ShaderNodeMix", -500, 500)
    mix1.data_type = "RGBA"
    nb.link(edge, "Result", mix1, 0)
    mix1.inputs[6].default_value = pool
    mix1.inputs[7].default_value = thin
    # flowing variation
    nz = nb.noise(18, 3, 0.5, distortion=0.6, x=-900, y=300)
    mix2 = nb.n("ShaderNodeMix", -250, 400)
    mix2.data_type = "RGBA"
    mix2.inputs[0].default_value = 0.0
    nb.link(nz, "Fac", mix2, 0)
    mix2.inputs[6].default_value = base
    nb.link(mix1, 2, mix2, 7)
    fac = nb.maprange(nz, "Fac", 0.35, 0.75, 0.15, 0.55, x=-500, y=250)
    nb.link(fac, "Result", mix2, 0)
    col_out = (mix2, 2)
    if m.id == "glaze_speckle":
        vor = nb.n("ShaderNodeTexVoronoi", -900, 0)
        vor.inputs["Scale"].default_value = 260
        vor.feature = "F1"
        nb.link(nb.coord(), "Object", vor, "Vector")
        sp = nb.maprange(vor, "Distance", 0.0, 0.12, 1.0, 0.0, x=-600, y=0)
        nz2 = nb.noise(90, 2, 0.5, x=-900, y=-150)
        gate = nb.maprange(nz2, "Fac", 0.45, 0.6, 0.0, 1.0, x=-600, y=-150)
        mul = nb.n("ShaderNodeMath", -350, 0, operation="MULTIPLY")
        nb.link(sp, "Result", mul, 0)
        nb.link(gate, "Result", mul, 1)
        mix3 = nb.n("ShaderNodeMix", 0, 300)
        mix3.data_type = "RGBA"
        nb.link(mul, "Value", mix3, 0)
        nb.link(mix2, 2, mix3, 6)
        mix3.inputs[7].default_value = (0.05, 0.035, 0.025, 1)
        col_out = (mix3, 2)
        nb.bump(mul, "Value", 0.15, 0.0003)
    nb.link(col_out[0], col_out[1], nb.bsdf, "Base Color")


def _wood(nb: NB, m, colour):
    base = rgba(m.base_color)
    dark = tuple(c * 0.55 for c in base[:3]) + (1,)
    light = tuple(min(1, c * 1.15) for c in base[:3]) + (1,)
    mp = nb.n("ShaderNodeMapping", -1100, 0)
    mp.inputs["Scale"].default_value = (1, 1, 0.08)  # grain along Z by default
    nb.link(nb.coord(), "Object", mp, "Vector")
    wave = nb.n("ShaderNodeTexWave", -900, 0)
    wave.wave_type = "RINGS"
    wave.inputs["Scale"].default_value = 18
    wave.inputs["Distortion"].default_value = 6
    wave.inputs["Detail"].default_value = 3
    wave.inputs["Detail Scale"].default_value = 1.5
    nb.link(mp, "Vector", wave, "Vector")
    r = nb.ramp(wave, "Fac", [(0.0, light), (0.55, base), (1.0, dark)])
    nb.link(r, "Color", nb.bsdf, "Base Color")
    nb.set(Roughness={"walnut": 0.42, "oak": 0.55, "ash": 0.6, "ebonised": 0.5, "cherry": 0.38}.get(m.id, 0.5),
           **{"Coat Weight": 0.25, "Coat Roughness": 0.25})
    nz = nb.noise(1500, 4, 0.6, x=-900, y=-400)
    nb.bump(nz, "Fac", 0.05, 0.0002)


def _polymer(nb: NB, m, colour):
    base = rgba(colour or m.base_color or "#777")
    if m.id == "tortoise":
        nz = nb.noise(55, 6, 0.65, distortion=1.5)
        r = nb.ramp(nz, "Fac", [(0.25, (0.012, 0.006, 0.003, 1)), (0.48, (0.18, 0.06, 0.012, 1)),
                                (0.62, (0.55, 0.24, 0.05, 1)), (0.78, (0.75, 0.42, 0.12, 1))])
        nb.link(r, "Color", nb.bsdf, "Base Color")
        nb.set(Roughness=0.04, **{"Coat Weight": 1.0, "Coat Roughness": 0.02, "Transmission Weight": 0.35,
                                   "Subsurface Weight": 0.3})
        return
    if m.id in ("acetate", "acetate_clear"):
        nb.set(**{"Base Color": base, "Roughness": 0.04, "Coat Weight": 1.0, "Coat Roughness": 0.02,
                  "Transmission Weight": 0.85 if m.id == "acetate_clear" else 0.25, "IOR": 1.49,
                  "Subsurface Weight": 0.25 if m.id == "acetate" else 0.0})
        return
    rough = {"nylon_matte": 0.62, "rubber": 0.78, "lacquer": 0.05, "enamel": 0.12}.get(m.id, 0.4)
    nb.set(Roughness=rough, **({"Coat Weight": 1.0, "Coat Roughness": 0.03} if m.id in ("lacquer", "enamel") else {}))
    _colour_var(nb, base, 0.05, 25)
    nz = nb.noise(2500 if m.id != "rubber" else 1200, 4, 0.6, x=-900, y=-400)
    nb.bump(nz, "Fac", 0.04 if m.id in ("lacquer", "enamel") else 0.12, 0.0002)


def _leather(nb: NB, m, colour):
    base = rgba(colour or "#6b3a20")
    if m.id == "suede":
        nb.set(Roughness=1.0, **{"Sheen Weight": 1.0, "Sheen Roughness": 0.4, "Sheen Tint": tuple(min(1, c * 1.8 + 0.1) for c in base[:3]) + (1,)})
        _colour_var(nb, base, 0.12, 30)
        nz = nb.noise(3000, 2, 0.5)
        nb.bump(nz, "Fac", 0.15, 0.0002)
        return
    rough = {"calf_smooth": 0.38, "leather_pebbled": 0.5, "patent": 0.04}.get(m.id, 0.45)
    nb.set(Roughness=rough, **({"Coat Weight": 1.0, "Coat Roughness": 0.02} if m.id == "patent" else {"Sheen Weight": 0.15}))
    _colour_var(nb, base, 0.1, 35)
    if m.id == "leather_pebbled":
        vor = nb.n("ShaderNodeTexVoronoi", -900, -300)
        vor.inputs["Scale"].default_value = 700
        vor.feature = "SMOOTH_F1"
        nb.link(nb.coord(), "Object", vor, "Vector")
        nb.bump(vor, "Distance", 0.45, 0.0006)
    else:
        nz = nb.noise(1800, 6, 0.65)
        nb.bump(nz, "Fac", 0.06 if m.id != "patent" else 0.01, 0.0002)


def _textile(nb: NB, m, colour):
    base = rgba(colour or "#999")
    nb.set(Roughness=0.9, **{"Sheen Weight": 0.6 if m.id in ("wool_felt", "boucle", "corduroy") else 0.3,
                             "Sheen Roughness": 0.35})
    _colour_var(nb, base, 0.08, 20)
    if m.id == "boucle":
        vor = nb.n("ShaderNodeTexVoronoi", -900, -300)
        vor.inputs["Scale"].default_value = 450
        vor.feature = "DISTANCE_TO_EDGE"
        nb.link(nb.coord(), "Object", vor, "Vector")
        nb.bump(vor, "Distance", 0.8, 0.002)
    elif m.id in ("canvas", "linen", "nylon_tech"):
        br = nb.n("ShaderNodeTexChecker", -900, -300)
        br.inputs["Scale"].default_value = 2200 if m.id != "nylon_tech" else 3200
        nb.link(nb.coord(), "Object", br, "Vector")
        nb.bump(br, "Fac", 0.12, 0.0002)
        if m.id == "nylon_tech":
            nb.set(Roughness=0.45)
    elif m.id == "corduroy":
        wave = nb.n("ShaderNodeTexWave", -900, -300)
        wave.inputs["Scale"].default_value = 260
        wave.bands_direction = "Z"
        nb.link(nb.coord(), "Object", wave, "Vector")
        nb.bump(wave, "Fac", 0.5, 0.001)
    elif m.id == "mesh":
        vor = nb.n("ShaderNodeTexVoronoi", -900, -300)
        vor.inputs["Scale"].default_value = 900
        nb.link(nb.coord(), "Object", vor, "Vector")
        nb.bump(vor, "Distance", 0.6, 0.0005)
    else:
        nz = nb.noise(2000, 8, 0.8)
        nb.bump(nz, "Fac", 0.3, 0.0004)


def _glass(nb: NB, m, colour):
    tint = rgba(colour) if (m.tinted and colour) else rgba(m.base_color)
    if m.id == "glass_opal":
        nb.set(**{"Base Color": tint, "Roughness": 0.35, "Transmission Weight": 0.6, "Subsurface Weight": 0.6})
        return
    nb.set(**{"Base Color": tint, "Roughness": 0.0, "Transmission Weight": 1.0, "IOR": 1.5})


def _stone(nb: NB, m, colour):
    base = rgba(m.base_color)
    if m.id == "pearl":
        nb.set(**{"Base Color": base, "Roughness": 0.18, "Subsurface Weight": 0.3, "Thin Film Thickness": 380.0,
                  "Thin Film IOR": 1.5, "Coat Weight": 0.6})
        return
    if m.id == "marble":
        nz = nb.noise(25, 10, 0.65, distortion=3.0)
        r = nb.ramp(nz, "Fac", [(0.47, base), (0.5, (0.35, 0.33, 0.31, 1)), (0.53, base)])
        nb.link(r, "Color", nb.bsdf, "Base Color")
        nb.set(Roughness=0.12, **{"Subsurface Weight": 0.15})
        return
    if m.id == "onyx":
        nb.set(**{"Base Color": base, "Roughness": 0.04, "Coat Weight": 1.0})
        return
    nb.set(Roughness=0.85 if m.id != "travertine" else 0.65)
    _colour_var(nb, base, 0.1, 30)
    vor = nb.n("ShaderNodeTexVoronoi", -900, -300)
    vor.inputs["Scale"].default_value = 250 if m.id == "travertine" else 600
    nb.link(nb.coord(), "Object", vor, "Vector")
    nb.bump(vor, "Distance", 0.3, 0.0006)


def _paper(nb: NB, m, colour):
    base = rgba(m.base_color)
    nb.set(**{"Base Color": base, "Roughness": 0.95, "Transmission Weight": 0.35, "Subsurface Weight": 0.4})
    nz = nb.noise(400, 10, 0.8, distortion=0.5)
    nb.bump(nz, "Fac", 0.1, 0.0003)


_BUILD = {"metal": _metal, "ceramic": _ceramic, "wood": _wood, "polymer": _polymer, "leather": _leather,
          "textile": _textile, "glass": _glass, "stone": _stone, "paper": _paper}


def get(material_id: str, colour: str | None = None, name: str | None = None) -> bpy.types.Material:
    key = (material_id, colour)
    if key in _cache:
        return _cache[key]
    m = MATERIALS[material_id]
    mat = bpy.data.materials.new(name or f"{material_id}:{colour}")
    nb = NB(mat)
    _BUILD[m.family](nb, m, colour)
    _cache[key] = mat
    return mat


def emission(name: str, colour: tuple, strength: float) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = colour
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return mat
