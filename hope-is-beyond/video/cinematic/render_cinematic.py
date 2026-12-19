"""Stage and render the cinematic cut of the Planetlight Blender scene."""

import argparse
import math
from pathlib import Path
import runpy
import sys
import time

import bpy
from mathutils import Vector

FPS = 24
DURATION = 75
# Interpolate camera offsets within each shot. Belt shots keep the same screen direction.
SHOTS = (
    (0, 9, (13,-23,8), (11,-19,5.5), 43, 4.5, 2),
    (9, 16, (-9,-9,2.4), (-8,-7,1.9), 37, 4, 1),
    (16, 22, (0.0,1.75,0.43), (0.3,1.78,0.43), 26, 6, 12),
    (22, 29, (4.3,-7.0,2.1), (2.0,-6.2,1.5), 35, 4, 2),
    (29, 37, (-5.0,-4.4,1.15), (-5.5,-6.7,2.0), 36, 4, 2),
    (37, 45, (0.4,-6.8,1.40), (-0.6,-7.4,1.85), 31, 4.5, 3),
    (45, 57, (-9.5,-12.3,3.8), (-7.5,-17.5,3.1), 35, 6, 6),
    (57, 75, (6,-18,4.2), (12,-30,7.3), 37, 8, 16),
)


def cameras(scene, route):
    """Stage camera movement around the existing continuous ship path."""
    for marker in list(scene.timeline_markers):
        scene.timeline_markers.remove(marker)
    ship = bpy.data.objects["Ship flight rig"]
    path = []
    for start, end, offset_a, offset_b, lens, aperture, lead in SHOTS:
        data = bpy.data.cameras.new(f"Cinematic camera {start:02}")
        data.lens = lens
        data.clip_start = 0.04
        data.clip_end = 1600
        data.dof.use_dof = True
        data.dof.aperture_fstop = aperture
        data.dof.aperture_blades = 7
        camera = bpy.data.objects.new(data.name, data)
        bpy.context.collection.objects.link(camera)
        camera.rotation_mode = "QUATERNION"
        marker = scene.timeline_markers.new(f"Cut {start:02}", frame=start*FPS+1)
        marker.camera = camera
        if start == 0:
            scene.camera = camera
        if start == 16:
            data.dof.focus_distance = 14
        else:
            data.dof.focus_object = ship

        for frame in range(start*FPS+1, end*FPS+1):
            t = (frame-1)/FPS
            fraction = (t-start)/(end-start)
            smooth = fraction*fraction*(3-2*fraction)
            offset = Vector(offset_a).lerp(Vector(offset_b), smooth)
            pos = route(t)
            chase = route(max(0, t - (0.17 if start == 16 else 0.46)))
            if start == 16:
                camera.location = pos + offset
                aim = route(t+1.10) + Vector((0,3,0.10))
                roll = 0.28 * math.tanh((route(t+0.09).x-route(t-0.09).x)/0.15)
            else:
                camera.location = Vector((chase.x, pos.y, chase.z)) + offset
                aim = pos + Vector((0,lead,0.14))
                roll = 0
            if start == 57:
                aim = pos + Vector((2.0+3.1*smooth, lead, -0.9*smooth))
            camera.rotation_quaternion = (aim-camera.location).to_track_quat("-Z", "Y")
            if roll:
                from mathutils import Quaternion
                camera.rotation_quaternion = camera.rotation_quaternion @ Quaternion((0,0,1), roll)
            camera.keyframe_insert("location", frame=frame)
            camera.keyframe_insert("rotation_quaternion", frame=frame)
            path.append(camera.location.copy())

    removed = 0
    for rock in [o for o in scene.objects if o.name.startswith(("Belt rock", "Avoidance rock"))]:
        margin = max(rock.dimensions)/2 + 0.65
        risk = any(
            abs(rock.location.y-pos.y) < margin and (rock.location-pos).length < margin
            for pos in path
        )
        if risk:
            rock.hide_render = True
            removed += 1
    print(f"Camera clearance: hid {removed} rocks crossing a camera position.", flush=True)


