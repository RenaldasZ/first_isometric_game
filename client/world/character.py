from math import acos, atan2, degrees, hypot, radians, sin

from panda3d.core import TransparencyAttrib
from ursina import Entity, Vec3, clamp, color, scene, time

from client.config import ENEMY_HURT_COLOR, HP_COLOR, PLAYER_HURT_COLOR
from client.core.unit import Unit
from client.world.bodies import follow_joint, let_go, put_away, take_body
from client.world.cleanup import destroy_all, set_enabled
from client.world.health_bar import HealthBar, show_number
from client.world.looks import look_of
from client.world.name_tag import NameTag
from client.world.shapes import ball, lit_shape, ring, to_3d
from shared.quests import FOOD_HEALING, PICK_TIME, STROKE_TIME

# Tiles per second at which the feet of the hero do not slide. Someone smaller takes shorter steps.
WALK_ANIMATION_SPEED = 1.8
RUN_ANIMATION_SPEED = 3.3
RUNS_FROM = 3.0  # tiles per second; slower units walk
HERO_HEIGHT = 1.75
FALL_TIME = 0.6  # seconds
SHAFT_END = 0.80  # from the hand to the lower end of a shaft
FORK_LENGTH = 1.14  # from the front hand to the prongs, which slide on the ground while raking
RAKE_TURN = -20  # degrees; the pitchfork points a little to the right, so turn to have the hay in front of it
STANDING_SHAFT = Vec3(0, 1, 0.02)  # where the shaft points while standing and running
CARRIED_SHAFT = Vec3(0, 0.45, 0.9)
GRAB_TIME, TAKE_TIME = 0.42, 0.88  # seconds: the hand reaches the pitchfork, and the movement ends
PICK_HOLDS, PICK_THROWS = 0.42, 1.46  # seconds: the hands hold the vegetable, and let it go
SHAFT_TURNS = 900  # degrees per second at most, so the shaft never jumps to a new direction
HEALTH_BAR_TIME = 5.0  # seconds the HP bar stays after the last attack or wound


