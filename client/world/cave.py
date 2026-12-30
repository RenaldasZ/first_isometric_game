"""The inside of the cave of Polyphemus. There is no roof, so the camera can see it, but the sun shines only through the opening."""
import random
from math import cos, degrees, pi, sin

from ursina import Entity, Vec3, camera, color

from client.world.campfire import add_fire_light
from client.world.cleanup import destroy_all, set_enabled
from client.world.directions import rotation_along
from client.world.firewood import Firewood
from client.world.light import PLAYER_VIEW, SUN_VIEW
from client.world.meadow import STONE_SIZE, make_door_stone
from client.world.meshes import MeshBuilder, smooth_normals, surface_mesh
from client.world.pieces import RgbColor, add_box, add_rock, add_stick
from client.world.rocks import Rubble, add_rock_piles
from client.world.rock_wall import ROCK, add_wall, inside_arch, roughness, steps
from client.world.shaders import pillar_shader, plain_shader, stone_shader, terrain_shader, wood_shader
from client.world.shapes import flat_square, lathe, to_3d
from client.world.smoke import Smoke
from client.world.terrain import smooth_noise
from client.world.undergrowth import add_dry_leaves
from client.world.weapons import make_tree_club
from shared.cave import CENTER, CHEESE_RACK, CLUB_TILE, EMBERS, HALF_LENGTH, MILK_PAILS, OPENING_Y, PILLARS, from_wall, wall_distance

HIGH, LOW = 5.4, 0.42  # tiles: the wall on the far side, and the one near the camera, which must not hide anything
OPENING_HALF_WIDTH, OPENING_HEIGHT, OPENING_DEPTH = 1.75, 4.2, 6.0
OPENING_X = CENTER[0] - HALF_LENGTH
WALL_ROWS, TOP_ROWS = 38, 7
TOP_REACH = 45.0  # tiles of black rock around the hall
FLOOR_DETAIL = 0.5
PILLAR_HEIGHT = 3.0
STONE_X = OPENING_X - 0.95  # the middle of the stone, when the opening is closed
STONE_ROLLS = 3.0  # tiles; before that only its edge is seen beside the opening. In one push it goes as far as his hands
CLUB_SIZE, CLUB_LENGTH = 2.1, 2.1  # as in his hand, and tiles from there to the thick end, which is on the ground
CLUB_LEANS = Vec3(-0.34, 1.0, 0.62).normalized()  # from the ground to the pillar
# (part of the dusk, the color of what is outside)
OUTSIDE: tuple[tuple[float, RgbColor], ...] = ((0.0, (0.80, 0.90, 0.80)), (0.45, (0.80, 0.46, 0.24)), (0.75, (0.20, 0.17, 0.25)), (1.0, (0.10, 0.15, 0.27)))
WET: RgbColor = (0.50, 0.50, 0.48)
OLD_WOOD: RgbColor = (0.50, 0.41, 0.31)
MILK, CHEESE = (0.95, 0.92, 0.84), ((0.88, 0.76, 0.48), (0.82, 0.68, 0.40), (0.90, 0.82, 0.60))


