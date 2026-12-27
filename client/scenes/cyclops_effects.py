"""Everything that shakes, splashes and flies around a cyclops."""
from ursina import Vec3, camera, color

from client.world.character import CHEST_LANDS, KNEES_LAND, Character
from client.world.cleanup import destroy_all, set_enabled
from client.world.effects import (
    DUST, SPARKS, SPLASH, STEP_DUST, STONES, CameraShake, DangerCircle, Flying, Wave,
)
from client.world.sounds import sounds
from client.world.storm import Storm
from client.world.terrain import WATER_LEVEL
from shared.units import SLAM_DELAY, SLAM_REACH, distance

CLUB_LANDS = 1.1  # tiles in front of him
CHEST_FALLS = 0.6  # part of the way from his knees to his head
FOOT_LANDS_AT = 0.55  # tiles in front of him
FEELS_FROM, FEELS_UNTIL = 7.0, 26.0  # tiles: the shaking gets weaker with the distance


class CyclopsEffects:
    """For one cyclops."""

    def __init__(self, character: Character, storm: Storm, shake: CameraShake) -> None:
        self.character = character
        self.storm = storm
        self.shake = shake
        self.circle = DangerCircle(SLAM_REACH)
        self.seen_steps = character.steps_made
        self.seen_hp = character.unit.hp
        self.seen_roars = character.unit.roars_made
        self.is_slamming = False
        self.seen_fall = character.fallen  # how much of it was already shown

    def refresh(self, viewer: tuple[float, float]) -> None:
        """viewer is the place on the map that the camera looks at."""
        away = distance(viewer, self.character.unit.position)
        self.nearness = min(max((FEELS_UNTIL - away) / (FEELS_UNTIL - FEELS_FROM), 0), 1)
        self._step()
        self._slam()
        self._roar()
        self._suffer()

    def remove(self) -> None:
        destroy_all(self.circle)

    def _step(self) -> None:
        """His steps do not shake the camera: for someone who runs it would look like a jerking picture."""
        if self.character.steps_made == self.seen_steps:
            return
        self.seen_steps = self.character.steps_made
        place = self.character.position + self.character.forward * FOOT_LANDS_AT
        if place.y < WATER_LEVEL:
            place.y = WATER_LEVEL
            Flying(SPLASH, place)
            Wave(place + Vec3(0, 0.03, 0), 2.4, 1.3, color.rgb(1, 1, 1), 0.6)
            sounds.play("wade", place)
        else:
            Flying(STEP_DUST, place + Vec3(0, 0.1, 0))
            sounds.play("boom", place, loudness=0.45, pitch=1.2)

    def _slam(self) -> None:
        character = self.character
        if character.is_slamming:
            self.is_slamming = True
            self.circle.show(character.position, character.slam_time / SLAM_DELAY)
            return
        set_enabled(self.circle, False)
        if self.is_slamming:
            self.is_slamming = False
            if character.unit.is_alive:
                self._hit_ground(0.32, character.forward * CLUB_LANDS)

    def _hit_ground(self, strength: float, away: Vec3) -> None:
        """away: from the middle of him to the place where the dust rises."""
        place = Vec3(*self.character.position)
        hit = place + away
        Flying(DUST, hit + Vec3(0, 0.15, 0))
        Flying(STONES, hit + Vec3(0, 0.05, 0))
        Wave(place + Vec3(0, 0.05, 0), SLAM_REACH * 1.5, 0.5, color.rgb(1, 0.93, 0.78), 0.8)
        self.shake.add(strength * self.nearness)
        sounds.play("boom", hit)

    def _roar(self) -> None:
        roars = self.character.unit.roars_made
        if roars != self.seen_roars:
            self.seen_roars = roars
            self.storm.flash()
            mouth = self.character.position + Vec3(0, self.character.height * 0.9, 0)
            for i in range(5):
                Wave(mouth, 4.5, 0.7, color.rgb(1, 1, 1), 0.30, in_air=True, delay=0.55 + i * 0.17)
        if 0.5 < self.character.roar_time < 1.45:
            self.shake.add(0.09 * self.nearness)

    def _suffer(self) -> None:
        character, hp = self.character, self.character.unit.hp
        if 0 < hp < self.seen_hp or (hp == 0 and self.seen_hp > 0):
            Flying(SPARKS, character.position + Vec3(0, character.height * 0.55, 0) - _to_front())
        self.seen_hp = hp
        for moment, strength, part in ((KNEES_LAND, 0.2, 0.0), (CHEST_LANDS, 0.4, CHEST_FALLS)):
            if self.seen_fall < moment <= character.fallen:
                to_head = character.head_place - character.position
                self._hit_ground(strength, Vec3(to_head.x, 0, to_head.z) * part)
        self.seen_fall = character.fallen


def _to_front() -> Vec3:
    """A step toward the camera, so the sparks are not inside the body."""
    return camera.forward * 0.8
