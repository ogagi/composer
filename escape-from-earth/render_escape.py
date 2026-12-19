"""Render the Escape from Earth cinematic with procedural local assets."""

import math
from pathlib import Path
import random

import bpy
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parent
FPS = 24
DURATION = 60
EARTH_CENTER = Vector((0,-10,-236))
EARTH_RADIUS = 248
SHOTS = (
    (0, 10, (12,-23,5), (9,-18,4), 34, (0,1,-1.7)),
    (10, 19, (-8,-10,2.5), (-7,-8,1.8), 37, (0,0.7,-0.6)),
    (19, 30, (0.5,-9,2.5), (-2,-13,4.0), 28, (0,0.7,0.1)),
    (30, 43, (14,7,5), (18,13,6.7), 32, (-0.7,0,-0.5)),
    (43, 60, (19,28,6.2), (31,43,12), 23, (-0.5,-1,-0.3)),
)


def ramp(value):
    u = max(0, min(1, value))
    return u*u*(3-2*u)


def flight(t):
    """A powered ascent that eases into a fast departure."""
    nod = ramp((t-12)/27)
    return Vector((
        3.8 * math.sin(0.11*t) * (1-ramp((t-30)/22)),
        -27 + 2.1*t + 0.058*t*t,
        18 + 0.42*t + 148*nod + 0.85*max(t-39,0),
    ))


def camera_pose(t, shot):
    start, end, a, b, lens, look = shot
    progress = ramp((t-start)/(end-start))
    ship = flight(t)
    camera = ship + Vector(a).lerp(Vector(b),progress)
    aim = ship + Vector(look)
    if start >= 30:
        to_earth = (EARTH_CENTER-camera).normalized()
        to_ship = (aim-camera).normalized()
        rim_plane = (to_ship-to_earth*to_ship.dot(to_earth)).normalized()
        radius = math.asin(EARTH_RADIUS/(EARTH_CENTER-camera).length)
        limb = to_earth*math.cos(radius)+rim_plane*math.sin(radius)
        separation = max(to_ship.angle(limb),0.001)
        share = min(0.76, 0.225/separation) if start == 43 else min(0.45, 0.14/separation)
        aim = camera + 100*to_ship.lerp(limb,share).normalized()
    return camera, aim


