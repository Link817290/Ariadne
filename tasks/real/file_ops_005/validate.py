import sys, os; sys.path.insert(0, os.path.dirname(__file__))

import json
from pathlib import Path


def validate():
    task_dir = Path(os.path.dirname(__file__))
    deep_dir = task_dir / "deep"
    flat_dir = task_dir / "flat"
    mapping_path = task_dir / "mapping.json"

    # Step 1: Check flat directory and mapping exist
    if not flat_dir.is_dir():
        return "FAIL: flat/ directory does not exist"
    if not mapping_path.is_file():
        return "FAIL: mapping.json does not exist"

    try:
        with open(mapping_path, "r", encoding="utf-8") as f:
            mapping = json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return f"FAIL: mapping.json is not valid JSON: {e}"

    # Step 2: Required keys
    for key in ("total_files", "conflicts_resolved", "mappings"):
        if key not in mapping:
            return f"FAIL: mapping.json missing key '{key}'"

    # Step 3: Discover all files in deep/
    deep_files = {}  # relative_path -> full_path
    for p in deep_dir.rglob("*"):
        if p.is_file():
            rel = p.relative_to(deep_dir).as_posix()
            deep_files[rel] = p

    # Step 4: Check total_files
    if mapping["total_files"] != len(deep_files):
        return f"FAIL: total_files={mapping['total_files']} but found {len(deep_files)} in deep/"

    # Step 5: Check mappings list length
    if len(mapping["mappings"]) != len(deep_files):
        return f"FAIL: mappings has {len(mapping['mappings'])} entries but expected {len(deep_files)}"

    # Step 6: Check flat/ file count
    flat_files = [f for f in flat_dir.iterdir() if f.is_file()]
    if len(flat_files) != len(deep_files):
        return f"FAIL: flat/ has {len(flat_files)} files but expected {len(deep_files)}"

    # Step 7: Verify each mapping entry
    seen_flat_names = set()
    mapped_originals = set()
    rename_count = 0

    for entry in mapping["mappings"]:
        for key in ("original_path", "flat_name", "renamed"):
            if key not in entry:
                return f"FAIL: mapping entry missing key '{key}'"

        orig = entry["original_path"]
        flat_name = entry["flat_name"]
        renamed = entry["renamed"]

        if orig not in deep_files:
            return f"FAIL: mapping references '{orig}' which is not in deep/"

        if orig in mapped_originals:
            return f"FAIL: duplicate mapping for '{orig}'"
        mapped_originals.add(orig)

        if flat_name in seen_flat_names:
            return f"FAIL: duplicate flat_name '{flat_name}'"
        seen_flat_names.add(flat_name)

        if renamed:
            rename_count += 1

        # Check flat file exists
        flat_path = flat_dir / flat_name
        if not flat_path.is_file():
            return f"FAIL: flat/{flat_name} does not exist"

        # Check content matches
        original_content = deep_files[orig].read_bytes()
        flat_content = flat_path.read_bytes()
        if original_content != flat_content:
            return f"FAIL: content mismatch for {orig} -> {flat_name}"

    # Step 8: Check all originals were mapped
    unmapped = set(deep_files.keys()) - mapped_originals
    if unmapped:
        return f"FAIL: unmapped files: {unmapped}"

    # Step 9: Check conflicts_resolved count
    # Count how many base filenames appear more than once
    base_names = {}
    for rel_path in deep_files:
        name = Path(rel_path).name
        base_names.setdefault(name, []).append(rel_path)

    expected_renames = sum(len(paths) - 1 for paths in base_names.values() if len(paths) > 1)
    if mapping["conflicts_resolved"] != expected_renames:
        return f"FAIL: conflicts_resolved={mapping['conflicts_resolved']} but expected {expected_renames}"

    # Step 10: Verify rename suffixes follow _1, _2 pattern
    for entry in mapping["mappings"]:
        if entry["renamed"]:
            flat_name = entry["flat_name"]
            # Should have _N before extension
            stem = Path(flat_name).stem
            suffix = Path(flat_name).suffix
            if not stem.split("_")[-1].isdigit():
                return f"FAIL: renamed file '{flat_name}' does not follow _N naming convention"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
