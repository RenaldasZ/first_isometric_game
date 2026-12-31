"""Models the clay jars, paints them as the Greeks and the Cretans did, and bakes soft shadows into the paint.

    blender -b --python tools/make_jars.py -- assets

It makes models/jar_*.glb and textures/jars.jpg (one picture for all of them). Works with Blender 5.3.
"""
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
import numpy as np

SIZE = 2048
ROW = 640  # pixels of the picture for one jar; what is left at the top is for handles
SIDES, STEPS = 48, 64
BLACK, RED, CREAM = (0.040, 0.028, 0.024), (0.42, 0.070, 0.035), (0.74, 0.60, 0.40)

# (distance from the middle, height); a jar is about 0.66 tiles high
OUTLINES = {
    "amphora": [(0.0, 0.0), (0.075, 0.0), (0.080, 0.018), (0.060, 0.035), (0.095, 0.10), (0.160, 0.22), (0.190, 0.34), (0.170, 0.44), (0.105, 0.505),
                (0.070, 0.54), (0.066, 0.60), (0.074, 0.635), (0.098, 0.650), (0.100, 0.668), (0.078, 0.672), (0.056, 0.64), (0.050, 0.56)],
    "water": [(0.0, 0.0), (0.090, 0.0), (0.098, 0.015), (0.120, 0.06), (0.180, 0.18), (0.200, 0.29), (0.180, 0.39), (0.120, 0.46),
              (0.085, 0.49), (0.082, 0.53), (0.110, 0.560), (0.112, 0.575), (0.092, 0.578), (0.068, 0.54), (0.064, 0.49)],
    "store": [(0.0, 0.0), (0.095, 0.0), (0.105, 0.012), (0.125, 0.08), (0.170, 0.24), (0.198, 0.40), (0.190, 0.50), (0.155, 0.58),
              (0.130, 0.605), (0.132, 0.625), (0.160, 0.640), (0.162, 0.665), (0.140, 0.670), (0.112, 0.63), (0.108, 0.57)],
}
KEY = ("#####.", "#...#.", "#.###.", "#.....", "######")  # one piece of a meander


def smooth_line(points: list[tuple[float, float]]) -> np.ndarray:
    """STEPS + 1 points of a soft curve through all of these, evenly far from each other."""
    p = np.array([points[0], *points, points[-1]], dtype=float)
    curve = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, 12, endpoint=False):
            a, b, c, d = p[i - 1:i + 3]
            curve.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    curve = np.array([*curve, points[-1]])
    curve[:, 0] = np.maximum(curve[:, 0], 0)
    way = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(curve, axis=0), axis=1))])
    even = np.linspace(0, way[-1], STEPS + 1)
    return np.column_stack([np.interp(even, way, curve[:, k]) for k in (0, 1)])


# --- Paint ---

def noise(shape: tuple[int, int], cells: tuple[int, int], seed: int) -> np.ndarray:
    """Soft spots from 0 to 1 that meet where the picture closes around the jar."""
    rows, columns = cells
    grid = np.random.default_rng(seed).random((rows + 1, columns))
    y, x = np.linspace(0, rows - 1e-6, shape[0]), np.linspace(0, columns, shape[1], endpoint=False)
    i, j = y.astype(int), x.astype(int)
    a, b = y - i, x - j
    a, b = (a * a * (3 - 2 * a))[:, None], (b * b * (3 - 2 * b))[None, :]
    near, far = grid[i][:, j], grid[i][:, (j + 1) % columns]
    low, high = grid[i + 1][:, j], grid[i + 1][:, (j + 1) % columns]
    return (near * (1 - b) + far * b) * (1 - a) + (low * (1 - b) + high * b) * a


