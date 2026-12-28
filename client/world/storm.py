"""Bad weather that comes together with a cyclops: dark light, rain and lightning."""
import random

from panda3d.core import TransparencyAttrib
from ursina import Entity, camera, clamp, scene, time, window

from client.world.cleanup import set_enabled
from client.world.shaders import rain_shader
from client.world.sounds import sounds

GATHER_TIME = 3.5  # seconds
LIGHTNING_PAUSE = (4.0, 10.0)
THUNDER_DELAY = (0.2, 1.4)  # light is faster than sound


class Storm:
    def __init__(self) -> None:
        self.strength = 0.0  # 0 = a sunny day, 1 = the worst of it
        self.lightning = 0.0
        self.next_lightning_in = 2.0
        self.rain = Entity(parent=camera.ui, model="quad", shader=rain_shader, z=40, enabled=False)
        self.rain.setTransparency(TransparencyAttrib.MAlpha)
        self._light_up()

    def refresh(self, is_wanted: bool) -> None:
        change = time.dt / GATHER_TIME
        before = self.strength, self.lightning
        self.strength = clamp(self.strength + (change if is_wanted else -change), 0, 1)
        self.lightning = max(0.0, self.lightning - time.dt * 3)
        if self.strength > 0.6:
            self.next_lightning_in -= time.dt
            if self.next_lightning_in <= 0:
                self.next_lightning_in = random.uniform(*LIGHTNING_PAUSE)
                self.flash()
        set_enabled(self.rain, self.strength > 0)
        if self.strength:
            self.rain.scale = (window.aspect_ratio * 1.02, 1.02)
            self.rain.setShaderInput("aspect_ratio", window.aspect_ratio)
        if before != (self.strength, self.lightning):
            self._light_up()

    def start(self) -> None:
        """At once, when a scene opens in the middle of it."""
        self.strength, self.next_lightning_in = 1.0, random.uniform(*LIGHTNING_PAUSE)
        self._light_up()

    def stop(self) -> None:
        """At once, for example when the player leaves the game."""
        self.strength = self.lightning = 0.0
        self.rain.enabled = False
        self._light_up()

    def flash(self) -> None:
        self.lightning = 1.0
        sounds.play("thunder", loudness=random.uniform(0.5, 1.0), after=random.uniform(*THUNDER_DELAY))

    def _light_up(self) -> None:
        """All shaders of the world read these two numbers."""
        for node in (scene, self.rain):
            node.setShaderInput("storm", self.strength)
            node.setShaderInput("lightning", self.lightning)
