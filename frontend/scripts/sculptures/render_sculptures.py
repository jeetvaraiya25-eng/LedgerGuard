"""Render the landing-page glass and brushed-metal sculptures.

Original procedural assets for the LedgerGuard landing hero. Every mesh, material and
light is generated here. No third-party model, texture or HDRI is loaded.

Requirements: Blender 5.3 as the `bpy` Python module (`pip install bpy`), Pillow.

    python scripts/sculptures/render_sculptures.py --quality preview
    python scripts/sculptures/render_sculptures.py --quality final

Outputs go to public/landing/ as RGBA WebP:
    sculpture-left.webp, sculpture-left-lit.webp,
    sculpture-right.webp, sculpture-right-lit.webp

The "-lit" variants share the camera and geometry of the base render. The browser reveals
them under the pointer, so they must stay pixel-aligned with the base images.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
FRONTEND = HERE.parent.parent
OUT_DIR = FRONTEND / "public" / "landing"

# Page background behind the sculptures (sRGB). Glass refracts this colour, so the
# refraction reads as the page seen through the glass.
MIST_SRGB = (0.945, 0.952, 0.952)


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


# --------------------------------------------------------------------------- scene


def reset_scene() -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    cycles = scene.cycles
    cycles.device = "CPU"
    cycles.use_denoising = True
    cycles.denoiser = "OPENIMAGEDENOISE"
    cycles.max_bounces = 128
    cycles.transmission_bounces = 120
    cycles.glossy_bounces = 12
    cycles.diffuse_bounces = 4
    cycles.transparent_max_bounces = 16
    cycles.caustics_reflective = True
    cycles.caustics_refractive = True
    cycles.blur_glossy = 0.6
    cycles.sample_clamp_indirect = 8.0
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "16"
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = 0.0
    return scene


def build_world(scene: bpy.types.Scene, lit: bool) -> None:
    """A soft studio sphere. Bright overhead, a little darker toward the floor."""
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputWorld")
    bg = nodes.new("ShaderNodeBackground")
    coord = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    links.new(coord.outputs["Generated"], sep.inputs[0])
    links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    mist = tuple(srgb_to_linear(c) for c in MIST_SRGB)
    floor = tuple(v * 0.82 for v in mist)
    ramp.color_ramp.elements[0].position = 0.38
    ramp.color_ramp.elements[0].color = (*floor, 1)
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = (*mist, 1)
    links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    links.new(bg.outputs[0], out.inputs[0])


def area_light(name: str, loc, rot_deg, size_x: float, size_y: float, energy: float, color=(1, 1, 1)) -> None:
    data = bpy.data.lights.new(name, type="AREA")
    data.shape = "RECTANGLE"
    data.size = size_x
    data.size_y = size_y
    data.energy = energy
    data.color = color
    obj = bpy.data.objects.new(name, data)
    obj.location = loc
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    obj.visible_camera = False
    bpy.context.scene.collection.objects.link(obj)


def aim(obj: bpy.types.Object, target) -> None:
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def black_flag(name: str, loc, size, rot_deg) -> None:
    """A matte black card outside the frame. Glass edges reflect it as crisp dark lines."""
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = (size[0], size[1], 1)
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    mat = bpy.data.materials.new(name + "Mat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.004, 0.004, 0.004, 1)
    bsdf.inputs["Roughness"].default_value = 0.9
    obj.data.materials.append(mat)
    obj.visible_camera = False
    obj.visible_shadow = False


def studio_lights(lit: bool, side: str) -> None:
    """Softbox key, two strip lights for long highlights, a rim and a low fill."""
    mirror = -1 if side == "right" else 1
    lights = [
        # name, location, size x, size y, energy
        ("Key", (-4.0 * mirror, -5.0, 6.0), 5.0, 5.0, 2600),
        ("StripL", (-6.0 * mirror, -1.5, 2.5), 0.35, 7.0, 900),
        ("StripR", (5.5 * mirror, -2.5, 2.8), 0.30, 7.0, 650),
        ("Rim", (1.5 * mirror, 6.0, 5.0), 4.0, 2.0, 1500),
        ("Fill", (0.0, -7.0, -1.0), 6.0, 2.0, 220),
    ]
    if lit and side == "column":
        # Authorized: a tall soft light behind the column glows through every block, and a
        # cool strip lifts the laminated edges. No hard sweep across the faces.
        lights += [
            ("ColumnBacklight", (0.0, 5.5, 2.6), 4.0, 6.0, 4200),
            ("RevealEdge", (3.5 * mirror, -3.0, 4.5), 0.4, 6.0, 1400),
        ]
    elif lit:
        # The pointer reveal: a warm-neutral sweep and a cool counter-strip that move the
        # highlights and light up the glass edges.
        lights += [
            ("RevealSweep", (-2.0 * mirror, -4.0, 1.2), 0.6, 9.0, 2400),
            ("RevealEdge", (3.5 * mirror, -3.0, 4.5), 0.4, 6.0, 1800),
        ]
    black_flag("FlagBack", (-1.0 * mirror, 6.5, 0.5), (3.0, 8.0), (90, 0, 10))
    for name, loc, sx, sy, energy in lights:
        area_light(name, loc, (0, 0, 0), sx, sy, energy)
        obj = bpy.data.objects[name]
        aim(obj, (0, 0, 2.6) if name == "ColumnBacklight" else (0, 0, 1.2))
        if name.startswith("Strip") or name == "RevealSweep":
            obj.rotation_euler.rotate_axis("Z", math.radians(90))
        if name == "RevealSweep":
            obj.data.color = (1.0, 0.995, 0.985)
        if name == "RevealEdge":
            obj.data.color = (0.97, 0.985, 1.0)


# ----------------------------------------------------------------------- materials


def principled(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    return mat, bsdf, mat.node_tree.nodes, mat.node_tree.links


def glass_material(name: str, roughness: float, tint, absorption: float, lit: bool, absorb_color=(0.9, 0.95, 0.94)):
    mat, bsdf, nodes, links = principled(name)
    bsdf.inputs["Base Color"].default_value = (*tint, 1)
    bsdf.inputs["Transmission Weight"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["IOR"].default_value = 1.52
    # Low-iron architectural glass: thick paths pick up a faint green-grey.
    vol = nodes.new("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = (*absorb_color, 1)
    vol.inputs["Density"].default_value = absorption
    out = nodes["Material Output"]
    links.new(vol.outputs[0], out.inputs["Volume"])
    return mat


def brushed_metal(name: str, color, base_rough: float, direction: str, lit: bool, scale: float = 420.0):
    """Anisotropic metal with fine brushing lines running along `direction`."""
    mat, bsdf, nodes, links = principled(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Anisotropic"].default_value = 0.85
    coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.6
    noise.inputs["Scale"].default_value = 1.0
    stretch = {"x": (2.0, scale, scale), "y": (scale, 2.0, scale), "z": (scale, scale, 2.0)}[direction]
    tangent_vec = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[direction]
    links.new(coord.outputs["Object"], mapping.inputs["Vector"])
    mapping.inputs["Scale"].default_value = stretch
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    rough_ramp = nodes.new("ShaderNodeMapRange")
    rough_ramp.inputs["From Min"].default_value = 0.3
    rough_ramp.inputs["From Max"].default_value = 0.7
    rough_ramp.inputs["To Min"].default_value = base_rough * 0.65
    rough_ramp.inputs["To Max"].default_value = base_rough * 1.35
    links.new(noise.outputs["Fac"], rough_ramp.inputs["Value"])
    links.new(rough_ramp.outputs["Result"], bsdf.inputs["Roughness"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.0015
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    tangent = nodes.new("ShaderNodeCombineXYZ")
    tangent.inputs[0].default_value, tangent.inputs[1].default_value, tangent.inputs[2].default_value = tangent_vec
    links.new(tangent.outputs[0], bsdf.inputs["Tangent"])
    if lit:
        bsdf.inputs["Thin Film Thickness"].default_value = 0.0
    return mat


class Materials:
    def __init__(self, lit: bool):
        self.lit = lit
        self._graded: dict[int, bpy.types.Material] = {}
        self.clear = glass_material("ClearGlass", 0.0, (0.985, 0.995, 0.993), 0.12, lit)
        self.etched = glass_material("EtchedGlass", 0.18, (0.985, 0.99, 0.99), 0.10, lit)
        self.smoke = glass_material("SmokeGlass", 0.01, (0.86, 0.88, 0.885), 0.35, lit)
        self.steel_x = brushed_metal("SteelX", (0.80, 0.81, 0.82), 0.26, "x", lit)
        self.steel_z = brushed_metal("SteelZ", (0.62, 0.63, 0.65), 0.32, "z", lit)
        self.graphite_z = brushed_metal("GraphiteZ", (0.10, 0.10, 0.11), 0.30, "z", lit)
        self.graphite_x = brushed_metal("GraphiteX", (0.10, 0.10, 0.11), 0.30, "x", lit)
        self.chrome = brushed_metal("Chrome", (0.92, 0.92, 0.93), 0.06, "x", lit, scale=900.0)
        # The ribbon runs mostly along X, so its brushing follows X.
        self.graphite = self.graphite_z
        self.ribbon = brushed_metal("Ribbon", (0.82, 0.82, 0.84), 0.22, "x", lit, scale=600.0)
        self.rail = brushed_metal("RailSteel", (0.70, 0.71, 0.73), 0.2, "x", lit, scale=700.0)


    def graded(self, h: float):
        """Glass whose smoke density falls from the base (h=0) to the crown (h=1)."""
        step = min(11, max(0, int(h * 12)))
        if step not in self._graded:
            k = step / 11
            smoke = (1 - k) ** 1.6
            tint = tuple(c * (1 - 0.8 * smoke) for c in (0.985, 0.99, 0.99))
            # Neutral grey smoke; a trace of green remains only in the clear crown.
            absorb = tuple(a * (1 - smoke) + 0.55 * smoke for a in (0.9, 0.95, 0.94))
            self._graded[step] = glass_material(f"Graded{step}", 0.0, tint, 0.12 + 4.5 * smoke, self.lit, absorb)
        return self._graded[step]


# ------------------------------------------------------------------------ geometry


def slab(name: str, size, loc, rot_deg=(0, 0, 0), mat=None, bevel: float = 0.025) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = size
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = bevel
    mod.segments = 4
    mod.limit_method = "ANGLE"
    mod.harden_normals = True
    bpy.ops.object.shade_smooth()
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def ribbon(name: str, points, width: float, thickness: float, mat) -> bpy.types.Object:
    """A thick band swept along a smooth path, with a rounded rectangular section."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 48
    curve.twist_mode = "Z_UP"
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for bp, (co, tilt) in zip(spline.bezier_points, points):
        bp.co = co
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        bp.tilt = math.radians(tilt)
    # Section profile.
    prof = bpy.data.curves.new(name + "Profile", "CURVE")
    prof.dimensions = "2D"
    ps = prof.splines.new("POLY")
    w, t = width / 2, thickness / 2
    pts = [(-w, -t), (w, -t), (w, t), (-w, t)]
    ps.points.add(len(pts) - 1)
    for p, (x, y) in zip(ps.points, pts):
        p.co = (x, y, 0, 1)
    ps.use_cyclic_u = True
    prof_obj = bpy.data.objects.new(name + "Profile", prof)
    bpy.context.scene.collection.objects.link(prof_obj)
    curve.bevel_mode = "OBJECT"
    curve.bevel_object = prof_obj
    curve.use_fill_caps = True
    obj = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.object
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = min(thickness, width) * 0.18
    mod.segments = 3
    mod.limit_method = "ANGLE"
    mod.harden_normals = True
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)
    prof_obj.hide_render = True
    return obj


