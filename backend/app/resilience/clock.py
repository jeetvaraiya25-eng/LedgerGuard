"""Injectable clock and sleeper. Tests advance time without waiting."""

import time


class SystemClock:
    def now(self) -> float:
        return time.monotonic()


class ManualClock:
    def __init__(self, start: float = 0.0) -> None:
        self.current = start

    def now(self) -> float:
        return self.current

    def advance(self, seconds: float) -> None:
        self.current += seconds


class SystemSleeper:
    def sleep(self, seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds)


class RecordingSleeper:
    def __init__(self, clock: ManualClock | None = None) -> None:
        self.delays: list[float] = []
        self.clock = clock

    def sleep(self, seconds: float) -> None:
        self.delays.append(seconds)
        if self.clock is not None and seconds > 0:
            self.clock.advance(seconds)
