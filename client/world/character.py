from math import acos, atan2, degrees, hypot

from direct.actor.Actor import Actor
from panda3d.core import Filename, TransparencyAttrib
from ursina import Entity, Vec3, clamp, color, time

from client.config import ENEMY_HURT_COLOR, HERO_MODEL, PLAYER_HURT_COLOR
from client.core.unit import Unit
from client.world.cleanup import destroy_all
from client.world.health_bar import HealthBar, show_damage
from client.world.looks import ALL_PARTS, look_of
from client.world.name_tag import NameTag
from client.world.shaders import character_shader
from client.world.shapes import lit_shape, ring, to_3d
from shared.quests import STROKE_TIME

# Tiles per second at which the feet do not slide.
WALK_ANIMATION_SPEED = 1.8
RUN_ANIMATION_SPEED = 3.3
RUNS_FROM = 3.0  # tiles per second; slower units walk
MODEL_HEIGHT = 1.75
FALL_TIME = 0.6  # seconds
FORK_LENGTH = 1.14  # from the front hand to the prongs, which slide on the ground while raking
RAKE_TURN = -20  # degrees; the pitchfork points a little to the right, so turn to have the hay in front of it
STANDING_SHAFT = Vec3(0, 1, 0.02)  # where the shaft points while standing and running
CARRIED_SHAFT = Vec3(0, 0.45, 0.9)
GRAB_TIME, TAKE_TIME = 0.42, 0.88  # seconds: the hand reaches the pitchfork, and the movement ends
HEALTH_BAR_TIME = 5.0  # seconds the HP bar stays after the last attack or wound