class Cave(Entity):
    """Like the forest, it is made in parts: call grow() until is_grown."""

    def __init__(self) -> None:
        super().__init__()
        self.random = random.Random(41)  # the same cave for every player
        self._steps = [self._add_floor, self._add_walls, self._add_opening, self._add_pillars, self._add_stones, self._add_dairy, self._add_embers, self._add_evening]

    @property
    def is_grown(self) -> bool:
        return not self._steps

    def grow(self) -> None:
        self._steps.pop(0)()

    def open_up(self, place: Vec3) -> None:
        """Let the player be seen through the pillars. place: the middle of the player."""
        self.setShaderInput("watched", place)

    def show_outside(self, dusk: float) -> None:
        """dusk: 0 = day, 1 = night."""
        for (start, before), (end, after) in zip(OUTSIDE, OUTSIDE[1:]):
            if dusk <= end:
                part = (dusk - start) / (end - start)
                self.outside.color = color.rgb(*(a + (b - a) * part for a, b in zip(before, after)))
                return

    def show_stone(self, closed: float) -> None:
        """closed: 0 = it stands beside the opening, 1 = nobody can get out."""
        away = STONE_ROLLS * (1 - closed)
        self.stone.position = Vec3(STONE_X, STONE_SIZE.y - 0.12, -OPENING_Y - away)
        self.stone.children[0].rotation_z = degrees(away / STONE_SIZE.y)

    def show_pillars(self, broken: set[int], is_new: bool) -> None:
        """is_new: the player sees it break, and has not just come in."""
        for i in broken.difference(self.rubble):
            self.rubble[i] = Rubble(self, self.pillars[i].position, PILLAR_HEIGHT, seed=i, is_old=not is_new)
        for i in set(self.rubble).difference(broken):  # a new evening
            destroy_all(self.rubble.pop(i))
        for i, pillar in enumerate(self.pillars):
            set_enabled(pillar, i not in broken)
        for rubble in self.rubble.values():
            rubble.refresh()

    # --- The rock ---

    def _add_floor(self) -> None:
        def point(x: float, z: float):
            height = _floor_height(x, z)
            normal = Vec3(_floor_height(x - 0.2, z) - _floor_height(x + 0.2, z), 0.4, _floor_height(x, z - 0.2) - _floor_height(x, z + 0.2))
            wet = max(smooth_noise(x * 0.35, z * 0.35, 31) - 0.55, 0) * 1.8
            return height, normal.normalized(), color.rgba(0, wet, 0.72, 1)

        first_x, last_x = OPENING_X - OPENING_DEPTH - 1, CENTER[0] + HALF_LENGTH + 2
        xs = steps([(first_x, FLOOR_DETAIL), (last_x, 1)])
        zs = steps([(-CENTER[1] - HALF_LENGTH, FLOOR_DETAIL), (-CENTER[1] + HALF_LENGTH, 1)])[::-1]
        Entity(parent=self, shader=terrain_shader, model=surface_mesh(xs, zs, point)).hide(SUN_VIEW)

    def _add_walls(self) -> None:
        def point(turn: float, row: int) -> Vec3:
            angle = pi - turn
            height, far = _wall_height(angle), wall_distance(angle)
            meets = min((pi - abs(turn)) / 0.3, 1)  # 0 where both ends of the wall come together
            if row >= WALL_ROWS:
                part = ((row - WALL_ROWS + 1) / TOP_ROWS) ** 3
                return _around(angle, far + 0.9 + 0.16 * height + TOP_REACH * part, height)
            up = height * row / (WALL_ROWS - 1)
            outward = 0.16 * up + 0.7 * roughness(angle * HALF_LENGTH + 40, up) * min(up / 0.6 + 0.2, 1) * meets
            place = _around(angle, far + outward, up)
            place.x -= OPENING_DEPTH * _opening_at(angle, far, up)
            return place

        def tint(turn: float, row: int, place: Vec3, normal: Vec3) -> RgbColor:
            if row >= WALL_ROWS:
                shade = max(0.30 - 0.30 * (row - WALL_ROWS) / 2, 0)
            else:
                shade = 0.55 + 0.45 * smooth_noise(turn * 9, place.y * 1.7, 32)
                shade *= 1 - 0.75 * max(place.y / HIGH - 0.45, 0) / 0.55  # the roof is dark
            damp = max(smooth_noise(turn * 5, place.y * 0.5, 33) - 0.5, 0) * 1.6
            return tuple((rock + (wet - rock) * damp) * shade for rock, wet in zip(ROCK, WET))

        columns = steps([(-pi, 0.05), (-0.27, 0.012), (0.27, 0.05), (pi, 1)])
        add_wall(self, columns, WALL_ROWS + TOP_ROWS, point, tint).hide(SUN_VIEW)

    def _add_opening(self) -> None:
        """What is seen through it, and a wall that only the sun meets: it lets the light in just there."""
        self.outside = Entity(
            parent=self, model="quad", color=color.rgba(0.80, 0.90, 0.80, 1), double_sided=True,
            position=(OPENING_X - OPENING_DEPTH + 0.6, OPENING_HEIGHT / 2, -OPENING_Y), rotation_y=90, scale=(5, OPENING_HEIGHT),
        )
        self.outside.hide(SUN_VIEW)
        edge = [(-30.0, 0.0), (-OPENING_HALF_WIDTH, -0.2)]  # aside and up
        for i in range(25):
            angle = pi * (1 - i / 24)
            uneven = 0.93 + 0.12 * (smooth_noise(i * 0.7, 2.0, 39) - 0.5)
            aside, up = cos(angle), sin(angle)
            edge.append((
                OPENING_HALF_WIDTH * uneven * abs(aside) ** 0.77 * (1 if aside > 0 else -1), OPENING_HEIGHT * uneven * up ** 0.77,
            ))
        edge += [(OPENING_HALF_WIDTH, -0.2), (30.0, 0.0)]
        wall = MeshBuilder()
        for (first, low), (last, next_low) in zip(edge, edge[1:]):
            corners = ((first, low), (last, next_low), (last, 30), (first, 30))
            wall.add(
                [Vec3(OPENING_X, up, aside - OPENING_Y) for aside, up in corners],
                [Vec3(1, 0, 0)] * 4, [color.white] * 4, [0, 1, 2, 0, 2, 3],
            )
        shade = Entity(parent=self, model=wall.build(), shader=plain_shader, double_sided=True)
        shade.set_shader_input("shine", 0.0)
        shade.hide(PLAYER_VIEW)

    def _add_pillars(self) -> None:
        self.pillars = [Entity(parent=self, model=_make_pillar(seed), shader=pillar_shader, double_sided=True) for seed in range(len(PILLARS))]
        for pillar, (x, y, width, height) in zip(self.pillars, PILLARS):
            pillar.position = Vec3(x + width / 2, 0, -(y + height / 2))
            pillar.set_shader_input("home", pillar.position)
        self.rubble: dict[int, Rubble] = {}  # by the number of the broken pillar

    def _add_stones(self) -> None:
        """Along the wall, and small spikes that dripping water has made."""
        rng, rocks = self.random, MeshBuilder()
        for side in (-1, 1):  # at both sides of the opening, where the wall ends
            for ahead, size in ((0.05, 0.40), (0.35, 0.24), (-0.35, 0.34)):
                add_rock(rocks, rng, Vec3(OPENING_X + ahead, size * 0.3, -OPENING_Y + side * (OPENING_HALF_WIDTH + rng.uniform(0.1, 0.3))), size, 14)
        for _ in range(150):
            angle = rng.uniform(-pi, pi)
            size = 0.05 + 0.34 * rng.random() ** 3
            away = wall_distance(angle) + rng.uniform(-0.35, 0.25)
            if abs(abs(angle) - pi) > 0.24:
                place = _around(angle, away, size * 0.3)
                add_rock(rocks, rng, place, size, 10)
        add_rock_piles(self)
        for _ in range(26):
            angle = rng.uniform(-pi, pi)
            if abs(abs(angle) - pi) > 0.35 and _wall_height(angle) > 1.5:
                _add_spike(rocks, rng, _around(angle, wall_distance(angle) - rng.uniform(-0.2, 0.45), 0), rng.uniform(0.4, 1.3))
        Entity(parent=self, model=rocks.build(), shader=stone_shader, double_sided=True)
        spots = []
        while len(spots) < 900:  # the sheep have brought straw and leaves
            x, y = rng.gauss(CENTER[0] - 2, 5), rng.gauss(CENTER[1], 3.5)
            if from_wall(x, y) > 0.3:
                spots.append(Vec3(x, _floor_height(x, -y), -y))
        add_dry_leaves(self, rng, spots)

    # --- What the giant has made ---

    def _add_dairy(self) -> None:
        rng, wood, soft = self.random, MeshBuilder(), MeshBuilder()
        for x, y in MILK_PAILS:
            _add_pail(wood, soft, Vec3(x + 0.5 + rng.uniform(-0.06, 0.06), 0, -y - 0.5), rng.uniform(0.92, 1.08))
        x, y, length, depth = CHEESE_RACK
        for along in (0.10, length - 0.10):
            for across in (0.18, depth - 0.15):
                place = Vec3(x + along, 0, -y - across)
                add_stick(wood, [place, place + Vec3(rng.uniform(-0.04, 0.04), 2.15, 0)], [0.07, 0.055], OLD_WOOD, 9)
        for shelf in (0.42, 1.05, 1.68):
            for plank in range(4):
                shade = rng.uniform(0.8, 1.1)
                add_box(
                    wood, Vec3(x + length / 2, shelf + rng.uniform(-0.01, 0.01), -y - 0.17 - 0.22 * plank),
                    Vec3(length + rng.uniform(0.0, 0.14), 0.05, 0.20), tuple(part * shade for part in OLD_WOOD),
                )
            at = 0.30
            while at < length - 0.2:
                size = rng.uniform(0.20, 0.27)
                for level in range(rng.choice((1, 1, 2))):
                    _add_cheese(soft, rng, Vec3(x + at, shelf + 0.03 + 0.19 * level, -y - 0.5 + rng.uniform(-0.08, 0.08)), size)
                at += 2 * size + rng.uniform(0.03, 0.10)
        for aside, ahead, size in ((-0.35, -1.28, 0.30), (0.42, -1.18, 0.24)):  # there was no more room on the shelves
            _add_cheese(soft, rng, Vec3(x + length + aside, 0.0, -y + ahead + 0.4), size)
        Entity(parent=self, model=wood.build(), shader=wood_shader, double_sided=True).set_shader_input("grain_size", 0.6)
        Entity(parent=self, model=soft.build(), shader=plain_shader, double_sided=True).set_shader_input("shine", 0.06)

    def _add_embers(self) -> None:
        """A big fire that has almost burned down."""
        rng, stones, sticks = self.random, MeshBuilder(), MeshBuilder()
        x, y, width, height = EMBERS
        fire = Entity(parent=self, position=(x + width / 2, 0, -(y + height / 2)))
        for i in range(13):
            angle = 2 * pi * i / 13 + rng.uniform(-0.08, 0.08)
            add_rock(stones, rng, Vec3(cos(angle) * 0.88, 0.07, sin(angle) * 0.88), rng.uniform(0.17, 0.24), sides=10)
        for i in range(9):  # logs that are black already
            angle = 2 * pi * i / 9 + rng.uniform(-0.2, 0.2)
            foot, end = Vec3(cos(angle), 0, sin(angle)) * 0.66 + Vec3(0, 0.05, 0), Vec3(-cos(angle) * 0.12, rng.uniform(0.12, 0.26), -sin(angle) * 0.12)
            add_stick(sticks, [foot, end], [0.085, 0.06], (0.13, 0.10, 0.09), 8)
        Entity(parent=fire, model=stones.build(), shader=stone_shader, double_sided=True)
        Entity(parent=fire, model=sticks.build(), shader=wood_shader, double_sided=True).set_shader_input("grain_size", 0.4)
        for size, height in ((1.5, 0.10), (2.4, 0.06), (5.0, 0.04)):
            add_fire_light(fire, flat_square(size, size), glow=1, position=(0, height, -size / 2), rotation_x=90)
        for x, z, size in ((-0.18, 0.10, 0.40), (0.22, -0.02, 0.50), (0.0, -0.24, 0.34)):
            add_fire_light(fire, flat_square(size, size * 1.25), glow=0, position=(x, 0.08, z), rotation_y=camera.rotation_y)


    def _add_evening(self) -> None:
        """What is needed when he comes home, see client/scenes/homecoming.py, and his club."""
        self.stone = Entity(parent=self, rotation_y=90)
        Entity(parent=self.stone, model=make_door_stone(), shader=stone_shader)
        self.show_stone(0.0)
        self.firewood = Firewood(self)
        x, y, width, height = EMBERS
        self.smoke = Smoke(self, Vec3(x + width / 2, 0, -(y + height / 2)))
        self.club = make_tree_club(self)
        self.club.scale *= CLUB_SIZE
        self.club.position = to_3d(*CLUB_TILE) + CLUB_LEANS * CLUB_LENGTH
        self.club.rotation = rotation_along(-CLUB_LEANS)  # see TAKE_KEYS in tools/polyphemus_moves.py


