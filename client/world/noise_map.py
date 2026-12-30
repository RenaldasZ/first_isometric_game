import random
from array import array
from functools import cache

from panda3d.core import SamplerState, Texture

SIZE = 512  # pixels
CELLS = 32  # how many random spots fit across the picture; shaders.py uses the same number


def _layer(cells: int, rng: random.Random) -> list[list[float]]:
    """Smooth random hills that continue seamlessly when the picture is repeated."""
    spots = [[rng.random() for _ in range(cells)] for _ in range(cells)]
    steps = []
    for pixel in range(SIZE):
        position = pixel * cells / SIZE
        cell = int(position)
        part = position - cell
        steps.append((cell, (cell + 1) % cells, part * part * (3 - 2 * part)))

    wide = [[row[a] + (row[b] - row[a]) * t for a, b, t in steps] for row in spots]
    return [
        [upper + (lower - upper) * t for upper, lower in zip(wide[a], wide[b])]
        for a, b, t in steps
    ]


@cache
def make_noise_map() -> Texture:
    """A picture of random patterns: red = cloudy detail, green = smooth hills.

    Reading a ready picture is many times faster for the graphics card than
    calculating the pattern again for every pixel of every frame.
    """
    rng = random.Random(3)
    layers = [_layer(CELLS * 2 ** i, rng) for i in range(4)]
    pixels = array("H")
    for a, b, c, d in zip(*layers):
        for hills, second, third, fourth in zip(a, b, c, d):
            clouds = hills * 0.5 + second * 0.27 + third * 0.15 + fourth * 0.08
            # Panda3D stores the green channel before the red one.
            pixels.append(int(hills * 65535))
            pixels.append(int(clouds * 65535))

    texture = Texture("noise")
    texture.setup2dTexture(SIZE, SIZE, Texture.T_unsigned_short, Texture.F_rg16)
    texture.setRamImage(pixels.tobytes())
    texture.setMinfilter(SamplerState.FT_linear_mipmap_linear)
    texture.setMagfilter(SamplerState.FT_linear)
    texture.setAnisotropicDegree(8)  # stay sharp although the camera looks at an angle
    texture.setWrapU(SamplerState.WM_repeat)
    texture.setWrapV(SamplerState.WM_repeat)
    return texture
