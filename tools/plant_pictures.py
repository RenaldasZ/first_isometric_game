"""Models twigs, grass and flowers and takes pictures of them, for client/world/sprays.py.

    blender -b --python tools/plant_pictures.py -- assets/textures [names of plants, or nothing for all] [--quick]

It makes plants.png (colors and what is see-through) and plants_bumps.png (which way every leaf looks). There are
4 x 4 pictures in both; the order is in PLANTS. Works with Blender 5.3. A twig grows up from the middle of the lower edge.
x = to the right, y = up in the picture, z = toward the camera. A picture is 2 wide and 2 high.
"""
import random
import sys
from math import cos, pi, radians, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

CELL, CELLS = 512, 4
rng = random.Random(4)
Color = tuple[float, float, float]
UP, FRONT = Vector((0, 1, 0)), Vector((0, 0, 1))


def some(low: float, high: float) -> float:
    return rng.uniform(low, high)


def turned(way: Vector, angle: float) -> Vector:
    """In the plane of the picture, degrees; above 0 = to the left."""
    a = radians(angle)
    return Vector((way.x * cos(a) - way.y * sin(a), way.x * sin(a) + way.y * cos(a), way.z))


class Plant:
    def __init__(self) -> None:
        self.vertices: list[Vector] = []
        self.faces: list[tuple[int, ...]] = []
        self.colors: list[Color] = []

    def leaf(
        self, root: Vector, way: Vector, length: float, width: float, color: Color, outline, look: Vector = FRONT,
        fold: float = 0.35, curl: float = 0.25, steps: int = 10, rib: float = 1.25,
    ) -> None:
        """outline(part) = half of the width from 0 to 1. look: where its upper side looks. A leaf is folded along its rib."""
        way = way.normalized()
        side = way.cross(look).normalized()
        top = side.cross(way).normalized()
        first, bright = len(self.vertices), some(0.78, 1.2)
        for i in range(steps + 1):
            part = i / steps
            wide = max(outline(part), 0.0) * width
            for across in (-1, -0.5, 0, 0.5, 1):
                bend = -curl * length * part * part + fold * wide * abs(across)
                veins = 0.012 * length * cos(part * steps * pi) * abs(across)
                self.vertices.append(root + way * length * part + side * wide * across + top * (bend + veins))
                light = bright * (rib if across == 0 else 1.0) * (0.86 + 0.24 * part)
                self.colors.append(tuple(c * light for c in color))
        for i in range(steps):
            for j in range(4):
                a = first + i * 5 + j
                self.faces.append((a, a + 1, a + 6, a + 5))

    def stem(self, points: list[Vector], radii: list[float], color: Color, sides: int = 7) -> None:
        first = len(self.vertices)
        for i, (point, radius) in enumerate(zip(points, radii)):
            along = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
            across = along.cross(FRONT if abs(along.z) < 0.9 else UP).normalized()
            other = along.cross(across)
            for k in range(sides):
                angle = 2 * pi * k / sides
                self.vertices.append(point + (across * cos(angle) + other * sin(angle)) * radius)
                self.colors.append(tuple(c * some(0.85, 1.1) for c in color))
        for i in range(len(points) - 1):
            for k in range(sides):
                a, b = first + i * sides + k, first + i * sides + (k + 1) % sides
                self.faces.append((a, b, b + sides, a + sides))

    def ball(self, middle: Vector, radius: float, color: Color, high: float = 1.0) -> None:
        first, rows, sides = len(self.vertices), 7, 10
        for i in range(rows + 1):
            a = pi * i / rows
            for k in range(sides):
                b = 2 * pi * k / sides
                self.vertices.append(middle + Vector((sin(a) * cos(b), sin(a) * sin(b) * high, cos(a))) * radius)
                self.colors.append(color)
        for i in range(rows):
            for k in range(sides):
                a, b = first + i * sides + k, first + i * sides + (k + 1) % sides
                self.faces.append((a, b, b + sides, a + sides))


