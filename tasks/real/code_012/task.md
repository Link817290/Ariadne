# Task: Implement Retry with Exponential Backoff

## Objective
Implement the three stubbed functions in `retry.py`:
- `compute_delay` -- calculate the backoff delay for a given attempt
- `retry_call` -- execute a callable with retry logic
- `with_retry` -- decorator factory wrapping a function with retries

## Background
`http_client.py` provides a `SimulatedEndpoint` class that fails a
configurable number of times before succeeding.  The retry module should
be generic (not HTTP-specific), but the tests use the simulated endpoints.

## Requirements

### `compute_delay(config, attempt)`
- `attempt` is 0-indexed (0 = first retry, 1 = second retry, ...).
- Formula: `min(base_delay * backoff_factor ** attempt, max_delay) + uniform(0, jitter)`
- When jitter is 0 the delay is deterministic.

### `retry_call(func, config, *args, **kwargs)`
- Call `func(*args, **kwargs)`.
- On success, return the result.
- On a retryable exception (isinstance check against
  `config.retryable_exceptions`):
  - If retries remain, compute delay, sleep, and retry.
  - If retries exhausted, raise `MaxRetriesExceeded`.
- On a non-retryable exception, propagate immediately (do not catch it).
- Total calls = 1 (initial) + up to max_retries retries.

### `with_retry(...)` decorator factory
- Accept the same parameters as `RetryConfig`.
- Return a decorator that wraps the target function so that every call
  goes through `retry_call`.
- The decorated function should behave identically to calling
  `retry_call(original_func, config, *args, **kwargs)`.

## Steps (suggested)
1. Read `http_client.py` to understand `SimulatedEndpoint` and `HttpError`.
2. Read `retry.py` to understand `RetryConfig` and `MaxRetriesExceeded`.
3. Implement `compute_delay` using the formula above.
4. Implement `retry_call` with the retry loop.
5. Implement `with_retry` as a decorator factory delegating to `retry_call`.
6. Test manually with `fails_then_succeeds(3)` endpoint.
7. Run `validate.py` and ensure all tests pass.
8. Verify backoff timing is respected (the tests use a fake sleep).

## Validation
```
python validate.py
```
All tests should print PASS and exit 0.
