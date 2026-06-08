"""Validator for file_ops_001: Organize files by extension."""
import json, os, sys

def validate():
    errors = []
    base = os.path.dirname(__file__)
    org_dir = os.path.join(base, "organized")
    manifest_path = os.path.join(base, "manifest.json")

    if not os.path.isdir(org_dir):
        errors.append("organized/ directory not found")
    if not os.path.exists(manifest_path):
        errors.append("manifest.json not found")

    if errors:
        print("FAIL:", "; ".join(errors))
        return False

    with open(manifest_path, "r") as f:
        manifest = json.load(f)

    # Check expected extensions
    expected = {
        "txt": {"notes.txt", "todo.txt"},
        "json": {"config.json", "settings.json"},
        "csv": {"data.csv", "numbers.csv"},
        "log": {"app.log"},
        "other": {"README"},
    }

    for ext, files in expected.items():
        ext_dir = os.path.join(org_dir, ext)
        if not os.path.isdir(ext_dir):
            errors.append(f"organized/{ext}/ directory not found")
            continue
        actual_files = set(os.listdir(ext_dir))
        if not files.issubset(actual_files):
            errors.append(f"organized/{ext}/ missing files: {files - actual_files}")

        # Check manifest
        manifest_files = set(manifest.get(ext, []))
        if not files.issubset(manifest_files):
            errors.append(f"manifest[{ext}] missing: {files - manifest_files}")

    if errors:
        print("FAIL:", "; ".join(errors))
        return False
    print("PASS")
    return True

if __name__ == "__main__":
    sys.exit(0 if validate() else 1)
