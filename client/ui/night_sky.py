"""The stars that Asterius sees through the hole in the roof. For some seconds they fill the whole screen."""
from panda3d.core import TransparencyAttrib
from ursina import Entity, camera, window

from client.world.cleanup import set_enabled
from client.world.noise_map import make_noise_map
from client.world.shaders import night_sky_shader


class NightSky(Entity):
    def __init__(self) -> None:
        super().__init__(parent=camera.ui, model="quad", z=5, enabled=False, shader=night_sky_shader)
        self.set_shader_input("noise_map", make_noise_map())
        self.setTransparency(TransparencyAttrib.MAlpha)

    def show(self, amount: float) -> None:
        """0 = nothing is seen, 1 = only the sky."""
        set_enabled(self, amount > 0)
        if amount > 0:
            self.scale = (window.aspect_ratio * 1.02, 1.02)
            self.set_shader_input("amount", amount)
            self.set_shader_input("wide", float(window.aspect_ratio))
