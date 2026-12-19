"""Build and render the animated asteroid crossing in Blender."""

import argparse
import math
from pathlib import Path
import random
import sys

import bpy
from mathutils import Quaternion, Vector
from mathutils.noise import noise, noise_vector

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


THROTTLE = (
    (0, 2.7), (6, 2.7), (15, 6.3), (17, 6.3), (22, 3.5),
    (28, 4.5), (34, 3.4), (41, 4.4), (46, 5.4), (58, 9.4), (75, 9.4),
)


def forward(t):
    """Integrate the cosine-eased throttle curve with continuous speed."""
    if t <= 0:
        return t * THROTTLE[0][1]
    distance = 0.0
    for (start, slow), (end, fast) in zip(THROTTLE, THROTTLE[1:]):
        time = min(t, end) - start
        delta = fast - slow
        duration = end - start
        distance += (slow + delta / 2) * time - delta * duration * math.sin(math.pi * time / duration) / (2 * math.pi)
        if t <= end:
            return distance
    return distance + (t - THROTTLE[-1][0]) * THROTTLE[-1][1]


def route(t):
    x = sum(amount * math.exp(-((t - when) / 1.5) ** 2) for when, amount in DODGES)
    return Vector((x, forward(t), 0.45 * math.sin(0.53 * t)))


def camera_position(t, offset):
    """Sample the same continuous tracking path used for the cameras."""
    pos = route(t)
    follow = route(max(t - 0.38, 0))
    camera = Vector((follow.x, route(max(t - 0.32, 0)).y + 1.15, follow.z)) + Vector(offset)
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
    texture.inputs["Detail"].default_value = 6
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
    fine = nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = scale * 8
    fine.inputs["Detail"].default_value = 3.2
    grit = nodes.new("ShaderNodeMixRGB")
    grit.inputs[0].default_value = 0.38
    links.new(texture.outputs["Fac"], grit.inputs[1])
    links.new(fine.outputs["Fac"], grit.inputs[2])
    links.new(grit.outputs[0], bump.inputs["Height"])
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
    hull = textured("Weathered ceramic armor", (0.15, 0.18, 0.21), (0.46, 0.52, 0.54), 18, 0.16)
    hull_shader = hull.node_tree.nodes.get("Principled BSDF")
    hull_shader.inputs["Metallic"].default_value = 0.53
    hull_shader.inputs["Roughness"].default_value = 0.32
    alloy = material("Brushed titanium", (0.21, 0.24, 0.28), 0.72, 0.29)
    glass = material("Polarized canopy", (0.012, 0.034, 0.05), 0.52, 0.12)
    white = material("Power core", (0.63, 0.88, 1.0), glow=13)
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
        return part

    def panel(name, cx, cy, width, length, z, thickness, mat):
        return wedge(
            name,
            [(cx-width/2,cy-length/2),(cx+width/2,cy-length/2),
             (cx+width/2,cy+length/2),(cx-width/2,cy+length/2)],
            z, z+thickness, mat,
        )

    wedge("Main wedge hull", [(-1.25,-1.2),(1.25,-1.2),(1.05,0.15),(0,1.75),(-1.05,0.15)], -0.23, 0.24, hull)
    wedge("Swept wings", [(-2,-0.95),(2,-0.95),(1.52,-0.20),(0,0.75),(-1.52,-0.20)], -0.16, -0.03, dark)
    wedge("Canopy", [(-0.38,0.05),(0.38,0.05),(0.26,0.90),(0,1.15),(-0.26,0.9)], 0.24, 0.53, glass)
    panel("Dorsal spine", 0, -0.62, 0.45, 0.84, 0.24, 0.12, alloy)
    panel("Canopy brace", 0, 0.34, 0.065, 0.55, 0.53, 0.025, alloy)
    for side in (-1, 1):
        x = side * 0.76
        panel("Leading hull plate", x, -0.36, 0.33, 1.16, 0.241, 0.035, hull)
        panel("Wing root plate", side*1.19, -0.57, 0.26, 0.55, -0.025, 0.065, alloy)
        panel("Wing tip stripe", side*1.63, -0.64, 0.13, 0.24, -0.029, 0.024, bronze)
        for row in range(5):
            panel("Heat exchanger fin", side*0.91, -0.78+row*0.099, 0.25, 0.044, 0.28, 0.036, dark)
        for row in range(3):
            panel("Aft radiator grille", side*0.34, -1.20, 0.31, 0.055, -0.12+row*0.105, 0.027, alloy)

    exhaust = []
    for x in (-0.83, 0.83):
        wedge("Engine armor", [(x-0.21,-1.50),(x+0.21,-1.50),(x+0.25,-0.45),(x-0.25,-0.45)], -0.25, 0.22, bronze)
        for radius, depth, y, mat in (
            (0.235,0.17,-1.54,alloy), (0.197,0.13,-1.64,dark),
            (0.154,0.06,-1.715,cyan), (0.080,0.035,-1.755,white),
        ):
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=radius, depth=depth,
                                                location=(x,y,-0.025), rotation=(math.pi/2,0,0))
            ring = bpy.context.object
            ring.parent = root
            ring.data.materials.append(mat)
            bevel = ring.modifiers.new("Turned metal edge", "BEVEL")
            bevel.width = 0.017
            bevel.segments = 3
        # Taper the blue-white core into the nozzle using a longitudinal gradient.
        verts = [(x + radius * math.cos(i*math.tau/24), y, -0.025 + radius*math.sin(i*math.tau/24))
                 for y, radius in ((0,0.090),(-0.20,0.071),(-0.55,0.042),(-1.0,0.006))
                 for i in range(24)]
        faces = [(24*j+i,24*j+(i+1)%24,24*(j+1)+(i+1)%24,24*(j+1)+i)
                 for j in range(3) for i in range(24)]
        jet = mesh_object("Ion exhaust core", verts, faces, cyan)
        jet.parent = root
        jet.location.y = -1.77
        exhaust.append(jet)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.065, location=(0,1.22,0.26))
    lamp = bpy.context.object
    lamp.data.materials.append(amber)
    lamp.parent = root
    return root, exhaust


