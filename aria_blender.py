import bpy
import bmesh
import math
import os
from mathutils import Vector


def material(name, color, roughness=0.68, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    return mat


skin = material("Warm skin", (0.86, 0.57, 0.55), 0.72)
skin_light = material("Skin highlight", (0.95, 0.68, 0.65), 0.72)
black = material("Soft black fabric", (0.025, 0.020, 0.030), 0.82)
black_trim = material("Fabric trim", (0.085, 0.065, 0.095), 0.76)
hair = material("Deep emerald hair", (0.012, 0.24, 0.14), 0.55)
hair_light = material("Hair highlights", (0.025, 0.36, 0.21), 0.56)
eye_white = material("Eye whites", (0.92, 0.88, 0.82), 0.38)
iris = material("Green eyes", (0.035, 0.42, 0.30), 0.34)
dark = material("Dark details", (0.035, 0.025, 0.035), 0.55)


def smooth(obj, mat):
    if mat:
        obj.data.materials.append(mat)
    if obj.type == "MESH":
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
    return obj


def uv_ellipsoid(name, location, scale, mat, segments=32, rings=20):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments, ring_count=rings, location=location
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return smooth(obj, mat)


def ring_mesh(name, sections, mat, segments=48, cap_ends=True):
    verts = []
    faces = []
    for z, rx, ry, center_y in sections:
        for i in range(segments):
            angle = 2.0 * math.pi * i / segments
            verts.append((
                rx * math.cos(angle),
                center_y + ry * math.sin(angle),
                z,
            ))
    for row in range(len(sections) - 1):
        for i in range(segments):
            a = row * segments + i
            b = row * segments + (i + 1) % segments
            c = (row + 1) * segments + (i + 1) % segments
            d = (row + 1) * segments + i
            faces.append((a, b, c, d))
    if cap_ends:
        faces.append(tuple(reversed(range(segments))))
        start = (len(sections) - 1) * segments
        faces.append(tuple(start + i for i in range(segments)))

    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    smooth(obj, mat)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    return obj


def tapered_curve(name, points, radii, mat, bevel=0.09, resolution=12):
    curve = bpy.data.curves.new(name + " curve", "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = resolution
    curve.bevel_depth = bevel
    curve.bevel_resolution = 5
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, co, radius in zip(spline.bezier_points, points, radii):
        point.co = co
        point.radius = radius
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


# Start with a clean scene.
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# Continuous, softly contoured torso. The back is +Y and the face is -Y.
ring_mesh("Body", [
    (1.10, 0.43, 0.27, 0.02),
    (1.20, 0.55, 0.34, 0.02),
    (1.34, 0.58, 0.36, 0.02),
    (1.48, 0.47, 0.31, 0.02),
    (1.60, 0.36, 0.25, 0.02),
    (1.75, 0.34, 0.25, 0.02),
    (1.88, 0.40, 0.28, 0.02),
    (2.02, 0.48, 0.31, 0.02),
    (2.15, 0.48, 0.30, 0.02),
    (2.24, 0.37, 0.25, 0.02),
], skin)

# Legs and soft, rounded hips.
for side, x in (("Left", -0.31), ("Right", 0.31)):
    ring_mesh(side + " leg", [
        (0.14, 0.13, 0.16, 0.01),
        (0.27, 0.17, 0.19, 0.01),
        (0.50, 0.20, 0.22, 0.01),
        (0.74, 0.23, 0.25, 0.01),
        (0.98, 0.28, 0.29, 0.01),
        (1.19, 0.32, 0.32, 0.01),
        (1.38, 0.32, 0.31, 0.01),
    ], skin, segments=32)
    uv_ellipsoid(side + " foot", (x, -0.10, 0.12), (0.17, 0.33, 0.13), black)
    uv_ellipsoid(side + " rounded cheek", (x * 0.88, 0.29, 1.27),
                 (0.34, 0.35, 0.29), skin, 32, 20)

uv_ellipsoid("Pelvis", (0, 0.02, 1.28), (0.57, 0.35, 0.27), skin)

# Chest silhouette and visible upper portion above the dark top.
for side, x in (("Left", -0.235), ("Right", 0.235)):
    uv_ellipsoid(side + " bust", (x, -0.225, 2.035),
                 (0.275, 0.31, 0.285), skin_light, 32, 24)
    uv_ellipsoid(side + " bra cup", (x, -0.285, 1.965),
                 (0.278, 0.255, 0.175), black, 32, 20)

# Fitted black top, short flared skirt and opaque under-shorts.
ring_mesh("Fitted top", [
    (1.61, 0.365, 0.266, 0.018),
    (1.72, 0.355, 0.263, 0.018),
    (1.84, 0.385, 0.280, 0.018),
    (1.94, 0.430, 0.298, 0.018),
], black, segments=48)
uv_ellipsoid("Shorts", (0, 0.025, 1.28), (0.59, 0.375, 0.215), black)
ring_mesh("Short flared skirt", [
    (1.43, 0.48, 0.315, 0.018),
    (1.36, 0.55, 0.35, 0.018),
    (1.22, 0.63, 0.40, 0.018),
    (1.08, 0.69, 0.44, 0.018),
], black, segments=48)

# Thigh-high stockings with a visible top band.
for side, x in (("Left", -0.31), ("Right", 0.31)):
    ring_mesh(side + " stocking", [
        (0.16, 0.145, 0.175, 0.01),
        (0.30, 0.184, 0.205, 0.01),
        (0.52, 0.214, 0.235, 0.01),
        (0.72, 0.244, 0.265, 0.01),
        (0.82, 0.258, 0.278, 0.01),
    ], black, segments=32)
    ring_mesh(side + " stocking band", [
        (0.78, 0.255, 0.276, 0.01),
        (0.86, 0.265, 0.285, 0.01),
    ], black_trim, segments=32)
    # Fine garter straps on the front of each thigh.
    tapered_curve(side + " garter", [
        (x, -0.292, 0.87), (x, -0.30, 1.10), (x, -0.28, 1.30)
    ], [0.8, 0.8, 0.8], black, bevel=0.025)

# Arms, long gloves and hands.
for side, sign in (("Left", -1), ("Right", 1)):
    tapered_curve(side + " arm", [
        (sign * 0.42, 0.0, 2.08),
        (sign * 0.58, -0.005, 1.88),
        (sign * 0.66, -0.015, 1.58),
        (sign * 0.68, -0.035, 1.30),
    ], [1.35, 1.05, 0.82, 0.72], skin, bevel=0.105)
    tapered_curve(side + " glove", [
        (sign * 0.66, -0.02, 1.70),
        (sign * 0.67, -0.03, 1.48),
        (sign * 0.68, -0.04, 1.25),
    ], [1.0, 0.95, 0.82], black, bevel=0.12)
    uv_ellipsoid(side + " hand", (sign * 0.68, -0.05, 1.20),
                 (0.105, 0.10, 0.15), skin)

# Neck and stylized head.
uv_ellipsoid("Neck", (0, 0.015, 2.34), (0.15, 0.16, 0.22), skin)
uv_ellipsoid("Head", (0, -0.015, 2.78), (0.315, 0.285, 0.405), skin, 40, 28)

# Eyes and simple face details face toward -Y.
for side, x in (("Left", -0.115), ("Right", 0.115)):
    uv_ellipsoid(side + " eye", (x, -0.280, 2.81), (0.074, 0.035, 0.046), eye_white, 24, 16)
    uv_ellipsoid(side + " iris", (x, -0.310, 2.81), (0.032, 0.018, 0.037), iris, 20, 12)
    tapered_curve(side + " eyebrow", [
        (x - 0.055, -0.288, 2.89), (x, -0.300, 2.91), (x + 0.055, -0.288, 2.89)
    ], [0.55, 0.65, 0.55], dark, bevel=0.018)
tapered_curve("Mouth", [(-0.035, -0.291, 2.695), (0, -0.300, 2.688),
                        (0.035, -0.291, 2.695)], [0.5, 0.55, 0.5], dark, bevel=0.009)

# Hair cap, back curtain and two long front locks.
uv_ellipsoid("Hair cap", (0, 0.015, 3.025), (0.345, 0.315, 0.255), hair, 40, 24)
uv_ellipsoid("Back hair", (0, 0.225, 2.48), (0.325, 0.19, 0.61), hair, 36, 24)
for side, sign in (("Left", -1), ("Right", 1)):
    tapered_curve(side + " long hair", [
        (sign * 0.255, -0.12, 3.02),
        (sign * 0.325, -0.09, 2.78),
        (sign * 0.35, -0.035, 2.35),
        (sign * 0.30, -0.01, 1.78),
    ], [1.0, 1.0, 0.86, 0.62], hair, bevel=0.105)
    tapered_curve(side + " hair highlight", [
        (sign * 0.31, -0.18, 2.91),
        (sign * 0.355, -0.14, 2.48),
        (sign * 0.32, -0.10, 2.02),
    ], [0.65, 0.58, 0.38], hair_light, bevel=0.025)

# Separate, smooth bangs frame the face.
for index, x in enumerate((-0.19, -0.065, 0.065, 0.19)):
    uv_ellipsoid("Bangs %d" % index, (x, -0.255, 3.005 - abs(x) * 0.12),
                 (0.105, 0.075, 0.19), hair_light if index == 1 else hair,
                 24, 16)

# Studio camera and lighting for a useful first view when opening the file.
bpy.ops.object.camera_add(location=(3.7, -7.5, 2.25))
camera = bpy.context.object
camera.name = "Presentation camera"
look_at(camera, (0, 0, 1.62))
camera.data.type = "ORTHO"
camera.data.ortho_scale = 4.0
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

# Save the native Blender project to the Desktop (or the home folder if needed).
desktop = os.path.join(os.path.expanduser("~"), "Desktop")
if not os.path.isdir(desktop):
    desktop = os.path.expanduser("~")
blend_path = os.path.join(desktop, "Aria_Curvy.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
print("Saved Blender project:", blend_path)
