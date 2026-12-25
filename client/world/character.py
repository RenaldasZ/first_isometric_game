from math import atan2, degrees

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

WALK_ANIMATION_SPEED = 1.8  # tiles per second at which the feet do not slide
MODEL_HEIGHT = 1.75
FALL_TIME = 0.6  # seconds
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
        self.body.setPlayRate(unit.stats.speed / self.look.scale / WALK_ANIMATION_SPEED, "walk")
        self.attack_speed = self.look.attack_hits_at / unit.stats.strike_delay
        self.body.setPlayRate(self.attack_speed, self.look.attack)
        self.body.loop("walk")
        self.body.loop("idle")
        self.walk_amount = 0.0
        self.attack_amount = 0.0
        self.attack_time = 99.0  # seconds since the last attack started
        self.attack_length = self.body.getDuration(self.look.attack) / self.attack_speed
        self._blend_animations()

        self.eye = self._make_eye() if self.look.has_one_eye else None
        self.hand = self.body.exposeJoint(None, "modelRoot", "mixamorig:RightHandMiddle1")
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
        if self.unit.attacks_made != self.seen_attacks:
            self.seen_attacks = self.unit.attacks_made
            self.attack_time = 0.0
            self.peace_time = 0.0
            self.body.play(self.look.attack)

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
        walks = self.unit.is_moving and self.unit.is_alive
        attacks = self.attack_time < self.attack_length and self.unit.is_alive
        self.walk_amount += clamp(walks - self.walk_amount, -change, change)
        self.attack_amount += clamp(attacks - self.attack_amount, -change, change * 2)

        self.body.setShaderInput("walking", self.walk_amount)

        rest = 1 - self.attack_amount
        self.body.setControlEffect(self.look.attack, self.attack_amount)
        self.body.setControlEffect("walk", rest * self.walk_amount)
        self.body.setControlEffect("idle", rest * (1 - self.walk_amount))

    def _hold_weapon(self) -> None:
        self.weapon.position = Vec3(*self.figure.getRelativePoint(self.hand, (0, 0, 0)))
        moment = self.attack_time / self.unit.stats.strike_delay
        tilts = self.look.tilts
        tilt = tilts[-1][1]
        for (start, before), (end, after) in zip(tilts, tilts[1:]):
            if start <= moment < end:
                part = (moment - start) / (end - start)
                tilt = before + (after - before) * part * part * (3 - 2 * part)
                break
        self.weapon.rotation_x = tilt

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
