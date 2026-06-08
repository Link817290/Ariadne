"""Outcome Reward Model (ORM): trajectory-level success prediction.

Predicts P(success | trajectory) using behavioral + sequence features.
No gold-answer features. Everything is observable by the agent at inference time.

Reference: SWE-RM (ICML 2025), standard ORM formulation.

Features:
  - Step counts: num_reads, num_edits, num_errors, etc.
  - Sequence patterns: read_then_edit_count, error_retry_count, consecutive_same_action
  - Ratios: error_ratio, search_hit_ratio
  - Temporal: steps_since_last_edit, steps_since_last_error
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.metrics import roc_auc_score, brier_score_loss
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression


ACTION_TYPES = ["think", "search", "read_file", "edit_file", "write_file",
                "validate", "run_command", "finish"]


def extract_trajectory_features(traj: dict) -> dict:
    """Extract ORM features from a full trajectory.

    Returns one feature vector per trajectory (not per step).
    """
    steps = traj["steps"]
    n = len(steps)
    if n == 0:
        return {}

    f = {"num_steps": n}

    # Action counts
    action_counts = defaultdict(int)
    for s in steps:
        action_counts[s["action_type"]] += 1
    for at in ACTION_TYPES:
        f[f"n_{at}"] = action_counts[at]

    # Error stats
    errors = [s for s in steps if s["observation"]["has_error"]]
    f["num_errors"] = len(errors)
    f["error_ratio"] = len(errors) / n

    # Sequence patterns
    read_then_edit = 0
    error_retry = 0
    max_consecutive = 1
    cur_consecutive = 1
    for i in range(1, n):
        if steps[i-1]["action_type"] == "read_file" and steps[i]["action_type"] == "edit_file":
            read_then_edit += 1
        if steps[i-1]["observation"]["has_error"] and steps[i]["action_type"] == steps[i-1]["action_type"]:
            error_retry += 1
        if steps[i]["action_type"] == steps[i-1]["action_type"]:
            cur_consecutive += 1
            max_consecutive = max(max_consecutive, cur_consecutive)
        else:
            cur_consecutive = 1

    f["read_then_edit"] = read_then_edit
    f["error_retry"] = error_retry
    f["max_consecutive"] = max_consecutive

    # Search effectiveness
    searches = [s for s in steps if s["action_type"] == "search"]
    if searches:
        f["search_hit_ratio"] = sum(1 for s in searches if s["observation"]["matches"] > 0) / len(searches)
    else:
        f["search_hit_ratio"] = 0.0

    # Phase analysis: what fraction of edits happen in second half?
    edits_first_half = sum(1 for i, s in enumerate(steps[:n//2]) if s["action_type"] == "edit_file")
    edits_second_half = sum(1 for i, s in enumerate(steps[n//2:]) if s["action_type"] == "edit_file")
    f["late_edit_ratio"] = edits_second_half / (edits_first_half + edits_second_half + 1)

    # Did agent ever validate?
    f["has_validated"] = int(any(s["action_type"] == "validate" for s in steps))

    # Did agent finish (submit)?
    f["has_submitted"] = int(any(s["action_type"] == "finish" for s in steps))

    # Reasoning quality proxy
    reasoning_lengths = [len(s.get("reasoning", "")) for s in steps]
    f["avg_reasoning_len"] = np.mean(reasoning_lengths) if reasoning_lengths else 0
    f["total_reasoning_len"] = sum(reasoning_lengths)

    return f


FEATURE_COLS = [
    "num_steps",
    *[f"n_{at}" for at in ACTION_TYPES],
    "num_errors", "error_ratio",
    "read_then_edit", "error_retry", "max_consecutive",
    "search_hit_ratio", "late_edit_ratio",
    "has_validated", "has_submitted",
    "avg_reasoning_len", "total_reasoning_len",
]


class ORM:
    """Outcome Reward Model: P(success | trajectory)."""

    def __init__(self):
        self.model = None
        self.calibrator = None

    def build_dataset(self, trajs: list[dict]) -> pd.DataFrame:
        """Convert trajectories to feature DataFrame."""
        rows = []
        for t in trajs:
            feat = extract_trajectory_features(t)
            if feat:
                feat["final_success"] = int(t["final_success"])
                feat["instance_id"] = t["instance_id"]
                feat["trajectory_id"] = f"{t['instance_id']}_{t['model']}"
                rows.append(feat)
        return pd.DataFrame(rows).fillna(0)

    def train(self, df: pd.DataFrame, feature_cols: list[str] = None):
        """Train ORM with Platt scaling calibration."""
        cols = feature_cols or FEATURE_COLS
        available = [c for c in cols if c in df.columns]

        X = df[available].values.astype(np.float32)
        y = df["final_success"].values.astype(np.float32)

        # Train LightGBM
        params = {
            "objective": "binary", "metric": "auc",
            "learning_rate": 0.05, "num_leaves": 31, "max_depth": 6,
            "min_child_samples": 20, "subsample": 0.8, "colsample_bytree": 0.8,
            "verbose": -1, "seed": 42, "is_unbalance": True,
        }
        dtrain = lgb.Dataset(X, label=y, feature_name=available)
        self.model = lgb.train(params, dtrain, num_boost_round=300,
                               callbacks=[lgb.log_evaluation(0)])

        # Platt scaling for calibration (fixes H3)
        raw_scores = self.model.predict(X).reshape(-1, 1)
        # Round soft labels to binary for calibrator fitting
        y_binary = (y >= 0.5).astype(int)
        if len(np.unique(y_binary)) >= 2:
            self.calibrator = LogisticRegression(C=1.0, max_iter=1000)
            self.calibrator.fit(raw_scores, y_binary)
        else:
            self.calibrator = None

        self._feature_cols = available

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """Predict calibrated P(success) for each trajectory."""
        X = df[self._feature_cols].values.astype(np.float32)
        raw = self.model.predict(X)
        if self.calibrator:
            return self.calibrator.predict_proba(raw.reshape(-1, 1))[:, 1]
        return raw

    def feature_importance(self) -> list[tuple[str, float]]:
        fi = zip(self._feature_cols, self.model.feature_importance(importance_type="gain"))
        return sorted(fi, key=lambda x: -x[1])

    def save(self, path: str):
        self.model.save_model(path)

    def load(self, path: str):
        self.model = lgb.Booster(model_file=path)
