"""Validator for code_003: CLI argument parser."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from buggy import parse_args, validate_args

def validate():
    errors = []

    # Basic parsing
    r = parse_args(["--input", "data.csv", "--output", "out.json", "--format", "json"])
    if r["input"] != "data.csv":
        errors.append(f"input should be 'data.csv', got '{r['input']}'")
    if r["output"] != "out.json":
        errors.append(f"output should be 'out.json', got '{r['output']}'")
    if r["format"] != "json":
        errors.append(f"format should be 'json', got '{r['format']}'")

    # Verbose flag
    r = parse_args(["--input", "x.csv", "--verbose"])
    if not r["verbose"]:
        errors.append("verbose should be True")

    # Limit parsing (this triggers the i+=2 bug)
    r = parse_args(["--input", "x.csv", "--limit", "100", "--verbose"])
    if r["limit"] != 100:
        errors.append(f"limit should be 100, got {r['limit']}")
    if not r["verbose"]:
        errors.append("verbose after limit should be True")

    # Limit validation: 0 should be invalid
    r = parse_args(["--input", "x.csv", "--limit", "0"])
    errs = validate_args(r)
    if not any("positive" in e for e in errs):
        errors.append(f"limit=0 should produce error, got {errs}")

    # Missing input
    r = parse_args(["--format", "json"])
    errs = validate_args(r)
    if not any("required" in e for e in errs):
        errors.append(f"missing input should produce error, got {errs}")

    # Help skips validation
    r = parse_args(["--help"])
    errs = validate_args(r)
    if errs:
        errors.append(f"--help should skip validation, got {errs}")

    if errors:
        print("FAIL:", "; ".join(errors))
        return False
    print("PASS")
    return True

if __name__ == "__main__":
    sys.exit(0 if validate() else 1)
