"""Puts bones into an animal and decides which points of its skin follow which bone.

Used inside Blender for the boar, the sheep and the bull. An animal faces -Y, X is to its left and Z is up, in map tiles.
"""
import bpy
from mathutils import Vector

Bones = dict[str, tuple[str | None, Vector, Vector]]


def choose(item) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    item.select_set(True)
    bpy.context.view_layer.objects.active = item


def add_bones(body, bones: Bones, thick: dict[str, float], *worn):
    """bones: name: (parent, where it starts, where it ends).

    thick: how thick the body is around a bone, in tiles; "left_" and "right_" are left out of the names.
    worn: tusks and other things that already know their bone.
    """
    data = bpy.data.armatures.new("bones")
    armature = bpy.data.objects.new("bones", data)
    bpy.context.collection.objects.link(armature)
    choose(armature)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (parent, start, end) in bones.items():
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = start, end
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    _give_to_bones(body, bones, thick)
    for item in (body, *worn):
        item.parent = armature
        item.modifiers.new("Bones", "ARMATURE").object = armature
    return armature


def _distance(point: Vector, start: Vector, end: Vector) -> float:
    way = end - start
    part = min(max((point - start).dot(way) / way.length_squared, 0), 1)
    return (point - start - way * part).length


def _give_to_bones(body, bones: Bones, thick: dict[str, float]) -> None:
    """A point belongs to the bone that it is deepest in. The closest four are enough for the graphics card."""
    groups = {name: body.vertex_groups.new(name=name) for name in bones}
    shares = []
    for vertex in body.data.vertices:
        near = {}
        for name, (_, start, end) in bones.items():
            side, _, part = name.partition("_")
            is_paired = side in ("left", "right")
            if is_paired and vertex.co.x * (1 if side == "left" else -1) < 0:
                continue  # legs never pull the other side
            near[name] = (thick[part if is_paired else name] / max(_distance(vertex.co, start, end), 0.004)) ** 5
        shares.append(near)

    # Neighbours share their bones, so joints bend softly.
    neighbours = [[] for _ in body.data.vertices]
    for edge in body.data.edges:
        a, b = edge.vertices
        neighbours[a].append(b)
        neighbours[b].append(a)
    shares = [{name: value / sum(near.values()) for name, value in near.items()} for near in shares]
    for _ in range(5):
        smoother = []
        for i, near in enumerate(shares):
            mixed = {name: value * 0.5 for name, value in near.items()}
            for other in neighbours[i]:
                for name, value in shares[other].items():
                    mixed[name] = mixed.get(name, 0) + value * 0.5 / len(neighbours[i])
            smoother.append(mixed)
        shares = smoother
    for i, near in enumerate(shares):
        best = sorted(near.items(), key=lambda pair: -pair[1])[:4]
        whole = sum(value for _, value in best)
        for name, value in best:
            if value / whole > 0.01:
                groups[name].add([i], value / whole, "REPLACE")