def make_rocks():
    mats = [
        textured("Cold basalt", (0.045,0.065,0.091), (0.34,0.41,0.47), 5, 0.35),
        textured("Warm iron", (0.070,0.052,0.046), (0.39,0.29,0.22), 5, 0.38),
        textured("Slate", (0.040,0.057,0.067), (0.28,0.33,0.36), 6, 0.34),
    ]
    shapes = []
    for i in range(14):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1)
        crater_axes = [
            (Vector(tuple(RANDOM.uniform(-1,1) for _ in range(3))).normalized(),
             RANDOM.uniform(0.16,0.39), RANDOM.uniform(0.06,0.15))
            for _ in range(7)
        ]
        template = bpy.context.object
        for vertex in template.data.vertices:
            at = vertex.co.copy()
            offset = Vector((2.1*i,4.2,9.3))
            radius = 1 + 0.34*noise(at*2.4+offset) + 0.13*noise(at*7.2-offset) + 0.06*noise(at*19+offset)
            for axis, width, depth in crater_axes:
                distance = (at-axis).length / width
                radius += depth * (0.40*math.exp(-((distance-0.89)/0.19)**2) - math.exp(-(distance/0.59)**2))
            vertex.co = (at.x*radius*(0.83+0.024*i), at.y*radius*(1.06-0.02*i), at.z*radius*(0.71+0.032*i))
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
        margin = 1.55 * radius + 1.5
        return all(
            abs(pos.y - center.y) >= margin
            or (pos - center).length > margin
            for pos in camera_path
        )

    ship_path = [route(sample / 8) for sample in range(-8, 601)]
    positions = []
    for i in range(420):
        y = RANDOM.uniform(-12, forward(44) + 7)
        x = RANDOM.uniform(-27, 27)
        z = RANDOM.uniform(-17, 17)
        radius = RANDOM.uniform(0.35, 2.6) if forward(16) < y < forward(44) else RANDOM.uniform(1.8, 6.0)
        center = Vector((x, y, z))
        margin = radius * 1.55 + 4.0
        close_to_ship = any(abs(pos.y-y) < margin and (center-pos).length < margin for pos in ship_path)
        touches_rock = any((center-other).length < radius+size for _, other, size in positions)
        if not close_to_ship and not touches_rock and camera_clear(center, radius):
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
    nodes, links = planet.node_tree.nodes, planet.node_tree.links
    shader = nodes.get("Principled BSDF")
    albedo = shader.inputs["Base Color"].links[0].from_socket
    clouds = nodes.new("ShaderNodeTexNoise")
    clouds.inputs["Scale"].default_value = 5.7
    clouds.inputs["Detail"].default_value = 8
    clouds.inputs["Roughness"].default_value = 0.65
    clouds.inputs["Distortion"].default_value = 1.9
    coverage = nodes.new("ShaderNodeValToRGB")
    coverage.color_ramp.elements[0].position = 0.47
    coverage.color_ramp.elements[1].position = 0.66
    links.new(clouds.outputs["Fac"], coverage.inputs[0])
    tint = nodes.new("ShaderNodeMixRGB")
    links.new(coverage.outputs["Color"], tint.inputs[0])
    links.new(albedo, tint.inputs[1])
    tint.inputs[2].default_value = (0.79, 0.84, 0.89, 1)
    links.new(tint.outputs[0], shader.inputs["Base Color"])
    rim = nodes.new("ShaderNodeLayerWeight")
    falloff = nodes.new("ShaderNodeValToRGB")
    falloff.color_ramp.elements[0].position = 0.77
    falloff.color_ramp.elements[1].position = 0.998
    links.new(rim.outputs["Facing"], falloff.inputs[0])
    shader.inputs["Emission Color"].default_value = (0.07, 0.30, 0.63, 1)
    links.new(falloff.outputs["Color"], shader.inputs["Emission Strength"])
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=87, location=(103,558,-56))
    orb = bpy.context.object
    orb.name = "Hope planet"
    orb.data.materials.append(planet)
    for face in orb.data.polygons:
        face.use_smooth = True
    sun_mat = material("Dawn beyond the planet", (1.0,0.65,0.22), glow=38)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=2.7, location=(48,749,-17))
    sun = bpy.context.object
    sun.name = "Dawn light on the horizon"
    sun.data.materials.append(sun_mat)
    sun.hide_render = True
    sun.keyframe_insert("hide_render", frame=1)
    sun.keyframe_insert("hide_render", frame=45*FPS)
    sun.hide_render = False
    sun.keyframe_insert("hide_render", frame=45*FPS+1)

    for name, color, power, direction in (
        ("Amber sunrise", (1.0,0.66,0.39), 2.75, (-0.58,-0.65,-0.52)),
        ("Blue planet bounce", (0.39,0.63,1.0), 1.65, (0.52,0.3,0.76)),
        ("Cool camera fill", (0.62,0.78,1.0), 0.60, (0.1,0.85,-0.4)),
        ("Planetbreak amber rim", (1.0,0.63,0.26), 0, (0.035,-1,0.08)),
    ):
        light = bpy.data.lights.new(name, "SUN")
        light.color = color
        light.energy = power
        light.angle = 0.16
        obj = bpy.data.objects.new(name, light)
        bpy.context.collection.objects.link(obj)
        obj.rotation_euler = Vector(direction).to_track_quat("-Z","Y").to_euler()
        if name == "Planetbreak amber rim":
            for second, energy in ((0,0), (44,0), (48,1.7), (58,4.2), (75,4.2)):
                light.energy = energy
                light.keyframe_insert("energy", frame=second*FPS+1)


