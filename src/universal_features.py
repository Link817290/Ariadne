"""Universal feature extraction: scene-agnostic action taxonomy.

Problem: SWE-agent features (find_file, open, edit) don't exist in other scenes.
Solution: Map domain-specific actions to universal behavioral categories.

Universal taxonomy:
  GATHER     - acquiring information (read_file, search, browse, query_api)
  MODIFY     - changing artifacts (edit_file, write_file, create, update_db)
  VERIFY     - checking results (validate, test, assert, compare)
  NAVIGATE   - moving around (scroll, goto, cd, switch_tab)
  REASON     - thinking/planning (think, plan, summarize)
  EXECUTE    - running operations (run_command, call_api, submit)

This lets the same ORM work across:
  - Code agents (SWE-bench): open→GATHER, edit→MODIFY, pytest→VERIFY
  - Web agents (WebArena): click_link→NAVIGATE, fill_form→MODIFY, check_text→VERIFY
  - API agents (ToolBench): call_api→EXECUTE, read_response→GATHER
  - Desktop agents (OSWorld): open_file→GATHER, type_text→MODIFY
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np


# ═══════════════════════════════════════════════════════════════════════
# Domain-specific → Universal action mapping
# ═══════════════════════════════════════════════════════════════════════

UNIVERSAL_CATEGORIES = ["GATHER", "MODIFY", "VERIFY", "NAVIGATE", "REASON", "EXECUTE"]

# SWE-agent mapping
SWEAGENT_MAP = {
    "search": "GATHER",
    "read_file": "GATHER",
    "edit_file": "MODIFY",
    "write_file": "MODIFY",
    "validate": "VERIFY",
    "run_command": "EXECUTE",
    "think": "REASON",
    "finish": "EXECUTE",
}

# WebArena mapping (browser agents)
WEBARENA_MAP = {
    "click": "NAVIGATE",
    "type": "MODIFY",
    "scroll": "NAVIGATE",
    "goto": "NAVIGATE",
    "select_option": "MODIFY",
    "check": "VERIFY",
    "go_back": "NAVIGATE",
    "fill_form": "MODIFY",
    "submit_form": "EXECUTE",
    "read_text": "GATHER",
    "screenshot": "GATHER",
}

# ToolBench mapping (API agents)
TOOLBENCH_MAP = {
    "api_call": "EXECUTE",
    "read_response": "GATHER",
    "parse_json": "GATHER",
    "think": "REASON",
    "plan": "REASON",
    "search_api": "GATHER",
    "validate_result": "VERIFY",
    "format_output": "MODIFY",
}

# OSWorld mapping (desktop agents)
OSWORLD_MAP = {
    "click": "NAVIGATE",
    "type_text": "MODIFY",
    "open_file": "GATHER",
    "save_file": "MODIFY",
    "run_program": "EXECUTE",
    "read_screen": "GATHER",
    "screenshot": "GATHER",
    "drag": "NAVIGATE",
    "keyboard_shortcut": "EXECUTE",
    "verify_content": "VERIFY",
}

DOMAIN_MAPS = {
    "swe-agent": SWEAGENT_MAP,
    "webarena": WEBARENA_MAP,
    "toolbench": TOOLBENCH_MAP,
    "osworld": OSWORLD_MAP,
}


def map_action(action_type: str, domain: str = "swe-agent") -> str:
    """Map a domain-specific action to universal category."""
    mapping = DOMAIN_MAPS.get(domain, SWEAGENT_MAP)
    return mapping.get(action_type, "EXECUTE")


# ═══════════════════════════════════════════════════════════════════════
# Universal feature extraction
# ═══════════════════════════════════════════════════════════════════════

def extract_universal_features(steps: list[dict], domain: str = "swe-agent") -> dict:
    """Extract scene-agnostic features from any agent trajectory.

    These features capture behavioral patterns that generalize across domains:
      - Information gathering before modifying (GATHER → MODIFY pattern)
      - Verification after modification (MODIFY → VERIFY pattern)
      - Error recovery behavior
      - Action diversity and repetition
      - Phase progression (GATHER-heavy early → MODIFY-heavy late)
    """
    n = len(steps)
    if n == 0:
        return {}

    # Map all actions to universal categories
    categories = [map_action(s["action_type"], domain) for s in steps]
    errors = [s["observation"]["has_error"] for s in steps]

    f = {"num_steps": n}

    # Category counts
    cat_counts = defaultdict(int)
    for c in categories:
        cat_counts[c] += 1
    for cat in UNIVERSAL_CATEGORIES:
        f[f"n_{cat}"] = cat_counts[cat]
        f[f"r_{cat}"] = cat_counts[cat] / n

    # Error stats
    f["num_errors"] = sum(errors)
    f["error_ratio"] = sum(errors) / n

    # ── Universal behavioral patterns ──

    # Pattern: GATHER before MODIFY (information-first approach)
    gather_then_modify = 0
    for i in range(1, n):
        if categories[i-1] == "GATHER" and categories[i] == "MODIFY":
            gather_then_modify += 1
    f["gather_before_modify"] = gather_then_modify

    # Pattern: MODIFY before GATHER (blind modification)
    modify_before_gather = 0
    for i in range(1, n):
        if categories[i-1] == "MODIFY" and categories[i] == "GATHER":
            modify_before_gather += 1
    f["modify_then_gather"] = modify_before_gather

    # Pattern: MODIFY then VERIFY (good practice)
    modify_then_verify = 0
    for i in range(1, n):
        if categories[i-1] == "MODIFY" and categories[i] == "VERIFY":
            modify_then_verify += 1
    f["modify_then_verify"] = modify_then_verify

    # Pattern: Error then same action (blind retry)
    error_retry = 0
    for i in range(1, n):
        if errors[i-1] and categories[i] == categories[i-1]:
            error_retry += 1
    f["error_retry"] = error_retry

    # Max consecutive same category
    max_repeat = 1
    cur = 1
    for i in range(1, n):
        if categories[i] == categories[i-1]:
            cur += 1
            max_repeat = max(max_repeat, cur)
        else:
            cur = 1
    f["max_consecutive"] = max_repeat

    # Action diversity: unique categories used / total possible
    f["action_diversity"] = len(set(categories)) / len(UNIVERSAL_CATEGORIES)

    # Phase analysis: first half vs second half
    half = n // 2
    first_half_cats = categories[:half] if half > 0 else categories
    second_half_cats = categories[half:] if half > 0 else []

    f["gather_early_ratio"] = sum(1 for c in first_half_cats if c == "GATHER") / max(len(first_half_cats), 1)
    f["modify_late_ratio"] = sum(1 for c in second_half_cats if c == "MODIFY") / max(len(second_half_cats), 1)
    f["verify_exists"] = int("VERIFY" in categories)

    # Reasoning presence
    f["has_reasoning"] = int("REASON" in categories)
    f["reason_ratio"] = cat_counts["REASON"] / n

    return f


UNIVERSAL_FEATURE_COLS = [
    "num_steps",
    *[f"n_{cat}" for cat in UNIVERSAL_CATEGORIES],
    *[f"r_{cat}" for cat in UNIVERSAL_CATEGORIES],
    "num_errors", "error_ratio",
    "gather_before_modify", "modify_then_gather", "modify_then_verify",
    "error_retry", "max_consecutive", "action_diversity",
    "gather_early_ratio", "modify_late_ratio",
    "verify_exists", "has_reasoning", "reason_ratio",
]
