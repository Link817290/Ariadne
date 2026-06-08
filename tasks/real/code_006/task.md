# Task: Cross-File Function Rename

## Objective
Rename the function `calculate_total` to `compute_total` across the entire codebase.

## Background
The team has decided to standardize naming conventions. The function `calculate_total` in `utils.py` must be renamed to `compute_total`. This rename must propagate to every file that imports or calls it.

## Files to modify
- `utils.py` — rename the function definition and all internal references
- `orders.py` — update the import statement and all call sites
- `reports.py` — update the import statement and all call sites

## Requirements
1. The function `calculate_total` must no longer exist anywhere in the codebase (as a definition, import, or call).
2. The function `compute_total` must behave identically to the original.
3. The `calculate_total_with_tax` function in `utils.py` internally calls `calculate_total` — this must also be updated.
4. The `apply_bulk_discount` function in `utils.py` also calls `calculate_total` — update it too.
5. The `Order` class methods in `orders.py` that call `calculate_total` must be updated.
6. The `process_orders` function in `orders.py` must be updated.
7. All functions in `reports.py` that call `calculate_total` must be updated.
8. Import statements must be updated to import `compute_total` instead of `calculate_total`.
9. Do NOT rename `calculate_total_with_tax` — only `calculate_total`.
10. Do NOT rename `calculate_average_order_value` in reports.py — it is a different function.

## Validation
Run `validate.py` to confirm all references are updated and the code still works.

## Steps (approximate)
1. Read `utils.py` to find the function definition and all internal usages
2. Rename the definition in `utils.py`
3. Update internal calls in `calculate_total_with_tax` and `apply_bulk_discount`
4. Read `orders.py` to find all import and usage sites
5. Update the import statement in `orders.py`
6. Update all call sites in `orders.py`
7. Read `reports.py` to find all import and usage sites
8. Update the import statement in `reports.py`
9. Update all call sites in `reports.py`
10. Run `validate.py` to verify
