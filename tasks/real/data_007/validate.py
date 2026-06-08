import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import json
import csv

def validate():
    base = os.path.dirname(__file__)
    pivot_path = os.path.join(base, "pivot.json")
    log_path = os.path.join(base, "access_log.csv")

    if not os.path.exists(pivot_path):
        return "FAIL: pivot.json not found"

    # Read source data and compute expected values
    with open(log_path, newline="") as f:
        rows = list(csv.DictReader(f))

    users = sorted(set(r["user"] for r in rows))
    actions = sorted(set(r["action"] for r in rows))

    # Compute expected pivot
    expected_pivot = {}
    for u in users:
        expected_pivot[u] = {}
        for a in actions:
            expected_pivot[u][a] = 0
    for r in rows:
        expected_pivot[r["user"]][r["action"]] += 1

    # Compute expected summary
    expected_summary = {}
    for u in users:
        user_rows = [r for r in rows if r["user"] == u]
        expected_summary[u] = {
            "total_duration": sum(int(r["duration_ms"]) for r in user_rows),
            "action_count": len(user_rows),
        }

    # Load pivot.json
    with open(pivot_path) as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError as e:
            return f"FAIL: invalid JSON: {e}"

    # Check top-level keys
    for key in ["pivot", "summary", "metadata"]:
        if key not in data:
            return f"FAIL: missing top-level key '{key}'"

    # Validate metadata
    meta = data["metadata"]
    if meta.get("total_rows") != len(rows):
        return f"FAIL: metadata.total_rows expected {len(rows)}, got {meta.get('total_rows')}"
    if meta.get("unique_users") != len(users):
        return f"FAIL: metadata.unique_users expected {len(users)}, got {meta.get('unique_users')}"
    if sorted(meta.get("unique_actions", [])) != actions:
        return f"FAIL: metadata.unique_actions expected {actions}, got {meta.get('unique_actions')}"

    # Validate pivot
    pivot = data["pivot"]
    for u in users:
        if u not in pivot:
            return f"FAIL: user '{u}' missing from pivot"
        for a in actions:
            got = pivot[u].get(a, None)
            want = expected_pivot[u][a]
            if got != want:
                return f"FAIL: pivot[{u}][{a}] expected {want}, got {got}"

    # Check no extra users in pivot
    extra = set(pivot.keys()) - set(users)
    if extra:
        return f"FAIL: unexpected users in pivot: {extra}"

    # Validate summary
    summary = data["summary"]
    for u in users:
        if u not in summary:
            return f"FAIL: user '{u}' missing from summary"
        got_dur = summary[u].get("total_duration")
        want_dur = expected_summary[u]["total_duration"]
        if got_dur != want_dur:
            return f"FAIL: summary[{u}].total_duration expected {want_dur}, got {got_dur}"
        got_cnt = summary[u].get("action_count")
        want_cnt = expected_summary[u]["action_count"]
        if got_cnt != want_cnt:
            return f"FAIL: summary[{u}].action_count expected {want_cnt}, got {got_cnt}"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
