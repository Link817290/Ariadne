"""Train Q(s,a) model for agent action selection.

Two models:
1. Pointwise Q(s,a) = P(success | state, action)
   - LightGBM classifier on enriched (state, action) features
   - Evaluated: given same state, does it rank actions from success trajectories higher?

2. Pairwise Ranker: P(action_w > action_l)
   - LightGBM on difference features (winner - loser)
   - Directly learns which action is better

Evaluation:
  - Instance-group split (no instance in both train/test)
  - Action ranking accuracy: at same state, is success-action scored higher?
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.metrics import roc_auc_score, accuracy_score, f1_score, brier_score_loss

# ═══════════════════════════════════════════════════════════════════════
# Feature definitions
# ═══════════════════════════════════════════════════════════════════════

ACTION_TYPES = ["think", "search", "read_file", "edit_file", "write_file",
                "validate", "run_command", "finish"]

STATE_FEATURES = [
    "s_step", "s_num_searches", "s_num_reads", "s_num_edits",
    "s_num_writes", "s_num_validates", "s_num_commands", "s_num_thinks",
    "s_num_errors", "s_num_failed_searches",
    "s_repeated_action_count", "s_has_run_tests",
    "s_touched_correct_file", "s_correct_files_touched_count", "s_progress_ratio",
]

ACTION_FEATURES = [
    *[f"a_{at}" for at in ACTION_TYPES],
    "a_target_is_gold_file", "a_target_is_python",
    "a_command_length", "a_has_reasoning", "a_reasoning_length",
    "a_edit_line_count",
]

OBS_FEATURES = ["obs_has_error", "obs_content_length", "obs_matches_found"]

POINTWISE_FEATURES = STATE_FEATURES + ACTION_FEATURES + OBS_FEATURES
DIFF_FEATURES = [f"d_{f}" for f in STATE_FEATURES + ACTION_FEATURES + OBS_FEATURES]


def instance_split(df, test_ratio=0.2, seed=42):
    rng = np.random.RandomState(seed)
    instances = df["instance_id"].unique()
    rng.shuffle(instances)
    n_test = max(1, int(len(instances) * test_ratio))
    test_ids = set(instances[:n_test])
    mask = df["instance_id"].isin(test_ids)
    return df[~mask].copy(), df[mask].copy()


# ═══════════════════════════════════════════════════════════════════════
# Pointwise Q(s,a) training
# ═══════════════════════════════════════════════════════════════════════

def train_pointwise(csv_path: str):
    print("=" * 60)
    print("MODEL 1: Pointwise Q(s,a) = P(success | state, action)")
    print("=" * 60)

    df = pd.read_csv(csv_path)
    for col in POINTWISE_FEATURES + ["final_success"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    print(f"Data: {len(df)} rows, {df['instance_id'].nunique()} instances, "
          f"success_rate={df['final_success'].mean():.3f}")

    train_df, test_df = instance_split(df, test_ratio=0.2, seed=42)
    print(f"Train: {len(train_df)} rows ({train_df['final_success'].mean():.3f} success)")
    print(f"Test:  {len(test_df)} rows ({test_df['final_success'].mean():.3f} success)")

    if test_df["final_success"].nunique() < 2:
        print("SKIP: test set needs both classes")
        return None

    X_train = train_df[POINTWISE_FEATURES].values.astype(np.float32)
    y_train = train_df["final_success"].values.astype(np.float32)
    X_test = test_df[POINTWISE_FEATURES].values.astype(np.float32)
    y_test = test_df["final_success"].values.astype(np.float32)

    params = {
        "objective": "binary", "metric": "auc",
        "learning_rate": 0.05, "num_leaves": 31, "max_depth": 6,
        "min_child_samples": 20, "subsample": 0.8, "colsample_bytree": 0.8,
        "verbose": -1, "seed": 42, "is_unbalance": True,
    }

    dtrain = lgb.Dataset(X_train, label=y_train, feature_name=POINTWISE_FEATURES)
    dval = lgb.Dataset(X_test, label=y_test, feature_name=POINTWISE_FEATURES, reference=dtrain)

    model = lgb.train(
        params, dtrain, num_boost_round=500,
        valid_sets=[dval], valid_names=["val"],
        callbacks=[lgb.early_stopping(30), lgb.log_evaluation(100)],
    )

    y_prob = model.predict(X_test)
    auc = roc_auc_score(y_test, y_prob)
    f1 = f1_score(y_test, (y_prob >= 0.5).astype(int), zero_division=0)
    acc = accuracy_score(y_test, (y_prob >= 0.5).astype(int))
    brier = brier_score_loss(y_test, y_prob)

    print(f"\n  AUC={auc:.4f}  F1={f1:.4f}  Acc={acc:.4f}  Brier={brier:.4f}")

    # Feature importance
    fi = sorted(zip(POINTWISE_FEATURES, model.feature_importance(importance_type="gain")),
                key=lambda x: -x[1])
    print(f"  Top features: {[f[0] for f in fi[:10]]}")

    # ── Action ranking evaluation ──
    # For each instance in test set: score all steps, check if success-trajectory
    # steps get higher average Q score than fail-trajectory steps
    print("\n  Action ranking evaluation:")
    test_df["q_score"] = model.predict(test_df[POINTWISE_FEATURES].values.astype(np.float32))

    ranking_correct = 0
    ranking_total = 0
    for inst_id, group in test_df.groupby("instance_id"):
        success_scores = group[group["final_success"] == 1]["q_score"].values
        fail_scores = group[group["final_success"] == 0]["q_score"].values
        if len(success_scores) == 0 or len(fail_scores) == 0:
            continue
        # Does the average Q score for success actions exceed fail actions?
        if success_scores.mean() > fail_scores.mean():
            ranking_correct += 1
        ranking_total += 1

    if ranking_total > 0:
        print(f"    Instance ranking accuracy: {ranking_correct}/{ranking_total} "
              f"= {ranking_correct/ranking_total:.3f}")

    # Per-step action ranking: at same step index, is success action scored higher?
    step_correct = 0
    step_total = 0
    for inst_id, group in test_df.groupby("instance_id"):
        succ = group[group["final_success"] == 1]
        fail = group[group["final_success"] == 0]
        if len(succ) == 0 or len(fail) == 0:
            continue
        for step in range(min(succ["s_step"].max(), fail["s_step"].max()) + 1):
            s_rows = succ[succ["s_step"] == step]
            f_rows = fail[fail["s_step"] == step]
            if len(s_rows) == 0 or len(f_rows) == 0:
                continue
            if s_rows["q_score"].mean() > f_rows["q_score"].mean():
                step_correct += 1
            step_total += 1

    if step_total > 0:
        print(f"    Step-level ranking accuracy: {step_correct}/{step_total} "
              f"= {step_correct/step_total:.3f}")

    return {
        "model": model,
        "metrics": {"auc": auc, "f1": f1, "acc": acc, "brier": brier},
        "feature_importance": dict(fi),
        "ranking": {
            "instance_accuracy": ranking_correct / ranking_total if ranking_total else 0,
            "step_accuracy": step_correct / step_total if step_total else 0,
        },
    }


# ═══════════════════════════════════════════════════════════════════════
# Pairwise Ranker training
# ═══════════════════════════════════════════════════════════════════════

def train_pairwise(csv_path: str):
    print("\n" + "=" * 60)
    print("MODEL 2: Pairwise Ranker P(success_action > fail_action)")
    print("=" * 60)

    df = pd.read_csv(csv_path)
    for col in DIFF_FEATURES + ["label"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    # Filter to only diff features that exist
    available_diff = [f for f in DIFF_FEATURES if f in df.columns]
    print(f"Data: {len(df)} pairs, {df['instance_id'].nunique()} instances")
    print(f"Diff features: {len(available_diff)}")

    train_df, test_df = instance_split(df, test_ratio=0.2, seed=42)
    print(f"Train: {len(train_df)} pairs")
    print(f"Test:  {len(test_df)} pairs")

    X_train = train_df[available_diff].values.astype(np.float32)
    y_train = train_df["label"].values.astype(np.float32)
    X_test = test_df[available_diff].values.astype(np.float32)
    y_test = test_df["label"].values.astype(np.float32)

    # Also add flipped pairs (label=0) for balance
    X_train_flip = -X_train  # difference features flip sign
    y_train_flip = 1 - y_train
    X_train_all = np.vstack([X_train, X_train_flip])
    y_train_all = np.concatenate([y_train, y_train_flip])

    params = {
        "objective": "binary", "metric": "auc",
        "learning_rate": 0.05, "num_leaves": 31, "max_depth": 6,
        "min_child_samples": 20, "verbose": -1, "seed": 42,
    }

    dtrain = lgb.Dataset(X_train_all, label=y_train_all, feature_name=available_diff)
    dval = lgb.Dataset(X_test, label=y_test, feature_name=available_diff, reference=dtrain)

    model = lgb.train(
        params, dtrain, num_boost_round=300,
        valid_sets=[dval], valid_names=["val"],
        callbacks=[lgb.early_stopping(30), lgb.log_evaluation(100)],
    )

    y_prob = model.predict(X_test)
    auc = roc_auc_score(y_test, y_prob)
    acc = accuracy_score(y_test, (y_prob >= 0.5).astype(int))

    print(f"\n  Pairwise AUC={auc:.4f}  Accuracy={acc:.4f}")
    print(f"  (Accuracy = fraction of pairs where model correctly prefers success action)")

    fi = sorted(zip(available_diff, model.feature_importance(importance_type="gain")),
                key=lambda x: -x[1])
    print(f"  Top diff features: {[f[0] for f in fi[:10]]}")

    return {
        "model": model,
        "metrics": {"auc": auc, "accuracy": acc},
        "feature_importance": dict(fi),
    }


# ═══════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════

def main():
    results = {}

    # Model 1: Pointwise Q(s,a)
    pw_result = train_pointwise("data/swebench/pointwise.csv")
    if pw_result:
        results["pointwise"] = {
            "metrics": pw_result["metrics"],
            "ranking": pw_result["ranking"],
            "feature_importance": {k: float(v) for k, v in list(pw_result["feature_importance"].items())[:15]},
        }
        pw_result["model"].save_model("results/q_model_pointwise.txt")

    # Model 2: Pairwise Ranker
    pair_result = train_pairwise("data/swebench/pairwise.csv")
    if pair_result:
        results["pairwise"] = {
            "metrics": pair_result["metrics"],
            "feature_importance": {k: float(v) for k, v in list(pair_result["feature_importance"].items())[:15]},
        }
        pair_result["model"].save_model("results/q_model_pairwise.txt")

    # Save results
    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)

    def to_json(obj):
        if isinstance(obj, (np.floating, np.integer)):
            return float(obj)
        return obj

    with open(results_dir / "q_training_results.json", "w") as f:
        json.dump(results, f, indent=2, default=to_json)

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    if pw_result:
        m = pw_result["metrics"]
        r = pw_result["ranking"]
        print(f"Pointwise Q(s,a):  AUC={m['auc']:.4f}  "
              f"Instance-Rank={r['instance_accuracy']:.3f}  "
              f"Step-Rank={r['step_accuracy']:.3f}")
    if pair_result:
        m = pair_result["metrics"]
        print(f"Pairwise Ranker:   AUC={m['auc']:.4f}  "
              f"Accuracy={m['accuracy']:.4f}")


if __name__ == "__main__":
    main()
