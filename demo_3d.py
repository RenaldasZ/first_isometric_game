"""Small 3D trial with Ursina: one map, one player, no server.

Run from the project root: python demo_3d.py
"""
from math import atan2, degrees
from pathlib import Path

from direct.actor.Actor import Actor
from panda3d.core import Filename
from ursina import (
    AmbientLight, DirectionalLight, Entity, Text, Ursina, Vec3, camera, clamp, color, held_keys,
    mouse, time, window,
)
from ursina.shaders import lit_with_shadows_shader

from client.config import PLAYER_SPEED
from client.core.pathfinding import find_path
from client.core.player import Player
from shared.world import (
    DIRECTION_VECTORS, GRID_HEIGHT, GRID_WIDTH, SPAWN_TILE, in_bounds, neighbor,
)

VECTOR_DIRECTIONS = {vector: direction for direction, vector in DIRECTION_VECTORS.items()}

GOLD = color.hex("#e0b040")

HERO_MODEL = Path(__file__).resolve().parent / "assets" / "models" / "hero.glb"
WALK_ANIMATION_SPEED = 1.8  # tiles per second at which the feet do not slide
TRIDENT_HEIGHT = 0.97  # center of the shaft, so its end just clears the ground


def to_3d(x: float, y: float) -> Vec3:
    """Convert a map position to the 3D point at the center of that tile."""
    return Vec3(x + 0.5, 0, -(y + 0.5))


def part(parent: Entity, model: str, tint, position, scale) -> Entity:
    """Create one simple shape of the world or of a character."""
    return Entity(
        parent=parent, model=model, color=tint, position=position, scale=scale,
        shader=lit_with_shadows_shader,
    )


class Hero(Entity):
    """The player's 3D character, facing +z. The model is made by tools/convert_hero.py."""

    def __init__(self) -> None:
        super().__init__(shader=lit_with_shadows_shader)
        self.body = Actor(Filename.fromOsSpecific(str(HERO_MODEL)))
        self.body.reparentTo(self)
        self.body.setH(180)  # the model itself faces -z

        # Play both animations all the time and choose how much of each one is visible.
        self.body.enableBlend()
        self.body.setPlayRate(PLAYER_SPEED / WALK_ANIMATION_SPEED, "walk")
        self.body.loop("walk")
        self.body.loop("idle")
        self.walk_amount = 0.0  # 0 = standing, 1 = walking

        self.hand = self.body.exposeJoint(None, "modelRoot", "mixamorig:RightHandMiddle1")
        self.trident = Entity(parent=self)
        part(self.trident, "cube", GOLD, (0, 0, 0), (0.04, 1.9, 0.04))
        part(self.trident, "cube", GOLD, (0, 0.85, 0), (0.3, 0.04, 0.04))
        for x in (-0.13, 0, 0.13):
            part(self.trident, "cube", GOLD, (x, 0.98, 0), (0.04, 0.26, 0.04))

        self.target_rotation = 0.0

    def face(self, dx: int, dy: int) -> None:
        """Start turning toward a map direction."""
        self.target_rotation = degrees(atan2(dx, -dy))

    def animate(self, is_walking: bool) -> None:
        change = time.dt * 8
        self.walk_amount += clamp(is_walking - self.walk_amount, -change, change)
        self.body.setControlEffect("walk", self.walk_amount)
        self.body.setControlEffect("idle", 1 - self.walk_amount)

        turn = (self.target_rotation - self.rotation_y + 180) % 360 - 180  # the shorter way
        self.rotation_y += turn * min(1, time.dt * 15)

        # The trident follows the hand but stays upright.
        hand = self.getRelativePoint(self.hand, (0, 0, 0))
        self.trident.position = Vec3(hand[0], TRIDENT_HEIGHT, hand[2])


