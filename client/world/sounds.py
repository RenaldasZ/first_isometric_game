"""Plays the sounds from assets/sounds, which are made by tools/make_sounds.py.

Usage: sounds.play("boom", place). The farther it is from what the camera looks at, the quieter it is.
"""
import builtins
import random
import time
from dataclasses import dataclass, field
from math import hypot

from panda3d.core import AudioSound, Filename
from ursina import Vec3

from client.config import SOUNDS

VOLUME = 0.8  # of everything
COPIES = 2  # of every file, so a sound can begin again before it has ended
UNEVEN = 0.07  # how much higher or lower the same sound is each time; a machine would repeat it exactly
TOO_QUIET = 0.01
FADE_TIME = 0.5  # seconds in which a loop becomes louder or quieter
HUSH_TIME = 3.2  # seconds in which everything else is quieter, so a reward is heard well
HUSH = 0.7  # how much quieter: 1 = silent


@dataclass(frozen=True)
class SoundInfo:
    loudness: float
    reach: float  # tiles; from farther away it is not heard
    versions: int = 1  # name_1.ogg, name_2.ogg... instead of name.ogg
    is_reward: bool = False  # always exactly the same, and the others become quieter for a moment


INFOS = {
    "step": SoundInfo(0.20, 14, versions=6),
    "pull": SoundInfo(0.55, 14, versions=4),
    "hay": SoundInfo(0.50, 14, versions=5),
    "eat": SoundInfo(0.55, 10),
    "whoosh": SoundInfo(0.50, 16),
    "hit": SoundInfo(0.95, 18),
    "fall": SoundInfo(0.50, 18),
    "crack": SoundInfo(0.65, 22),
    "wade": SoundInfo(0.95, 90, versions=4),
    "dread": SoundInfo(0.85, 1000),
    "boom": SoundInfo(0.90, 40),
    "roar": SoundInfo(0.95, 60),
    "shell": SoundInfo(0.60, 60),
    "level_up": SoundInfo(0.95, 20, is_reward=True),
    "stone": SoundInfo(0.55, 18),
    "chisel": SoundInfo(0.42, 24, versions=4),
    "grunt": SoundInfo(0.30, 11, versions=3),
    "snort": SoundInfo(0.60, 16, versions=3),
    "howl": SoundInfo(0.50, 60, versions=4),
    "growl": SoundInfo(0.60, 16, versions=5),
    "yelp": SoundInfo(0.40, 18),
    "bleat_low": SoundInfo(0.22, 26, versions=3),
    "bleat_middle": SoundInfo(0.29, 26, versions=4),
    "bleat_high": SoundInfo(0.20, 26, versions=2),
    "bee": SoundInfo(0.45, 12, versions=5),
    "gift": SoundInfo(0.90, 30, is_reward=True),
    "thunder": SoundInfo(0.38, 1000),
    "gulls": SoundInfo(0.16, 1000, versions=3),
    "owl": SoundInfo(0.22, 1000),
    "surge": SoundInfo(0.70, 40),
    "flood": SoundInfo(0.95, 1000),
    "sea_voice": SoundInfo(0.75, 1000),
}
LOOPS = {  # and their loudness
    "waves": 0.30, "fire": 0.45, "storm": 0.18, "night": 0.14, "forest_birds": 0.22, "stream": 0.30, "bees": 0.55,
    "deep": 0.34,
}


@dataclass
class Loop:
    sound: AudioSound
    loudness: float
    wanted: float = 0.0  # from 0 to 1
    now: float = 0.0


