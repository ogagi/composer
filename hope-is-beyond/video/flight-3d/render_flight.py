"""Build and render the animated asteroid crossing in Blender."""

import argparse
import math
from pathlib import Path
import random
import sys

import bpy
from mathutils import Quaternion, Vector
from mathutils.noise import noise_vector

FPS = 24
LENGTH = 75
RANDOM = random.Random(72019)
DODGES = ((20, 2.8), (26, -3.5), (32, 4.1), (38, -3.3), (43, 2.4))

SHOTS = [
    (0,16, (8,-17,6), 39),
    (16,23, (0,-7,2.1), 29),
    (23,30, (2.1,-6.8,2), 32),
    (30,37, (-2.0,-6.8,1.8), 33),
    (37,45, (0,-7.8,2.3), 34),
    (45,59, (-6,-13,4.1), 40),
    (59,75, (6,-19,5), 36),
]


def route(t):
    x = sum(amount * math.exp(-((t - when) / 1.5) ** 2) for when, amount in DODGES)
    return Vector((x, 4.5 * t, 0.45 * math.sin(0.53 * t)))


def camera_position(t, offset):
    """Sample the same continuous tracking path used for the cameras."""
    pos = route(t)
    follow = route(max(t - 0.38, 0))
    camera = Vector((follow.x, pos.y, follow.z)) + Vector(offset)
    if t >= 59:
        u = (t - 59) / 16
        camera += Vector((u * 7, -u * 9, u * 3))
    return camera


def material(name, color, metal=0.0, roughness=0.65, glow=0.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Emission Color"].default_value = (*color, 1)
    shader.inputs["Emission Strength"].default_value = glow
    return mat


def textured(name, dark, light, scale, bump_strength):
    mat = material(name, dark)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    texture = nodes.new("ShaderNodeTexNoise")
    texture.inputs["Scale"].default_value = scale
    texture.inputs["Detail"].default_value = 3
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.18
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = (*light, 1)
    links.new(texture.outputs["Fac"], ramp.inputs["Fac"])
    shader = nodes.get("Principled BSDF")
    links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.16
    links.new(texture.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


def mesh_object(name, verts, faces, mat):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def make_ship():
    root = bpy.data.objects.new("Ship flight rig", None)
    bpy.context.collection.objects.link(root)
    hull = material("Ivory ceramic armor", (0.37, 0.43, 0.46), 0.45, 0.33)
    dark = material("Graphite heat shielding", (0.045, 0.075, 0.105), 0.64, 0.36)
    bronze = material("Amber trim", (0.55, 0.21, 0.073), 0.51, 0.35)
    cyan = material("Ion engine glow", (0.12, 0.69, 1.0), glow=5)
    amber = material("Navigation glow", (1.0, 0.38, 0.07), glow=4)

    def wedge(name, outline, low, high, mat):
        size = len(outline)
        verts = [(x, y, low) for x, y in outline] + [(x, y, high) for x, y in outline]
        faces = [tuple(reversed(range(size))), tuple(range(size, 2 * size))]
        faces += [(i, (i+1) % size, (i+1) % size + size, i+size) for i in range(size)]
        part = mesh_object(name, verts, faces, mat)
        bevel = part.modifiers.new("Machined edges", "BEVEL")
        bevel.width = 0.07
        bevel.segments = 2
        part.parent = root

    wedge("Main wedge hull", [(-1.25,-1.2),(1.25,-1.2),(1.05,0.15),(0,1.75),(-1.05,0.15)], -0.23, 0.24, hull)
    wedge("Swept wings", [(-2,-0.95),(2,-0.95),(1.52,-0.20),(0,0.75),(-1.52,-0.20)], -0.16, -0.03, dark)
    wedge("Canopy", [(-0.38,0.05),(0.38,0.05),(0.26,0.90),(0,1.15),(-0.26,0.9)], 0.24, 0.53, dark)
    for x in (-0.83, 0.83):
        wedge("Engine armor", [(x-0.21,-1.50),(x+0.21,-1.50),(x+0.25,-0.45),(x-0.25,-0.45)], -0.25, 0.22, bronze)
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.19, depth=0.06, location=(x,-1.52,-0.015), rotation=(math.pi/2,0,0))
        cap = bpy.context.object
        cap.data.materials.append(cyan)
        cap.parent = root
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.065, location=(0,1.22,0.26))
    lamp = bpy.context.object
    lamp.data.materials.append(amber)
    lamp.parent = root
    return root


