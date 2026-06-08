"""
Retry decorator with exponential backoff, max retries, and jitter.

STUB -- You must implement the functions / classes below.
"""

from __future__ import annotations
import time
import random
import functools
from typing import Any, Callable, Type


class MaxRetriesExceeded(Exception):
    """Raised when all retry attempts have been exhausted."""

    def __init__(self, attempts: int, last_exception: Exception):
        self.attempts = attempts
        self.last_exception = last_exception
        super().__init__(
            f"Failed after {attempts} attempts. Last error: {last_exception}"
        )


class RetryConfig:
    """
    Configuration for retry behaviour.

    Parameters
    ----------
    max_retries : int
        Maximum number of retry attempts (not counting the initial call).
        E.g., max_retries=3 means up to 4 total calls.
    base_delay : float
        Base delay in seconds for exponential backoff.
    max_delay : float
        Cap on the delay (in seconds) between retries.
    backoff_factor : float
        Multiplier applied to base_delay on each retry.
        delay_i = min(base_delay * backoff_factor ** i, max_delay)
    jitter : float
        Maximum random jitter added to each delay (uniform 0..jitter).
    retryable_exceptions : tuple of exception types
        Only these exception types (or subclasses) trigger a retry.
        All other exceptions propagate immediately.
    sleep_func : callable
        Function called to sleep (default time.sleep).  Override in tests
        to avoid real delays.
    """

    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 30.0,
        backoff_factor: float = 2.0,
        jitter: float = 0.0,
        retryable_exceptions: tuple[Type[Exception], ...] = (Exception,),
        sleep_func: Callable[[float], None] = time.sleep,
    ):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.backoff_factor = backoff_factor
        self.jitter = jitter
        self.retryable_exceptions = retryable_exceptions
        self.sleep_func = sleep_func


def compute_delay(config: RetryConfig, attempt: int) -> float:
    """
    Compute the delay before the given retry attempt (0-indexed).

    Formula:
        raw  = base_delay * backoff_factor ** attempt
        capped = min(raw, max_delay)
        final  = capped + uniform(0, jitter)

    Returns the final delay in seconds.
    """
    # TODO: implement
    raise NotImplementedError("compute_delay is not implemented")


def retry_call(func: Callable[..., Any], config: RetryConfig, *args, **kwargs) -> Any:
    """
    Call *func(*args, **kwargs)* with retry logic governed by *config*.

    Behaviour:
      1. Call func.  If it succeeds, return the result immediately.
      2. If it raises a retryable exception and retries remain:
         a. Compute delay for this retry attempt.
         b. Sleep for that delay (using config.sleep_func).
         c. Retry the call.
      3. If it raises a non-retryable exception, propagate immediately.
      4. If all retries are exhausted, raise MaxRetriesExceeded with the
         total number of attempts and the last exception.

    Returns whatever func returns on success.
    """
    # TODO: implement
    raise NotImplementedError("retry_call is not implemented")


def with_retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    backoff_factor: float = 2.0,
    jitter: float = 0.0,
    retryable_exceptions: tuple[Type[Exception], ...] = (Exception,),
    sleep_func: Callable[[float], None] = time.sleep,
) -> Callable:
    """
    Decorator factory that wraps a function with retry logic.

    Usage:
        @with_retry(max_retries=5, base_delay=0.5)
        def flaky_operation():
            ...

    The decorated function, when called, should internally create a
    RetryConfig from the parameters and delegate to retry_call.
    """
    # TODO: implement
    raise NotImplementedError("with_retry is not implemented")
