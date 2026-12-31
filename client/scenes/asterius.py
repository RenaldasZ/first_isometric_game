"""The fight in the dark hall of the labyrinth and its end, as the player sees them. The rules: shared/minotaur.py.

The torches go out, the thread trembles, pillars break, the roof falls, and above it there are stars.
"""
import random
from math import sin

from ursina import Entity, Vec3, clamp
from ursina import time as ursina_time

from client.core.minotaur_unit import MinotaurUnit
from client.core.state import GameState
from client.core.unit import Unit
from client.scenes.thread_way import ThreadWay
from client.ui.night_sky import NightSky
from client.world.cleanup import destroy_all, set_enabled
from client.world.effects import DUST, STONES, CameraShake, DangerCircle, Flying, Wave
from client.world.labyrinth import HIGH, Labyrinth
from client.world.light import Daylight
from client.world.light_shafts import add_light_shafts
from client.world.minotaur import Minotaur
from client.world.rocks import ROCK_SIZE, Rock
from client.world.shaders import star_shaft_shader
from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.minotaur import HALL, LOOKS_UP, NAME_DISTANCE, NAME_PAUSE, SEES_FOR, STONE_HURTS, TORCHES_OUT_AT, Stage, has_come, is_fighting
from shared.quests import Quest
from shared.units import distance

FIGHT_VIEW, END_VIEW = 15.0, 9.5  # tiles from top to bottom
EMBERS = 0.10  # how brightly the torches still burn when he has put them out
OUT_IN, LIGHT_UP_IN = 0.35, 3.0  # seconds
ROCKS_FALL_FROM, ROCKS_FALL_FOR = 9.0, 0.5  # tiles, seconds
ROOF_OPENS_AT, ROOF_OPENS_FOR = 0.5, 3.0  # seconds from the beginning of "falls"
ROOF_FALLS = ((0.0, 0.9, -1.9), (0.12, -2.1, 0.6), (0.3, 2.3, 1.2), (0.42, -1.0, 2.4), (0.6, 1.8, -1.0), (0.85, -2.4, -1.6))  # when, and how far from him
SKY_FROM, SKY_UNTIL, SKY_COMES_IN = LOOKS_UP - 0.9, LOOKS_UP + SEES_FOR - 1.6, 1.3  # seconds from the beginning of "sky"
STARLIGHT = Vec3(1.7, 2.3, 3.7)
FIRELIGHT, FIRELIGHT_AT = Vec3(8.5, 4.3, 1.7), Vec3(26.0, 3.4, -18.0)  # both torches on the walls of the hall together
HALL_MIDDLE = to_3d(29, 18)
NEAR_HALL_FROM = 14  # x
FAR_STEPS, BETWEEN_STEPS, SILENCE = (5, 9), 0.78, (9.0, 17.0)  # his steps behind the walls: how many, and seconds
CAMERA_SPEED = 2.0


class FallingStone:
    """From the roof. First there is only a sign on the ground."""

    def __init__(self, parent: Entity, place: tuple[float, float], falls_in: float, shake: CameraShake, has_sign: bool = True) -> None:
        self.place, self.falls_in, self.seconds = place, falls_in, 0.0
        self.sign = DangerCircle(STONE_HURTS) if has_sign else None
        self.rock = Rock(parent, random.randrange(4), shake)
        self.rock.position = to_3d(*place, height=ROCKS_FALL_FROM)
        self.rock.enabled = False

    @property
    def is_over(self) -> bool:
        return self.rock.has_landed

    def refresh(self) -> None:
        self.seconds += ursina_time.dt
        if self.sign:
            self.sign.show(to_3d(*self.place), clamp(self.seconds / self.falls_in, 0, 1))
        if self.seconds >= self.falls_in - ROCKS_FALL_FOR and self.rock.start is None:
            self.rock.enabled = True
            self.rock.let_go(self.place, hits_pillar=False, flies_for=ROCKS_FALL_FOR)
        self.rock.fly()

    def remove(self) -> None:
        if self.sign:
            destroy_all(self.sign)
        destroy_all(self.rock)