def _smooth_keys(keys, z: float) -> float:
    """Smoothstep interpolation through (z, value) keyframes."""
    if z <= keys[0][0]:
        return keys[0][1]
    for (z0, v0), (z1, v1) in zip(keys, keys[1:]):
        if z <= z1:
            t = (z - z0) / (z1 - z0)
            t = t * t * (3 - 2 * t)
            return v0 + (v1 - v0) * t
    return keys[-1][1]


def contour_layer(name: str, outline, z: float, thickness: float, mat, bevel: float) -> bpy.types.Object:
    """One horizontal slice: a closed outline extruded upward and bevelled."""
    import bmesh

    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bottom = [bm.verts.new((x, y, z)) for x, y in outline]
    face = bm.faces.new(bottom)
    bmesh.ops.recalc_face_normals(bm, faces=[face])
    if face.normal.z > 0:
        face.normal_flip()
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    top_verts = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=top_verts, vec=(0, 0, thickness))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = bevel
    mod.segments = 3
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(40)
    mod.harden_normals = True
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj.data.materials.append(mat)
    return obj


def blob_outline(x0: float, x1: float, y0: float, y1: float, z: float, seed: float, n: int = 120):
    """A softened rectangle (superellipse) with slow, z-coherent undulation of its edge."""
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ax, ay = (x1 - x0) / 2, (y1 - y0) / 2
    pts = []
    for i in range(n):
        th = 2 * math.pi * i / n
        c, s = math.cos(th), math.sin(th)
        e = 2 / 5.0  # superellipse exponent 5: square shoulders, soft corners
        px = math.copysign(abs(c) ** e, c)
        py = math.copysign(abs(s) ** e, s)
        wob = 1 + 0.035 * math.sin(3 * th + seed + z * 1.7) + 0.02 * math.sin(7 * th - seed * 1.3 + z * 2.9)
        pts.append((cx + ax * px * wob, cy + ay * py * wob))
    return pts


