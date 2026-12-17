"""Geometry helpers for product builders. Units are metres; objects rest on z = 0, front faces -Y.

Use these instead of raw bpy.ops where possible: they are deterministic and fast.
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Matrix, Vector


def link(obj: bpy.types.Object) -> bpy.types.Object:
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mesh_object(name: str, bm: bmesh.types.BMesh) -> bpy.types.Object:
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return link(bpy.data.objects.new(name, me))


def lathe(name: str, profile: list[tuple[float, float]], segments: int = 96, facets: int = 0) -> bpy.types.Object:
    """Spin a (radius, z) profile around Z. Profile runs from axis to axis (or open) in order.

    `facets` > 0 makes a polygonal body (hard faces) instead of round.
    """
    bm = bmesh.new()
    steps = facets if facets else segments
    verts = [bm.verts.new((r, 0.0, z)) for r, z in profile]
    edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]
    bmesh.ops.spin(bm, geom=verts + edges, cent=(0, 0, 0), axis=(0, 0, 1), angle=math.tau, steps=steps,
                   use_merge=True, use_duplicate=False)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_object(name, bm)


def sweep(name: str, points: list[tuple[float, float, float]], radius: float, closed: bool = False,
          resolution: int = 24, profile_scale: tuple[float, float] = (1.0, 1.0), smooth_path: bool = True,
          tilt: float = 0.0) -> bpy.types.Object:
    """Sweep a round (or elliptical) section along a path; returns a mesh."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 24
    cu.bevel_depth = radius
    cu.bevel_resolution = max(2, resolution // 4)
    cu.use_fill_caps = not closed
    sp = cu.splines.new("BEZIER" if smooth_path else "POLY")
    if smooth_path:
        sp.bezier_points.add(len(points) - 1)
        for bp, p in zip(sp.bezier_points, points):
            bp.co = p
            bp.handle_left_type = bp.handle_right_type = "AUTO"
            bp.tilt = tilt
    else:
        sp.points.add(len(points) - 1)
        for bp, p in zip(sp.points, points):
            bp.co = (*p, 1.0)
    sp.use_cyclic_u = closed
    obj = link(bpy.data.objects.new(name + "_curve", cu))
    obj.scale = (1, 1, 1)
    if profile_scale != (1.0, 1.0):
        # elliptical section via a bevel object
        bev = bpy.data.curves.new(name + "_sec", "CURVE")
        s = bev.splines.new("BEZIER")
        s.bezier_points.add(3)
        for i, bp in enumerate(s.bezier_points):
            a = i * math.tau / 4
            bp.co = (math.cos(a) * radius * profile_scale[0], math.sin(a) * radius * profile_scale[1], 0)
            bp.handle_left_type = bp.handle_right_type = "AUTO"
        s.use_cyclic_u = True
        bo = link(bpy.data.objects.new(name + "_secobj", bev))
        cu.bevel_mode = "OBJECT"
        cu.bevel_object = bo
    me = to_mesh(obj, name)
    return me


def to_mesh(obj: bpy.types.Object, name: str | None = None) -> bpy.types.Object:
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    new = link(bpy.data.objects.new(name or obj.name, me))
    new.matrix_world = obj.matrix_world.copy()
    for extra in [obj] + ([obj.data.bevel_object] if getattr(obj.data, "bevel_object", None) else []):
        bpy.data.objects.remove(extra, do_unlink=True)
    return new


def box(name: str, size: tuple[float, float, float], loc: tuple[float, float, float] = (0, 0, 0)) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(loc), verts=bm.verts)
    return mesh_object(name, bm)


def cylinder(name: str, radius: float, depth: float, segments: int = 64, loc=(0, 0, 0), rot=(0, 0, 0)) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius, radius2=radius, depth=depth)
    m = Matrix.Translation(loc) @ Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[1], 4, "Y") @ Matrix.Rotation(rot[0], 4, "X")
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return mesh_object(name, bm)


def torus(name: str, major: float, minor: float, major_seg: int = 96, minor_seg: int = 32,
          minor_scale: tuple[float, float] = (1.0, 1.0)) -> bpy.types.Object:
    """Torus in the XY plane; minor_scale stretches the section (radial, vertical)."""
    bm = bmesh.new()
    rings = []
    for i in range(major_seg):
        a = i * math.tau / major_seg
        ring = []
        for j in range(minor_seg):
            b = j * math.tau / minor_seg
            r = major + math.cos(b) * minor * minor_scale[0]
            ring.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, math.sin(b) * minor * minor_scale[1])))
        rings.append(ring)
    for i in range(major_seg):
        a, b = rings[i], rings[(i + 1) % major_seg]
        for j in range(minor_seg):
            bm.faces.new((a[j], b[j], b[(j + 1) % minor_seg], a[(j + 1) % minor_seg]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_object(name, bm)


def subsurf(obj: bpy.types.Object, levels: int = 2) -> bpy.types.Object:
    m = obj.modifiers.new("subsurf", "SUBSURF")
    m.levels = levels
    m.render_levels = levels
    return obj


def bevel(obj: bpy.types.Object, width: float, segments: int = 4, limit: str = "ANGLE", angle_deg: float = 30) -> bpy.types.Object:
    m = obj.modifiers.new("bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = limit
    if limit == "ANGLE":
        m.angle_limit = math.radians(angle_deg)
    m.harden_normals = False
    return obj


def solidify(obj: bpy.types.Object, thickness: float, offset: float = -1.0) -> bpy.types.Object:
    m = obj.modifiers.new("solidify", "SOLIDIFY")
    m.thickness = thickness
    m.offset = offset
    return obj


def smooth(obj: bpy.types.Object, auto_angle_deg: float | None = None) -> bpy.types.Object:
    for p in obj.data.polygons:
        p.use_smooth = True
    if auto_angle_deg is not None:
        with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj], selected_editable_objects=[obj]):
            try:
                bpy.ops.object.shade_smooth_by_angle(angle=math.radians(auto_angle_deg))
            except Exception:
                pass
    return obj


def apply_modifiers(obj: bpy.types.Object) -> bpy.types.Object:
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = obj.data
    obj.modifiers.clear()
    obj.data = me
    bpy.data.meshes.remove(old)
    return obj


def assign(obj: bpy.types.Object, *mats: bpy.types.Material) -> bpy.types.Object:
    obj.data.materials.clear()
    for m in mats:
        obj.data.materials.append(m)
    return obj


def place(obj: bpy.types.Object, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)) -> bpy.types.Object:
    obj.location = loc
    obj.rotation_euler = rot
    obj.scale = scale
    return obj


def parent(child: bpy.types.Object, root: bpy.types.Object) -> None:
    child.parent = root


def world_bbox(objs: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    dg = bpy.context.evaluated_depsgraph_get()
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type not in ("MESH", "CURVE"):
            continue
        ev = o.evaluated_get(dg)
        for c in ev.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    return lo, hi


def rest_on_ground(objs: list[bpy.types.Object]) -> None:
    """Translate all objects so the lowest point is z = 0 and the footprint is centred."""
    lo, hi = world_bbox(objs)
    dx, dy, dz = -(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z
    for o in objs:
        if o.parent is None:
            o.location = (o.location.x + dx, o.location.y + dy, o.location.z + dz)
