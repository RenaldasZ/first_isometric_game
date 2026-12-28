"""Old wounds for the leaders of animals, painted on the picture of the body. Used inside Blender."""
from math import sin

import bpy
import numpy as np
from mathutils import Vector

Scar = tuple[int, tuple[tuple[float, float], ...]]  # side: 1 = left, -1 = right; and points (y, z) seen from there


def soft(part):
    """From 0 to 1, slow at both ends."""
    part = np.clip(part, 0.0, 1.0)
    return part * part * (3 - 2 * part)


def bake_places(body, size: int) -> np.ndarray:
    """For every pixel of the picture of the body: where on the body it is. size: of that picture."""
    places = bpy.data.images.new("places", size, size, float_buffer=True, is_data=True)
    nodes = body.data.materials[0].node_tree.nodes
    node = nodes.new("ShaderNodeTexImage")
    node.image = places
    nodes.active = node
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.context.scene.cycles.samples = 1  # Blender adds places of all the samples together
    bpy.ops.object.bake(type="POSITION", use_selected_to_active=False, margin=6)
    nodes.remove(node)
    pixels = np.array(places.pixels[:], dtype=np.float32).reshape(-1, 4)[:, :3]
    bpy.data.images.remove(places)
    return pixels


def _on_skin(body, side: int, y: float, z: float) -> Vector:
    is_hit, place, _, _ = body.ray_cast(Vector((side, y, z)), Vector((-side, 0, 0)))
    if not is_hit:
        raise ValueError(f"No skin for a scar at {side, y, z}")
    return place


def scar_line(body, side: int, points, width: float) -> list[Vector]:
    """Many places close to each other, so the line follows the round body."""
    line = []
    for (y1, z1), (y2, z2) in zip(points, points[1:]):
        for i in range(12):
            part = i / 12
            y = y1 + (y2 - y1) * part + 0.47 * width * sin(i * 1.7)
            line.append(_on_skin(body, side, y, z1 + (z2 - z1) * part))
    return [*line, _on_skin(body, side, *points[-1])]


def distance_to(line: list[Vector], places: np.ndarray) -> np.ndarray:
    """From every place. The ends of a scar are thin, so everything is farther from them."""
    far = np.full((len(places), 1), 9.0, dtype=np.float32)
    for i, (a, b) in enumerate(zip(line, line[1:])):
        a, way = np.array(a), np.array(b - a)
        part = np.clip(((places - a) @ way) / (way @ way), 0, 1)[:, None]
        thin = 1 - abs(2 * (i + 0.5) / len(line) - 1) ** 3 * 0.75
        far = np.minimum(far, np.linalg.norm(places - a - part * way, axis=1, keepdims=True) / thin)
    return far


def paint_scar(fur: np.ndarray, light: np.ndarray, far: np.ndarray, width: float, color, edge_color) -> np.ndarray:
    """light: how light the fur was. far: of every pixel from the scar."""
    edge = 1 - soft((far - width) / (width * 1.3))
    middle = 1 - soft((far - width * 0.45) / (width * 0.6))
    fur = fur * (1 - 0.75 * edge) + np.array(edge_color) * 0.75 * edge
    return fur * (1 - middle) + np.array(color) * (0.75 + 0.5 * light) * middle