def make_rocks():
    mats = [
        textured("Cold basalt", (0.045,0.065,0.091), (0.34,0.41,0.47), 5, 0.35),
        textured("Warm iron", (0.070,0.052,0.046), (0.39,0.29,0.22), 5, 0.38),
        textured("Slate", (0.040,0.057,0.067), (0.28,0.33,0.36), 6, 0.34),
    ]
    shapes = []
    for i in range(10):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1)
        template = bpy.context.object
        for vertex in template.data.vertices:
            at = vertex.co.copy()
            field = noise_vector(at * 3.6 + Vector((2.1*i, 4.2, 9.3)))[0]
            radius = 1 + 0.26 * field
            vertex.co = (at.x*radius, at.y*radius*(0.84+0.04*i), at.z*radius*0.79)
        template.data.materials.append(mats[i % len(mats)])
        for face in template.data.polygons:
            face.use_smooth = True
        shapes.append(template.data)
        bpy.data.objects.remove(template, do_unlink=True)

    def spawn(name, center, radius):
        rock = bpy.data.objects.new(name, RANDOM.choice(shapes))
        bpy.context.collection.objects.link(rock)
        rock.location = center
        rock.scale = (radius, radius, radius)
        rock.rotation_euler = [RANDOM.random()*math.tau for _ in range(3)]
        initial = rock.rotation_euler.z
        driver = rock.driver_add("rotation_euler", 2).driver
        speed = RANDOM.uniform(-0.002, 0.002)
        driver.expression = f"{initial:.5f}+frame*({speed:.7f})"

    camera_path = [
        camera_position(start + sample / 8, offset)
        for start, end, offset, _ in SHOTS
        for sample in range((end-start)*8)
    ]

    def camera_clear(center, radius):
        margin = 1.42 * radius + 1.35
        return all(
            abs(pos.y - center.y) >= margin
            or (pos - center).length > margin
            for pos in camera_path
        )

    positions = []
    for i in range(350):
        y = RANDOM.uniform(-12, 220)
        x = RANDOM.uniform(-27, 27)
        z = RANDOM.uniform(-17, 17)
        radius = RANDOM.uniform(0.35, 2.6) if 67 < y < 205 else RANDOM.uniform(1.8, 6.0)
        center = Vector((x, y, z))
        nearest_t = y / 4.5
        clearance = min((center - route(nearest_t + sample/10)).length for sample in range(-40, 41))
        if clearance > radius * 1.42 + 4.5 and camera_clear(center, radius):
            positions.append((f"Belt rock {i:03}", center, radius))
    for i, (when, amount) in enumerate(DODGES, 1):
        radius = 1.0 + (i % 3) * 0.24
        side = -1 if amount > 0 else 1
        center = route(when) + Vector((side*(radius + 2.9),0, 0.4*(-1)**i))
        clearance = min((center - route(when + j/32)).length for j in range(-96, 97))
        if clearance <= radius*1.3 + 2:
            center.x += side*(radius*1.3+2 - clearance + 0.18)
        assert min((center-route(when+j/32)).length for j in range(-96,97)) > radius*1.3+1.7
        if not camera_clear(center, radius):
            center.z -= radius + 1.2
        assert camera_clear(center, radius)
        positions.append((f"Avoidance rock {i}", center, radius))
    for item in positions:
        spawn(*item)


