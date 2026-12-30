"""Smooth edges of everything in the world.

Windows gives a window either no smoothing at all or as much as the graphics card can do: we asked for 4 samples and got 16,
which made every frame of the forest much longer. So the world is first drawn into a picture with exactly 4 samples,
and the window shows that picture. Texts and buttons are drawn over it as before.
"""
import logging

from direct.filter.FilterManager import FilterManager
from panda3d.core import AntialiasAttrib, FrameBufferProperties, Texture
from ursina import scene

SAMPLES = 4

logger = logging.getLogger(__name__)


def smooth_edges(app) -> FilterManager:
    """Call when the window is open. The picture always is as big as the window."""
    picture = Texture("world")
    properties = FrameBufferProperties()
    properties.setRgbaBits(8, 8, 8, 8)
    properties.setDepthBits(24)
    properties.setMultisamples(SAMPLES)
    manager = FilterManager(app.win, app.cam)
    whole_window = manager.renderSceneInto(colortex=picture, fbprops=properties)
    if whole_window is None:
        logger.warning("This graphics card cannot smooth edges")
    else:
        whole_window.setColor(1, 1, 1, 1)  # the library makes it pink
    scene.setAntialias(AntialiasAttrib.MMultisample)
    return manager