def _around(angle: float, away: float, height: float) -> Vec3:
    return Vec3(CENTER[0] + cos(angle) * away, height, -(CENTER[1] + sin(angle) * away))


def _wall_height(angle: float) -> float:
    toward_camera = cos(angle - pi / 4)
    part = min(max((toward_camera + 0.42) / 0.62, 0), 1)
    part = part * part * (3 - 2 * part)
    uneven = 0.85 + 0.3 * smooth_noise(cos(angle) * 2.5 + 20, sin(angle) * 2.5 + 20, 34)
    return (HIGH + (LOW - HIGH) * part) * uneven


def _opening_at(angle: float, far: float, height: float) -> float:
    if cos(angle) > -0.9:
        return 0.0
    return inside_arch(sin(angle) * far, height, OPENING_HALF_WIDTH, OPENING_HEIGHT)


def _floor_height(x: float, z: float) -> float:
    return 0.05 * (smooth_noise(x * 0.8, z * 0.8, 35) - 0.75)


def _make_pillar(seed: int):
    """Thick, uneven stone that drops of water have built up for thousands of years. Only its lower part is shown."""
    rows, sides, mesh = 40, 40, MeshBuilder()
    vertices, triangles, colors = [], [], []
    height = PILLAR_HEIGHT * (0.92 + 0.05 * seed)
    for row in range(rows + 1):
        up = row / rows
        for side in range(sides):
            angle = 2 * pi * side / sides
            radius = 0.98 - 0.42 * min(up / 0.45, 1) ** 0.7
            radius += 0.10 * (smooth_noise(cos(angle) * 1.6 + 9, sin(angle) * 1.6 + up * 3 + seed * 7, 36) - 0.5)
            radius += 0.07 * sin(5 * angle + seed + up * 2) * (1 - 0.4 * up) + 0.03 * sin(11 * angle + 3 * seed)
            radius += 0.05 * sin(up * 21 + seed + sin(angle))  # rings, one above another
            if up > 0.86:
                radius *= max(1 - ((up - 0.86) / 0.14) ** 2.2, 0.0)
            vertices.append(Vec3(cos(angle) * radius, height * up, sin(angle) * radius))
            shade = (0.75 + 0.35 * smooth_noise(cos(angle) * 2 + 9, sin(angle) * 2 + up * 5 + 9, 37 + seed)) * 1.15
            colors.append(color.rgba(*((rock + (wet - rock) * 0.4) * shade for rock, wet in zip(ROCK, WET)), 1))
    for row in range(rows):
        for side in range(sides):
            a, b = row * sides + side, row * sides + (side + 1) % sides
            triangles += [a, a + sides, b, b, a + sides, b + sides]
    mesh.add(vertices, smooth_normals(vertices, triangles), colors, triangles)
    return mesh.build()


