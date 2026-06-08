"""
Simulated HTTP client that fails intermittently.

This module provides a fake HTTP request function that uses a configurable
failure schedule so retry logic can be tested deterministically.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Callable


class HttpError(Exception):
    """Raised when an HTTP request fails."""

    def __init__(self, status_code: int, message: str = ""):
        self.status_code = status_code
        self.message = message or f"HTTP {status_code}"
        super().__init__(self.message)


@dataclass
class HttpResponse:
    status_code: int
    body: str
    headers: dict[str, str]


class SimulatedEndpoint:
    """
    A fake endpoint that fails a set number of times before succeeding.

    Parameters
    ----------
    fail_count : int
        How many consecutive calls should fail before one succeeds.
    fail_status : int
        The HTTP status code to return on failure (default 503).
    success_body : str
        The response body on success.
    """

    def __init__(
        self,
        fail_count: int = 0,
        fail_status: int = 503,
        success_body: str = '{"ok": true}',
    ):
        self.fail_count = fail_count
        self.fail_status = fail_status
        self.success_body = success_body
        self._call_count = 0

    @property
    def call_count(self) -> int:
        return self._call_count

    def reset(self):
        self._call_count = 0

    def __call__(self) -> HttpResponse:
        self._call_count += 1
        if self._call_count <= self.fail_count:
            raise HttpError(self.fail_status, f"Simulated failure #{self._call_count}")
        return HttpResponse(
            status_code=200,
            body=self.success_body,
            headers={"content-type": "application/json"},
        )


def make_request(endpoint: SimulatedEndpoint) -> HttpResponse:
    """
    Execute a simulated HTTP request.

    Raises HttpError on failure.
    """
    return endpoint()


# ---------------------------------------------------------------------------
# Convenience factories for testing
# ---------------------------------------------------------------------------

def always_fails(status: int = 500) -> SimulatedEndpoint:
    """Endpoint that always fails (fail_count set very high)."""
    return SimulatedEndpoint(fail_count=999_999, fail_status=status)


def fails_then_succeeds(n: int, body: str = '{"ok": true}') -> SimulatedEndpoint:
    """Endpoint that fails *n* times, then succeeds."""
    return SimulatedEndpoint(fail_count=n, success_body=body)


def always_succeeds(body: str = '{"ok": true}') -> SimulatedEndpoint:
    """Endpoint that always succeeds immediately."""
    return SimulatedEndpoint(fail_count=0, success_body=body)