def sky_and_lights():
    world = bpy.context.scene.world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs[0].default_value = (0.011,0.022,0.051,1)
    background.inputs[1].default_value = 0.32
    blue = material("Blue-white stars", (0.69,0.82,1), glow=2.0)
    stars, faces = [], []
    for _ in range(880):
        x, z = RANDOM.uniform(-850, 850), RANDOM.uniform(-520,520)
        radius = RANDOM.choice((0.14,0.22,0.3,0.47))
        index = len(stars)
        stars.extend(((x-radius,780,z-radius),(x+radius,780,z-radius),(x,780,z+radius)))
        faces.append((index,index+1,index+2))
    mesh_object("Star field", stars, faces, blue)
    planet = textured("Blue planet and cloud bands", (0.014,0.105,0.20),(0.29,0.61,0.72), 8, 0.06)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=87, location=(103,510,-67))
    orb = bpy.context.object
    orb.name = "Hope planet"
    orb.data.materials.append(planet)
    for face in orb.data.polygons:
        face.use_smooth = True
    for name, color, power, direction in (
        ("Amber sunrise", (1.0,0.66,0.39), 2.75, (-0.58,-0.65,-0.52)),
        ("Blue planet bounce", (0.39,0.63,1.0), 1.65, (0.52,0.3,0.76)),
        ("Cool camera fill", (0.62,0.78,1.0), 0.85, (0.1,0.85,-0.4)),
    ):
        light = bpy.data.lights.new(name, "SUN")
        light.color = color
        light.energy = power
        light.angle = 0.16
        obj = bpy.data.objects.new(name, light)
        bpy.context.collection.objects.link(obj)
        obj.rotation_euler = Vector(direction).to_track_quat("-Z","Y").to_euler()


def animate(scene, ship):
    # Fixed rigs and cuts. All cameras follow the same continuous world-space trajectory.
    cameras = []
    for start, end, offset, focal in SHOTS:
        camera_data = bpy.data.cameras.new(f"Camera {start:02}")
        camera_data.lens = focal
        camera_data.clip_end = 1400
        camera = bpy.data.objects.new(camera_data.name, camera_data)
        bpy.context.collection.objects.link(camera)
        camera.rotation_mode = "QUATERNION"
        marker = scene.timeline_markers.new(f"Cut {start:02}", frame=start*FPS+1)
        marker.camera = camera
        cameras.append((start, end, Vector(offset), camera))
    scene.camera = cameras[0][3]
    ship.rotation_mode = "QUATERNION"
    for frame in range(1, FPS*LENGTH+1):
        t = (frame-1)/FPS
        pos = route(t)
        velocity = route(t+0.06)-route(t-0.06)
        bank = -0.48 * math.tanh(velocity.x / 0.22)
        ship.location = pos
        ship.rotation_quaternion = velocity.to_track_quat("Y","Z") @ Quaternion((0,1,0),bank)
        ship.keyframe_insert("location",frame=frame)
        ship.keyframe_insert("rotation_quaternion",frame=frame)
        start,end,offset,camera = next(item for item in cameras if item[0] <= t < item[1])
        camera.location = camera_position(t, offset)
        aim = pos + Vector((0,4 if 16<=t<45 else 2,0.2))
        if t >= 59:
            u = (t-59)/16
            aim += Vector((u*5,u*18,0))
        camera.rotation_quaternion = (aim-camera.location).to_track_quat("-Z","Y")
        camera.keyframe_insert("location",frame=frame)
        camera.keyframe_insert("rotation_quaternion",frame=frame)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--preview-only",action="store_true")
    options = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    output = options.output.resolve()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Deep space")
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_end = LENGTH*FPS
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 8
    if hasattr(scene.render, "use_motion_blur"):
        scene.render.use_motion_blur = True
        scene.render.motion_blur_shutter = 0.35
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.35
    sky_and_lights()
    make_rocks()
    animate(scene, make_ship())
    scene.frame_set(20*FPS+1)
    scene.render.filepath = str(output / "slalom-preview.png")
    bpy.ops.render.render(write_still=True)
    scene.render.filepath = str(output / "frames-clear" / "frame-")
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "Hope Is Beyond - Flight 3D.blend"))
    if not options.preview_only:
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