def contour_stack(prefix: str, m: "Materials", z_start: float, z_end: float, thickness: float,
                  near_edge, far_edge: float, depth_front, depth_back: float, seed: float, mirror: bool) -> None:
    """Stacked glass contours. `near_edge(z)` is the silhouette edge facing the dashboard;
    `far_edge` runs out of frame. Every few layers a brushed-steel sheet is laminated in."""
    gap = 0.018
    z = z_start
    i = 0
    import random

    rnd = random.Random(int(seed * 1000))
    while z < z_end:
        # Small per-layer offsets stagger the edges like cantilevered sheets.
        edge = near_edge(z) + rnd.uniform(-0.07, 0.07) * (-1 if mirror else 1)
        front = depth_front(z)
        if mirror:
            x0, x1 = edge, far_edge
        else:
            x0, x1 = far_edge, edge
        metal = i % 6 == 5
        if metal:
            # Laminated steel sheet, set back slightly on the visible faces.
            inset = 0.05
            mx0, mx1 = (x0 + inset, x1) if mirror else (x0, x1 - inset)
            outline = blob_outline(mx0, mx1, front + inset, depth_back, z, seed)
            mat = m.chrome if i % 12 == 5 else m.steel_x
            t = 0.022
            contour_layer(f"{prefix}Metal{i}", outline, z, t, mat, 0.006)
        else:
            outline = blob_outline(x0, x1, front, depth_back, z, seed)
            # Smoked at the base, clear at the crown: the base sinks into the hero's dark
            # lower edge and the crown catches the light against the mist.
            h = (z - z_start) / (z_end - z_start)
            mat = m.etched if (i % 6 == 2 and h > 0.45) else m.graded(h)
            t = thickness
            contour_layer(f"{prefix}Glass{i}", outline, z, t, mat, 0.016)
        z += t + gap
        i += 1


def build_left(m: Materials) -> None:
    """A cliff of stacked glass contours, highest at the left and stepping down toward the
    dashboard, with a brushed monolith rising behind it. It runs off the left and bottom."""
    edge_keys = [(-3.6, 1.75), (-1.5, 1.5), (-0.3, 1.1), (0.3, 1.38), (0.8, 0.75), (1.3, -0.05), (1.8, -0.95), (2.2, -1.95), (2.5, -2.9)]
    front_keys = [(-3.6, -1.05), (0.0, -0.85), (1.2, -0.65), (2.6, -0.35)]
    contour_stack("L", m, -3.6, 2.5, 0.15,
                  near_edge=lambda z: _smooth_keys(edge_keys, z), far_edge=-4.5,
                  depth_front=lambda z: _smooth_keys(front_keys, z), depth_back=1.0, seed=0.7, mirror=False)
    # Brushed metal cores, seen through and between the glass. Their tops stay inside the stack.
    slab("Monolith", (0.5, 0.40, 4.6), (-1.9, 0.45, -1.2), (0, -2.5, 6), m.steel_z, 0.02)
    # A brushed stainless ledge cantilevered out toward the dashboard.
    slab("Ledge", (2.6, 1.3, 0.07), (0.55, -0.05, 0.22), (0, -3.0, 8), m.steel_x, 0.015)


def build_right(m: Materials) -> None:
    """The larger mass: stacked glass contours rising at the right with an overhang toward
    the dashboard, crossed by a brushed ribbon. It runs off the right and bottom."""
    edge_keys = [(-3.6, -1.75), (-1.4, -1.4), (-0.6, -1.05), (-0.1, -1.65), (0.3, -1.35), (0.8, -0.6), (1.3, 0.2), (1.8, 1.1), (2.2, 2.2), (2.5, 3.2)]
    front_keys = [(-3.6, -1.1), (0.0, -0.9), (1.4, -0.6), (2.3, -0.3)]
    contour_stack("R", m, -3.6, 2.45, 0.15,
                  near_edge=lambda z: _smooth_keys(edge_keys, z), far_edge=4.6,
                  depth_front=lambda z: _smooth_keys(front_keys, z), depth_back=1.05, seed=2.1, mirror=True)
    ribbon(
        "Ribbon",
        [
            ((3.8, -1.25, -2.0), 0),
            ((2.6, -1.35, -0.9), 0),
            ((1.0, -1.25, -0.05), 0),
            ((-0.6, -1.12, 0.15), 0),
            ((-1.9, -1.0, -0.15), 0),
        ],
        width=0.55,
        thickness=0.05,
        mat=m.ribbon,
    )
    slab("MonolithR", (0.5, 0.42, 4.4), (2.2, 0.5, -1.2), (0, 2.0, -5), m.steel_z, 0.02)


def lens_outline(rx: float, ry: float, z: float, seed: float, n: int = 160, e: float = 2.6):
    """A rounded lozenge in plan view (superellipse) with a faint, z-coherent wobble."""
    pts = []
    for i in range(n):
        th = 2 * math.pi * i / n
        c, s = math.cos(th), math.sin(th)
        k = 2 / e
        px = math.copysign(abs(c) ** k, c)
        py = math.copysign(abs(s) ** k, s)
        wob = 1 + 0.012 * math.sin(3 * th + seed + z * 2.3) + 0.008 * math.sin(5 * th - seed + z * 3.1)
        pts.append((rx * px * wob, ry * py * wob))
    return pts


def build_engine(m: Materials) -> None:
    """The reconciliation engine: a lens of laminated glass discs on a chrome spindle,
    girdled by a brushed-steel ring and seated on a graphite plinth."""
    import random

    rnd = random.Random(11)
    z, z0, z1 = -0.95, -0.95, 0.95
    i = 0
    while z < z1:
        # Lens profile: full width at the waist, rounding off toward the crown and base.
        u = (z + 0.03) / 1.0
        r = max(0.18, (1 - min(1.0, abs(u)) ** 2.2) ** 0.5)
        h = (z - z0) / (z1 - z0)
        metal = i % 7 == 6
        t = 0.02 if metal else 0.07
        jitter = rnd.uniform(-0.025, 0.025)
        rx, ry = 2.25 * r + jitter, 1.3 * r + jitter * 0.6
        if metal:
            contour_layer(f"EngMetal{i}", lens_outline(rx - 0.04, ry - 0.04, z, 1.3), z, t, m.chrome if i % 14 == 6 else m.steel_x, 0.005)
        else:
            mat = m.etched if (i % 7 == 3 and h > 0.55) else m.graded(0.25 + 0.75 * h)
            contour_layer(f"EngGlass{i}", lens_outline(rx, ry, z, 1.3), z, t, mat, 0.014)
        z += t + 0.012
        i += 1
    # Chrome spindle through the core.
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=0.09, depth=2.15, location=(0, 0, 0.02))
    spindle = bpy.context.object
    spindle.name = "Spindle"
    bpy.ops.object.shade_smooth()
    spindle.data.materials.append(m.chrome)
    # Brushed girdle ring at the waist.
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.032, major_segments=192, minor_segments=24, location=(0, 0, -0.03))
    ring = bpy.context.object
    ring.name = "Girdle"
    ring.scale = (2.36, 1.38, 0.6)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.shade_smooth()
    ring.data.materials.append(m.steel_x)
    # Graphite plinth.
    contour_layer("Plinth", lens_outline(1.25, 0.72, -1.22, 0.0, e=2.6), -1.22, 0.16, m.graphite_x, 0.03)