def lighting(scene):
    """Use a harder sun and material changes that catch light at different angles."""
    key = bpy.data.lights["Amber sunrise"]
    key.energy = 3.25
    key.color = (1.0,0.79,0.57)
    key.angle = 0.036
    key_object = bpy.data.objects["Amber sunrise"]
    key_object.rotation_euler = Vector((-0.71,-0.45,-0.54)).to_track_quat("-Z","Y").to_euler()
    sky = bpy.data.lights["Blue planet bounce"]
    sky.energy = 0.88
    sky.color = (0.52,0.70,1.0)
    sky.angle = 0.34
    bpy.data.lights["Cool camera fill"].energy = 0.70
    armor = bpy.data.materials["Weathered ceramic armor"]
    armor.node_tree.nodes.get("Bump").inputs["Distance"].default_value = 0.027
    armor.node_tree.nodes.get("Principled BSDF").inputs["Coat Weight"].default_value = 0.24
    armor.node_tree.nodes.get("Principled BSDF").inputs["Coat Roughness"].default_value = 0.37
    for name in ("Cold basalt", "Warm iron", "Slate"):
        rock = bpy.data.materials[name]
        rock.node_tree.nodes.get("Bump").inputs["Distance"].default_value = 0.075
        rock.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = 0.86
    bpy.data.materials["Blue-white stars"].node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"].default_value = 0.85

    world = scene.world
    nodes, links = world.node_tree.nodes, world.node_tree.links
    background = nodes.get("Background")
    coords = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.9
    noise.inputs["Detail"].default_value = 5.5
    noise.inputs["Roughness"].default_value = 0.68
    links.new(coords.outputs["Normal"], noise.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.39
    ramp.color_ramp.elements[0].color = (0.0035,0.0065,0.014,1)
    ramp.color_ramp.elements[1].position = 0.81
    ramp.color_ramp.elements[1].color = (0.020,0.033,0.059,1)
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], background.inputs["Color"])
    scene.view_settings.exposure = 0.43


def try_cycles(scene, output):
    """Measure two CUDA/OptiX path-traced test renders and retain a still."""
    try:
        preferences = bpy.context.preferences.addons["cycles"].preferences
        preferences.compute_device_type = "OPTIX"
        preferences.get_devices()
        gpu = [device for device in preferences.devices if device.type == "OPTIX"]
        if not gpu:
            return None
        for device in preferences.devices:
            device.use = device.type == "OPTIX"
        scene.render.engine = "CYCLES"
        scene.cycles.device = "GPU"
        scene.cycles.samples = 12
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 4
        scene.render.use_persistent_data = True
        scene.frame_set(31*FPS+1)
        scene.render.filepath = str(output / "lighting-cycles.png")
        bpy.ops.render.render(write_still=True)
        started = time.monotonic()
        scene.frame_set(31*FPS+2)
        bpy.ops.render.render()
        return time.monotonic() - started
    except (RuntimeError, TypeError, AttributeError, KeyError) as exc:
        print(f"OptiX test unavailable: {exc}", flush=True)
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    output = args.output.resolve()
    prior = output.parent / "planetlight"
    bpy.ops.wm.open_mainfile(filepath=str(prior / "Hope Is Beyond - Planetlight.blend"))
    scene = bpy.context.scene
    route = runpy.run_path(str(prior / "render_planetlight.py"))["route"]
    cameras(scene, route)
    lighting(scene)
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 536
    scene.render.resolution_percentage = 100
    scene.render.motion_blur_shutter = 0.36
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 16
    engine = scene.render.engine
    seconds = try_cycles(scene, output)
    if seconds is None or seconds > 0.36:
        scene.render.engine = engine
        scene.render.use_persistent_data = False
    print(f"Warm path-tracing test: {seconds}. Production engine: {scene.render.engine}.", flush=True)
    for t in (12, 19, 31, 68):
        scene.frame_set(t*FPS+1)
        scene.render.filepath = str(output / f"cinematic-preview-{t:02}.png")
        bpy.ops.render.render(write_still=True)
    scene.frame_set(1)
    scene.render.filepath = str(output / "frames" / "frame-")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "Hope Is Beyond - Cinematic.blend"))
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
