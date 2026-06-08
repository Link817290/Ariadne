"""Validator for file_ops_002: Find duplicate files."""
import json, os, sys

def validate():
    errors = []
    dupes_path = os.path.join(os.path.dirname(__file__), "duplicates.json")

    if not os.path.exists(dupes_path):
        print("FAIL: duplicates.json not found")
        return False

    with open(dupes_path, "r") as f:
        groups = json.load(f)

    if not isinstance(groups, list):
        errors.append("should be a list of groups")
        print("FAIL:", "; ".join(errors))
        return False

    # Should have 2 groups
    if len(groups) != 2:
        errors.append(f"expected 2 duplicate groups, got {len(groups)}")

    # Flatten and check
    all_files = []
    for g in groups:
        all_files.extend([os.path.basename(f) for f in g])

    # Group 1: file1.txt and file2.txt
    has_group_a = any(
        {"file1.txt", "file2.txt"}.issubset({os.path.basename(f) for f in g})
        for g in groups
    )
    if not has_group_a:
        errors.append("missing group: file1.txt + file2.txt")

    # Group 2: file4.dat, file5.dat, file6.dat
    has_group_b = any(
        {"file4.dat", "file5.dat", "file6.dat"}.issubset({os.path.basename(f) for f in g})
        for g in groups
    )
    if not has_group_b:
        errors.append("missing group: file4.dat + file5.dat + file6.dat")

    # Unique files should not appear
    for unique in ["file3.txt", "file7.txt"]:
        if unique in all_files:
            errors.append(f"{unique} is unique, should not be in any group")

    if errors:
        print("FAIL:", "; ".join(errors))
        return False
    print("PASS")
    return True

if __name__ == "__main__":
    sys.exit(0 if validate() else 1)
