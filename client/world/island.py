from ursina import AmbientLight, DirectionalLight, Entity, Vec3, color

from client.config import GRID_LINE_COLOR, GROUND_COLOR, SEA_COLOR
from client.world.shapes import lit_shape
from shared.world import GRID_HEIGHT, GRID_WIDTH


class Island(Entity):
    """The map: ground with tile lines, the sea around it, and the light."""

    def __init__(self) -> None:
        super().__init__()
        center = Vec3(GRID_WIDTH / 2, 0, -GRID_HEIGHT / 2)
        Entity(
            parent=self, model="plane", color=color.hex(SEA_COLOR),
            position=center + Vec3(0, -0.6, 0), scale=200,
        )
        ground = lit_shape(
            self, "cube", GROUND_COLOR, center + Vec3(0, -0.5, 0), (GRID_WIDTH, 1, GRID_HEIGHT)
        )
        ground.set_shader_input("shadow_blur", 0.001)
        ground.collider = "box"  # lets the mouse find the point it is over

        lines = Entity(parent=self)
        for x in range(GRID_WIDTH + 1):
            self._add_line(lines, (x, 0.005, center.z), (0.03, 0.01, GRID_HEIGHT))
        for y in range(GRID_HEIGHT + 1):
            self._add_line(lines, (center.x, 0.005, -y), (GRID_WIDTH, 0.01, 0.03))
        lines.combine()  # one object is much faster to draw than eighty

        AmbientLight(color=color.rgba(0.42, 0.42, 0.48, 1))
        sun = DirectionalLight(
            shadow_map_resolution=(4096, 4096), color=color.rgba(0.6, 0.57, 0.5, 1)
        )
        sun.look_at(Vec3(1, -2, 0.6))
        sun.update_bounds(ground)  # spend the shadow detail on the map, not on the sea

    @staticmethod
    def _add_line(parent: Entity, position, scale) -> None:
        Entity(
            parent=parent, model="cube", color=color.hex(GRID_LINE_COLOR),
            position=position, scale=scale,
        )
