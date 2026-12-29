"""The fight with Polyphemus as the player sees it: he takes the club from the pillar, the ground shows in red where
he will strike, and, beaten, he lets the club go and sits down. The rules are in server/polyphemus.py.
"""
from math import atan2, degrees, sin

from ursina import Entity, Vec3, clamp, color, time

from client.core.state import GameState
from client.core.unit import Unit
from client.world.bodies import show_moment
from client.world.cave import CLUB_LENGTH, Cave
from client.world.character import Character
from client.world.cleanup import destroy_all, set_enabled
from client.world.directions import rotation_along, turn_toward
from client.world.effects import DUST, STEP_DUST, STONES, CameraShake, DangerCircle, Flying, Wave
from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.homecoming import CLUB_TAKEN, COMES_BACK, SITS_FOR, TAKES_CLUB, has_come
from shared.polyphemus import GIANT_BLOWS, POUND
from shared.units import distance

BLENDS_IN = 0.35  # seconds
TURNS_TO_CLUB = 1.05  # seconds from the beginning of "club"; before that he walks
SITS_DOWN_IN = 2.5
GETS_UP_AT = SITS_FOR - 3.0
LETS_GO_AT = 0.45  # seconds from the beginning of "beaten"
CLUB_FALLS_IN = 0.55
CLUB_THICK = 0.16  # tiles from the ground to the middle of the club that lies on it
BREATHES = 0.035  # seconds of the "sit_down" movement, there and back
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
        if not giant:
            return {}
        if stage == "fight":
            self._watch(state, giant)
        return {"take_club": self._take(stage, giant, seconds), "sit_down": self._sit(stage, giant, seconds)}

    def remove(self) -> None:
        for thing in (*self.signs, *((self.fallen_club.club,) if self.fallen_club else ())):
            destroy_all(thing)

    def threatens(self, player: Unit) -> bool:
        """Will the blow that has already begun hit this place?"""
        if not self._is_swinging:
            return False
        unit = self.giant.unit
        return self.giant.skill.can_hit(unit.tile, unit.looks_toward, player.tile)

    @property
    def _is_swinging(self) -> bool:
        giant = self.giant
        return bool(self.is_fighting and giant and giant.skill and giant.attack_time < giant.skill.hits_at[0])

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
        if stage != "beaten":
            return 0.0
        gets_up = clamp((seconds - GETS_UP_AT) / SITS_DOWN_IN, 0, 1)
        part = clamp(seconds / SITS_DOWN_IN, 0, 1) * (1 - gets_up)
        length = giant.body.getDuration("sit_down")
        breath = BREATHES * (1 + sin(seconds * 3.2)) / 2 if part == 1 else 0.0
        amount = clamp(min(seconds / BLENDS_IN, (GETS_UP_AT + SITS_DOWN_IN - seconds) / BLENDS_IN + 1), 0, 1)
        if amount:
            show_moment(giant.body, "sit_down", part * length - breath)
        return amount

    def _watch(self, state: GameState, giant: Character) -> None:
        """Between the blows he looks at the nearest player."""
        unit = giant.unit
        if unit.is_moving or giant.skill and giant.attack_time < giant.skill.time:
            return
        players = [other for other in state.units.values() if other.kind == "player" and other.is_alive]
        if players:
            unit.look_at(min(players, key=lambda player: distance(player.position, unit.position)))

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

    @staticmethod
    def _middle(giant: Character) -> Vec3:
        """Of the area that the blow hurts."""
        blow, unit = GIANT_BLOWS[giant.unit.skill_slot], giant.unit
        way = Vec3(unit.looks_toward[0], 0, -unit.looks_toward[1]).normalized()
        return to_3d(*unit.position) + way * blow.ahead
