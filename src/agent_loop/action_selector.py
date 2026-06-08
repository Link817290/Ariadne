"""Action selector: use Q model to pick the best action from candidates."""

from __future__ import annotations

import numpy as np

from ..state_encoder import encode_state_action
from ..models.lightgbm_model import QModel


class ActionSelector:
    """Select the best action using Q(s, a) model."""

    def __init__(self, q_model: QModel, cost_weight: float = 0.0, risk_weight: float = 0.0):
        self.q_model = q_model
        self.cost_weight = cost_weight
        self.risk_weight = risk_weight

    def select(
        self,
        state: dict,
        candidate_actions: list[dict],
        step: int = 0,
    ) -> tuple[int, np.ndarray]:
        """Select the best action from candidates.

        Returns:
            (best_index, scores_array)
        """
        if not candidate_actions:
            raise ValueError("No candidate actions")

        features = np.array([
            encode_state_action(state, action, step)
            for action in candidate_actions
        ])

        q_scores = self.q_model.predict(features)

        # Adjust for cost and risk
        adjusted = q_scores.copy()
        for i, action in enumerate(candidate_actions):
            adjusted[i] -= self.cost_weight * action.get("estimated_cost", 0.0)
            adjusted[i] -= self.risk_weight * action.get("estimated_risk", 0.0)

        return int(np.argmax(adjusted)), adjusted
