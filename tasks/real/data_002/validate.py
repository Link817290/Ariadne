"""Validator for data_002: Sales report generation."""
import json, os, sys

def validate():
    errors = []
    report_path = os.path.join(os.path.dirname(__file__), "report.json")

    if not os.path.exists(report_path):
        print("FAIL: report.json not found")
        return False

    with open(report_path, "r") as f:
        report = json.load(f)

    # Total revenue: manually calculated
    # Widget A: (10+8+15+6)*25 = 39*25 = 975
    # Widget B: (5+3+10)*45 = 18*45 = 810
    # Widget C: (12+7+20)*15 = 39*15 = 585
    # Total = 2370
    expected_total = 2370.0
    if abs(report.get("total_revenue", 0) - expected_total) > 0.01:
        errors.append(f"total_revenue should be {expected_total}, got {report.get('total_revenue')}")

    # By product
    bp = report.get("by_product", {})
    if abs(bp.get("Widget A", {}).get("total_revenue", 0) - 975.0) > 0.01:
        errors.append(f"Widget A revenue should be 975, got {bp.get('Widget A', {}).get('total_revenue')}")
    if bp.get("Widget A", {}).get("total_qty") != 39:
        errors.append(f"Widget A qty should be 39, got {bp.get('Widget A', {}).get('total_qty')}")

    # By region
    br = report.get("by_region", {})
    # North: 250+200+375+450 = 1275
    if abs(br.get("North", 0) - 1275.0) > 0.01:
        errors.append(f"North revenue should be 1275, got {br.get('North')}")

    # By month
    bm = report.get("by_month", {})
    # 2024-01: 250+225 = 475
    if abs(bm.get("2024-01", 0) - 475.0) > 0.01:
        errors.append(f"2024-01 revenue should be 475, got {bm.get('2024-01')}")

    # Top product
    if report.get("top_product") != "Widget A":
        errors.append(f"top_product should be 'Widget A', got '{report.get('top_product')}'")

    if errors:
        print("FAIL:", "; ".join(errors))
        return False
    print("PASS")
    return True

if __name__ == "__main__":
    sys.exit(0 if validate() else 1)