# Workflow rail layout, in scene units along X. The page reads these positions back from
# sculpture-rail.json, so the overlay labels sit on the collars, arch and gate.
RAIL_START, RAIL_END = -11.5, 7.35
RAIL_STATIONS = (-8.1, -5.9, -3.7, -1.5, 0.7)
ARCH_FROM, ARCH_TO, ARCH_TOP = 1.45, 5.75, 2.85
GATE_X = 6.55


def arch_point(t: float) -> tuple[float, float]:
    """The glass arch: leaves the rail after the last collar and lands before the gate."""
    x = ARCH_FROM + (ARCH_TO - ARCH_FROM) * t
    # A raised-cosine bell: rounded crown, feet that settle tangentially onto the rail.
    z = ARCH_TOP * math.sin(math.pi * t) ** 2
    return x, z


def arch_band(name: str, y: float, width: float, thickness: float, mat, lift: float = 0.0, n: int = 220) -> bpy.types.Object:
    """A band of constant section swept along the arch, lying in the XZ plane."""
    import bmesh

    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rings = []
    pts = [arch_point(i / (n - 1)) for i in range(n)]
    for i, (x, z) in enumerate(pts):
        x0, z0 = pts[max(0, i - 1)]
        x1, z1 = pts[min(n - 1, i + 1)]
        tx, tz = x1 - x0, z1 - z0
        ln = math.hypot(tx, tz) or 1.0
        nx, nz = -tz / ln, tx / ln
        cx, cz = x + nx * lift, z + nz * lift
        h, w = thickness / 2, width / 2
        ring = [bm.verts.new((cx + nx * a, y + b, cz + nz * a)) for a, b in ((-h, -w), (h, -w), (h, w), (-h, w))]
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(4):
            bm.faces.new((r0[k], r0[(k + 1) % 4], r1[(k + 1) % 4], r1[k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = min(width, thickness) * 0.22
    mod.segments = 3
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(50)
    mod.harden_normals = True
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj.data.materials.append(mat)
    return obj


def collar(prefix: str, m: Materials, x: float, rx: float, ry: float, z0: float, z1: float, seed: float) -> None:
    """A short column of laminated glass the rail threads through, capped in steel."""
    z = z0
    i = 0
    while z < z1:
        h = (z - z0) / (z1 - z0)
        metal = i % 5 == 4
        t = 0.025 if metal else 0.085
        k = 1 - 0.06 * (1 - math.sin(math.pi * h))
        outline = [(x + px, py) for px, py in lens_outline(rx * k, ry * k, z, seed, n=96, e=3.2)]
        if metal:
            contour_layer(f"{prefix}M{i}", outline, z, t, m.chrome if i % 10 == 4 else m.steel_x, 0.006)
        else:
            contour_layer(f"{prefix}G{i}", outline, z, t, m.etched if (i % 5 == 2 and h > 0.5) else m.graded(0.3 + 0.7 * h), 0.012)
        z += t + 0.012
        i += 1
    contour_layer(f"{prefix}Cap", [(x + px, py) for px, py in lens_outline(rx * 0.92, ry * 0.92, z, seed, n=96, e=3.2)], z, 0.05, m.graphite_x, 0.012)


def build_rail(m: Materials) -> None:
    """The workflow: a brushed-steel rail threaded through five glass collars (the
    algorithms), a laminated glass arch that leaves it and returns (the AI agents), and
    a taller glass-and-steel gate both routes must pass (the integrity checks)."""
    import random

    rnd = random.Random(5)
    # The rail is a round brushed-steel bar, so it carries a gradient from the bright studio
    # ceiling to the dark flags below; a flat bar would read as a white strip.
    length = RAIL_END - RAIL_START
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=0.135, depth=length, location=((RAIL_START + RAIL_END) / 2, 0, 0), rotation=(0, math.radians(90), 0))
    bar = bpy.context.object
    bar.name = "Rail"
    bev = bar.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.03
    bev.segments = 4
    bev.limit_method = "ANGLE"
    bpy.ops.object.shade_smooth()
    bar.data.materials.append(m.rail)
    # A graphite under-rail adds a machined second line.
    ribbon("RailUnder", [((RAIL_START, 0.06, -0.26), 0), ((0.0, 0.06, -0.26), 0), ((RAIL_END - 0.25, 0.06, -0.26), 0)], width=0.14, thickness=0.08, mat=m.graphite_x)
    # Dark cards below the camera line put a crisp dark band on the lower half of the bar.
    black_flag("RailFlagLow", (0.0, -14.0, -3.2), (40.0, 2.2), (70, 0, 0))
    black_flag("RailFlagHigh", (0.0, 6.0, 5.5), (40.0, 1.2), (-60, 0, 0))
    for k, x in enumerate(RAIL_STATIONS):
        collar(f"Collar{k}", m, x + rnd.uniform(-0.03, 0.03), 0.3, 0.44, -0.62, 0.6, 1.1 + k)
    # The arch: two clear glass bands with a chrome fin laminated between them.
    arch_band("ArchFront", -0.14, 0.22, 0.17, m.clear)
    arch_band("ArchBack", 0.14, 0.22, 0.15, m.etched)
    arch_band("ArchFin", 0.0, 0.05, 0.05, m.chrome, lift=0.03)
    # Two glass lenses ride the arch where the investigator and the verifier sit.
    for name, t in (("Investigator", 0.3), ("Verifier", 0.7)):
        x, z = arch_point(t)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=0.42, location=(x, 0, z))
        lens = bpy.context.object
        lens.name = name
        lens.scale = (1.0, 0.55, 1.0)
        bpy.ops.object.shade_smooth()
        lens.data.materials.append(m.smoke)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.44, minor_radius=0.026, major_segments=128, minor_segments=16, location=(x, 0, z), rotation=(math.radians(90), 0, 0))
        ring = bpy.context.object
        ring.name = name + "Ring"
        bpy.ops.object.shade_smooth()
        ring.data.materials.append(m.steel_x)
    # The gate: the tallest column, with a graphite plinth.
    collar("Gate", m, GATE_X, 0.42, 0.62, -1.05, 1.25, 9.0)
    contour_layer("GatePlinth", [(GATE_X + px, py) for px, py in lens_outline(0.62, 0.8, -1.2, 0.0, n=96, e=3.0)], -1.2, 0.12, m.graphite_x, 0.025)
    # End cap where the rail stops.
    slab("RailEnd", (0.06, 0.36, 0.3), (RAIL_END + 0.02, 0.0, 0.0), (0, 0, 0), m.chrome, 0.012)


