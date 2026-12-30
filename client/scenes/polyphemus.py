"""The fight with Polyphemus as the player sees it: he takes the club from the pillar, the ground shows in red where
he will strike, rocks fly and break pillars, smoke of the fire blinds him, and, beaten, he lets the club go and sits down. The rules are in server/polyphemus.py.
"""
from math import atan2, degrees, sin

from ursina import Entity, Vec3, clamp, color, time

from client.core.state import FlyingRock, GameState
from client.core.unit import Unit
from client.world.bodies import show_moment
from client.world.cave import CLUB_LENGTH, Cave
from client.world.character import Character
from client.world.cleanup import destroy_all, set_enabled
from client.world.directions import rotation_along, turn_toward
from client.world.effects import ASH, DUST, FIRE_SPARKS, STEP_DUST, STONES, CameraShake, DangerCircle, Flying, Wave
from client.world.rocks import ROCK_SIZE, Rock
from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.cave import ROCK_PILES
from shared.homecoming import CLUB_TAKEN, COMES_BACK, TAKES_CLUB, has_come
from shared.polyphemus import AIMS_AFTER, DEAF_AFTER, GIANT_BLOWS, POUND, ROCK, ROCK_TAKEN, RUBS_EYE
from shared.units import distance
from shared.world import Tile

BLENDS_IN = 0.35  # seconds
TURNS_TO_CLUB = 1.05  # seconds from the beginning of "club"; before that he walks
SITS_DOWN_IN = 2.5
TURNS_FOR = 1.0  # seconds: he sits down with his face to the player
LETS_GO_AT = 0.45  # seconds from the beginning of "beaten"
CLUB_FALLS_IN = 0.55
CLUB_THICK = 0.16  # tiles from the ground to the middle of the club that lies on it
BREATHES = 0.035  # seconds of the "sit_down" movement, there and back
PALM = 0.40  # tiles from his palm to the middle of the rock
ROLLS_FROM = 0.15  # seconds from the start of the throw until the rock comes out of the pile
EYE_SHUTS_AT = 0.2  # seconds after he has struck the fire
RUBS_FROM = 0.4
LISTENS_FROM = 1.5  # the hand is on the eye, so nobody sees how he begins to stand in another way
EYE_OPENS_AT = 0.5  # seconds from the beginning of "peace"
FEELS_FROM, FEELS_UNTIL = 4.0, 14.0  # tiles: the shaking gets weaker with the distance


class FallingClub:
    """The thick end is almost on the ground already, so the club only tips over."""

    def __init__(self, club: Entity, cave: Cave) -> None:
        self.club = club
        club.world_parent = cave  # it stays there when he goes away
        self.way = Vec3(*cave.getRelativeVector(club, (0, 1, 0))).normalized()
        self.end = club.position + self.way * CLUB_LENGTH
        self.lies = Vec3(self.way.x, 0, self.way.z).normalized()
        self.seconds = 0.0

    def refresh(self) -> None:
        if self.seconds >= CLUB_FALLS_IN:
            return
        self.seconds += time.dt
        part = clamp(self.seconds / CLUB_FALLS_IN, 0, 1) ** 2
        way = turn_toward(self.way, self.lies, 90 * part) if part < 1 else self.lies
        end = Vec3(self.end.x, self.end.y + (CLUB_THICK - self.end.y) * min(part * 2, 1), self.end.z)
        self.club.position = end - way * CLUB_LENGTH
        self.club.rotation = rotation_along(way)
        if part == 1:
            place = Vec3(*self.club.position)
            sounds.play("boom", place, loudness=0.6, pitch=1.3)
            sounds.play("fall", place, pitch=0.7)
            Flying(STEP_DUST, place)