def _add_spike(mesh: MeshBuilder, rng: random.Random, foot: Vec3, height: float) -> None:
    radius, gray = height * rng.uniform(0.18, 0.26), rng.uniform(0.55, 0.72)
    outline = [(radius * (1 - up) ** 0.8 * (1 + 0.12 * sin(up * 17)), height * up - 0.05) for up in (0, 0.1, 0.2, 0.35, 0.5, 0.65, 0.8, 0.92, 1)]
    shape = lathe(outline, 10)
    mesh.add([foot + v for v in shape.vertices], list(shape.normals), [color.rgba(gray, gray * 0.96, gray * 0.9, 1)] * len(shape.vertices), list(shape.triangles))


def _add_pail(wood: MeshBuilder, soft: MeshBuilder, place: Vec3, size: float) -> None:
    """Made of staves with two hoops, and full of milk."""
    staves = 16
    for i in range(staves):
        angle, half = 2 * pi * (i + 0.5) / staves, pi / staves * 0.94
        shade = 0.82 + 0.25 * smooth_noise(i * 3.3, size * 40, 38)
        tint = color.rgba(*(part * shade * 1.12 for part in OLD_WOOD), 1)
        outward = Vec3(cos(angle), 0, sin(angle))
        corners = []
        for radius, height in ((0.33, 0.0), (0.42, 0.72), (0.375, 0.72), (0.345, 0.45)):
            corners += [place + Vec3(cos(angle + way * half) * radius, height, sin(angle + way * half) * radius) * size for way in (-1, 1)]
        for first, normal in ((0, outward), (2, Vec3(0, 1, 0)), (4, -outward)):
            wood.add(corners[first:first + 4], [normal] * 4, [tint] * 4, [0, 1, 2, 1, 3, 2])
    for height, radius in ((0.16, 0.355), (0.55, 0.405)):
        hoop = lathe([(radius, height - 0.03), (radius + 0.014, height - 0.02), (radius + 0.014, height + 0.02), (radius, height + 0.03)], 24)
        wood.add([place + v * size for v in hoop.vertices], list(hoop.normals), [color.rgba(0.26, 0.20, 0.15, 1)] * len(hoop.vertices), list(hoop.triangles))
    milk = lathe([(0.375, 0.60), (0.30, 0.607), (0, 0.607)], 24)
    soft.add([place + v * size for v in milk.vertices], [Vec3(0, 1, 0)] * len(milk.vertices), [color.rgba(*MILK, 1)] * len(milk.vertices), list(milk.triangles))


def _add_cheese(mesh: MeshBuilder, rng: random.Random, place: Vec3, size: float) -> None:
    tint = tuple(part * rng.uniform(0.92, 1.05) for part in rng.choice(CHEESE))
    wheel = lathe([(size * 0.9, 0), (size, 0.03), (size * 1.02, 0.09), (size, 0.15), (size * 0.92, 0.18), (size * 0.5, 0.185), (0, 0.185)], 22)
    mesh.add([place + v for v in wheel.vertices], list(wheel.normals), [color.rgba(*tint, 1)] * len(wheel.vertices), list(wheel.triangles))
