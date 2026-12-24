from ursina import Entity, Text, Vec3, camera, color, window


def _panel(corner: Vec3, size: tuple[float, float]) -> None:
    """A dark see-through background, so text is readable over sand and sea alike."""
    Entity(
        parent=camera.ui, model="quad", color=color.rgba(0, 0, 0, 0.45),
        origin=(-0.5, 0.5), position=corner + Vec3(0, 0, 1), scale=size,
    )


class Hud:
    def __init__(self) -> None:
        top = window.top_left + Vec3(0.02, -0.02, 0)
        _panel(top, (0.36, 0.075))
        self._status = Text(position=top + Vec3(0.012, -0.012, 0))

        bottom = window.bottom_left + Vec3(0.02, 0.065, 0)
        _panel(bottom, (0.74, 0.045))
        Text(
            "WASD / rodyklės: eiti     Pelė: eiti į langelį     Ratukas: priartinti",
            position=bottom + Vec3(0.012, -0.012, 0),
        )

    def show(self, is_connected: bool, player_count: int) -> None:
        text = f"Prisijungta\nŽaidėjų: {player_count}" if is_connected else "Jungiamasi prie serverio..."
        if text != self._status.text:
            self._status.text = text
