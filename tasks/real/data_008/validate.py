import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import json

def deep_equal(a, b):
    """Deep equality check for JSON values."""
    if type(a) != type(b):
        return False
    if isinstance(a, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(deep_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        if len(a) != len(b):
            return False
        return all(deep_equal(x, y) for x, y in zip(a, b))
    return a == b


def get_all_leaf_paths(obj, prefix=""):
    """Get all leaf paths in a nested dict as dot-notation strings."""
    paths = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            path = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                paths.update(get_all_leaf_paths(v, path))
            else:
                paths[path] = v
    return paths


def get_nested(obj, path):
    """Get value at dot-notation path, returns (found, value)."""
    keys = path.split(".")
    current = obj
    for k in keys:
        if not isinstance(current, dict) or k not in current:
            return False, None
        current = current[k]
    return True, current


def set_nested(obj, path, value):
    """Set value at dot-notation path."""
    keys = path.split(".")
    current = obj
    for k in keys[:-1]:
        if k not in current:
            current[k] = {}
        current = current[k]
    current[keys[-1]] = value


def compute_expected():
    """Compute the expected merge result and conflicts from source files."""
    base_dir = os.path.dirname(__file__)
    with open(os.path.join(base_dir, "base.json")) as f:
        base = json.load(f)
    with open(os.path.join(base_dir, "branch_a.json")) as f:
        branch_a = json.load(f)
    with open(os.path.join(base_dir, "branch_b.json")) as f:
        branch_b = json.load(f)

    # Get all leaf paths from all three
    base_leaves = get_all_leaf_paths(base)
    a_leaves = get_all_leaf_paths(branch_a)
    b_leaves = get_all_leaf_paths(branch_b)

    all_paths = sorted(set(list(base_leaves.keys()) + list(a_leaves.keys()) + list(b_leaves.keys())))

    conflicts = []
    merged = json.loads(json.dumps(base))  # deep copy

    for path in all_paths:
        in_base = path in base_leaves
        in_a = path in a_leaves
        in_b = path in b_leaves

        base_val = base_leaves.get(path)
        a_val = a_leaves.get(path)
        b_val = b_leaves.get(path)

        a_changed = in_a and (not in_base or not deep_equal(a_val, base_val))
        b_changed = in_b and (not in_base or not deep_equal(b_val, base_val))

        if a_changed and b_changed:
            if deep_equal(a_val, b_val):
                # Both changed to same value
                set_nested(merged, path, a_val)
            else:
                # Conflict - A wins
                conflicts.append({
                    "path": path,
                    "base_value": base_val if in_base else None,
                    "branch_a_value": a_val,
                    "branch_b_value": b_val,
                })
                set_nested(merged, path, a_val)
        elif a_changed:
            set_nested(merged, path, a_val)
        elif b_changed:
            set_nested(merged, path, b_val)
        elif in_a and not in_base:
            # A added new field (not changed from base since not in base)
            set_nested(merged, path, a_val)
        elif in_b and not in_base:
            set_nested(merged, path, b_val)
        # else: unchanged, keep base

    conflicts.sort(key=lambda c: c["path"])
    return merged, conflicts


def validate():
    base_dir = os.path.dirname(__file__)
    merged_path = os.path.join(base_dir, "merged.json")
    conflicts_path = os.path.join(base_dir, "conflicts.json")

    if not os.path.exists(merged_path):
        return "FAIL: merged.json not found"
    if not os.path.exists(conflicts_path):
        return "FAIL: conflicts.json not found"

    with open(merged_path) as f:
        try:
            merged = json.load(f)
        except json.JSONDecodeError as e:
            return f"FAIL: invalid JSON in merged.json: {e}"

    with open(conflicts_path) as f:
        try:
            conflicts = json.load(f)
        except json.JSONDecodeError as e:
            return f"FAIL: invalid JSON in conflicts.json: {e}"

    expected_merged, expected_conflicts = compute_expected()

    # Check conflicts
    if not isinstance(conflicts, list):
        return "FAIL: conflicts.json should be a JSON array"

    if len(conflicts) != len(expected_conflicts):
        exp_paths = [c["path"] for c in expected_conflicts]
        got_paths = [c.get("path", "???") for c in conflicts]
        return f"FAIL: expected {len(expected_conflicts)} conflicts ({exp_paths}), got {len(conflicts)} ({got_paths})"

    for i, (got, want) in enumerate(zip(conflicts, expected_conflicts)):
        if got.get("path") != want["path"]:
            return f"FAIL: conflict {i}: expected path '{want['path']}', got '{got.get('path')}'"

        for field in ["base_value", "branch_a_value", "branch_b_value"]:
            if not deep_equal(got.get(field), want[field]):
                return f"FAIL: conflict at '{want['path']}': {field} expected {want[field]}, got {got.get(field)}"

    # Check merged result
    merged_leaves = get_all_leaf_paths(merged)
    expected_leaves = get_all_leaf_paths(expected_merged)

    missing = set(expected_leaves.keys()) - set(merged_leaves.keys())
    if missing:
        return f"FAIL: merged.json missing paths: {sorted(missing)}"

    extra = set(merged_leaves.keys()) - set(expected_leaves.keys())
    if extra:
        return f"FAIL: merged.json has unexpected paths: {sorted(extra)}"

    for path in expected_leaves:
        if not deep_equal(merged_leaves[path], expected_leaves[path]):
            return f"FAIL: merged.json path '{path}': expected {expected_leaves[path]}, got {merged_leaves[path]}"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
