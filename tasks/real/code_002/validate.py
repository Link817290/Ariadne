"""Validator for code_002: JSON config merger."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from buggy import deep_merge, load_configs, validate_config

def validate():
    errors = []
    d = os.path.dirname(__file__)

    # Test deep_merge with lists
    r = deep_merge({"a": [1, 2]}, {"a": [3, 4]})
    if r["a"] != [1, 2, 3, 4]:
        errors.append(f"deep_merge lists: expected [1,2,3,4], got {r['a']}")

    # Test load_configs order
    merged = load_configs([os.path.join(d, "base.json"), os.path.join(d, "override.json")])
    if merged["app"]["version"] != "2.0":
        errors.append(f"version should be '2.0', got '{merged['app']['version']}'")
    if merged["app"]["name"] != "myapp":
        errors.append(f"name should be 'myapp', got '{merged['app'].get('name')}'")
    if merged["db"]["host"] != "prod-db.example.com":
        errors.append(f"db.host should be 'prod-db.example.com', got '{merged['db']['host']}'")
    if merged["db"]["port"] != 5432:
        errors.append(f"db.port should be 5432, got {merged['db'].get('port')}")
    if merged.get("app", {}).get("debug") != True:
        errors.append(f"app.debug should be True, got {merged.get('app', {}).get('debug')}")
    expected_features = ["auth", "logging", "metrics", "tracing"]
    if merged.get("features") != expected_features:
        errors.append(f"features should be {expected_features}, got {merged.get('features')}")

    # Test validate_config
    missing = validate_config(merged, ["app.name", "db.host", "db.password"])
    if missing != ["db.password"]:
        errors.append(f"missing keys should be ['db.password'], got {missing}")

    if errors:
        print("FAIL:", "; ".join(errors))
        return False
    print("PASS")
    return True

if __name__ == "__main__":
    sys.exit(0 if validate() else 1)
