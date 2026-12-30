"""Builds the hero's poses: says where the hands and feet are, and bends elbows and knees like a human's.

Used by convert_hero.py and convert_heroine.py inside Blender. All places are (left, up, forward) in map tiles,
measured from the ground between the feet. X is to the hero's left, Y is up, Z is forward.
"""
from math import asin, atan2, cos, degrees, pi, radians, sin

import bpy
from mathutils import Matrix, Quaternion, Vector

X, Y, Z = "X", "Y", "Z"
LIMBS = {  # name: upper bone, lower bone, end bone
    "LeftArm": ("LeftArm", "LeftForeArm", "LeftHand"),
    "RightArm": ("RightArm", "RightForeArm", "RightHand"),
    "LeftLeg": ("LeftUpLeg", "LeftLeg", "LeftFoot"),
    "RightLeg": ("RightUpLeg", "RightLeg", "RightFoot"),
}
# Where elbows and knees point.
ELBOW_WAYS = {"Left": Vector((0.8, -0.5, -0.5)), "Right": Vector((-0.8, -0.5, -0.5))}
KNEE_WAY = Vector((0, 0, 1))
# How a hand holds a shaft. In map tiles.
FINGERS = ("Index", "Middle", "Ring", "Pinky")
PALM_THICKNESS = 0.014
FINGER_THICKNESS = 0.008
SHAFT_THICKNESS = 0.019
WRIST_BENDS = 36  # degrees at most


def update() -> None:
    bpy.context.view_layer.update()


def basis(first: Vector, second: Vector) -> Matrix:
    """A turned coordinate system whose first two axes are the given ones."""
    return Matrix((first, second, first.cross(second))).transposed()