def bent(start: Vector, way: Vector, length: float, bend: float, steps: int = 8, deep: float = 0.0) -> list[Vector]:
    """Points of a stem that turns by so many degrees until its end."""
    points = [start.copy()]
    for i in range(steps):
        way = turned(way, bend / steps + some(-2, 2))
        points.append(points[-1] + (way + FRONT * deep * some(-1, 1)).normalized() * length / steps)
    return points


def mixed(one: Color, other: Color, part: float) -> Color:
    return tuple(a + (b - a) * part for a, b in zip(one, other))


def oval(part: float) -> float:
    return sin(pi * part ** 0.85) ** 0.8


def lance(part: float) -> float:
    return sin(pi * part ** 0.75) ** 1.1


def lobed(part: float) -> float:
    """The leaf of an oak."""
    return sin(pi * min(part ** 1.35 * 0.97 + 0.03, 1)) ** 0.7 * (0.80 + 0.24 * cos(part * 2 * pi * 3.6 + 0.6))


def blade(part: float) -> float:
    return (1 - part) ** 0.6


# --- Twigs ---

BARK, FIR_BARK = (0.16, 0.12, 0.08), (0.17, 0.095, 0.055)


def oak(plant: Plant) -> None:
    main = bent(Vector((0, -1.0, 0)), UP, 1.45, some(-16, 16), 12)
    plant.stem(main, [0.026 - 0.0017 * i for i in range(13)], BARK)
    ends = [(main[-1], (main[-1] - main[-2]).normalized())]
    for i in range(3, 12):
        way = turned(UP, (1 if i % 2 else -1) * some(38, 62))
        twig = bent(main[i], way, some(0.38, 0.62) * (1.2 - i / 18), some(-20, 20), 5, 0.3)
        plant.stem(twig, [0.013, 0.012, 0.010, 0.008, 0.007, 0.005], BARK)
        ends.append((twig[-1], (twig[-1] - twig[-2]).normalized()))
        ends.append((twig[3], way))
    for end, way in ends:
        for k in range(rng.randint(8, 11)):
            green = mixed((0.115, 0.215, 0.030), (0.235, 0.330, 0.050), rng.random())
            if rng.random() < 0.05:
                green = (0.36, 0.30, 0.06)
            look = (FRONT + Vector((some(-0.7, 0.7), some(-0.5, 0.8), 0))).normalized()
            plant.leaf(end + FRONT * some(-0.10, 0.12), turned(way, some(-125, 125)) + FRONT * some(-0.3, 0.3), some(0.17, 0.27), 0.066, green, lobed, look, steps=16)


def fir(plant: Plant) -> None:
    main = bent(Vector((0, -1.0, 0)), UP, 1.80, some(-10, 10), 16)
    stems = [(main, 0.022)]
    for i in range(2, 15):
        for way in (-1, 1):
            size = 0.80 * (1 - i / 17) ** 0.75 + 0.10
            twig = bent(main[i], turned(UP, way * some(46, 60)), size * some(0.85, 1.1), -way * some(5, 22), 8, 0.12)
            stems.append((twig, 0.010))
            if size > 0.42:
                for j in (3, 5):
                    stems.append((bent(twig[j], turned((twig[-1] - twig[0]).normalized(), some(28, 42) * rng.choice((-1, 1))), size * 0.36, 0, 5, 0.1), 0.007))
    for points, thick in stems:
        plant.stem(points, [thick * (1 - 0.65 * i / (len(points) - 1)) for i in range(len(points))], FIR_BARK, 5)
        for a, b in zip(points, points[1:]):
            along = (b - a).normalized()
            for k in range(int((b - a).length / 0.0050)):
                side = some(35, 75) * rng.choice((-1, 1))
                green = mixed((0.030, 0.105, 0.040), (0.105, 0.200, 0.055), rng.random() ** 1.5)
                plant.leaf(a + (b - a) * rng.random(), turned(along, side) + FRONT * some(-0.5, 0.9), some(0.060, 0.092), 0.0058, green, lambda p: 1 - 0.7 * p, steps=2, curl=0.1, rib=1.1)


