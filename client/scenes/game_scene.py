from math import floor

from ursina import Entity, camera, clamp, color, destroy, held_keys, mouse, scene, time

from client.config import (
    LOCAL_PLAYER_COLOR, OTHER_PLAYER_COLOR, ZOOM_MAX, ZOOM_MIN, ZOOM_START,
)
from client.core.input import MoveControls
from client.core.network import Network
from client.core.player import Player
from client.core.state import GameState
from client.ui.hud import Hud
from client.world.hero import Hero
from client.world.island import Island
from client.world.light import add_sun
from client.world.noise_map import make_noise_map
from client.world.shapes import to_3d
from client.world.tree import OliveTree
from shared.world import GRID_HEIGHT, GRID_WIDTH, TREE_TILE, Tile, in_bounds, neighbor


class GameScene(Entity):
    """The running game. Ursina calls update() every frame and input() for every key press."""

    def __init__(self, network: Network) -> None:
        super().__init__()
        self.network = network
        self.state = GameState()
        self.controls = MoveControls()
        self.heroes: dict[str, Hero] = {}

        scene.setShaderInput("noise_map", make_noise_map())
        self.island = Island()
        self.tree = OliveTree(TREE_TILE)
        self.sun = add_sun()
        self.hover_marker = Entity(
            model="quad", color=color.rgba(1, 1, 1, 0.22), rotation_x=90, enabled=False
        )
        self.hud = Hud()

        # The isometric view: no perspective, looking down along the map's diagonal.
        camera.orthographic = True
        camera.fov = ZOOM_START
        camera.rotation = (30, -45, 0)
        self._look_at((GRID_WIDTH / 2, GRID_HEIGHT / 2))

    def input(self, key: str) -> None:
        if key == "scroll up":
            camera.fov = clamp(camera.fov - 1, ZOOM_MIN, ZOOM_MAX)
        elif key == "scroll down":
            camera.fov = clamp(camera.fov + 1, ZOOM_MIN, ZOOM_MAX)
        elif key == "left mouse up":
            self.controls.release()
        elif key == "left mouse down" and self.state.player:
            self.controls.press(self._hovered_tile(), self.state.player)

    def update(self) -> None:
        for message in self.network.poll():
            self.state.apply_message(message)
        for player in self.state.players.values():
            player.update(time.dt)
        if self.state.player:
            self._control_player(self.state.player)

        self._match_heroes_to_players()
        for hero in self.heroes.values():
            hero.refresh()
        if self.state.player:
            self._look_at(self.state.player.position)

        self.tree.refresh(self.state.player.position if self.state.player else None)

        hovered = self._hovered_tile()
        self.hover_marker.enabled = hovered is not None
        if hovered:
            self.hover_marker.position = to_3d(*hovered, height=0.02)
        self.hud.show(self.network.is_connected, len(self.state.players))

    def _control_player(self, player: Player) -> None:
        if not self.network.is_connected:
            self.controls.reset()
            return
        direction = self.controls.next_step(player, self._held_direction(), self._hovered_tile())
        if not direction or not neighbor(player.tile, direction):
            return
        if self.network.send_move(direction):
            self.state.predict_move(direction)

    def _match_heroes_to_players(self) -> None:
        """Add characters for new players and remove those of players who are gone."""
        for player_id, hero in list(self.heroes.items()):
            if self.state.players.get(player_id) is not hero.player:
                hero.remove()
                destroy(hero)
                del self.heroes[player_id]
        for player_id, player in self.state.players.items():
            if player_id not in self.heroes:
                is_local = player is self.state.player
                self.heroes[player_id] = Hero(
                    player, LOCAL_PLAYER_COLOR if is_local else OTHER_PLAYER_COLOR
                )

    @staticmethod
    def _held_direction() -> Tile:
        dx = max(held_keys["d"], held_keys["right arrow"]) - max(held_keys["a"], held_keys["left arrow"])
        dy = max(held_keys["s"], held_keys["down arrow"]) - max(held_keys["w"], held_keys["up arrow"])
        return dx, dy

    @staticmethod
    def _hovered_tile() -> Tile | None:
        """Follow a straight line from the mouse, along the camera's view, down to the ground."""
        point = (
            camera.position
            + camera.right * mouse.x * camera.fov
            + camera.up * mouse.y * camera.fov
        )
        point -= camera.forward * (point.y / camera.forward.y)
        tile = (floor(point.x), floor(-point.z))
        return tile if in_bounds(tile) else None

    @staticmethod
    def _look_at(position: tuple[float, float]) -> None:
        camera.position = to_3d(*position, height=0.8) - camera.forward * 60
