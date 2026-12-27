"""A head with real eyes, eyelids and ears for the hero's body.

The body from Mixamo has only hollows instead of eyes, which is enough for a cyclops, but not for people.
The head is made with MPFB, like the heroine, and its neck is joined to the hero's neck.

Used by convert_hero.py, runs inside Blender.
"""
import random
from math import cos, pi, sin
from pathlib import Path

import bpy
from bl_ext.user_default import mpfb
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService
from hero_outfit import Part, smooth
from heroine_outfit import Head, Woman, add_lock, make_face, make_loose_hair, near
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

TOP, MIDDLE_Y = 1.752, -0.015  # where the hero's head is
SEAM, BLEND = 1.487, 0.030  # height of the cut on the neck, and above it how far the two necks change into each other
STUBBLE = 0.05  # blue color of the skin where a beard could grow; more would mean another material
CAUCASIAN = {"asian": 0.0, "caucasian": 1.0, "african": 0.0}

HIS_SHAPE = {
    "gender": 1.0, "age": 0.47, "muscle": 0.62, "weight": 0.38, "proportions": 1.0, "height": 0.5,
    "cupsize": 0.5, "firmness": 0.5, "race": CAUCASIAN,
}
HIS_DETAILS = {
    "eyes/l-eye-scale-incr": 0.35, "eyes/r-eye-scale-incr": 0.35, "eyes/l-eye-bag-decr": 0.5, "eyes/r-eye-bag-decr": 0.5,
    "nose/nose-scale-horiz-decr": 0.2, "nose/nose-greek-incr": 0.35, "nose/nose-point-width-decr": 0.25,
    "chin/chin-width-incr": 0.25, "chin/chin-prominent-incr": 0.25, "chin/chin-bones-incr": 0.35,
    "cheek/l-cheek-bones-incr": 0.35, "cheek/r-cheek-bones-incr": 0.35,
    "cheek/l-cheek-volume-decr": 0.25, "cheek/r-cheek-volume-decr": 0.25,
    "mouth/mouth-lowerlip-volume-incr": 0.2, "mouth/mouth-angles-up": 0.2, "head/head-age-decr": 0.3,
}


class HeroBody:
    """The skin of the hero's own body: where it is, and which bones move it."""

    def __init__(self, body):
        self.points = [body.matrix_world @ v.co for v in body.data.vertices]
        turned = body.matrix_world.to_3x3().normalized()
        self.normals = [(turned @ v.normal).normalized() for v in body.data.vertices]
        names = {group.index: group.name.split(":")[-1] for group in body.vertex_groups}
        self.weights = [{names[g.group]: g.weight for g in v.groups if g.weight > 0.001} for v in body.data.vertices]
        body.data.calc_loop_triangles()
        self.faces = [tuple(t.vertices) for t in body.data.loop_triangles]
        self.tree = BVHTree.FromPolygons(self.points, self.faces)
        arms = [i for i, w in enumerate(self.weights) if sum(v for n, v in w.items() if "Arm" in n or "Hand" in n) > 0.3]
        arms = set(arms)
        self.trunk_tree = BVHTree.FromPolygons(self.points, [f for f in self.faces if not arms.intersection(f)])

    def nearest(self, point):
        """The closest place on the skin, its normal and its bones."""
        spot, _, index, _ = self.tree.find_nearest(point)
        shares = {}
        for i in self.faces[index]:
            shares[i] = 1 / ((self.points[i] - spot).length + 0.0005)
        total = sum(shares.values())
        normal = sum((self.normals[i] * share for i, share in shares.items()), Vector()).normalized()
        weights = {}
        for i, share in shares.items():
            for name, weight in self.weights[i].items():
                weights[name] = weights.get(name, 0) + weight * share / total
        return spot, normal, weights


