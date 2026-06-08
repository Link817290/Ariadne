"""Validator for data_003: JSON filter and transform."""
import json, os, sys

def validate():
    errors = []
    output_path = os.path.join(os.path.dirname(__file__), "output.json")

    if not os.path.exists(output_path):
        print("FAIL: output.json not found")
        return False

    with open(output_path, "r") as f:
        data = json.load(f)

    if not isinstance(data, list):
        errors.append("output should be a list")
        print("FAIL:", "; ".join(errors))
        return False

    # Should have 6 records: ids 1,3,5,7,9,10 (score>=80)
    ids = [r["id"] for r in data]
    if set(ids) != {1, 3, 5, 7, 9, 10}:
        errors.append(f"expected ids {{1,3,5,7,9,10}}, got {set(ids)}")

    # Check sorted descending by score
    scores = [r["score"] for r in data]
    if scores != sorted(scores, reverse=True):
        errors.append(f"not sorted by score descending: {scores}")

    # Check grades
    for r in data:
        expected_grade = "A" if r["score"] >= 90 else "B"
        if r.get("grade") != expected_grade:
            errors.append(f"id={r['id']} grade should be {expected_grade}, got {r.get('grade')}")

    # Check tags flattened
    for r in data:
        tags = r.get("tags", "")
        if isinstance(tags, list):
            errors.append(f"id={r['id']} tags should be string, got list")
        elif "," not in tags and r["id"] in (1, 3, 5, 7, 9):
            errors.append(f"id={r['id']} tags should be comma-separated, got '{tags}'")

    if errors:
        print("FAIL:", "; ".join(errors))
        return False
    print("PASS")
    return True

if __name__ == "__main__":
    sys.exit(0 if validate() else 1)
