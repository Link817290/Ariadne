"""Train Q(s, a) model and evaluate with proper splits."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
import pandas as pd

from src.state_encoder import FEATURE_NAMES
from src.splits import task_group_split, domain_leave_out_split, trajectory_group_split
from src.metrics import binary_metrics, pairwise_accuracy, top1_success_rate, mrr
from src.models.lightgbm_model import QModel
from src.models.logistic import LogisticQModel


def prepare_xy(df: pd.DataFrame):
    """Extract feature matrix and labels from DataFrame."""
    X = df[FEATURE_NAMES].values.astype(np.float32)
    y = df["final_success"].values.astype(np.float32)
    return X, y


def evaluate_ranking(model, df: pd.DataFrame, feature_names: list[str]):
    """Evaluate ranking metrics: for each task, rank trajectories."""
    task_scores: dict[str, list[tuple[float, bool]]] = {}

    # Get per-trajectory score (average Q over steps)
    for traj_id, group in df.groupby("trajectory_id"):
        task_id = group["task_id"].iloc[0]
        X = group[feature_names].values.astype(np.float32)
        scores = model.predict(X)
        avg_score = float(scores.mean())
        success = bool(group["final_success"].iloc[0])

        if task_id not in task_scores:
            task_scores[task_id] = []
        task_scores[task_id].append((avg_score, success))

    return {
        "top1_success_rate": top1_success_rate(task_scores),
        "mrr": mrr(task_scores),
    }


def run_experiment(name: str, train_df: pd.DataFrame, test_df: pd.DataFrame):
    """Train and evaluate both models on a given split."""
    print(f"\n{'='*60}")
    print(f"Experiment: {name}")
    print(f"  Train: {len(train_df)} samples, {train_df['task_id'].nunique()} tasks")
    print(f"  Test:  {len(test_df)} samples, {test_df['task_id'].nunique()} tasks")

    # Only use chosen-action samples for training Q model
    train_chosen = train_df[train_df["is_chosen"]].copy()
    test_chosen = test_df[test_df["is_chosen"]].copy()

    X_train, y_train = prepare_xy(train_chosen)
    X_test, y_test = prepare_xy(test_chosen)

    results = {}

    # Check we have both classes
    if len(np.unique(y_train)) < 2 or len(np.unique(y_test)) < 2:
        print("  SKIP: need both positive and negative samples")
        return {}

    # ── LightGBM ──
    print("\n  --- LightGBM Q(s,a) ---")
    lgbm = QModel()
    lgbm.train(X_train, y_train, X_test, y_test, num_boost_round=300, early_stopping_rounds=30)

    y_prob = lgbm.predict(X_test)
    bm = binary_metrics(y_test, y_prob)
    rm = evaluate_ranking(lgbm, test_chosen, FEATURE_NAMES)
    print(f"  AUC={bm['auc']:.4f}  F1={bm['f1']:.4f}  Brier={bm['brier_score']:.4f}")
    print(f"  Top1={rm['top1_success_rate']:.4f}  MRR={rm['mrr']:.4f}")

    results["lightgbm"] = {**bm, **rm}

    # Feature importance (top 10)
    fi = lgbm.feature_importance()
    top_features = list(fi.items())[:10]
    print(f"  Top features: {[f[0] for f in top_features]}")

    # ── Logistic Regression ──
    print("\n  --- Logistic Regression (baseline) ---")
    lr = LogisticQModel()
    lr.train(X_train, y_train)

    y_prob_lr = lr.predict(X_test)
    bm_lr = binary_metrics(y_test, y_prob_lr)
    rm_lr = evaluate_ranking(lr, test_chosen, FEATURE_NAMES)
    print(f"  AUC={bm_lr['auc']:.4f}  F1={bm_lr['f1']:.4f}  Brier={bm_lr['brier_score']:.4f}")
    print(f"  Top1={rm_lr['top1_success_rate']:.4f}  MRR={rm_lr['mrr']:.4f}")

    results["logistic"] = {**bm_lr, **rm_lr}

    return results


def main():
    data_path = Path("data/processed/step_samples.csv")
    if not data_path.exists():
        print(f"Error: {data_path} not found. Run build_dataset.py first.")
        sys.exit(1)

    df = pd.read_csv(data_path)
    print(f"Loaded {len(df)} samples from {data_path}")
    print(f"  Tasks: {df['task_id'].nunique()}")
    print(f"  Trajectories: {df['trajectory_id'].nunique()}")
    print(f"  Domains: {sorted(df['domain'].unique())}")

    all_results = {}

    # ── Experiment 1: Task-group split ──
    train_df, test_df = task_group_split(df, test_ratio=0.2, seed=42)
    all_results["task_group_split"] = run_experiment("Task-Group Split", train_df, test_df)

    # ── Experiment 2: Trajectory-group split ──
    train_df, test_df = trajectory_group_split(df, test_ratio=0.2, seed=42)
    all_results["trajectory_group_split"] = run_experiment("Trajectory-Group Split", train_df, test_df)

    # ── Experiment 3: Domain leave-out ──
    domains = sorted(df["domain"].unique())
    for test_domain in domains:
        train_df, test_df = domain_leave_out_split(df, test_domains=[test_domain])
        if len(test_df) > 0:
            key = f"domain_leaveout_{test_domain}"
            all_results[key] = run_experiment(
                f"Domain Leave-Out (test={test_domain})", train_df, test_df
            )

    # Save results
    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)

    # Convert numpy types for JSON serialization
    def convert(obj):
        if isinstance(obj, (np.floating, np.integer)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return obj

    results_path = results_dir / "metrics.json"
    with open(results_path, "w") as f:
        json.dump(all_results, f, indent=2, default=convert)
    print(f"\nResults saved to {results_path}")

    # Save feature importance
    train_df, _ = task_group_split(df, test_ratio=0.2, seed=42)
    train_chosen = train_df[train_df["is_chosen"]]
    X_train, y_train = prepare_xy(train_chosen)
    lgbm = QModel()
    lgbm.train(X_train, y_train, num_boost_round=200)
    fi = lgbm.feature_importance()
    fi_path = results_dir / "feature_importance.json"
    with open(fi_path, "w") as f:
        json.dump(fi, f, indent=2, default=convert)
    print(f"Feature importance saved to {fi_path}")

    # Save model
    model_path = results_dir / "q_model.txt"
    lgbm.save(model_path)
    print(f"Model saved to {model_path}")


if __name__ == "__main__":
    main()
