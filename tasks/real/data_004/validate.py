import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import csv

def validate():
    joined_path = os.path.join(os.path.dirname(__file__), "joined.csv")
    if not os.path.exists(joined_path):
        return "FAIL: joined.csv not found"

    # Compute expected values from source files
    base = os.path.dirname(__file__)

    # Read users
    users = {}
    with open(os.path.join(base, "users.csv"), newline="") as f:
        for row in csv.DictReader(f):
            uid = int(row["id"])
            users[uid] = {"name": row["name"], "department": row["department"]}

    # Aggregate orders
    order_counts = {}
    order_totals = {}
    with open(os.path.join(base, "orders.csv"), newline="") as f:
        for row in csv.DictReader(f):
            uid = int(row["user_id"])
            order_counts[uid] = order_counts.get(uid, 0) + 1
            order_totals[uid] = order_totals.get(uid, 0.0) + float(row["amount"])

    # Aggregate reviews
    review_sums = {}
    review_counts = {}
    with open(os.path.join(base, "reviews.csv"), newline="") as f:
        for row in csv.DictReader(f):
            uid = int(row["user_id"])
            review_sums[uid] = review_sums.get(uid, 0.0) + float(row["rating"])
            review_counts[uid] = review_counts.get(uid, 0) + 1

    # Build expected
    expected = {}
    for uid in sorted(users.keys()):
        u = users[uid]
        to = order_counts.get(uid, 0)
        ta = round(order_totals.get(uid, 0.0), 2)
        rc = review_counts.get(uid, 0)
        ar = round(review_sums.get(uid, 0.0) / rc, 2) if rc > 0 else 0.0
        expected[uid] = {
            "user_id": str(uid),
            "name": u["name"],
            "department": u["department"],
            "total_orders": str(to),
            "total_amount": f"{ta:.2f}",
            "avg_rating": f"{ar:.2f}",
        }

    # Read joined.csv
    with open(joined_path, newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames
        expected_headers = ["user_id", "name", "department", "total_orders", "total_amount", "avg_rating"]
        if headers != expected_headers:
            return f"FAIL: headers mismatch. Got {headers}, expected {expected_headers}"

        rows = list(reader)

    if len(rows) != 10:
        return f"FAIL: expected 10 rows, got {len(rows)}"

    # Check sorted by user_id
    user_ids = [int(r["user_id"]) for r in rows]
    if user_ids != sorted(user_ids):
        return "FAIL: rows not sorted by user_id ascending"

    for row in rows:
        uid = int(row["user_id"])
        if uid not in expected:
            return f"FAIL: unexpected user_id {uid}"
        exp = expected[uid]
        for key in expected_headers:
            got = row[key].strip()
            want = exp[key]
            # Allow flexible float comparison
            try:
                if abs(float(got) - float(want)) > 0.011:
                    return f"FAIL: user_id={uid} field={key}: got '{got}', expected '{want}'"
            except ValueError:
                if got != want:
                    return f"FAIL: user_id={uid} field={key}: got '{got}', expected '{want}'"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