class Character(Entity):
    """The 3D figure of one unit: its body, weapon, name and HP bar."""

    def __init__(self, unit: Unit, ring_color: str, name: str | None = None) -> None:
        """name is shown above the head; players have it in their profile."""
        super().__init__()
        name = unit.profile.name if unit.profile else name
        self.unit = unit
        self.look = look_of(unit.kind, unit.profile)
        self.scale = self.look.scale

        self.figure = Entity(parent=self, scale_x=self.look.width)  # the part that falls over when the unit dies
        self.body = take_body(self.look)
        self.body.reparentTo(self.figure)
        self.body.setShaderInput("skin_color", Vec3(*self.look.skin))
        self.body.setShaderInput("cloth_color", Vec3(*self.look.cloth))
        self.body.setShaderInput("trim_color", Vec3(*self.look.trim))
        self.body.setShaderInput("mantle_color", Vec3(*(self.look.mantle or self.look.cloth)))
        self.body.setShaderInput("hair_color", Vec3(*self.look.hair))
        self.body.setShaderInput("flash", 0.0)
        self.body.setShaderInput("walking", 0.0)
        self.body.setShaderInput("trim_shine", self.look.trim_shine)

        # Several animations play at once; the amounts say how much of each one is visible.
        speed = unit.stats.speed / self.look.scale
        runs = speed >= RUNS_FROM
        self.moves = ("run", "run_armed") if runs else ("walk", "walk")  # with empty hands, and armed
        self.armed_idle = "idle_club" if self.look.tilts else "idle_armed"
        steps_speed = (RUN_ANIMATION_SPEED if runs else WALK_ANIMATION_SPEED) * self.look.height / HERO_HEIGHT
        for move in self.moves:
            self.body.setPlayRate(speed / steps_speed, move)
        self.attack_speed = self.look.attack_hits_at / unit.stats.strike_delay
        self.body.setPlayRate(self.attack_speed, self.look.attack)
        for animation in (*set(self.moves), "idle", self.armed_idle):
            self.body.loop(animation)
        self.body.setPlayRate(self.body.getDuration("rake") / STROKE_TIME, "rake")
        self.body.setPlayRate(self.body.getDuration("pick") / PICK_TIME, "pick")
        self.move_amount = 0.0
        self.attack_amount = 0.0
        self.rake_amount = 0.0
        self.rake_time = 99.0  # seconds since the last stroke at the hay started
        self.pick_amount = 0.0
        self.pick_time = 99.0  # seconds since the player bent down to a vegetable
        self.take_amount = 0.0
        self.take_time = 99.0  # seconds since the pitchfork was taken
        self.was_armed = unit.is_armed
        self.attack_time = 99.0  # seconds since the last attack started
        self.shaft_way = STANDING_SHAFT.normalized()
        self.attack_length = self.body.getDuration(self.look.attack) / self.attack_speed
        self._blend_animations()

        self.eye = self._make_eye() if self.look.has_one_eye else None
        self.hand = follow_joint(self.body, "RightGrip")
        self.other_hand = follow_joint(self.body, "LeftGrip")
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
        self.seen_picks = unit.picks_made
        self.seen_hp = unit.hp
        self.peace_time = HEALTH_BAR_TIME  # seconds since the last attack or wound
        self.flash = 0.0
        self.is_highlighted = False  # the mouse is over it
        self.fallen = 0.0 if unit.is_alive else 1.0
        self.rotation_y = self._wanted_rotation()

    @property
    def height(self) -> float:
        return self.look.height * self.look.scale

    @property
    def between_hands(self) -> Vec3:
        left, right = (scene.getRelativePoint(hand, (0, 0, 0)) for hand in (self.other_hand, self.hand))
        return Vec3(*(left + right) / 2)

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

        set_enabled(self.ring, self.unit.is_alive)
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
            let_go(self.body, "Head", self.head)
        let_go(self.body, "RightGrip", self.hand)
        let_go(self.body, "LeftGrip", self.other_hand)
        put_away(self.body, self.look)
        destroy_all(self)

    def _notice_attacks(self) -> None:
        self.attack_time += time.dt
        self.rake_time += time.dt
        self.pick_time += time.dt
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
        if self.unit.picks_made != self.seen_picks:
            self.seen_picks = self.unit.picks_made
            self.pick_time = 0.0
            self.body.play("pick")

    def _notice_damage(self) -> None:
        lost = self.seen_hp - self.unit.hp
        self.seen_hp = self.unit.hp
        if lost > 0:
            self.flash = 1.0
            self.peace_time = 0.0
            # Different sides, so the numbers of two fighters do not cover each other.
            is_player = self.unit.kind == "player"
            show_number(
                self.position + Vec3(0, self.height * 0.8, 0), str(lost),
                PLAYER_HURT_COLOR if is_player else ENEMY_HURT_COLOR, side=-0.9 if is_player else 0.9,
            )
        if lost <= -FOOD_HEALING / 4:  # resting heals slower, so this was food
            show_number(self.position + Vec3(0, self.height * 0.8, 0), f"+{-lost}", HP_COLOR, side=0.9)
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
        self.attack_amount = _closer(self.attack_amount, attacks, change * 1.5 if attacks else change)
        # A little longer than one stroke, so there is no pause before the next one.
        rakes = self.rake_time < STROKE_TIME + 0.1 and is_alive and not is_moving
        self.rake_amount = _closer(self.rake_amount, rakes, change / 2)
        picks = self.pick_time < PICK_TIME and is_alive and not is_moving
        self.pick_amount = _closer(self.pick_amount, picks, change)
        takes = self.take_time < TAKE_TIME and is_alive and not is_moving
        self.take_amount = _closer(self.take_amount, takes, change)
        self.figure.rotation_y = RAKE_TURN * self.rake_amount
        self.body.setShaderInput("walking", self.move_amount)

        # The first ones take their part, the next ones share what is left.
        is_reaching = self.take_time < GRAB_TIME  # the pitchfork is not in the hand yet
        carries = self.unit.is_armed and self.look.make_weapon is not None and not is_reaching
        amounts = dict.fromkeys((self.look.attack, "rake", "pick", "take", *self.moves, "idle", self.armed_idle), 0.0)
        left = 1.0
        for name, amount in (
            (self.look.attack, self.attack_amount),
            ("rake", self.rake_amount),
            ("pick", self.pick_amount),
            ("take", self.take_amount),
            (self.moves[carries], self.move_amount),
            (self.armed_idle if carries else "idle", 1.0),
        ):
            amounts[name] = left * amount
            left -= amounts[name]
        for name, amount in amounts.items():
            self.body.setControlEffect(name, amount)

    def _hold_weapon(self) -> None:
        set_enabled(self.weapon, self.unit.is_armed and self.take_time >= GRAB_TIME)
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
        through_hands = (front - back).normalized()
        if through_hands.z < 0:  # the right hand is nearer to the prongs while raking, the left one while fighting
            through_hands = -through_hands
        works = 1 - (1 - self.rake_amount) * (1 - self.attack_amount)
        way = STANDING_SHAFT + (CARRIED_SHAFT - STANDING_SHAFT) * max(self.move_amount, works)
        # At first the left hand is still on its way to the shaft, so it hardly counts.
        way += (through_hands - way) * works ** 3
        way = self.shaft_way = _turn_toward(self.shaft_way, way.normalized(), SHAFT_TURNS * time.dt)
        tilt = degrees(atan2(hypot(way.x, way.z), way.y))
        if self.rake_amount > 0:
            # The prongs slide on the ground and never go into it.
            tilt = min(tilt, degrees(acos(clamp(-front.y / FORK_LENGTH, -1, 1))))
        self.weapon.rotation = (tilt, degrees(atan2(way.x, way.z)), 0)
        # While the hero stands, the shaft stands on the ground, however high the hand is.
        stands = (1 - self.move_amount) * (1 - works)
        self.weapon.position -= way * (front.y - SHAFT_END) * stands

    def _place_of(self, joint) -> Vec3:
        return Vec3(*self.figure.getRelativePoint(joint, (0, 0, 0)))

    def _make_eye(self) -> Entity:
        """One big eye in the middle of the face that moves together with the head."""
        eye = lit_shape(self.figure, ball(), "#f2ead2", (0, 1.645, 0.066), 0.085, shine=0.6)
        lit_shape(eye, ball(), "#7a3b12", (0, 0, 0.30), 0.55, shine=0.6)
        lit_shape(eye, ball(), "#0a0705", (0, 0, 0.46), 0.32, shine=0.8)
        self.body.update(0, force=True)
        self.head = follow_joint(self.body, "Head")
        eye.wrtReparentTo(self.head)
        return eye

    def _wanted_rotation(self) -> float:
        dx, dy = self.unit.looks_toward
        return degrees(atan2(dx, -dy))


def _closer(amount: float, is_wanted: bool, change: float) -> float:
    """Move an amount toward 1 or 0, but not farther than the change."""
    return amount + clamp(is_wanted - amount, -change, change)


def _turn_toward(way: Vec3, wanted: Vec3, most: float) -> Vec3:
    """Turn a direction toward another one, but not by more than this many degrees."""
    angle = degrees(acos(clamp(way.dot(wanted), -1, 1)))
    if angle <= most:
        return wanted
    # Along the shortest arc. Exactly opposite directions have no shortest one, so go over the top.
    if angle > 179:
        wanted, angle = Vec3(0, 1, 0), 90
    part, whole = radians(most), radians(angle)
    return ((way * sin(whole - part) + wanted * sin(part)) / sin(whole)).normalized()
