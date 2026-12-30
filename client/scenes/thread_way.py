"""The thread of Ariadne: tied to the wall by the door, it lies everywhere the player has walked in the labyrinth."""
import random
from math import atan2, degrees, pi, sin

from ursina import Entity, Mesh, Vec3, scene

from client.scenes.thread_gift import make_ball
from client.world.character import Character
from client.world.cleanup import destroy_all, set_enabled
from client.world.directions import rotation_along
from client.world.labyrinth import KNOT
from client.world.light import SUN_VIEW
from client.world.light_shafts import add_to_picture
from client.world.meshes import MeshBuilder
from client.world.pieces import add_stick
from client.world.shaders import plain_shader, trembling_shader
from client.world.shapes import to_3d
from shared.labyrinth import WAY_OUT
from shared.units import distance
from shared.world import Tile

THICK = 0.013  # tiles; a real one could not be seen
WOOL = (1.75, 1.45, 0.95)  # so that it is seen from afar
IS_THERE = 0.35  # tiles: so near to the middle of a tile the thread touches the ground
LIES_AT = 0.022  # height above the floor
STRETCH = 24  # so many pieces are joined into one shape, because many small shapes would be slow
WAVES = 0.07  # how far a piece goes to the side
STEPS = 5  # straight parts in one piece
TREMBLES, TREMBLES_FAR = 90, 4.5  # parts, tiles

Piece = frozenset[Tile]


class ThreadWay:
    def __init__(self) -> None:
        self.pieces: list[Piece] = []  # each lies between two neighbor tiles
        self.last: Tile = WAY_OUT  # where the thread goes up from the ground to the hand
        self.owner: Character | None = None
        self.ball: Entity | None = None
        self.loose: Entity | None = None  # from the ground to the hand
        self.shapes: list[Entity] = []
        self.trembling: Entity | None = None
        self._mesh = MeshBuilder()  # of the newest shape

    def step(self, position: tuple[float, float]) -> Piece | None:
        """The player is here now. Returns the new piece of thread; where one already lies, there is no second."""
        tile = round(position[0]), round(position[1])
        if tile == self.last or distance(position, tile) > IS_THERE:
            return None
        piece, self.last = frozenset((self.last, tile)), tile
        if piece in self.pieces:
            return None
        self.pieces.append(piece)
        return piece

    def follow(self, owner: Character) -> None:
        """Call it after the figure of the player has moved."""
        if owner is not self.owner:
            self._tie(owner)
        if piece := self.step(owner.unit.position):
            self._lay(piece)
        self.ball.position = Vec3(*owner.figure.getRelativePoint(owner.other_hand, (0, 0, 0)))
        start = _place(self.last)
        way = Vec3(*scene.getRelativePoint(self.ball, (0, 0, 0))) - start
        self.loose.position, self.loose.rotation, self.loose.scale_y = start, rotation_along(way.normalized()), way.length()

    def tremble(self, toward: tuple[float, float] | None, strength: float) -> None:
        """In the dark it shows from which side somebody comes. None = it lies still."""
        if not toward or not self.owner:
            if self.trembling:
                set_enabled(self.trembling, False)
            return
        if not self.trembling:
            self.trembling = _make_trembling()
        set_enabled(self.trembling, True)
        start, end = self.owner.position, to_3d(*toward)
        self.trembling.position = Vec3(start.x, 0.05, start.z)
        self.trembling.rotation_y = degrees(atan2(end.x - start.x, end.z - start.z))
        self.trembling.set_shader_input("strength", strength)

    def forget(self) -> None:
        """The player has gone away. Next time the thread is tied again."""
        for part in (self.ball, self.loose, self.trembling, *self.shapes):
            if part:
                destroy_all(part)
        self.__init__()

    def _tie(self, owner: Character) -> None:
        self.forget()
        self.owner = owner
        self.ball = make_ball(owner.figure)
        self.loose = _show(_line(Vec3(0, 0, 0), Vec3(0, 1, 0)))
        knot = _line(KNOT - Vec3(0, 0.05, 0), _place(WAY_OUT))
        self.shapes = [_show(knot), _show(MeshBuilder())]

    def _lay(self, piece: Piece) -> None:
        """Put it into the newest shape, or begin another one when that is long enough."""
        if len(self.pieces) % STRETCH == 0:
            self._mesh = MeshBuilder()
            self.shapes.append(_show(self._mesh))
        start, end = sorted(piece)
        _add_line(self._mesh, _place(start), _place(end), waves=WAVES, seed=start[0] * 97 + start[1] * 7 + end[0] - end[1])
        self.shapes[-1].model = self._mesh.build()


def _make_trembling() -> Entity:
    """A flat stripe along z. The graphics card makes waves in it."""
    vertices, triangles = [], []
    for i in range(TREMBLES + 1):
        z = i / TREMBLES * TREMBLES_FAR
        vertices += [Vec3(-1, 0, z), Vec3(1, 0, z)]
        if i:
            a = 2 * i
            triangles += [a - 2, a - 1, a + 1, a - 2, a + 1, a]
    stripe = Entity(model=Mesh(vertices=vertices, triangles=triangles), shader=trembling_shader, double_sided=True)
    stripe.set_shader_input("far", TREMBLES_FAR)
    add_to_picture(stripe)
    return stripe


def _place(tile: Tile) -> Vec3:
    """Where the thread touches the ground: not exactly in the middle, because people do not walk so."""
    rng = random.Random(tile[0] * 41 + tile[1])
    return to_3d(*tile, height=LIES_AT) + Vec3(rng.uniform(-0.13, 0.13), 0, rng.uniform(-0.13, 0.13))


def _add_line(mesh: MeshBuilder, start: Vec3, end: Vec3, waves: float = 0.0, seed: int = 0) -> None:
    way = end - start
    aside, bend = Vec3(way.z, 0, -way.x).normalized(), random.Random(seed).uniform(-waves, waves)
    points = [start + way * (i / STEPS) + aside * bend * sin(2 * pi * i / STEPS) for i in range(STEPS + 1)]
    add_stick(mesh, points, [THICK] * len(points), WOOL, 5)


def _line(start: Vec3, end: Vec3) -> MeshBuilder:
    mesh = MeshBuilder()
    _add_line(mesh, start, end)
    return mesh


def _show(mesh: MeshBuilder) -> Entity:
    thread = Entity(model=mesh.build() if mesh.vertices else None, shader=plain_shader, double_sided=True)
    thread.set_shader_input("shine", 0.0)
    thread.hide(SUN_VIEW)
    return thread