class Character(Entity):
    """The 3D body of one unit. The model is made by tools/convert_hero.py."""

    def __init__(self, unit: Unit, ring_color: str, name: str | None = None) -> None:
        """name is shown above the head; players have it in their profile."""
        super().__init__()
        name = unit.profile.name if unit.profile else name
        self.unit = unit
        self.look = look_of(unit.kind, unit.profile)
        self.scale = self.look.scale

        self.figure = Entity(parent=self, scale_x=self.look.width)  # the part that falls over when the unit dies
        self.body = Actor(Filename.fromOsSpecific(str(HERO_MODEL)))
        self.body.reparentTo(self.figure)
        self.body.setAttrib(character_shader)
        self.body.setShaderInput("skin_color", Vec3(*self.look.skin))
        self.body.setShaderInput("cloth_color", Vec3(*self.look.cloth))
        self.body.setShaderInput("trim_color", Vec3(*self.look.trim))
        self.body.setShaderInput("mantle_color", Vec3(*(self.look.mantle or self.look.cloth)))
        self.body.setShaderInput("hair_color", Vec3(*self.look.hair))
        self.body.setShaderInput("flash", 0.0)
        self.body.setShaderInput("walking", 0.0)
        self.body.setTwoSided(True)
        self.body.setShaderInput("trim_shine", self.look.trim_shine)
        for part in ALL_PARTS.difference(self.look.wears):
            self.body.find(f"**/{part}").removeNode()
        self.body.setH(180)  # the model itself faces -z

        # Several animations play at once; the amounts say how much of each one is visible.
        self.body.enableBlend()
        speed = unit.stats.speed / self.look.scale
        runs = speed >= RUNS_FROM
        self.moves = ("run", "run_armed") if runs else ("walk", "walk")  # with empty hands, and armed
        for move in self.moves:
            self.body.setPlayRate(speed / (RUN_ANIMATION_SPEED if runs else WALK_ANIMATION_SPEED), move)
        self.attack_speed = self.look.attack_hits_at / unit.stats.strike_delay
        self.body.setPlayRate(self.attack_speed, self.look.attack)
        for animation in (*set(self.moves), "idle", "idle_armed"):
            self.body.loop(animation)
        self.body.setPlayRate(self.body.getDuration("rake") / STROKE_TIME, "rake")
        self.move_amount = 0.0
        self.attack_amount = 0.0
        self.rake_amount = 0.0
        self.rake_time = 99.0  # seconds since the last stroke at the hay started
        self.take_amount = 0.0
        self.take_time = 99.0  # seconds since the pitchfork was taken
        self.was_armed = unit.is_armed
        self.attack_time = 99.0  # seconds since the last attack started
        self.attack_length = self.body.getDuration(self.look.attack) / self.attack_speed
        self._blend_animations()

        self.eye = self._make_eye() if self.look.has_one_eye else None
        self.hand = self.body.exposeJoint(None, "modelRoot", "mixamorig:RightHandMiddle1")
        self.other_hand = self.body.exposeJoint(None, "modelRoot", "mixamorig:LeftHandMiddle1")
        self.weapon = self.look.make_weapon(self.figure) if self.look.make_weapon else None

        # A ring on the ground tells units apart.
        self.ring = Entity(
            parent=self, model=ring(0.38, 0.43), color=color.hex(ring_color), y=0.02,
            double_sided=True, alpha=0.8,
        )
        self.ring.setTransparency(TransparencyAttrib.MAlpha)
        self.health_bar = HealthBar(ring_color)
        self.name_tag = NameTag(name, ring_color) if name else None

        self.seen_attacks = unit.attacks_made
        self.seen_strokes = unit.strokes_made
        self.seen_hp = unit.hp
        self.peace_time = HEALTH_BAR_TIME  # seconds since the last attack or wound
        self.flash = 0.0
        self.is_highlighted = False  # the mouse is over it
        self.fallen = 0.0 if unit.is_alive else 1.0
        self.rotation_y = self._wanted_rotation()

    @property
    def height(self) -> float:
        return MODEL_HEIGHT * self.look.scale

    def refresh(self) -> None:
        """Move, turn and animate the character to match its unit."""
        self.position = to_3d(*self.unit.position)
        turn = (self._wanted_rotation() - self.rotation_y + 180) % 360 - 180  # the shorter way
        self.rotation_y += turn * min(1, time.dt * 15)

        self.peace_time += time.dt
        self._notice_attacks()
        self._notice_damage()
        self._fall_or_stand()
        self._blend_animations()
        if self.weapon:
            self._hold_weapon()

        self.ring.enabled = self.unit.is_alive
        is_fighting = self.unit.is_alive and self.peace_time < HEALTH_BAR_TIME
        self.health_bar.refresh(
            is_fighting,
            self.position + Vec3(0, self.height + 0.35, 0),
            self.unit.hp / self.unit.stats.max_hp,
        )
        if self.name_tag:
            self.name_tag.refresh(self.unit.is_alive, self.position + Vec3(0, self.height + 0.5, 0))

    def remove(self) -> None:
        """Take the character out of the game."""
        self.health_bar.remove()
        if self.name_tag:
            self.name_tag.remove()
        if self.eye:
            destroy_all(self.eye)
        self.body.cleanup()
        self.body.removeNode()
        destroy_all(self)

    def _notice_attacks(self) -> None:
        self.attack_time += time.dt
        self.rake_time += time.dt
        self.take_time += time.dt
        if self.unit.is_armed and not self.was_armed:
            self.was_armed = True
            self.take_time = 0.0
            self.body.play("take")
        if self.unit.attacks_made != self.seen_attacks:
            self.seen_attacks = self.unit.attacks_made
            self.attack_time = 0.0
            self.rake_time = 99.0
            self.peace_time = 0.0
            self.body.play(self.look.attack)
        if self.unit.strokes_made != self.seen_strokes:
            self.seen_strokes = self.unit.strokes_made
            self.rake_time = 0.0
            self.body.play("rake")

    def _notice_damage(self) -> None:
        lost = self.seen_hp - self.unit.hp
        self.seen_hp = self.unit.hp
        if lost > 0:
            self.flash = 1.0
            self.peace_time = 0.0
            # Different sides, so the numbers of two fighters do not cover each other.
            is_player = self.unit.kind == "player"
            show_damage(
                self.position + Vec3(0, self.height * 0.8, 0), lost,
                PLAYER_HURT_COLOR if is_player else ENEMY_HURT_COLOR, side=-0.9 if is_player else 0.9,
            )
        self.flash = max(0.0, self.flash - time.dt * 5)
        self.body.setShaderInput("flash", max(self.flash, 0.2 if self.is_highlighted else 0.0))

    def _fall_or_stand(self) -> None:
        if not self.unit.is_alive:
            self.fallen = min(1.0, self.fallen + time.dt / FALL_TIME)
        self.figure.rotation_x = -88 * self.fallen ** 2
        self.figure.y = 0.12 * self.fallen

    def _blend_animations(self) -> None:
        change = time.dt * 8
        is_alive, is_moving = self.unit.is_alive, self.unit.is_moving
        self.move_amount = _closer(self.move_amount, is_moving and is_alive, change)
        attacks = self.attack_time < self.attack_length and is_alive
        self.attack_amount = _closer(self.attack_amount, attacks, change * 2 if attacks else change)
        # A little longer than one stroke, so there is no pause before the next one.
        rakes = self.rake_time < STROKE_TIME + 0.1 and is_alive and not is_moving
        self.rake_amount = _closer(self.rake_amount, rakes, change / 2)
        takes = self.take_time < TAKE_TIME and is_alive and not is_moving
        self.take_amount = _closer(self.take_amount, takes, change)
        self.figure.rotation_y = RAKE_TURN * self.rake_amount
        self.body.setShaderInput("walking", self.move_amount)

        # The first ones take their part, the next ones share what is left.
        carries = self.unit.is_armed and self.look.make_weapon is not None and not self.look.tilts
        amounts = dict.fromkeys((self.look.attack, "rake", "take", *self.moves, "idle", "idle_armed"), 0.0)
        left = 1.0
        for name, amount in (
            (self.look.attack, self.attack_amount),
            ("rake", self.rake_amount),
            ("take", self.take_amount),
            (self.moves[carries], self.move_amount),
            ("idle_armed" if carries else "idle", 1.0),
        ):
            amounts[name] = left * amount
            left -= amounts[name]
        for name, amount in amounts.items():
            self.body.setControlEffect(name, amount)

    def _hold_weapon(self) -> None:
        reaches = self.take_amount > 0 and self.take_time < GRAB_TIME
        self.weapon.enabled = self.unit.is_armed and not reaches
        self.weapon.position = self._place_of(self.hand)
        if self.look.tilts:
            self.weapon.rotation_x = self._planned_tilt()
        else:
            self._turn_shaft()

    def _planned_tilt(self) -> float:
        """How a weapon in one hand is tilted at this moment of the attack."""
        moment = self.attack_time / self.unit.stats.strike_delay
        tilts = self.look.tilts
        for (start, before), (end, after) in zip(tilts, tilts[1:]):
            if start <= moment < end:
                part = (moment - start) / (end - start)
                return before + (after - before) * part * part * (3 - 2 * part)
        return tilts[-1][1]

    def _turn_shaft(self) -> None:
        """A long shaft is held upright by one hand, but for work and fights it goes through both."""
        front, back = self._place_of(self.hand), self._place_of(self.other_hand)
        way = STANDING_SHAFT + (CARRIED_SHAFT - STANDING_SHAFT) * self.move_amount
        way += ((front - back).normalized() - way) * self.rake_amount  # the prongs are down
        way += ((back - front).normalized() - way) * self.attack_amount  # the prongs are forward
        way = way.normalized()
        tilt = degrees(atan2(hypot(way.x, way.z), way.y))
        if self.rake_amount > 0:
            # The prongs slide on the ground and never go into it.
            tilt = min(tilt, degrees(acos(clamp(-front.y / FORK_LENGTH, -1, 1))))
        self.weapon.rotation = (tilt, degrees(atan2(way.x, way.z)), 0)

    def _place_of(self, joint) -> Vec3:
        return Vec3(*self.figure.getRelativePoint(joint, (0, 0, 0)))

    def _make_eye(self) -> Entity:
        """One big eye in the middle of the face that moves together with the head."""
        eye = lit_shape(self.figure, "sphere", "#f2ead2", (0, 1.645, 0.066), 0.085, shine=0.6)
        lit_shape(eye, "sphere", "#7a3b12", (0, 0, 0.30), 0.55, shine=0.6)
        lit_shape(eye, "sphere", "#0a0705", (0, 0, 0.46), 0.32, shine=0.8)
        self.body.update(0, force=True)
        eye.wrtReparentTo(self.body.exposeJoint(None, "modelRoot", "mixamorig:Head"))
        return eye

    def _wanted_rotation(self) -> float:
        dx, dy = self.unit.looks_toward
        return degrees(atan2(dx, -dy))


def _closer(amount: float, is_wanted: bool, change: float) -> float:
    """Move an amount toward 1 or 0, but not farther than the change."""
    return amount + clamp(is_wanted - amount, -change, change)
