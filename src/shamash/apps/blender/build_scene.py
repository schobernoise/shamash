"""Build blender/scene.blend from the scene.json `shamash map blender` wrote.

Runs inside Blender's own Python, never shamash's:

    blender -b --python-exit-code 1 -P blender/build_scene.py [-- --overwrite]

Without --python-exit-code 1 Blender exits 0 even when this script raises,
so a refusal would look like success.

Every number comes from scene.json -- positions, orientations, the star's
irradiance and angular size, exposure. This script only turns them into
objects, so the physics stays in shamash and naturedynamics.

A body's surface is a flat grey of its Bond albedo, with its exported
map.png, when there is one, laid over it by the PNG's alpha: whatever is not
painted yet reads as bare ground rather than as black. Blender's default UV sphere already maps an
equirectangular image the way shamash draws it: lon 0 on local +x, 90°E on
+y, north on +z, the seam at lon 180.
"""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
TARGET = HERE / "scene.blend"


def material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    return mat, mat.node_tree.nodes, mat.node_tree.links


def sphere(name, radius):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=128, radius=radius)
    bpy.ops.object.shade_smooth()
    obj = bpy.context.object
    obj.name = name
    return obj


def surface(body):
    mat, nodes, links = material(body["id"])
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.1
    albedo = body["albedo"]
    bsdf.inputs["Base Color"].default_value = (albedo, albedo, albedo, 1.0)
    if body["texture"]:
        texture = nodes.new("ShaderNodeTexImage")
        texture.image = bpy.data.images.load(str((HERE / body["texture"]).resolve()))
        over = nodes.new("ShaderNodeMix")
        over.data_type = "RGBA"
        over.inputs["A"].default_value = (albedo, albedo, albedo, 1.0)
        links.new(texture.outputs["Alpha"], over.inputs["Factor"])
        links.new(texture.outputs["Color"], over.inputs["B"])
        links.new(over.outputs["Result"], bsdf.inputs["Base Color"])
    return mat


def atmosphere(body, star):
    """A thin shell glowing at the limb on the day side, tinted by the sky
    colour: Facing^6 picks the limb, a ramp over dot(normal, star) fades it
    across the terminator. It must not cast shadows onto the planet."""
    shell = sphere(body["id"] + " atmosphere", body["atmosphere"]["radius"])
    mat, nodes, links = material(body["id"] + " atmosphere")
    nodes.remove(nodes["Principled BSDF"])
    rim = nodes.new("ShaderNodeLayerWeight")
    rim.inputs["Blend"].default_value = 0.5
    sharpen = nodes.new("ShaderNodeMath")
    sharpen.operation = "POWER"
    sharpen.inputs[1].default_value = 6.0
    links.new(rim.outputs["Facing"], sharpen.inputs[0])
    geometry = nodes.new("ShaderNodeNewGeometry")
    lit = nodes.new("ShaderNodeVectorMath")
    lit.operation = "DOT_PRODUCT"
    lit.inputs[1].default_value = star["direction"]
    links.new(geometry.outputs["Normal"], lit.inputs[0])
    day = nodes.new("ShaderNodeMapRange")
    day.inputs["From Min"].default_value = -0.25
    day.inputs["From Max"].default_value = 0.3
    links.new(lit.outputs["Value"], day.inputs["Value"])
    glow = nodes.new("ShaderNodeMath")
    glow.operation = "MULTIPLY"
    links.new(sharpen.outputs[0], glow.inputs[0])
    links.new(day.outputs["Result"], glow.inputs[1])
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (*body["atmosphere"]["color"], 1.0)
    emission.inputs["Strength"].default_value = body["atmosphere"]["emission"]
    mix = nodes.new("ShaderNodeMixShader")
    transparent = nodes.new("ShaderNodeBsdfTransparent")
    links.new(glow.outputs[0], mix.inputs["Fac"])
    links.new(transparent.outputs[0], mix.inputs[1])
    links.new(emission.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes["Material Output"].inputs["Surface"])
    mat.surface_render_method = "BLENDED"
    shell.data.materials.append(mat)
    shell.visible_shadow = False
    return shell


def place(obj, body):
    world = Matrix(body["rotation"]).to_4x4()
    world.translation = Vector(body["location"])
    obj.matrix_world = world


def starlight(star):
    sun = bpy.data.objects.new(star["name"], bpy.data.lights.new(star["name"], "SUN"))
    bpy.context.scene.collection.objects.link(sun)
    sun.data.energy = star["irradiance"]
    sun.data.angle = star["angle"]
    sun.data.color = star["color"]
    # A sun lamp shines along its local -z: point that away from the star.
    sun.rotation_euler = (-Vector(star["direction"])).to_track_quat("-Z", "Y").to_euler()


def starfield(emission):
    world = bpy.data.worlds.new("space")
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    cells = nodes.new("ShaderNodeTexVoronoi")
    cells.inputs["Scale"].default_value = 400
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = 0.04
    ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    links.new(cells.outputs["Distance"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], nodes["Background"].inputs["Color"])
    nodes["Background"].inputs["Strength"].default_value = emission


def cameras(specs, clip_end):
    made = []
    for spec in specs:
        cam = bpy.data.objects.new(spec["name"], bpy.data.cameras.new(spec["name"]))
        bpy.context.scene.collection.objects.link(cam)
        cam.data.lens = spec["lens"]
        cam.data.clip_start = 0.001
        cam.data.clip_end = clip_end
        cam.location = spec["location"]
        cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Z").to_euler()
        made.append(cam)
    return made


def build(overwrite):
    if TARGET.exists() and not overwrite:
        raise RuntimeError(
            "would overwrite {}; pass -- --overwrite, or delete it".format(TARGET)
        )
    data = json.loads((HERE / "scene.json").read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = data["exposure"]

    for body in data["bodies"]:
        obj = sphere(body["id"], body["radius"])
        obj.data.materials.append(surface(body))
        place(obj, body)
        if body["atmosphere"]:
            atmosphere(body, data["star"]).location = body["location"]
    starlight(data["star"])
    starfield(data["starfield_emission"])
    scene.camera = cameras(data["cameras"], data["clip_end"])[0]
    scene.render.filepath = "//render_"
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET), relative_remap=True)
    print("wrote", TARGET)


arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
build("--overwrite" in arguments)