def olive(plant: Plant) -> None:
    main = bent(Vector((0, -1.0, 0)), UP, 1.65, some(-22, 22), 12, 0.1)
    stems = [main]
    for i in range(2, 11):
        stems.append(bent(main[i], turned(UP, (1 if i % 2 else -1) * some(28, 50)), some(0.55, 0.80) * (1.15 - i / 15), some(-25, 25), 8, 0.25))
    for number, points in enumerate(stems):
        thick = 0.016 if number == 0 else 0.008
        plant.stem(points, [thick * (1 - 0.6 * i / (len(points) - 1)) for i in range(len(points))], (0.24, 0.22, 0.17), 6)
        for a, b in zip(points, points[1:]):
            for side in (-1, 1):
                for _ in range(2):
                    silver = rng.random() < 0.28  # their lower side is almost white
                    green = (0.36, 0.40, 0.30) if silver else mixed((0.120, 0.170, 0.070), (0.215, 0.255, 0.115), rng.random())
                    look = (FRONT + Vector((some(-0.8, 0.8), some(-0.6, 0.6), 0))).normalized()
                    plant.leaf(a + (b - a) * rng.random(), turned((b - a).normalized(), side * some(25, 62)) + FRONT * some(-0.4, 0.5), some(0.17, 0.25), 0.023, green, lance, look, steps=7, curl=0.12)
        if number % 3 == 1:
            plant.ball(points[4] + Vector((some(-0.03, 0.03), -0.05, 0.05)), 0.027, (0.055, 0.030, 0.055), 1.35)


def cypress(plant: Plant) -> None:
    def grow(start: Vector, way: Vector, length: float, level: int) -> None:
        points = bent(start, way, length, some(-14, 14), 7, 0.15)
        plant.stem(points, [0.013 * (0.55 ** level) * (1 - 0.6 * i / 7) + 0.003 for i in range(8)], (0.12, 0.11, 0.05), 5)
        if level == 2:
            for a, b in zip(points, points[1:]):
                for _ in range(7):
                    green = mixed((0.040, 0.095, 0.030), (0.115, 0.185, 0.055), rng.random())
                    plant.leaf(a + (b - a) * rng.random(), turned((b - a).normalized(), some(-38, 38)) + FRONT * some(-0.2, 0.5), some(0.045, 0.070), 0.011, green, oval, steps=3, curl=0)
            return
        for i in range(1, 8):
            for side in (-1, 1):
                grow(points[i], turned((points[i] - points[i - 1]).normalized(), side * some(18, 40)), length * some(0.36, 0.50) * (1.15 - i / 11), level + 1)
        grow(points[-1], (points[-1] - points[-2]).normalized(), length * 0.3, level + 1)
    grow(Vector((0, -1.0, 0)), UP, 1.45, 0)


def fern(plant: Plant) -> None:
    main = bent(Vector((0, -1.0, 0)), UP, 1.95, some(-14, 14), 30)
    plant.stem(main, [0.015 * (1 - 0.8 * i / 30) for i in range(31)], (0.16, 0.15, 0.05))
    for i in range(3, 31):
        part = i / 30
        size = 0.62 * min(part * 3.2, 1) * (1 - part) ** 0.72 + 0.03
        for side in (-1, 1):
            spine = bent(main[i], turned((main[i] - main[i - 1]).normalized(), side * some(62, 72)), size, -side * 16, 10, 0.05)
            for j in range(1, 11):
                small = 0.085 * (1 - j / 12) * min(size * 3, 1) + 0.012
                green = mixed((0.085, 0.205, 0.030), (0.190, 0.320, 0.060), 0.6 * part + 0.4 * rng.random())
                for way in (-1, 1):
                    plant.leaf(spine[j], turned((spine[j] - spine[j - 1]).normalized(), way * 62), small, small * 0.36, green, oval, steps=4, curl=0.2)


