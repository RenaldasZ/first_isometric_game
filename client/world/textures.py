"""Pictures of real-looking surfaces, made by tools/make_textures.py."""
from panda3d.core import Filename, SamplerState, TexturePool
from ursina import Vec3, scene

from client.config import TEXTURES
from client.world.noise_map import make_noise_map
from client.world.wall_map import make_wall_map, stop_light

NAMES = ("grass", "sand", "stone", "wood")
PLANTS = ("plants.png", "plants_bumps.png")  # made by tools/plant_pictures.py, see sprays.py
JARS = "jars.jpg"  # made by tools/make_jars.py, see jars.py


def load_textures() -> None:
    """Load every texture and make it available to all shaders under its own name."""
    scene.setShaderInput("noise_map", make_noise_map())
    scene.setShaderInput("wall_map", make_wall_map())
    stop_light(False)
    scene.setShaderInput("whirl", Vec3(0, 0, 0))  # see whirlpool.py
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
    for file in (*PLANTS, JARS):
        texture = TexturePool.loadTexture(Filename.fromOsSpecific(str(TEXTURES / file)))
        texture.setMinfilter(SamplerState.FT_linear_mipmap_linear)
        texture.setMagfilter(SamplerState.FT_linear)
        texture.setAnisotropicDegree(4)
        texture.setWrapU(SamplerState.WM_clamp)
        texture.setWrapV(SamplerState.WM_clamp)
        scene.setShaderInput(file.split(".")[0], texture)
