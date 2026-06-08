"""Data models for the application."""

from typing import Optional, List
from helpers import format_user_display, validate_email, generate_user_slug


class User:
    """Represents an application user."""

    def __init__(self, user_id: int, username: str, email: str, full_name: Optional[str] = None):
        if not validate_email(email):
            raise ValueError(f"Invalid email: {email}")
        self.user_id = user_id
        self.username = username
        self.email = email
        self.full_name = full_name or username
        self.slug = generate_user_slug(self)
        self._friends: List[int] = []

    def display(self) -> str:
        """Get a formatted display string for this user."""
        return format_user_display(self)

    def add_friend(self, friend_id: int) -> None:
        """Add a friend by user ID."""
        if friend_id not in self._friends:
            self._friends.append(friend_id)

    def get_friends(self) -> List[int]:
        return list(self._friends)

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "username": self.username,
            "email": self.email,
            "full_name": self.full_name,
            "slug": self.slug,
            "friends": self._friends,
        }

    def __repr__(self) -> str:
        return f"User(id={self.user_id}, username={self.username!r})"


class UserGroup:
    """Represents a group of users."""

    def __init__(self, name: str):
        self.name = name
        self.members: List[User] = []

    def add_member(self, user: User) -> None:
        self.members.append(user)

    def get_display_list(self) -> List[str]:
        """Get formatted display strings for all members."""
        return [format_user_display(m) for m in self.members]

    def find_by_email(self, email: str) -> Optional[User]:
        for member in self.members:
            if member.email == email:
                return member
        return None