def shrub(plant: Plant) -> None:
    for _ in range(26):
        start = Vector((some(-0.12, 0.12), -1.0, some(-0.2, 0.2)))
        stem = bent(start, turned(UP, some(-62, 62)), some(0.7, 1.45), some(-18, 18), 9, 0.2)
        plant.stem(stem, [0.012 * (1 - 0.07 * i) for i in range(10)], BARK, 5)
        for i in range(2, 10):
            for side in (-1, 1):
                green = mixed((0.090, 0.180, 0.035), (0.215, 0.310, 0.065), rng.random() * (i / 9))
                look = (FRONT + Vector((some(-0.6, 0.6), some(-0.2, 0.9), 0))).normalized()
                plant.leaf(stem[i], turned((stem[i] - stem[i - 1]).normalized(), side * some(25, 70)) + FRONT * some(-0.3, 0.5), some(0.13, 0.20), 0.045, green, oval, look, steps=7)


# --- What grows on the ground ---

def blades(plant: Plant, count: int, tall: tuple[float, float], wide: float, one: Color, other: Color, spread: float = 0.45) -> None:
    for _ in range(count):
        x = rng.gauss(0, spread * 0.5)
        root = Vector((max(min(x, spread), -spread), -1.02, some(-0.3, 0.3)))
        length, lean = some(*tall), some(-24, 24) + x * 38
        points = bent(root, turned(UP, -lean * 0.5), length, -lean * 1.6, 8)
        color = mixed(one, other, rng.random())
        first, bright = len(plant.vertices), some(0.75, 1.2)
        for i, point in enumerate(points):
            along = (points[min(i + 1, 8)] - points[max(i - 1, 0)]).normalized()
            side = along.cross(FRONT) * wide * blade(i / 8)
            for across in (-1, 0, 1):
                plant.vertices.append(point + side * across + FRONT * 0.4 * wide * abs(across))
                plant.colors.append(tuple(c * bright * (0.45 + 0.75 * i / 8) for c in color))
        for i in range(8):
            for j in range(2):
                a = first + i * 3 + j
                plant.faces.append((a, a + 1, a + 4, a + 3))


GRASS = (0.120, 0.215, 0.035), (0.260, 0.330, 0.075)


def flower_stems(count: int, tall: tuple[float, float], spread: float) -> list[list[Vector]]:
    stems = []
    for i in range(count):
        x = spread * (2 * (i + 0.5) / count - 1) + some(-0.05, 0.05)
        stems.append(bent(Vector((x * 0.45, -1.02, some(-0.2, 0.3))), turned(UP, -x * 24), some(*tall), some(-12, 12), 8))
    return stems


def daisies(plant: Plant) -> None:
    blades(plant, 60, (0.35, 0.80), 0.018, *GRASS)
    for stem in flower_stems(11, (0.75, 1.62), 0.95):
        plant.stem(stem, [0.011] * 9, (0.13, 0.20, 0.05), 5)
        look = (FRONT + UP * some(0.3, 1.0) + Vector((some(-0.5, 0.5), 0, 0))).normalized()
        side = look.cross(UP).normalized()
        top, turn, size = look.cross(side).normalized(), some(0, pi), some(0.125, 0.165)
        for ring in range(2):
            for k in range(13):
                a = turn + 2 * pi * (k + 0.5 * ring) / 13
                plant.leaf(stem[-1] + look * 0.012 * ring, side * cos(a) + top * sin(a), size, 0.026, (0.80, 0.78, 0.72), lambda p: 0.55 + 0.45 * sin(pi * p) if p < 0.97 else 0.3, look, fold=0.2, curl=0.16, steps=5, rib=0.94)
        plant.ball(stem[-1] + look * 0.028, 0.046, (0.78, 0.44, 0.025))