class NewPerson(Woman):
    """Someone from MPFB with the head in the same place as the hero's, whose hair falls on the hero's back."""

    def __init__(self, shape, details, hero: HeroBody):
        human = HumanService.create_human(macro_detail_dict=shape, scale=0.1)
        for name, weight in details.items():
            file = Path(mpfb.__file__).parent / "data" / "targets" / f"{name}.target.gz"
            TargetService.load_target(human, str(file), weight=weight, name=name.split("/")[1])
        human.shape_key_add(name="size", from_mix=True)
        ids = {group.index: group.name for group in human.vertex_groups}
        skin = [
            human.data.shape_keys.key_blocks["size"].data[v.index].co for v in human.data.vertices
            if any(ids[g.group] == "body" for g in v.groups)
        ]
        height = max(p.z for p in skin) - min(p.z for p in skin)
        scale = 1.75 / height * 0.955
        crown = [p for p in skin if p.z > max(q.z for q in skin) - 0.06 * height]
        middle = (min(p.y for p in crown) + max(p.y for p in crown)) / 2
        human.matrix_world = Matrix.Translation(
            (0, MIDDLE_Y - middle * scale, TOP - max(p.z for p in skin) * scale)
        ) @ Matrix.Scale(scale, 4)
        human.shape_key_remove(human.data.shape_keys.key_blocks["size"])
        bpy.context.view_layer.update()
        super().__init__(human)
        bpy.data.objects.remove(human)
        self.hero = hero
        self.trunk_tree = hero.trunk_tree

    def bones_near(self, point):
        return self.hero.nearest(point)[2]


def make_head(name, person: NewPerson, body, armature, lips, cheeks, stubble=0.0):
    """The head and the upper half of the neck."""
    part, hero, copies, normals = Part(name), person.hero, {}, []
    height = max(p.z for p in hero.points)
    eye = person.eye
    cheek = eye + Vector((eye.x * 0.35, 0, -0.039))
    mouth = [person.points[i] for i in person.of("lips", 0.5)]
    mouth = sum(mouth, Vector()) / len(mouth)

    def beard(p):
        below_nose = smooth(mouth.z + 0.022, mouth.z + 0.008, p.z - 0.30 * max(abs(p.x) - 0.03, 0))
        side = smooth(eye.y + 0.10, eye.y + 0.06, p.y)
        return below_nose * side * smooth(SEAM + 0.005, SEAM + 0.05, p.z)

    for face in person.skin:
        if max(person.points[i].z for i in face) < SEAM or max(abs(person.points[i].x) for i in face) > 0.12:
            continue
        for i in face:
            if i in copies:
                continue
            p, normal = person.points[i], person.normals[i]
            spot, its_normal, weights = hero.nearest(p)
            mine = smooth(SEAM + 0.004, SEAM + BLEND, p.z)
            p, normal = spot.lerp(p, mine), its_normal.lerp(normal, mine).normalized()
            on_head = smooth(SEAM + 0.01, SEAM + 0.055, p.z)
            weights = {bone: w * (1 - on_head) for bone, w in weights.items()}
            weights["Head"] = weights.get("Head", 0) + on_head
            left = Vector((abs(p.x), p.y, p.z))
            red = max(cheeks * near(left, cheek, 0.026), lips * person.groups[i].get("lips", 0))
            grows = stubble * beard(p) * (1 - min(person.groups[i].get("lips", 0) * 1.5, 1))
            copies[i] = part.add(p, (p.z / height, 0, STUBBLE * grows, 1 - red), weights)
            normals.append(normal)
        part.faces.append(tuple(copies[i] for i in face))
    head = part.finish(body, armature)
    back = body.matrix_world.to_3x3().normalized().transposed()
    head.data.normals_split_custom_set_from_vertices([back @ normal for normal in normals])
    return head


