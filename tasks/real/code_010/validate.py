"""Validation tests for the unified config parser."""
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


# ---------------------------------------------------------------------------
# Test 1: detect_format identifies YAML
# ---------------------------------------------------------------------------
print("Test 1: detect_format identifies YAML")
try:
    from unified_parser import detect_format

    yaml_text = """\
app_name: MyApp
version: 1.0

database:
    host: localhost
    port: 5432
"""
    fmt = detect_format(yaml_text)
    check("returns 'yaml' for YAML-like input", fmt == "yaml", f"got {fmt!r}")
except Exception as e:
    check("detect_format YAML", False, str(e))

# ---------------------------------------------------------------------------
# Test 2: detect_format identifies INI
# ---------------------------------------------------------------------------
print("Test 2: detect_format identifies INI")
try:
    ini_text = """\
app_name=MyApp
version=1.0

[database]
host=localhost
port=5432
"""
    fmt = detect_format(ini_text)
    check("returns 'ini' for INI-like input", fmt == "ini", f"got {fmt!r}")
except Exception as e:
    check("detect_format INI", False, str(e))

# ---------------------------------------------------------------------------
# Test 3: detect_format raises on empty / ambiguous input
# ---------------------------------------------------------------------------
print("Test 3: detect_format raises on empty input")
try:
    from unified_parser import ConfigFormatError

    try:
        detect_format("")
        check("raises ConfigFormatError for empty", False, "no exception raised")
    except ConfigFormatError:
        check("raises ConfigFormatError for empty", True)
    except Exception as e:
        check("raises ConfigFormatError for empty", False, f"wrong exception: {e!r}")
except Exception as e:
    check("import ConfigFormatError", False, str(e))

# ---------------------------------------------------------------------------
# Test 4: normalize YAML output
# ---------------------------------------------------------------------------
print("Test 4: normalize YAML parser output")
try:
    from unified_parser import normalize

    yaml_config = {
        "app_name": "MyApp",
        "version": "1.0",
        "database": {"host": "localhost", "port": "5432"},
    }
    norm = normalize(yaml_config, "yaml")
    check(
        "globals extracted",
        norm.get("globals") == {"app_name": "MyApp", "version": "1.0"},
        f"got {norm.get('globals')!r}",
    )
    check(
        "sections extracted",
        norm.get("sections", {}).get("database") == {"host": "localhost", "port": "5432"},
        f"got {norm.get('sections', {}).get('database')!r}",
    )
except Exception as e:
    check("normalize YAML", False, str(e))

# ---------------------------------------------------------------------------
# Test 5: normalize INI output
# ---------------------------------------------------------------------------
print("Test 5: normalize INI parser output")
try:
    ini_config = {
        "__global__": {"app_name": "MyApp", "version": "1.0"},
        "database": {"host": "localhost", "port": "5432"},
    }
    norm = normalize(ini_config, "ini")
    check(
        "globals from __global__",
        norm.get("globals") == {"app_name": "MyApp", "version": "1.0"},
        f"got {norm.get('globals')!r}",
    )
    check(
        "sections exclude __global__",
        "__global__" not in norm.get("sections", {}),
    )
    check(
        "database section present",
        norm.get("sections", {}).get("database") == {"host": "localhost", "port": "5432"},
    )
except Exception as e:
    check("normalize INI", False, str(e))

# ---------------------------------------------------------------------------
# Test 6: parse_config end-to-end with YAML text
# ---------------------------------------------------------------------------
print("Test 6: parse_config with YAML text")
try:
    from unified_parser import parse_config

    yaml_text = """\
app_name: TestApp
debug: true

server:
    host: 0.0.0.0
    port: 8080
"""
    result = parse_config(yaml_text)
    check("has globals", "globals" in result)
    check("has sections", "sections" in result)
    check(
        "globals correct",
        result["globals"].get("app_name") == "TestApp"
        and result["globals"].get("debug") == "true",
        f"got {result['globals']!r}",
    )
    check(
        "server section correct",
        result["sections"].get("server") == {"host": "0.0.0.0", "port": "8080"},
        f"got {result['sections'].get('server')!r}",
    )
