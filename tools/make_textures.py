"""Blender script: "photographs" small patches of ground from above and saves them as seamless textures.

Run from the project root (Blender 4.2). Names at the end are optional; without them it makes all:
    blender -b --factory-startup --python tools/make_textures.py -- assets/textures grass sand

Every texture is a pair: name.jpg is the color, name_bumps.jpg shows which way the surface leans.
"""
import random
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy

folder, *wanted = sys.argv[sys.argv.index("--") + 1:]
OUT = Path(folder).resolve()
SIZE = 1024  # pixels
rng = random.Random(5)


def reset(top: float) -> None:
    """Start an empty scene with a camera that looks straight down at a 1x1 square."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 92
    camera = bpy.data.cameras.new("camera")
    camera.type, camera.ortho_scale = "ORTHO", 1.0
    holder = bpy.data.objects.new("camera", camera)
    holder.location = (0.5, 0.5, top)
    scene.collection.objects.link(holder)
    scene.camera = holder
    # Even light from the whole sky: the game adds the sun itself.
    scene.world = bpy.data.worlds.new("sky")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)


def add_mesh(name, vertices, faces, colors) -> None:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    layer = mesh.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
    for i, tint in enumerate(colors):
        layer.data[i].color = (*tint, 1)
    mesh.shade_smooth()
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))


def make_material(is_bumps: bool):
    material = bpy.data.materials.new("material")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    if is_bumps:
        # Store the direction of the surface as a color: 0.5 means flat.
        geometry = nodes.new("ShaderNodeNewGeometry")
        scale = nodes.new("ShaderNodeVectorMath")
        scale.operation = "MULTIPLY_ADD"
        scale.inputs[1].default_value = scale.inputs[2].default_value = (0.5, 0.5, 0.5)
        glow = nodes.new("ShaderNodeEmission")
        links.new(geometry.outputs["Normal"], scale.inputs[0])
        links.new(scale.outputs[0], glow.inputs[0])
        links.new(glow.outputs[0], output.inputs[0])
    else:
        tint = nodes.new("ShaderNodeVertexColor")
        tint.layer_name = "tint"
        surface = nodes.new("ShaderNodeBsdfDiffuse")
        links.new(tint.outputs[0], surface.inputs[0])
        links.new(surface.outputs[0], output.inputs[0])
    return material


def photograph(name: str) -> None:
    scene = bpy.context.scene
    for suffix, is_bumps in (("", False), ("_bumps", True)):
        material = make_material(is_bumps)
        for item in scene.objects:
            if item.type == "MESH":
                item.data.materials.clear()
                item.data.materials.append(material)
        scene.view_settings.view_transform = "Raw" if is_bumps else "Standard"
        scene.render.filepath = str(OUT / f"{name}{suffix}.jpg")
        bpy.ops.render.render(write_still=True)
        print("TEXTURE", name + suffix, flush=True)


def repeated(x: float, y: float, reach: float):
    """The same place on the neighboring squares, so the texture has no seams when repeated."""
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if -reach < x + dx < 1 + reach and -reach < y + dy < 1 + reach:
                yield x + dx, y + dy


def make_hills(strength: float, waves: int, fewest: int, most: int):
    """A random bumpy surface that repeats after 1. Returns a function (x, y) -> height.

    fewest and most say how many hills fit side by side.
    """
    parts = []
    for _ in range(waves):
        size = 0
        while not fewest <= size <= most:
            fx, fy = rng.randint(-most, most), rng.randint(-most, most)
            size = (fx * fx + fy * fy) ** 0.5
        parts.append((2 * pi * fx, 2 * pi * fy, rng.uniform(0, 2 * pi), strength / size))
    return lambda x, y: sum(a * sin(fx * x + fy * y + p) for fx, fy, p, a in parts)


def add_sheet(height, tint, points: int = 400) -> None:
    vertices, faces, colors = [], [], []
    for i in range(points + 1):
        for j in range(points + 1):
            x, y = j / points * 1.1 - 0.05, i / points * 1.1 - 0.05
            z = height(x, y)
            vertices.append((x, y, z))
            colors.append(tint(x, y, z))
    row = points + 1
    for i in range(points):
        for j in range(points):
            a = i * row + j
            faces.append((a, a + 1, a + row + 1, a + row))
    add_mesh("sheet", vertices, faces, colors)


def mix(a, b, t):
    t = min(max(t, 0), 1)
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def add_pebbles(count: int, sizes: tuple[float, float], tints, ground, flat: float = 0.6) -> None:
    vertices, faces, colors = [], [], []
    rings, sides = 5, 9
    for _ in range(count):
        size = sizes[0] + (sizes[1] - sizes[0]) * rng.random() ** 3
        x, y = rng.random(), rng.random()
        z = ground(x, y)
        tint = mix(*rng.choice(tints), rng.random())
        turn, long = rng.uniform(0, pi), rng.uniform(0.65, 1.0)
        shape = [[rng.uniform(0.85, 1.12) for _ in range(sides)] for _ in range(rings)]
        for px, py in repeated(x, y, size * 1.5):
            first = len(vertices)
            for i in range(rings):
                up = pi / 2 * i / (rings - 1)
                for j in range(sides):
                    around = 2 * pi * j / sides
                    r = size * cos(up) * shape[i][j]
                    a, b = cos(around) * r, sin(around) * r * long
                    vertices.append((
                        px + a * cos(turn) - b * sin(turn), py + a * sin(turn) + b * cos(turn),
                        z + sin(up) * size * flat,
                    ))
                    colors.append(tint)
            for i in range(rings - 1):
                for j in range(sides):
                    a, b = first + i * sides + j, first + i * sides + (j + 1) % sides
                    faces.append((a, b, b + sides, a + sides))
    add_mesh("pebbles", vertices, faces, colors)


def add_blades(count: int, lengths, widths, tints, lean=(0.5, 1.2)) -> None:
    """Curved blades of grass growing from the ground."""
    vertices, faces, colors = [], [], []
    joints = 5
    for _ in range(count):
        x, y = rng.random(), rng.random()
        length, width = rng.uniform(*lengths), rng.uniform(*widths)
        way, start, bend = rng.uniform(0, 2 * pi), rng.uniform(0.0, 0.5), rng.uniform(*lean)
        root, tip = rng.choice(tints)
        fade = rng.uniform(0.7, 1.2)
        points, r, z = [], 0.0, 0.0
        for i in range(joints):
            points.append((r, z))
            angle = start + bend * i / (joints - 1)
            r += sin(angle) * length / (joints - 1)
            z += cos(angle) * length / (joints - 1)
        for px, py in repeated(x, y, length):
            first = len(vertices)
            for i, (r, z) in enumerate(points):
                half = width * (1 - (i / (joints - 1)) ** 2) + 0.0002
                tint = tuple(c * fade for c in mix(root, tip, i / (joints - 1)))
                for side in (-1, 1):
                    vertices.append((
                        px + cos(way) * r - sin(way) * half * side,
                        py + sin(way) * r + cos(way) * half * side, z,
                    ))
                    colors.append(tint)
            for i in range(joints - 1):
                a = first + i * 2
                faces.append((a, a + 1, a + 3, a + 2))
    add_mesh("blades", vertices, faces, colors)


def make_grass() -> None:
    reset(1.0)
    hills = make_hills(0.01, 12, 1, 5)
    add_sheet(hills, lambda x, y, z: mix((0.05, 0.036, 0.02), (0.11, 0.08, 0.045), 0.5 + z * 40), 150)
    green = ((0.035, 0.06, 0.012), (0.19, 0.26, 0.055))
    fresh = ((0.04, 0.08, 0.015), (0.25, 0.33, 0.075))
    dry = ((0.12, 0.09, 0.035), (0.46, 0.38, 0.17))
    add_blades(16000, (0.05, 0.12), (0.0012, 0.0026), [green, green, green, fresh, fresh, dry])
    photograph("grass")


def make_sand() -> None:
    reset(1.0)
    hills = make_hills(0.022, 40, 5, 14)
    fine = make_hills(0.014, 60, 20, 55)
    height = lambda x, y: hills(x, y) + fine(x, y)
    dark, light = (0.42, 0.31, 0.18), (0.62, 0.49, 0.31)
    add_sheet(height, lambda x, y, z: mix(dark, light, 0.55 + z * 14), 500)
    grains = [((0.66, 0.54, 0.36), (0.50, 0.38, 0.23)), ((0.72, 0.62, 0.46), (0.60, 0.48, 0.32)),
              ((0.34, 0.25, 0.16), (0.46, 0.34, 0.20))]
    add_pebbles(26000, (0.0012, 0.0034), grains, height)
    stones = [((0.50, 0.44, 0.35), (0.66, 0.60, 0.50)), ((0.36, 0.30, 0.24), (0.50, 0.42, 0.33)),
              ((0.75, 0.69, 0.58), (0.62, 0.50, 0.38))]
    add_pebbles(260, (0.004, 0.014), stones, height)
    photograph("sand")


def make_chips(across: int, tilt: float):
    """Broken faces of a rock, so many side by side. They repeat after 1.

    Returns a function (x, y) -> (height, how far the nearest edge between two faces is).
    """
    places = {
        (i, j): (rng.random(), rng.random(), rng.uniform(-tilt, tilt), rng.uniform(-tilt, tilt), rng.uniform(-1, 1))
        for i in range(across) for j in range(across)
    }

    def chips(x, y):
        x, y = x * across, y * across
        near = []
        for i in range(int(x // 1) - 1, int(x // 1) + 2):
            for j in range(int(y // 1) - 1, int(y // 1) + 2):
                px, py, lean_x, lean_y, up = places[i % across, j % across]
                dx, dy = x - i - px, y - j - py
                near.append(((dx * dx + dy * dy) ** 0.5, dx * lean_x + dy * lean_y + up * tilt * 0.4))
        (first, height), (second, other) = sorted(near)[:2]
        edge = second - first
        part = min(edge / 0.22, 1) * 0.5 + 0.5  # the faces flow into each other
        return (height * part + other * (1 - part)) / across, edge

    return chips


def make_stone() -> None:
    """Old limestone: broken faces of different sizes, thin cracks, a few holes and a fine grain."""
    reset(1.0)
    broad, bend = make_hills(0.030, 14, 1, 4), make_hills(0.030, 40, 6, 30)
    middle, grain = make_hills(0.011, 60, 8, 40), make_hills(0.0085, 160, 40, 170)
    spots, clean = make_hills(1.0, 24, 2, 9), make_hills(1.0, 10, 1, 3)
    big, small = make_chips(4, 0.30), make_chips(11, 0.26)
    holes = [(rng.random(), rng.random(), rng.uniform(0.004, 0.013)) for _ in range(130)]
    near_holes: dict[tuple[int, int], list] = {}
    for x, y, size in holes:
        for px, py in repeated(x, y, 0.1):
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    near_holes.setdefault((int(px * 20 // 1) + i, int(py * 20 // 1) + j), []).append((px, py, size))
    dark: dict[tuple[float, float], float] = {}

    def height(x, y):
        wx, wy = x + bend(x, y), y + bend(y, x)  # so that no edge is a straight line
        z1, edge = big(wx, wy)
        z2, small_edge = small(wx, wy)
        crack = max(1 - edge / 0.030, 0) * min(max(clean(x, y) * 2 - 0.2, 0), 1)  # only in some places
        hole = 0.0
        for px, py, size in near_holes.get((int(x * 20 // 1), int(y * 20 // 1)), ()):
            away = ((x - px) ** 2 + (y - py) ** 2) ** 0.5 / size
            hole = max(hole, 1 - away * away)
        dark[x, y] = 0.55 * crack + 0.35 * hole + 0.07 * max(1 - small_edge / 0.12, 0)
        return broad(x, y) + z1 + z2 + middle(x, y) + grain(x, y) - 0.007 * crack - 0.006 * hole

    def tint(x, y, z):
        light = 0.62 + 0.14 * clean(x, y) + 22 * (middle(x, y) + grain(x, y))
        stone = mix((0.44, 0.41, 0.36), (0.74, 0.70, 0.63), light)
        stone = mix(stone, (0.60, 0.50, 0.36), 0.35 * spots(x, y))  # rusty places
        return mix(stone, (0.20, 0.18, 0.15), dark[x, y])

    add_sheet(height, tint, 900)
    photograph("stone")


def make_wood() -> None:
    """The grain runs along y."""
    reset(1.0)
    wobble = make_hills(0.012, 8, 1, 2)
    lines = [(rng.randint(4, 60), rng.uniform(0, 2 * pi), rng.uniform(0.3, 1)) for _ in range(26)]
    fine = make_hills(0.006, 50, 5, 50)

    def height(x, y):
        u = x + wobble(x, y)
        ridges = sum(a * sin(2 * pi * f * u + p) / f ** 0.5 for f, p, a in lines)
        return 0.012 * ridges + fine(x, y)

    add_sheet(height, lambda x, y, z: mix((0.10, 0.058, 0.03), (0.42, 0.29, 0.17), 0.5 + z * 26), 700)
    photograph("wood")


OUT.mkdir(parents=True, exist_ok=True)
for name, make in {
    "grass": make_grass, "sand": make_sand, "stone": make_stone, "wood": make_wood,
}.items():
    if not wanted or name in wanted:
        make()
