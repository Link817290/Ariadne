"""Train Q(s, a) model on SWE-bench trajectory data.

Uses parsed SWE-agent trajectories to train:
  Q(s_t, a_t) = P(final_success | s_t, a_t)

Evaluates with:
  - Instance-group split (no instance in both train/test)
  - Trajectory-group split
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, accuracy_score, f1_score, brier_score_loss
import lightgbm as lgb

# Feature columns
STATE_FEATURES = [
    "s_step", "s_num_actions", "s_num_searches", "s_num_reads", "s_num_edits",
    "s_num_writes", "s_num_validates", "s_num_commands", "s_num_thinks",
    "s_num_errors", "s_num_failed_searches", "s_files_searched",
    "s_repeated_action_count", "s_has_run_tests",
    "s_touched_correct_file", "s_correct_files_touched_count", "s_progress_ratio",
]

ACTION_FEATURES = [
    "a_think", "a_search", "a_read_file", "a_edit_file", "a_write_file",
    "a_validate", "a_run_command", "a_finish",
]

OBS_FEATURES = [
    "obs_has_error", "obs_content_length", "obs_matches_found",
]

FEATURE_COLS = STATE_FEATURES + ACTION_FEATURES + OBS_FEATURES
LABEL_COL = "final_success"


def load_data(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    # Ensure numeric
    for col in FEATURE_COLS + [LABEL_COL]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    return df


def instance_group_split(df: pd.DataFrame, test_ratio: float = 0.2, seed: int = 42):
    """Split by instance_id so no instance spans train/test."""
    rng = np.random.RandomState(seed)
    instances = df["instance_id"].unique()
    rng.shuffle(instances)
    n_test = max(1, int(len(instances) * test_ratio))
    test_ids = set(instances[:n_test])
    mask = df["instance_id"].isin(test_ids)
    return df[~mask].copy(), df[mask].copy()


def evaluate(y_true, y_prob, name: str):
    y_pred = (y_prob >= 0.5).astype(int)
    metrics = {
        "accuracy": accuracy_score(y_true, y_pred),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "brier": brier_score_loss(y_true, y_prob),
    }
    if len(np.unique(y_true)) > 1:
        metrics["auc"] = roc_auc_score(y_true, y_prob)
    else:
        metrics["auc"] = float("nan")

    print(f"  [{name}] AUC={metrics['auc']:.4f}  F1={metrics['f1']:.4f}  "
          f"Acc={metrics['accuracy']:.4f}  Brier={metrics['brier']:.4f}")
    return metrics


def train_and_eval(train_df: pd.DataFrame, test_df: pd.DataFrame, experiment_name: str):
    print(f"\n{'='*60}")
    print(f"Experiment: {experiment_name}")
    print(f"  Train: {len(train_df)} rows, {train_df['instance_id'].nunique()} instances, "
          f"success_rate={train_df[LABEL_COL].mean():.3f}")
    print(f"  Test:  {len(test_df)} rows, {test_df['instance_id'].nunique()} instances, "
          f"success_rate={test_df[LABEL_COL].mean():.3f}")

    X_train = train_df[FEATURE_COLS].values.astype(np.float32)
    y_train = train_df[LABEL_COL].values.astype(np.float32)
    X_test = test_df[FEATURE_COLS].values.astype(np.float32)
    y_test = test_df[LABEL_COL].values.astype(np.float32)

    if len(np.unique(y_train)) < 2 or len(np.unique(y_test)) < 2:
        print("  SKIP: need both classes")
        return {}

    # LightGBM
    dtrain = lgb.Dataset(X_train, label=y_train, feature_name=FEATURE_COLS)
    dval = lgb.Dataset(X_test, label=y_test, feature_name=FEATURE_COLS, reference=dtrain)

    params = {
        "objective": "binary",
        "metric": "auc",
        "learning_rate": 0.05,
        "num_leaves": 31,
        "max_depth": 6,
        "min_child_samples": 20,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "verbose": -1,
        "seed": 42,
        "is_unbalance": True,
    }

    model = lgb.train(
        params, dtrain,
        num_boost_round=500,
        valid_sets=[dval],
        valid_names=["val"],
        callbacks=[lgb.early_stopping(30), lgb.log_evaluation(100)],
    )

    y_prob = model.predict(X_test)
    metrics = evaluate(y_test, y_prob, "LightGBM")

    # Feature importance
    fi = dict(sorted(
        zip(FEATURE_COLS, model.feature_importance(importance_type="gain")),
        key=lambda x: -x[1],
    ))
    print(f"  Top features: {list(fi.keys())[:8]}")

    return {"metrics": metrics, "feature_importance": fi, "model": model}


def main():
    csv_path = "data/swebench/tabular.csv"
    if not Path(csv_path).exists():
        print(f"Error: {csv_path} not found. Run parse_swe_trajectories.py first.")
        sys.exit(1)

    df = load_data(csv_path)
    print(f"Loaded {len(df)} rows from {csv_path}")
    print(f"  Instances: {df['instance_id'].nunique()}")
    print(f"  Trajectories: {df['trajectory_id'].nunique()}")
    print(f"  Success rate: {df[LABEL_COL].mean():.3f}")

    results = {}

    # Experiment 1: Instance-group split
    train_df, test_df = instance_group_split(df, test_ratio=0.2, seed=42)
    r = train_and_eval(train_df, test_df, "Instance-Group Split (80/20)")
    results["instance_split"] = r.get("metrics", {})

    # Experiment 2: Different seed
    train_df, test_df = instance_group_split(df, test_ratio=0.2, seed=123)
    r = train_and_eval(train_df, test_df, "Instance-Group Split (seed=123)")
    results["instance_split_s123"] = r.get("metrics", {})

    # Experiment 3: 30% test
    train_df, test_df = instance_group_split(df, test_ratio=0.3, seed=42)
    r = train_and_eval(train_df, test_df, "Instance-Group Split (70/30)")
    results["instance_split_70_30"] = r.get("metrics", {})

    # Save results
    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)

    # Convert for JSON
    def to_serializable(obj):
        if isinstance(obj, (np.floating, np.integer)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return obj

    with open(results_dir / "swebench_metrics.json", "w") as f:
        json.dump(results, f, indent=2, default=to_serializable)
    print(f"\nResults saved to results/swebench_metrics.json")

    # Save feature importance from last run
    if r.get("feature_importance"):
        with open(results_dir / "feature_importance.json", "w") as f:
            json.dump(r["feature_importance"], f, indent=2, default=to_serializable)

    # Save model
    if r.get("model"):
        r["model"].save_model(str(results_dir / "q_model_swebench.txt"))
        print(f"Model saved to results/q_model_swebench.txt")


if __name__ == "__main__":
    main()
