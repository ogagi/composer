"""Render two path-traced reference shots with only procedural project assets."""

from pathlib import Path
import math

import bpy

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / "cinematic" / "Hope Is Beyond - Cinematic.blend"
RANGES = ((697, 840), (1561, 1704))


def metal(name, color, roughness):
    """Build a lightly weathered conductive surface."""
    mat = bpy.data.materials.new(name)
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = 0.82
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    coords = nodes.new("ShaderNodeTexCoord")
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 140
    grain.inputs["Detail"].default_value = 2.5
    links.new(coords.outputs["Object"], grain.inputs["Vector"])
    scale = nodes.new("ShaderNodeMapRange")
    scale.inputs["To Min"].default_value = roughness - 0.07
    scale.inputs["To Max"].default_value = roughness + 0.07
    links.new(grain.outputs["Fac"], scale.inputs["Value"])
    links.new(scale.outputs["Result"], shader.inputs["Roughness"])
    return mat


def refine_ship():
    """Add functional surface detail to the existing flight rig."""
    ship = bpy.data.objects["Ship flight rig"]
    titanium = metal("Machined fastener alloy", (0.29,0.32,0.34), 0.29)
    dark = metal("Oxidized exhaust liner", (0.085,0.087,0.089), 0.41)
    copper = metal("Heat-treated copper feed lines", (0.36,0.24,0.14), 0.34)

    def nozzle_ring(name, x, y, radius, thickness, mat):
        bpy.ops.mesh.primitive_torus_add(
            major_segments=40, minor_segments=8, major_radius=radius, minor_radius=thickness,
            location=(x,y,-0.025), rotation=(math.pi/2,0,0),
        )
        obj = bpy.context.object
        obj.name = name
        obj.parent = ship
        obj.data.materials.append(mat)
        for face in obj.data.polygons:
            face.use_smooth = True

    for side in (-1,1):
        x = side * 0.83
        nozzle_ring("Nozzle lip",x,-1.724,0.184,0.018,titanium)
        nozzle_ring("Heated outer collar",x,-1.602,0.215,0.020,copper)
        nozzle_ring("Recessed liner",x,-1.743,0.158,0.011,dark)
        for offset in (0.0,0.068,0.135):
            curve = bpy.data.curves.new("Engine feed tube", "CURVE")
            curve.dimensions = "3D"
            curve.bevel_depth = 0.012
            curve.bevel_resolution = 2
            spline = curve.splines.new("BEZIER")
            spline.bezier_points.add(3)
            for point, co in zip(spline.bezier_points, (
                (side*(0.41+offset),-0.03,0.266),
                (side*(0.49+offset),-0.40,0.266),
                (side*(0.71+offset),-0.71,0.266),
                (side*(0.73+offset),-1.17,0.256),
            )):
                point.co = co
                point.handle_left_type = point.handle_right_type = "AUTO"
            tube = bpy.data.objects.new("Engine feed tube",curve)
            bpy.context.collection.objects.link(tube)
            tube.parent = ship
            curve.materials.append(copper)

    # One mesh holds the fastener heads so the flight rig stays lightweight.
    verts, faces = [], []
    for side in (-1,1):
        for y in (-1.00,-0.82,-0.64,-0.46,-0.28,-0.10,0.08):
            for x,z in ((side*1.03,0.248),(side*0.39,0.253)):
                start = len(verts)
                for h, radius in ((0,0.019),(0.013,0.014)):
                    for i in range(6):
                        theta = math.tau*i/6
                        verts.append((x+radius*math.cos(theta),y+radius*math.sin(theta),z+h))
                faces.append(tuple(start+6+i for i in range(6)))
                faces.extend((start+i,start+(i+1)%6,start+6+(i+1)%6,start+6+i) for i in range(6))
    mesh = bpy.data.meshes.new("Hull panel fasteners")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = ship
    mesh.materials.append(titanium)


def refine_rocks():
    """Layer fracture relief and small cavities over the sculpted crater fields."""
    for palette in ("Cold basalt","Warm iron","Slate"):
        mat = bpy.data.materials[palette]
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        shader = nodes.get("Principled BSDF")
        large = nodes.get("Bump")
        large.inputs["Strength"].default_value = 0.52
        coords = nodes.new("ShaderNodeTexCoord")
        seeds = nodes.new("ShaderNodeTexVoronoi")
        seeds.feature = "DISTANCE_TO_EDGE"
        seeds.inputs["Scale"].default_value = 28
        links.new(coords.outputs["Generated"], seeds.inputs["Vector"])
        fracture = nodes.new("ShaderNodeValToRGB")
        fracture.color_ramp.elements[0].position = 0.015
        fracture.color_ramp.elements[1].position = 0.13
        links.new(seeds.outputs["Distance"], fracture.inputs[0])
        chips = nodes.new("ShaderNodeBump")
        chips.inputs["Strength"].default_value = 0.27
        chips.inputs["Distance"].default_value = 0.026
        links.new(fracture.outputs["Color"], chips.inputs["Height"])
        links.new(large.outputs["Normal"], chips.inputs["Normal"])
        links.new(chips.outputs["Normal"], shader.inputs["Normal"])


def configure_cycles(scene):
    """Use GPU path tracing while preserving the source camera and lighting."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    if not any(device.type == "OPTIX" for device in prefs.devices):
        raise RuntimeError("No OptiX device available.")
    for device in prefs.devices:
        device.use = device.type == "OPTIX"
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.075
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 12


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    scene = bpy.context.scene
    refine_ship()
    refine_rocks()
    configure_cycles(scene)
    scene.frame_set(745)
    scene.render.filepath = str(ROOT / "frames" / "frame-")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "Hope Is Beyond - Cycles Proof.blend"))
    for first, last in RANGES:
        scene.frame_start = first
        scene.frame_end = last
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
