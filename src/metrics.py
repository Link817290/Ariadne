"""Evaluation metrics for value models and rankers."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import (
    roc_auc_score,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    brier_score_loss,
)


def binary_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict:
    """Compute binary prediction metrics."""
    y_pred = (y_prob >= threshold).astype(int)
    results = {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "brier_score": brier_score_loss(y_true, y_prob),
    }
    if len(np.unique(y_true)) > 1:
        results["auc"] = roc_auc_score(y_true, y_prob)
    else:
        results["auc"] = float("nan")
    return results


def pairwise_accuracy(scores_better: np.ndarray, scores_worse: np.ndarray) -> float:
    """Fraction of pairs where the better trajectory scores higher."""
    return float(np.mean(scores_better > scores_worse))


def top1_success_rate(task_scores: dict[str, list[tuple[float, bool]]]) -> float:
    """For each task, check if the top-scored trajectory is successful.

    task_scores: {task_id: [(score, is_success), ...]}
    """
    correct = 0
    total = 0
    for task_id, items in task_scores.items():
        if not items:
            continue
        best = max(items, key=lambda x: x[0])
        if best[1]:
            correct += 1
        total += 1
    return correct / total if total > 0 else 0.0


def mrr(task_scores: dict[str, list[tuple[float, bool]]]) -> float:
    """Mean Reciprocal Rank of the first successful trajectory."""
    rr_sum = 0.0
    total = 0
    for task_id, items in task_scores.items():
        if not items:
            continue
        sorted_items = sorted(items, key=lambda x: -x[0])
        for rank, (score, success) in enumerate(sorted_items, 1):
            if success:
                rr_sum += 1.0 / rank
                break
        total += 1
    return rr_sum / total if total > 0 else 0.0