def rail_anchors() -> dict:
    """Scene points the page needs in image space (0-1 across and down the frame)."""
    pts = {
        "railStart": (RAIL_START, -0.15, 0.0),
        "railEnd": (RAIL_END, -0.15, 0.0),
        "gate": (GATE_X, -0.15, 0.0),
        "gateTop": (GATE_X, -0.15, 1.3),
        "gateBase": (GATE_X, -0.15, -1.2),
    }
    for k, x in enumerate(RAIL_STATIONS):
        pts[f"station{k}"] = (x, -0.15, 0.0)
        pts[f"stationTop{k}"] = (x, -0.15, 0.72)
        pts[f"stationBase{k}"] = (x, -0.15, -0.68)
    arch = []
    for i in range(41):
        x, z = arch_point(i / 40)
        arch.append((x, -0.15, z))
    out = {name: project(p) for name, p in pts.items()}
    out["arch"] = [project(p) for p in arch]
    out["investigator"] = project((*arch_point(0.3)[:1], -0.15, arch_point(0.3)[1]))
    out["verifier"] = project((*arch_point(0.7)[:1], -0.15, arch_point(0.7)[1]))
    return out


def project(p) -> list[float]:
    from bpy_extras.object_utils import world_to_camera_view

    scene = bpy.context.scene
    bpy.context.view_layer.update()
    v = world_to_camera_view(scene, scene.camera, Vector(p))
    return [round(v.x, 5), round(1 - v.y, 5)]


def build_landscape(m: Materials) -> None:
    """The closing horizon, in the hero sculptures' own language: two long ridges of stacked
    glass contours, smoked at the base and clear at the crown with laminated steel sheets, that
    rise out of the bottom edge at both sides and fall away to an open valley in the middle,
    where the footer sits. A brushed monolith stands in each ridge."""
    left_keys = [(-2.6, -1.6), (-1.9, -2.6), (-1.1, -4.0), (-0.3, -5.6), (0.5, -7.0), (1.2, -8.4), (1.9, -9.8)]
    right_keys = [(-2.6, 1.7), (-1.9, 2.8), (-1.1, 4.3), (-0.3, 5.8), (0.4, 7.1), (1.0, 8.2), (1.6, 9.6)]
    front = [(-2.6, -1.2), (0.0, -1.0), (1.9, -0.7)]
    contour_stack("HL", m, -2.6, 1.9, 0.15, near_edge=lambda z: _smooth_keys(left_keys, z), far_edge=-15.0,
                  depth_front=lambda z: _smooth_keys(front, z), depth_back=1.3, seed=1.4, mirror=False)
    contour_stack("HR", m, -2.6, 1.6, 0.15, near_edge=lambda z: _smooth_keys(right_keys, z), far_edge=15.0,
                  depth_front=lambda z: _smooth_keys(front, z), depth_back=1.3, seed=3.3, mirror=True)
    # Their tops stay inside the stacks, as in the hero.
    slab("MonoL", (0.5, 0.42, 4.2), (-9.6, 0.55, -1.2), (0, -2.0, 4), m.steel_z, 0.02)
    slab("MonoR", (0.5, 0.42, 3.8), (9.0, 0.6, -1.6), (0, 2.5, -5), m.steel_z, 0.02)


# Verification column: six thick glass blocks stacked into one column, divided by satin-etched
# glass interlayers with brushed-steel edge bands. Check 01 is the top block. The record rides
# two polished rails down the front face; the page draws it, lights the blocks and marks a
# failed block, using the anchors written below.
COL_W, COL_D, COL_LAYER, COL_SPACER, COL_GAP = 1.95, 1.4, 0.68, 0.07, 0.004
COL_RAIL_Y = -COL_D / 2 - 0.16