def split_head(body):
    """Cut the old head off the body. It stays as a separate part, for a cyclops."""
    normals = [v.normal.copy() for v in body.data.vertices]
    heights = [(body.matrix_world @ v.co).z for v in body.data.vertices]
    near_neck = [abs((body.matrix_world @ v.co).x) < 0.12 for v in body.data.vertices]
    head = body.copy()
    head.data = body.data.copy()
    head.name = head.data.name = "plain_head"
    bpy.context.scene.collection.objects.link(head)
    for item, keeps_head in ((head, True), (body, False)):
        mesh = item.data
        for polygon in mesh.polygons:
            is_head = all(heights[i] > SEAM + 0.004 and near_neck[i] for i in polygon.vertices)
            polygon.select = is_head != keeps_head
        used = {i for polygon in mesh.polygons if not polygon.select for i in polygon.vertices}
        for vertex in mesh.vertices:
            vertex.select = vertex.index not in used
        for edge in mesh.edges:
            edge.select = not used.issuperset(edge.vertices)
        bpy.ops.object.select_all(action="DESELECT")
        item.select_set(True)
        bpy.context.view_layer.objects.active = item
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.object.mode_set(mode="OBJECT")
        for polygon in mesh.polygons:
            is_head = all(heights[i] > SEAM + 0.004 and near_neck[i] for i in polygon.vertices)
            polygon.select = is_head != keeps_head
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.delete(type="FACE")
        bpy.ops.object.mode_set(mode="OBJECT")
        kept = [normals[i] for i in sorted(used)]
        assert len(kept) == len(mesh.vertices), "the vertices are in another order now"
        mesh.normals_split_custom_set_from_vertices(kept)
    return head


# --- His hair ---

def make_short_hair(person):
    """Thick wavy hair. It grows out of the crown to all sides, and over the forehead to one side."""
    rng = random.Random(8)
    part, head = Part("short_hair"), Head(person)
    head.add_cap(part)
    crown = Vector((0.12, 0.50, 0.86)).normalized()
    only_head = {"Head": 1}
    places, areas = [], []
    for face in person.skin:
        if head.scalp.issuperset(face):
            a, b, c = (person.points[i] for i in face[:3])
            places.append(face)
            areas.append((b - a).cross(c - a).length)
    for face in rng.choices(places, areas, k=1500):
        shares = [rng.random() for _ in face]
        spot = sum((person.points[i] * share for i, share in zip(face, shares)), Vector()) / sum(shares)
        start = (spot - head.middle).normalized()
        flow = (start - crown * start.dot(crown)).normalized()  # away from the crown
        front = smooth(0.30, 0.80, -start.y) * smooth(0.0, 0.5, start.z)
        flow = (flow + Vector((0.9 * front, 0, 0)) + Vector((0, 0.35, -0.6)) * (1 - front)).normalized()
        flow = (flow + Vector([rng.gauss(0, 0.16) for _ in range(3)])).normalized()
        flow = (flow - start * flow.dot(start)).normalized()
        low = smooth(0.15, -0.35, start.z)  # short at the ears and on the neck
        long = rng.uniform(0.45, 0.80) * (1 - 0.62 * low) * (1 - 0.42 * front)
        lift = rng.uniform(0.004, 0.021) * (1 - 0.70 * low)
        shade, wave = rng.random(), rng.uniform(-0.8, 0.8) + 9 * start.x
        side = start.cross(flow).normalized()
        path = []
        for k in range(9):
            t = k / 8
            way = start * cos(long * t) + flow * sin(long * t) + side * 0.055 * sin(wave + t * 6.5) * t
            path.append(head.surface(way, 0.004 + lift * (0.75 + 0.25 * sin(pi * t)) * (1 - 0.35 * t)))
        wide = rng.uniform(0.0028, 0.0060) * (1 - 0.3 * low)
        add_lock(
            part, path, head.middle, lambda t: wide * smooth(-0.15, 0.2, t) * (1 - 0.9 * smooth(0.35, 1, t)) + 0.0002,
            shade, lambda t: 0.22 + 0.42 * smooth(0, 0.6, t), lambda p: only_head,
        )
    return part


def add_heads(body, armature):
    """Call in the rest pose, after the clothes are made. Returns the new parts."""
    hero = HeroBody(body)
    he = NewPerson(HIS_SHAPE, HIS_DETAILS, hero)
    parts = [
        make_head("head", he, body, armature, lips=0.42, cheeks=0.12, stubble=1.0),
        make_face(he, "face", brow_hairs=330, brow_width=0.0030, brow_arch=0.7, brow_height=0.0205, brow_drop=-0.0005).finish(body, armature),
        make_short_hair(he).finish(body, armature),
        make_loose_hair(he, end=1.44, in_front=0.0, locks=380).finish(body, armature),
    ]
    return [*parts, split_head(body)]
