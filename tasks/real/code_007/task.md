# Task: Fix Circular Import

## Objective
Fix the circular import between `models.py` and `helpers.py` so that `main.py` can run successfully.

## Problem
- `models.py` imports `format_user_display`, `validate_email`, and `generate_user_slug` from `helpers.py` (used in `User.__init__` and `User.display` and `UserGroup.get_display_list`)
- `helpers.py` imports `User` and `UserGroup` from `models.py` (used in `build_group_from_users` and type hints)
- This creates a circular import: `models` -> `helpers` -> `models`
- Running `main.py` raises an `ImportError`

## Requirements
1. Break the circular dependency so all three files can be imported
2. All existing functionality must be preserved (same function signatures, same behavior)
3. `User.__init__` must still validate emails and generate slugs
4. `User.display()` must still return the formatted string
5. `UserGroup.get_display_list()` must still work
6. `helpers.py` functions must still work with User and UserGroup objects
7. `main.py` must run without errors and produce correct output
8. Do not simply move all code into a single file

## Hints
There are several ways to break circular imports in Python:
- Move shared logic to a third module
- Use lazy imports (import inside functions)
- Restructure so the dependency flows one direction
- Use TYPE_CHECKING for type-hint-only imports

## Steps (approximate)
1. Read all three files to understand the dependency graph
2. Identify which imports are needed at runtime vs only for type hints
3. Decide on a strategy to break the cycle
4. Restructure the imports in `models.py`
5. Restructure the imports in `helpers.py`
6. Possibly create a new shared module if needed
7. Update `main.py` imports if necessary
8. Verify `main.py` runs correctly
9. Verify all functions still produce the same results
10. Run `validate.py`