def rounded_outline(w: float, h: float, r: float, n: int = 10) -> list[tuple[float, float]]:
    """A rounded rectangle centred on x, from y=0 up to y=h."""
    pts: list[tuple[float, float]] = []
    hw = w / 2
    for cx, cy, a0 in ((hw - r, r, -90), (hw - r, h - r, 0), (-hw + r, h - r, 90), (-hw + r, r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def slab_rr(name: str, w: float, d: float, z0: float, t: float, mat, r: float = 0.12, bevel: float = 0.02):
    """A horizontal block with rounded corners, w by d, from z0 up t."""
    return contour_layer(name, [(x, y - d / 2) for x, y in rounded_outline(w, d, r)], z0, t, mat, bevel)


def column_layout() -> dict:
    """Heights of every part. Blocks are listed top first, so blocks[0] is check 01."""
    z = 0.05 + 0.124
    blocks = []
    for _ in range(6):
        spacer = z
        z += COL_SPACER + COL_GAP
        blocks.append((spacer, z, z + COL_LAYER))
        z += COL_LAYER + COL_GAP
    return {"blocks": blocks[::-1], "cap": z, "top": z + 0.14}


def build_column(m: Materials) -> None:
    # Low-iron float glass, light enough that six thick blocks still read as clear; every
    # other block carries a faint grey smoke. Parts never share a face: coincident glass
    # surfaces render as dark bands.
    clear = glass_material("ColumnClear", 0.0, (0.975, 0.99, 0.985), 0.28, m.lit, (0.6, 0.7, 0.68))
    smoke = glass_material("ColumnSmoke", 0.0, (0.9, 0.915, 0.92), 0.6, m.lit, (0.42, 0.45, 0.46))
    lay = column_layout()
    slab("Plinth", (3.0, 2.4, 0.36), (0, 0, -0.18), (0, 0, 0), m.graphite_x, 0.05)
    slab("PlinthDeck", (2.7, 2.1, 0.05), (0, 0, 0.025), (0, 0, 0), m.steel_x, 0.015)
    slab_rr("Foot", COL_W + 0.08, COL_D + 0.08, 0.05, 0.12, m.etched, 0.14, 0.02)
    for k, (spacer, z0, _z1) in enumerate(lay["blocks"]):
        slab_rr(f"Spacer{k}", COL_W - 0.02, COL_D - 0.02, spacer, COL_SPACER, m.etched, 0.12, 0.012)
        slab(f"Band{k}", (COL_W * 0.7, 0.025, COL_SPACER * 0.9), (0, -COL_D / 2 + 0.008, spacer + COL_SPACER / 2), (0, 0, 0), m.steel_x, 0.006)
        slab_rr(f"Block{k}", COL_W, COL_D, z0, COL_LAYER, clear if k % 2 == 0 else smoke, 0.12, 0.025)
    slab_rr("Cap", COL_W + 0.04, COL_D + 0.04, lay["cap"], 0.14, m.steel_x, 0.13, 0.025)
    top = lay["top"]
    # Two polished rails down the front face, joined by a steel gantry above the cap, where
    # records enter, and by a sill on the deck, where they leave.
    for sx in (-0.78, 0.78):
        slab(f"Rail{sx}", (0.05, 0.05, top + 0.36), (sx, COL_RAIL_Y, (top + 0.36) / 2), (0, 0, 0), m.chrome, 0.012)
        slab(f"RailArm{sx}", (0.08, 0.2, 0.06), (sx, -COL_D / 2 - 0.07, top + 0.3), (0, 0, 0), m.steel_x, 0.01)
    slab("Gantry", (1.72, 0.12, 0.1), (0, COL_RAIL_Y, top + 0.4), (0, 0, 0), m.steel_x, 0.02)
    slab("Sill", (1.72, 0.2, 0.06), (0, COL_RAIL_Y + 0.02, 0.08), (0, 0, 0), m.steel_x, 0.015)


def column_anchors() -> dict:
    """Where each block's front and side faces, and the record's stops, fall in the image."""
    lay = column_layout()
    fx = COL_W / 2 - 0.05
    y0, y1 = -COL_D / 2, COL_D / 2
    blocks = []
    for _spacer, z0, z1 in lay["blocks"]:
        mid = (z0 + z1) / 2
        blocks.append({
            "front": [project((-fx, y0, z1)), project((fx, y0, z1)), project((fx, y0, z0)), project((-fx, y0, z0))],
            "side": [project((COL_W / 2, y0 + 0.05, z1)), project((COL_W / 2, y1 - 0.08, z1)), project((COL_W / 2, y1 - 0.08, z0)), project((COL_W / 2, y0 + 0.05, z0))],
            "stop": project((0, COL_RAIL_Y, mid)),
        })
    mid0 = sum(lay["blocks"][0][1:]) / 2
    return {
        "blocks": blocks,
        "entry": project((0, COL_RAIL_Y, lay["top"] + 0.4)),
        "exit": project((0, COL_RAIL_Y, 0.2)),
        # Two points a record's width apart on the rail plane, for its on-screen size and tilt.
        "recordLeft": project((-0.62, COL_RAIL_Y, mid0)),
        "recordRight": project((0.62, COL_RAIL_Y, mid0)),
    }


# Failover terraces: three thick glass treads cantilevered from a stepped brushed-steel spine
# (primary model, fallback model, secondary provider), stepping down to a solid steel floor
# (deterministic only). Spine and floor stand on one plinth: every route ends at the same
# integrity gate. A breaker fin sits at each tread's lip; the "closed" render raises all three
# and the page reveals one at a time through a clip. The page draws the request puck.
TER_TOPS = (3.45, 2.6, 1.75)
TER_X0, TER_STEP, TER_W, TER_D = -3.6, 2.3, 2.05, 1.5
TER_FLOOR = (3.45, 0.2, 2.9, 2.2, 0.62)  # x, y, w, d, height above the deck
TER_DECK = 0.34


def ter_x(i: int) -> float:
    return TER_X0 + i * TER_STEP


def build_terraces(m: Materials, closed: bool = False) -> None:
    slab("Plinth", (10.6, 3.0, 0.3), (0.3, 0, 0.15), (0, 0, 0), m.graphite_x, 0.05)
    slab("PlinthDeck", (10.3, 2.7, 0.04), (0.3, 0, 0.32), (0, 0, 0), m.steel_x, 0.012)
    for i, zt in enumerate(TER_TOPS):
        x = ter_x(i)
        h = zt + 0.25 - TER_DECK
        slab(f"Spine{i}", (TER_STEP, 0.22, h), (x, 0.95, TER_DECK + h / 2), (0, 0, 0), m.steel_z, 0.02)
        slab(f"SpineCap{i}", (TER_STEP, 0.26, 0.04), (x, 0.95, zt + 0.25), (0, 0, 0), m.chrome, 0.01)
        slab(f"Carrier{i}", (TER_W, TER_D, 0.05), (x, 0.05, zt - 0.03), (0, 0, 0), m.steel_x, 0.012)
        slab(f"Tread{i}", (TER_W, TER_D, 0.3), (x, 0.05, zt + 0.15), (0, 0, 0), m.clear, 0.035)
        slab(f"Lam{i}", (TER_W - 0.05, TER_D - 0.05, 0.012), (x, 0.05, zt + 0.15), (0, 0, 0), m.etched, 0.004)
        fh = 0.5 if closed else 0.12
        slab(f"Fin{i}", (0.05, 1.3, fh), (x + 0.94, 0.05, zt + 0.3 + fh / 2), (0, 0, 0), m.smoke if closed else m.etched, 0.012)
    fx, fy, fw, fd, fh = TER_FLOOR
    slab("Floor", (fw, fd, fh), (fx, fy, TER_DECK + fh / 2), (0, 0, 0), m.steel_x, 0.05)
    slab("FloorInlay", (fw - 0.4, fd - 0.4, 0.015), (fx, fy, TER_DECK + fh + 0.005), (0, 0, 0), m.graphite_x, 0.004)


def build_terraces_closed(m: Materials) -> None:
    build_terraces(m, closed=True)


def terraces_anchors() -> dict:
    """Image positions of each tread's top face, its puck stop, its lip (for labels) and the
    region its raised fin covers, plus the floor, the gate on the plinth and the entry."""
    treads = []
    for i, zt in enumerate(TER_TOPS):
        x, top = ter_x(i), zt + 0.3
        hw, y0, y1 = TER_W / 2 - 0.04, 0.05 - TER_D / 2 + 0.04, 0.05 + TER_D / 2 - 0.04
        fin = [project((x + 0.94 + dx, 0.05 + dy, top + dz)) for dx in (-0.06, 0.06) for dy in (-0.7, 0.7) for dz in (-0.02, 0.56)]
        xs, ys = [p[0] for p in fin], [p[1] for p in fin]
        treads.append({
            "top": [project((x - hw, y0, top)), project((x + hw, y0, top)), project((x + hw, y1, top)), project((x - hw, y1, top))],
            "stop": project((x - 0.15, -0.15, top + 0.06)),
            "lip": project((x + TER_W / 2, 0.05 - TER_D / 2, top)),
            "fin": [round(min(xs) - 0.004, 5), round(min(ys) - 0.006, 5), round(max(xs) + 0.004, 5), round(max(ys) + 0.004, 5)],
        })
    fx, fy, fw, fd, fh = TER_FLOOR
    ftop = TER_DECK + fh + 0.02
    return {
        "treads": treads,
        "floor": {
            "top": [project((fx - fw / 2 + 0.2, fy - fd / 2 + 0.2, ftop)), project((fx + fw / 2 - 0.2, fy - fd / 2 + 0.2, ftop)),
                    project((fx + fw / 2 - 0.2, fy + fd / 2 - 0.2, ftop)), project((fx - fw / 2 + 0.2, fy + fd / 2 - 0.2, ftop))],
            "stop": project((fx - 0.3, fy - 0.2, ftop + 0.06)),
            "lip": project((fx + fw / 2, fy - fd / 2, ftop)),
        },
        "gate": project((0.9, -1.05, TER_DECK + 0.06)),
        "plinthFront": [project((-4.95, -1.5, 0.15)), project((5.55, -1.5, 0.15))],
        "entry": project((ter_x(0) - 0.15, -0.15, TER_TOPS[0] + 1.3)),
        # The puck's on-screen width: 0.6 scene units at the primary tread.
        "puckWidth": round(project((ter_x(0) + 0.3, -0.15, TER_TOPS[0] + 0.3))[0] - project((ter_x(0) - 0.3, -0.15, TER_TOPS[0] + 0.3))[0], 5),
    }


# Benchmark blades: one thin glass blade per synthetic v1 case (25), standing in a row on a
# brushed-steel deck over a graphite plinth. Three renders share one frame: clear glass (not
# scored correct), a brushed-steel core and chrome cap (scored correct) and a graphite core
# (scored a miss after the run).
# The page cuts single blades out of the frosted and smoked renders with the anchors below.
BLADE_N, BLADE_PITCH, BLADE_W, BLADE_D, BLADE_H = 25, 0.46, 0.16, 0.42, 2.3
BLADE_DECK = 0.36


def blade_x(i: int) -> float:
    return (i - (BLADE_N - 1) / 2) * BLADE_PITCH


def build_blades(m: Materials, state: str = "clear") -> None:
    span = BLADE_N * BLADE_PITCH + 0.9
    slab("Plinth", (span + 0.3, 1.3, 0.3), (0, 0, 0.15), (0, 0, 0), m.graphite_x, 0.05)
    slab("Deck", (span, 1.1, 0.05), (0, 0, 0.33), (0, 0, 0), m.steel_x, 0.012)
    slab("Track", (span - 0.5, 0.12, 0.03), (0, -0.4, BLADE_DECK + 0.01), (0, 0, 0), m.chrome, 0.008)
    core = {"clear": None, "on": m.steel_z, "miss": m.graphite_x}[state]
    for i in range(BLADE_N):
        x = blade_x(i)
        z0 = BLADE_DECK + 0.07
        slab(f"Shoe{i}", (BLADE_W + 0.08, BLADE_D + 0.08, 0.07), (x, 0, BLADE_DECK + 0.035), (0, 0, 0), m.steel_z, 0.01)
        slab(f"Blade{i}", (BLADE_W, BLADE_D, BLADE_H), (x, 0, z0 + BLADE_H / 2), (0, 0, 0), m.clear, 0.02)
        if core is not None:
            # A solid core inside the glass: brushed steel for a correct case, graphite for a miss.
            slab(f"Core{i}", (BLADE_W * 0.62, BLADE_D * 0.78, BLADE_H - 0.12), (x, 0, z0 + BLADE_H / 2), (0, 0, 0), core, 0.01)
            slab(f"Cap{i}", (BLADE_W + 0.02, BLADE_D + 0.02, 0.045), (x, 0, z0 + BLADE_H + 0.022), (0, 0, 0), m.chrome if state == "on" else m.graphite_x, 0.008)


def build_blades_on(m: Materials) -> None:
    build_blades(m, "on")


def build_blades_miss(m: Materials) -> None:
    build_blades(m, "miss")


def blades_anchors() -> dict:
    """Each blade's box in the frame (0-1 across and down), padded for its cap and shoe."""
    out = []
    top = BLADE_DECK + 0.07 + BLADE_H + 0.06
    for i in range(BLADE_N):
        x = blade_x(i)
        pts = [project((x + dx, dy, z)) for dx in (-BLADE_W / 2 - 0.04, BLADE_W / 2 + 0.04) for dy in (-BLADE_D / 2 - 0.04, BLADE_D / 2 + 0.04) for z in (BLADE_DECK, top)]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        out.append([round(min(xs), 5), round(min(ys), 5), round(max(xs), 5), round(max(ys), 5)])
    return {"blades": out, "deck": project((0, -0.64, BLADE_DECK))}


# ------------------------------------------------------------------------ cameras


def camera(loc, target, lens: float, shift_x: float = 0.0, shift_y: float = 0.0, ortho: float | None = None) -> None:
    data = bpy.data.cameras.new("Camera")
    data.lens = lens
    if ortho is not None:
        data.type = "ORTHO"
        data.ortho_scale = ortho
    data.sensor_width = 36
    data.shift_x = shift_x
    data.shift_y = shift_y
    obj = bpy.data.objects.new("Camera", data)
    obj.location = loc
    bpy.context.scene.collection.objects.link(obj)
    aim(obj, target)
    bpy.context.scene.camera = obj


SPECS = {
    # Aspect follows the area each sculpture fills in the hero.
    "left": dict(build=build_left, aspect=(0.82, 1.0), cam=((4.2, -10.5, -0.9), (-0.6, 0.0, 0.25), 47, 0.07, 0.10)),
    "right": dict(build=build_right, aspect=(1.18, 1.0), cam=((-4.2, -10.5, -0.9), (0.5, 0.0, 0.15), 44, -0.10, 0.10)),
    # Landing sections below the hero. `height` scales the QUALITY height for wide frames.
    "engine": dict(build=build_engine, aspect=(1.5, 1.0), cam=((0.0, -9.0, 4.4), (0.0, 0.0, -0.2), 62, 0.0, 0.0), height=0.9),
    # The rail is a diagram backdrop: orthographic, full frame, never cropped, with anchors.
    "rail": dict(build=build_rail, aspect=(3.0, 1.0), cam=((0.0, -30.0, 6.0), (0.0, 0.0, 0.95), 50, 0.0, 0.0), ortho=21.0, height=1.0, lit=False, crop=False, anchors=rail_anchors),
    # The verification column, and its authorized ("lit") state. Never cropped, so the two stay
    # pixel-aligned with each other and with the anchors.
    "column": dict(build=build_column, aspect=(0.72, 1.0), cam=((4.4, -10.6, 4.5), (0.0, 0.0, 2.6), 50, 0.0, 0.0), height=0.875, crop=False, anchors=column_anchors),
    # The failover terraces and the same frame with every breaker fin raised. Never cropped, so
    # the two stay pixel-aligned with each other and with the anchors.
    "terraces": dict(build=build_terraces, aspect=(1.75, 1.0), cam=((5.5, -12.8, 5.4), (0.4, 0.0, 1.55), 41, 0.0, 0.0), height=0.75, lit=False, crop=False, anchors=terraces_anchors),
    "terraces-closed": dict(build=build_terraces_closed, aspect=(1.75, 1.0), cam=((5.5, -12.8, 5.4), (0.4, 0.0, 1.55), 41, 0.0, 0.0), height=0.75, lit=False, crop=False),
    # The benchmark blades in three states, one frame. Never cropped, so they stay aligned.
    "blades": dict(build=build_blades, aspect=(2.6, 1.0), cam=((11.0, -26.0, 10.5), (0.0, 0.0, 1.25), 50, 0.0, 0.0), ortho=12.6, height=0.72, lit=False, crop=False, anchors=blades_anchors),
    "blades-on": dict(build=build_blades_on, aspect=(2.6, 1.0), cam=((11.0, -26.0, 10.5), (0.0, 0.0, 1.25), 50, 0.0, 0.0), ortho=12.6, height=0.72, lit=False, crop=False),
    "blades-miss": dict(build=build_blades_miss, aspect=(2.6, 1.0), cam=((11.0, -26.0, 10.5), (0.0, 0.0, 1.25), 50, 0.0, 0.0), ortho=12.6, height=0.72, lit=False, crop=False),
    # The closing horizon. Not cropped: it must rise from the frame's bottom edge.
    "landscape": dict(build=build_landscape, aspect=(4.0, 1.0), cam=((0.0, -28.0, 1.4), (0.0, 0.0, 0.55), 50, 0.0, 0.0), height=1.0, lit=False, crop=False),
}

QUALITY = {
    "draft": dict(height=520, samples=48),
    "preview": dict(height=900, samples=128),
    "final": dict(height=1600, samples=320),
    # Section renders display at most ~540 CSS px wide, so they need far fewer pixels.
    "section": dict(height=900, samples=192),
    # Wide section renders (the benchmark blades) shown up to ~1300 CSS px across.
    "wide": dict(height=1300, samples=160),
    # The closing horizon spans the full page width at a 4:1 aspect.
    "horizon": dict(height=900, samples=160),
}


def render(side: str, lit: bool, quality: str, out_png: Path) -> None:
    scene = reset_scene()
    spec = SPECS[side]
    q = QUALITY[quality]
    scene.cycles.samples = q["samples"]
    scene.render.resolution_y = int(round(q["height"] * spec.get("height", 1.0)))
    scene.render.resolution_x = int(round(scene.render.resolution_y * spec["aspect"][0] / spec["aspect"][1]))
    scene.render.resolution_percentage = 100
    build_world(scene, lit)
    studio_lights(lit, side)
    if side.startswith(("terraces", "blades")):
        # Broad flat steel faces: softer lights, a little less exposure, one card for a dark
        # line down the left glass edges.
        for o in bpy.data.objects:
            if o.type == "LIGHT":
                o.data.energy *= 0.35
        scene.view_settings.exposure = -0.9
        if side.startswith("terraces"):
            black_flag("EdgeL", (-9.0, 3.0, 2.5), (1.2, 9.0), (90, 0, 70))
    if side == "column":
        # The column is larger and flatter than the hero pieces: softer lights keep its broad
        # steel faces from clipping, and two narrow cards draw a dark line down each glass edge.
        for o in bpy.data.objects:
            if o.type == "LIGHT":
                o.data.energy *= 0.35
        black_flag("EdgeL", (-6.0, 2.0, 2.5), (1.2, 9.0), (90, 0, 70))
        black_flag("EdgeR", (6.5, 3.0, 2.5), (1.2, 9.0), (90, 0, 110))
    spec["build"](Materials(lit))
    loc, target, lens, sx, sy = spec["cam"]
    camera(loc, target, lens, sx, sy, spec.get("ortho"))
    if "anchors" in spec and not lit:
        import json

        # Kept beside this script; lib/landing/workflow.test.ts checks the page's copy against it.
        (HERE / f"{side}-anchors.json").write_text(json.dumps(spec["anchors"](), indent=1) + "\n")
    if os.environ.get("ANCHORS_ONLY"):
        return
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)


def finish_pair(out: Path, side: str, quality: int = 86) -> tuple[int, int]:
    if not SPECS[side].get("crop", True):
        from PIL import Image

        img = Image.open(out / f"sculpture-{side}.png").convert("RGBA")
        img.save(out / f"sculpture-{side}.webp", "WEBP", quality=quality, method=6, alpha_quality=90)
        lit_png = out / f"sculpture-{side}-lit.png"
        if lit_png.exists():
            Image.open(lit_png).convert("RGBA").save(out / f"sculpture-{side}-lit.webp", "WEBP", quality=quality, method=6, alpha_quality=90)
        return img.size
    """Crop the base and lit renders of one side to the union of their alpha bounds, so the
    two stay pixel-aligned, and encode them as WebP. Returns the cropped size."""
    from PIL import Image

    base = Image.open(out / f"sculpture-{side}.png").convert("RGBA")
    lit_path = out / f"sculpture-{side}-lit.png"
    lit = Image.open(lit_path).convert("RGBA") if lit_path.exists() else None
    box = None
    for img in (base, lit) if lit is not None else (base,):
        alpha = img.getchannel("A").point(lambda a: 255 if a > 3 else 0)
        bb = alpha.getbbox()
        if bb is None:
            continue
        box = bb if box is None else (min(box[0], bb[0]), min(box[1], bb[1]), max(box[2], bb[2]), max(box[3], bb[3]))
    if box is None:
        raise SystemExit(f"{side}: empty render")
    for img, stem in ((base, f"sculpture-{side}"), (lit, f"sculpture-{side}-lit")):
        if img is None:
            continue
        img.crop(box).save(out / f"{stem}.webp", "WEBP", quality=quality, method=6, alpha_quality=90)
    return box[2] - box[0], box[3] - box[1]


def main(argv: list[str]) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quality", choices=QUALITY.keys(), default="preview")
    parser.add_argument("--side", choices=["left", "right", "engine", "rail", "column", "terraces", "terraces-closed", "blades", "blades-on", "blades-miss", "landscape", "both"], default="both")
    parser.add_argument("--variant", choices=["base", "lit", "both"], default="both")
    parser.add_argument("--out", default=str(OUT_DIR))
    parser.add_argument("--keep-png", action="store_true")
    parser.add_argument("--finish-only", action="store_true", help="crop and encode existing PNGs")
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sides = ["left", "right"] if args.side == "both" else [args.side]
    variants = [False, True] if args.variant == "both" else [args.variant == "lit"]
    for side in sides:
        if not args.finish_only:
            for lit in variants:
                if lit and not SPECS[side].get("lit", True):
                    continue
                stem = f"sculpture-{side}{'-lit' if lit else ''}"
                render(side, lit, args.quality, out / f"{stem}.png")
                print(f"rendered {stem}.png", flush=True)
        if (out / f"sculpture-{side}.png").exists():
            w, h = finish_pair(out, side)
            print(f"wrote sculpture-{side} webp files at {w}x{h}", flush=True)
            if not args.keep_png:
                for stem in (f"sculpture-{side}", f"sculpture-{side}-lit"):
                    if (out / f"{stem}.png").exists():
                        os.remove(out / f"{stem}.png")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    main(argv)
