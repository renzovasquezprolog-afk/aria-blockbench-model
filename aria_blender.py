import bpy
import bmesh
import math
import os
from mathutils import Vector


def make_material(name, color, roughness=0.7):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    return mat


skin = make_material("Skin", (0.82, 0.49, 0.47))
skin_highlight = make_material("Skin highlight", (0.94, 0.64, 0.61))
fabric = make_material("Black fabric", (0.025, 0.022, 0.032), 0.84)
fabric_trim = make_material("Fabric trim", (0.10, 0.075, 0.11), 0.76)
hair = make_material("Emerald hair", (0.012, 0.23, 0.13), 0.56)
hair_light = make_material("Hair highlights", (0.025, 0.35, 0.20), 0.56)
white = make_material("Eye whites", (0.92, 0.88, 0.83), 0.35)
iris = make_material("Green irises", (0.025, 0.39, 0.28), 0.3)
dark = make_material("Dark details", (0.025, 0.018, 0.023), 0.56)


def smooth_mesh(obj, mat):
    obj.data.materials.append(mat)
    if obj.type == "MESH":
        for face in obj.data.polygons:
            face.use_smooth = True
    return obj


def ellipsoid(name, location, scale, mat, segments=32, rings=20):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments, ring_count=rings, location=location
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return smooth_mesh(obj, mat)


def create_continuous_body():
    data = bpy.data.metaballs.new("Continuous organic body")
    data.resolution = 0.025
    data.render_resolution = 0.02
    data.threshold = 0.62
    obj = bpy.data.objects.new("Body - continuous smooth mesh", data)
    bpy.context.collection.objects.link(obj)

    def add_form(name, center, radii):
        element = data.elements.new()
        element.type = "ELLIPSOID"
        element.co = center
        element.radius = 1.0
        element.size_x, element.size_y, element.size_z = radii

    # One metaball surface blends the torso, hips, limbs and head together.
    forms = [
        ((0, 0.01, 1.28), (0.54, 0.35, 0.30)),       # pelvis
        ((0, 0.00, 1.56), (0.36, 0.28, 0.36)),       # waist
        ((0, 0.00, 1.87), (0.48, 0.31, 0.39)),       # ribcage
        ((-0.235, -0.205, 2.025), (0.285, 0.31, 0.29)),
        ((0.235, -0.205, 2.025), (0.285, 0.31, 0.29)),
        ((0, 0.015, 2.34), (0.15, 0.16, 0.22)),      # neck
        ((0, 0.00, 2.77), (0.315, 0.285, 0.405)),    # head
    ]
    for form in forms:
        add_form("body", *form)

    for sign in (-1, 1):
        x = sign * 0.30
        add_form("upper thigh", (x, 0.015, 0.94), (0.285, 0.285, 0.60))
        add_form("calf", (sign * 0.315, 0.025, 0.40), (0.19, 0.205, 0.43))
        add_form("foot", (sign * 0.315, -0.085, 0.12), (0.16, 0.29, 0.12))
        # Rear-facing glute volume merges into the pelvis rather than floating.
        add_form("hip", (sign * 0.205, 0.23, 1.26), (0.34, 0.36, 0.29))

        # Upper arm, forearm and hand merge into one soft silhouette.
        add_form("shoulder", (sign * 0.445, 0.005, 2.04), (0.16, 0.17, 0.20))
        add_form("upper arm", (sign * 0.55, 0.00, 1.82), (0.12, 0.13, 0.31))
        add_form("forearm", (sign * 0.66, -0.015, 1.48), (0.095, 0.105, 0.30))
        add_form("hand", (sign * 0.68, -0.035, 1.20), (0.09, 0.095, 0.14))

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.object
    obj.name = "Body - continuous smooth mesh"
    smooth_mesh(obj, skin)
    modifier = obj.modifiers.new("Soft surface", "SUBSURF")
    modifier.levels = 1
    modifier.render_levels = 1
    return obj