class Painter:
    """A strip of the picture: around = 0..1 around the jar, up = height in tiles."""

    def __init__(self, line: np.ndarray, clay: tuple[float, float, float], seed: int) -> None:
        place = np.linspace(0, STEPS, ROW)
        self.up = np.interp(place, np.arange(STEPS + 1), line[:, 1])[:, None] + (noise((ROW, SIZE), (3, 24), seed) - 0.5) * 0.004
        self.inside = np.interp(place, np.arange(STEPS + 1), np.arange(STEPS + 1) > np.argmax(line[:, 1]))[:, None] > 0.5
        self.around = np.linspace(0, 1, SIZE, endpoint=False)[None, :] + (noise((ROW, SIZE), (10, 40), seed + 1) - 0.5) * 0.003
        spots = noise((ROW, SIZE), (5, 14), seed + 2) * 0.6 + noise((ROW, SIZE), (40, 120), seed + 3) * 0.4
        self.wear = noise((ROW, SIZE), (14, 44), seed + 4) * 0.5 + noise((ROW, SIZE), (70, 220), seed + 5) * 0.5
        self.color = np.array(clay)[None, None, :] * (0.72 + 0.56 * spots)[..., None]
        turned = 0.96 + 0.05 * np.sin(place * 1.7)[:, None]  # thin rings left by the fingers of the potter
        self.color *= turned[..., None]

    def paint(self, where: np.ndarray, color: tuple[float, float, float]) -> None:
        """Old paint has come off in small places."""
        where = where & ~self.inside
        strength = (where * np.clip((0.74 - self.wear) * 9, 0.12, 0.97))[..., None]
        self.color = self.color * (1 - strength) + np.array(color) * strength

    def band(self, low: float, high: float, color=BLACK) -> None:
        self.paint((self.up > low) & (self.up < high), color)

    def _tile(self, low: float, high: float, count: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        part = (self.up - low) / (high - low)
        return (self.around * count) % 1.0, part, (part > 0) & (part < 1)

    def meander(self, low: float, high: float, count: int, color=BLACK) -> None:
        x, y, there = self._tile(low, high, count)
        bits = np.array([[c == "#" for c in row] for row in KEY])
        rows = np.clip(((1 - y) * len(KEY)).astype(int), 0, len(KEY) - 1)
        self.paint(there & bits[rows, np.clip((x * 6).astype(int), 0, 5)], color)

    def rays(self, low: float, high: float, count: int, color=BLACK) -> None:
        x, y, there = self._tile(low, high, count)
        self.paint(there & (np.abs(x - 0.5) * 2 < (1 - y) * 0.9), color)

    def tongues(self, low: float, high: float, count: int, color=BLACK) -> None:
        x, y, there = self._tile(low, high, count)
        self.paint(there & (np.abs(x - 0.5) < 0.33 * np.sqrt(np.clip(y * 3, 0, 1))), color)

    def zigzag(self, low: float, high: float, count: int, color=BLACK) -> None:
        x, y, there = self._tile(low, high, count)
        self.paint(there & (np.abs(y - (0.2 + 0.6 * np.abs(2 * x - 1))) < 0.2), color)

    def spirals(self, low: float, high: float, count: int, color=BLACK) -> None:
        """They run around the jar and hold each other."""
        x, y, there = self._tile(low, high, count)
        a, b = (x - 0.5) * 2, (y - 0.5) * 2
        far, angle = np.hypot(a, b), np.arctan2(b, a)
        curl = (np.sin(angle - far * 9.5) > -0.05) & (far < 0.90)
        link = (np.abs(b - 0.80 * np.cos(a * pi / 2 + pi / 2)) < 0.16) & (far >= 0.86)
        self.paint(there & (curl | link), color)

    def waves(self, low: float, high: float, count: int, color=BLACK) -> None:
        x, y, there = self._tile(low, high, count)
        self.paint(there & (np.abs(y - 0.5 - 0.30 * np.sin(x * 2 * pi)) < 0.13), color)

    def octopus(self, middle: float, tall: float, count: int, color=BLACK) -> None:
        """The Cretans loved it: big eyes, and eight arms that curl."""
        x, y, _ = self._tile(middle - tall / 2, middle + tall / 2, count)
        a, b = (x - 0.5) * 2 * 1.35, (y - 0.5) * 2
        body = (a / 0.17) ** 2 + ((b - 0.30) / 0.40) ** 2 < 1
        arms = np.zeros_like(body)
        for i, (reach, drop, lift) in enumerate(((0.95, 0.42, 0.62), (0.98, 0.10, 0.20), (0.85, -0.30, -0.25), (0.45, -0.75, -0.55))):
            t = np.clip(np.abs(a) / reach, 0, 1)
            course = 0.10 * (1 - t) + drop * np.sin(t * pi * 0.5) + (lift - drop) * t ** 3 + 0.07 * np.sin(t * 9 + i)
            arms |= (np.abs(b - course) < 0.085 * (1 - 0.72 * t)) & (t < 1)
            for side in (-1, 1):  # the curled end
                near = np.hypot(np.abs(a) - reach + 0.02, b - lift - 0.05)
                arms |= (np.abs(near - 0.075) < 0.022)
        self.paint((np.abs(b) < 1) & (body | arms), color)
        eyes = np.hypot((np.abs(a) - 0.085) / 1.0, b - 0.20)
        self.paint(eyes < 0.075, CREAM)
        self.paint(eyes < 0.032, color)


def paint(name: str, line: np.ndarray) -> np.ndarray:
    if name == "amphora":
        p = Painter(line, (0.56, 0.215, 0.085), 10)
        p.band(0.0, 0.040)
        p.rays(0.045, 0.135, 14)
        p.band(0.140, 0.150), p.band(0.158, 0.163)
        p.zigzag(0.170, 0.215, 16)
        p.band(0.222, 0.227), p.band(0.234, 0.250, RED)
        p.band(0.258, 0.264)
        p.meander(0.272, 0.368, 9)
        p.band(0.376, 0.382), p.band(0.390, 0.402, RED), p.band(0.410, 0.415)
        p.tongues(0.422, 0.490, 20)
        p.band(0.500, 0.700)
        p.zigzag(0.555, 0.600, 9, (0.56, 0.215, 0.085))
    elif name == "water":
        p = Painter(line, (0.60, 0.30, 0.150), 30)
        p.band(0.0, 0.020, RED)
        p.band(0.175, 0.185, RED), p.band(0.195, 0.200, RED)
        p.waves(0.225, 0.305, 9, RED)
        p.band(0.330, 0.335, RED), p.band(0.345, 0.355, RED)
        p.band(0.555, 0.600, RED)
    else:
        p = Painter(line, (0.70, 0.52, 0.315), 50)
        p.band(0.0, 0.050)
        p.rays(0.055, 0.120, 16)
        p.band(0.128, 0.136, RED)
        p.waves(0.140, 0.175, 14)
        p.band(0.180, 0.188, RED)
        p.octopus(0.320, 0.235, 3)
        p.band(0.450, 0.458, RED)
        p.spirals(0.464, 0.540, 13)
        p.band(0.546, 0.556, RED)
        p.band(0.600, 0.700)
    p.color[p.inside[:, 0]] *= 0.35
    foot = np.clip(1 - p.up / 0.10, 0, 1)[..., None]  # dust from the ground
    return p.color * (1 - 0.35 * foot) + np.array((0.42, 0.33, 0.22)) * 0.35 * foot


# --- Shape ---

def tube(vertices, faces, uvs, points: list[tuple[float, float, float]], wide: float, flat: float, uv_row: float, aside: np.ndarray) -> None:
    """A handle: its section is an oval, as if pressed by fingers."""
    points = [np.array(p) for p in points]
    first, sides = len(vertices), 10
    for i, point in enumerate(points):
        along = points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]
        along /= np.linalg.norm(along)
        other = np.cross(along, aside)
        for k in range(sides):
            a = 2 * pi * k / sides
            vertices.append(tuple(point + aside * cos(a) * wide + other * sin(a) * flat))
    for i in range(len(points) - 1):
        for k in range(sides):
            a, b = first + i * sides + k, first + i * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
            u, v, w = i / len(points), uv_row + 0.004 + 0.05 * k / sides, 0.05 / sides
            uvs.append([(u, v), (u, v + w), (u + 1 / len(points), v + w), (u + 1 / len(points), v)])


