from dataclasses import replace
from math import acos, atan2, cos, degrees, floor, hypot, pi, radians, sin, sqrt

from panda3d.core import TransparencyAttrib
from ursina import Entity, Vec3, camera, clamp, color, scene, time

from client.config import ENEMY_HURT_COLOR, GOLD_COLOR, HP_COLOR, PLAYER_HURT_COLOR
from client.core.unit import Unit
from client.world.bodies import follow_joint, let_go, loop, put_away, show_moment, take_body
from client.world.castaway import Castaway, shaft_way
from client.world.cleanup import destroy_all, set_enabled
from client.world.directions import rotation_along, turn_toward
from client.world.effects import GLORY, SPRAY, STEP_DUST, Flying, Wave
from client.world.feathers import STANDING_FEATHER, make_feather
from client.world.fleece import make_roll
from client.world.health_bar import HealthBar, show_number
from client.world.leap import Leap
from client.world.looks import AFTER_BLOW, SkillLook, look_of
from client.world.name_tag import NameTag
from client.world.speech_bubble import SpeechBubble
from client.world.shapes import ball, eyelid, foam, lit_shape, ring, slope_at, to_3d
from client.world.shell import ON_THE_STONE, make_shell
from client.world.sounds import sounds
from client.world.terrain import WATER_LEVEL, ground_height
from client.world.torch import Torch
from client.world.trail import Trail
from client.world.wax import make_wax
from shared.quests import (
    FOOD_HEALING, HEAVE_TIME, LIFT_TIME, PICK_TIME, STICKING_TIME, STROKE_TIME, blow_time as time_to_blow, gather_time as time_to_gather,
    wax_time as time_to_take_wax,
)
from shared.polyphemus import GIANT_SKILLS
from shared.skills import WAVE, WAVE_SLOT, Skill, skill_of
from shared.units import PEACEFUL, ROAR_TIME, SLAM_DELAY

# Tiles per second at which the feet of the hero do not slide. Someone smaller takes shorter steps.
WALK_ANIMATION_SPEED = 1.8
RUN_ANIMATION_SPEED = 1.95  # tools/convert_hero.py prints it
RUNS_FROM = 3.0  # tiles per second; slower units walk
HERO_HEIGHT = 1.75
KNEES_LAND, CHEST_LANDS = 25 / 62, 54 / 62  # parts of the whole fall, see tools/hero_death.py
TURNS_AWAY = -65  # degrees that a dying cyclops turns on his knees, so he does not fall on whoever beat him
DROP_GRAVITY = 9  # tiles per second squared, for a weapon that falls out of the hand
SHAFT_END = 0.80  # from the hand to the lower end of a shaft
STAFF_HAND_HEIGHT = 1.06  # of the hero's hand on a standing shaft, see STAFF_HAND in tools/hero_moves.py
FORK_LENGTH = 1.14  # from the front hand to the prongs, which slide on the ground while raking
STANDING_SHAFT = Vec3(0, 1, 0.02)  # where the shaft points while standing and running
CARRIED_SHAFT = Vec3(0, 0.45, 0.9)
GRAB_TIME, TAKE_TIME = 0.55, 1.12  # seconds: the hand reaches the pitchfork, and the movement ends
PICK_HOLDS, PICK_THROWS = 0.78, 1.85  # seconds: the hands hold the vegetable, and let it go
SHELL_TAKEN, SHELL_SOUNDS, SHELL_BACK = 0.36, 1.0, 2.40  # seconds: in the hand, at the lips, on the stone again
SWORD_LEFT, SWORD_TAKEN = 0.46, 3.20  # seconds: the left sword stands in the ground, and is in the hand again
SHELL_MOVES_IN = 0.16  # seconds between the stone and the hand, which is not always quite there
FEATHER_TAKEN, FEATHER_HIDDEN = 0.50, 1.66  # seconds: in the hand, and behind the belt
WAX_TAKEN, WAX_HIDDEN = 0.95, 2.14  # the same; before that it is still in the hollow
FIND_MOVES_IN = 0.14
ROLL_ON_BACK = {"male": Vec3(0, 0.02, -0.21), "female": Vec3(0, 0.02, -0.17)}  # the fleece behind the belt, seen from the hips
ROLL_TILT = 8  # degrees
GATHERED_AT = Vec3(-0.10, 0.20, 0.58)  # where the hand takes it, seen from the player; see FEATHER_IN_GROUND in tools/hero_moves.py
SWORD_BACK = {"feather": 2.62, "wax": 3.08, "fleece": 2.62}  # seconds: after it, the left sword is in the hand again
FORK_LEANS, FORK_BACK = (0.0, 0.33), (3.34, 3.60)  # seconds: it goes to the stone, and back to the hand
STRAINS_FROM, STRAINS_UNTIL = 0.95, 2.40  # seconds: while trying to lift the stone
# The pitchfork that leans on the stone: its lower end, and where it points. See AT_FORK in tools/hero_moves.py.
LEANING_FORK = Vec3(0.50, 0, 0.04), Vec3(0, 0.96, 0.285).normalized()
# Seconds: while somebody lifts the stone. See LIFT_KEYS in tools/hero_moves.py.
STONE_RISES, STONE_GOES, STONE_FALLS = 2.25, 4.17, 7.05
FORK_FALLS, FORK_LIES = 2.45, 3.05  # the pitchfork slides off the stone
GIFT_RISES, GIFT_WAITS, GIFT_TAKEN = 4.45, 5.75, 6.22
GIFT_PLACE = Vec3(0.24, 1.12, 0.56)  # where the hand takes the new weapon, seen from the player
GIFT_DEPTH = 2.5  # tiles that it comes up
FORGETS_FORK_AT = 6.0  # tiles; when the player is so far away, the old pitchfork disappears
LONGEST_LUNGE = 0.6  # tiles that a shaft slides forward through the hands to a far enemy
FEET_APART = 32 / 24  # seconds of a stab; after that the front foot steps back. See AFTER_STAB in tools/hero_moves.py
CHANGES_HANDS_IN = 0.09  # seconds between a cut with one sword and with the other
NEW_FIGHT = 1.2  # seconds without a blow; then the right hand begins again
HEAVY_WOUND, HEAVY_PITCH = 40, 0.78  # so much lost HP sounds lower
# The flat side of an axe looks this way, seen from the player: when it stands upright, and when it is carried or
# used. Then one edge looks at the ground.
BLADES_UPRIGHT, BLADES_DOWN = Vec3(0.25, 0, 1), Vec3(1, 0, 0)
BLADES_FLAT = Vec3(0, 1, 0)  # one edge looks to the side
TURN_SPEED = 11  # how quickly the body turns to a new direction
LEAN_IN_TURNS = 0.035  # degrees to the side for every degree per second
MOST_LEAN = 11  # degrees
SETTLE_SPEED = 5  # how quickly the legs come to rest after running; the nearer to rest, the slower
LAST_STEP_PACE = 0.65  # the legs do not move slower than this until they rest
WHIRLS_AROUND = Vec3(-0.10, 0, 0.17)  # the left foot, on which the body turns in a whirl
SKILL_TURNS = 4000  # the same as SHAFT_TURNS, for a strong blow, which is much quicker
SHAFT_TURNS = 900  # degrees per second at most, so the shaft never jumps to a new direction
# Tiles from the hand to the middle of an axe: from the right one while it lies on the shoulder, and from the left
# one in a fight. SHAFT_END is measured from the same middle.
AXE_CARRIED_AT, AXE_USED_AT = 0.50, 0.62
AXE_FALLS_AT = 0.65  # tiles to the right of a dying player
AXE_TURNS = 1800  # it flies faster
FOAM_RADIUS = 0.36  # around someone who wades
SLAM_HITS_AT = 31 / 24  # seconds into its animation
EYE_OPEN, EYE_ANGRY, EYE_CLOSED = -32, -12, 36  # degrees that the upper lid of a cyclops is turned
FOOT_LANDS = {"run": 0.16, "walk": 0.33}  # part of the animation; the other foot lands half of it later
BODY_LANDS = 0.55  # part of the fall of a player
ROAR_SOUNDS = 0.45  # seconds: the mouth opens
WHOOSH_PEAK = 0.13  # seconds into that sound
RAKE_SOUNDS = 0.35  # seconds into a stroke
BLINK_EVERY, BLINK_TIME = 3.7, 0.16  # seconds
OFF_GROUND = 0.05  # tiles; whoever floats higher in the sea has no ring under the feet
HEALTH_BAR_TIME = 5.0  # seconds the HP bar stays after the last attack or wound


