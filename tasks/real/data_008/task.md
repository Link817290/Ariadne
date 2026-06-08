# Task: 3-Way JSON Merge with Conflict Detection

## Objective
Perform a 3-way merge of JSON configuration files, similar to how git merges branches. Given a `base.json` and two divergent branches (`branch_a.json`, `branch_b.json`), produce a merged result and identify any conflicts.

## Input Files

- **base.json** - The common ancestor configuration
- **branch_a.json** - Changes from branch A (version bump, new fields, modified values)
- **branch_b.json** - Changes from branch B (different fields modified, some overlapping changes)

## Merge Rules

A **conflict** occurs when both branch A and branch B changed the same field (at the leaf level) to different values compared to base. Specifically:
- If only A changed a field from base: accept A's value (no conflict)
- If only B changed a field from base: accept B's value (no conflict)
- If both A and B changed a field to the **same** value: accept that value (no conflict)
- If both A and B changed a field to **different** values: this is a conflict
- If A or B added a new field not in base: accept the addition (no conflict, unless both add the same key with different values)
- If neither changed a field from base: keep base value

## Steps

1. Read `base.json`, `branch_a.json`, and `branch_b.json`.
2. Recursively traverse all three JSON trees in parallel.
3. At each leaf node, determine if it was changed by A, B, both, or neither relative to base.
4. For fields present in base: compare A's value and B's value to base's value.
5. For fields added by A (not in base): include them in the merge.
6. For fields added by B (not in base): include them in the merge.
7. For conflicts: use branch A's value in `merged.json` (A wins) and record the conflict.
8. Build the merged JSON object with all non-conflicting changes applied and A's value used for conflicts.
9. Build a conflicts list: each conflict should be an object with `path` (dot-notation, e.g., "app.version"), `base_value`, `branch_a_value`, `branch_b_value`.
10. Sort conflicts by path alphabetically.
11. Write `merged.json` with 2-space indentation.
12. Write `conflicts.json` as a JSON array of conflict objects with 2-space indentation.
13. Run `validate.py` to verify correctness.

## Expected Conflicts
Both branches modified these fields differently from base:
- `app.version` (base: "2.4.1", A: "2.5.0", B: "2.4.2")
- `cache.backend` (base: "redis", A: "redis", B: "memcached") -- only B changed, NOT a conflict
- `database.pool_size` (base: 10, A: 20, B: 15)
- `logging.level` (base: "INFO", A: "DEBUG", B: "WARN")
- `logging.format` (base: "json", A: "json", B: "text") -- only B changed, NOT a conflict
- Several others - you must compute them all correctly

## Constraints
- Pure Python only (no external libraries)
- Recursive merge - handle nested objects properly
- Arrays are treated as atomic values (compare whole array, not element-by-element)
