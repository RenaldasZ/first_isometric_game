"""The young people from Athens who wait in the labyrinth: seven boys and seven girls. There is one model of each.

The game gives everybody their own colors, size and hair, see client/world/looks.py. They are barefoot and wear simple
tunics. The same two models stand in the crowd before the palace.

Used by convert_heroine.py, runs inside Blender.
"""
from hero_outfit import make_skirt
from heroine_outfit import Woman, dress_woman, make_body, make_face, make_loose_hair, make_ponytail, make_top
from icarus_outfit import free_the_lap
from theseus_outfit import inside_tunic, make_hair
from mathutils import Vector

WAIST, HIS_HEM, HER_HEM = 1.03, 0.56, 0.42


def _middle_of_waist(person) -> float:
    around = [person.points[i].y for i in person.of("body") if abs(person.points[i].z - WAIST) < 0.02 and person.arm(i) < 0.1]
    return (min(around) + max(around)) / 2


def dress_athenian_man(human, armature):
    """Call in the rest pose. Returns all parts of the model, the body first."""
    person = Woman(human)  # the class is called so, but it knows any body from MPFB
    mouth = [person.points[i] for i in person.of("lips", 0.5)]
    person.mouth = sum(mouth, Vector()) / len(mouth)
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    parts = [
        make_body(person, joints, HIS_HEM, WAIST, inside_tunic), make_face(person, brow_hairs=300, brow_width=0.0027),
        make_hair(person), make_top(person, inside_tunic, WAIST),
    ]
    finished = [part.finish(human, armature) for part in parts]
    center_y = _middle_of_waist(person)
    skirt, belt = make_skirt(person.trunk_tree, center_y, human, armature, WAIST, HIS_HEM, loose=0.8)
    free_the_lap(armature, skirt, center_y)
    return [*finished, skirt, belt]


def dress_athenian_woman(human, armature):
    parts = dress_woman(
        human, armature, lambda woman: [make_loose_hair(woman), make_ponytail(woman)], HER_HEM, loose=0.35, hips_at=0.45, flare=0.045,
    )
    skirt = next(part for part in parts if part.name.startswith("skirt"))
    points = [skirt.matrix_world @ vertex.co for vertex in skirt.data.vertices]
    free_the_lap(armature, skirt, (min(p.y for p in points) + max(p.y for p in points)) / 2)
    return parts