def make_jar(name: str, number: int, line: np.ndarray):
    vertices, faces, uvs = [], [], []
    for radius, height in line:
        for k in range(SIDES):
            a = 2 * pi * k / SIDES
            vertices.append((max(radius, 0.0005) * cos(a), max(radius, 0.0005) * sin(a), height))
    low, high = number * ROW / SIZE, ((number + 1) * ROW - 1) / SIZE
    for i in range(STEPS):
        for k in range(SIDES):
            a, b = i * SIDES + k, i * SIDES + (k + 1) % SIDES
            faces.append((a, b, b + SIDES, a + SIDES))
            u, v = (k / SIDES, (k + 1) / SIDES), (low + (high - low) * i / STEPS, low + (high - low) * (i + 1) / STEPS)
            uvs.append([(u[0], v[0]), (u[1], v[0]), (u[1], v[1]), (u[0], v[1])])
    row = 3 * ROW / SIZE + 0.003
    bows = {
        "amphora": [[(0.066, 0.615), (0.115, 0.625), (0.150, 0.590), (0.158, 0.530), (0.148, 0.450)]],
        "water": [[(0.165, 0.395), (0.215, 0.420), (0.235, 0.375), (0.225, 0.325), (0.190, 0.300)]],
        "store": [[(0.150, 0.575), (0.205, 0.580), (0.222, 0.545), (0.215, 0.505), (0.188, 0.490)]],
    }[name]
    for bow in bows:
        bow = smooth_line(bow)[::4]
        for turn in ((0, pi) if name != "store" else (0, pi / 2, pi, 3 * pi / 2)):
            points = [(r * cos(turn), r * sin(turn), h) for r, h in bow]
            tube(vertices, faces, uvs, points, 0.017, 0.010, row + (0.056 if name != "water" else 0.0), np.array((-sin(turn), cos(turn), 0.0)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    layer = mesh.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", np.array(uvs, dtype=np.float32).ravel())
    mesh.shade_smooth()
    jar = bpy.data.objects.new(f"jar_{name}", mesh)
    bpy.context.scene.collection.objects.link(jar)
    return jar


def bake_shadows(jars: list) -> np.ndarray:
    """Where little light comes: under the handles, at the foot and inside the neck."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 128
    scene.world = bpy.data.worlds.new("sky")
    scene.world.light_settings.distance = 0.35
    picture = bpy.data.images.new("shadows", SIZE, SIZE, float_buffer=True)
    material = bpy.data.materials.new("clay")
    material.use_nodes = True
    node = material.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = picture
    material.node_tree.nodes.active = node
    ground = bpy.data.meshes.new("ground")
    ground.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)])
    scene.collection.objects.link(bpy.data.objects.new("ground", ground))
    for i, jar in enumerate(jars):
        jar.location.x = i * 3 - 3
        jar.data.materials.append(material)
        bpy.ops.object.select_all(action="DESELECT")
        jar.select_set(True)
        bpy.context.view_layer.objects.active = jar
        bpy.ops.object.bake(type="AO", use_clear=i == 0, margin=6)
        jar.location.x = 0
    return np.array(picture.pixels[:], dtype=np.float32).reshape(SIZE, SIZE, 4)[..., :1]


def main() -> None:
    folder = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sheet, jars = np.zeros((SIZE, SIZE, 3)), []
    for number, (name, outline) in enumerate(OUTLINES.items()):
        line = smooth_line(outline)
        jars.append(make_jar(name, number, line))
        sheet[number * ROW:(number + 1) * ROW] = paint(name, line)
    spots = 0.75 + 0.5 * noise((SIZE - 3 * ROW, SIZE), (8, 60), 90)[..., None]
    half = int((0.003 + 0.056) * SIZE)
    sheet[3 * ROW:] = np.array(BLACK) * spots * 1.6
    sheet[3 * ROW:3 * ROW + half] = np.array((0.60, 0.30, 0.150)) * spots[:half]
    shadows = bake_shadows(jars)
    sheet *= 1.25 * (0.45 + 0.55 * np.clip(shadows, 0, 1) ** 0.7)
    seen = np.where(sheet < 0.0031308, sheet * 12.92, 1.055 * np.maximum(sheet, 1e-6) ** (1 / 2.4) - 0.055)
    image = bpy.data.images.new("jars", SIZE, SIZE)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(np.dstack([np.clip(seen, 0, 1), np.ones((SIZE, SIZE))]).astype(np.float32).ravel())
    image.filepath_raw, image.file_format = str(folder / "textures" / "jars.jpg"), "JPEG"
    image.save(quality=92)
    for jar in jars:
        jar.data.materials[0] = bpy.data.materials.new("plain")  # the game has its own shader for the paint
        bpy.ops.object.select_all(action="DESELECT")
        jar.select_set(True)
        bpy.ops.export_scene.gltf(filepath=str(folder / "models" / f"{jar.name}.glb"), use_selection=True, export_materials="EXPORT", export_animations=False)
        print("JAR", jar.name, len(jar.data.polygons), flush=True)


main()
