# Task: Fix 8 Errors in 3 Linked Config Files

## Objective
Using `schema.json` as a reference, identify and fix all 8 errors across `database.conf`, `app.conf`, and `deploy.conf`.

## Config File Format
All `.conf` files use INI-style format:
```ini
[section]
key = value
```

## Requirements

### Step 1: Read and understand schema.json
- The schema defines required fields, valid values, valid patterns, and types for each config file.
- The `_errors_summary` section lists all 8 errors for reference.

### Step 2: Fix database.conf errors (2 errors)
- **Error 1:** The `port` value is `54321`, but `valid_values` allows only `[5432, 5433]`. Fix to `5432`.
- **Error 2:** The `charset` field is required in `[connection]` but missing. Add `charset = utf8`.

### Step 3: Fix app.conf errors (2 errors)
- **Error 3:** The key `enviroment` is misspelled. Correct to `environment`.
- **Error 4:** The `connection_string` uses port `54321`. Update to `5432` to match the corrected `database.conf`.

### Step 4: Fix deploy.conf errors (4 errors)
- **Error 5:** The `environment` value is `stagging` (misspelled). Correct to match the intended environment.
- **Error 6:** The `log_dir` is `/var/logs/myapp`. The valid pattern requires `/var/log/myapp` (no 's').
- **Error 7:** Cross-file consistency: `deploy.conf` environment must match `app.conf` environment. Since app.conf says `production`, fix deploy.conf environment to `production`.
- **Error 8:** After fixing error 7, environment=production and cluster=production-cluster are now consistent (this resolves the mismatch).

### Step 5: Write corrected files
- Overwrite each `.conf` file with the corrected version.
- Preserve all correct values, section headers, and formatting.
- Do not modify `schema.json`.

### Step 6: Create fix_report.json
Create `fix_report.json` in the task root:
```json
{
  "total_errors_fixed": 8,
  "fixes": [
    {
      "file": "database.conf",
      "section": "connection",
      "field": "port",
      "old_value": "54321",
      "new_value": "5432",
      "reason": "Port not in valid_values list"
    },
    ...
  ]
}
```

### Step 7: Validate cross-file references
- `app.conf` connection_string must reference the correct host, port, and database name from `database.conf`.
- `deploy.conf` environment must match `app.conf` environment.
- `deploy.conf` docker tag must match `app.conf` version.

### Step 8: Final consistency check
- All required fields are present in all config files.
- All values match their schema constraints (valid_values, valid_pattern, type).
- Cross-file references are consistent.

## Constraints
- Pure Python 3.10+, no external dependencies.
- Preserve INI formatting style.
- Do not modify schema.json.