def poppies(plant: Plant) -> None:
    blades(plant, 70, (0.35, 0.85), 0.017, *GRASS)
    for number, stem in enumerate(flower_stems(8, (0.80, 1.60), 0.95)):
        plant.stem(stem, [0.010] * 9, (0.13, 0.17, 0.05), 5)
        if number % 4 == 3:  # not open yet
            plant.ball(stem[-1], 0.050, (0.14, 0.20, 0.07), 1.5)
            continue
        look = (FRONT * 0.8 + UP * some(0.5, 1.1) + Vector((some(-0.5, 0.5), 0, 0))).normalized()
        side = look.cross(UP).normalized()
        top, turn = look.cross(side).normalized(), some(0, pi)
        for ring in range(2):
            for k in range(3):
                a = turn + 2 * pi * (k + 0.5 * ring) / 3
                red = mixed((0.62, 0.030, 0.012), (0.80, 0.085, 0.020), rng.random())
                plant.leaf(stem[-1] + look * 0.01 * ring, (side * cos(a) + top * sin(a)) + look * 0.35, some(0.18, 0.21), 0.135, red, lambda p: sin(pi * min(p * 0.62 + 0.08, 1)) ** 0.7 * (1 if p < 0.95 else 0.8), look, fold=0.15, curl=-0.25, steps=9, rib=1.0)
        plant.ball(stem[-1] + look * 0.045, 0.040, (0.025, 0.030, 0.020))


def lavender(plant: Plant) -> None:
    blades(plant, 90, (0.35, 0.70), 0.016, (0.17, 0.22, 0.12), (0.30, 0.34, 0.20))
    for stem in flower_stems(26, (0.95, 1.68), 1.05):
        plant.stem(stem, [0.008] * 9, (0.20, 0.24, 0.12), 5)
        tip, way = stem[-1], (stem[-1] - stem[-2]).normalized()
        for k in range(64):
            back, a = rng.random() ** 0.8, some(0, 2 * pi)
            violet = mixed((0.20, 0.10, 0.42), (0.46, 0.27, 0.66), rng.random())
            plant.leaf(tip - way * back * 0.34, turned(way, 58 * cos(a)) + FRONT * sin(a), some(0.036, 0.055), 0.016, violet, oval, steps=3, curl=0)


def green_grass(plant: Plant) -> None:
    blades(plant, 150, (0.55, 1.75), 0.021, *GRASS, spread=0.62)


def dry_grass(plant: Plant) -> None:
    straw = (0.36, 0.27, 0.11), (0.60, 0.48, 0.24)
    blades(plant, 110, (0.5, 1.35), 0.014, *straw, spread=0.55)
    for stem in flower_stems(16, (1.15, 1.80), 1.05):
        plant.stem(stem, [0.007] * 9, straw[1], 5)
        way = (stem[-1] - stem[-2]).normalized()
        for k in range(26):
            plant.leaf(stem[-1] - way * 0.30 * k / 26, turned(way, (18 if k % 2 else -18) + some(-8, 8)) + FRONT * some(-0.2, 0.4), 0.075, 0.012, mixed(*straw, rng.random()), oval, steps=3, curl=0)


def asphodel(plant: Plant) -> None:
    """The Greeks said that it grows in the land of the dead."""
    blades(plant, 60, (0.5, 1.05), 0.024, (0.15, 0.24, 0.08), (0.27, 0.36, 0.13))
    for stem in flower_stems(5, (1.45, 1.85), 0.75):
        plant.stem(stem, [0.013 * (1 - 0.06 * i) for i in range(9)], (0.22, 0.20, 0.10), 6)
        for k in range(24):
            spot = stem[4].lerp(stem[-1], k / 24)
            if k > 18:
                plant.ball(spot + Vector((some(-0.03, 0.03), 0, 0.02)), 0.018, (0.62, 0.42, 0.36), 1.4)
                continue
            middle = spot + Vector((some(-0.10, 0.10), 0, some(0, 0.09)))
            turn = some(0, pi)
            for j in range(6):
                a = turn + 2 * pi * j / 6
                plant.leaf(middle, Vector((cos(a), sin(a), 0.4)), 0.066, 0.014, (0.80, 0.74, 0.70), oval, steps=4, rib=0.72)


