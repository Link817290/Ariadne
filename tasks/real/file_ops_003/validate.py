import sys, os; sys.path.insert(0, os.path.dirname(__file__))

import json
import re
from pathlib import Path


def validate():
    task_dir = Path(os.path.dirname(__file__))
    inbox = task_dir / "inbox"
    output = task_dir / "output"
    manifest_path = output / "manifest.json"

    # Step 1: Check output directory exists
    if not output.is_dir():
        return "FAIL: output/ directory does not exist"

    # Step 2: Check manifest exists and is valid JSON
    if not manifest_path.is_file():
        return "FAIL: output/manifest.json does not exist"

    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return f"FAIL: manifest.json is not valid JSON: {e}"

    # Step 3: Collect all inbox files
    inbox_files = sorted([f.name for f in inbox.iterdir() if f.is_file()])
    if len(inbox_files) < 20:
        return f"FAIL: inbox should have 20+ files, found {len(inbox_files)}"

    # Step 4: Check manifest has required keys
    for key in ("total_files", "by_extension", "by_date", "file_map"):
        if key not in manifest:
            return f"FAIL: manifest.json missing required key '{key}'"

    # Step 5: Check total_files matches inbox count
    if manifest["total_files"] != len(inbox_files):
        return f"FAIL: manifest total_files={manifest['total_files']} but inbox has {len(inbox_files)} files"

    # Step 6: Check every inbox file is in the file_map
    for fname in inbox_files:
        if fname not in manifest["file_map"]:
            return f"FAIL: file '{fname}' not found in manifest file_map"

    # Step 7: Verify directory structure and files exist
    date_pattern = re.compile(r"(\d{4}-\d{2})-\d{2}")
    for fname in inbox_files:
        mapped_path = manifest["file_map"][fname]
        full_path = task_dir / mapped_path
        if not full_path.is_file():
            return f"FAIL: mapped file does not exist: {mapped_path}"

        # Verify content matches
        original = (inbox / fname).read_bytes()
        copied = full_path.read_bytes()
        if original != copied:
            return f"FAIL: content mismatch for {fname}"

        # Check path structure
        ext = fname.rsplit(".", 1)[-1] if "." in fname else "no_ext"
        match = date_pattern.search(fname)
        if match:
            year_month = match.group(1)
            expected_prefix = f"output/{ext}/{year_month}/"
        else:
            expected_prefix = f"output/{ext}/undated/"

        if not mapped_path.startswith(expected_prefix):
            return f"FAIL: {fname} mapped to '{mapped_path}' but expected prefix '{expected_prefix}'"

    # Step 8: Check by_extension counts
    ext_counts = {}
    for fname in inbox_files:
        ext = fname.rsplit(".", 1)[-1] if "." in fname else "no_ext"
        ext_counts.setdefault(ext, 0)
        ext_counts[ext] += 1

    for ext, count in ext_counts.items():
        if ext not in manifest["by_extension"]:
            return f"FAIL: extension '{ext}' missing from by_extension"
        if manifest["by_extension"][ext]["count"] != count:
            return f"FAIL: by_extension['{ext}'].count={manifest['by_extension'][ext]['count']} but expected {count}"

    # Step 9: Check by_date counts
    date_counts = {}
    for fname in inbox_files:
        match = date_pattern.search(fname)
        key = match.group(1) if match else "undated"
        date_counts.setdefault(key, 0)
        date_counts[key] += 1

    for date_key, count in date_counts.items():
        if date_key not in manifest["by_date"]:
            return f"FAIL: date '{date_key}' missing from by_date"
        if manifest["by_date"][date_key]["count"] != count:
            return f"FAIL: by_date['{date_key}'].count={manifest['by_date'][date_key]['count']} but expected {count}"

    # Step 10: Ensure no extra files in output (beyond manifest.json)
    output_files = set()
    for p in output.rglob("*"):
        if p.is_file() and p.name != "manifest.json":
            output_files.add(p.name)

    inbox_set = set(inbox_files)
    extra = output_files - inbox_set
    if extra:
        return f"FAIL: unexpected files in output: {extra}"

    missing = inbox_set - output_files
    if missing:
        return f"FAIL: files missing from output: {missing}"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