except Exception as e:
    check("parse_config YAML", False, str(e))

# ---------------------------------------------------------------------------
# Test 7: parse_config end-to-end with INI text
# ---------------------------------------------------------------------------
print("Test 7: parse_config with INI text")
try:
    ini_text = """\
app_name=TestApp
debug=true

[server]
host=0.0.0.0
port=8080
"""
    result = parse_config(ini_text)
    check(
        "globals correct",
        result["globals"].get("app_name") == "TestApp"
        and result["globals"].get("debug") == "true",
        f"got {result['globals']!r}",
    )
    check(
        "server section correct",
        result["sections"].get("server") == {"host": "0.0.0.0", "port": "8080"},
        f"got {result['sections'].get('server')!r}",
    )
except Exception as e:
    check("parse_config INI", False, str(e))

# ---------------------------------------------------------------------------
# Test 8: parse_config_file with sample files
# ---------------------------------------------------------------------------
print("Test 8: parse_config_file with sample.yaml and sample.ini")
try:
    from unified_parser import parse_config_file

    here = os.path.dirname(__file__)
    yaml_result = parse_config_file(os.path.join(here, "sample.yaml"))
    ini_result = parse_config_file(os.path.join(here, "sample.ini"))

    # Both files encode the same logical config -- normalized forms must match
    check(
        "sample.yaml globals match sample.ini globals",
        yaml_result["globals"] == ini_result["globals"],
        f"yaml={yaml_result['globals']!r}  ini={ini_result['globals']!r}",
    )
    check(
        "sample.yaml sections match sample.ini sections",
        yaml_result["sections"] == ini_result["sections"],
        f"yaml sections={set(yaml_result['sections'])}  ini sections={set(ini_result['sections'])}",
    )
except Exception as e:
    check("parse_config_file", False, str(e))

# ---------------------------------------------------------------------------
# Test 9: merge_configs
# ---------------------------------------------------------------------------
print("Test 9: merge_configs")
try:
    from unified_parser import merge_configs

    c1 = {
        "globals": {"app": "A", "x": "1"},
        "sections": {
            "db": {"host": "old", "port": "1111"},
            "only_in_c1": {"a": "b"},
        },
    }
    c2 = {
        "globals": {"app": "B", "y": "2"},
        "sections": {
            "db": {"host": "new", "name": "mydb"},
            "only_in_c2": {"c": "d"},
        },
    }
    merged = merge_configs(c1, c2)
    check(
        "globals merged (later overrides)",
        merged["globals"] == {"app": "B", "x": "1", "y": "2"},
        f"got {merged['globals']!r}",
    )
    check(
        "db section merged",
        merged["sections"]["db"] == {"host": "new", "port": "1111", "name": "mydb"},
        f"got {merged['sections']['db']!r}",
    )
    check(
        "only_in_c1 preserved",
        merged["sections"].get("only_in_c1") == {"a": "b"},
    )
    check(
        "only_in_c2 preserved",
        merged["sections"].get("only_in_c2") == {"c": "d"},
    )
except Exception as e:
    check("merge_configs", False, str(e))

# ---------------------------------------------------------------------------
# Test 10: merge three configs
# ---------------------------------------------------------------------------
print("Test 10: merge three configs")
try:
    c3 = {
        "globals": {"app": "C"},
        "sections": {"db": {"host": "final"}},
    }
    merged3 = merge_configs(c1, c2, c3)
    check(
        "triple merge globals",
        merged3["globals"]["app"] == "C"
        and merged3["globals"]["x"] == "1"
        and merged3["globals"]["y"] == "2",
        f"got {merged3['globals']!r}",
    )
    check(
        "triple merge db.host",
        merged3["sections"]["db"]["host"] == "final",
        f"got {merged3['sections']['db']!r}",
    )
except Exception as e:
    check("merge three configs", False, str(e))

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