@dataclass
class SoundBox:
    """All sounds of the game. Until load() is called it stays silent."""

    is_on: bool = True
    _files: dict[str, list[list[AudioSound]]] = field(default_factory=dict)  # name: versions: copies
    _loops: dict[str, Loop] = field(default_factory=dict)
    _waiting: list[tuple[float, tuple]] = field(default_factory=list)  # when, and what to play
    _fading: dict[AudioSound, float] = field(default_factory=dict)  # and how much quieter each becomes in a second
    _ear: Vec3 = field(default_factory=Vec3)  # the place that the camera looks at
    _heard_at: float = 0.0
    _hush: float = 0.0
    _hushed_until: float = 0.0

    def load(self) -> None:
        manager = builtins.base.sfxManagerList[0]

        def read(file: str) -> AudioSound:
            return manager.getSound(Filename.fromOsSpecific(str(SOUNDS / f"{file}.ogg")))

        for name, info in INFOS.items():
            files = [name] if info.versions == 1 else [f"{name}_{i + 1}" for i in range(info.versions)]
            self._files[name] = [[read(file) for _ in range(COPIES)] for file in files]
        for name, loudness in LOOPS.items():
            self._loops[name] = Loop(read(name), loudness)
            self._loops[name].sound.setLoop(True)

    def play(
        self, name: str, place: Vec3 | None = None, loudness: float = 1.0, pitch: float = 1.0, after: float = 0.0
    ) -> None:
        """place: where on the map; None = everywhere. pitch: 0.5 = twice as low and slow. after: seconds from now."""
        if after > 0:
            self._waiting.append((time.monotonic() + after, (name, place, loudness, pitch)))
            return
        if not self.is_on or name not in self._files:
            return
        info = INFOS[name]
        nearness = self._nearness(place, info.reach)
        volume = VOLUME * info.loudness * loudness * nearness
        if info.is_reward:
            self._hush_others(nearness)
        else:
            volume *= 1 - self._hush
        if volume < TOO_QUIET:
            return
        copies = random.choice(self._files[name])
        sound = next((copy for copy in copies if copy.status() != AudioSound.PLAYING), copies[0])
        self._fading.pop(sound, None)
        sound.setVolume(volume)
        uneven = 0.0 if info.is_reward else UNEVEN
        sound.setPlayRate(pitch * random.uniform(1 - uneven, 1 + uneven))
        sound.play()

    def fade_out(self, name: str, seconds: float = 0.8) -> None:
        """Whoever made this sound has been disturbed."""
        for copies in self._files.get(name, ()):
            for sound in copies:
                if sound.status() == AudioSound.PLAYING and sound not in self._fading:
                    self._fading[sound] = sound.getVolume() / seconds

    def keep_playing(self, name: str, loudness: float) -> None:
        """For the loops: how loud this one should be from now on, from 0 to 1."""
        if name in self._loops:
            self._loops[name].wanted = loudness

    def refresh(self, ear: Vec3) -> None:
        """Every frame. ear: the place on the map that the camera looks at."""
        now = time.monotonic()
        passed = min(now - self._heard_at, 0.1)
        change = passed / FADE_TIME
        self._heard_at, self._ear = now, ear
        if now > self._hushed_until:
            self._hush = 0.0
        ready = [what for when, what in self._waiting if when <= now]
        self._waiting = [(when, what) for when, what in self._waiting if when > now]
        for what in ready:
            self.play(*what)
        for sound, speed in list(self._fading.items()):
            sound.setVolume(max(sound.getVolume() - speed * passed, 0))
            if sound.getVolume() == 0 or sound.status() != AudioSound.PLAYING:
                sound.stop()
                del self._fading[sound]
        for loop in self._loops.values():
            wanted = loop.wanted * (1 - self._hush) if self.is_on else 0.0
            loop.now += min(max(wanted - loop.now, -change), change)
            is_playing = loop.sound.status() == AudioSound.PLAYING
            if loop.now < TOO_QUIET:
                if is_playing:
                    loop.sound.stop()
                continue
            loop.sound.setVolume(VOLUME * loop.loudness * loop.now)
            if not is_playing:
                loop.sound.play()

    def switch(self) -> None:
        """Turn all sounds off, or on again."""
        self.is_on = not self.is_on
        if not self.is_on:
            self._stop_short_ones()

    def stop(self) -> None:
        """Silence at once, for example when the player leaves the game."""
        self._waiting.clear()
        self._stop_short_ones()
        for loop in self._loops.values():
            loop.wanted = loop.now = 0.0
            loop.sound.stop()
        self._hush = 0.0

    def _hush_others(self, nearness: float) -> None:
        """The farther the reward is, the less it matters to the listener."""
        self._hush = HUSH * nearness
        self._hushed_until = time.monotonic() + HUSH_TIME
        for sound in self._short_ones():
            if sound.status() == AudioSound.PLAYING:
                sound.setVolume(sound.getVolume() * (1 - self._hush))

    def _short_ones(self) -> list[AudioSound]:
        return [sound for versions in self._files.values() for copies in versions for sound in copies]

    def _stop_short_ones(self) -> None:
        self._fading.clear()
        for sound in self._short_ones():
            sound.stop()

    def _nearness(self, place: Vec3 | None, reach: float) -> float:
        if place is None:
            return 1.0
        away = hypot(place.x - self._ear.x, place.z - self._ear.z)
        return max(1 - away / reach, 0) ** 1.5


sounds = SoundBox()
