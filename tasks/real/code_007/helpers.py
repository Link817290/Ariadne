"""Helper functions for user operations."""

import re
from typing import List, Dict
from models import User, UserGroup


def format_user_display(user: "User") -> str:
    """Format a user object for display.

    Shows full name with username in parentheses, plus email.
    """
    return f"{user.full_name} (@{user.username}) <{user.email}>"


def validate_email(email: str) -> bool:
    """Check if an email address is superficially valid."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def generate_user_slug(user: "User") -> str:
    """Generate a URL-friendly slug from a user's username."""
    slug = user.username.lower().strip()
    slug = re.sub(r'[^a-z0-9]+', '-', slug)
    slug = slug.strip('-')
    return slug


def batch_format_users(users: List["User"]) -> List[str]:
    """Format a list of users for display."""
    return [format_user_display(u) for u in users]


def create_user_directory(users: List["User"]) -> Dict[str, "User"]:
    """Create a lookup directory mapping emails to users."""
    directory = {}
    for user in users:
        directory[user.email] = user
    return directory


def build_group_from_users(name: str, users: List["User"]) -> "UserGroup":
    """Create a UserGroup and populate it with users."""
    group = UserGroup(name)
    for user in users:
        group.add_member(user)
    return group


def get_mutual_friends(user_a: "User", user_b: "User") -> List[int]:
    """Find mutual friend IDs between two users."""
    friends_a = set(user_a.get_friends())
    friends_b = set(user_b.get_friends())
    return sorted(friends_a & friends_b)