class Asterius:
    def __init__(self, shake: CameraShake) -> None:
        self.shake = shake
        self.burning = 1.0  # of all torches that people carry; 0 = no fire
        self.wall_burning = 1.0  # of those on the walls of the hall
        self.sky = NightSky()
        self._stage: Stage = "away"
        self._seconds = 0.0  # at the last frame; to notice what has just happened
        self._is_inside = self._is_near_hall = False  # the player is in the hall
        self._age = 0.0
        self._stones: list[FallingStone] = []
        self._seen_stones = 0
        self._shafts: Entity | None = None
        self._seen_acts = 0
        self._deaf_for = 0.0  # seconds until his name stops him again
        self._steps_left, self._next_step = 0, 4.0
        self._watched_at: tuple[float, float] | None = None

    @property
    def is_watched(self) -> bool:
        """The camera shows him too."""
        return self._is_inside and self._stage in ("comes", "falls", "lies", "sky")

    @property
    def is_fighting(self) -> bool:
        return self._is_inside and is_fighting(self._stage)

    @property
    def view(self) -> float:
        return END_VIEW if has_come(self._stage, "falls") else FIGHT_VIEW

    def refresh(
        self, state: GameState, figure: Minotaur | None, labyrinth: Labyrinth, daylight: Daylight, thread: ThreadWay, player: Unit,
    ) -> None:
        """Call it every frame in the labyrinth, before the figures move."""
        stage, seconds = state.minotaur_stage, state.minotaur_stage_lasts
        if stage != self._stage:
            self._stage, self._seconds = stage, -1.0 if seconds < 1 else seconds  # a newcomer does not hear what is over
        self._is_inside = player.tile in HALL
        self._is_near_hall = player.tile[0] > NEAR_HALL_FROM
        self._age += ursina_time.dt
        if figure:
            figure.watch(stage, seconds)
        labyrinth.break_pillars(state.hall_broken_pillars, is_old=seconds > 1 and stage != "rage")
        self._sound_far_steps(state.quest)
        self._burn(seconds)
        for torch in labyrinth.torches:
            torch.burn(self.wall_burning)
        self._drop_stones(state, labyrinth)
        if figure:
            self._notice_acts(figure)
            self._bellow(figure, seconds)
            self._fall(figure, labyrinth, seconds)
        self._open_roof(figure, labyrinth, daylight, seconds)
        thread.tremble(figure.unit.position if figure and stage == "dark" and self._is_inside else None, self._how_near(figure))
        self.sky.show(self._sky_amount(seconds) if self._is_inside else 0.0)
        self._deaf_for = max(self._deaf_for - ursina_time.dt, 0)
        self._seconds = seconds

    def forget(self, daylight: Daylight) -> None:
        """The player has left the labyrinth."""
        for stone in self._stones:
            stone.remove()
        if self._shafts:
            destroy_all(self._shafts)
        destroy_all(self.sky)
        daylight.light_hall(None, Vec3(0, 0, 0))
        self.__init__(self.shake)

    # --- What the player may do ---

    def may_call(self, player: Unit, quest: Quest, minotaur: MinotaurUnit | None) -> bool:
        """Does his name do anything now?"""
        if not minotaur or not self._is_inside or not player.is_alive or not quest.has_met_theseus:
            return False
        if self._stage == "lies":
            return distance(player.tile, minotaur.tile) <= NAME_DISTANCE
        return self._stage == "rage" and self._deaf_for == 0 and self._seconds > 2.3

    def hint(self, player: Unit, quest: Quest, minotaur: MinotaurUnit | None) -> str:
        if self.may_call(player, quest, minotaur):
            return "E: pašaukti jį vardu"
        if not self._is_inside:
            return ""
        if self._stage == "dark":
            return "Siūlas virpa ten, iš kur jis ateina"
        if self._stage == "horns" and minotaur and minotaur.hp == minotaur.stats.max_hp:
            return "Peršok jį, kad trenktųsi į sieną"
        return ""

    # --- What happens ---

    def _has_just_passed(self, moment: float, seconds: float) -> bool:
        return self._seconds < moment <= seconds

    def _how_near(self, figure: Minotaur | None) -> float:
        """How strongly the thread trembles: he runs, or only looks for a place."""
        if not figure:
            return 0.0
        return 1.0 if figure.unit.line else 0.45

    def _burn(self, seconds: float) -> None:
        is_out = self._stage == "dark" and seconds >= TORCHES_OUT_AT
        change = ursina_time.dt / (OUT_IN if is_out else LIGHT_UP_IN)
        self.burning += clamp((EMBERS if is_out else 1.0) - self.burning, -change, change)
        is_out |= has_come(self._stage, "falls")  # the dust has covered them
        change = ursina_time.dt / (OUT_IN if is_out else LIGHT_UP_IN)
        self.wall_burning += clamp((not is_out) - self.wall_burning, -change, change)

    def _bellow(self, figure: Minotaur, seconds: float) -> None:
        mouth = figure.position + Vec3(0, figure.height * 0.9, 0)
        if is_fighting(self._stage) and self._has_just_passed(0.35, seconds):
            sounds.play("roar", mouth, loudness=0.9, pitch=0.82)
            for i in range(4):
                Wave(mouth, 4.0, 0.7, (1, 1, 1, 1), 0.22, in_air=True, delay=0.15 + i * 0.18)
        if is_fighting(self._stage) and 0.5 < seconds < 1.6 and self._is_inside:
            self.shake.add(0.06)
        if self._stage == "dark" and self._has_just_passed(TORCHES_OUT_AT, seconds):
            sounds.play("whoosh", figure.position, loudness=1.2, pitch=0.45)
        if self._stage == "comes" and self._has_just_passed(0.0, seconds):
            sounds.play("dread", loudness=0.5)

    def _notice_acts(self, figure: Minotaur) -> None:
        unit = figure.unit
        if unit.acts_made < self._seen_acts:  # another one: the fight has begun again
            self._seen_acts = 0
        if unit.acts_made != self._seen_acts:
            self._seen_acts = unit.acts_made
            if unit.act_name == "hear":
                self._deaf_for = NAME_PAUSE
                sounds.play("snort", figure.position, loudness=0.8, pitch=0.6, after=0.5)

    def _drop_stones(self, state: GameState, labyrinth: Labyrinth) -> None:
        if state.stones_loosened != self._seen_stones:
            self._seen_stones = state.stones_loosened
            self._stones += [FallingStone(labyrinth, place, state.stones_fall_in, self.shake) for place in state.stone_places]
            self.shake.add(0.35)
        for stone in self._stones:
            stone.refresh()
            if stone.is_over:
                stone.remove()
        self._stones = [stone for stone in self._stones if not stone.is_over]

    def _fall(self, figure: Minotaur, labyrinth: Labyrinth, seconds: float) -> None:
        """The last pillar is broken, and the roof comes down around him."""
        if self._stage != "falls":
            return
        x, y = figure.unit.position
        for moment, aside, nearer in ROOF_FALLS:
            place = x + aside, y + nearer
            if self._has_just_passed(moment, seconds) and (round(place[0]), round(place[1])) in HALL:
                self._stones.append(FallingStone(labyrinth, place, ROCKS_FALL_FOR + 0.05, self.shake, has_sign=False))
        if self._has_just_passed(0.0, seconds):
            self.shake.add(0.6)
            sounds.play("boom", figure.position, pitch=0.7)
            Flying(STONES, figure.position + Vec3(0, 3, 0))
        if self._has_just_passed(1.0, seconds):  # his knees
            self.shake.add(0.2)
            sounds.play("fall", figure.position, loudness=1.6, pitch=0.6)
            Flying(DUST, figure.position + Vec3(0, 0.1, 0))

    def _open_roof(self, figure: Minotaur | None, labyrinth: Labyrinth, daylight: Daylight, seconds: float) -> None:
        amount = 0.0
        if figure and has_come(self._stage, "falls"):
            amount = clamp((seconds - ROOF_OPENS_AT) / ROOF_OPENS_FOR, 0, 1) if self._stage == "falls" else 1.0
        if amount and not self._shafts:
            places = [figure.position + Vec3(x, 0.05, z) for x, z in ((0, 0), (-0.9, 0.5), (0.8, -0.4), (0.5, 0.9), (-0.5, -0.9))]
            self._shafts = add_light_shafts(labyrinth, random.Random(5), places, Vec3(-0.10, 0.99, 0.06), 8.0, (0.35, 0.75), star_shaft_shader)
        if self._shafts and not amount:
            destroy_all(self._shafts)
            self._shafts = None
        if self._shafts:
            self._shafts.set_shader_input("strength", amount)
        if amount:
            daylight.light_hall(figure.position + Vec3(0.2, 4.2, 0.2), STARLIGHT * amount)
            return
        is_near = self._is_near_hall
        flicker = 0.93 + 0.05 * sin(self._age * 9) + 0.04 * sin(self._age * 14.7)
        daylight.light_hall(FIRELIGHT_AT if is_near else None, FIRELIGHT * self.wall_burning * flicker)

    def _sky_amount(self, seconds: float) -> float:
        if self._stage != "sky":
            return 0.0
        if self._has_just_passed(SKY_FROM, seconds) and self._is_inside:
            sounds.play("gift", loudness=0.55, pitch=0.8)
        part = clamp(min(seconds - SKY_FROM, SKY_UNTIL - seconds) / SKY_COMES_IN, 0, 1)
        return part * part * (3 - 2 * part)

    def _sound_far_steps(self, quest: Quest) -> None:
        """Somewhere behind the walls somebody heavy walks, stops and walks again."""
        if self._stage != "away" or self._is_inside or not quest.awaits_asterius:
            return
        self._next_step -= ursina_time.dt
        if self._next_step > 0:
            return
        if self._steps_left <= 0:
            self._steps_left = random.randint(*FAR_STEPS)
        self._steps_left -= 1
        self._next_step = BETWEEN_STEPS if self._steps_left else random.uniform(*SILENCE)
        sounds.play("boom", HALL_MIDDLE, loudness=0.42 + 0.10 * sin(self._steps_left), pitch=0.85)

    def looks_at(self, player: Unit, minotaur: Unit | None) -> tuple[float, float]:
        """Between them; in the end only at him."""
        other = minotaur.position if minotaur else player.position
        share = 0.75 if has_come(self._stage, "falls") else 0.5
        wanted = tuple(a + (b - a) * share for a, b in zip(player.position, other))
        before = self._watched_at or wanted
        part = min(ursina_time.dt * CAMERA_SPEED, 1)
        self._watched_at = tuple(old + (new - old) * part for old, new in zip(before, wanted))
        return self._watched_at
