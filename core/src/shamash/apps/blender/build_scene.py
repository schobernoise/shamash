import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
TARGET = HERE / "scene.blend"

GIANT_RING = (0.807, 0.434, 0.069)
ROCKY_RING = (0.584, 0.558, 0.503)
ZONE = (0.227, 0.352, 0.109)
FROST = (0.069, 0.238, 0.539)
BELT = (0.392, 0.309, 0.212)
LABEL = (0.8, 0.79, 0.76)
RING_GLOW = 1.5
BELT_STONES = 600


def material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    return mat, mat.node_tree.nodes, mat.node_tree.links


def place(scene, name, data):
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    return obj


def sphere(scene, name, radius, segments=256):
    mesh = bpy.data.meshes.new(name)
    shape = bmesh.new()
    shape.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(
        shape,
        u_segments=segments,
        v_segments=segments // 2,
        radius=radius,
        calc_uvs=True,
    )
    shape.to_mesh(mesh)
    shape.free()
    mesh.shade_smooth()
    return place(scene, name, mesh)


def image(nodes, path, data=False):
    node = nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.load(str((HERE / path).resolve()), check_existing=True)
    if data:
        node.image.colorspace_settings.name = "Non-Color"
    return node


def mix(nodes, links, factor, a, b, data_type="FLOAT"):
    node = nodes.new("ShaderNodeMix")
    node.data_type = data_type
    node.inputs["A"].default_value = a
    node.inputs["B"].default_value = b
    if factor is not None:
        links.new(factor, node.inputs["Factor"])
    return node


def wet(nodes, links, body, height):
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