class Poser:
    """Moves the bones of one armature. Create it while the walk animation is still playing."""

    def __init__(self, armature, scene, share: float = 1.0, toes_out: float = 0.0) -> None:
        """share: how tall this body is compared with the hero. All places are given as if it was his.

        toes_out: how many degrees the foot that we see points more outward than its bone.
        """
        self.share = share
        self.toes_out = toes_out
        self.armature = armature
        self.scene = scene
        self.bones = armature.pose.bones
        self.size = armature.matrix_world.to_scale().x / share  # bones are measured in other units
        self.bend_ways = self._learn_bend_ways()
        self.standing: dict[str, Matrix] = {}
        self.standing_turns: dict[str, Matrix] = {}  # the same, but seen from the ground
        self.feet: dict[str, Vector] = {}
        self.rest_heights: dict[str, float] = {}
        self.foot_turns: dict[str, Matrix] = {}
        self.feet_ways: dict[str, Vector] = {}  # from the ankle to the toes
        self.foot_slope = 0.0  # degrees; how much a foot goes down from the ankle to the toes while standing
        self.straight: dict[str, Matrix] = {}  # standing with the arms to the sides, as the model was made
        self.fists: dict[str, Quaternion] = {}  # the fingers around a shaft
        self._last_turns: dict[str, Quaternion] = {}
        self._thumb_ways: dict[str, int] = {}
        # A handle may lie across the palm at a slant, and then the wrist does not have to bend so much. In degrees.
        self.shaft_slants = self.sword_slants = 0.0
        self._add_grips()

    def bone(self, name: str):
        return self.bones[f"mixamorig:{name}"]

    def place(self, name: str) -> Vector:
        return self.bone(name).head * self.size

    def _learn_bend_ways(self) -> dict[str, Vector]:
        """See in the walk to which side of the upper bone every elbow and knee bends."""
        first, last = (int(frame) for frame in self.armature.animation_data.action.frame_range)
        best = {name: (0.0, None) for name in LIMBS}
        for frame in range(first, last + 1):
            self.scene.frame_set(frame)
            for name, (upper, lower, end) in LIMBS.items():
                way = (self.bone(end).head - self.bone(lower).head).normalized()
                local = self.bone(upper).matrix.to_3x3().inverted() @ way
                local.y = 0  # along the bone
                if local.length > best[name][0]:
                    best[name] = (local.length, local.normalized())
        return {name: way for name, (_, way) in best.items()}

    # --- Hands ---

    def _hand_axes(self, side: str) -> tuple[Vector, Vector, Vector]:
        """Three directions: along the fingers, out of the palm, and toward the thumb."""
        along = (self.bone(f"{side}HandMiddle1").head - self.bone(f"{side}Hand").head).normalized()
        thumb = self.bone(f"{side}HandIndex1").head - self.bone(f"{side}HandPinky1").head
        thumb = (thumb - along * thumb.dot(along)).normalized()
        palm = thumb.cross(along) if side == "Right" else along.cross(thumb)
        return along, palm, thumb

    def _add_grips(self) -> None:
        """New bones in the palms. The game puts the weapon there."""
        places = {}
        for side in ("Left", "Right"):
            along, palm, _ = self._hand_axes(side)
            # In the walk the fingers are a little bent, and fingers only bend toward the palm.
            curl = self.bone(f"{side}HandMiddle4").head - self.bone(f"{side}HandMiddle1").head
            assert curl.dot(palm) > 0, f"the {side} palm is on the wrong side"
            knuckle = self.bone(f"{side}HandMiddle1").head
            grip = knuckle + (palm * (PALM_THICKNESS + SHAFT_THICKNESS) - along * 0.012) / self.size
            hand = self.bone(f"{side}Hand")
            places[side] = hand.bone.matrix_local @ hand.matrix.inverted() @ grip
        bpy.context.view_layer.objects.active = self.armature
        bpy.ops.object.mode_set(mode="EDIT")
        for side, place in places.items():
            grip = self.armature.data.edit_bones.new(f"mixamorig:{side}Grip")
            grip.head, grip.tail = place, place + Vector((0, 0.03 / self.size, 0))
            grip.parent = self.armature.data.edit_bones[f"mixamorig:{side}Hand"]
            grip.use_deform = False
        bpy.ops.object.mode_set(mode="OBJECT")
        self.bones = self.armature.pose.bones
        update()

    def remember_fists(self) -> None:
        for side in ("Left", "Right"):
            _, _, thumb = self._hand_axes(side)
            self._close_hand(side, thumb)
            self._point_grip(side, thumb)
            self.standing[f"mixamorig:{side}Grip"] = self.bone(f"{side}Grip").matrix_basis.copy()
            for b in self._finger_bones(side):
                self.fists[b.name] = b.matrix_basis.to_quaternion()

    def _finger_bones(self, side: str) -> list:
        start = f"mixamorig:{side}Hand"
        return [b for b in self.bones if b.name.startswith(start) and b.name[-1].isdigit()]

    def _close_hand(self, side: str, shaft: Vector, amount: float = 1.0, slanting: bool = False) -> None:
        """Bend the fingers around a shaft in the palm. amount: 0 = relaxed, 1 = they touch it.

        slanting: the shaft was moved by _press_into_palm, so it is behind some of the fingers.
        """
        for b in self._finger_bones(side):
            b.matrix_basis = Matrix.Identity(4)
        update()
        along, palm, thumb = self._hand_axes(side)
        grip = self.place(f"{side}Grip")
        radius = SHAFT_THICKNESS + FINGER_THICKNESS
        for finger in FINGERS:
            for i in (1, 2, 3):
                name = f"{side}Hand{finger}{i}"
                start, end = self.place(name), self.place(f"{side}Hand{finger}{i + 1}")
                # The place on the shaft that is in front of this finger.
                to_center = grip + shaft * ((start - grip).dot(thumb) / shaft.dot(thumb)) - start
                x, y = to_center.dot(along), to_center.dot(palm)
                if slanting and i == 1:
                    x = max(x, 0)  # the first joint of a finger bends 90 degrees at most
                # Go past the shaft on its far side, as close to it as possible.
                angle = asin(min(1.0, radius / to_center.length))
                x, y = x * cos(angle) + y * sin(angle), y * cos(angle) - x * sin(angle)
                now = end - start
                now -= thumb * now.dot(thumb)
                turn = now.normalized().rotation_difference((along * x + palm * y).normalized())
                self._rotate(name, turn.to_matrix())
        self._close_thumb(side, grip, shaft, radius)

        for b in self._finger_bones(side):
            relaxed = self.standing[b.name].to_quaternion()
            b.matrix_basis = relaxed.slerp(b.matrix_basis.to_quaternion(), amount).to_matrix().to_4x4()
        update()

    def _close_thumb(self, side: str, grip: Vector, shaft: Vector, radius: float) -> None:
        """The thumb lies along the shaft, on the side where there are no fingers."""
        along, palm, thumb = self._hand_axes(side)
        tip = grip + (palm * 0.6 - along * 0.8) * (radius + 0.002) + thumb * 0.045

        def outward(point: Vector) -> Vector:
            away = point - grip
            return away - shaft * away.dot(shaft)

        for i in (1, 2, 3):
            name = f"{side}HandThumb{i}"
            start, end = self.place(name), self.place(f"{side}HandThumb{i + 1}")
            length, way = (end - start).length, (tip - start).normalized()
            for _ in range(60):  # push it aside until it is not inside the shaft
                points = [start + way * length * part for part in (0.35, 0.7, 1.0)]
                deepest = min(points, key=lambda point: outward(point).length)
                if outward(deepest).length >= radius:
                    break
                way = (way + outward(deepest).normalized() * 0.04).normalized()
            self._rotate(name, (end - start).rotation_difference(way).to_matrix())

    def _rotate(self, name: str, rotation: Matrix) -> None:
        b = self.bone(name)
        pivot = Matrix.Translation(b.head)
        b.matrix = pivot @ rotation.to_4x4() @ pivot.inverted() @ b.matrix
        update()

    def remember_standing(self) -> None:
        self.standing = {b.name: b.matrix_basis.copy() for b in self.bones}
        self.standing_turns = {name: self.bone(name).matrix.to_3x3().normalized() for name in ("Spine2", "Neck", "Head")}
        for side in ("Left", "Right"):
            self.feet[side] = self.place(f"{side}Foot")
            self.foot_turns[side] = self.bone(f"{side}Foot").matrix.to_3x3()
            self.feet_ways[side] = self.place(f"{side}ToeBase") - self.place(f"{side}Foot")
        self.rest_heights = {part: self.place(f"Left{part}").y for part in ("Foot", "ToeBase")}

    def remember_straight(self) -> None:
        self.straight = {b.name: b.matrix_basis.copy() for b in self.bones}
        way = self.place("LeftToeBase") - self.place("LeftFoot")
        self.foot_slope = degrees(atan2(-way.y, way.z))

    def stand_straight(self) -> None:
        for b in self.bones:
            b.matrix_basis = self.straight[b.name]
        update()

    def stand(self) -> None:
        for b in self.bones:
            b.matrix_basis = self.standing[b.name]
        update()

    # --- Moving single parts ---

    def turn(self, name: str, degrees: float, axis) -> None:
        """Rotate a bone around an axis of the whole character."""
        b = self.bone(name)
        pivot = Matrix.Translation(b.head)
        b.matrix = pivot @ Matrix.Rotation(radians(degrees), 4, axis) @ pivot.inverted() @ b.matrix
        update()

    def look_down(self, down: float) -> None:
        """The face looks straight forward and this many degrees down, wherever the chest is turned."""
        chest = self.bone("Spine2").matrix.to_3x3() @ self.standing_turns["Spine2"].transposed()
        wanted = Matrix.Rotation(radians(down), 3, X)
        for name, part in (("Neck", 0.5), ("Head", 1.0)):
            b = self.bone(name)
            way = chest.to_quaternion().slerp(wanted.to_quaternion(), part).to_matrix()
            b.matrix = Matrix.Translation(b.head) @ (way @ self.standing_turns[name]).to_4x4()
            update()

    def shift_hips(self, offset) -> None:
        hips = self.bone("Hips")
        hips.matrix = Matrix.Translation(Vector(offset) / self.size) @ hips.matrix
        update()

    def _bend(self, limb: str, target: Vector, way: Vector) -> None:
        """Bring the end of a limb to the target; its middle joint points the given way."""
        upper, lower, end = (self.bone(name) for name in LIMBS[limb])
        start = upper.head.copy()
        long1, long2 = (lower.head - upper.head).length, (end.head - lower.head).length
        line = target / self.size - start
        far = min(max(line.length, abs(long1 - long2) * 1.05), (long1 + long2) * 0.995)
        line.normalize()
        along = (long1 ** 2 + far ** 2 - long2 ** 2) / (2 * far)
        aside = (way - line * way.dot(line)).normalized()
        joint = start + line * along + aside * max(long1 ** 2 - along ** 2, 0) ** 0.5
        way1, way2 = (joint - start).normalized(), (start + line * far - joint).normalized()

        # The upper bone is turned so that the joint bends to its natural side, as a hinge does.
        inward = (way2 - way1 * way2.dot(way1)).normalized()
        turned = basis(inward, way1) @ basis(self.bend_ways[limb], Vector((0, 1, 0))).transposed()
        upper.matrix = Matrix.Translation(start) @ turned.to_4x4()
        update()
        lower.matrix_basis = Matrix.Identity(4)
        update()
        now = (end.head - lower.head).normalized()
        pivot = Matrix.Translation(lower.head)
        lower.matrix = pivot @ now.rotation_difference(way2).to_matrix().to_4x4() @ pivot.inverted() @ lower.matrix
        update()

    def put_foot(self, side: str, place, heel_up: float = 0.0, out: float = 0.0) -> None:
        """place is how far the foot is from where it is while standing. The toes stay on the ground.

        out: how many degrees the foot and the knee are turned away from the other leg.
        """
        target = self.feet[side] + Vector(place)
        aside = Matrix.Rotation(radians(out if side == "Left" else -out), 3, Y)
        for _ in range(2):  # first see how deep the toes would go, then lift the whole foot
            self._bend(f"{side}Leg", target, aside @ KNEE_WAY)
            self._turn_foot(side, heel_up, aside)
            target.y += self.rest_heights["ToeBase"] + place[1] - self.place(f"{side}ToeBase").y
        self.turn(f"{side}ToeBase", -heel_up, aside @ Vector((1, 0, 0)))

    def plant_foot(self, side: str, place: Vector, heel_up: float = 0.0, out: float | None = None) -> None:
        """Keep the foot on this place of the ground. The toes stay flat.

        out: how many degrees it is turned away from the other foot. None = the way it already is.
        """
        way = self.place(f"{side}ToeBase") - self.place(f"{side}Foot")
        if out is not None:
            out -= self.toes_out
            way = Matrix.Rotation(radians(out if side == "Left" else -out), 3, Y) @ Vector((0, 0, 1))
        foot = self.bone(f"{side}Foot")
        rest = self.foot_turns[side]
        rest_way = self.feet_ways[side]
        aside = Matrix.Rotation(atan2(way.x, way.z) - atan2(rest_way.x, rest_way.z), 3, Y)
        axis = Vector((way.z, 0, -way.x)).normalized()  # to the left of the foot
        lift = Matrix.Rotation(radians(heel_up), 3, axis)
        to_toes = aside @ rest_way
        ankle = Vector((place.x, self.rest_heights["Foot"] + place.y, place.z)) + to_toes - lift @ to_toes
        seen = Matrix.Rotation(radians(self.toes_out if side == "Left" else -self.toes_out), 3, Y)
        self._bend(f"{side}Leg", ankle, seen @ Vector((way.x, 0, way.z)))
        foot.matrix = Matrix.Translation(foot.head) @ (lift @ aside @ rest).to_4x4()
        update()
        self.turn(f"{side}ToeBase", -heel_up, axis)

    def _turn_foot(self, side: str, heel_up: float, aside: Matrix) -> None:
        foot = self.bone(f"{side}Foot")
        turned = aside @ Matrix.Rotation(radians(heel_up), 3, X) @ self.foot_turns[side]
        foot.matrix = Matrix.Translation(foot.head) @ turned.to_4x4()
        update()

    def put_hand(self, side: str, place, stick=None, elbow=None, closed: float = 1.0, thumb: int = 0,
                 palm_way=None, patient: bool = False) -> None:
        """Bring the palm to a place. stick is the direction of the shaft that it holds.

        thumb: 1 = it points the same way as the stick, -1 = the opposite way, 0 = whatever is nearer.
        palm_way: where the palm looks. The edge of a blade is always square to it, so this turns the edge.
        patient: come closer in smaller steps, where the usual ones jump around the place and never reach it.
        """
        if thumb:
            self._thumb_ways[side] = thumb
        hand, palm = self.bone(f"{side}Hand"), f"{side}Grip" if stick else f"{side}HandMiddle1"
        target = Vector(place)
        wrist = target - (self.place(palm) - self.place(f"{side}Hand"))
        for _ in range(160 if patient else 40):  # the palm is some way from the wrist, so come closer step by step
            self._bend(f"{side}Arm", wrist, Vector(elbow) if elbow else ELBOW_WAYS[side])
            hand.matrix_basis = self.standing[hand.name]
            update()
            if stick:
                if palm_way:
                    self._turn_palm(side, Vector(stick).normalized(), Vector(palm_way))
                else:
                    self._turn_wrist(side, Vector(stick).normalized())
            step = target - self.place(palm)
            if step.length < 0.002:
                break
            wrist += step * (0.12 if patient else 0.5)
        miss = (target - self.place(palm)).length
        if miss > 0.015:
            print(f"{self.armature.animation_data.action.name}: the {side} hand misses {tuple(target)} by {miss:.3f}")
        if stick:
            slanting = bool(palm_way and self.sword_slants)
            self._close_hand(side, Vector(stick).normalized(), closed, slanting)
            self._point_grip(side, Vector(stick).normalized())

    def _point_grip(self, side: str, stick: Vector) -> None:
        """The game turns a weapon the same way as this bone, so it never comes out of the hand."""
        grip = self.bone(f"{side}Grip")
        _, palm, _ = self._hand_axes(side)
        first = (palm - stick * palm.dot(stick)).normalized()
        grip.matrix = Matrix.Translation(grip.head) @ basis(first, stick).to_4x4()
        update()

    def thumb_way(self, side: str) -> Vector:
        """Where a shaft in this hand would point if the wrist did not turn at all."""
        return self._hand_axes(side)[2]

    def palm_way(self, side: str) -> Vector:
        return self._hand_axes(side)[1]

    def _turn_wrist(self, side: str, stick: Vector) -> None:
        """Turn the forearm and bend the wrist, so that the shaft lies across the palm."""
        arm = (self.bone(f"{side}Hand").head - self.bone(f"{side}ForeArm").head).normalized()
        _, _, thumb = self._hand_axes(side)
        if side not in self._thumb_ways:  # the same during the whole animation
            self._thumb_ways[side] = 1 if thumb.dot(stick) >= 0 else -1
        stick = stick * self._thumb_ways[side]

        across = (stick - arm * stick.dot(arm)).normalized()
        flat = (thumb - arm * thumb.dot(arm)).normalized()
        twist = flat.angle(across) * (1 if flat.cross(across).dot(arm) > 0 else -1) * 180 / pi
        self.turn(f"{side}ForeArm", twist * 0.6, arm)
        self.turn(f"{side}Hand", twist * 0.4, arm)

        self._bend_wrist(side, 2, stick, self.shaft_slants)

    def _turn_palm(self, side: str, stick: Vector, palm_way: Vector) -> None:
        """As _turn_wrist, but the palm looks where it is told, and the shaft may lie across it at a slant."""
        wanted = (palm_way - stick * palm_way.dot(stick)).normalized()
        arm = (self.bone(f"{side}Hand").head - self.bone(f"{side}ForeArm").head).normalized()
        _, palm, _ = self._hand_axes(side)
        across = (wanted - arm * wanted.dot(arm)).normalized()
        flat = (palm - arm * palm.dot(arm)).normalized()
        twist = flat.angle(across) * (1 if flat.cross(across).dot(arm) > 0 else -1) * 180 / pi
        self.turn(f"{side}ForeArm", twist * 0.6, arm)
        self.turn(f"{side}Hand", twist * 0.4, arm)
        self._bend_wrist(side, 1, wanted)  # the palm first, then the thumb along the shaft
        self._bend_wrist(side, 2, stick, self.sword_slants)
        if self.sword_slants:
            self._press_into_palm(side, stick)

    def _press_into_palm(self, side: str, stick: Vector) -> None:
        """A slanting handle goes away from the first finger. Move it back, so that this finger can bend around it."""
        grip = self.bone(f"{side}Grip")
        grip.matrix_basis = self.standing[grip.name]
        update()
        _, _, thumb = self._hand_axes(side)
        reach = (self.bone(f"{side}HandIndex1").head - grip.head).dot(thumb)
        gap = (stick / stick.dot(thumb) - thumb) * reach
        grip.matrix = Matrix.Translation(-gap) @ grip.matrix
        update()

    def _bend_wrist(self, side: str, axis: int, way: Vector, spared: float = 0.0) -> None:
        """Turn one of _hand_axes toward this way. spared: degrees that the wrist does not have to bend."""
        now = self._hand_axes(side)[axis]
        bend = min(max(now.angle(way) - radians(spared), 0), radians(WRIST_BENDS))
        around = now.cross(way)
        if bend > 0 and around.length > 0.001:
            self._rotate(f"{side}Hand", Matrix.Rotation(bend, 3, around.normalized()))

    # --- Whole poses ---

    def pose(self, hips=(0, 0, 0), yaw=0.0, lean=0.0, twist=0.0, nod=0.0, left_foot=(0, 0, 0),
             right_foot=(0, 0, 0), left_heel=0.0, right_heel=0.0, left_out=0.0, right_out=0.0, pitch=0.0) -> None:
        """The body without the arms. lean bends the back forward, twist turns the chest to the left.

        pitch tips the hips forward, and the whole trunk with them.
        """
        self.stand()
        self.shift_hips(hips)
        self.turn("Hips", yaw, Y)
        if pitch:
            self.turn("Hips", pitch, X)
        self.put_foot("Left", left_foot, left_heel, left_out)
        self.put_foot("Right", right_foot, right_heel, right_out)
        for name, share in (("Spine", 0.4), ("Spine1", 0.35), ("Spine2", 0.25)):
            self.turn(name, lean * share, X)
            self.turn(name, twist * share, Y)
        self.turn("Neck", (nod - lean) * 0.4, X)
        self.turn("Head", (nod - lean) * 0.4, X)
        self.turn("Head", -(yaw + twist) * 0.8, Y)

    def start_action(self, name: str):
        action = bpy.data.actions.new(name)
        self.armature.animation_data.action = action
        self._last_turns = {}
        self._thumb_ways = {}
        return action

    def save(self, frame: float) -> None:
        for b in self.bones:
            turn = b.rotation_quaternion.copy()
            if b.name in self._last_turns:
                turn.make_compatible(self._last_turns[b.name])  # always turn the shorter way
                b.rotation_quaternion = turn
            self._last_turns[b.name] = turn
            b.keyframe_insert("rotation_quaternion", frame=frame)
            b.keyframe_insert("location", frame=frame)

    def make(self, name: str, keys: dict[int, dict], hold) -> object:
        """An animation from {frame: values}. hold(values) puts the hands where they belong.

        Values between the keys are calculated here and not by the game: this way hands stay on
        the shaft and feet on the ground all the time.
        """
        action = self.start_action(name)
        frames = sorted(keys)
        for frame in range(frames[0], frames[-1] + 1):
            before = max(f for f in frames if f <= frame)
            after = min(f for f in frames if f >= frame)
            part = (frame - before) / (after - before) if after > before else 0
            part = part * part * (3 - 2 * part)
            values = {k: _mix(keys[before][k], keys[after][k], part) for k in keys[before]}
            hands = {k: values.pop(k) for k in ("left", "right", "closed", "tilt", "at_lips", "grips", "gift", "arm", "far", "side", "aim", "apart", "lower", "heading", "rise", "out", "at", "down", "wide", "palm", "thumb") if k in values}
            self.pose(**values)
            hold(hands)
            self.save(frame)
        return action


def _mix(a, b, part: float):
    if isinstance(a, tuple):
        return tuple(_mix(x, y, part) for x, y in zip(a, b))
    return a + (b - a) * part
