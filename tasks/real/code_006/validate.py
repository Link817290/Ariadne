import sys, os; sys.path.insert(0, os.path.dirname(__file__))

"""Validation script for code_006: Cross-file function rename."""

import ast
import importlib
import traceback


def check_no_calculate_total_references():
    """Ensure 'calculate_total' (as a standalone name) no longer exists in any file."""
    task_dir = os.path.dirname(__file__)
    files_to_check = ["utils.py", "orders.py", "reports.py"]

    for filename in files_to_check:
        filepath = os.path.join(task_dir, filename)
        with open(filepath, "r", encoding="utf-8") as f:
            source = f.read()

        try:
            tree = ast.parse(source)
        except SyntaxError as e:
            return False, f"{filename} has a syntax error: {e}"

        for node in ast.walk(tree):
            # Check function definitions
            if isinstance(node, ast.FunctionDef) and node.name == "calculate_total":
                return False, f"{filename} still defines 'calculate_total' (line {node.lineno})"

            # Check function calls
            if isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name) and func.id == "calculate_total":
                    return False, f"{filename} still calls 'calculate_total' (line {func.lineno})"
                if isinstance(func, ast.Attribute) and func.attr == "calculate_total":
                    return False, f"{filename} still calls 'calculate_total' via attribute (line {func.lineno})"

            # Check imports
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    if alias.name == "calculate_total":
                        return False, f"{filename} still imports 'calculate_total' (line {node.lineno})"

    return True, "No references to 'calculate_total' found"


def check_compute_total_exists():
    """Ensure 'compute_total' is defined in utils.py."""
    task_dir = os.path.dirname(__file__)
    filepath = os.path.join(task_dir, "utils.py")
    with open(filepath, "r", encoding="utf-8") as f:
        source = f.read()

    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "compute_total":
            return True, "compute_total is defined in utils.py"

    return False, "compute_total is NOT defined in utils.py"


def check_calculate_total_with_tax_preserved():
    """Ensure calculate_total_with_tax still exists (should NOT have been renamed)."""
    task_dir = os.path.dirname(__file__)
    filepath = os.path.join(task_dir, "utils.py")
    with open(filepath, "r", encoding="utf-8") as f:
        source = f.read()

    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "calculate_total_with_tax":
            return True, "calculate_total_with_tax is preserved"

    return False, "calculate_total_with_tax was incorrectly renamed or removed"


def check_calculate_average_order_value_preserved():
    """Ensure calculate_average_order_value still exists in reports.py."""
    task_dir = os.path.dirname(__file__)
    filepath = os.path.join(task_dir, "reports.py")
    with open(filepath, "r", encoding="utf-8") as f:
        source = f.read()

    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "calculate_average_order_value":
            return True, "calculate_average_order_value is preserved in reports.py"

    return False, "calculate_average_order_value was incorrectly renamed or removed"


def check_functional_correctness():
    """Actually run the code and verify it produces correct results."""
    try:
        # Force reimport
        for mod_name in ["utils", "orders", "reports"]:
            if mod_name in sys.modules:
                del sys.modules[mod_name]

        import utils
        import orders
        import reports

        # Test compute_total
        items = [
            {"name": "Widget", "price": 10.0, "quantity": 3, "discount": 0.0},
            {"name": "Gadget", "price": 25.0, "quantity": 2, "discount": 0.1},
        ]
        result = utils.compute_total(items)
        expected = 10.0 * 3 + 25.0 * 2 * 0.9  # 30 + 45 = 75
        if abs(result - expected) > 0.01:
            return False, f"compute_total returned {result}, expected {expected}"

        # Test calculate_total_with_tax still works
        result_tax = utils.calculate_total_with_tax(items, 0.1)
        expected_tax = round(expected * 1.1, 2)
        if abs(result_tax - expected_tax) > 0.01:
            return False, f"calculate_total_with_tax returned {result_tax}, expected {expected_tax}"

        # Test Order class
        order = orders.Order("ORD-001", "Alice")
        order.add_item("Widget", 10.0, 3)
        order.add_item("Gadget", 25.0, 2, 0.1)
        subtotal = order.get_subtotal()
        if abs(subtotal - expected) > 0.01:
            return False, f"Order.get_subtotal returned {subtotal}, expected {expected}"

        # Test process_orders
        result_proc = orders.process_orders([order])
        if abs(result_proc["grand_subtotal"] - expected) > 0.01:
            return False, f"process_orders grand_subtotal = {result_proc['grand_subtotal']}, expected {expected}"

        # Test reports
        avg = reports.calculate_average_order_value([order])
        if abs(avg - expected) > 0.01:
            return False, f"calculate_average_order_value returned {avg}, expected {expected}"

        breakdown = reports.generate_revenue_breakdown([order])
        if abs(breakdown["total_revenue"] - expected) > 0.01:
            return False, f"Revenue breakdown total = {breakdown['total_revenue']}, expected {expected}"

        report_text = reports.generate_daily_report([order])
        if "Daily Sales Report" not in report_text:
            return False, "generate_daily_report did not produce expected output"

        return True, "All functional tests pass"

    except Exception as e:
        return False, f"Functional test error: {e}\n{traceback.format_exc()}"


def main():
    checks = [
        ("No 'calculate_total' references", check_no_calculate_total_references),
        ("'compute_total' exists in utils.py", check_compute_total_exists),
        ("'calculate_total_with_tax' preserved", check_calculate_total_with_tax_preserved),
        ("'calculate_average_order_value' preserved", check_calculate_average_order_value_preserved),
        ("Functional correctness", check_functional_correctness),
    ]

    all_passed = True
    for name, check_fn in checks:
        passed, msg = check_fn()
        status = "PASS" if passed else "FAIL"
        print(f"{status}: {name} - {msg}")
        if not passed:
            all_passed = False

    if all_passed:
        print("\nPASS")
        sys.exit(0)
    else:
        print("\nFAIL: Not all checks passed")
        sys.exit(1)


if __name__ == "__main__":
    main()