def animate(scene, ship, exhaust):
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
        throttle = max(0, min(1, ((velocity.y / 0.12)-2.7)/6.7))
        for jet in exhaust:
            jet.scale.y = 0.20 + 0.79*throttle + 0.045*math.sin(54*t)
            jet.keyframe_insert("scale", index=1, frame=frame)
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
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_end = LENGTH*FPS
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 12
    if hasattr(scene.render, "use_motion_blur"):
        scene.render.use_motion_blur = True
        scene.render.motion_blur_shutter = 0.40
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.35
    sky_and_lights()
    make_rocks()
    animate(scene, *make_ship())
    composite = bpy.data.node_groups.new("Optical bloom", "CompositorNodeTree")
    scene.compositing_node_group = composite
    composite.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers = composite.nodes.new("CompositorNodeRLayers")
    glare = composite.nodes.new("CompositorNodeGlare")
    glare_type = glare.inputs.get("Type")
    if glare_type is not None:
        try:
            glare_type.default_value = "Fog Glow"
        except (TypeError, ValueError):
            pass
    result = composite.nodes.new("NodeGroupOutput")
    composite.links.new(layers.outputs["Image"], glare.inputs["Image"])
    composite.links.new(glare.outputs["Image"], result.inputs["Image"])
    for second in (20, 68):
        scene.frame_set(second*FPS+1)
        scene.render.filepath = str(output / f"preview-{second:02}.png")
        bpy.ops.render.render(write_still=True)
    scene.render.filepath = str(output / "frames" / "frame-")
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "Hope Is Beyond - Planetlight.blend"))
    if not options.preview_only:
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()


