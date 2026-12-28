from ursina import Entity, Text, Vec3, camera, color, destroy, scene

from client.ui.lettering import title_font
from client.world.cleanup import set_enabled
from client.world.health_bar import keep_on_top

SIZE = 0.75  # as part of the zoom, so the name is equally big on the screen at any distance


class NameTag:
    """A player's name above the head, on a dark strip that keeps it readable over the sand."""

    def __init__(self, name: str, hex_color: str, level: int | None = None) -> None:
        self.name = name
        self.text = Text(
            text=name, parent=scene, rotation=camera.rotation, origin=(0, 0),
            color=color.hex(hex_color).tint(0.25), font=title_font(name),
        )
        self.back = Entity(
            parent=scene, model="quad", color=color.rgba(0.05, 0.04, 0.03, 0.6),
            rotation=camera.rotation,
        )
        self.show_level(level)
        keep_on_top(self.back, 12)
        keep_on_top(self.text, 13)

    def show_level(self, level: int | None) -> None:
        """Only players have levels."""
        if level:
            self.text.text = f"{self.name} · {level}"
        self.width, self.height = self.text.width + 0.02, self.text.height + 0.008

    @property
    def top(self) -> Vec3:
        return self.text.position + camera.up * (self.height * SIZE * camera.fov / 2)

    def refresh(self, is_visible: bool, position: Vec3) -> None:
        """position is the bottom of the tag."""
        set_enabled(self.text, is_visible)
        set_enabled(self.back, is_visible)
        if is_visible:
            scale = SIZE * camera.fov
            self.text.scale = scale
            self.back.scale = (self.width * scale, self.height * scale)
            self.text.position = position + camera.up * (self.height * scale / 2)
            self.back.position = self.text.position

    def remove(self) -> None:
        destroy(self.text)
        destroy(self.back)
