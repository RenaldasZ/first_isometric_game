"""Stops those who try one password after another."""
from collections import defaultdict

MOST = 10  # attempts from one address...
WITHIN = 300.0  # ...in so many seconds


class Attempts:
    def __init__(self) -> None:
        self._times: dict[str, list[float]] = defaultdict(list)

    def add(self, address: str, now: float) -> bool:
        """False if there were too many; then the new one does not count."""
        self._forget_old(now)
        if len(self._times[address]) >= MOST:
            return False
        self._times[address].append(now)
        return True

    def forgive(self, address: str) -> None:
        """The last attempt was a good one."""
        if self._times[address]:
            self._times[address].pop()

    def _forget_old(self, now: float) -> None:
        for address, times in list(self._times.items()):
            self._times[address] = [time for time in times if now - time < WITHIN]
            if not self._times[address]:
                del self._times[address]
