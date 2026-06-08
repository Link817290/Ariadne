"""Validation tests for the retry module."""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

passed = 0
failed = 0


def check(name: str, condition: bool, detail: str = ""):
    global passed, failed
    if condition:
        print(f"  PASS: {name}")
        passed += 1
    else:
        msg = f"  FAIL: {name}"
        if detail:
            msg += f" -- {detail}"
        print(msg)
        failed += 1


# We use a fake sleep that records delays instead of actually sleeping.
recorded_delays: list[float] = []


def fake_sleep(seconds: float):
    recorded_delays.append(seconds)


# ---------------------------------------------------------------------------
# Test 1: compute_delay with no jitter
# ---------------------------------------------------------------------------
print("Test 1: compute_delay (no jitter)")
try:
    from retry import compute_delay, RetryConfig
    import random

    random.seed(42)  # deterministic

    cfg = RetryConfig(base_delay=1.0, backoff_factor=2.0, max_delay=30.0, jitter=0.0)
    d0 = compute_delay(cfg, 0)
    d1 = compute_delay(cfg, 1)
    d2 = compute_delay(cfg, 2)
    d3 = compute_delay(cfg, 3)

    check("attempt 0 -> 1.0", abs(d0 - 1.0) < 1e-9, f"got {d0}")
    check("attempt 1 -> 2.0", abs(d1 - 2.0) < 1e-9, f"got {d1}")
    check("attempt 2 -> 4.0", abs(d2 - 4.0) < 1e-9, f"got {d2}")
    check("attempt 3 -> 8.0", abs(d3 - 8.0) < 1e-9, f"got {d3}")
except Exception as e:
    check("compute_delay no jitter", False, str(e))

# ---------------------------------------------------------------------------
# Test 2: compute_delay respects max_delay
# ---------------------------------------------------------------------------
print("Test 2: compute_delay respects max_delay")
try:
    cfg = RetryConfig(base_delay=1.0, backoff_factor=2.0, max_delay=5.0, jitter=0.0)
    d4 = compute_delay(cfg, 4)  # 1*2^4 = 16 -> capped at 5
    check("capped at max_delay=5", abs(d4 - 5.0) < 1e-9, f"got {d4}")
except Exception as e:
    check("compute_delay max_delay", False, str(e))

# ---------------------------------------------------------------------------
# Test 3: compute_delay with jitter
# ---------------------------------------------------------------------------
print("Test 3: compute_delay with jitter")
try:
    random.seed(0)
    cfg = RetryConfig(base_delay=1.0, backoff_factor=2.0, max_delay=30.0, jitter=0.5)
    delays = [compute_delay(cfg, 0) for _ in range(20)]
    # All should be in [1.0, 1.5]
    all_in_range = all(1.0 <= d <= 1.5 + 1e-9 for d in delays)
    some_variation = max(delays) - min(delays) > 0.01
    check("jitter keeps delay in [base, base+jitter]", all_in_range, f"range=[{min(delays):.4f}, {max(delays):.4f}]")
    check("jitter adds variation", some_variation, f"range=[{min(delays):.4f}, {max(delays):.4f}]")
except Exception as e:
    check("compute_delay jitter", False, str(e))

# ---------------------------------------------------------------------------
# Test 4: retry_call succeeds immediately
# ---------------------------------------------------------------------------
print("Test 4: retry_call succeeds immediately")
try:
    from retry import retry_call
    from http_client import always_succeeds, HttpError

    recorded_delays.clear()
    ep = always_succeeds('{"status": "ok"}')
    cfg = RetryConfig(max_retries=3, sleep_func=fake_sleep, retryable_exceptions=(HttpError,))
    result = retry_call(ep, cfg)
    check("returns response", result.status_code == 200, f"got {result.status_code}")
    check("no retries needed", ep.call_count == 1, f"calls={ep.call_count}")
    check("no sleeps", len(recorded_delays) == 0, f"sleeps={recorded_delays}")
except Exception as e:
    check("retry_call immediate success", False, str(e))

# ---------------------------------------------------------------------------
# Test 5: retry_call succeeds after retries
# ---------------------------------------------------------------------------
print("Test 5: retry_call succeeds after retries")
try:
    from http_client import fails_then_succeeds

    recorded_delays.clear()
    ep = fails_then_succeeds(3)  # fails 3 times, succeeds on 4th
    cfg = RetryConfig(
        max_retries=5,
        base_delay=1.0,
        backoff_factor=2.0,
        jitter=0.0,
        sleep_func=fake_sleep,
        retryable_exceptions=(HttpError,),
    )
    result = retry_call(ep, cfg)
    check("succeeds on 4th call", result.status_code == 200)
    check("total calls = 4", ep.call_count == 4, f"calls={ep.call_count}")
    check("3 sleeps recorded", len(recorded_delays) == 3, f"sleeps={recorded_delays}")
    check(
        "delays are 1.0, 2.0, 4.0",
        recorded_delays == [1.0, 2.0, 4.0],
        f"got {recorded_delays}",
    )
except Exception as e:
    check("retry_call after retries", False, str(e))

