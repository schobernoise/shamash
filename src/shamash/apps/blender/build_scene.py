"""Build blender/scene.blend from the scene.json `shamash map blender` wrote.

Runs inside Blender's own Python, never shamash's:

    blender -b --python-exit-code 1 -P blender/build_scene.py [-- --overwrite]

Without --python-exit-code 1 Blender exits 0 even when this script raises,
so a refusal would look like success.

Every number comes from scene.json -- positions, orientations, the star's
irradiance and angular size, exposure, and one pose per frame of the loop.
This script only turns them into objects and keys, so the physics stays in
shamash and naturedynamics.

The .blend holds one scene for the orbit loop and one per observer: someone
standing on a body, watching one of its days. Observer scenes are
topocentric -- the observer at the origin, x east, y north, z up -- with
their own copies of the other bodies, the star and every keyed material,
because their clock is the body's day rather than the loop. Their own body
is a flat ground disc under their feet, shaded with its surface material at
the spot they stand on; the sky is Blender's, scaled to the star.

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

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
TARGET = HERE / "scene.blend"


def material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    return mat, mat.node_tree.nodes, mat.node_tree.links


def place(scene, name, data):
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    return obj


def sphere(scene, name, radius, segments=256):
    """A UV sphere linked into `scene`. Built with bmesh rather than the
    operator, which only reaches the context scene; its vertices and UVs
    are the operator's (checked), and so map an equirectangular image the
    shamash way."""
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
    """An image texture node; channels that hold numbers rather than colour
    (height, masks) must not be decoded from sRGB."""
    node = nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.load(str((HERE / path).resolve()), check_existing=True)
    if data:
        node.image.colorspace_settings.name = "Non-Color"
    return node


def mix(nodes, links, factor, a, b, data_type="FLOAT"):
    """A Mix node blending constants a -> b by a factor socket, if given."""
    node = nodes.new("ShaderNodeMix")
    node.data_type = data_type
    node.inputs["A"].default_value = a
    node.inputs["B"].default_value = b
    if factor is not None:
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


def surface(body, star, name):
    """The ground: albedo grey with the colour map over it by its alpha,
    then each exported channel. Returns the material and the nodes that read
    the star's direction, which are keyed per frame with the sun."""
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


def clouds(scene, body, name):
    """A shell just above the ground holding the cloud channel: its painted
    colour where painted, transparent elsewhere."""
    shell = sphere(scene, name + " clouds", body["clouds_radius"])
    mat, nodes, links = material(name + " clouds")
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


def atmosphere(scene, body, star, name):
    """A thin shell glowing at the limb on the day side, tinted by the sky
    colour: Facing^6 picks the limb, a ramp over dot(normal, star) fades it
    across the terminator. It must not cast shadows onto the planet."""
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
    """Quaternions, each on the same hemisphere as the one before: q and -q
    are the same rotation, and keying the other one sends the interpolation
    the long way round."""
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
    """Linear between keys: every frame is keyed from the exact solution,
    and Blender's default Bezier easing would bend the path between them.
    (The new-keyframe preference does not reach keys inserted from Python.)
    F-curves live in action layers since Blender 4.4."""
    data = animated.animation_data
    bag = data.action.layers[0].strips[0].channelbag(data.action_slot)
    for curve in bag.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"


