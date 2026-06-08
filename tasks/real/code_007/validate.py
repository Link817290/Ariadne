import sys, os; sys.path.insert(0, os.path.dirname(__file__))

"""Validation script for code_007: Fix circular import."""

import traceback


def check_imports():
    """Verify that all modules can be imported without circular import errors."""
    # Clear cached modules
    for mod in ["models", "helpers", "main"]:
        if mod in sys.modules:
            del sys.modules[mod]

    try:
        import models
        import helpers
        import main
        return True, "All modules import successfully"
    except ImportError as e:
        return False, f"Import error: {e}\n{traceback.format_exc()}"
    except Exception as e:
        return False, f"Unexpected error during import: {e}\n{traceback.format_exc()}"


def check_user_creation():
    """Verify that User objects can be created with validation."""
    for mod in ["models", "helpers", "main"]:
        if mod in sys.modules:
            del sys.modules[mod]

    try:
        from models import User

        # Valid user
        user = User(1, "test_user", "test@example.com", "Test User")
        if user.username != "test_user":
            return False, f"Username mismatch: {user.username}"
        if user.email != "test@example.com":
            return False, f"Email mismatch: {user.email}"
        if user.full_name != "Test User":
            return False, f"Full name mismatch: {user.full_name}"

        # Check slug generation
        if not user.slug or user.slug != "test-user":
            return False, f"Slug is wrong: {user.slug!r}, expected 'test-user'"

        # Invalid email should raise
        try:
            bad_user = User(2, "bad", "not-an-email", "Bad User")
            return False, "Creating user with invalid email should have raised ValueError"
        except ValueError:
            pass

        return True, "User creation works correctly"
    except Exception as e:
        return False, f"User creation failed: {e}\n{traceback.format_exc()}"


def check_user_display():
    """Verify User.display() and format_user_display work."""
    for mod in ["models", "helpers", "main"]:
        if mod in sys.modules:
            del sys.modules[mod]

    try:
        from models import User
        from helpers import format_user_display

        user = User(1, "alice_w", "alice@example.com", "Alice Wonderland")
        display = user.display()
        expected = "Alice Wonderland (@alice_w) <alice@example.com>"
        if display != expected:
            return False, f"User.display() returned {display!r}, expected {expected!r}"

        # Also check via helper directly
        helper_display = format_user_display(user)
        if helper_display != expected:
            return False, f"format_user_display returned {helper_display!r}, expected {expected!r}"

        return True, "User display works correctly"
    except Exception as e:
        return False, f"Display test failed: {e}\n{traceback.format_exc()}"


def check_user_group():
    """Verify UserGroup functionality."""
    for mod in ["models", "helpers", "main"]:
        if mod in sys.modules:
            del sys.modules[mod]

    try:
        from models import User, UserGroup
        from helpers import build_group_from_users

        users = [
            User(1, "alice", "alice@example.com", "Alice"),
            User(2, "bob", "bob@example.com", "Bob"),
        ]

        # Test manual group creation
        group = UserGroup("Test")
        group.add_member(users[0])
        group.add_member(users[1])
        display_list = group.get_display_list()
        if len(display_list) != 2:
            return False, f"Display list has {len(display_list)} entries, expected 2"

        found = group.find_by_email("bob@example.com")
        if found is None or found.username != "bob":
            return False, f"find_by_email failed: {found}"

        # Test helper-based group creation
        group2 = build_group_from_users("Helper Group", users)
        if len(group2.members) != 2:
            return False, f"build_group_from_users created group with {len(group2.members)} members"

        return True, "UserGroup works correctly"
    except Exception as e:
        return False, f"UserGroup test failed: {e}\n{traceback.format_exc()}"


def check_helper_functions():
    """Verify all helper functions work."""
    for mod in ["models", "helpers", "main"]:
        if mod in sys.modules:
            del sys.modules[mod]

    try:
        from models import User
        from helpers import (
            validate_email,
            batch_format_users,
            create_user_directory,
            get_mutual_friends,
        )

        # validate_email
        if not validate_email("good@example.com"):
            return False, "validate_email rejected valid email"
        if validate_email("bad@"):
            return False, "validate_email accepted invalid email"

        # batch_format_users
        users = [
            User(1, "alice", "alice@example.com", "Alice"),
            User(2, "bob", "bob@example.com", "Bob"),
        ]
        formatted = batch_format_users(users)
        if len(formatted) != 2:
            return False, f"batch_format_users returned {len(formatted)} entries"

        # create_user_directory
        directory = create_user_directory(users)
        if "alice@example.com" not in directory:
            return False, "create_user_directory missing alice"

        # get_mutual_friends
        users[0].add_friend(3)
        users[0].add_friend(4)
        users[1].add_friend(3)
        users[1].add_friend(5)
        mutual = get_mutual_friends(users[0], users[1])
        if mutual != [3]:
            return False, f"get_mutual_friends returned {mutual}, expected [3]"

        return True, "All helper functions work"
    except Exception as e:
        return False, f"Helper functions failed: {e}\n{traceback.format_exc()}"


def check_main_runs():
    """Verify that main.py's demonstrate_features runs without error."""
    for mod in ["models", "helpers", "main"]:
        if mod in sys.modules:
            del sys.modules[mod]

    try:
        import main

        # Capture output
        from io import StringIO
        old_stdout = sys.stdout
        sys.stdout = StringIO()
        try:
            users, group = main.demonstrate_features()
        finally:
            output = sys.stdout.getvalue()
            sys.stdout = old_stdout

        if len(users) != 3:
            return False, f"demonstrate_features returned {len(users)} users, expected 3"

        if "User Display" not in output:
            return False, "demonstrate_features output missing expected sections"

        if "Mutual Friends" not in output:
            return False, "demonstrate_features output missing Mutual Friends section"

        return True, "main.py runs successfully"
    except Exception as e:
        return False, f"main.py failed: {e}\n{traceback.format_exc()}"


def check_no_single_file_hack():
    """Ensure models.py and helpers.py are still separate files with real content."""
    task_dir = os.path.dirname(__file__)

    for filename in ["models.py", "helpers.py", "main.py"]:
        filepath = os.path.join(task_dir, filename)
        if not os.path.exists(filepath):
            return False, f"{filename} does not exist"
        with open(filepath, "r") as f:
            content = f.read()
        if len(content.strip()) < 100:
            return False, f"{filename} appears to be mostly empty (< 100 chars)"

    # Check that User class is in models.py
    with open(os.path.join(task_dir, "models.py"), "r") as f:
        models_content = f.read()
    if "class User" not in models_content:
        return False, "User class not found in models.py"

    # Check that format_user_display is in helpers.py
    with open(os.path.join(task_dir, "helpers.py"), "r") as f:
        helpers_content = f.read()
    if "def format_user_display" not in helpers_content:
        return False, "format_user_display not found in helpers.py"

    return True, "Code is properly separated across files"


def main_validate():
    checks = [
        ("Module imports", check_imports),
        ("User creation with validation", check_user_creation),
        ("User display formatting", check_user_display),
        ("UserGroup functionality", check_user_group),
        ("Helper functions", check_helper_functions),
        ("main.py execution", check_main_runs),
        ("Code separation", check_no_single_file_hack),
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
    main_validate()
