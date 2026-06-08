# Task: Add Error Handling

## Objective
Add proper try/except error handling to all 4 functions in `processor.py` so they gracefully handle bad inputs instead of crashing.

## Files to modify
- `processor.py` — add error handling to all 4 functions

## Functions and their expected error-safe behavior

### 1. `parse_json_file(filepath)`
- **File not found**: return `{}`
- **Permission error**: return `{}`
- **Invalid JSON**: return `{}`
- **JSON is not a dict** (e.g., list or scalar): return `{}`
- Should still work normally for valid JSON object files

### 2. `fetch_url_data(url, timeout=5)`
- **Invalid URL**: return `(0, "")`
- **Timeout**: return `(0, "")`
- **HTTP errors** (404, 500): return `(error_code, "")` — extract the HTTP status if available
- **Network errors**: return `(0, "")`
- **Any other error**: return `(0, "")`
- Should still work normally for valid, reachable URLs

### 3. `divide_values(numerator, denominator, precision=2)`
- **Division by zero**: return `None`
- **Non-numeric inputs**: return `None`
- **Invalid precision**: return `None`
- **Overflow**: return `None`
- Should still work normally for valid numeric inputs

### 4. `convert_types(values, target_type)`
- **Invalid target_type**: return `[]`
- **Non-list input**: return `[]`
- **Individual conversion failures**: skip the failed item, include the rest
- **None values in list**: skip them
- Should still work normally for valid inputs with valid values

## Steps (approximate)
1. Read `processor.py` to understand each function
2. Add try/except to `parse_json_file` for FileNotFoundError, PermissionError, json.JSONDecodeError
3. Add type-check for dict return in `parse_json_file`
4. Add try/except to `fetch_url_data` for URLError, timeout, ValueError
5. Handle HTTP error codes separately in `fetch_url_data`
6. Add try/except to `divide_values` for ZeroDivisionError, TypeError
7. Add try/except to `convert_types` with top-level and per-item handling
8. Verify each function's docstring matches the new behavior
9. Run `validate.py` to test all edge cases
