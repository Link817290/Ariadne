"""Validator for data_001: CSV cleaning."""
import csv, os, sys

def validate():
    errors = []
    cleaned_path = os.path.join(os.path.dirname(__file__), "cleaned.csv")

    if not os.path.exists(cleaned_path):
        print("FAIL: cleaned.csv not found")
        return False

    with open(cleaned_path, "r") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    ids = [r["id"] for r in rows]

    # No duplicates
    if len(ids) != len(set(ids)):
        errors.append("duplicate ids found")

    # No empty names
    for r in rows:
        if not r.get("name", "").strip():
            errors.append(f"empty name in row {r['id']}")

    # Valid emails
    for r in rows:
        email = r.get("email", "")
        if "@" not in email or "." not in email.split("@")[-1]:
            errors.append(f"invalid email '{email}' in row {r['id']}")
        if email != email.lower():
            errors.append(f"email not lowercase: '{email}'")

    # Valid ages
    for r in rows:
        age = int(r.get("age", 0))
        if age <= 0 or age >= 120:
            errors.append(f"invalid age {age} in row {r['id']}")

    # No negative salary
    for r in rows:
        salary = int(r.get("salary", 0))
        if salary < 0:
            errors.append(f"negative salary in row {r['id']}")

    # No empty departments
    for r in rows:
        if not r.get("department", "").strip():
            errors.append(f"empty department in row {r['id']}")

    # Should have exactly 7 valid rows: 1, 4(no age->removed), 7(empty dept->filled), 8, 9, 10, 11
    # Let's check: id=2 invalid email+dup, id=3 no name, id=4 no age, id=5 negative salary, id=6 age>120, id=12 negative age
    # Valid: 1, 7(dept=Unknown), 8, 9(salary=0 is ok), 10(email lowered), 11
    # Wait - id=2 has invalid email (bob@example - no TLD). Also duplicate.
    # id=4 has empty age -> removed
    expected_ids = {"1", "7", "8", "9", "10", "11"}
    actual_ids = set(ids)
    if actual_ids != expected_ids:
        errors.append(f"expected ids {sorted(expected_ids)}, got {sorted(actual_ids)}")

    # Check department fill
    r7 = [r for r in rows if r["id"] == "7"]
    if r7 and r7[0].get("department") != "Unknown":
        errors.append(f"id=7 department should be 'Unknown', got '{r7[0].get('department')}'")

    # Check email lowercase
    r10 = [r for r in rows if r["id"] == "10"]
    if r10 and r10[0].get("email") != "jack@example.com":
        errors.append(f"id=10 email should be 'jack@example.com', got '{r10[0].get('email')}'")

    # Sorted by id
    if ids != sorted(ids, key=int):
        errors.append(f"rows not sorted by id")

    if errors:
        print("FAIL:", "; ".join(errors))
        return False
    print("PASS")
    return True

if __name__ == "__main__":
    sys.exit(0 if validate() else 1)
