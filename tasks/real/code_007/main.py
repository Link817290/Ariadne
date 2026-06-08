"""Main application entry point."""

from models import User, UserGroup
from helpers import (
    format_user_display,
    validate_email,
    batch_format_users,
    create_user_directory,
    build_group_from_users,
    get_mutual_friends,
)


def create_sample_users():
    """Create a set of sample users for demonstration."""
    alice = User(1, "alice_w", "alice@example.com", "Alice Wonderland")
    bob = User(2, "bob_builder", "bob@example.com", "Bob Builder")
    charlie = User(3, "charlie_choc", "charlie@example.com", "Charlie Chocolate")

    alice.add_friend(2)
    alice.add_friend(3)
    bob.add_friend(1)
    bob.add_friend(3)
    charlie.add_friend(1)

    return [alice, bob, charlie]


def demonstrate_features():
    """Run through all features to demonstrate functionality."""
    users = create_sample_users()
    alice, bob, charlie = users

    # Display formatting
    print("=== User Display ===")
    for user in users:
        print(f"  {user.display()}")

    # Batch formatting
    print("\n=== Batch Format ===")
    formatted = batch_format_users(users)
    for line in formatted:
        print(f"  {line}")

    # User directory
    print("\n=== User Directory ===")
    directory = create_user_directory(users)
    for email, user in directory.items():
        print(f"  {email} -> {user}")

    # Groups
    print("\n=== User Group ===")
    group = build_group_from_users("Test Group", users)
    display_list = group.get_display_list()
    for entry in display_list:
        print(f"  {entry}")

    found = group.find_by_email("bob@example.com")
    print(f"  Found by email: {found}")

    # Mutual friends
    print("\n=== Mutual Friends ===")
    mutual = get_mutual_friends(alice, bob)
    print(f"  Alice & Bob mutual friends: {mutual}")

    # Email validation
    print("\n=== Email Validation ===")
    test_emails = ["good@example.com", "bad@", "also.good@test.org", "@nope.com"]
    for email in test_emails:
        valid = validate_email(email)
        print(f"  {email}: {'valid' if valid else 'invalid'}")

    # User dicts
    print("\n=== User Dicts ===")
    for user in users:
        d = user.to_dict()
        print(f"  {d['username']}: slug={d['slug']}, friends={d['friends']}")

    return users, group


if __name__ == "__main__":
    demonstrate_features()
