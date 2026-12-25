from math import atan2, degrees, hypot, sin

from ursina import Entity, Mesh, Vec3, camera, color, time, window

from client.config import GOLD_COLOR

SIZE = 0.035
EDGE = 0.10  # distance from the edge of the screen, whose height is 1
BOTTOM_EDGE = 0.24  # the HP bar and the help are there


class Pointer(Entity):
    """A golden arrow above the place where the player has to go.

    When that place is not on the screen, the arrow stays at the edge and shows the way.
    """

    def __init__(self) -> None:
        def arrow(size: float) -> Mesh:
            return Mesh(
                vertices=[Vec3(-0.6, 0.5, 0) * size, Vec3(0, 0.25, 0) * size, Vec3(0.6, 0.5, 0) * size,
                          Vec3(0, -0.6, 0) * size],
                triangles=[0, 1, 3, 1, 2, 3],
            )

        super().__init__(
            parent=camera.ui, model=arrow(1.45), color=color.rgba(0.05, 0.04, 0.03, 0.75), scale=SIZE,
            double_sided=True, z=1, enabled=False,
        )
        Entity(parent=self, model=arrow(1), color=color.hex(GOLD_COLOR), z=-0.1, double_sided=True)

    def show(self, target: Vec3 | None) -> None:
        """target is a 3D point, or None when there is nowhere to go."""
        self.enabled = target is not None
        if target is None:
            return
        offset = target - camera.position
        x, y = offset.dot(camera.right) / camera.fov, offset.dot(camera.up) / camera.fov
        right = 0.5 * window.aspect_ratio - EDGE
        highest = 0.5 - (EDGE if y > 0 else BOTTOM_EDGE)
        beyond = max(abs(x) / right, abs(y) / highest)
        if beyond <= 1:
            self.position = (x, y + 0.01 * sin(time.monotonic() * 4), self.z)
            self.rotation_z = 0
        else:
            length = hypot(x, y)
            swing = 0.01 * sin(time.monotonic() * 4)
            self.position = (x / beyond + x / length * swing, y / beyond + y / length * swing, self.z)
            self.rotation_z = degrees(atan2(-x, -y))
