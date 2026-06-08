"""Validator for code_001: CSV parser bug fixes."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from buggy import parse_csv, filter_rows

def validate():
    errors = []
    csv_path = os.path.join(os.path.dirname(__file__), "test_data.csv")

    stats = parse_csv(csv_path)

    if stats["row_count"] != 5:
        errors.append(f"row_count should be 5, got {stats['row_count']}")
    if abs(stats["numeric_means"]["age"] - 30.0) > 0.01:
        errors.append(f"mean age should be 30.0, got {stats['numeric_means']['age']}")
    if abs(stats["numeric_means"]["score"] - 87.8) > 0.01:
        errors.append(f"mean score should be 87.8, got {stats['numeric_means']['score']}")

    filtered = filter_rows(csv_path, "score", 88.0)
    names = [r["name"] for r in filtered]
    if sorted(names) != ["Bob", "Diana", "Eve"]:
        errors.append(f"filter_rows(>=88.0) should return Bob,Diana,Eve, got {names}")

    if errors:
        print("FAIL:", "; ".join(errors))
        return False
    print("PASS")
    return True

if __name__ == "__main__":
    sys.exit(0 if validate() else 1)
