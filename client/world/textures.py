"""Pictures of real-looking surfaces, made by tools/make_textures.py."""
from panda3d.core import Filename, SamplerState, TexturePool
from ursina import scene

from client.config import TEXTURES
from client.world.noise_map import make_noise_map

NAMES = ("grass", "sand", "stone", "wood")


def load_textures() -> None:
    """Load every texture and make it available to all shaders under its own name."""
    scene.setShaderInput("noise_map", make_noise_map())
    for name in NAMES:
        for full_name in (name, f"{name}_bumps"):
            path = Filename.fromOsSpecific(str(TEXTURES / f"{full_name}.jpg"))
            texture = TexturePool.loadTexture(path)
            texture.setMinfilter(SamplerState.FT_linear_mipmap_linear)
            texture.setMagfilter(SamplerState.FT_linear)
            texture.setAnisotropicDegree(8)  # stay sharp although the camera looks at an angle
            texture.setWrapU(SamplerState.WM_repeat)
            texture.setWrapV(SamplerState.WM_repeat)
            scene.setShaderInput(full_name, texture)
