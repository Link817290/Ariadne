"""Encode state and action into flat feature vectors for tabular models."""

from __future__ import annotations

import numpy as np

from .schema import State, CandidateAction, ActionType

# Ordered action types for one-hot encoding
ACTION_TYPES = [e.value for e in ActionType]
ACTION_TYPE_TO_IDX = {a: i for i, a in enumerate(ACTION_TYPES)}

STATE_FEATURE_NAMES = [
    "num_tool_calls",
    "num_failed_tool_calls",
    "num_file_reads",
    "num_file_writes",
    "num_commands",
    "num_browser_actions",
    "num_llm_calls",
    "num_validations",
    "has_plan",
    "has_observation",
    "has_artifact",
    "has_error",
    "validation_passed_so_far",
    "repeated_action_count",
    "progress_score",
    "uncertainty_score",
    "risk_score",
    "cost_so_far",
    "fail_ratio",  # derived: failed / (total + 1)
    "step_efficiency",  # derived: progress / (steps + 1)
]

ACTION_FEATURE_NAMES = [
    "estimated_cost",
    "estimated_risk",
    "expected_info_gain",
    "is_destructive",
    "requires_external_call",
    "requires_user_input",
] + [f"atype_{a}" for a in ACTION_TYPES]

FEATURE_NAMES = STATE_FEATURE_NAMES + ACTION_FEATURE_NAMES


def encode_state(state: State | dict, step: int = 0) -> np.ndarray:
    """Encode state into a flat numpy array."""
    if isinstance(state, dict):
        s = state
    else:
        s = state.__dict__

    fail_ratio = s.get("num_failed_tool_calls", 0) / (s.get("num_tool_calls", 0) + 1)
    step_efficiency = s.get("progress_score", 0) / (step + 1)

    return np.array([
        s.get("num_tool_calls", 0),
        s.get("num_failed_tool_calls", 0),
        s.get("num_file_reads", 0),
        s.get("num_file_writes", 0),
        s.get("num_commands", 0),
        s.get("num_browser_actions", 0),
        s.get("num_llm_calls", 0),
        s.get("num_validations", 0),
        float(s.get("has_plan", False)),
        float(s.get("has_observation", True)),
        float(s.get("has_artifact", False)),
        float(s.get("has_error", False)),
        float(s.get("validation_passed_so_far", False)),
        s.get("repeated_action_count", 0),
        s.get("progress_score", 0.0),
        s.get("uncertainty_score", 0.5),
        s.get("risk_score", 0.0),
        s.get("cost_so_far", 0.0),
        fail_ratio,
        step_efficiency,
    ], dtype=np.float32)


def encode_action(action: CandidateAction | dict) -> np.ndarray:
    """Encode action into a flat numpy array."""
    if isinstance(action, dict):
        a = action
    else:
        a = action.__dict__

    base = np.array([
        a.get("estimated_cost", 0.0),
        a.get("estimated_risk", 0.0),
        a.get("expected_info_gain", 0.0),
        float(a.get("is_destructive", False)),
        float(a.get("requires_external_call", False)),
        float(a.get("requires_user_input", False)),
    ], dtype=np.float32)

    # One-hot action type
    onehot = np.zeros(len(ACTION_TYPES), dtype=np.float32)
    atype = a.get("action_type", "")
    if atype in ACTION_TYPE_TO_IDX:
        onehot[ACTION_TYPE_TO_IDX[atype]] = 1.0

    return np.concatenate([base, onehot])


def encode_state_action(state: State | dict, action: CandidateAction | dict, step: int = 0) -> np.ndarray:
    """Encode (s, a) pair into a single feature vector."""
    return np.concatenate([encode_state(state, step), encode_action(action)])
