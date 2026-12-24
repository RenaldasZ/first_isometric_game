from ursina import Text, Vec3, color, window


class Hud:
    def __init__(self) -> None:
        self._status = Text(position=window.top_left + Vec3(0.02, -0.02, 0))
        Text(
            "WASD / rodyklės: eiti     Pelė: eiti į langelį     Ratukas: priartinti",
            position=window.bottom_left + Vec3(0.02, 0.04, 0),
            color=color.black,
        )

    def show(self, is_connected: bool, player_count: int) -> None:
        text = f"Prisijungta\nŽaidėjų: {player_count}" if is_connected else "Jungiamasi prie serverio..."
        if text != self._status.text:
            self._status.text = text
