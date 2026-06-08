# Task: Fix 5 Bugs in Mini MVC App

## Objective
Find and fix **exactly 5 bugs** spread across the model and controller layers
of this mini MVC application.

## Files
| File              | Role                        |
|-------------------|-----------------------------|
| `model.py`        | User dataclass + validation |
| `controller.py`   | In-memory CRUD controller   |
| `view.py`         | Formatting helpers (no bugs)|
| `validate.py`     | Automated test suite        |

## Bug List (descriptions only -- find the exact lines yourself)

### Bug 1 -- Email regex rejects valid emails
Emails with dots in the local part (e.g., `john.doe@example.com`) are
rejected even though they are perfectly valid.

### Bug 2 -- Age validation off-by-one
A user whose age is exactly 18 is rejected. The minimum valid age should
be 18 (inclusive).

### Bug 3 -- Missing null check in get_user
Fetching a user with an ID that doesn't exist raises an unhandled
`KeyError` instead of returning a 404 response.

### Bug 4 -- Wrong status code on create
`create_user` returns HTTP 200 instead of 201 on successful creation.

### Bug 5 -- Update doesn't persist
`update_user` builds a new User object with the changes but never writes
it back to the store, so subsequent reads still return the old data.

## Steps (suggested)
1. Read `model.py` and understand the User class.
2. Locate Bug 1 in the email regex and fix it.
3. Locate Bug 2 in the age validation and fix it.
4. Read `controller.py` and understand the CRUD operations.
5. Locate Bug 3 in `get_user` and add a proper existence check.
6. Locate Bug 4 in `create_user` and return the correct status code.
7. Locate Bug 5 in `update_user` and persist the updated user.
8. Run `validate.py` and confirm all tests pass.

## Validation
```
python validate.py
```
All tests should print PASS and exit 0.
