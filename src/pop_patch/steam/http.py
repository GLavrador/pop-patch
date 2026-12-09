import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any, Self

import httpx
from tenacity import (
    RetryCallState,
    Retrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

API_BASE = "https://api.steampowered.com"
STORE_BASE = "https://store.steampowered.com"
USER_AGENT = "pop-patch/0.1 (+https://github.com/GLavrador/pop-patch)"
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})

Params = Mapping[str, str | int]


class RetryableStatusError(Exception):
    def __init__(self, response: httpx.Response) -> None:
        super().__init__(f"HTTP {response.status_code} from {response.request.url.path}")
        self.response = response


class SteamClient:
    def __init__(
        self,
        rate_per_second: float = 1.0,
        max_attempts: int = 6,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.calls = 0
        self.throttled = 0
        self._interval = 1.0 / rate_per_second
        self._sleep = sleep
        self._clock = clock
        self._last_call: float | None = None
        self._retrying = Retrying(
            retry=retry_if_exception(_is_retryable),
            wait=_retry_wait,
            stop=stop_after_attempt(max_attempts),
            sleep=sleep,
            reraise=True,
        )
        self._http = httpx.Client(
            transport=transport,
            timeout=30.0,
            headers={"User-Agent": USER_AGENT},
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    def get_json(self, url: str, params: Params | None = None) -> Any:
        return self._retrying(self._get_once, url, params)

    def _get_once(self, url: str, params: Params | None) -> Any:
        self._pace()
        response = self._http.get(url, params=params)
        self.calls += 1
        if response.status_code == 429:
            self.throttled += 1
        if response.status_code in RETRY_STATUSES:
            raise RetryableStatusError(response)
        response.raise_for_status()
        return response.json()

    def _pace(self) -> None:
        if self._last_call is not None:
            wait = self._last_call + self._interval - self._clock()
            if wait > 0:
                self._sleep(wait)
        self._last_call = self._clock()


def _is_retryable(error: BaseException) -> bool:
    return isinstance(error, RetryableStatusError | httpx.TransportError)


_backoff = wait_exponential_jitter(multiplier=2, max=120)


def _retry_wait(state: RetryCallState) -> float:
    error = state.outcome.exception() if state.outcome else None
    if isinstance(error, RetryableStatusError):
        retry_after = retry_after_seconds(error.response)
        if retry_after is not None:
            return retry_after
    return _backoff(state)


def retry_after_seconds(response: httpx.Response) -> float | None:
    value = response.headers.get("Retry-After")
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return max(0.0, (moment - datetime.now(UTC)).total_seconds())
