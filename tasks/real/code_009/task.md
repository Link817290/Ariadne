# Task: Fix Regex Bugs Across 3 Files

## Objective
Fix the regular expression patterns in three validator/parser modules so they correctly accept valid inputs and reject invalid ones.

## Files to modify

### 1. `email_validator.py`
**Bug**: `EMAIL_PATTERN` is too loose — it accepts emails without a proper domain.
- Accepts `"user@"` (no domain at all)
- Accepts `"user@test..com"` (consecutive dots in domain)
- Accepts `".user@example.com"` (local part starts with a dot)

**Fix requirements**:
- Require at least one dot in the domain part
- Require a TLD of at least 2 alphabetic characters
- Reject consecutive dots in the domain
- Reject local parts starting or ending with a dot
- Also update `extract_emails` to use consistent validation

### 2. `url_validator.py`
**Bug**: `URL_PATTERN` is too restrictive — it rejects valid URLs.
- Rejects URLs with query parameters: `https://example.com/path?key=value`
- Rejects URLs with fragments: `https://example.com/page#section`
- Rejects URLs with port numbers: `http://localhost:8080/api`
- Rejects paths with hyphens/underscores: `https://example.com/my-page_1`

**Fix requirements**:
- Accept query parameters (`?key=value&key2=value2`)
- Accept fragments (`#section-name`)
- Accept port numbers (`:1234`)
- Accept hyphens, underscores, dots, and tildes in paths
- Continue rejecting non-HTTP schemes

### 3. `date_parser.py`
**Bug**: `DATE_PATTERN` accepts any two-digit month/day values.
- Accepts month `00`, `13`, `99`
- Accepts day `00`, `32`, `99`

**Fix requirements**:
- The fix should be in the `parse_date` function's validation logic (after the regex match), since regex alone cannot easily handle numeric ranges.
- Reject month values outside 01-12
- Reject day values outside 01-31
- Keep accepting all 4-digit years

## Steps (approximate)
1. Read `email_validator.py` and understand the regex bug
2. Fix `EMAIL_PATTERN` to require proper domain with TLD
3. Update `extract_emails` pattern to match
4. Read `url_validator.py` and understand the regex limitations
5. Fix `URL_PATTERN` to accept query params, fragments, ports, and richer paths
6. Read `date_parser.py` and understand the validation gap
7. Add month/day range validation in `parse_date`
8. Run `validate.py` to verify all fixes