class Demo(Entity):
    def __init__(self) -> None:
        super().__init__()
        self.player = Player(SPAWN_TILE)
        self.path = []

        center = Vec3(GRID_WIDTH / 2, 0, -GRID_HEIGHT / 2)
        Entity(model="plane", color=color.hex("#1b6f8f"), position=center + Vec3(0, -0.6, 0), scale=200)
        island = part(self, "cube", color.hex("#c2a36b"), center + Vec3(0, -0.5, 0), (GRID_WIDTH, 1, GRID_HEIGHT))
        island.set_shader_input("shadow_blur", 0.001)
        island.collider = "box"  # lets the mouse find the point it is over
        for i in range(GRID_WIDTH + 1):
            self._grid_line((i, 0.005, center.z), (0.03, 0.01, GRID_HEIGHT))
        for i in range(GRID_HEIGHT + 1):
            self._grid_line((center.x, 0.005, -i), (GRID_WIDTH, 0.01, 0.03))

        self.marker = Entity(model="quad", color=color.rgba(1, 1, 1, 0.35), rotation_x=90, enabled=False)
        self.hero = Hero()
        self.hero.position = to_3d(*self.player.position)

        AmbientLight(color=color.rgba(0.42, 0.42, 0.48, 1))
        sun = DirectionalLight(shadow_map_resolution=(4096, 4096), color=color.rgba(0.6, 0.57, 0.5, 1))
        sun.look_at(Vec3(1, -2, 0.6))
        sun.update_bounds(island)  # spend the shadow detail on the map, not on the sea

        # The isometric view: no perspective, looking down along the map's diagonal.
        camera.orthographic = True
        camera.fov = 7
        camera.rotation = (30, -45, 0)
        self._follow_hero()

        Text("WASD / rodyklės: eiti     Pelė: eiti į langelį     Ratukas: priartinti",
             position=window.top_left + Vec3(0.02, -0.02, 0))

    def _grid_line(self, position, scale) -> None:
        Entity(parent=self, model="cube", color=color.hex("#a3854f"), position=position, scale=scale)

    def _follow_hero(self) -> None:
        camera.position = self.hero.position + Vec3(0, 0.8, 0) - camera.forward * 60

    def _tile_under_mouse(self):
        point = mouse.world_point
        if point is None:
            return None
        tile = (int(point.x // 1), int(-point.z // 1))
        return tile if in_bounds(tile) else None

    def _keyboard_direction(self):
        keys = held_keys
        dx = max(keys["d"], keys["right arrow"]) - max(keys["a"], keys["left arrow"])
        dy = max(keys["s"], keys["down arrow"]) - max(keys["w"], keys["up arrow"])
        return VECTOR_DIRECTIONS.get((dx, dy))

    def input(self, key: str) -> None:
        """Ursina calls this for every key press and click."""
        if key == "left mouse down":
            tile = self._tile_under_mouse()
            if tile:
                self.path = find_path(self.player.tile, tile)
        elif key == "scroll up":
            camera.fov = max(3, camera.fov - 1)
        elif key == "scroll down":
            camera.fov = min(30, camera.fov + 1)

    def update(self) -> None:
        """Ursina calls this every frame."""
        key_direction = self._keyboard_direction()
        if key_direction:
            self.path = []
        if not self.player.is_moving:
            direction = key_direction or (self.path.pop(0) if self.path else None)
            target = neighbor(self.player.tile, direction) if direction else None
            if target:
                self.player.move_to(target, direction)
                dx, dy = DIRECTION_VECTORS[direction]
                self.hero.face(dx, dy)

        self.hero.animate(self.player.is_moving)
        self.player.update(time.dt)
        self.hero.position = to_3d(*self.player.position)
        self._follow_hero()

        tile = self._tile_under_mouse()
        self.marker.enabled = tile is not None
        if tile:
            self.marker.position = to_3d(*tile) + Vec3(0, 0.02, 0)


if __name__ == "__main__":
    app = Ursina(title="3D bandymas", size=(1600, 900), borderless=False, development_mode=False)
    demo = Demo()
    app.run()
