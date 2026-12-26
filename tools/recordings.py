"""Reads movements of real people, recorded with cameras (BVH files).

The recordings come from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.
Used by hero_moves.py inside Blender. Directions are the same as in hero_poses.py: X left, Y up, Z forward.
"""
from math import radians
from pathlib import Path

from mathutils import Matrix, Vector

FRAMES_PER_SECOND = 120
MIRROR = Matrix.Diagonal((-1, 1, 1))


def _other_side(name: str) -> str:
    """LeftArm -> RightArm, RHipJoint -> LHipJoint."""
    for one, other in (("Left", "Right"), ("Right", "Left"), ("LHip", "RHip"), ("RHip", "LHip"),
                       ("LThumb", "RThumb"), ("RThumb", "LThumb")):
        if name.startswith(one):
            return other + name[len(one):]
    return name


class Recording:
    def __init__(self, path: Path, is_mirrored: bool = False) -> None:
        """is_mirrored: the person does everything with the other hand and the other leg."""
        words = iter(path.read_text().split())
        self.parents: dict[str, str | None] = {}
        self.offsets: dict[str, Vector] = {}
        self.channels: list[tuple[str, str]] = []  # (joint, what changes), in the order of the numbers
        open_joints: list[str] = []
        for word in words:
            if word in ("ROOT", "JOINT", "End"):
                name = next(words)
                if word == "End":
                    name = f"{open_joints[-1]}End"
                self.parents[name] = open_joints[-1] if open_joints else None
                next(words)  # {
                open_joints.append(name)
            elif word == "}":
                open_joints.pop()
            elif word == "OFFSET":
                self.offsets[open_joints[-1]] = Vector(float(next(words)) for _ in range(3))
            elif word == "CHANNELS":
                self.channels += [(open_joints[-1], next(words)) for _ in range(int(next(words)))]
            elif word == "MOTION":
                break
        next(words)  # Frames:
        self.length = int(next(words))
        for _ in range(3):  # Frame Time: 0.0083333
            next(words)
        numbers = [float(word) for word in words]
        size = len(self.channels)
        self.rows = [numbers[i:i + size] for i in range(0, self.length * size, size)]
        self._own_offsets = self.offsets
        self.is_mirrored = is_mirrored
        if is_mirrored:
            self.offsets = {_other_side(name): MIRROR @ offset for name, offset in self.offsets.items()}

    def pose(self, frame: int) -> tuple[dict[str, Vector], dict[str, Matrix]]:
        """Where every joint is and how it is turned."""
        moved, turned = {}, {name: Matrix.Identity(3) for name in self.parents}
        for (name, what), value in zip(self.channels, self.rows[frame]):
            axis = what[0]
            if what.endswith("position"):
                moved.setdefault(name, Vector())["XYZ".index(axis)] = value
            else:
                turned[name] = turned[name] @ Matrix.Rotation(radians(value), 3, axis)
        places: dict[str, Vector] = {}
        for name, parent in self.parents.items():
            if parent is None:
                places[name] = moved[name]
            else:
                places[name] = places[parent] + turned[parent] @ self._own_offsets[name]
                turned[name] = turned[parent] @ turned[name]
        if self.is_mirrored:
            places = {_other_side(name): MIRROR @ place for name, place in places.items()}
            turned = {_other_side(name): MIRROR @ turn @ MIRROR for name, turn in turned.items()}
        return places, turned
