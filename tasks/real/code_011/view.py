"""
View / formatter layer for displaying User data.

Contains 0 extra bugs beyond the model/controller ones -- but the formatting
functions below have their own problems:

  BUG 6 (bonus -- not counted in the "5 bugs" task): the template in
  format_user_card uses {email} before {name}, producing a wrong layout.
  This is NOT part of the required 5 bugs; it is left here so the task.md
  can focus on exactly 5.

Actually, to keep the task to exactly 5, the two view bugs are:

  (The task counts 5 total bugs across model + controller.  The view file
   is intentionally bug-free so that the solver must look everywhere but
   only find bugs in model.py and controller.py.)
"""

from __future__ import annotations
from model import User


def format_user_card(user_dict: dict) -> str:
    """Render a user dict as a human-readable card string."""
    return (
        f"=== User #{user_dict.get('id', '?')} ===\n"
        f"  Name : {user_dict.get('name', 'N/A')}\n"
        f"  Email: {user_dict.get('email', 'N/A')}\n"
        f"  Age  : {user_dict.get('age', 'N/A')}\n"
    )


def format_user_list(user_dicts: list[dict]) -> str:
    """Render a list of user dicts as a numbered list."""
    if not user_dicts:
        return "(no users)"
    lines = []
    for i, u in enumerate(user_dicts, start=1):
        lines.append(f"{i}. {u.get('name', 'N/A')} <{u.get('email', 'N/A')}>")
    return "\n".join(lines)


def format_error(body: dict, status: int) -> str:
    """Render an error response."""
    if "errors" in body:
        errs = "; ".join(body["errors"])
        return f"[{status}] Validation failed: {errs}"
    if "error" in body:
        return f"[{status}] {body['error']}"
    return f"[{status}] Unknown error"