class Character(Entity):
    """The 3D figure of one unit: its body, weapon, name and HP bar."""

    def __init__(self, unit: Unit, ring_color: str, name: str | None = None) -> None:
        """name is shown above the head; players have it in their profile."""
        super().__init__()
        name = unit.profile.name if unit.profile else name
        self.unit = unit
        self.look = look_of(unit.kind, unit.profile, unit.weapon)
        self.scale = self.look.scale

        self.figure = Entity(parent=self)  # the part that falls over when the unit dies
        self.body = take_body(self.look)
        self.body.reparentTo(self.figure)
        self.body.setShaderInput("skin_color", Vec3(*self.look.skin))
        self.body.setShaderInput("cloth_color", Vec3(*self.look.cloth))
        self.body.setShaderInput("trim_color", Vec3(*self.look.trim))
        self.body.setShaderInput("mantle_color", Vec3(*(self.look.mantle or self.look.cloth)))
        self.body.setShaderInput("hair_color", Vec3(*self.look.hair))
        self.body.setShaderInput("eye_color", Vec3(*self.look.eyes))
        self.body.setShaderInput("flash", 0.0)
        self.body.setShaderInput("walking", 0.0)
        self.body.setShaderInput("trim_shine", self.look.trim_shine)
        self.body.setShaderInput("rough_skin", float(self.look.has_rough_skin))

        # Several animations play at once; the amounts say how much of each one is visible.
        speed = unit.stats.speed / self.look.scale
        runs = speed >= RUNS_FROM
        self.moves = ("run", self.look.armed_run) if runs else ("walk", self.look.armed_walk)  # with empty hands, and armed
        steps_speed = (RUN_ANIMATION_SPEED if runs else WALK_ANIMATION_SPEED) * self.look.height / HERO_HEIGHT
        self.move_rate = speed / steps_speed
        self.held = unit.weapon or "pitchfork"  # which weapon of a player is drawn
        self.attack_now = self.look.attack  # the animation of the last blow
        self.attack_shares = {self.look.attack: 1.0}  # when one blow follows another, both are visible for a moment
        self.skill: Skill | None = None  # the last blow, if it was a strong one
        self.hits_shown = 0  # how many of its hits have already landed
        self._learn_attack()
        for animation in (*set(self.moves), "idle", self.look.armed_idle):
            loop(self.body, animation)
        self.body.setPlayRate(self.body.getDuration("rake") / STROKE_TIME, "rake")
        self.body.setPlayRate(self.body.getDuration("pick") / PICK_TIME, "pick")
        self.body.setPlayRate(self.body.getDuration("heave") / HEAVE_TIME, "heave")
        self.lift = "lift"  # which one: it depends on the gift
        self.body.setPlayRate(self.body.getDuration("die") / self.look.falls_in, "die")
        if self.look.has_club:
            self.body.setPlayRate(SLAM_HITS_AT / SLAM_DELAY, "slam")
            self.body.setPlayRate(self.body.getDuration("roar") / ROAR_TIME, "roar")
        self.slam_amount = self.roar_amount = 0.0
        self.slam_time = self.roar_time = 99.0  # seconds since each of them started
        self.anger = 0.0  # 1 = the skin is all red
        self.fallen = 0.0 if unit.is_alive else 1.0  # 1 = lies on the ground
        self.fall_amount = self.fallen
        self.castaway = Castaway(self)
        self.leap = Leap(self) if unit.kind == "player" else None  # over the bull
        self.is_ring_tilted = False
        self.led_pace: float | None = None  # a scene leads this one, and how quickly: 1 = as quickly as they run
        self.acting: dict[str, float] = {}  # movements that a scene shows instead of the usual ones, and how much of each
        self.dropped: tuple[Vec3, Vec3, float] | None = None  # the weapon: from where, its direction, seconds ago
        if not unit.is_alive:
            self.body.pose("die", self.body.getNumFrames("die") - 1)
        self.holds_weapon = not self.look.comes_unarmed  # of a player: see take_time too
        self.move_amount = 0.0
        self.attack_amount = 0.0
        self.rake_amount = 0.0
        self.rake_time = 99.0  # seconds since the last stroke at the hay started
        self.pick_amount = 0.0
        self.pick_time = 99.0  # seconds since the player bent down to a vegetable
        self.blow_amount = 0.0
        self.blow_time = 99.0  # seconds since the player reached for the seashell
        self.shell: Entity | None = None  # made when it is needed
        self.gather_amount = 0.0
        self.gather_time = 99.0  # seconds since the player reached for a feather or for wax
        self.finds: dict[str, Entity] = {}  # the feather, the wax and the fleece, made when they are needed
        self.has_fleece = False  # behind the belt
        self.fleece: Entity | None = None
        self.heave_amount = 0.0
        self.heave_time = 99.0  # seconds since the player began to lift the stone
        self.lift_amount = 0.0
        self.lift_time = 99.0  # the same, but this time it goes up
        self.take_amount = 0.0
        self.take_time = 99.0  # seconds since the pitchfork was taken
        self.was_armed = unit.is_armed
        self.is_second = False  # the last attack was made with the left hand
        self.attack_time = 99.0  # seconds since the last attack started
        self.standing_foot = 0  # 0 or 1: which one landed last
        self.steps_made = 0
        self.shaft_way = STANDING_SHAFT.normalized()
        self.torch: Torch | None = None  # in the labyrinth
        self._blend_animations()

        self.eye = self._make_eye() if self.look.has_one_eye else None
        self.hand = follow_joint(self.body, "RightGrip")
        self.other_hand = follow_joint(self.body, "LeftGrip")
        self.weapon = self.look.make_weapon(self.figure) if self.look.make_weapon else None
        if self.look.comes_unarmed:
            self.weapon.enabled = False
        self.trails = [Trail() for _ in range(2 if self.look.has_two else 1)] if unit.kind == "player" else []
        self.old_fork: Entity | None = None  # lies on the ground after the stone gave a better weapon

        # A ring on the ground tells units apart.
        self.ring = Entity(
            parent=self, model=ring(0.38, 0.43), color=color.hex(ring_color), y=0.02,
            double_sided=True, alpha=0.8,
        )
        self.ring.setTransparency(TransparencyAttrib.MAlpha)
        self.foam = Entity(parent=self, model=foam(FOAM_RADIUS), double_sided=True, enabled=False)
        self.foam.setTransparency(TransparencyAttrib.MAlpha)
        self.foam.setBin("fixed", 5)  # after the sea, which is see-through too
        self.health_bar = HealthBar(ring_color)
        self.bubble = SpeechBubble() if unit.profile else None  # only players write
        self.name_tag = NameTag(name, ring_color, unit.level if unit.profile else None) if name else None

        self.seen_attacks = unit.attacks_made
        self.seen_skills = self.seen_wave = unit.skills_made
        self.seen_pushes = unit.pushes_made
        self.seen_strokes = unit.strokes_made
        self.seen_picks = unit.picks_made
        self.seen_blows = unit.blows_made
        self.seen_gathers = unit.gathers_made
        self.seen_stings = unit.stings_made
        self.seen_heaves = unit.heaves_made
        self.seen_lifts = unit.lifts_made
        self.seen_slams = unit.slams_made
        self.seen_roars = unit.roars_made
        self.seen_hp, self.seen_added_hp = unit.hp, unit.added_hp
        self.seen_level = unit.level
        self.peace_time = HEALTH_BAR_TIME  # seconds since the last attack or wound
        self.flash = 0.0
        self.is_highlighted = self.is_friend = False  # the mouse is over it; and it is somebody to talk with
        self.has_no_signs = False  # no name and no bar over the head: the camera is too close
        self.rotation_y = self._wanted_rotation()

    def _lay_ring_on_slope(self) -> None:
        slope = slope_at(self.x, -self.z)
        if slope or self.is_ring_tilted:
            self.is_ring_tilted = bool(slope)
            self.ring.setHpr(scene, 0, slope, 0)

    @property
    def height(self) -> float:
        return (self.look.seen_height or self.look.height) * self.look.scale

    @property
    def half_width(self) -> float:
        """For the mouse: a person is narrow."""
        return self.height * 0.25

    @property
    def is_swinging(self) -> bool:
        """An attack has started, but it can still be avoided."""
        return self.unit.is_alive and self.attack_time < self.unit.stats.strike_delay

    @property
    def is_slamming(self) -> bool:
        """The club is on its way to the ground."""
        return self.unit.is_alive and self.slam_time < SLAM_DELAY

    @property
    def has_shell(self) -> bool:
        return self.unit.is_alive and self.blow_amount > 0 and SHELL_TAKEN <= self.shell_time < SHELL_BACK

    @property
    def shell_time(self) -> float:
        """Seconds since the hand began to reach for the shell. A sword must be put away before that."""
        return self.blow_time - (STICKING_TIME if self.look.has_two else 0)

    @property
    def find_time(self) -> float:
        """The same as shell_time, for a feather and for wax."""
        return self.gather_time - (13 / 24 if self.look.has_two else 0)

    @property
    def has_find(self) -> bool:
        """Is the feather or the wax in the hand?"""
        taken, hidden = (WAX_TAKEN, WAX_HIDDEN) if self.unit.gathered == "wax" else (FEATHER_TAKEN, FEATHER_HIDDEN)
        return self.unit.is_alive and self.gather_amount > 0 and taken <= self.find_time < hidden

    @property
    def strain(self) -> float:
        """How strongly this one pulls the heavy stone now, from 0 to 1."""
        seconds, amount = min((self.heave_time, self.heave_amount), (self.lift_time, self.lift_amount))
        if not STRAINS_FROM < seconds < STRAINS_UNTIL or not self.unit.is_alive:
            return 0.0
        return amount * sin(pi * (seconds - STRAINS_FROM) / (STRAINS_UNTIL - STRAINS_FROM)) ** 0.5

    @property
    def is_lifting(self) -> bool:
        """And the stone obeys."""
        return self.unit.is_alive and self.lift_time < LIFT_TIME

    @property
    def between_hands(self) -> Vec3:
        left, right = (scene.getRelativePoint(hand, (0, 0, 0)) for hand in (self.other_hand, self.hand))
        return Vec3(*(left + right) / 2)

    @property
    def head_place(self) -> Vec3:
        """Only known for a cyclops, whose eye moves together with the head."""
        return Vec3(*scene.getRelativePoint(self.head, (0, 0, 0)))

    def refresh(self) -> None:
        """Move, turn and animate the character to match its unit."""
        place = to_3d(*self.unit.position)
        if self.unit.kind == "cyclops":
            place.y = ground_height(place.x, place.z)  # 0 on the island, lower while he comes from the sea
        self.position = place + self.castaway.drift
        feet = place.y if self.castaway.is_helpless else self.y
        is_wading = feet < WATER_LEVEL < feet + self.height
        set_enabled(self.foam, is_wading)
        if is_wading:
            self.foam.y = (WATER_LEVEL + 0.03 - feet) / self.scale_y
            self.foam.scale = 1.1 + 0.12 * sin(time.monotonic() * 4)
        turn = (self._wanted_rotation() - self.rotation_y + 180) % 360 - 180  # the shorter way
        turned = turn * min(1, time.dt * TURN_SPEED)
        self.rotation_y += turned
        self._lean_into_turn(turned / time.dt if time.dt else 0.0)

        self._lay_ring_on_slope()

        self.peace_time += time.dt
        self._notice_attacks()
        self._notice_damage()
        self._notice_level()
        self._show_anger()
        self._fall()
        self._blend_animations()
        if self.weapon and self.holds_weapon:
            if self.attack_amount > 0 and not self.look.has_club:
                show_moment(self.body, self.attack_now, self.attack_time * self._attack_rate)
            self._hold_weapon()
            self._leave_trail()
        self._hold_shell()
        self._hold_find()
        self._wear_fleece()
        if self.torch:
            self.torch.burn(self.move_amount, self.forward)

        set_enabled(self.ring, self.unit.is_alive and not is_wading and not self.castaway.is_helpless and self.castaway.drift.y < OFF_GROUND and not (self.leap and self.leap.is_in_air) and self.unit.kind not in PEACEFUL and self.holds_weapon)
        # The bar of a cyclops is big and at the top of the screen, see hud.py.
        is_fighting = self.unit.is_alive and self.peace_time < HEALTH_BAR_TIME and self.unit.kind == "player"
        self.health_bar.refresh(
            not self.has_no_signs and (is_fighting),
            self.position + Vec3(0, self.height + 0.35, 0),
            self.unit.hp / self.unit.stats.max_hp,
        )
        if self.name_tag:
            self.name_tag.refresh(self.unit.is_alive and not self.has_no_signs, self.position + Vec3(0, self.height + 0.5, 0))
            if self.bubble:
                self.bubble.refresh(
                    self.unit.words if self.unit.is_alive and not self.has_no_signs else "",
                    self.name_tag.top + camera.up * (0.008 * camera.fov)
                )

    def remove(self) -> None:
        """Take the character out of the game."""
        self.health_bar.remove()
        for trail in self.trails:
            destroy_all(trail)
        if self.old_fork:
            destroy_all(self.old_fork)
        if self.name_tag:
            self.name_tag.remove()
        if self.bubble:
            self.bubble.remove()
        if self.eye:
            destroy_all(self.eye)
            let_go(self.body, "Head", self.head)
        if self.look.has_two:
            self.weapon.let_go()  # the hands will be used again
        let_go(self.body, "RightGrip", self.hand)
        let_go(self.body, "LeftGrip", self.other_hand)
        put_away(self.body, self.look)
        destroy_all(self)

    @property
    def _attacks(self) -> tuple[str, ...]:
        """Names of the animations of every blow with this weapon."""
        others = [name for name in (self.look.second_attack, self.look.next_attack) if name]
        return self.look.attack, *others, *(skill.animation for skill in self.look.skills)

    @property
    def _attack_rate(self) -> float:
        """How quickly the last blow is played. Strong ones are made at the right speed."""
        return 1.0 if self.skill else self.attack_speed

    @property
    def _skill_look(self) -> SkillLook | None:
        return self.look.skills[self.unit.skill_slot] if self.skill else None

    def stand_like(self, idle: str, walk: str) -> None:
        """From now on it stands and walks with its weapon in another way."""
        if (idle, walk) == (self.look.armed_idle, self.look.armed_walk):
            return
        for old in (self.look.armed_idle, self.look.armed_walk):
            self.body.setControlEffect(old, 0.0)
        self.look = replace(self.look, armed_idle=idle, armed_walk=walk)
        self.moves = (self.moves[0], walk)
        for animation in (idle, *self.moves):  # both walks begin together: the first one says when a foot lands
            loop(self.body, animation)

    def take_torch(self) -> None:
        """For the whole time in the labyrinth: whoever goes out of it gets a new figure."""
        if self.torch:
            return
        self.torch = Torch(self.hand, self.figure)
        for animation in ("idle_torch", *self.moves, "run_torch"):  # all runs begin together: the first one says when a foot lands
            loop(self.body, animation)

    def take_landed_hits(self) -> list[Skill]:
        """The strong blow once for each of its hits that has landed since the last call."""
        if not self.skill or not self.unit.is_alive:
            return []
        landed = sum(self.attack_time >= seconds for seconds in self.skill.hits_at)
        new, self.hits_shown = landed - self.hits_shown, landed
        return [self.skill] * new

    def takes_wave(self) -> bool:
        """Has the player just begun to call the wave? Each time it is True only once."""
        if self.skill is not WAVE or self.seen_wave == self.seen_skills:
            return False
        self.seen_wave = self.seen_skills
        return True

    def _start_blow(self, animation: str, skill: Skill | None) -> None:
        self.attack_now, self.skill, self.hits_shown = animation, skill, 0
        self.attack_time = 0.0
        self.rake_time = 99.0
        self.peace_time = 0.0
        self.body.play(animation)

    def _next_blow(self) -> str:
        """Name of the animation. Someone who has just stabbed does not have to step forward again."""
        look = self.look
        if self.is_second:
            return look.second_attack
        stands_apart = self.attack_now in (look.attack, look.next_attack) and self.attack_time * self.attack_speed < FEET_APART
        return look.next_attack if look.next_attack and stands_apart and not self.unit.is_moving else look.attack

    def _learn_attack(self) -> None:
        """Every weapon has its own movement. It must hit at the moment when the server says so."""
        self.attack_speed = self.look.attack_hits_at / self.unit.stats.strike_delay
        for attack in self._attacks:
            self.body.setPlayRate(self.attack_speed, attack)
        for skill in self.look.skills:
            self.body.setPlayRate(1.0, skill.animation)
        self.body.setPlayRate(self.body.getDuration(self.look.blow) / time_to_blow(self.unit.weapon), self.look.blow)
        self.attack_length = self.body.getDuration(self.look.attack) / self.attack_speed

    def _notice_attacks(self) -> None:
        self.attack_time += time.dt
        self.rake_time += time.dt
        self.pick_time += time.dt
        self.blow_time += time.dt
        self.gather_time += time.dt
        self.heave_time += time.dt
        self.lift_time += time.dt
        self.take_time += time.dt
        self.slam_time += time.dt
        self.roar_time += time.dt
        if self.unit.pushes_made != self.seen_pushes:  # the wave: whatever he was doing, he stops
            self.seen_pushes = self.unit.pushes_made
            self.attack_time = self.slam_time = self.roar_time = 99.0
            Flying(SPRAY, self.position + Vec3(0, 0.3, 0))
        if self.unit.slams_made != self.seen_slams:
            self.seen_slams = self.unit.slams_made
            self.slam_time = 0.0
            self.body.play("slam")
            self._sound_whoosh(SLAM_DELAY)
        if self.unit.roars_made != self.seen_roars:
            self.seen_roars = self.unit.roars_made
            self.roar_time = 0.0
            self.body.play("roar")
            sounds.play("roar", self.position, after=ROAR_SOUNDS)
        if self.unit.is_armed and not self.was_armed:
            self.was_armed = True
            self.take_time = 0.0
            self.body.play("take")
        if self.unit.attacks_made != self.seen_attacks:
            self.seen_attacks = self.unit.attacks_made
            self.is_second = bool(self.look.second_attack) and not self.is_second and self.attack_time < NEW_FIGHT
            self._start_blow(self._next_blow(), None)
            self._sound_whoosh(self.unit.stats.strike_delay)
        if self.unit.skills_made != self.seen_skills:
            self.seen_skills = self.unit.skills_made
            is_giant = self.unit.kind == "polyphemus"
            skill = GIANT_SKILLS[self.unit.skill_slot] if is_giant else skill_of(self.held, self.unit.skill_slot)
            if skill and self.look.skills:
                self._start_blow(self.look.skills[self.unit.skill_slot].animation, skill)
                for seconds in () if skill is WAVE else skill.hits_at:
                    self._sound_whoosh(seconds)
        if self.unit.strokes_made != self.seen_strokes:
            self.seen_strokes = self.unit.strokes_made
            self.rake_time = 0.0
            self.body.play("rake")
            sounds.play("hay", self.position, after=RAKE_SOUNDS)
        if self.unit.picks_made != self.seen_picks:
            self.seen_picks = self.unit.picks_made
            self.pick_time = 0.0
            self.body.play("pick")
            sounds.play("pull", self.position, after=PICK_HOLDS)
        if self.unit.blows_made != self.seen_blows:
            self.seen_blows = self.unit.blows_made
            self.blow_time = 0.0
            self.body.play(self.look.blow)
            sounds.play("shell", self.position, after=SHELL_SOUNDS - self.shell_time)
        if self.unit.gathers_made != self.seen_gathers:
            self.seen_gathers = self.unit.gathers_made
            self.gather_time = 0.0
            is_wax = self.unit.gathered == "wax"
            self.body.play(self.look.wax if is_wax else self.look.gather)
            waits = (WAX_TAKEN - 0.25 if is_wax else FEATHER_TAKEN) + self.gather_time - self.find_time
            sounds.play("hay", self.position, loudness=0.5, pitch=0.8 if is_wax else 1.3, after=waits)
        if self.unit.heaves_made != self.seen_heaves:
            self.seen_heaves = self.unit.heaves_made
            self.heave_time = 0.0
            self.body.play("heave")
            sounds.play("stone", self.position, after=STRAINS_FROM)
        if self.unit.lifts_made != self.seen_lifts:
            self.seen_lifts = self.unit.lifts_made
            self.lift_time = 0.0
            self.lift = look_of("player", self.unit.profile, self.unit.weapon).lift
            self.body.setPlayRate(self.body.getDuration(self.lift) / LIFT_TIME, self.lift)
            self.body.play(self.lift)
            for moment, pitch in ((STRAINS_FROM, 1.0), (STONE_RISES, 0.85), (STONE_GOES - 0.7, 0.95)):
                sounds.play("stone", self.position, pitch=pitch, after=moment)
            sounds.play("gift", self.position, after=STONE_GOES - 0.3)
            sounds.play("whoosh", self.position, loudness=0.7, pitch=0.8, after=GIFT_TAKEN + 0.15)

    def _sound_whoosh(self, hits_after: float) -> None:
        """Loudest just before the weapon hits. hits_after: seconds from now."""
        pitch = self.look.whoosh_pitch
        sounds.play("whoosh", self.position, pitch=pitch, after=max(hits_after - WHOOSH_PEAK / pitch, 0))

    def _notice_damage(self) -> None:
        lost = self.seen_hp - self.unit.hp + self.unit.added_hp - self.seen_added_hp
        self.seen_hp, self.seen_added_hp = self.unit.hp, self.unit.added_hp
        if lost > 0:
            self.flash = 1.0
            self.peace_time = 0.0
            if self.unit.stings_made != self.seen_stings:
                sounds.play("bee", self.position, pitch=1.15)
            else:
                sounds.play("hit", self.position, pitch=HEAVY_PITCH if lost >= HEAVY_WOUND else 1.0)
            # Different sides, so the numbers of two fighters do not cover each other.
            is_player = self.unit.kind == "player"
            show_number(
                self.position + Vec3(0, self.height * 0.8, 0), str(lost),
                PLAYER_HURT_COLOR if is_player else ENEMY_HURT_COLOR, side=-0.9 if is_player else 0.9,
            )
        self.seen_stings = self.unit.stings_made
        if lost <= -FOOD_HEALING / 4 and self.unit.level == self.seen_level:  # resting heals slower, so this was food
            show_number(self.position + Vec3(0, self.height * 0.8, 0), f"+{-lost}", HP_COLOR, side=0.9)
            sounds.play("eat", self.position)
        self.flash = max(0.0, self.flash - time.dt * 5)
        self.body.setShaderInput("flash", self.flash or (-1.0 if self.is_friend else 0.2) * self.is_highlighted)

    def _notice_level(self) -> None:
        if self.unit.level == self.seen_level:
            return
        self.seen_level = self.unit.level
        self.name_tag.show_level(self.unit.level)
        ground = self.position + Vec3(0, 0.06, 0)
        Flying(GLORY, ground)
        sounds.play("level_up", self.position)
        for delay in (0, 0.25):
            Wave(ground, 1.7, 0.9, color.hex(GOLD_COLOR), 0.9, delay=delay)

    def _lean_into_turn(self, turning: float) -> None:
        """Someone who runs leans toward the side where he turns. turning: degrees per second."""
        wanted = clamp(turning * LEAN_IN_TURNS, -MOST_LEAN, MOST_LEAN) * self.move_amount
        self.figure.rotation_z += (wanted - self.figure.rotation_z) * min(1, time.dt * 9)

    def _show_anger(self) -> None:
        if not self.look.angry_skin:
            return
        self.anger = _closer(self.anger, self.unit.is_enraged, time.dt)
        calm, angry = Vec3(*self.look.skin), Vec3(*self.look.angry_skin)
        self.body.setShaderInput("skin_color", calm + (angry - calm) * self.anger)
        self.iris.color = color.hex("#ff3a10" if self.unit.is_enraged else "#7a3b12")
        self._move_lids(calm + (angry - calm) * self.anger)

    def _move_lids(self, skin: Vec3) -> None:
        """He blinks, narrows his eye when he is angry, and closes it when he dies."""
        tint = color.rgb(*(light ** (1 / 2.2) for light in skin * 0.92))
        for lid in self.lids:
            lid.color = tint
        wanted = EYE_OPEN + (EYE_ANGRY - EYE_OPEN) * self.anger
        if time.monotonic() % BLINK_EVERY < BLINK_TIME:
            wanted = EYE_CLOSED
        wanted += (EYE_CLOSED - wanted) * clamp(self.fallen * 1.6 - 0.6, 0, 1)
        self.lids[0].rotation_x += (wanted - self.lids[0].rotation_x) * min(1, time.dt * 25)

    def _fall(self) -> None:
        """Every new life starts with a new character, so nobody has to stand up again."""
        if self.unit.is_alive:
            return
        if not self.fallen:
            self.body.play("die")
        before = self.fallen
        self.fallen = min(1.0, self.fallen + time.dt / self.look.falls_in)
        if before < BODY_LANDS <= self.fallen and not self.look.has_club:  # a cyclops: see cyclops_effects.py
            sounds.play("fall", self.position)

    def _blend_animations(self) -> None:
        change = time.dt * 8
        self.castaway.move()
        if self.leap:
            self.leap.move()
        is_alive, is_moving = self.unit.is_alive, self.unit.is_moving
        self._move_legs(change)
        self.fall_amount = max(_closer(self.fall_amount, not is_alive, time.dt * 10), min(self.castaway.lying * 5, 1))
        length = self.body.getDuration(self.attack_now) if self.skill else self.attack_length
        attacks = self.attack_time < length and is_alive
        after_blow = AFTER_BLOW.get(self.held) if self.unit.kind == "player" else None
        if after_blow and is_moving and self.attack_time > self.unit.stats.strike_delay + after_blow:
            attacks = False  # legs that run must be seen
        if min(self.rake_time, self.pick_time, self.blow_time, self.gather_time, self.heave_time, self.lift_time) < self.attack_time:
            attacks = False  # and the work that began after the blow
        if self.skill:
            attacks = is_alive and self.attack_time < (self.skill.time if is_moving else length)
        self._mix_attacks()
        self.attack_amount = _closer(self.attack_amount, attacks, change * 1.5 if attacks else change)
        # A little longer than one stroke, so there is no pause before the next one.
        rakes = self.rake_time < STROKE_TIME + 0.1 and is_alive and not is_moving
        self.rake_amount = _closer(self.rake_amount, rakes, change / 2)
        if self.castaway.lying:
            self.body.pose("die", self.castaway.lying * (self.body.getNumFrames("die") - 1))
        picks = self.pick_time < PICK_TIME and is_alive and not is_moving
        self.pick_amount = _closer(self.pick_amount, picks, change)
        blows = self.blow_time < time_to_blow(self.unit.weapon) and is_alive and not is_moving
        self.blow_amount = _closer(self.blow_amount, blows, change)
        takes_wax = self.unit.gathered == "wax"
        gather_length = (time_to_take_wax if takes_wax else time_to_gather)(self.unit.weapon)
        gathers = self.gather_time < gather_length and is_alive and not is_moving
        self.gather_amount = _closer(self.gather_amount, gathers, change)
        heaves = self.heave_time < HEAVE_TIME and is_alive and not is_moving
        self.heave_amount = _closer(self.heave_amount, heaves, change)
        lifts = self.lift_time < LIFT_TIME and is_alive and not is_moving
        self.lift_amount = _closer(self.lift_amount, lifts, change)
        takes = self.take_time < TAKE_TIME and is_alive and not is_moving
        self.take_amount = _closer(self.take_amount, takes, change)
        slams = self.slam_time < SLAM_DELAY * 1.65 and is_alive
        self.slam_amount = _closer(self.slam_amount, slams, change)
        roars = self.roar_time < ROAR_TIME and is_alive
        self.roar_amount = _closer(self.roar_amount, roars, change)
        self.figure.rotation_y = self.look.rake_turn * self.rake_amount
        self.figure.position = Vec3(0, 0, 0)
        self._whirl()
        if self.look.has_club:
            turned = clamp((self.fallen - KNEES_LAND) / (CHEST_LANDS - KNEES_LAND), 0, 1)
            self.figure.rotation_y = TURNS_AWAY * turned * turned * (3 - 2 * turned)
        self.body.setShaderInput("walking", self.move_amount)

        # The first ones take their part, the next ones share what is left.
        # The weapon is not in the hand yet.
        is_reaching = self.take_time < GRAB_TIME or not self.castaway.has_weapon
        carries = self.unit.is_armed and self.look.make_weapon is not None and self.holds_weapon and not is_reaching
        only_his = (("slam", self.slam_amount), ("roar", self.roar_amount)) if self.look.has_club else ()
        only_players = (
            *self.leap.amounts, (self.look.gather, 0 if takes_wax else self.gather_amount), (self.look.wax, self.gather_amount if takes_wax else 0),
        ) if self.unit.kind == "player" else ()
        amounts = dict.fromkeys(
            ("swept", "grab", "die", *dict(only_his), *self._attacks, "rake", "pick", self.look.blow, *dict(only_players), "heave", self.lift, "take", *self.moves,
             "idle", self.look.armed_idle, *(("run_torch", "idle_torch") if self.torch else ())),
            0.0,
        )
        left = 1.0
        for name, amount in (
            *self.acting.items(),
            ("swept", self.castaway.swept_amount),
            ("grab", self.castaway.grab_amount),
            ("die", self.fall_amount),
            *only_his,
            ("attack", self.attack_amount),
            ("rake", self.rake_amount),
            ("pick", self.pick_amount),
            (self.look.blow, self.blow_amount),
            *only_players,
            ("heave", self.heave_amount),
            (self.lift, self.lift_amount),
            ("take", self.take_amount),
            *((("run_torch", self.move_amount), ("idle_torch", 1.0)) if self.torch else ()),
            (self.moves[carries], self.move_amount),
            (self.look.armed_idle if carries else "idle", 1.0),
        ):
            amounts[name] = left * amount
            left -= amounts[name]
        attack = amounts.pop("attack")
        for name, share in self.attack_shares.items():
            amounts[name] = attack * share
        for name, amount in amounts.items():
            self.body.setControlEffect(name, amount)
        self.castaway.float()

    def _mix_attacks(self) -> None:
        """Go over from one blow to the next one. When no blow is visible, there is nothing to go over from."""
        change = time.dt / CHANGES_HANDS_IN if self.attack_amount > 0.05 else 1.0
        if self.attack_now not in self.attack_shares:
            self.attack_shares[self.attack_now] = 0.0
        for name, share in self.attack_shares.items():
            self.attack_shares[name] = _closer(share, name == self.attack_now, change)
        whole = sum(self.attack_shares.values()) or 1.0
        self.attack_shares = {name: share / whole for name, share in self.attack_shares.items()}

    def _whirl(self) -> None:
        """The whole body turns around the left foot."""
        look = self._skill_look
        if not look or not look.whirls or not self.attack_amount:
            return
        start, end = look.whirls
        part = clamp((self.attack_time - start) / (end - start), 0, 1)
        angle = -360 * part ** 1.2 * (1 + 0.2 * (1 - part))
        self.figure.rotation_y = angle
        x, z = WHIRLS_AROUND.x, WHIRLS_AROUND.z
        turned = Vec3(x * cos(radians(angle)) + z * sin(radians(angle)), 0, z * cos(radians(angle)) - x * sin(radians(angle)))
        self.figure.position += WHIRLS_AROUND - turned

    def _leave_trail(self) -> None:
        look = self._skill_look
        weapons = self.weapon.pair if self.look.has_two else (self.weapon,)
        for trail, weapon in zip(self.trails, weapons):
            points = look.trail if look and look.trail else (Vec3(0, 0, 0), Vec3(0, 1, 0))
            is_quick = look is not None and look.trail is not None and self.attack_time < self.skill.time and self.attack_amount > 0.9
            trail.follow(weapon, *points, is_quick_blow=is_quick)

    def _lunge(self) -> float:
        """How far the shaft goes through the hands: forward until the blow lands, and back again. The feet stay in their places."""
        if self.unit.kind != "player" or self.skill:
            return 0.0
        part = clamp(self.attack_time / (2 * self.unit.stats.strike_delay), 0, 1)
        return clamp(self.unit.attack_distance - self.look.lunges_from, 0, LONGEST_LUNGE) * sin(pi * part) * self.attack_amount

    def _move_legs(self, change: float) -> None:
        """While slowing down, the steps become both shorter and slower."""
        wanted = sqrt(self.unit.pace if self.led_pace is None else self.led_pace) if self.unit.is_alive else 0.0
        is_settling = wanted < self.move_amount and self.unit.kind == "player" and self.unit.is_alive
        if is_settling:
            change = time.dt * SETTLE_SPEED * (self.move_amount + 0.1)
        self.move_amount = _closer(self.move_amount, wanted, change)
        for move in (*self.moves, "run_torch") if self.torch else self.moves:
            self.body.setPlayRate(self.move_rate * max(wanted, LAST_STEP_PACE), move)
        self._notice_steps()

    def _notice_steps(self) -> None:
        """A step is made when a foot touches the ground, not when the character has moved far enough."""
        move = self.moves[0]
        passed = self.body.getCurrentFrame(move) / (self.body.getNumFrames(move) - 1)
        foot = floor((passed - FOOT_LANDS[move]) * 2) % 2
        if foot == self.standing_foot:
            return
        self.standing_foot = foot
        if self.unit.is_moving and self.unit.is_alive:
            self.steps_made += 1
            if self.look.has_heavy_steps:
                Flying(STEP_DUST, self.position + self.forward * 0.4 + Vec3(0, 0.1, 0))
                sounds.play("boom", self.position, loudness=0.5, pitch=1.05)
            elif not self.look.has_club:  # those of a cyclops: see cyclops_effects.py
                sounds.play("step", self.position)

    def _change_weapon(self) -> None:
        """The new one rises from under the stone, the old one stays on the ground."""
        if self.unit.weapon in (None, self.held) or self.lift_time < GIFT_RISES or self.dropped:
            return
        self.held = self.unit.weapon
        self.old_fork = self.weapon
        self.old_fork.world_parent = scene
        for animation in (*self._attacks, self.look.armed_idle, self.look.armed_run):
            self.body.setControlEffect(animation, 0.0)
        self.look = look_of("player", self.unit.profile, self.held)
        self.attack_now, self.attack_shares = self.look.attack, {self.look.attack: 1.0}
        while len(self.trails) < 1 + self.look.has_two:
            self.trails.append(Trail())
        self.moves = ("run", self.look.armed_run)
        for animation in (self.look.armed_idle, self.look.armed_run):
            loop(self.body, animation)
        self._learn_attack()
        self.weapon = self.look.make_weapon(self.figure)
        self.shaft_way = STANDING_SHAFT.normalized()

    def _forget_fork(self) -> None:
        if self.old_fork and (self.old_fork.position - self.position).length() > FORGETS_FORK_AT:
            destroy_all(self.old_fork)
            self.old_fork = None

    def _hold_weapon(self) -> None:
        if self.unit.kind == "player":
            self._change_weapon()
            self._forget_fork()
        set_enabled(self.weapon, self.unit.is_armed and self.take_time >= GRAB_TIME)
        self._hold_or_drop()
        self.castaway.hold_weapon()

    def _hold_or_drop(self) -> None:
        if self.look.has_two and self.fallen:
            # At once, because the hands go to the wound and the blades would go through the body.
            self.weapon.fall(has_fallen=self.fallen == 1)
        elif self.fallen >= KNEES_LAND * 0.8:
            self._drop_weapon()
        elif self.look.is_held_firmly:
            self.weapon.position = self._place_of(self.hand)
            self.weapon.setQuat(self.hand.getQuat(self.figure))  # it moves as one with the hand
        elif self.look.has_blades:
            self._hold_axe()
        elif self.look.has_two:
            self._hold_swords()
        else:
            self._turn_shaft()

    @property
    def _two_handed(self) -> float:
        """How much of a blow is seen now that both hands make. While the left one calls the wave, the right one holds the weapon."""
        if self.unit.kind != "player" or not self.look.skills:
            return self.attack_amount
        return self.attack_amount * (1 - self.attack_shares.get(self.look.skills[WAVE_SLOT].animation, 0))

    def _hold_axe(self) -> None:
        """It points where the right hand points it. Only the place where the hands hold it changes."""
        right, left = self._place_of(self.hand), self._place_of(self.other_hand)
        way = Vec3(*self.figure.getRelativeVector(self.hand, (0, 1, 0))).normalized()
        way = self.shaft_way = turn_toward(self.shaft_way, way, AXE_TURNS * time.dt)
        self._point_weapon(way)
        upright = max(self.lift_amount, self.blow_amount, self.gather_amount)
        look = self._skill_look
        flat = self.attack_amount * self.attack_shares.get(look.animation, 0) if look and look.is_flat else 0.0
        across = BLADES_DOWN + (BLADES_FLAT - BLADES_DOWN) * flat
        self._turn_blades(way, across + (BLADES_UPRIGHT - across) * upright)
        # Upright it stands on the ground beside the player, or it is raised up right after it was taken.
        standing = right - way * (right.y - SHAFT_END) * (1 - self.lift_amount)
        place = right + way * AXE_CARRIED_AT * (1 - upright) + (standing - right) * upright
        # In a fight the left hand holds the end of the axe, and the right one slides along it.
        self.weapon.position = place + (left + way * AXE_USED_AT - place) * clamp(self._two_handed * 3 - 2, 0, 1)
        if self.lift_time < LIFT_TIME:
            self._take_gift(way)

    def lay_axe(self, lies: tuple[Vec3, Vec3] | None, standing: float) -> None:
        """For someone who takes the axe from the ground. lies: where its handle is and points; None = in the hand.

        standing: 1 = already stands as usual, and it lies on the shoulder.
        """
        if lies:
            place, way = lies
            self.shaft_way = way
            self._point_weapon(way)
            self.weapon.position = place + way * AXE_CARRIED_AT
        self._turn_blades(self.shaft_way, Vec3(0, 1, 0) + (BLADES_DOWN - Vec3(0, 1, 0)) * standing)

    def raise_shaft(self, lies: Vec3 | None, ahead: Vec3, standing: float) -> None:
        """The same for a shaft: its lower end stays on the ground while the hand goes up. ahead: where it points."""
        hand = lies or self._place_of(self.hand)
        held_at, held_way = self.weapon.position, self.shaft_way
        length = STAFF_HAND_HEIGHT * self.look.height / HERO_HEIGHT
        way = shaft_way(hand.y, length, ahead)
        place = hand - way * (length - SHAFT_END)
        way = (way + (held_way - way) * standing).normalized()
        self.weapon.position = place + (held_at - place) * standing
        self.weapon.rotation = rotation_along(way)
        if standing < 1:
            self.shaft_way = STANDING_SHAFT.normalized()  # it is ready there

    def _hold_swords(self) -> None:
        if self.lift_time < GIFT_TAKEN:
            self.weapon.rise(self._gift_place())
            return
        if self.blow_amount > 0 and SWORD_LEFT <= self.blow_time < SWORD_TAKEN:
            self.weapon.leave_left()
        elif self.gather_amount > 0 and SWORD_LEFT <= self.gather_time < SWORD_BACK[self.unit.gathered]:
            self.weapon.leave_left()
        else:
            self.weapon.hold((self.hand, self.other_hand))

    def _gift_place(self) -> Vec3:
        """The new weapon comes out of the ground."""
        comes = clamp((self.lift_time - GIFT_RISES) / (GIFT_WAITS - GIFT_RISES), 0, 1)
        return GIFT_PLACE - Vec3(0, GIFT_DEPTH * (1 - comes) ** 2, 0)

    def _hold_shell(self) -> None:
        if self.has_shell and not self.shell:
            self.shell = make_shell(self.figure)
        if self.shell:
            set_enabled(self.shell, self.has_shell)
            moment = min(self.shell_time - SHELL_TAKEN, SHELL_BACK - self.shell_time)
            part = clamp(moment / SHELL_MOVES_IN, 0, 1)
            stone = self.figure.getRelativePoint(scene, ON_THE_STONE)
            self.shell.position = stone + (self._place_of(self.other_hand) - stone) * part
            self.shell.setQuat(self.other_hand.getQuat(self.figure))

    def _hold_find(self) -> None:
        kind = self.unit.gathered
        if self.has_find and kind not in self.finds:
            self.finds[kind] = {"feather": make_feather, "wax": make_wax, "fleece": make_roll}[kind](self.figure)
        for name, find in self.finds.items():
            set_enabled(find, self.has_find and name == kind)
        if not self.has_find:
            return
        # The feather moves from its place into the hand, which is not always quite there. Wax breaks off in the hand.
        find = self.finds[kind]
        part = 1.0 if kind == "wax" else clamp((self.find_time - FEATHER_TAKEN) / FIND_MOVES_IN, 0, 1)
        find.position = GATHERED_AT + (self._place_of(self.other_hand) - GATHERED_AT) * part
        if kind == "fleece":
            return  # it stays level, as it lay
        way = Vec3(*self.figure.getRelativeVector(self.other_hand, (0, 1, 0))).normalized()
        find.rotation = rotation_along((STANDING_FEATHER + (way - STANDING_FEATHER) * part).normalized())

    def _wear_fleece(self) -> None:
        if self.has_fleece and not self.fleece:
            self.hips = follow_joint(self.body, "Hips")
            self.fleece = make_roll(self.figure)
        if self.fleece:
            set_enabled(self.fleece, self.has_fleece)
            self.fleece.position = self._place_of(self.hips) + ROLL_ON_BACK[self.unit.profile.gender]
            self.fleece.rotation_z = ROLL_TILT

    def _drop_weapon(self) -> None:
        """It falls out of the hand and stays on the ground beside the body."""
        if not self.dropped:
            self.weapon.world_parent = self  # from now on it does not move together with the body
            way = Vec3(*self.getRelativeVector(self.weapon, (0, 1, 0))).normalized()
            self.dropped = (Vec3(*self.weapon.getPos(self)), way, 99.0 if self.fallen == 1 else 0.0)
        start, way, seconds = self.dropped
        self.dropped = (start, way, seconds + time.dt)
        side = 1 if start.x > 0 else -1
        thick = 0.045 if self.look.has_club else 0.022
        height = max(thick, start.y - DROP_GRAVITY / 2 * seconds ** 2)
        part = clamp((start.y - height) / max(start.y - thick, 0.01), 0, 1)
        lies = Vec3(side * 0.75, 0.09 if self.look.has_club else 0.0, 0.65).normalized()
        aside = 0.12
        if self.look.has_blades:  # it slides from the shoulder and lies beside the body, not under it
            lies, side, aside = Vec3(0.1, 0, 1).normalized(), 1, AXE_FALLS_AT - start.x
        way = turn_toward(way, lies, 180 * part)
        self._point_weapon(way)
        self._turn_blades(way, BLADES_DOWN + (Vec3(0, 1, 0) - BLADES_DOWN) * part)  # they lie flat
        self.weapon.position = Vec3(start.x + side * aside * part, height, start.z)

    def _turn_shaft(self) -> None:
        """A long shaft is held upright by one hand, but for work and fights it goes through both."""
        right, left = self._place_of(self.hand), self._place_of(self.other_hand)
        through_hands = (right - left).normalized()
        two_handed = self._two_handed
        is_strong = self.skill is not None and two_handed > 0  # then the shaft can point anywhere, even back
        if through_hands.z < 0 or is_strong:  # only while she rakes, the right hand is nearer to the prongs
            through_hands = -through_hands
        works = 1 - (1 - self.rake_amount) * (1 - two_handed) * (1 - self.lift_amount)
        way = STANDING_SHAFT + (CARRIED_SHAFT - STANDING_SHAFT) * max(self.move_amount, two_handed)
        # At first the hands are still on their way. A shaft that turns too early would go through the body.
        rakes = clamp(self.rake_amount * 3 - 2, 0, 1)
        way += (through_hands - way) * max(two_handed ** 3, rakes)
        slides = self.look.rake_slide * rakes + self._lunge()  # how far the shaft moves forward through the right hand
        way = self.shaft_way = turn_toward(self.shaft_way, way.normalized(), (SKILL_TURNS if is_strong else SHAFT_TURNS) * time.dt)
        tilt = degrees(atan2(hypot(way.x, way.z), way.y))
        if self.rake_amount > 0:
            # The prongs slide on the ground and never go into it.
            tilt = min(tilt, degrees(acos(clamp(-right.y / (FORK_LENGTH + slides), -1, 1))))
        self.weapon.rotation = (tilt, degrees(atan2(way.x, way.z)), 0)
        self.weapon.position = right + through_hands * slides
        # While the hero stands, the shaft stands on the ground, however high the hand is.
        stands = (1 - self.move_amount) * (1 - works)
        self.weapon.position -= way * (right.y - SHAFT_END) * stands
        if self.heave_amount > 0:
            self._lean_shaft(way, self.heave_time, self.heave_amount)
        if self.lift_amount > 0 or self.lift_time < LIFT_TIME:
            self._take_gift(way)

    def _take_gift(self, way: Vec3) -> None:
        """While the stone goes up. First the old pitchfork leans on it and falls, then the gift comes."""
        if self.held != self.unit.weapon:
            self._lean_shaft(way, min(self.lift_time, FORK_FALLS), self.lift_amount)
            falls = clamp((self.lift_time - FORK_FALLS) / (FORK_LIES - FORK_FALLS), 0, 1) ** 2
            if falls > 0:
                end, leaning = LEANING_FORK
                way = turn_toward(leaning, Vec3(0.93, 0.0, -0.37).normalized(), 90 * falls)
                self._point_weapon(way)
                self.weapon.position = end + Vec3(0, 0.03, 0) + way * SHAFT_END
        elif self.lift_time < GIFT_TAKEN + 0.1:
            place = self._gift_place()
            held = clamp((self.lift_time - GIFT_TAKEN) / 0.1, 0, 1)
            self._point_weapon(STANDING_SHAFT.normalized())
            self.weapon.position = place + (self._place_of(self.hand) - place) * held

    def _lean_shaft(self, way: Vec3, seconds: float, amount: float) -> None:
        """Both hands are needed for the stone, so the pitchfork leans on it."""
        there = clamp((seconds - FORK_LEANS[0]) / (FORK_LEANS[1] - FORK_LEANS[0]), 0, 1)
        back = clamp((seconds - FORK_BACK[0]) / (FORK_BACK[1] - FORK_BACK[0]), 0, 1)
        part = there * (1 - back) * min(amount * 3, 1)
        end, leaning = LEANING_FORK
        self._point_weapon((way + (leaning - way) * part).normalized())
        self.weapon.position += (end + leaning * SHAFT_END - self.weapon.position) * part

    def _point_weapon(self, way: Vec3) -> None:
        self.weapon.rotation = rotation_along(way)
        self._turn_blades(way, BLADES_UPRIGHT)

    def _turn_blades(self, way: Vec3, across: Vec3) -> None:
        """Turn an axe around its shaft. way: where the shaft points. across: where the flat side looks."""
        if not self.look.has_blades:
            return
        edge = self.weapon.getRelativeVector(self.weapon.parent, way.cross(across))
        self.weapon.children[0].rotation_y = degrees(atan2(edge.x, edge.z))

    def _place_of(self, joint) -> Vec3:
        return Vec3(*self.figure.getRelativePoint(joint, (0, 0, 0)))

    def _make_eye(self) -> Entity:
        """One big eye in the middle of the face that moves together with the head."""
        eye = lit_shape(self.figure, ball(), "#f2ead2", (0, 1.645, 0.066), 0.085, shine=0.4)
        self.iris = lit_shape(eye, ball(), "#7a3b12", (0, 0, 0.40), 0.55, shine=0.2)
        pupil = lit_shape(eye, ball(), "#0a0705", (0, 0, 0.47), 0.32, shine=0.3)
        self.iris.scale_z, pupil.scale_z = 0.25, 0.14  # flat, so that they do not stick out of the eye
        # The upper lid can move, the lower one cannot.
        self.lids = [lit_shape(eye, eyelid(), "#ffffff", scale=1.13, shine=0.1) for _ in range(2)]
        self.lids[0].rotation_x = EYE_OPEN
        self.lids[1].rotation_x = 180 + 38
        for lid in self.lids:
            lid.double_sided = True
        self.body.update(0, force=True)
        self.head = follow_joint(self.body, "Head")
        eye.wrtReparentTo(self.head)
        return eye

    def _wanted_rotation(self) -> float:
        dx, dy = self.unit.looks_toward
        return degrees(atan2(dx, -dy))


def _closer(amount: float, wanted: float, change: float) -> float:
    """Move an amount toward the wanted one (True counts as 1), but not farther than the change."""
    return amount + clamp(wanted - amount, -change, change)
