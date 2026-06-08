import sys, os; sys.path.insert(0, os.path.dirname(__file__))

import tomllib
from pathlib import Path


# Expected values parsed from the YAML
EXPECTED = {
    "app": {
        "name": "DataPipeline",
        "version": "3.2.1",
        "debug": False,
        "max_workers": 8,
        "log_level": "info",
    },
    "database": {
        "host": "db.production.internal",
        "port": 5432,
        "name": "pipeline_prod",
        "username": "app_user",
        "password": "s3cur3_p@ssw0rd",
        "pool": {
            "min_connections": 5,
            "max_connections": 50,
            "idle_timeout_seconds": 300,
        },
        "ssl": True,
        "ssl_mode": "verify-full",
    },
    "cache": {
        "backend": "redis",
        "host": "redis.production.internal",
        "port": 6379,
        "db": 0,
        "ttl_seconds": 3600,
        "key_prefix": "dp_v3",
        "max_memory_mb": 512,
    },
    "server": {
        "host": "0.0.0.0",
        "port": 8080,
        "request_timeout_seconds": 30,
        "max_request_size_mb": 10,
        "cors": {
            "enabled": True,
            "allowed_origins": [
                "https://app.example.com",
                "https://admin.example.com",
                "https://staging.example.com",
            ],
            "allowed_methods": ["GET", "POST", "PUT", "DELETE"],
        },
        "rate_limit": {
            "enabled": True,
            "requests_per_minute": 100,
            "burst_size": 20,
        },
    },
    "monitoring": {
        "enabled": True,
        "metrics_port": 9090,
        "health_check_path": "/health",
        "alert_channels": ["slack", "pagerduty", "email"],
        "thresholds": {
            "cpu_percent": 85,
            "memory_percent": 90,
            "disk_percent": 80,
            "error_rate": 0.05,
            "latency_p99_ms": 500,
        },
    },
    "features": {
        "dark_mode": True,
        "beta_dashboard": False,
        "new_export_engine": True,
        "audit_logging": True,
        "two_factor_auth": False,
    },
}


def compare_values(expected, actual, path=""):
    """Recursively compare expected and actual values. Returns error message or None."""
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return f"at '{path}': expected dict, got {type(actual).__name__}"
        for key in expected:
            if key not in actual:
                return f"at '{path}': missing key '{key}'"
            err = compare_values(expected[key], actual[key], f"{path}.{key}" if path else key)
            if err:
                return err
        return None
    elif isinstance(expected, list):
        if not isinstance(actual, list):
            return f"at '{path}': expected list, got {type(actual).__name__}"
        if len(expected) != len(actual):
            return f"at '{path}': expected list length {len(expected)}, got {len(actual)}"
        for i, (e, a) in enumerate(zip(expected, actual)):
            err = compare_values(e, a, f"{path}[{i}]")
            if err:
                return err
        return None
    elif isinstance(expected, float):
        if not isinstance(actual, (int, float)):
            return f"at '{path}': expected float, got {type(actual).__name__}"
        if abs(expected - actual) > 1e-9:
            return f"at '{path}': expected {expected}, got {actual}"
        return None
    elif isinstance(expected, bool):
        if actual is not expected:
            return f"at '{path}': expected {expected}, got {actual}"
        return None
    elif isinstance(expected, int):
        if not isinstance(actual, int) or isinstance(actual, bool):
            return f"at '{path}': expected int, got {type(actual).__name__}"
        if expected != actual:
            return f"at '{path}': expected {expected}, got {actual}"
        return None
    elif isinstance(expected, str):
        if not isinstance(actual, str):
            return f"at '{path}': expected str, got {type(actual).__name__}"
        if expected != actual:
            return f"at '{path}': expected '{expected}', got '{actual}'"
        return None
    else:
        if expected != actual:
            return f"at '{path}': expected {expected!r}, got {actual!r}"
        return None


def validate():
    task_dir = Path(os.path.dirname(__file__))
    toml_path = task_dir / "config.toml"
    yaml_path = task_dir / "config.yaml"

    # Step 1: Check files exist
    if not toml_path.is_file():
        return "FAIL: config.toml does not exist"
    if not yaml_path.is_file():
        return "FAIL: config.yaml does not exist"

    # Step 2: Parse TOML
    try:
        with open(toml_path, "rb") as f:
            toml_data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        return f"FAIL: config.toml is not valid TOML: {e}"

    # Step 3: Compare all values
    err = compare_values(EXPECTED, toml_data)
    if err:
        return f"FAIL: value mismatch {err}"

    # Step 4: Check TOML file contains comments
    toml_text = toml_path.read_text(encoding="utf-8")
    comment_lines = [line for line in toml_text.split("\n") if line.strip().startswith("#")]
    if len(comment_lines) < 5:
        return f"FAIL: TOML file should contain comments from YAML, found only {len(comment_lines)}"

    # Step 5: Check TOML has section headers
    section_headers = [line.strip() for line in toml_text.split("\n") if line.strip().startswith("[")]
    if len(section_headers) < 6:
        return f"FAIL: TOML file should have at least 6 section headers, found {len(section_headers)}"

    # Step 6: Check expected top-level sections exist
    for section in ["app", "database", "cache", "server", "monitoring", "features"]:
        found = False
        for header in section_headers:
            cleaned = header.strip("[]").strip()
            if cleaned == section or cleaned.startswith(section + "."):
                found = True
                break
        if not found:
            return f"FAIL: missing TOML section for '{section}'"

    # Step 7: Verify no extra top-level keys
    for key in toml_data:
        if key not in EXPECTED:
            return f"FAIL: unexpected top-level key '{key}' in TOML"

    # Step 8: Check key count matches
    def count_leaves(d):
        count = 0
        for v in d.values():
            if isinstance(v, dict):
                count += count_leaves(v)
            else:
                count += 1
        return count

    expected_count = count_leaves(EXPECTED)
    actual_count = count_leaves(toml_data)
    if expected_count != actual_count:
        return f"FAIL: expected {expected_count} leaf values, found {actual_count}"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