def starlight(scene, star, lights, day_sides, frames, name, lit=None, tints=None):
    """The star as a sun lamp, its direction and irradiance keyed per frame,
    together with the star direction each atmosphere's day-side ramp reads.
    Given `lit`, it lights only those objects (light linking); given
    `tints`, its colour is keyed through them, one per frame."""
    sun = place(scene, name, bpy.data.lights.new(name, "SUN"))
    sun.data.angle = star["angle"]
    sun.data.color = star["color"]
    sun.rotation_mode = "QUATERNION"
    if lit is not None:
        receivers = bpy.data.collections.new(name + " lights")
        for obj in lit:
            receivers.objects.link(obj)
        sun.light_linking.receiver_collection = receivers
        # Nothing in the sky shades the flat ground: only the lamp on the
        # sky objects keeps shadows (Eevee's shadow pool overflowed with two).
        sun.data.use_shadow = tints is None
    for frame, tint in zip(frames, tints or []):
        sun.data.color = [c * t for c, t in zip(star["color"], tint)]
        sun.data.keyframe_insert("color", frame=frame)
    # A sun lamp shines along its local -z: point that away from the star.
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
    """The stars as a world, behind everything; seen through the observer's
    air when there is one: dimmed towards the horizon, the sky in front."""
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
    world.sun_threshold = 0.0  # no sun extracted from it: the lamp is the light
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
    """A colour socket: the fraction of light from the view direction that
    crosses the air, looked up by its sin(altitude) in the table shamash
    tabulated (below the horizon, the horizon's)."""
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
    """Multiply what feeds a colour socket by a colour socket."""
    product = nodes.new("ShaderNodeVectorMath")
    product.operation = "MULTIPLY"
    if socket.links:
        links.new(socket.links[0].from_socket, product.inputs[0])
    else:
        product.inputs[0].default_value = socket.default_value[:3]
    links.new(factor, product.inputs[1])
    links.new(product.outputs[0], socket)


def sky_light(nodes, links, spec, view, kind):
    """Blender's multiple-scattering sky towards `view`, as a Background
    (world) or Emission (in front of a body) node: scaled to the star's
    irradiance, tinted by its colour, its sun keyed by `key_skies`. No sun
    disc: the star disc object is the only visible star."""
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
    """A material of something beyond the observer's air, seen through it:
    its colours dimmed by the transmission towards it, and for a solid body
    the sky added in front -- skylight is scattered between the eye and the
    body, which is why a daytime moon is pale, not dark. A transparent shell
    gets only the dimming: its body behind it adds the sky once."""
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


#: The colour inputs light leaves a surface through, per node type.
COLOURS = {"BSDF_PRINCIPLED": ("Base Color", "Emission Color"), "EMISSION": ("Color",)}


def key_skies(skies, keys, frames):
    """Key the sun of every sky texture to the star's elevation and compass
    azimuth, which is how the texture measures them."""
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


def configure(scene, frames, fps, exposure, output):
    scene.render.fps = fps
    scene.frame_start, scene.frame_end = 1, frames
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = exposure
    scene.render.filepath = output


def populate(scene, data, bodies, poses, frames, suffix):
    """Bodies with their clouds and atmospheres, keyed at `frames` from
    `poses` ({id: one pose per frame}). Returns the nodes that read the
    star's direction, for `starlight` to key, the bodies, and the shells
    around them."""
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
    """The observer's own body: a flat disc under their feet, shaded with
    the body's surface material at the spot they stand on -- every UV of the
    disc is that one point, so it is their ground's colour, and glossy if
    they stand at sea."""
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
    """The star itself, seen: an emissive sphere of its angular size and
    radiance E over its solid angle, kept along the star's direction. The
    lamp lights the scene; this is only what the eye sees of the star."""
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
    """A body shrunk about the observer, sizes in step with its distance."""
    shrunk = dict(body, radius=body["radius"] * scale, relief=body["relief"] * scale)
    shrunk["clouds_radius"] = body["clouds_radius"] * scale
    if body["atmosphere"]:
        shrunk["atmosphere"] = dict(
            body["atmosphere"], radius=body["atmosphere"]["radius"] * scale
        )
    return shrunk


def observer(data, spec):
    """A scene of its own for someone standing on a body: topocentric, over
    one of the body's days, with copies of everything it shows."""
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
        # What lights the sky is the star as it is in space; what lights the
        # ground is what of it crosses the air.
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


def build(overwrite):
    if TARGET.exists() and not overwrite:
        raise RuntimeError(
            "would overwrite {}; pass -- --overwrite, or delete it".format(TARGET)
        )
    data = json.loads((HERE / "scene.json").read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    animation = data["animation"]
    orbit = bpy.context.scene
    orbit.name = "orbit"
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
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET), relative_remap=True)
    print("wrote", TARGET)


arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
build("--overwrite" in arguments)
