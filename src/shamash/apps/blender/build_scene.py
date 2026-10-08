"""Build blender/scene.blend from the scene.json `shamash map blender` wrote.

Runs inside Blender's own Python, never shamash's:

    blender -b --python-exit-code 1 -P blender/build_scene.py [-- --overwrite]

Without --python-exit-code 1 Blender exits 0 even when this script raises,
so a refusal would look like success.

Every number comes from scene.json -- positions, orientations, the star's
irradiance and angular size, exposure, and one pose per frame of the loop.
This script only turns them into objects and keys, so the physics stays in
shamash and naturedynamics.

A body's surface is a flat grey of its Bond albedo, with its exported
map.png, when there is one, laid over it by the PNG's alpha: whatever is not
painted yet reads as bare ground rather than as black. Each exported channel
then adds what it holds: height as bump, water as glossy lakes, night lights
as emission on the dark side, clouds as a shell just above the ground. A body
with an ocean is glossy wherever its height lies at sea level or below, which
includes everything not painted in height -- or all of it when height is not
exported. Blender's default UV sphere already maps an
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


def image(nodes, path, data=False):
    """An image texture node; channels that hold numbers rather than colour
    (height, masks) must not be decoded from sRGB."""
    node = nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.load(str((HERE / path).resolve()))
    if data:
        node.image.colorspace_settings.name = "Non-Color"
    return node


def mix(nodes, links, factor, a, b, data_type="FLOAT"):
    """A Mix node blending constants a -> b by a factor socket."""
    node = nodes.new("ShaderNodeMix")
    node.data_type = data_type
    node.inputs["A"].default_value = a
    node.inputs["B"].default_value = b
    links.new(factor, node.inputs["Factor"])
    return node


def wet(nodes, links, body, height):
    """A socket that is 1 where the ground is water, or None for none: below
    the body's sea level when it has an ocean, and wherever water is painted."""
    masks = []
    if body["ocean_below"] is not None:
        if height:
            below = nodes.new("ShaderNodeMath")
            below.operation = "LESS_THAN"
            below.inputs[1].default_value = body["ocean_below"]
            links.new(height.outputs["Color"], below.inputs[0])
            masks.append(below.outputs[0])
        else:
            everywhere = nodes.new("ShaderNodeValue")
            everywhere.outputs[0].default_value = 1.0
            masks.append(everywhere.outputs[0])
    if body["channels"]["water"]:
        masks.append(
            image(nodes, body["channels"]["water"], data=True).outputs["Alpha"]
        )
    if len(masks) < 2:
        return masks[0] if masks else None
    union = nodes.new("ShaderNodeMath")
    union.operation = "MAXIMUM"
    links.new(masks[0], union.inputs[0])
    links.new(masks[1], union.inputs[1])
    return union.outputs[0]


