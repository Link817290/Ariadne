"""Validation tests for the 5-bug MVC app."""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

passed = 0
failed = 0


def check(name: str, condition: bool, detail: str = ""):
    global passed, failed
    if condition:
        print(f"  PASS: {name}")
        passed += 1
    else:
        msg = f"  FAIL: {name}"
        if detail:
            msg += f" -- {detail}"
        print(msg)
        failed += 1


# ---- Bug 1: Email regex should accept dots in local part ----
print("Bug 1: Email regex accepts dots in local part")
try:
    from model import User

    u = User(name="Jane", email="jane.doe@example.com", age=25)
    errors = u.validate()
    check("jane.doe@example.com is valid", len(errors) == 0, f"errors={errors}")

    u2 = User(name="Jane", email="first.middle.last@mail.co.uk", age=30)
    errors2 = u2.validate()
    check("first.middle.last@mail.co.uk is valid", len(errors2) == 0, f"errors={errors2}")

    # Still reject clearly invalid emails
    u3 = User(name="Jane", email="not-an-email", age=25)
    errors3 = u3.validate()
    check("'not-an-email' is rejected", any("email" in e for e in errors3))
except Exception as e:
    check("Bug 1 tests", False, str(e))

# ---- Bug 2: Age 18 should be accepted ----
print("Bug 2: Age 18 is accepted")
try:
    u = User(name="Young", email="young@example.com", age=18)
    errors = u.validate()
    check("age 18 is valid", len(errors) == 0, f"errors={errors}")

    u2 = User(name="Old", email="old@example.com", age=120)
    errors2 = u2.validate()
    check("age 120 is valid", len(errors2) == 0, f"errors={errors2}")

    u3 = User(name="Kid", email="kid@example.com", age=17)
    errors3 = u3.validate()
    check("age 17 is rejected", any("age" in e for e in errors3))

    u4 = User(name="Ancient", email="ancient@example.com", age=121)
    errors4 = u4.validate()
    check("age 121 is rejected", any("age" in e for e in errors4))
except Exception as e:
    check("Bug 2 tests", False, str(e))

# ---- Bug 3: get_user returns 404 for missing ID ----
print("Bug 3: get_user returns 404 for missing ID")
try:
    from controller import UserController

    ctrl = UserController()
    body, status = ctrl.get_user(9999)
    check("status is 404", status == 404, f"got status={status}")
    check("body has 'error' key", "error" in body, f"body={body}")
except KeyError:
    check("no KeyError raised", False, "KeyError was raised")
except Exception as e:
    check("Bug 3 tests", False, str(e))

# ---- Bug 4: create_user returns 201 ----
print("Bug 4: create_user returns 201")
try:
    ctrl = UserController()
    body, status = ctrl.create_user({
        "name": "Alice",
        "email": "alice@example.com",
        "age": 30,
    })
    check("status is 201", status == 201, f"got status={status}")
    check("body has user id", body.get("id") is not None, f"body={body}")
except Exception as e:
    check("Bug 4 tests", False, str(e))

# ---- Bug 5: update_user persists changes ----
print("Bug 5: update_user persists changes")
try:
    ctrl = UserController()
    ctrl.create_user({"name": "Bob", "email": "bob@example.com", "age": 25})

    # Update Bob's name
    body, status = ctrl.update_user(1, {"name": "Robert"})
    check("update returns 200", status == 200, f"got status={status}")
    check("update body has new name", body.get("name") == "Robert", f"body={body}")

    # Re-fetch and verify the change stuck
    body2, status2 = ctrl.get_user(1)
    check(
        "re-fetched user has updated name",
        body2.get("name") == "Robert",
        f"got name={body2.get('name')!r}",
    )

    # Update age and verify
    ctrl.update_user(1, {"age": 40})
    body3, _ = ctrl.get_user(1)
    check(
        "re-fetched user has updated age",
        body3.get("age") == 40,
        f"got age={body3.get('age')!r}",
    )
except Exception as e:
    check("Bug 5 tests", False, str(e))

# ---- Integration: full lifecycle ----
print("Integration: full CRUD lifecycle")
try:
    ctrl = UserController()

    # Create
    body, st = ctrl.create_user({"name": "Eve", "email": "eve@example.com", "age": 22})
    uid = body["id"]
    check("create lifecycle", st == 201)

    # Read
    body, st = ctrl.get_user(uid)
    check("read lifecycle", st == 200 and body["name"] == "Eve")

    # Update
    body, st = ctrl.update_user(uid, {"age": 23})
    check("update lifecycle", st == 200 and body["age"] == 23)

    # Verify update persisted
    body, st = ctrl.get_user(uid)
    check("update persisted", body["age"] == 23)

    # Delete
    body, st = ctrl.delete_user(uid)
    check("delete lifecycle", st == 200)

    # Verify deleted
    body, st = ctrl.get_user(uid)
    check("deleted is gone", st == 404)

    # Validation errors
    body, st = ctrl.create_user({"name": "", "email": "bad", "age": 10})
    check("validation rejects bad input", st == 400 and "errors" in body)
except Exception as e:
    check("Integration tests", False, str(e))

# ---- Summary ----
print()
total = passed + failed
print(f"Results: {passed}/{total} passed, {failed}/{total} failed")
if failed:
    print("FAIL")
    sys.exit(1)
else:
    print("PASS")
    sys.exit(0)
