"""The bull as seen by this client. It runs along a line like a boar, but gains speed and slows down, see shared/bull_leap.py."""
from client.core.beast_unit import BeastUnit
from shared.bull_leap import Run, body_of_bull
from shared.world import Tile

FEELS = 0.02  # seconds; so its speed is measured


class BullUnit(BeastUnit):
    def __init__(self, *args, **more) -> None:
        super().__init__(*args, **more)
        self.run: Run | None = None  # the last one

    @property
    def body(self) -> frozenset[Tile]:
        """The tiles that it takes, the same as on the server. Nobody has to walk around a running one."""
        return frozenset() if self.line else body_of_bull(self.tile)

    @property
    def runs_for(self) -> float:
        """Seconds since it started; less than 0 while it only gets ready."""
        return -self.starts_in

    def charge(self, end: Tile) -> None:
        self.run = Run(self.tile, end, self.kind)
        super().charge(end)

    def _run(self, _delta_time: float) -> None:
        run, seconds = self.run, self.runs_for
        done = run.done(seconds)
        self.position = run.place(done)
        self.tile = round(self.position[0]), round(self.position[1])
        self.pace = (run.done(seconds + FEELS) - done) / FEELS / self.charging.speed
        if seconds >= run.lasts:
            self.position = self.tile = self.line[1]
            self._stop_running()