def surface(body, star):
    """The ground: albedo grey with the colour map over it by its alpha,
    then each exported channel. Returns the material and the nodes that read
    the star's direction, which are keyed per frame with the sun."""
    mat, nodes, links = material(body["id"])
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.1
    albedo = body["albedo"]
    grey = (albedo, albedo, albedo, 1.0)
    bsdf.inputs["Base Color"].default_value = grey
    channels = body["channels"]
    star_readers = []
    if body["texture"]:
        colour = image(nodes, body["texture"])
        over = mix(nodes, links, colour.outputs["Alpha"], grey, grey, "RGBA")
        links.new(colour.outputs["Color"], over.inputs["B"])
        links.new(over.outputs["Result"], bsdf.inputs["Base Color"])
    height = None
    if channels["height"]:
        # Grey 0-1 spans the elevation range; at true scale the span is a
        # fraction of a percent of the radius, and the bump reads its slopes.
        height = image(nodes, channels["height"], data=True)
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Distance"].default_value = body["relief"]
        links.new(height.outputs["Color"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    water = wet(nodes, links, body, height)
    if water:
        # Sea, and painted lakes: smooth enough to show the star's glint.
        rough = mix(nodes, links, water, 1.0, 0.05)
        links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
        shine = mix(nodes, links, water, 0.1, 0.5)
        links.new(shine.outputs["Result"], bsdf.inputs["Specular IOR Level"])
    if channels["night"]:
        # Painted colour, by its alpha, only where the star has set.
        lights = image(nodes, channels["night"])
        geometry = nodes.new("ShaderNodeNewGeometry")
        lit = nodes.new("ShaderNodeVectorMath")
        lit.operation = "DOT_PRODUCT"
        lit.inputs[1].default_value = star["direction"]
        links.new(geometry.outputs["Normal"], lit.inputs[0])
        night = nodes.new("ShaderNodeMapRange")
        night.inputs["From Min"].default_value = 0.05
        night.inputs["From Max"].default_value = -0.1
        links.new(lit.outputs["Value"], night.inputs["Value"])
        strength = nodes.new("ShaderNodeMath")
        strength.operation = "MULTIPLY"
        links.new(night.outputs["Result"], strength.inputs[0])
        links.new(lights.outputs["Alpha"], strength.inputs[1])
        scaled = nodes.new("ShaderNodeMath")
        scaled.operation = "MULTIPLY"
        scaled.inputs[1].default_value = body["night_emission"]
        links.new(strength.outputs[0], scaled.inputs[0])
        links.new(lights.outputs["Color"], bsdf.inputs["Emission Color"])
        links.new(scaled.outputs[0], bsdf.inputs["Emission Strength"])
        star_readers.append(lit)
    return mat, star_readers


def clouds(body):
    """A shell just above the ground holding the cloud channel: its painted
    colour where painted, transparent elsewhere."""
    shell = sphere(body["id"] + " clouds", body["clouds_radius"])
    mat, nodes, links = material(body["id"] + " clouds")
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 1.0
    cover = image(nodes, body["channels"]["clouds"])
    links.new(cover.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(cover.outputs["Alpha"], bsdf.inputs["Alpha"])
    # Blended, not dithered: Eevee's dithered shell left black speckle (its
    # shadow noise) over clouds and ground alike, at any sample count. At a
    # true-scale 10 km the shadow would fall almost under the cloud anyway.
    mat.surface_render_method = "BLENDED"
    mat.use_transparent_shadow = True
    shell.data.materials.append(mat)
    return shell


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
    return shell, lit


def keyed_rotations(rotations):
    """Quaternions, each on the same hemisphere as the one before: q and -q
    are the same rotation, and keying the other one sends the interpolation
    the long way round."""
    previous = None
    for rotation in rotations:
        if previous is not None:
            rotation.make_compatible(previous)
        previous = rotation
        yield rotation


def key_poses(obj, poses):
    obj.rotation_mode = "QUATERNION"
    rotations = keyed_rotations(Matrix(p["rotation"]).to_quaternion() for p in poses)
    for frame, (pose, rotation) in enumerate(zip(poses, rotations), start=1):
        obj.location = pose["location"]
        obj.rotation_quaternion = rotation
        obj.keyframe_insert("location", frame=frame)
        obj.keyframe_insert("rotation_quaternion", frame=frame)
    linear(obj)


def linear(animated):
    """Linear between keys: every frame is keyed from the exact solution,
    and Blender's default Bezier easing would bend the path between them.
    (The new-keyframe preference does not reach keys inserted from Python.)
    F-curves live in action layers since Blender 4.4."""
    data = animated.animation_data
    bag = data.action.layers[0].strips[0].channelbag(data.action_slot)
    for curve in bag.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"


def starlight(star, frames, day_sides):
    """The star as a sun lamp, its direction and irradiance keyed per frame,
    together with the star direction each atmosphere's day-side ramp reads."""
    sun = bpy.data.objects.new(star["name"], bpy.data.lights.new(star["name"], "SUN"))
    bpy.context.scene.collection.objects.link(sun)
    sun.data.angle = star["angle"]
    sun.data.color = star["color"]
    sun.rotation_mode = "QUATERNION"
    # A sun lamp shines along its local -z: point that away from the star.
    rotations = keyed_rotations(
        (-Vector(light["direction"])).to_track_quat("-Z", "Y") for light in frames
    )
    for frame, (light, rotation) in enumerate(zip(frames, rotations), start=1):
        sun.rotation_quaternion = rotation
        sun.keyframe_insert("rotation_quaternion", frame=frame)
        sun.data.energy = light["irradiance"]
        sun.data.keyframe_insert("energy", frame=frame)
        for lit in day_sides:
            lit.inputs[1].default_value = light["direction"]
            lit.inputs[1].keyframe_insert("default_value", frame=frame)
    for animated in [sun, sun.data] + [lit.id_data for lit in day_sides]:
        linear(animated)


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
        if spec.get("parent"):
            # In the body's own axes, so it turns with the body.
            cam.parent = bpy.data.objects[spec["parent"]]
            cam.matrix_basis = (
                Matrix.Translation(spec["location"]) @ Matrix(spec["rotation"]).to_4x4()
            )
        else:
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
    animation = data["animation"]
    scene = bpy.context.scene
    scene.render.fps = animation["fps"]
    scene.frame_start, scene.frame_end = 1, animation["frames"]
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = data["exposure"]

    day_sides = []
    for body in data["bodies"]:
        obj = sphere(body["id"], body["radius"])
        ground, star_readers = surface(body, data["star"])
        obj.data.materials.append(ground)
        day_sides += star_readers
        key_poses(obj, animation["bodies"][body["id"]])
        if body["channels"]["clouds"]:
            key_poses(clouds(body), animation["bodies"][body["id"]])
        if body["atmosphere"]:
            shell, lit = atmosphere(body, data["star"])
            shell.location = body["location"]
            day_sides.append(lit)
    starlight(data["star"], animation["star"], day_sides)
    starfield(data["starfield_emission"])
    scene.camera = cameras(data["cameras"], data["clip_end"])[0]
    scene.render.filepath = "//render_"
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET), relative_remap=True)
    print("wrote", TARGET)


arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
build("--overwrite" in arguments)
