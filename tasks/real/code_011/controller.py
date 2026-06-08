"""
CRUD controller for User model.

Contains 3 bugs:
  BUG 3 - get_user does not check whether the user_id exists, causing a
           KeyError instead of returning (None, 404).
  BUG 4 - create_user returns status 200 instead of 201 on success.
  BUG 5 - update_user builds an updated User but never actually saves it
           back into the store, so the old data persists.
"""

from __future__ import annotations
from model import User, ValidationError


class UserController:
    """In-memory CRUD controller."""

    def __init__(self):
        self._store: dict[int, User] = {}
        self._next_id: int = 1

    # -- CREATE ---------------------------------------------------------------

    def create_user(self, data: dict) -> tuple[dict, int]:
        """
        Create a new user from *data* dict.

        Returns (response_body, status_code).
        On success: (user_dict, 201)
        On validation failure: ({"errors": [...]}, 400)
        """
        user = User.from_dict(data)
        errors = user.validate()
        if errors:
            return {"errors": errors}, 400

        user.id = self._next_id
        self._next_id += 1
        self._store[user.id] = user

        # BUG 4: should return 201 (Created), not 200
        return user.to_dict(), 200

    # -- READ -----------------------------------------------------------------

    def get_user(self, user_id: int) -> tuple[dict, int]:
        """
        Retrieve a user by id.

        Returns (user_dict, 200) or ({"error": "not found"}, 404).
        """
        # BUG 3: no check for missing key -- raises KeyError instead of
        #        returning the 404 tuple.
        user = self._store[user_id]
        return user.to_dict(), 200

    def list_users(self) -> tuple[list[dict], int]:
        """Return all users."""
        users = [u.to_dict() for u in self._store.values()]
        return users, 200

    # -- UPDATE ---------------------------------------------------------------

    def update_user(self, user_id: int, data: dict) -> tuple[dict, int]:
        """
        Update an existing user.

        Returns (updated_user_dict, 200), ({"errors": [...]}, 400),
        or ({"error": "not found"}, 404).
        """
        if user_id not in self._store:
            return {"error": "not found"}, 404

        existing = self._store[user_id]

        updated = User(
            name=data.get("name", existing.name),
            email=data.get("email", existing.email),
            age=data.get("age", existing.age),
            id=user_id,
        )

        errors = updated.validate()
        if errors:
            return {"errors": errors}, 400

        # BUG 5: the updated user is never written back to self._store.
        # Should be:  self._store[user_id] = updated
        # (line intentionally missing)

        return updated.to_dict(), 200

    # -- DELETE ---------------------------------------------------------------

    def delete_user(self, user_id: int) -> tuple[dict, int]:
        """Delete a user by id."""
        if user_id not in self._store:
            return {"error": "not found"}, 404
        del self._store[user_id]
        return {"deleted": True}, 200
