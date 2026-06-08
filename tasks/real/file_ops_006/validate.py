import sys, os; sys.path.insert(0, os.path.dirname(__file__))

import json
from pathlib import Path


EXPECTED_FILES = [
    "windows_endings.txt",
    "unix_endings.txt",
    "old_mac_endings.txt",
    "latin1_encoded.txt",
    "bom_file.txt",
    "mixed_endings.txt",
]

BOM = b"\xef\xbb\xbf"


def validate():
    task_dir = Path(os.path.dirname(__file__))
    files_dir = task_dir / "files"
    fixed_dir = task_dir / "fixed"
    report_path = task_dir / "report.json"

    # Step 1: Check setup was run
    if not files_dir.is_dir() or len(list(files_dir.iterdir())) == 0:
        return "FAIL: files/ directory missing or empty. Run create_test_files.py first."

    # Step 2: Check fixed directory exists
    if not fixed_dir.is_dir():
        return "FAIL: fixed/ directory does not exist"

    # Step 3: Check report exists
    if not report_path.is_file():
        return "FAIL: report.json does not exist"

    try:
        with open(report_path, "r", encoding="utf-8") as f:
            report = json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return f"FAIL: report.json is not valid JSON: {e}"

    # Step 4: Required report keys
    if "files_processed" not in report:
        return "FAIL: report.json missing 'files_processed'"
    if "changes" not in report:
        return "FAIL: report.json missing 'changes'"

    # Step 5: Check files_processed count
    if report["files_processed"] != len(EXPECTED_FILES):
        return f"FAIL: files_processed={report['files_processed']} but expected {len(EXPECTED_FILES)}"

    # Step 6: Check all expected files exist in fixed/
    for fname in EXPECTED_FILES:
        fpath = fixed_dir / fname
        if not fpath.is_file():
            return f"FAIL: fixed/{fname} does not exist"

    # Step 7: Verify each fixed file is valid UTF-8 with \n endings, no BOM
    for fname in EXPECTED_FILES:
        fpath = fixed_dir / fname
        raw = fpath.read_bytes()

        # Check no BOM
        if raw.startswith(BOM):
            return f"FAIL: fixed/{fname} still has BOM"

        # Check valid UTF-8
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            return f"FAIL: fixed/{fname} is not valid UTF-8"

        # Check no \r bytes
        if b"\r" in raw:
            return f"FAIL: fixed/{fname} still contains \\r bytes"

        # Check file is not empty
        if len(raw) == 0:
            return f"FAIL: fixed/{fname} is empty"

    # Step 8: Verify content preservation for latin1 file
    latin1_orig = (files_dir / "latin1_encoded.txt").read_bytes()
    try:
        latin1_text = latin1_orig.decode("latin-1")
    except UnicodeDecodeError:
        return "FAIL: cannot decode original latin1_encoded.txt as latin-1"

    fixed_latin1 = (fixed_dir / "latin1_encoded.txt").read_bytes().decode("utf-8")
    # Normalize line endings for comparison
    latin1_normalized = latin1_text.replace("\r\n", "\n").replace("\r", "\n")
    if latin1_normalized != fixed_latin1:
        return "FAIL: latin1_encoded.txt content not preserved after conversion"

    # Step 9: Verify content preservation for BOM file
    bom_orig = (files_dir / "bom_file.txt").read_bytes()
    if bom_orig.startswith(BOM):
        bom_text = bom_orig[3:].decode("utf-8")
    else:
        bom_text = bom_orig.decode("utf-8")
    bom_normalized = bom_text.replace("\r\n", "\n").replace("\r", "\n")
    fixed_bom = (fixed_dir / "bom_file.txt").read_bytes().decode("utf-8")
    if bom_normalized != fixed_bom:
        return "FAIL: bom_file.txt content not preserved after conversion"

    # Step 10: Verify report entries
    report_filenames = {entry["filename"] for entry in report["changes"]}
    expected_set = set(EXPECTED_FILES)
    if report_filenames != expected_set:
        missing = expected_set - report_filenames
        extra = report_filenames - expected_set
        return f"FAIL: report entries mismatch. Missing: {missing}, Extra: {extra}"

    valid_encodings = {"utf-8", "latin-1", "utf-8-bom"}
    valid_endings = {"lf", "crlf", "cr", "mixed"}
    for entry in report["changes"]:
        for key in ("filename", "original_encoding", "original_line_endings", "had_bom", "changes_made"):
            if key not in entry:
                return f"FAIL: report entry for '{entry.get('filename', '?')}' missing key '{key}'"
        if entry["original_encoding"] not in valid_encodings:
            return f"FAIL: invalid original_encoding '{entry['original_encoding']}' for {entry['filename']}"
        if entry["original_line_endings"] not in valid_endings:
            return f"FAIL: invalid original_line_endings '{entry['original_line_endings']}' for {entry['filename']}"

    # Step 11: Spot-check specific known properties
    entry_map = {e["filename"]: e for e in report["changes"]}

    if entry_map["latin1_encoded.txt"]["original_encoding"] != "latin-1":
        return "FAIL: latin1_encoded.txt should have original_encoding 'latin-1'"
    if entry_map["bom_file.txt"]["had_bom"] is not True:
        return "FAIL: bom_file.txt should have had_bom=true"
    if entry_map["bom_file.txt"]["original_encoding"] != "utf-8-bom":
        return "FAIL: bom_file.txt should have original_encoding 'utf-8-bom'"
    if entry_map["old_mac_endings.txt"]["original_line_endings"] != "cr":
        return "FAIL: old_mac_endings.txt should have original_line_endings 'cr'"
    if entry_map["mixed_endings.txt"]["original_line_endings"] != "mixed":
        return "FAIL: mixed_endings.txt should have original_line_endings 'mixed'"
    if entry_map["unix_endings.txt"]["original_line_endings"] != "lf":
        return "FAIL: unix_endings.txt should have original_line_endings 'lf'"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
