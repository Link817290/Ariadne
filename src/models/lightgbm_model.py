"""LightGBM-based Q(s, a) model."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import lightgbm as lgb

from ..state_encoder import FEATURE_NAMES


class QModel:
    """Action value model: Q(s, a) = P(success | s, a)."""

    def __init__(self, params: dict[str, Any] | None = None):
        self.params = params or {
            "objective": "binary",
            "metric": "auc",
            "learning_rate": 0.05,
            "num_leaves": 31,
            "max_depth": 6,
            "min_child_samples": 10,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "verbose": -1,
            "seed": 42,
        }
        self.model: lgb.Booster | None = None
        self.feature_names = FEATURE_NAMES

    def train(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_val: np.ndarray | None = None,
        y_val: np.ndarray | None = None,
        num_boost_round: int = 300,
        early_stopping_rounds: int = 30,
    ) -> dict:
        """Train the model and return training log."""
        dtrain = lgb.Dataset(X_train, label=y_train, feature_name=self.feature_names)

        callbacks = [lgb.log_evaluation(50)]
        valid_sets = [dtrain]
        valid_names = ["train"]

        if X_val is not None and y_val is not None:
            dval = lgb.Dataset(X_val, label=y_val, feature_name=self.feature_names, reference=dtrain)
            valid_sets.append(dval)
            valid_names.append("val")
            callbacks.append(lgb.early_stopping(early_stopping_rounds))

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
        """Predict P(success | s, a)."""
        assert self.model is not None, "Model not trained"
        return self.model.predict(X)

    def feature_importance(self, importance_type: str = "gain") -> dict[str, float]:
        """Get feature importance as {name: score}."""
        assert self.model is not None
        scores = self.model.feature_importance(importance_type=importance_type)
        return dict(sorted(
            zip(self.feature_names, scores),
            key=lambda x: -x[1],
        ))

    def save(self, path: str | Path):
        assert self.model is not None
        self.model.save_model(str(path))

    def load(self, path: str | Path):
        self.model = lgb.Booster(model_file=str(path))
