"""What the strong blows of players shake and throw around. What they hurt, only the server knows."""
from ursina import Vec3, color

from client.world.character import Character
from client.world.effects import DUST_OF_BLOW, STONES, CameraShake, Flying, Wave
from client.world.post import Post
from client.world.sounds import sounds
from client.world.water_ring import WaterRing
from shared.forest import POST_TILE
from shared.skills import WAVE, Skill
from shared.units import distance

SHAKES, FELT_FROM = 0.16, 14  # tiles: how much, and from how far away


def show_landed(character: Character, viewer: tuple[float, float], shake: CameraShake, post: Post | None) -> None:
    """Call every frame for every player. post: only in the forest."""
    unit = character.unit
    if character.takes_wave():
        WaterRing(character.position, character.attack_time)
        sounds.play("surge", character.position)
    for skill in character.take_landed_hits():
        if skill is WAVE:
            shake.add(SHAKES * 0.5 * max(1 - distance(viewer, unit.position) / FELT_FROM, 0))
            continue
        if skill.ahead:
            _split_ground(character, skill)
            shake.add(SHAKES * max(1 - distance(viewer, unit.position) / FELT_FROM, 0))
        if post and skill.can_hit(unit.tile, unit.looks_toward, POST_TILE):
            post.take_blow((POST_TILE[0] - unit.tile[0], POST_TILE[1] - unit.tile[1]), min(skill.strength / 2, 1))


def _split_ground(character: Character, skill: Skill) -> None:
    place = character.position + character.forward * skill.ahead + Vec3(0, 0.05, 0)
    Flying(DUST_OF_BLOW, place + Vec3(0, 0.08, 0))
    Flying(STONES, place)
    Wave(place, skill.reach, 0.45, color.rgb(1, 0.93, 0.78), 0.7)
    sounds.play("boom", place, loudness=0.6, pitch=1.15)
