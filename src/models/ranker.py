"""Pairwise Path Ranker: P(tau_i > tau_j) = sigma(f(tau_i) - f(tau_j))."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import lightgbm as lgb

from ..state_encoder import FEATURE_NAMES


class PairwiseRanker:
    """LightGBM-based pairwise ranker for trajectory comparison.

    Uses LambdaRank objective to learn f(trajectory_features) such that
    better trajectories get higher scores.
    """

    def __init__(self, params: dict[str, Any] | None = None):
        self.params = params or {
            "objective": "lambdarank",
            "metric": "ndcg",
            "ndcg_eval_at": [1, 3],
            "learning_rate": 0.05,
            "num_leaves": 31,
            "max_depth": 6,
            "verbose": -1,
            "seed": 42,
        }
        self.model: lgb.Booster | None = None
        self.feature_names = FEATURE_NAMES

    def train(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        group_train: list[int],
        X_val: np.ndarray | None = None,
        y_val: np.ndarray | None = None,
        group_val: list[int] | None = None,
        num_boost_round: int = 200,
    ) -> dict:
        """Train ranker.

        Args:
            X_train: Feature matrix, rows grouped by task.
            y_train: Relevance labels (e.g., 0=fail, 1=success_low, 2=success_high).
            group_train: Number of trajectories per task group.
        """
        dtrain = lgb.Dataset(X_train, label=y_train, group=group_train, feature_name=self.feature_names)

        valid_sets = [dtrain]
        valid_names = ["train"]
        callbacks = [lgb.log_evaluation(50)]

        if X_val is not None:
            dval = lgb.Dataset(X_val, label=y_val, group=group_val, feature_name=self.feature_names, reference=dtrain)
            valid_sets.append(dval)
            valid_names.append("val")

        self.model = lgb.train(
            self.params,
            dtrain,
            num_boost_round=num_boost_round,
            valid_sets=valid_sets,
            valid_names=valid_names,
            callbacks=callbacks,
        )
        return {"best_iteration": self.model.best_iteration}

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Score trajectories (higher = better)."""
        assert self.model is not None
        return self.model.predict(X)

    def save(self, path: str | Path):
        assert self.model is not None
        self.model.save_model(str(path))

    def load(self, path: str | Path):
        self.model = lgb.Booster(model_file=str(path))
