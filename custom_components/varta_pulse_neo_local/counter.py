"""Guard against implausible readings of a total energy counter."""

from __future__ import annotations

MAX_POWER_W = 10_000
CONFIRM_READINGS = 10


class CounterGuard:
    """Rejects readings that go backwards or imply more than MAX_POWER_W since the last one.

    The EMS reports 0 for a moment while it restarts, which the recorder would take as a meter
    reset. A new baseline is accepted once CONFIRM_READINGS plausible readings in a row follow
    it, for example after a service technician reset the counter.
    """

    def __init__(self) -> None:
        self.value: float | None = None
        self._time = 0.0
        self._pending: float | None = None
        self._pending_time = 0.0
        self._pending_count = 0

    @staticmethod
    def _plausible(old: float, old_time: float, new: float, now: float) -> bool:
        elapsed = max(now - old_time, 1.0)
        return 0 <= new - old <= MAX_POWER_W * elapsed / 3600

    def update(self, reading: float | None, now: float) -> float | None:
        """Return the value to report for a reading in Wh taken at monotonic time `now`."""
        if reading is None:
            return self.value
        if self.value is None or self._plausible(self.value, self._time, reading, now):
            self._accept(reading, now)
        elif self._pending is not None and self._plausible(
            self._pending, self._pending_time, reading, now
        ):
            self._pending, self._pending_time = reading, now
            self._pending_count += 1
            if self._pending_count >= CONFIRM_READINGS:
                self._accept(reading, now)
        else:
            self._pending, self._pending_time, self._pending_count = reading, now, 1
        return self.value

    def _accept(self, reading: float, now: float) -> None:
        self.value, self._time = reading, now
        self._pending = None
        self._pending_count = 0