class PolyphemusFight:
    def __init__(self, shake: CameraShake) -> None:
        self.shake = shake
        self.signs = [DangerCircle(blow.reach, blow.half_angle) for blow in GIANT_BLOWS]
        self.fallen_club: FallingClub | None = None
        self.giant: Character | None = None
        self.is_fighting = False
        self.rock: Rock | None = None  # in his hand or in the air
        self.rock_sign = DangerCircle(ROCK.reach)
        self.aimed: FlyingRock | None = None  # where this rock will fall
        self.throws_seen = 0
        self.knows_pillars = False
        self.smoke_shown = 0.0  # seconds of it, at the last frame
        self.steps: dict[str, Tile] = {}  # where the players were at the last frame

    def refresh(self, state: GameState, cave: Cave, giant: Character | None, seconds: float) -> dict[str, float]:
        """seconds: since the stage began. Returns the movements that he makes now, for Character.acting."""
        stage = state.cave_stage
        self.giant = giant
        self.is_fighting = stage == "fight"
        if self.fallen_club and not has_come(stage, "beaten"):
            destroy_all(self.fallen_club.club)
            self.fallen_club = None
        self._give_club(stage, cave, giant, seconds)
        if self.fallen_club:
            self.fallen_club.refresh()
        self._show_blow(state)
        self._show_smoke(state, cave)
        self._show_rock(state, cave)
        cave.show_pillars(state.broken_pillars, is_new=self.knows_pillars)
        self.knows_pillars = True
        if not giant:
            return {}
        if stage == "fight" and state.smoke_lasts is None or stage == "beaten" and seconds < TURNS_FOR:
            self._watch(state, giant)
        return {"rub_eye": self._rub_eye(state, giant), "take_club": self._take(stage, giant, seconds), "sit_down": self._sit(stage, giant, seconds)}

    def remove(self) -> None:
        for thing in (*self.signs, self.rock_sign, *((self.rock,) if self.rock else ()), *((self.fallen_club.club,) if self.fallen_club else ())):
            destroy_all(thing)

    def threatens(self, player: Unit) -> bool:
        """Will the blow that has already begun hit this place?"""
        if self.rock_sign.enabled and self.aimed and distance(self.aimed.end, player.tile) <= ROCK.reach:
            return True
        if not self._is_swinging:
            return False
        unit = self.giant.unit
        return self.giant.skill.can_hit(unit.tile, unit.looks_toward, player.tile)

    @property
    def _is_swinging(self) -> bool:
        giant = self.giant
        return bool(self.is_fighting and giant and giant.skill in GIANT_BLOWS and giant.attack_time < giant.skill.hits_at[0])

    def _give_club(self, stage: str, cave: Cave, giant: Character | None, seconds: float) -> None:
        """From the pillar to his hand, and from there to the ground."""
        is_taken = stage == "fight" or stage == "club" and seconds >= CLUB_TAKEN or stage == "beaten" and seconds < LETS_GO_AT
        if giant and giant.weapon:
            if giant.holds_weapon and has_come(stage, "beaten") and not is_taken:
                self.fallen_club = FallingClub(giant.weapon, cave)
                giant.weapon = None
            giant.holds_weapon = is_taken and giant.weapon is not None
        set_enabled(cave.club, not (giant and giant.holds_weapon) and not self.fallen_club)

    @staticmethod
    def _take(stage: str, giant: Character, seconds: float) -> float:
        since = seconds - TAKES_CLUB
        if stage != "club":
            return 0.0
        if TURNS_TO_CLUB <= seconds < COMES_BACK:
            giant.unit.looks_toward = (0, -1)
        amount = clamp(min(since, COMES_BACK - seconds) / BLENDS_IN, 0, 1)
        if amount:
            show_moment(giant.body, "take_club", since)
        return amount

    @staticmethod
    def _sit(stage: str, giant: Character, seconds: float) -> float:
        if stage not in ("beaten", "peace", "rises"):
            return 0.0
        part = {"beaten": seconds / SITS_DOWN_IN, "peace": 1.0, "rises": 1 - seconds / SITS_DOWN_IN}[stage]
        part = clamp(part, 0, 1)
        length = giant.body.getDuration("sit_down")
        breath = BREATHES * (1 + sin(seconds * 3.2)) / 2 if part == 1 else 0.0
        amount = {"beaten": seconds / BLENDS_IN, "peace": 1.0, "rises": (SITS_DOWN_IN - seconds) / BLENDS_IN + 1}[stage]
        amount = clamp(amount, 0, 1)
        if amount:
            show_moment(giant.body, "sit_down", part * length - breath)
        return amount

    def _watch(self, state: GameState, giant: Character) -> None:
        """Between the blows he looks at the nearest player."""
        unit = giant.unit
        is_beginning = giant.seen_skills != unit.skills_made
        if unit.is_moving or is_beginning or giant.skill and giant.attack_time < giant.skill.time:
            return
        players = [other for other in state.units.values() if other.kind == "player" and other.is_alive]
        if players:
            unit.look_at(min(players, key=lambda player: distance(player.position, unit.position)))

    def _show_smoke(self, state: GameState, cave: Cave) -> None:
        giant, seconds = self.giant, state.smoke_lasts
        thick = {"fight": 1.0, "beaten": 0.7}.get(state.cave_stage, 0.0) if seconds is not None else 0.0
        cave.smoke.show(thick, at_once=not has_come(state.cave_stage, "fight") or seconds is not None and seconds > 100 and not self.smoke_shown)
        if seconds is not None and seconds < 1 and not self.smoke_shown:
            place = cave.smoke.position
            Flying(FIRE_SPARKS, place + Vec3(0, 0.3, 0))
            Flying(ASH, place + Vec3(0, 0.3, 0))
            sounds.play("crack", place)
            for after, pitch in ((0.08, 0.9), (0.22, 1.2)):  # burning logs
                sounds.play("fall", place, loudness=0.8, pitch=pitch, after=after)
            if giant:
                sounds.play("roar", giant.position, loudness=0.7, pitch=0.85, after=0.35)
        self.smoke_shown = seconds or 0.0
        self._show_noise(state)
        if not giant:
            return
        is_shut = seconds is not None and seconds > EYE_SHUTS_AT and (
            self.is_fighting or state.cave_stage == "beaten" or state.cave_stage == "peace" and state.cave_stage_lasts < EYE_OPENS_AT
        )
        for lids in giant.body.findAllMatches("**/closed_eye"):
            lids.show() if is_shut else lids.hide()
        if self.is_fighting and seconds is not None:
            if seconds > LISTENS_FROM:
                giant.stand_like("idle_listen", "walk_blind")
        else:
            giant.stand_like("idle_giant", "walk_club")

    def _show_noise(self, state: GameState) -> None:
        """A ring at every step that he can hear."""
        tiles = {name: unit.tile for name, unit in state.units.items() if unit.kind == "player" and unit.is_alive}
        if self.is_fighting and self.giant and state.smoke_lasts is not None and state.smoke_lasts > RUBS_EYE:
            is_deaf = self.giant.skill in GIANT_BLOWS and self.giant.attack_time < self.giant.skill.hits_at[0] + DEAF_AFTER
            for player, tile in tiles.items():
                if not is_deaf and self.steps.get(player, tile) != tile:
                    Wave(to_3d(*tile) + Vec3(0, 0.05, 0), 0.95, 0.7, color.rgb(0.85, 0.88, 0.95), 0.45)
        self.steps = tiles

    @staticmethod
    def _rub_eye(state: GameState, giant: Character) -> float:
        since = (state.smoke_lasts or 0.0) - RUBS_FROM
        length = giant.body.getDuration("rub_eye")
        if state.cave_stage != "fight" or not 0 < since < length:
            return 0.0
        show_moment(giant.body, "rub_eye", since)
        return clamp(min(since, length - since) / BLENDS_IN, 0, 1)

    def _show_blow(self, state: GameState) -> None:
        giant = self.giant
        slot = giant.unit.skill_slot if self._is_swinging else None
        for i, sign in enumerate(self.signs):
            if i == slot:
                blow, (x, y) = GIANT_BLOWS[slot], giant.unit.looks_toward
                sign.show(self._middle(giant), giant.attack_time / blow.hits_at[0])
                sign.rotation_y = degrees(atan2(x, -y))
            else:
                set_enabled(sign, False)
        if not giant or not self.is_fighting:
            return
        for blow in giant.take_landed_hits():
            if blow is ROCK:
                continue  # it hurts where it falls
            place = self._middle(giant)
            away = distance(state.player.position, giant.unit.position) if state.player else FEELS_UNTIL
            nearness = clamp((FEELS_UNTIL - away) / (FEELS_UNTIL - FEELS_FROM), 0, 1)
            if blow is GIANT_BLOWS[POUND]:
                Flying(DUST, place + Vec3(0, 0.15, 0))
                Flying(STONES, place + Vec3(0, 0.05, 0))
                Wave(place + Vec3(0, 0.05, 0), blow.reach * 1.5, 0.5, color.rgb(1, 0.93, 0.78), 0.8)
                sounds.play("boom", place)
                self.shake.add(0.3 * nearness)
            else:
                Flying(STEP_DUST, giant.position + giant.forward * 2.4 + Vec3(0, 0.1, 0))
                sounds.play("whoosh", place, pitch=0.42)
                self.shake.add(0.06 * nearness)

    def _show_rock(self, state: GameState, cave: Cave) -> None:
        giant = self.giant
        throws = giant is not None and giant.skill is ROCK
        # His figure begins a blow one frame later than the message comes; until then it still shows the old one.
        if throws and self.is_fighting and giant.seen_skills != self.throws_seen:
            self.throws_seen = giant.seen_skills
            if giant.attack_time < ROCK.hits_at[0]:  # somebody who has just come in may be too late to see it
                self._forget_rock()
                self.rock = Rock(cave, self.throws_seen, self.shake)
        rock = self.rock
        if not rock:
            return
        if rock.start is None:
            if not throws or not self.is_fighting:
                rock.drop()
            else:
                self._hold_rock(rock, state, giant)
        rock.fly()
        if self.aimed and not self.aimed.hits_pillar and self.is_fighting:
            whole = ROCK.hits_at[0] - AIMS_AFTER + self.aimed.flies_for
            passed = ROCK.hits_at[0] - AIMS_AFTER + rock.seconds if rock.start is not None else giant.attack_time - AIMS_AFTER
            self.rock_sign.show(to_3d(*self.aimed.end), clamp(passed / whole, 0, 1))
        else:
            set_enabled(self.rock_sign, False)
        if rock.has_landed:
            self._forget_rock()

    def _hold_rock(self, rock: Rock, state: GameState, giant: Character) -> None:
        """From the pile to his palm, and with it until he lets it go."""
        self.aimed = state.rock
        if self.aimed:
            (x, y), (end_x, end_y) = giant.unit.position, self.aimed.end
            giant.unit.looks_toward = (end_x - x, end_y - y)
        palm = Vec3(*rock.parent.getRelativePoint(giant.other_hand, (0, 0, 0)))
        way = Vec3(*rock.parent.getRelativeVector(giant.other_hand, (1, 0, 0))).normalized()
        held = palm + way * PALM
        part = clamp((giant.attack_time - ROLLS_FROM) / (ROCK_TAKEN - ROLLS_FROM), 0, 1)
        if part < 1:
            x, y = ROCK_PILES.get(giant.unit.tile, giant.unit.position)
            pile = Vec3(x, ROCK_SIZE, -y)
            forward = Vec3(*giant.forward)
            before_him = giant.position + forward * 1.15 + Vec3(-forward.z, 0, forward.x) * 0.35
            rock.position = pile + (before_him - pile) * part
            rock.y = ROCK_SIZE * (1 - part) + ROCK_SIZE * 0.6 * part
            blend = clamp((part - 0.8) / 0.2, 0, 1)
            rock.position += (held - rock.position) * blend
            rock.rotation_x = 220 * part
        else:
            rock.position = held
        if self.aimed and giant.attack_time >= ROCK.hits_at[0]:
            rock.let_go(self.aimed.end, self.aimed.hits_pillar, self.aimed.flies_for)

    def _forget_rock(self) -> None:
        if self.rock:
            destroy_all(self.rock)
        self.rock = self.aimed = None
        set_enabled(self.rock_sign, False)

    @staticmethod
    def _middle(giant: Character) -> Vec3:
        """Of the area that the blow hurts."""
        blow, unit = GIANT_BLOWS[giant.unit.skill_slot], giant.unit
        way = Vec3(unit.looks_toward[0], 0, -unit.looks_toward[1]).normalized()
        return to_3d(*unit.position) + way * blow.ahead
