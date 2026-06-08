"""
User model with validation.

Contains 2 bugs:
  BUG 1 - Email regex is wrong: it rejects valid emails with dots in the
           local part (e.g., "john.doe@example.com") because the regex
           character class is missing the dot.
  BUG 2 - Age validation has an off-by-one error: it rejects age 18 even
           though 18 should be the minimum valid age.
"""

from __future__ import annotations
import re
from dataclasses import dataclass, field


# BUG 1: the character class [a-zA-Z0-9_] is missing the literal dot,
# so emails like "first.last@domain.com" are rejected.
_EMAIL_RE = re.compile(r"^[a-zA-Z0-9_]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")


class ValidationError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__(", ".join(errors))


@dataclass
class User:
    name: str
    email: str
    age: int
    id: int | None = field(default=None)

    def validate(self) -> list[str]:
        """Return a list of validation error strings (empty = valid)."""
        errors: list[str] = []

        # Name must be non-empty
        if not self.name or not self.name.strip():
            errors.append("name is required")

        # Email format check  (BUG 1 is here -- regex above)
        if not _EMAIL_RE.match(self.email):
            errors.append("invalid email format")

        # BUG 2: should be  age < 18  but uses  age <= 18
        #        so age=18 is wrongly rejected.
        if self.age <= 18 or self.age > 120:
            errors.append("age must be between 18 and 120")

        return errors

    def is_valid(self) -> bool:
        return len(self.validate()) == 0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "age": self.age,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "User":
        return cls(
            name=data.get("name", ""),
            email=data.get("email", ""),
            age=data.get("age", 0),
            id=data.get("id"),
        )
