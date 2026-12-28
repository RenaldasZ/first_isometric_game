"""Two short swords, one for each hand."""
from ursina import Entity, Vec3, clamp, time

from client.world.directions import rotation_along, turn_toward
from client.world.weapons import make_sword

SIDES = (1, -1)  # the right one and the left one; to the right is +x
FALLS_AT = 0.62  # tiles to each side of a dying player
GRAVITY = 9  # tiles per second squared
THICK = 0.02


class Swords(Entity):
    def __init__(self, parent: Entity) -> None:
        super().__init__(parent=parent)
        self.pair = tuple(make_sword(self) for _ in SIDES)
        self._falling: list[tuple[Vec3, Vec3]] = []  # from where each one falls, and where it pointed
        self._fall_time = 0.0

    def hold(self, hands) -> None:
        """They belong to the hands now, so they move exactly together with them."""
        for sword, hand in zip(self.pair, hands):
            if sword.getParent() != hand:
                sword.reparentTo(hand)
                sword.setPosHpr(0, 0, 0, 0, 0, 0)
                sword.setScale(self, 1)

    def let_go(self, *swords: Entity) -> None:
        """They stay where they are now. Without names both of them."""
        for sword in swords or self.pair:
            if sword.getParent() != self:
                sword.wrtReparentTo(self)

    def leave_left(self) -> None:
        """It stands in the ground, because the left hand is needed for something else."""
        self.let_go(self.pair[1])

    def rise(self, place: Vec3) -> None:
        """Out of the ground, before the hands take them. place: of the right one."""
        self.let_go()
        for sword, side in zip(self.pair, SIDES):
            sword.position = Vec3(place.x * side, place.y, place.z)
            sword.rotation = (0, 0, 0)

    def fall(self, has_fallen: bool) -> None:
        """Out of the hands of someone who dies. has_fallen: long ago."""
        if not self._falling:
            self.let_go()
            for sword in self.pair:
                self._falling.append((sword.position, Vec3(*self.getRelativeVector(sword, (0, 1, 0))).normalized()))
            self._fall_time = 99.0 if has_fallen else 0.0
        self._fall_time += time.dt
        for sword, side, (start, way) in zip(self.pair, SIDES, self._falling):
            height = max(THICK, start.y - GRAVITY / 2 * self._fall_time ** 2)
            part = clamp((start.y - height) / max(start.y - THICK, 0.01), 0, 1)
            lies = Vec3(side * 0.55, 0, 0.85).normalized()
            sword.position = Vec3(start.x + (side * FALLS_AT - start.x) * part, height, start.z)
            sword.rotation = rotation_along(turn_toward(way, lies, 180 * part))
