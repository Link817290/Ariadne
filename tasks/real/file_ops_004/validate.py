import sys, os; sys.path.insert(0, os.path.dirname(__file__))

import hashlib
import json
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def validate():
    task_dir = Path(os.path.dirname(__file__))
    output_dir = task_dir / "output"
    report_path = task_dir / "dedup_report.json"

    # Step 1: Check output and report exist
    if not output_dir.is_dir():
        return "FAIL: output/ directory does not exist"
    if not report_path.is_file():
        return "FAIL: dedup_report.json does not exist"

    try:
        with open(report_path, "r", encoding="utf-8") as f:
            report = json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return f"FAIL: dedup_report.json is not valid JSON: {e}"

    # Step 2: Required keys
    for key in ("total_files_scanned", "unique_files", "duplicate_groups", "space_saved_bytes", "unique_file_list"):
        if key not in report:
            return f"FAIL: dedup_report.json missing key '{key}'"

    # Step 3: Scan source directories and compute hashes
    source_dirs = ["dir_a", "dir_b", "dir_c"]
    all_files = []  # (dir_name, filename, hash, size)
    for d in source_dirs:
        dp = task_dir / d
        if not dp.is_dir():
            return f"FAIL: source directory {d}/ does not exist"
        for f in sorted(dp.iterdir()):
            if f.is_file():
                h = sha256_file(f)
                all_files.append((d, f.name, h, f.stat().st_size))

    # Step 4: Check total_files_scanned
    if report["total_files_scanned"] != len(all_files):
        return f"FAIL: total_files_scanned={report['total_files_scanned']} but found {len(all_files)} files"

    # Step 5: Compute expected unique hashes
    seen_hashes = {}
    for dir_name, fname, h, size in all_files:
        if h not in seen_hashes:
            seen_hashes[h] = (dir_name, fname, size)

    expected_unique = len(seen_hashes)
    if report["unique_files"] != expected_unique:
        return f"FAIL: unique_files={report['unique_files']} but expected {expected_unique}"

    # Step 6: Check output directory has correct number of files
    output_files = [f for f in output_dir.iterdir() if f.is_file()]
    if len(output_files) != expected_unique:
        return f"FAIL: output/ has {len(output_files)} files but expected {expected_unique}"

    # Step 7: Verify output files match unique content
    output_hashes = {sha256_file(f) for f in output_files}
    expected_hashes = set(seen_hashes.keys())
    if output_hashes != expected_hashes:
        missing = expected_hashes - output_hashes
        extra = output_hashes - expected_hashes
        return f"FAIL: output hash mismatch. Missing: {len(missing)}, Extra: {len(extra)}"

    # Step 8: Verify duplicate groups
    hash_to_files = {}
    for dir_name, fname, h, size in all_files:
        hash_to_files.setdefault(h, []).append((dir_name, fname))

    dup_hashes = {h for h, files in hash_to_files.items() if len(files) > 1}
    reported_dup_hashes = set()
    for group in report["duplicate_groups"]:
        if "hash" not in group or "kept" not in group or "duplicates" not in group:
            return "FAIL: duplicate group missing required fields (hash, kept, duplicates)"
        reported_dup_hashes.add(group["hash"])

    if reported_dup_hashes != dup_hashes:
        return f"FAIL: duplicate groups don't match. Expected {len(dup_hashes)} groups, got {len(reported_dup_hashes)}"

    # Step 9: Verify space_saved_bytes
    expected_saved = 0
    for h, files in hash_to_files.items():
        if len(files) > 1:
            # All but first are duplicates
            for dir_name, fname in files[1:]:
                fpath = task_dir / dir_name / fname
                expected_saved += fpath.stat().st_size

    if report["space_saved_bytes"] != expected_saved:
        return f"FAIL: space_saved_bytes={report['space_saved_bytes']} but expected {expected_saved}"

    # Step 10: Check unique_file_list
    if len(report["unique_file_list"]) != expected_unique:
        return f"FAIL: unique_file_list has {len(report['unique_file_list'])} entries but expected {expected_unique}"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
