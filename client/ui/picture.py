"""The picture of the world before it reaches the window: smooth edges, soft shadows in corners, and a glow around fire.

Windows gives a window either no smoothing at all or as much as the graphics card can do: we asked for 4 samples and got 16,
which made every frame of the forest much longer. So the world is first drawn into a picture with exactly 4 samples,
that picture is made nicer, and the window shows it. Texts and buttons are drawn over it as before.
"""
import logging

from direct.filter.FilterManager import FilterManager
from panda3d.core import AntialiasAttrib, FrameBufferProperties, NodePath, SamplerState, Texture, Vec2, Vec4
from ursina import scene

from client.ui.picture_shaders import blur_shader, bright_shader, corners_shader, finish_shader

SAMPLES = 4
CORNERS, GLOW = 1.0, 0.8  # how strong they are, from 0 to 1

logger = logging.getLogger(__name__)


class Picture:
    def __init__(self, app) -> None:
        """Call when the window is open. The picture always is as big as the window."""
        self._app = app
        self._manager = FilterManager(app.win, app.cam)
        self._need_view: list[NodePath] = []
        scene.setAntialias(AntialiasAttrib.MMultisample)
        world, depth = _texture("world"), _texture("depth", is_smooth=False)
        properties = FrameBufferProperties()
        properties.setRgbaBits(8, 8, 8, 8)
        properties.setDepthBits(24)
        properties.setMultisamples(SAMPLES)
        self._window = self._manager.renderSceneInto(colortex=world, depthtex=depth, fbprops=properties)
        if self._window is None:
            logger.warning("This graphics card cannot smooth edges")
            return
        self._window.setColor(1, 1, 1, 1)  # the library makes it pink
        if not self._make_nicer(world, depth):
            logger.warning("This graphics card cannot draw soft shadows and glow")
            return
        app.taskMgr.add(self._refresh, "picture", sort=45)  # after the camera has moved, before the frame is drawn

    def _make_nicer(self, world: Texture, depth: Texture) -> bool:
        corners, bright, across, glow = (_texture(name) for name in ("corners", "bright", "across", "glow"))
        steps = [
            (corners, 2, corners_shader, {"depth": depth}),
            (bright, 4, bright_shader, {"world": world}),
            (across, 8, blur_shader, {"image": bright, "way": Vec2(3.0, 0)}),
            (glow, 8, blur_shader, {"image": across, "way": Vec2(0, 1.5)}),
        ]
        for result, smaller, shader, inputs in steps:
            quad = self._manager.renderQuadInto(result.getName(), div=smaller, colortex=result)
            if quad is None:
                return False
            quad.setShader(shader)
            quad.setShaderInputs(**inputs)
            if result is corners:
                self._need_view.append(quad)
        self._window.setShader(finish_shader)
        self._window.setShaderInputs(world=world, depth=depth, corners=corners, glow=glow)
        self._need_view.append(self._window)
        self.set_strength(CORNERS, GLOW)
        self._refresh()
        return True

    def set_strength(self, corners: float, glow: float) -> None:
        self._window.setShaderInput("strength", Vec2(corners, glow))

    def _refresh(self, task=None) -> int:
        """The shaders have to know how big a tile is in the picture."""
        lens = self._app.cam.node().getLens()
        size = lens.getFilmSize()
        view = Vec4(size[0], size[1], lens.getNear(), lens.getFar())
        for quad in self._need_view:
            quad.setShaderInput("view", view)
        return 1  # again in the next frame


def _texture(name: str, is_smooth: bool = True) -> Texture:
    texture = Texture(name)
    texture.setWrapU(SamplerState.WM_clamp)
    texture.setWrapV(SamplerState.WM_clamp)
    kind = SamplerState.FT_linear if is_smooth else SamplerState.FT_nearest
    texture.setMinfilter(kind)
    texture.setMagfilter(kind)
    return texture