def oleander(plant: Plant) -> None:
    shrub_stems = []
    for _ in range(20):
        stem = bent(Vector((some(-0.10, 0.10), -1.0, some(-0.2, 0.1))), turned(UP, some(-50, 50)), some(0.9, 1.6), some(-14, 14), 9, 0.15)
        plant.stem(stem, [0.013 * (1 - 0.07 * i) for i in range(10)], (0.20, 0.19, 0.10), 5)
        shrub_stems.append(stem)
        for i in range(2, 10):
            for side in (-1, 1):
                plant.leaf(stem[i], turned((stem[i] - stem[i - 1]).normalized(), side * some(22, 58)) + FRONT * some(-0.3, 0.5), some(0.20, 0.30), 0.030, mixed((0.065, 0.145, 0.045), (0.160, 0.255, 0.075), rng.random()), lance, steps=7)
    for stem in shrub_stems[:15]:
        for _ in range(5):
            middle, turn = stem[-1] + Vector((some(-0.11, 0.11), some(-0.09, 0.09), some(0.08, 0.2))), some(0, pi)
            for j in range(5):
                a = turn + 2 * pi * j / 5
                plant.leaf(middle, Vector((cos(a), sin(a), 0.25)), 0.088, 0.040, mixed((0.68, 0.16, 0.27), (0.84, 0.40, 0.47), rng.random()), lambda p: sin(pi * min(0.12 + p * 0.72, 1)), steps=5, rib=1.05)


PLANTS = (  # the same order as in client/world/sprays.py; the first one is in the lower left corner
    ("oak", oak), ("oak_2", oak), ("fir", fir), ("fir_2", fir), ("olive", olive), ("olive_2", olive), ("cypress", cypress), ("fern", fern),
    ("shrub", shrub), ("oleander", oleander), ("grass", green_grass), ("dry_grass", dry_grass),
    ("daisies", daisies), ("poppies", poppies), ("lavender", lavender), ("asphodel", asphodel),
)


# --- Taking the pictures ---

def material_of_leaves():
    material = bpy.data.materials.new("leaves")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    paint = nodes.new("ShaderNodeAttribute")
    paint.attribute_name = "paint"
    body, through, both, out = (nodes.new(f"ShaderNode{name}") for name in ("BsdfDiffuse", "BsdfTranslucent", "MixShader", "OutputMaterial"))
    both.inputs[0].default_value = 0.35  # light shines through a leaf
    links.new(paint.outputs["Color"], body.inputs["Color"])
    links.new(paint.outputs["Color"], through.inputs["Color"])
    links.new(body.outputs[0], both.inputs[1])
    links.new(through.outputs[0], both.inputs[2])
    links.new(both.outputs[0], out.inputs["Surface"])
    return material


def material_of_directions():
    """The color says where the surface looks. A leaf seen from below looks at us too."""
    material = bpy.data.materials.new("directions")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    where, half, glow, out = (nodes.new(f"ShaderNode{name}") for name in ("NewGeometry", "VectorMath", "Emission", "OutputMaterial"))
    half.operation = "MULTIPLY_ADD"
    half.inputs[1].default_value = half.inputs[2].default_value = (0.5, 0.5, 0.5)
    links.new(where.outputs["Normal"], half.inputs[0])
    links.new(half.outputs[0], glow.inputs["Color"])
    links.new(glow.outputs[0], out.inputs["Surface"])
    return material


