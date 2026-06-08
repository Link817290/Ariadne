"""Dataset splitting strategies to avoid leakage."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold


def task_group_split(
    df: pd.DataFrame,
    test_ratio: float = 0.2,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split by task_id so no task appears in both train and test."""
    rng = np.random.RandomState(seed)
    task_ids = df["task_id"].unique()
    rng.shuffle(task_ids)

    n_test = max(1, int(len(task_ids) * test_ratio))
    test_tasks = set(task_ids[:n_test])

    mask = df["task_id"].isin(test_tasks)
    return df[~mask].copy(), df[mask].copy()


def trajectory_group_split(
    df: pd.DataFrame,
    test_ratio: float = 0.2,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split by trajectory_id so no trajectory spans train and test."""
    rng = np.random.RandomState(seed)
    traj_ids = df["trajectory_id"].unique()
    rng.shuffle(traj_ids)

    n_test = max(1, int(len(traj_ids) * test_ratio))
    test_trajs = set(traj_ids[:n_test])

    mask = df["trajectory_id"].isin(test_trajs)
    return df[~mask].copy(), df[mask].copy()


def domain_leave_out_split(
    df: pd.DataFrame,
    test_domains: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Leave out entire domains for testing generalization."""
    mask = df["domain"].isin(test_domains)
    return df[~mask].copy(), df[mask].copy()


def task_group_kfold(df: pd.DataFrame, n_splits: int = 5):
    """Yield (train, test) DataFrames using GroupKFold on task_id."""
    gkf = GroupKFold(n_splits=n_splits)
    groups = df["task_id"].values
    X_dummy = np.zeros(len(df))
    for train_idx, test_idx in gkf.split(X_dummy, groups=groups):
        yield df.iloc[train_idx].copy(), df.iloc[test_idx].copy()