def earth():
    """Create terrain, cloud cover, and lights on the night side."""
    planet = bpy.data.objects["Hope planet"]
    planet.name = "Earth"
    planet.location = EARTH_CENTER
    planet.scale = (EARTH_RADIUS/87,)*3
    planet.rotation_euler.z = 0.47
    mat = planet.active_material
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = 0.72
    for bump in [node for node in nodes if node.type == "BUMP"]:
        bump.inputs["Distance"].default_value = 0.075
    coords = nodes.new("ShaderNodeTexCoord")
    continents = nodes.new("ShaderNodeTexNoise")
    continents.inputs["Scale"].default_value = 3.3
    continents.inputs["Detail"].default_value = 5.6
    continents.inputs["Roughness"].default_value = 0.68
    continents.inputs["Distortion"].default_value = 0.7
    links.new(coords.outputs["Generated"], continents.inputs["Vector"])
    land = nodes.new("ShaderNodeValToRGB")
    gradient = land.color_ramp
    gradient.elements[0].position = 0.36
    gradient.elements[0].color = (0.005,0.025,0.09,1)
    gradient.elements[1].position = 0.77
    gradient.elements[1].color = (0.29,0.22,0.12,1)
    gradient.elements.new(0.49).color = (0.011,0.067,0.16,1)
    gradient.elements.new(0.515).color = (0.15,0.16,0.08,1)
    gradient.elements.new(0.59).color = (0.075,0.16,0.078,1)
    links.new(continents.outputs["Fac"], land.inputs[0])
    cloud_blend = shader.inputs["Base Color"].links[0].from_node
    links.new(land.outputs["Color"], cloud_blend.inputs[1])

    # Gate warm settlement lights by both terrain and the solar terminator.
    city = nodes.new("ShaderNodeTexVoronoi")
    city.inputs["Scale"].default_value = 355
    links.new(coords.outputs["Generated"], city.inputs["Vector"])
    islands = nodes.new("ShaderNodeMath")
    islands.operation = "LESS_THAN"
    islands.inputs[1].default_value = 0.092
    links.new(city.outputs["Distance"], islands.inputs[0])
    land_mask = nodes.new("ShaderNodeMath")
    land_mask.operation = "GREATER_THAN"
    land_mask.inputs[1].default_value = 0.528
    links.new(continents.outputs["Fac"], land_mask.inputs[0])
    geo = nodes.new("ShaderNodeNewGeometry")
    terminator = nodes.new("ShaderNodeVectorMath")
    terminator.operation = "DOT_PRODUCT"
    links.new(geo.outputs["Normal"], terminator.inputs[0])
    terminator.inputs[1].default_value = (0.75,0.32,0.57)
    night = nodes.new("ShaderNodeMath")
    night.operation = "LESS_THAN"
    night.inputs[1].default_value = 0.035
    links.new(terminator.outputs["Value"], night.inputs[0])

    def multiply(first, second):
        node = nodes.new("ShaderNodeMath")
        node.operation = "MULTIPLY"
        links.new(first, node.inputs[0])
        links.new(second, node.inputs[1])
        return node.outputs[0]

    glow = multiply(multiply(islands.outputs[0], land_mask.outputs[0]), night.outputs[0])
    rim = shader.inputs["Emission Strength"].links[0].from_socket
    warm = nodes.new("ShaderNodeMixRGB")
    warm.inputs[1].default_value = (0.075,0.30,0.63,1)
    warm.inputs[2].default_value = (1.0,0.37,0.09,1)
    links.new(glow, warm.inputs[0])
    links.new(warm.outputs[0], shader.inputs["Emission Color"])
    strength = nodes.new("ShaderNodeMath")
    strength.operation = "MULTIPLY_ADD"
    strength.inputs[1].default_value = 3.0
    links.new(glow,strength.inputs[0])
    links.new(rim,strength.inputs[2])
    links.new(strength.outputs[0],shader.inputs["Emission Strength"])


def deep_sky():
    """Add a spherical star field for the reverse camera angles."""
    collection = bpy.context.collection
    old_stars = bpy.data.objects["Star field"]
    old_stars.hide_render = True
    rng = random.Random(43172)
    verts, faces = [], []
    for _ in range(1900):
        z = rng.uniform(-1,1)
        phi = rng.uniform(0,math.tau)
        radius = math.sqrt(1-z*z)
        n = Vector((radius*math.cos(phi),radius*math.sin(phi),z))
        tangent = n.cross(Vector((0,0,1))).normalized()
        up = n.cross(tangent)
        size = rng.choices([0.22,0.37,0.64,0.93],[55,31,11,3])[0]
        point = n*1250
        i = len(verts)
        verts.extend([point-tangent*size-up*size,point+tangent*size-up*size,point+up*size])
        faces.append((i,i+1,i+2))
    mesh = bpy.data.meshes.new("Deep spherical star field")
    mesh.from_pydata(verts,[],faces)
    obj = bpy.data.objects.new(mesh.name,mesh)
    collection.objects.link(obj)
    mesh.materials.append(bpy.data.materials["Blue-white stars"])


def stage_dawn():
    """Place the sunrise on the apparent Earth limb during the final look back."""
    sun = bpy.data.objects["Dawn light on the horizon"]
    sun.animation_data_clear()
    sun.hide_render = False
    camera, aim = camera_pose(53,SHOTS[-1])
    earth_direction = (EARTH_CENTER-camera).normalized()
    view = (aim-camera).normalized()
    edge = (view-earth_direction*view.dot(earth_direction)).normalized()
    angle = math.asin(EARTH_RADIUS/(EARTH_CENTER-camera).length)+0.009
    direction = earth_direction*math.cos(angle)+edge*math.sin(angle)
    sun.location = camera + 1190*direction
    sun.scale = (1.55,)*3
    sun.hide_render = True
    sun.keyframe_insert("hide_render",frame=43*FPS)
    sun.hide_render = False
    sun.keyframe_insert("hide_render",frame=43*FPS+1)
    light = bpy.data.lights["Planetbreak amber rim"]
    light.animation_data_clear()
    light.color = (1,0.64,0.32)
    bpy.data.objects["Planetbreak amber rim"].rotation_euler = (-direction).to_track_quat("-Z","Y").to_euler()
    for second, power in ((0,0), (38,0), (46,1.5), (55,4.0), (60,3.1)):
        light.energy = power
        light.keyframe_insert("energy",frame=second*FPS+1)

    key = bpy.data.objects["Amber sunrise"]
    key.data.energy = 3.3
    key.data.color = (1,0.79,0.55)
    key.rotation_euler = Vector((-0.75,-0.32,-0.57)).to_track_quat("-Z","Y").to_euler()
    bpy.data.lights["Cool camera fill"].energy = 0.64
    bpy.data.lights["Blue planet bounce"].energy = 0.56


