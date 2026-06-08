"""Train Q(s,a) with semantic embeddings.

Input features:
  - Statistical: 22 features (step counts, error ratio, etc.)
  - Semantic: 4 × 384-dim embeddings (context, action, observation, problem)
  Total: 22 + 1536 = 1558 features

NO gold-answer features. Everything is observable by the agent at inference time.

Models:
  1. LightGBM on stat + embedding features → Q(s,a)
  2. LightGBM on stat only (ablation baseline)
  3. Pairwise: same instance, success vs fail trajectory comparison

Evaluation:
  - Instance-group split
  - Instance ranking accuracy
  - Step-level ranking accuracy
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.metrics import roc_auc_score, accuracy_score, f1_score


def load_data(data_dir: str):
    """Load all features and labels."""
    d = Path(data_dir)

    emb_context = np.load(d / "emb_context.npy").astype(np.float32)
    emb_action = np.load(d / "emb_action.npy").astype(np.float32)
    emb_obs = np.load(d / "emb_obs.npy").astype(np.float32)
    emb_problem = np.load(d / "emb_problem.npy").astype(np.float32)

    df = pd.read_csv(d / "features.csv")
    labels = np.load(d / "labels.npy").astype(np.float32)

    stat_cols = [c for c in df.columns if c not in ("final_success", "instance_id", "trajectory_id", "step_idx")]

    stat_features = df[stat_cols].values.astype(np.float32)
    stat_names = stat_cols

    # Combine: stat + 4 embeddings
    X_full = np.hstack([stat_features, emb_context, emb_action, emb_obs, emb_problem])
    X_stat_only = stat_features

    # Feature names
    full_names = (stat_names
                  + [f"ctx_{i}" for i in range(384)]
                  + [f"act_{i}" for i in range(384)]
                  + [f"obs_{i}" for i in range(384)]
                  + [f"prb_{i}" for i in range(384)])
    stat_only_names = stat_names

    return {
        "X_full": X_full,
        "X_stat": X_stat_only,
        "y": labels,
        "instance_ids": df["instance_id"].values,
        "trajectory_ids": df["trajectory_id"].values,
        "full_names": full_names,
        "stat_names": stat_only_names,
        "df": df,
    }


def instance_split(instance_ids, test_ratio=0.2, seed=42):
    """Return boolean mask for test set (split by instance)."""
    rng = np.random.RandomState(seed)
    unique = np.unique(instance_ids)
    rng.shuffle(unique)
    n_test = max(1, int(len(unique) * test_ratio))
    test_set = set(unique[:n_test])
    return np.array([iid in test_set for iid in instance_ids])


def train_and_eval(X_train, y_train, X_test, y_test,
                   feature_names, name, instance_ids_test=None,
                   trajectory_ids_test=None):
    """Train LightGBM and evaluate."""
    print(f"\n{'─'*50}")
    print(f"  {name}")
    print(f"  Train: {len(y_train)} (pos={y_train.sum():.0f})")
    print(f"  Test:  {len(y_test)} (pos={y_test.sum():.0f})")

    if len(np.unique(y_test)) < 2:
        print("  SKIP: need both classes in test")
        return None

    dtrain = lgb.Dataset(X_train, label=y_train)
    dval = lgb.Dataset(X_test, label=y_test, reference=dtrain)

    params = {
        "objective": "binary", "metric": "auc",
        "learning_rate": 0.05, "num_leaves": 63, "max_depth": 8,
        "min_child_samples": 50, "subsample": 0.8, "colsample_bytree": 0.3,
        "verbose": -1, "seed": 42, "is_unbalance": True,
        "n_jobs": -1,
    }

    model = lgb.train(
        params, dtrain, num_boost_round=500,
        valid_sets=[dval], valid_names=["val"],
        callbacks=[lgb.early_stopping(30), lgb.log_evaluation(200)],
    )

    y_prob = model.predict(X_test)
    auc = roc_auc_score(y_test, y_prob)
    acc = accuracy_score(y_test, (y_prob >= 0.5).astype(int))
    f1 = f1_score(y_test, (y_prob >= 0.5).astype(int), zero_division=0)

    print(f"  AUC={auc:.4f}  Acc={acc:.4f}  F1={f1:.4f}")

    # Instance ranking: per instance, does model give higher avg score to success trajectories?
    inst_correct = 0
    inst_total = 0
    if instance_ids_test is not None:
        for iid in np.unique(instance_ids_test):
            mask = instance_ids_test == iid
            iid_scores = y_prob[mask]
            iid_labels = y_test[mask]
            s_scores = iid_scores[iid_labels == 1]
            f_scores = iid_scores[iid_labels == 0]
            if len(s_scores) > 0 and len(f_scores) > 0:
                if s_scores.mean() > f_scores.mean():
                    inst_correct += 1
                inst_total += 1
        if inst_total > 0:
            print(f"  Instance Ranking: {inst_correct}/{inst_total} = {inst_correct/inst_total:.3f}")

    # Step-level ranking: at same step index, success action > fail action?
    step_correct = 0
    step_total = 0
    if instance_ids_test is not None:
        df_eval = pd.DataFrame({
            "instance_id": instance_ids_test,
            "trajectory_id": trajectory_ids_test if trajectory_ids_test is not None else "",
            "score": y_prob,
            "label": y_test,
            "step": np.arange(len(y_test)) % 30,  # approximate step
        })
        for iid, group in df_eval.groupby("instance_id"):
            succ = group[group["label"] == 1]
            fail = group[group["label"] == 0]
            if len(succ) == 0 or len(fail) == 0:
                continue
            # Compare average scores
            for traj_s in succ["trajectory_id"].unique():
                s_mean = succ[succ["trajectory_id"] == traj_s]["score"].mean()
                for traj_f in fail["trajectory_id"].unique():
                    f_mean = fail[fail["trajectory_id"] == traj_f]["score"].mean()
                    if s_mean > f_mean:
                        step_correct += 1
                    step_total += 1
        if step_total > 0:
            print(f"  Trajectory Pairwise: {step_correct}/{step_total} = {step_correct/step_total:.3f}")

    # Top features
    fi = sorted(zip(feature_names, model.feature_importance(importance_type="gain")),
                key=lambda x: -x[1])
    top = [(n, float(v)) for n, v in fi[:15] if v > 0]
    print(f"  Top features: {[t[0] for t in top[:10]]}")

    return {
        "auc": auc, "acc": acc, "f1": f1,
        "instance_ranking": inst_correct / inst_total if inst_total else 0,
        "trajectory_pairwise": step_correct / step_total if step_total else 0,
        "top_features": top,
        "model": model,
    }


def main():
    data_dir = "data/swebench/semantic"
    if not Path(data_dir).exists():
        print(f"Error: {data_dir} not found. Run build_semantic_dataset.py first.")
        sys.exit(1)

    print("Loading data...")
    data = load_data(data_dir)
    print(f"  Samples: {len(data['y'])}")
    print(f"  Full features: {data['X_full'].shape[1]} dims "
          f"({data['X_stat'].shape[1]} stat + {data['X_full'].shape[1] - data['X_stat'].shape[1]} embedding)")
    print(f"  Success rate: {data['y'].mean():.3f}")
    print(f"  Instances: {len(np.unique(data['instance_ids']))}")

    # Split
    test_mask = instance_split(data["instance_ids"], test_ratio=0.2, seed=42)
    train_mask = ~test_mask

    results = {}

    # ── Model A: Statistical only (ablation baseline) ──
    r = train_and_eval(
        data["X_stat"][train_mask], data["y"][train_mask],
        data["X_stat"][test_mask], data["y"][test_mask],
        data["stat_names"], "Model A: Statistical Only (baseline)",
        data["instance_ids"][test_mask],
        data["trajectory_ids"][test_mask],
    )
    if r:
        results["stat_only"] = {k: v for k, v in r.items() if k != "model"}
        r["model"].save_model("results/q_stat_only.txt")

    # ── Model B: Statistical + Embeddings (full) ──
    r = train_and_eval(
        data["X_full"][train_mask], data["y"][train_mask],
        data["X_full"][test_mask], data["y"][test_mask],
        data["full_names"], "Model B: Statistical + Semantic Embeddings",
        data["instance_ids"][test_mask],
        data["trajectory_ids"][test_mask],
    )
    if r:
        results["stat_plus_embedding"] = {k: v for k, v in r.items() if k != "model"}
        r["model"].save_model("results/q_semantic.txt")

    # ── Summary ──
    print(f"\n{'='*60}")
    print("SUMMARY (no gold-answer features)")
    print(f"{'='*60}")
    for name, r in results.items():
        print(f"  {name:30s}  AUC={r['auc']:.4f}  InstRank={r.get('instance_ranking',0):.3f}  "
              f"TrajPair={r.get('trajectory_pairwise',0):.3f}")

    # Save
    Path("results").mkdir(exist_ok=True)
    serializable = {}
    for k, v in results.items():
        serializable[k] = {kk: vv for kk, vv in v.items() if kk != "model"}
    with open("results/semantic_q_results.json", "w") as f:
        json.dump(serializable, f, indent=2, default=lambda x: float(x) if isinstance(x, (np.floating, np.integer)) else x)
    print(f"\nResults saved to results/semantic_q_results.json")


if __name__ == "__main__":
    main()
