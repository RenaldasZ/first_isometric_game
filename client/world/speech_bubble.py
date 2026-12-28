"""What a player has just written, above their head."""
from itertools import count

from ursina import Entity, Text, Vec3, camera, color, destroy, scene

from client.ui.lettering import write_wrapped
from client.world.cleanup import set_enabled
from client.world.health_bar import keep_on_top

SIZE = 0.95  # as part of the zoom, like the size of a name
WIDTH = 0.42  # of the longest line
MARGIN = 0.012
PAPER, INK = color.rgba(0.96, 0.92, 0.82, 0.94), color.rgba(0.13, 0.09, 0.05, 1)

_orders = count(14, 2)  # every bubble is drawn wholly over or under another one


class SpeechBubble:
    def __init__(self) -> None:
        self.words = ""
        self.text = Text(
            "", parent=scene, rotation=camera.rotation, color=INK, use_tags=False, enabled=False
        )
        self.back = Entity(parent=scene, model="quad", color=PAPER, rotation=camera.rotation, enabled=False)
        order = next(_orders)
        keep_on_top(self.back, order)
        keep_on_top(self.text, order + 1)

    def refresh(self, words: str, position: Vec3) -> None:
        """position is the bottom of the bubble. Without words there is no bubble."""
        set_enabled(self.text, bool(words))
        set_enabled(self.back, bool(words))
        if not words:
            return
        if words != self.words:
            self.words = words
            self.text.scale = 1
            write_wrapped(self.text, words, WIDTH)
            self.width, self.height = self.text.width + 2 * MARGIN, self.text.height + MARGIN
        scale = SIZE * camera.fov
        self.text.scale = scale
        self.back.scale = (self.width * scale, self.height * scale)
        self.back.position = position + camera.up * (self.height * scale / 2)
        # A text is placed by its top left corner.
        left, top = MARGIN - self.width / 2, self.height - MARGIN / 2
        self.text.position = position + (camera.right * left + camera.up * top) * scale

    def remove(self) -> None:
        destroy(self.text)
        destroy(self.back)
