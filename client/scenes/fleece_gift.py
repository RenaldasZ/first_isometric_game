"""Polyphemus throws his sheepskin to the player, who picks it up and puts it behind the belt."""
from ursina import Entity, Vec3, clamp, scene, time

from client.world.character import FEATHER_HIDDEN, FEATHER_TAKEN, GATHERED_AT, Character
from client.world.cleanup import destroy_all
from client.world.effects import STEP_DUST, Flying
from client.world.fleece import ROLL_THICK, make_roll
from client.world.sounds import sounds
from shared.quests import gather_time

LETS_GO_AT = 0.52  # seconds into the "take" movement: the arm is stretched toward the player
ARM_MOVES_FOR = 1.12
FLIES_FOR = 0.75
RISES = 0.9  # tiles over the straight way
IN_HIS_HAND = 1.5  # he is a giant, so the roll looks better a little bigger while it is there
LIES_FOR = 0.35  # seconds before the player bends down


class FleeceGift:
    def __init__(self) -> None:
        self.roll: Entity | None = None
        self.age: float | None = None  # seconds since he began to move his arm; None = he only holds it, or it is over
        self.is_taken = False  # the player has it
        self._start = Vec3(0, 0, 0)
        self._end: Vec3 | None = None
        self._picked_at: float | None = None

    @property
    def is_under_way(self) -> bool:
        return self.age is not None

    def show(self, giant: Character) -> None:
        """He has it in his hand."""
        if self.is_taken or self.age is not None:
            return
        if not self.roll:
            self.roll = make_roll(scene)
        self._put_in_hand(giant)

    def throw(self) -> None:
        if self.roll and self.age is None and not self.is_taken:
            self.age = 0.0

    def refresh(self, giant: Character, hero: Character) -> dict[str, float]:
        """Returns the movement of the giant, and how much of it is seen."""
        if self.age is None:
            return {}
        if self.age == 0:
            giant.body.play("take")
        self.age += time.dt
        arm = clamp(min(self.age, ARM_MOVES_FOR - self.age) / 0.2, 0, 1)
        if self.age < LETS_GO_AT:
            self._put_in_hand(giant)
        elif self._picked_at is None:
            self._fly(hero)
        else:
            self._pick_up(hero)
        return {"take": arm}

    def _put_in_hand(self, giant: Character) -> None:
        self._start = Vec3(*scene.getRelativePoint(giant.hand, (0, 0, 0)))
        self.roll.position = self._start
        self.roll.rotation = Vec3(0, giant.rotation_y, 0)
        self.roll.scale = IN_HIS_HAND

    def _fly(self, hero: Character) -> None:
        if self._end is None:  # exactly where the hand will take it
            self._end = Vec3(*scene.getRelativePoint(hero, GATHERED_AT))
            self._end.y = ROLL_THICK
            sounds.play("whoosh", self._start, loudness=0.5, pitch=0.7)
        before = (self.age - time.dt - LETS_GO_AT) / FLIES_FOR
        part = clamp((self.age - LETS_GO_AT) / FLIES_FOR, 0, 1)
        self.roll.position = self._start + (self._end - self._start) * part + Vec3(0, RISES * 4 * part * (1 - part), 0)
        self.roll.rotation = Vec3(360 * part, hero.rotation_y, 0)
        self.roll.scale = IN_HIS_HAND + (1 - IN_HIS_HAND) * part
        if before < 1 <= (self.age - LETS_GO_AT) / FLIES_FOR:
            Flying(STEP_DUST, self._end)
            sounds.play("fall", self._end, loudness=0.45, pitch=1.3)
        if self.age >= LETS_GO_AT + FLIES_FOR + LIES_FOR:
            self._picked_at = self.age
            hero.unit.pick_up_fleece()

    def _pick_up(self, hero: Character) -> None:
        since = hero.find_time
        is_over = self.age >= self._picked_at + gather_time(hero.unit.weapon)
        if self.roll and (since >= FEATHER_TAKEN or is_over):  # from now on the figure of the player shows it
            destroy_all(self.roll)
            self.roll = None
        if since >= FEATHER_HIDDEN or is_over:
            self.is_taken = True
        if is_over:
            self.age = None

    def forget(self) -> None:
        if self.roll:
            destroy_all(self.roll)
        self.__init__()
