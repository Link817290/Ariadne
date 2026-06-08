# Task: Build Pivot Table from Access Logs

## Objective
Process a web access log to build a pivot table summarizing user activity, then compute per-user duration totals. Output the result as structured JSON.

## Input Files

- **access_log.csv** - 50 rows with columns: `timestamp`, `user`, `action`, `page`, `duration_ms`
- Users: alice, bob, carol, dave, eve
- Actions: view, click, download

## Steps

1. Read `access_log.csv` and parse all 50 rows.
2. Identify all unique users (sorted alphabetically).
3. Identify all unique actions (sorted alphabetically: click, download, view).
4. For each user, count how many times they performed each action.
5. Build a pivot structure where rows = users, columns = actions, values = count of occurrences.
6. For each user, compute `total_duration` as the sum of `duration_ms` across all their log entries.
7. For each user, compute `action_count` as the total number of log entries.
8. Structure the output as a JSON object with:
   - `"pivot"`: object where keys are usernames, values are objects mapping action names to counts
   - `"summary"`: object where keys are usernames, values are objects with `total_duration` and `action_count`
   - `"metadata"`: object with `total_rows`, `unique_users` (count), `unique_actions` (list sorted alphabetically)
9. Ensure all users appear in both `pivot` and `summary`, even if they have zero for some actions.
10. For any user-action combination that doesn't exist in the data, the count should be 0.
11. Write the result to `pivot.json` with 2-space indentation.
12. Run `validate.py` to confirm correctness.

## Expected Output
`pivot.json` with the pivot table, summary statistics, and metadata.

## Constraints
- Pure Python only (no pandas, no external libraries)
- JSON output must be properly formatted with 2-space indentation
