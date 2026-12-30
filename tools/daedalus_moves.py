"""How Daedalus cuts a stone with a hammer and a chisel, how he listens with them in his hands, and how he lowers his head.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
The game knows these frames too: see client/scenes/daedalus.py. The stone is in client/world/labyrinth_door.py.
"""
from math import cos, radians, sin

from hero_poses import Poser
from mathutils import Vector

STONE_TOP = 0.91
CHISEL = Vector((0.16, 0.90, -0.36)).normalized()  # from its edge to its other end
CHISEL_BELOW, CHISEL_ABOVE = 0.115, 0.110  # from the hand to both ends
HEAD_AT, HEAD_HALF = 0.22, 0.055  # of the hammer: from the hand to the middle of the head, and from there to its face
HANDLE = Vector((0.30, 0.0, 0.95))
HANDLE = (HANDLE - CHISEL * HANDLE.dot(CHISEL)).normalized()  # when it hits, it is square to the chisel
RAISED = 58  # degrees
PALM = HANDLE.cross(-CHISEL)  # the right one looks here all the time

# at: the edge of the chisel. rise: 0 = the hammer touches the chisel, 1 = it is up.
HITS = dict(
    hips=(0, -0.012, 0), lean=9, twist=4, nod=27, yaw=0, left_foot=(0.02, 0, 0.06), right_foot=(-0.03, 0, -0.07), left_heel=0, right_heel=0,
    left_out=10, right_out=14, at=(0.06, STONE_TOP, 0.41), rise=0.0,
)
RAISES = dict(HITS, rise=1.0, lean=8, twist=1)
LOOKS = dict(HITS, rise=0.55, lean=13, nod=33, twist=2)
MOVES = dict(LOOKS, at=(0.045, STONE_TOP + 0.012, 0.395))
CHISEL_KEYS = {  # four blows, and then he looks at what he has done and moves the chisel a little
    1: HITS, 9: RAISES, 14: HITS, 23: RAISES, 28: HITS, 37: RAISES, 42: HITS, 51: RAISES, 56: HITS, 68: LOOKS, 78: MOVES, 87: LOOKS, 97: HITS,
}

STANDS = dict(
    hips=(0, 0, 0), lean=1, twist=0, nod=2, yaw=0, left_foot=(0, 0, 0), right_foot=(0, 0, 0), left_heel=0, right_heel=0, left_out=8, right_out=8,
    left=(0.17, 0.99, 0.24), right=(-0.28, 0.90, 0.09),
)
BREATHES = dict(STANDS, lean=-0.5, nod=1, left=(0.173, 0.998, 0.24), right=(-0.285, 0.908, 0.09))
LISTEN_KEYS = {1: STANDS, 41: BREATHES, 89: STANDS}
SAD = dict(STANDS, lean=7, nod=36, hips=(0, -0.008, 0), left=(0.17, 0.96, 0.26), right=(-0.265, 0.875, 0.15))
GRIEVE_KEYS = {1: SAD, 45: dict(SAD, lean=6, nod=35), 89: SAD}


def make_mason_moves(poser: Poser) -> dict[str, object]:
    def cut(hands):
        edge = Vector(hands["at"])
        poser.put_hand("Left", tuple(edge + CHISEL * CHISEL_BELOW), tuple(CHISEL), elbow=(0.8, -0.6, -0.4), closed=0.95, thumb=1, palm_way=(-0.9, 0, -0.35), patient=True)
        rise = max(hands["rise"], 0) ** 0.6  # it comes down quicker and quicker, and jumps back from the chisel
        angle = radians(RAISED) * rise
        way = HANDLE * cos(angle) + CHISEL * sin(angle)
        down = -CHISEL * cos(angle) + HANDLE * sin(angle)
        hand = edge + CHISEL * (CHISEL_BELOW + CHISEL_ABOVE + HEAD_HALF) - HANDLE * HEAD_AT + Vector((-0.02, 0.10, -0.03)) * rise
        poser.put_hand("Right", tuple(hand), tuple(way), elbow=(-0.75, -0.8, -0.3), closed=1.0, thumb=1, palm_way=tuple(way.cross(down)), patient=True)

    def hold(hands):
        """The hammer hangs in the right hand. The left one keeps the chisel before him, or it would go into the stone at his side."""
        poser.put_hand("Left", hands["left"], (-0.45, 0.25, 0.86), elbow=(0.7, -0.5, -0.5), closed=0.95, thumb=1, palm_way=(-1, 0, 0), patient=True)
        poser.put_hand("Right", hands["right"], (0, -0.35, 0.94), elbow=(-0.7, -0.4, -0.5), closed=1.0, thumb=1, palm_way=(1, 0, 0), patient=True)

    return {
        "chisel": poser.make("chisel", CHISEL_KEYS, cut), "listen": poser.make("listen", LISTEN_KEYS, hold), "grieve": poser.make("grieve", GRIEVE_KEYS, hold),
    }
