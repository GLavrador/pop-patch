from collections.abc import Callable

import httpx
import pytest

from pop_patch.steam.http import SteamClient

Handler = Callable[[httpx.Request], httpx.Response]


class FakeTime:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def fake_time() -> FakeTime:
    return FakeTime()


@pytest.fixture
def make_client(fake_time: FakeTime) -> Callable[..., SteamClient]:
    def build(handler: Handler, rate_per_second: float = 1.0, max_attempts: int = 3) -> SteamClient:
        return SteamClient(
            rate_per_second=rate_per_second,
            max_attempts=max_attempts,
            transport=httpx.MockTransport(handler),
            sleep=fake_time.sleep,
            clock=fake_time.clock,
        )

    return build