def set_the_scene(quick: bool):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16 if quick else 96
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = CELL
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.world = bpy.data.worlds.new("sky")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.85
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle = 1.1, radians(25)  # soft: the game has its own sun
    sun.rotation_euler = (radians(-32), radians(-12), 0)
    scene.collection.objects.link(sun)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type, camera.data.ortho_scale, camera.location = "ORTHO", 2.0, (0, 0, 8)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return scene


def picture(scene, plant: Plant, material, view: str, path: Path) -> np.ndarray:
    widest = max(abs(v.x) for v in plant.vertices)
    narrower = min(0.97 / widest, 1.0)  # nothing may reach into the next picture
    mesh = bpy.data.meshes.new("plant")
    mesh.from_pydata([Vector((v.x * narrower, min(v.y, 0.98), v.z)) for v in plant.vertices], [], plant.faces)
    mesh.shade_smooth()
    layer = mesh.color_attributes.new("paint", "FLOAT_COLOR", "POINT")
    layer.data.foreach_set("color", np.array([(*c, 1.0) for c in plant.colors], dtype=np.float32).ravel())
    item = bpy.data.objects.new("plant", mesh)
    item.data.materials.append(material)
    scene.collection.objects.link(item)
    scene.view_settings.view_transform = view
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(item)
    image = bpy.data.images.load(str(path))
    image.colorspace_settings.name = "Non-Color"
    pixels = np.array(image.pixels[:], dtype=np.float32).reshape(CELL, CELL, 4)
    bpy.data.images.remove(image)
    path.unlink()
    return pixels


def spread_colors(pixels: np.ndarray) -> np.ndarray:
    """What is see-through takes the color of the nearest leaf: from far away it is mixed into its edge."""
    colors, known = pixels[..., :3].copy(), pixels[..., 3] > 0.5
    average = colors[known].mean(axis=0)
    colors[~known] = 0
    for _ in range(24):
        total, count = np.zeros_like(colors), np.zeros(known.shape, dtype=np.float32)
        for axis in (0, 1):
            for way in (-1, 1):
                near = np.roll(known, way, axis)
                total += np.roll(colors, way, axis) * near[..., None]
                count += near
        new = ~known & (count > 0)
        colors[new] = total[new] / count[new][:, None]
        known |= new
    colors[~known] = average
    return np.dstack([colors, pixels[..., 3]])


def save(pixels: np.ndarray, path: Path) -> None:
    size = CELL * CELLS
    image = bpy.data.images.new(path.stem, size, size, alpha=True)
    image.colorspace_settings.name = "Non-Color"
    image.alpha_mode = "STRAIGHT"
    image.pixels.foreach_set(pixels.ravel())
    image.filepath_raw, image.file_format = str(path), "PNG"
    image.save()


def main() -> None:
    words = sys.argv[sys.argv.index("--") + 1:]
    folder, quick = Path(words[0]).resolve(), "--quick" in words
    wanted = [word for word in words[1:] if not word.startswith("--")]
    scene = set_the_scene(quick)
    leaves, directions = material_of_leaves(), material_of_directions()
    sheet, bumps = (np.zeros((CELL * CELLS, CELL * CELLS, 4), dtype=np.float32) for _ in range(2))
    for number, (name, grow) in enumerate(PLANTS):
        if wanted and name not in wanted:
            continue
        rng.seed(100 + number)
        plant = Plant()
        grow(plant)
        row, column = divmod(number, CELLS)
        place = np.s_[row * CELL:(row + 1) * CELL, column * CELL:(column + 1) * CELL]
        sheet[place] = spread_colors(picture(scene, plant, leaves, "Standard", folder / "_part.png"))
        bumps[place] = spread_colors(picture(scene, plant, directions, "Raw", folder / "_part.png"))
        print("PLANT", name, len(plant.faces), flush=True)
    bumps[..., 3] = 1.0
    save(sheet, folder / "plants.png")
    save(bumps, folder / "plants_bumps.png")


main()
