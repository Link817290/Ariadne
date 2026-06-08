"""Helper functions for file management."""

import os
import shutil
from datetime import datetime


def get_file_age_days(filepath: str) -> int:
    """Get the age of a file in days."""
    mtime = os.path.getmtime(filepath)
    age = datetime.now() - datetime.fromtimestamp(mtime)
    return age.days


def safe_copy(src: str, dst: str) -> bool:
    """Copy a file, creating parent directories as needed."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    return True