def ring_mesh(name, sections, mat, segments=48, solidify=0.02, subdiv=2):
    verts = []
    faces = []
    for z, rx, ry, center_y in sections:
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            verts.append((rx * math.cos(angle), center_y + ry * math.sin(angle), z))
    for row in range(len(sections) - 1):
        for i in range(segments):
            a = row * segments + i
            b = row * segments + (i + 1) % segments
            c = (row + 1) * segments + (i + 1) % segments
            d = (row + 1) * segments + i
            faces.append((a, b, c, d))

    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    smooth_mesh(obj, mat)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    if solidify:
        shell = obj.modifiers.new("Fabric thickness", "SOLIDIFY")
        shell.thickness = solidify
    if subdiv:
        smooth = obj.modifiers.new("Smooth fabric", "SUBSURF")
        smooth.levels = subdiv
        smooth.render_levels = subdiv
    return obj


def bra_cup(name, center_x):
    # Curved fabric patch on the lower/front part of each breast.
    verts = []
    faces = []
    lat_steps = 12
    arc_steps = 16
    cx, cy, cz = center_x, -0.205, 2.025
    rx, ry, rz = 0.298, 0.326, 0.303
    for j in range(lat_steps + 1):
        latitude = -1.08 + 1.16 * j / lat_steps
        for i in range(arc_steps + 1):
            angle = -1.0 + 2.0 * i / arc_steps
            x = cx + rx * math.cos(latitude) * math.sin(angle)
            y = cy - ry * math.cos(latitude) * math.cos(angle)
            z = cz + rz * math.sin(latitude)
            verts.append((x, y - 0.012, z))
    for j in range(lat_steps):
        for i in range(arc_steps):
            a = j * (arc_steps + 1) + i
            b = a + 1
            c = b + arc_steps + 1
            d = a + arc_steps + 1
            faces.append((a, b, c, d))
    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    smooth_mesh(obj, fabric)
    shell = obj.modifiers.new("Cup thickness", "SOLIDIFY")
    shell.thickness = 0.018
    sub = obj.modifiers.new("Cup smoothing", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    return obj


def curve_tube(name, points, radii, mat, bevel=0.045):
    data = bpy.data.curves.new(name + " curve", "CURVE")
    data.dimensions = "3D"
    data.resolution_u = 16
    data.bevel_depth = bevel
    data.bevel_resolution = 5
    spline = data.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, co, radius in zip(spline.bezier_points, points, radii):
        point.co = co
        point.radius = radius
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


# Clean the default scene.
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

body = create_continuous_body()

# Fitted black top and curved bra cups.
ring_mesh("Fitted corset", [
    (1.59, 0.37, 0.275, 0.01),
    (1.68, 0.355, 0.265, 0.01),
    (1.79, 0.37, 0.275, 0.01),
    (1.88, 0.425, 0.292, 0.01),
], fabric, solidify=0.025, subdiv=2)
bra_cup("Left bra cup", -0.235)
bra_cup("Right bra cup", 0.235)
curve_tube("Left shoulder strap", [
    (-0.40, -0.20, 1.91), (-0.40, -0.16, 2.08), (-0.34, -0.10, 2.19)
], [0.8, 0.8, 0.7], fabric, 0.035)
curve_tube("Right shoulder strap", [
    (0.40, -0.20, 1.91), (0.40, -0.16, 2.08), (0.34, -0.10, 2.19)
], [0.8, 0.8, 0.7], fabric, 0.035)

# High-waisted briefs and a short, softly flared skirt.
ring_mesh("High waist", [
    (1.47, 0.49, 0.32, 0.02),
    (1.40, 0.54, 0.35, 0.02),
], fabric, solidify=0.025, subdiv=1)
ring_mesh("Flared short skirt", [
    (1.43, 0.52, 0.34, 0.02),
    (1.34, 0.58, 0.38, 0.02),
    (1.20, 0.65, 0.42, 0.02),
    (1.08, 0.70, 0.46, 0.02),
], fabric, solidify=0.025, subdiv=2)

# Smooth thigh-high stockings and top bands.
for side, sign in (("Left", -1), ("Right", 1)):
    x = sign * 0.30
    ring_mesh(side + " stocking", [
        (0.15, 0.155, 0.18, 0.015),
        (0.30, 0.19, 0.21, 0.015),
        (0.52, 0.22, 0.24, 0.015),
        (0.72, 0.245, 0.265, 0.015),
        (0.84, 0.26, 0.28, 0.015),
    ], fabric, segments=32, solidify=0.02, subdiv=1)
    ring_mesh(side + " stocking band", [
        (0.79, 0.252, 0.274, 0.015),
        (0.86, 0.265, 0.286, 0.015),
    ], fabric_trim, segments=32, solidify=0.018, subdiv=1)
    curve_tube(side + " garter", [
        (x, -0.29, 0.86), (x, -0.30, 1.05), (x, -0.27, 1.28)
    ], [0.8, 0.8, 0.8], fabric, 0.022)

# Long gloves over the lower arms.
for side, sign in (("Left", -1), ("Right", 1)):
    curve_tube(side + " long glove", [
        (sign * 0.58, -0.015, 1.76),
        (sign * 0.65, -0.025, 1.50),
        (sign * 0.68, -0.04, 1.25),
    ], [1.0, 0.9, 0.72], fabric, 0.105)

# Face details, positioned on the front (-Y).
for side, x in (("Left", -0.115), ("Right", 0.115)):
    ellipsoid(side + " eye white", (x, -0.277, 2.80),
              (0.072, 0.034, 0.043), white, 24, 16)
    ellipsoid(side + " iris", (x, -0.306, 2.80),
              (0.031, 0.016, 0.035), iris, 20, 12)
    curve_tube(side + " eyebrow", [
        (x - 0.052, -0.285, 2.88), (x, -0.294, 2.90),
        (x + 0.052, -0.285, 2.88),
    ], [0.55, 0.65, 0.55], dark, 0.014)
curve_tube("Mouth", [
    (-0.03, -0.285, 2.69), (0, -0.292, 2.685), (0.03, -0.285, 2.69)
], [0.5, 0.55, 0.5], dark, 0.008)

# Hair cap and layered locks, built as smooth meshes and tapered curves.
ellipsoid("Hair cap", (0, 0.005, 3.015), (0.345, 0.315, 0.25), hair, 40, 28)
ellipsoid("Back hair", (0, 0.235, 2.48), (0.33, 0.18, 0.62), hair, 36, 24)
for side, sign in (("Left", -1), ("Right", 1)):
    curve_tube(side + " long front lock", [
        (sign * 0.25, -0.14, 3.03),
        (sign * 0.32, -0.11, 2.78),
        (sign * 0.35, -0.05, 2.34),
        (sign * 0.30, -0.015, 1.76),
    ], [1.0, 1.0, 0.86, 0.62], hair, 0.095)
    curve_tube(side + " hair highlight", [
        (sign * 0.30, -0.21, 2.88),
        (sign * 0.35, -0.16, 2.44),
        (sign * 0.32, -0.11, 2.00),
    ], [0.65, 0.55, 0.35], hair_light, 0.022)
for index, x in enumerate((-0.18, -0.06, 0.06, 0.18)):
    ellipsoid("Bang %d" % index, (x, -0.255, 3.00 - abs(x) * 0.12),
              (0.105, 0.072, 0.18), hair, 24, 16)

# Presentation camera and soft studio lights.
bpy.ops.object.camera_add(location=(3.6, -7.6, 2.2))
camera = bpy.context.object
camera.name = "Presentation camera"
look_at(camera, (0, 0, 1.62))
camera.data.type = "ORTHO"
camera.data.ortho_scale = 3.9
bpy.context.scene.camera = camera

for name, location, energy, size in (
    ("Key light", (4, -4, 5), 500, 4.0),
    ("Fill light", (-4, -2, 3), 280, 3.5),
    ("Rim light", (0, 3, 4), 420, 3.0),
):
    bpy.ops.object.light_add(type="AREA", location=location)
    light = bpy.context.object
    light.name = name
    light.data.energy = energy
    light.data.shape = "DISK"
    light.data.size = size
    look_at(light, (0, 0, 1.65))

scene = bpy.context.scene
try:
    scene.render.engine = "BLENDER_EEVEE_NEXT"
except TypeError:
    scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 900
scene.render.resolution_y = 900
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.world.color = (0.055, 0.055, 0.065)
scene.view_settings.view_transform = "AgX"

desktop = os.path.join(os.path.expanduser("~"), "Desktop")
if not os.path.isdir(desktop):
    desktop = os.path.expanduser("~")
blend_path = os.path.join(desktop, "Aria_Curvy.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
print("Saved Blender project:", blend_path)
