"""The 3D figure of Lycaon: a wolf that howls before he comes, stands up like a man, and does not die."""
from math import atan2, degrees

from ursina import Vec3, clamp, color, time

from client.config import LYCAON_MODEL
from client.core.beast_unit import BeastUnit
from client.world.cleanup import destroy_all, set_enabled
from client.world.effects import DRY_DIRT, DUST_OF_BLOW, STONES, DangerCircle, Flying, Wave
from client.world.sounds import sounds
from client.world.wolf import HURT_TIME, MODEL_FPS, Wolf
from shared.units import SLAM_DELAY, SLAM_REACH

HOWLS_FOR = 7.5  # seconds he sits and howls when he comes
PAWS_LAND = 1.62  # seconds from the start of the movement "rear"; the first part of it is left out, see SLAM_DELAY
REAR_ENDS = 2.20
FORWARD_PAWS = 0.55  # tiles from the middle of him
FLINCHES_EVERY = 2.5  # seconds; many quick blows do not stop such a big one
TURNS_FOR = 1.2  # seconds; beaten, he turns while he sinks to the ground
HEAD_TURNS = 60  # degrees to his left, at the end of the movement "yield"
DEPTH = (1, 1)  # from the den on the map: where the forest is the deepest


class Lycaon(Wolf):
    model_file = LYCAON_MODEL
    size = 1.65
    height = 1.8
    half_width = 1.0
    body_lands = 1.25
    has_small_bar = False  # the long one at the top of the screen is enough
    once = (*Wolf.once, "rear", "yield")
    falls = "yield"
    voice = 0.72

    def __init__(self, unit: BeastUnit, ring_color: str) -> None:
        super().__init__(unit, ring_color)
        self.circle = DangerCircle(SLAM_REACH)
        self.slam_time = self.call_time = 99.0  # seconds since each of them started
        self.flinches_at = 0.0  # when the next blow may make him flinch
        self.flinches_until = 0.0
        self.has_stomped = False
        self.seen = *self.seen[:5], 0  # he may have started to howl before he was drawn

    def remove(self) -> None:
        destroy_all(self.circle)
        super().remove()

    def takes_stomp(self) -> bool:
        """Has he just fallen on his front paws? Each time it is True only once."""
        was, self.has_stomped = self.has_stomped, False
        return was

    @property
    def is_slamming(self) -> bool:
        return self.unit.is_alive and self.slam_time < SLAM_DELAY

    # --- What has happened ---

    def _counts(self) -> tuple[int, ...]:
        return *super()._counts(), self.unit.slams_made, self.unit.calls_made

    def _notice_moves(self, before: tuple[int, ...]) -> None:
        super()._notice_moves(before)
        self.call_time += time.dt
        if self.seen[5] != before[5]:
            self.call_time = 0.0
            self._howl()
        self._slam(is_new=self.seen[4] != before[4])

    def _forget_moves(self) -> None:
        super()._forget_moves()
        self.slam_time = self.call_time = 99.0

    def _slam(self, is_new: bool) -> None:
        was, self.slam_time = self.slam_time, self.slam_time + time.dt
        if is_new:
            was = self.slam_time = 0.0
            self.body.play("rear", fromFrame=round((PAWS_LAND - SLAM_DELAY) * MODEL_FPS))
            sounds.play("growl", self.position, loudness=1.2, pitch=self.voice)
        if self.is_slamming:
            self.circle.show(self.position, self.slam_time / SLAM_DELAY)
        else:
            set_enabled(self.circle, False)
        if was < SLAM_DELAY <= self.slam_time and self.unit.is_alive:
            self.has_stomped = True
            place = self._place(FORWARD_PAWS)
            for burst in (DUST_OF_BLOW, STONES, DRY_DIRT):
                Flying(burst, place)
            Wave(self.position + Vec3(0, 0.05, 0), SLAM_REACH * 1.5, 0.5, color.rgb(1, 0.93, 0.78), 0.6)
            sounds.play("fall", place, loudness=1.6, pitch=0.85)
            sounds.play("boom", place, loudness=0.6, pitch=1.2)

    def _cry(self) -> None:
        now = time.monotonic()
        if not self.unit.is_alive:
            sounds.play("yelp", self.position, pitch=0.6)
        elif now >= self.flinches_at:
            self.flinches_at, self.flinches_until = now + FLINCHES_EVERY, now + HURT_TIME
            sounds.play("growl", self.position, loudness=0.7, pitch=self.voice * 1.15)

    # --- Movements ---

    @property
    def _is_flinching(self) -> bool:
        return time.monotonic() < self.flinches_until

    def _choose_movement(self) -> str:
        if self.unit.is_alive:
            if self.slam_time < SLAM_DELAY + REAR_ENDS - PAWS_LAND:
                return "rear"
            if self.call_time < HOWLS_FOR and not self.unit.is_moving:
                return "howl"
        return super()._choose_movement()

    def _live(self) -> None:
        super()._live()
        if self.unit.is_moving:
            self.call_time = 99.0
        if not self.unit.is_alive and self.dead_time < TURNS_FOR:
            wanted = degrees(atan2(DEPTH[0], -DEPTH[1])) + HEAD_TURNS
            turn = (wanted - self.rotation_y + 180) % 360 - 180
            self.rotation_y += turn * clamp(time.dt / max(TURNS_FOR - self.dead_time, time.dt), 0, 1)