# ---------------------------------------------------------------------------
# Test 6: retry_call exhausts retries -> MaxRetriesExceeded
# ---------------------------------------------------------------------------
print("Test 6: retry_call exhausts retries")
try:
    from retry import MaxRetriesExceeded
    from http_client import always_fails

    recorded_delays.clear()
    ep = always_fails(503)
    cfg = RetryConfig(
        max_retries=3,
        base_delay=0.5,
        backoff_factor=2.0,
        jitter=0.0,
        sleep_func=fake_sleep,
        retryable_exceptions=(HttpError,),
    )
    try:
        retry_call(ep, cfg)
        check("raises MaxRetriesExceeded", False, "no exception raised")
    except MaxRetriesExceeded as exc:
        check("raises MaxRetriesExceeded", True)
        check("attempts = 4", exc.attempts == 4, f"got {exc.attempts}")
        check("last_exception is HttpError", isinstance(exc.last_exception, HttpError))
    check("total calls = 4", ep.call_count == 4, f"calls={ep.call_count}")
    check("3 sleeps", len(recorded_delays) == 3, f"sleeps={recorded_delays}")
    check(
        "delays are 0.5, 1.0, 2.0",
        recorded_delays == [0.5, 1.0, 2.0],
        f"got {recorded_delays}",
    )
except Exception as e:
    check("retry_call exhausted", False, str(e))

# ---------------------------------------------------------------------------
# Test 7: non-retryable exceptions propagate immediately
# ---------------------------------------------------------------------------
print("Test 7: non-retryable exceptions propagate")
try:
    recorded_delays.clear()
    _counter = [0]

    def bad_func():
        _counter[0] += 1
        raise ValueError("not retryable")

    cfg = RetryConfig(
        max_retries=5,
        sleep_func=fake_sleep,
        retryable_exceptions=(HttpError,),  # ValueError is NOT retryable
    )
    try:
        retry_call(bad_func, cfg)
        check("ValueError propagates", False, "no exception raised")
    except ValueError:
        check("ValueError propagates", True)
    except MaxRetriesExceeded:
        check("ValueError propagates", False, "got MaxRetriesExceeded instead")

    check("only 1 call made", _counter[0] == 1, f"calls={_counter[0]}")
    check("no sleeps", len(recorded_delays) == 0, f"sleeps={recorded_delays}")
except Exception as e:
    check("non-retryable propagation", False, str(e))

# ---------------------------------------------------------------------------
# Test 8: with_retry decorator
# ---------------------------------------------------------------------------
print("Test 8: with_retry decorator")
try:
    from retry import with_retry

    recorded_delays.clear()
    _attempt = [0]

    @with_retry(
        max_retries=4,
        base_delay=1.0,
        backoff_factor=2.0,
        jitter=0.0,
        retryable_exceptions=(HttpError,),
        sleep_func=fake_sleep,
    )
    def flaky_endpoint():
        _attempt[0] += 1
        if _attempt[0] <= 2:
            raise HttpError(503, "still failing")
        return HttpResponse(200, "ok", {})

    from http_client import HttpResponse
    result = flaky_endpoint()
    check("decorator: succeeds on 3rd call", _attempt[0] == 3, f"attempts={_attempt[0]}")
    check("decorator: 2 sleeps", len(recorded_delays) == 2, f"sleeps={recorded_delays}")
    check("decorator: returns result", result.status_code == 200)
except Exception as e:
    check("with_retry decorator", False, str(e))

# ---------------------------------------------------------------------------
# Test 9: with_retry passes args and kwargs
# ---------------------------------------------------------------------------
print("Test 9: with_retry passes args/kwargs")
try:
    recorded_delays.clear()
    call_log = []

    @with_retry(
        max_retries=2,
        base_delay=0.1,
        jitter=0.0,
        retryable_exceptions=(RuntimeError,),
        sleep_func=fake_sleep,
    )
    def add(a, b, prefix=""):
        call_log.append((a, b, prefix))
        if len(call_log) == 1:
            raise RuntimeError("first call fails")
        return f"{prefix}{a + b}"

    result = add(3, 4, prefix="sum=")
    check("args passed correctly", result == "sum=7", f"got {result!r}")
    check("kwargs passed correctly", call_log[-1] == (3, 4, "sum="), f"log={call_log}")
except Exception as e:
    check("with_retry args/kwargs", False, str(e))

# ---------------------------------------------------------------------------
# Test 10: max_retries=0 means no retries (single attempt)
# ---------------------------------------------------------------------------
print("Test 10: max_retries=0 means no retries")
try:
    recorded_delays.clear()
    ep = fails_then_succeeds(1)
    cfg = RetryConfig(
        max_retries=0,
        sleep_func=fake_sleep,
        retryable_exceptions=(HttpError,),
    )
    try:
        retry_call(ep, cfg)
        check("raises with max_retries=0 on failure", False, "no exception")
    except MaxRetriesExceeded as exc:
        check("raises MaxRetriesExceeded", True)
        check("attempts = 1", exc.attempts == 1, f"got {exc.attempts}")
    check("only 1 call", ep.call_count == 1, f"calls={ep.call_count}")
    check("no sleeps", len(recorded_delays) == 0, f"sleeps={recorded_delays}")
except Exception as e:
    check("max_retries=0", False, str(e))

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
print()
total = passed + failed
print(f"Results: {passed}/{total} passed, {failed}/{total} failed")
if failed:
    print("FAIL")
    sys.exit(1)
else:
    print("PASS")
    sys.exit(0)
