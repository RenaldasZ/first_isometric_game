"""Makes our heroes move like the people in the recordings.

A recorded person has other bones than our hero. So only directions are copied: where every part of
the body points. The lengths of arms and legs stay our own.
"""
from dataclasses import dataclass
from math import atan2, degrees, radians

from hero_poses import KNEE_WAY, LIMBS, Poser, update
from mathutils import Matrix, Quaternion, Vector
from recordings import FRAMES_PER_SECOND, Recording

# Our bone: the recorded joint that turns the same part of the body.
BODY = {
    "Hips": "Hips", "Spine": "LowerBack", "Spine1": "Spine", "Spine2": "Spine1", "Neck": "Neck1", "Head": "Head",
    "LeftShoulder": "LeftShoulder", "RightShoulder": "RightShoulder",
}
SURE_BEND = 0.5  # how far an elbow has to be bent before its direction can be trusted
UP = Vector((0, 1, 0))
FEET_OUT = 6  # degrees
ON_GROUND = 0.5  # in the units of the recording: lower toes are on the ground


@dataclass
class Moment:
    """How the body is at one moment."""

    hips: Vector  # tiles; from the ground, and from the place where the person would be at an even speed
    turns: dict[str, Quaternion]

    def mixed(self, other: "Moment", part: float) -> "Moment":
        """part: 0 = this moment, 1 = the other one."""
        return Moment(
            self.hips.lerp(other.hips, part),
            {name: turn.slerp(other.turns[name], part) for name, turn in self.turns.items()},
        )

    def with_calm_head(self, part: float) -> "Moment":
        """The head turns less. part: how much of its turning is left."""
        chest = self.turns["Spine1"]
        return Moment(self.hips, {
            name: chest.slerp(turn, part) if name in ("Neck1", "Head") else turn for name, turn in self.turns.items()
        })