def surface(body, star, name):
    mat, nodes, links = material(name)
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
        height = image(nodes, channels["height"], data=True)
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Distance"].default_value = body["relief"]
        links.new(height.outputs["Color"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    water = wet(nodes, links, body, height)
    if water:
        rough = mix(nodes, links, water, 1.0, 0.05)
        links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
        shine = mix(nodes, links, water, 0.1, 0.5)
        links.new(shine.outputs["Result"], bsdf.inputs["Specular IOR Level"])
    if channels["night"]:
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


def clouds(scene, body, name):
    shell = sphere(scene, name + " clouds", body["clouds_radius"])
    mat, nodes, links = material(name + " clouds")
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 1.0
    cover = image(nodes, body["channels"]["clouds"])
    links.new(cover.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(cover.outputs["Alpha"], bsdf.inputs["Alpha"])
    mat.surface_render_method = "BLENDED"
    mat.use_transparent_shadow = True
    shell.data.materials.append(mat)
    return shell


def atmosphere(scene, body, star, name):
    shell = sphere(scene, name + " atmosphere", body["atmosphere"]["radius"])
    mat, nodes, links = material(name + " atmosphere")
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
    previous = None
    for rotation in rotations:
        if previous is not None:
            rotation.make_compatible(previous)
        previous = rotation
        yield rotation


def key_poses(obj, poses, frames):
    obj.rotation_mode = "QUATERNION"
    rotations = keyed_rotations(Matrix(p["rotation"]).to_quaternion() for p in poses)
    for frame, pose, rotation in zip(frames, poses, rotations):
        obj.location = pose["location"]
        obj.rotation_quaternion = rotation
        obj.keyframe_insert("location", frame=frame)
        obj.keyframe_insert("rotation_quaternion", frame=frame)
    linear(obj)


def linear(animated):
    data = animated.animation_data
    bag = data.action.layers[0].strips[0].channelbag(data.action_slot)
    for curve in bag.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"


def starlight(scene, star, lights, day_sides, frames, name, lit=None, tints=None):
    sun = place(scene, name, bpy.data.lights.new(name, "SUN"))
    sun.data.angle = star["angle"]
    sun.data.color = star["color"]
    sun.rotation_mode = "QUATERNION"
    if lit is not None:
        receivers = bpy.data.collections.new(name + " lights")
        for obj in lit:
            receivers.objects.link(obj)
        sun.light_linking.receiver_collection = receivers
        sun.data.use_shadow = tints is None
    for frame, tint in zip(frames, tints or []):
        sun.data.color = [c * t for c, t in zip(star["color"], tint)]
        sun.data.keyframe_insert("color", frame=frame)
    rotations = keyed_rotations(
        (-Vector(light["direction"])).to_track_quat("-Z", "Y") for light in lights
    )
    for frame, light, rotation in zip(frames, lights, rotations):
        sun.rotation_quaternion = rotation
        sun.keyframe_insert("rotation_quaternion", frame=frame)
        sun.data.energy = light["irradiance"]
        sun.data.keyframe_insert("energy", frame=frame)
        for lit in day_sides:
            lit.inputs[1].default_value = light["direction"]
            lit.inputs[1].keyframe_insert("default_value", frame=frame)
    for animated in [sun, sun.data] + [lit.id_data for lit in day_sides]:
        linear(animated)


def starfield(name, emission, air=None):
    world = bpy.data.worlds.new(name)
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
    world.sun_threshold = 0.0
    if air is None:
        return world, None
    view = nodes.new("ShaderNodeTexCoord").outputs["Generated"]
    dim(
        nodes,
        links,
        nodes["Background"].inputs["Color"],
        transmitted(nodes, links, air, view),
    )
    sky = sky_light(nodes, links, air["sky"], view, "ShaderNodeBackground")
    both = nodes.new("ShaderNodeAddShader")
    links.new(nodes["Background"].outputs[0], both.inputs[0])
    links.new(sky.outputs[0], both.inputs[1])
    links.new(both.outputs[0], nodes["World Output"].inputs["Surface"])
    return world, sky


def transmitted(nodes, links, air, view):
    altitude = nodes.new("ShaderNodeSeparateXYZ")
    links.new(view, altitude.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    elements = ramp.color_ramp.elements
    (low, at_horizon), (high, at_zenith) = air["view"][0], air["view"][-1]
    elements[0].position, elements[0].color = low, (*at_horizon, 1.0)
    elements[1].position, elements[1].color = high, (*at_zenith, 1.0)
    for position, rgb in air["view"][1:-1]:
        elements.new(position).color = (*rgb, 1.0)
    links.new(altitude.outputs["Z"], ramp.inputs["Fac"])
    return ramp.outputs["Color"]


def dim(nodes, links, socket, factor):
    product = nodes.new("ShaderNodeVectorMath")
    product.operation = "MULTIPLY"
    if socket.links:
        links.new(socket.links[0].from_socket, product.inputs[0])
    else:
        product.inputs[0].default_value = socket.default_value[:3]
    links.new(factor, product.inputs[1])
    links.new(product.outputs[0], socket)


def sky_light(nodes, links, spec, view, kind):
    texture = nodes.new("ShaderNodeTexSky")
    texture.sky_type = "MULTIPLE_SCATTERING"
    texture.sun_disc = False
    for density in ("air_density", "aerosol_density", "ozone_density"):
        setattr(texture, density, spec["air_density"])
    links.new(view, texture.inputs["Vector"])
    tint = nodes.new("ShaderNodeVectorMath")
    tint.operation = "MULTIPLY"
    tint.inputs[1].default_value = spec["tint"]
    links.new(texture.outputs["Color"], tint.inputs[0])
    light = nodes.new(kind)
    light.inputs["Strength"].default_value = spec["strength"]
    links.new(tint.outputs[0], light.inputs["Color"])
    light["sky"] = texture.name
    return light


def through_air(mat, air, solid):
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    incoming = nodes.new("ShaderNodeNewGeometry")
    view = nodes.new("ShaderNodeVectorMath")
    view.operation = "SCALE"
    view.inputs["Scale"].default_value = -1.0
    links.new(incoming.outputs["Incoming"], view.inputs[0])
    factor = transmitted(nodes, links, air, view.outputs[0])
    for node in list(nodes):
        for name in COLOURS.get(node.type, ()):
            dim(nodes, links, node.inputs[name], factor)
    if not solid:
        return None
    surface_ = nodes["Material Output"].inputs["Surface"]
    seen = surface_.links[0].from_socket
    sky = sky_light(nodes, links, air["sky"], view.outputs[0], "ShaderNodeEmission")
    both = nodes.new("ShaderNodeAddShader")
    links.new(seen, both.inputs[0])
    links.new(sky.outputs[0], both.inputs[1])
    links.new(both.outputs[0], surface_)
    return sky


COLOURS = {"BSDF_PRINCIPLED": ("Base Color", "Emission Color"), "EMISSION": ("Color",)}


def key_skies(skies, keys, frames):
    textures = [sky.id_data.nodes[sky["sky"]] for sky in skies]
    for frame, key in zip(frames, keys):
        for texture in textures:
            texture.sun_elevation, texture.sun_rotation = key["sky"]
            texture.keyframe_insert("sun_elevation", frame=frame)
            texture.keyframe_insert("sun_rotation", frame=frame)
    for tree in {texture.id_data for texture in textures}:
        linear(tree)


def cameras(scene, specs, clip_end):
    made = []
    for spec in specs:
        cam = place(scene, spec["name"], bpy.data.cameras.new(spec["name"]))
        cam.data.lens = spec["lens"]
        cam.data.clip_start = 0.001
        cam.data.clip_end = clip_end
        if spec.get("parent"):
            cam.parent = bpy.data.objects[spec["parent"]]
            cam.matrix_basis = (
                Matrix.Translation(spec["location"]) @ Matrix(spec["rotation"]).to_4x4()
            )
        else:
            cam.location = spec["location"]
            cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Z").to_euler()
        made.append(cam)
    return made


def configure(scene, frames, fps, exposure, output):
    scene.render.fps = fps
    scene.frame_start, scene.frame_end = 1, frames
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = exposure
    scene.render.filepath = output


def populate(scene, data, bodies, poses, frames, suffix):
    day_sides, solids, shells = [], [], []
    for body in bodies:
        name = body["id"] + suffix
        obj = sphere(scene, name, body["radius"])
        ground_material, readers = surface(body, data["star"], name)
        obj.data.materials.append(ground_material)
        day_sides += readers
        solids.append(obj)
        key_poses(obj, poses[body["id"]], frames)
        if body["channels"]["clouds"]:
            shells.append(clouds(scene, body, name))
            key_poses(shells[-1], poses[body["id"]], frames)
        if body["atmosphere"]:
            shell, lit = atmosphere(scene, body, data["star"], name)
            key_poses(shell, poses[body["id"]], frames)
            day_sides.append(lit)
            shells.append(shell)
    return day_sides, solids, shells


def ground(scene, body, star, spec, name):
    mesh = bpy.data.meshes.new(name)
    shape = bmesh.new()
    uv = shape.loops.layers.uv.new("UVMap")
    bmesh.ops.create_circle(shape, cap_ends=True, segments=128, radius=spec["radius"])
    shape.normal_update()
    if any(face.normal.z < 0 for face in shape.faces):
        bmesh.ops.reverse_faces(shape, faces=shape.faces[:])
    for face in shape.faces:
        for loop in face.loops:
            loop[uv].uv = spec["uv"]
    shape.to_mesh(mesh)
    shape.free()
    disc = place(scene, name, mesh)
    disc.location = (0.0, 0.0, spec["level"])
    material_, readers = surface(body, star, name)
    mesh.materials.append(material_)
    return disc, readers


def star_disc(scene, star, spec, lights, frames, name):
    disc = sphere(scene, name, spec["radius"], segments=32)
    mat, nodes, links = material(name)
    nodes.remove(nodes["Principled BSDF"])
    glow = nodes.new("ShaderNodeEmission")
    glow.inputs["Color"].default_value = (*star["color"], 1.0)
    glow.inputs["Strength"].default_value = spec["radiance"]
    links.new(glow.outputs[0], nodes["Material Output"].inputs["Surface"])
    disc.data.materials.append(mat)
    disc.visible_shadow = False
    for frame, light in zip(frames, lights):
        disc.location = [spec["distance"] * c for c in light["direction"]]
        disc.keyframe_insert("location", frame=frame)
    linear(disc)
    return disc


def scaled(body, scale):
    shrunk = dict(body, radius=body["radius"] * scale, relief=body["relief"] * scale)
    shrunk["clouds_radius"] = body["clouds_radius"] * scale
    if body["atmosphere"]:
        shrunk["atmosphere"] = dict(
            body["atmosphere"], radius=body["atmosphere"]["radius"] * scale
        )
    return shrunk


def observer(data, spec):
    scene = bpy.data.scenes.new(spec["name"])
    configure(
        scene,
        spec["frames"],
        data["animation"]["fps"],
        data["exposure"],
        "//render_{}_".format(spec["body"]),
    )
    keys = spec["keys"]
    frames = [1 + k * spec["key_every"] for k in range(len(keys))]
    suffix = " ({})".format(spec["name"])
    others = [
        scaled(body, spec["scale"])
        for body in data["bodies"]
        if body["id"] != spec["body"]
    ]
    poses = {b["id"]: [key["bodies"][b["id"]] for key in keys] for b in others}
    day_sides, solids, shells = populate(scene, data, others, poses, frames, suffix)
    own = next(body for body in data["bodies"] if body["id"] == spec["body"])
    floor, readers = ground(
        scene, own, data["star"], spec["ground"], own["id"] + suffix
    )
    day_sides += readers
    lights = [key["star"] for key in keys]
    star = data["star"]
    name = star["name"] + suffix
    solids.append(
        star_disc(scene, star, spec["star_disc"], lights, frames, name + " disc")
    )
    air = spec["air"]
    scene.world, sky = starfield("sky" + suffix, data["starfield_emission"], air)
    if air is None:
        starlight(scene, star, lights, day_sides, frames, name)
    else:
        skies = [sky] + [
            through_air(obj.active_material, air, solid=obj in solids)
            for obj in solids + shells
        ]
        key_skies([s for s in skies if s is not None], keys, frames)
        starlight(scene, star, lights, day_sides, frames, name, lit=solids + shells)
        starlight(
            scene,
            star,
            lights,
            [],
            frames,
            name + " through the air",
            lit=[floor],
            tints=[key["ground_light"] for key in keys],
        )
    camera = place(
        scene, "observer" + suffix, bpy.data.cameras.new("observer" + suffix)
    )
    camera.data.lens = spec["camera"]["lens"]
    camera.data.clip_start = spec["camera"]["clip_start"]
    camera.data.clip_end = spec["camera"]["clip_end"]
    camera.matrix_basis = Matrix(spec["camera"]["rotation"]).to_4x4()
    scene.camera = camera


def glowing(name, colour, strength, alpha=1.0):
    mat, nodes, links = material(name)
    nodes.remove(nodes["Principled BSDF"])
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (*colour, 1.0)
    emission.inputs["Strength"].default_value = strength
    shader = emission.outputs[0]
    if alpha < 1.0:
        mix = nodes.new("ShaderNodeMixShader")
        mix.inputs["Fac"].default_value = alpha
        links.new(nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
        links.new(shader, mix.inputs[2])
        shader = mix.outputs[0]
    links.new(shader, nodes["Material Output"].inputs["Surface"])
    return mat


def ring(scene, name, splines, mat, bevel, cyclic):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = bevel
    for points in splines:
        spline = curve.splines.new("POLY")
        spline.points.add(len(points) - 1)
        for point, (x, y, z) in zip(spline.points, points):
            point.co = (x, y, z, 1.0)
        spline.use_cyclic_u = cyclic
    curve.materials.append(mat)
    return place(scene, name, curve)


def circle(radius, start=0.0, end=2 * math.pi, points=256):
    step = (end - start) / points
    return [
        (radius * math.cos(start + k * step), radius * math.sin(start + k * step), 0.0)
        for k in range(points)
    ]


def annulus(scene, name, inner, outer, mat, segments=256):
    shape = bmesh.new()
    rings = [
        [shape.verts.new(point) for point in circle(radius, points=segments)]
        for radius in (inner, outer)
    ]
    for k in range(segments):
        j = (k + 1) % segments
        shape.faces.new((rings[0][k], rings[0][j], rings[1][j], rings[1][k]))
    mesh = bpy.data.meshes.new(name)
    shape.to_mesh(mesh)
    shape.free()
    mesh.materials.append(mat)
    return place(scene, name, mesh)


def belt(scene, name, band, mat, stone):
    rng = random.Random(name)
    shape = bmesh.new()
    for _ in range(BELT_STONES):
        radius, angle = rng.uniform(*band), rng.uniform(0.0, 2 * math.pi)
        at = (
            radius * math.cos(angle),
            radius * math.sin(angle),
            rng.gauss(0.0, 0.01 * radius),
        )
        bmesh.ops.create_icosphere(
            shape, subdivisions=1, radius=stone, matrix=Matrix.Translation(at)
        )
    mesh = bpy.data.meshes.new(name)
    shape.to_mesh(mesh)
    shape.free()
    mesh.materials.append(mat)
    return place(scene, name, mesh)


def label(scene, name, text, parent, lift, size, camera, mat):
    font = bpy.data.curves.new(name, "FONT")
    font.body = text
    font.size = size
    font.align_x = "CENTER"
    font.materials.append(mat)
    obj = place(scene, name, font)
    obj.parent = parent
    obj.location = (0.0, 0.0, lift)
    facing = obj.constraints.new("TRACK_TO")
    facing.target = camera
    facing.track_axis = "TRACK_Z"
    facing.up_axis = "UP_Y"
    return obj


def planet_surface(planet):
    mat, nodes, links = material(planet["id"])
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Base Color"].default_value = (*[planet["albedo"]] * 3, 1.0)
    if planet["texture"]:
        links.new(
            image(nodes, planet["texture"]).outputs["Color"],
            bsdf.inputs["Base Color"],
        )
    return mat


def system(scene, spec):
    frames = list(range(1, spec["frames"] + 1))
    configure(
        scene, spec["frames"], spec["fps"], 0.0, "//render_{}_".format(spec["id"])
    )
    camera = cameras(scene, [spec["camera"]], spec["camera"]["clip_end"])[0]
    scene.camera = camera
    star = spec["star"]
    disc = sphere(scene, spec["id"], star["radius"], segments=64)
    disc.data.materials.append(glowing(spec["id"], star["color"], star["glow"]))
    disc.visible_shadow = False
    lamp = place(
        scene,
        spec["id"] + " light",
        bpy.data.lights.new(spec["id"] + " light", "POINT"),
    )
    lamp.data.energy = star["energy"]
    lamp.data.color = star["color"]
    lamp.data.shadow_soft_size = star["radius"]
    reach = spec["camera"]["clip_end"] / 24
    rings = {
        True: glowing(spec["id"] + " giant orbit", GIANT_RING, RING_GLOW),
        False: glowing(spec["id"] + " orbit", ROCKY_RING, RING_GLOW),
    }
    text = glowing(spec["id"] + " label", LABEL, 1.0)
    for planet in spec["planets"]:
        body = sphere(scene, planet["id"], planet["radius"], segments=64)
        body.data.materials.append(planet_surface(planet))
        for frame, location in zip(frames, planet["poses"]):
            body.location = location
            body.keyframe_insert("location", frame=frame)
        if len(frames) > 1:
            linear(body)
        ring(
            scene,
            planet["id"] + " orbit",
            [planet["orbit"]],
            rings[planet["giant"]],
            0.0012 * reach,
            True,
        )
        label(
            scene,
            planet["id"] + " label",
            planet["label"],
            body,
            planet["radius"] + 0.02 * reach,
            0.022 * reach,
            camera,
            text,
        )
    annulus(
        scene,
        spec["id"] + " habitable zone",
        *spec["zone"],
        glowing(spec["id"] + " habitable zone", ZONE, 1.0, alpha=0.18),
    )
    dashes = [
        circle(
            spec["frost_line"], 2 * math.pi * k / 72, 2 * math.pi * (k + 0.5) / 72, 8
        )
        for k in range(72)
    ]
    ring(
        scene,
        spec["id"] + " frost line",
        dashes,
        glowing(spec["id"] + " frost line", FROST, RING_GLOW),
        0.001 * reach,
        False,
    )
    for name, band in zip(("asteroid belt", "kuiper belt"), spec["belts"]):
        belt(
            scene,
            "{} {}".format(spec["id"], name),
            band,
            glowing(spec["id"] + " " + name, BELT, 0.6),
            0.0025 * reach,
        )
    scene.world, _ = starfield("space " + spec["id"], spec["starfield_emission"])
    return scene


def build(overwrite):
    if TARGET.exists() and not overwrite:
        raise RuntimeError(
            "would overwrite {}; pass -- --overwrite, or delete it".format(TARGET)
        )
    data = json.loads((HERE / "scene.json").read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    unused = [bpy.context.scene]

    def new_scene(name):
        scene = unused.pop() if unused else bpy.data.scenes.new(name)
        scene.name = name
        return scene

    for spec in data["systems"]:
        system(new_scene(spec["scene"]), spec)
    if "animation" in data:
        orbit_scenes(data, new_scene("orbit"))
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET), relative_remap=True)
    print("wrote", TARGET)


def orbit_scenes(data, orbit):
    animation = data["animation"]
    configure(
        orbit, animation["frames"], animation["fps"], data["exposure"], "//render_"
    )
    frames = list(range(1, animation["frames"] + 1))
    day_sides, _, _ = populate(
        orbit, data, data["bodies"], animation["bodies"], frames, ""
    )
    starlight(
        orbit, data["star"], animation["star"], day_sides, frames, data["star"]["name"]
    )
    orbit.world, _ = starfield("space", data["starfield_emission"])
    orbit.camera = cameras(orbit, data["cameras"], data["clip_end"])[0]
    for spec in data["observers"]:
        observer(data, spec)


arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
build("--overwrite" in arguments)