def animate(scene):
    """Bake ship, engine, and camera movement at the final frame rate."""
    ship = bpy.data.objects["Ship flight rig"]
    ship.animation_data_clear()
    jets = [obj for obj in ship.children if obj.name.startswith("Ion exhaust core")]
    for jet in jets:
        jet.animation_data_clear()
    for marker in list(scene.timeline_markers):
        scene.timeline_markers.remove(marker)
    for frame in range(1, FPS*DURATION+1):
        t = (frame-1)/FPS
        here = flight(t)
        velocity = flight(t+0.07)-flight(t-0.07)
        bank = 0.07*math.sin(0.29*t) + 0.14*math.exp(-((t-24)/8)**2)
        ship.location = here
        ship.rotation_quaternion = velocity.to_track_quat("Y","Z") @ Quaternion((0,1,0),bank)
        ship.keyframe_insert("location",frame=frame)
        ship.keyframe_insert("rotation_quaternion",frame=frame)
        throttle = min(1,velocity.length/1.4)
        for jet in jets:
            jet.scale.y = 0.31 + 1.03*throttle + 0.032*math.sin(51*t)
            jet.keyframe_insert("scale",index=1,frame=frame)
    for shot in SHOTS:
        start, end, _, _, lens, _ = shot
        data = bpy.data.cameras.new(f"Departure camera {start:02}")
        data.lens = lens
        data.clip_start = 0.1
        data.clip_end = 2600
        data.dof.use_dof = True
        data.dof.focus_object = ship
        data.dof.aperture_fstop = 7 if start >= 30 else 4.5
        camera = bpy.data.objects.new(data.name,data)
        bpy.context.collection.objects.link(camera)
        camera.rotation_mode = "QUATERNION"
        scene.timeline_markers.new(f"Departure cut {start:02}",frame=start*FPS+1).camera = camera
        for frame in range(start*FPS+1,end*FPS+1):
            t = (frame-1)/FPS
            pos, aim = camera_pose(t,shot)
            if (pos-EARTH_CENTER).length <= EARTH_RADIUS + 3:
                raise RuntimeError(f"Camera penetrates Earth at frame {frame}.")
            camera.location = pos
            camera.rotation_quaternion = (aim-pos).to_track_quat("-Z","Y")
            camera.keyframe_insert("location",frame=frame)
            camera.keyframe_insert("rotation_quaternion",frame=frame)


def main():
    source = ROOT.parent / "hope-is-beyond" / "video" / "cinematic" / "Hope Is Beyond - Cinematic.blend"
    bpy.ops.wm.open_mainfile(filepath=str(source))
    scene = bpy.context.scene
    for obj in scene.objects:
        if obj.name.startswith(("Belt rock","Avoidance rock")):
            obj.hide_render = True
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 536
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = DURATION*FPS
    scene.view_settings.exposure = 0.5
    earth()
    deep_sky()
    stage_dawn()
    animate(scene)
    for t in (5, 25, 51):
        scene.frame_set(t*FPS+1)
        scene.render.filepath = str(ROOT/f"preview-{t:02}.png")
        bpy.ops.render.render(write_still=True)
    scene.frame_set(1)
    scene.render.filepath = str(ROOT/"frames"/"frame-")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/"Escape from Earth.blend"))
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()