class Follower:
    """One piece of a recording that repeats without a visible seam."""

    def __init__(self, poser: Poser, recording: Recording, start: int, length: int, seam: int,
                 stands: bool = False) -> None:
        """start, length and seam are frames. During the seam, the end slowly turns into what was before the start.

        stands: the feet stay in their places. Then everything is measured from the point between them.
        """
        self.poser = poser
        self.recording = recording
        self.start, self.length, self.seam = start, length, seam
        own_leg = sum((poser.place(b) - poser.place(a)).length for a, b in (("LeftUpLeg", "LeftLeg"), ("LeftLeg", "LeftFoot")))
        their_leg = sum(recording.offsets[name].length for name in ("LeftLeg", "LeftFoot"))
        self.size = own_leg / their_leg
        first, last = (recording.pose(start + part)[0]["Hips"] for part in (0, length))
        self.travel = Vector() if stands else (last - first) * Vector((1, 0, 1))
        self.middle = self._between_feet() if stands else self._middle()
        self.facing = self._facing()
        self.bends = {limb: self._learn_bend(limb) for limb in LIMBS}
        self.globals = self._standing_turns()
        self.feet_out = {side: self._learn_foot(side) for side in ("Left", "Right")}

    @property
    def seconds(self) -> float:
        return self.length / FRAMES_PER_SECOND

    @property
    def speed(self) -> float:
        """Tiles per second."""
        return self.travel.length * self.size / self.seconds

    def _middle(self) -> Vector:
        total = Vector()
        for i in range(self.length):
            total += self.recording.pose(self.start + i)[0]["Hips"] - self.travel * (i / self.length)
        return total / self.length * Vector((1, 0, 1))

    def _between_feet(self) -> Vector:
        places, _ = self.recording.pose(self.start)
        return (places["LeftFoot"] + places["RightFoot"]) / 2 * Vector((1, 0, 1))

    def _facing(self) -> Matrix:
        """Turns the person so that he looks or runs forward."""
        way = self.travel
        if way.length < 10:  # stands in one place
            way = Vector()
            for i in range(0, self.length, 10):
                way += self.recording.pose(self.start + i)[1]["Hips"] @ Vector((0, 0, 1))
        return Matrix.Rotation(-atan2(way.x, way.z), 3, "Y")

    def _learn_bend(self, limb: str) -> Vector:
        """To which side of the upper bone the elbow or knee bends."""
        upper, lower, end = LIMBS[limb]
        best = Vector((0, 0, 0))
        for frame in range(1, self.recording.length, 3):
            _, turns = self.recording.pose(frame)
            along, way = self.recording.offsets[lower].normalized(), self.recording.offsets[end].normalized()
            local = turns[upper].transposed() @ turns[lower] @ way
            local -= along * local.dot(along)
            if local.length > best.length:
                best = local
        return best.normalized()

    def _learn_foot(self, side: str) -> float:
        """How much to turn the foot around the shin, so that it steps on the ground pointing FEET_OUT.

        Every person has an own habit, and this one stepped with the toes inward.
        """
        steps = []
        for i in range(0, self.length, 2):
            places, turns = self.recording.pose(self.start + i)
            shin = self.facing @ (places[f"{side}Leg"] - places[f"{side}Foot"])
            toes = self.facing @ turns[f"{side}Foot"] @ self.poser.feet_ways[side]
            steps.append((places[f"{side}ToeBase"].y, shin, toes))
        lowest = min(height for height, _, _ in steps)
        out = FEET_OUT - self.poser.toes_out
        wanted = radians(out if side == "Left" else -out)
        turned = 0.0
        for _ in range(6):  # the shin is not quite upright, so come closer step by step
            way = Vector()
            for height, shin, toes in steps:
                if height < lowest + ON_GROUND:
                    way += Matrix.Rotation(turned, 3, shin) @ toes
            turned += wanted - atan2(way.x, way.z)
        return turned

    def _standing_turns(self) -> dict[str, Matrix]:
        self.poser.stand_straight()
        return {name: self.poser.bone(name).matrix.to_3x3() for name in BODY}

    def exact(self, frame: float) -> Moment:
        """How the body is at this frame of the recording."""
        frame = min(max(round(frame), 0), self.recording.length - 1)
        places, turns = self.recording.pose(frame)
        hips = places["Hips"] - self.middle - self.travel * ((frame - self.start) / self.length)
        return Moment(
            self.facing @ hips * self.size,
            {name: (self.facing @ turn).to_quaternion() for name, turn in turns.items()},
        )

    def moment(self, phase: float) -> Moment:
        """phase goes from 0 to 1 during the whole piece."""
        i = phase % 1 * self.length
        now = self.exact(self.start + i)
        part = (i - (self.length - self.seam)) / max(self.seam, 1)
        if not self.seam or part <= 0:
            return now
        part = part * part * (3 - 2 * part)
        before = self.exact(self.start + i - self.length)
        return now.mixed(before, part)

    # --- Showing it on our hero ---

    def apply(self, moment: Moment, sink: float = 0.0, arms_out: float = 0.0) -> None:
        """sink: how much lower the hips are than recorded. arms_out: degrees, for a body with wider muscles."""
        poser = self.poser
        poser.stand_straight()
        hips = poser.bone("Hips")
        hips.matrix = Matrix.Translation((moment.hips - UP * sink) / poser.size) @ hips.matrix.to_3x3().to_4x4()
        update()
        for name, theirs in BODY.items():
            b = poser.bone(name)
            turned = moment.turns[theirs].to_matrix() @ self.globals[name]
            b.matrix = Matrix.Translation(b.head) @ turned.to_4x4()
            update()
        for side, out in (("Left", 1), ("Right", -1)):
            self._follow_limb(moment, f"{side}Leg")
            self._follow_foot(moment, side)
            self._follow_limb(moment, f"{side}Arm", Matrix.Rotation(-0.0174533 * arms_out * -out, 3, "Z"))

    def _follow_limb(self, moment: Moment, limb: str, extra: Matrix | None = None) -> None:
        upper, lower, end = LIMBS[limb]
        poser, offsets = self.poser, self.recording.offsets
        way1 = moment.turns[upper] @ offsets[lower].normalized()
        way2 = moment.turns[lower] @ offsets[end].normalized()
        hinge = moment.turns[upper] @ self.bends[limb]
        if extra:
            way1, way2, hinge = extra @ way1, extra @ way2, extra @ hinge
        real = way2 - way1 * way2.dot(way1)
        trust = min(real.length / SURE_BEND, 1.0)
        bends_to = real.normalized() * trust + hinge * (1 - trust) if real.length > 0.01 else hinge
        long1 = (poser.place(lower) - poser.place(upper)).length
        long2 = (poser.place(end) - poser.place(lower)).length
        # _bend wants to know where the middle joint is, which is the opposite of where the lower bone turns.
        poser._bend(limb, poser.place(upper) + way1 * long1 + way2 * long2, -bends_to)

    def _follow_foot(self, moment: Moment, side: str) -> None:
        foot = self.poser.bone(f"{side}Foot")
        shin = self.poser.place(f"{side}Leg") - self.poser.place(f"{side}Foot")
        out = Matrix.Rotation(self.feet_out[side], 3, shin)
        turned = out @ moment.turns[f"{side}Foot"].to_matrix() @ self.poser.foot_turns[side]
        foot.matrix = Matrix.Translation(foot.head) @ turned.to_4x4()
        update()

    def lowest(self) -> float:
        """How high the lowest foot is above the ground."""
        poser = self.poser
        return min(
            poser.place(f"{side}{part}").y - poser.rest_heights[part]
            for side in ("Left", "Right") for part in ("Foot", "ToeBase")
        )

    def bend_toes(self) -> None:
        """Toes on the ground stay flat while the heel goes up."""
        for side in ("Left", "Right"):
            ankle, toe = self.poser.place(f"{side}Foot"), self.poser.place(f"{side}ToeBase")
            way = toe - ankle
            down = degrees(atan2(-way.y, (way.x ** 2 + way.z ** 2) ** 0.5)) - self.poser.foot_slope
            height = toe.y - self.poser.rest_heights["ToeBase"]
            near = min(max(1 - height / 0.10, 0), 1)
            if down > 0 and near > 0:
                self.poser.turn(f"{side}ToeBase", -min(down, 55) * near, way.cross(UP).normalized() * -1)

    def heel(self, side: str) -> float:
        """How many degrees the heel is up now."""
        way = self.poser.place(f"{side}ToeBase") - self.poser.place(f"{side}Foot")
        return max(degrees(atan2(-way.y, (way.x ** 2 + way.z ** 2) ** 0.5)) - self.poser.foot_slope, 0)

    def average_feet(self, sink: float, moments: int = 8) -> dict[str, tuple[Vector, float]]:
        """The usual place of each foot and how high its heel is, for someone who does not step."""
        feet = {side: (Vector(), 0.0) for side in ("Left", "Right")}
        for i in range(moments):
            self.apply(self.moment(i / moments), sink)
            for side, (place, heel) in feet.items():
                feet[side] = (place + self.poser.place(f"{side}Foot") / moments, heel + self.heel(side) / moments)
        return {side: (place * Vector((1, 0, 1)), heel) for side, (place, heel) in feet.items()}

    def find_sink(self, frames: int) -> float:
        """How much to lower the body, so its feet just touch the ground."""
        heights = []
        for i in range(frames):
            self.apply(self.moment(i / frames))
            heights.append(self.lowest())
        return min(heights)


def find_loop(recording: Recording, shortest: int, longest: int, seam: int) -> tuple[int, int, float]:
    """The start and length of the piece whose end is most like its start."""
    names = [name for name in recording.parents if not name.endswith("End") and "Thumb" not in name and "Finger" not in name]

    def shape(frame: int) -> list[Vector]:
        places, _ = recording.pose(frame)
        return [places[name] - places["Hips"] for name in names] + [Vector((0, places["Hips"].y, 0))]

    shapes = {i: shape(i) for i in range(1, recording.length)}

    def difference(a: int, b: int) -> float:
        return sum((x - y).length for x, y in zip(shapes[a], shapes[b])) / len(names)

    best = (0, 0, 1e9)
    for start in range(seam + 1, recording.length - shortest, 2):
        for length in range(shortest, min(longest, recording.length - 1 - start), 2):
            worst = sum(difference(start - back, start + length - back) for back in (0, seam // 2, seam)) / 3
            if worst < best[2]:
                best = (start, length, worst)
    return best
