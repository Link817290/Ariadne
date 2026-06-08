"""Train Q(s,a) with MLP on semantic embeddings.

MLP is better than LightGBM for high-dimensional dense features (embeddings).
Uses PyTorch-free approach with sklearn MLPClassifier for simplicity.

Architecture: [stat_features + PCA(embeddings)] → MLP → P(success)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, accuracy_score, f1_score
import lightgbm as lgb


def load_data(data_dir: str):
    d = Path(data_dir)
    emb_context = np.load(d / "emb_context.npy").astype(np.float32)
    emb_action = np.load(d / "emb_action.npy").astype(np.float32)
    emb_obs = np.load(d / "emb_obs.npy").astype(np.float32)
    emb_problem = np.load(d / "emb_problem.npy").astype(np.float32)

    df = pd.read_csv(d / "features.csv")
    labels = np.load(d / "labels.npy").astype(np.float32)

    stat_cols = [c for c in df.columns if c not in ("final_success", "instance_id", "trajectory_id", "step_idx")]
    stat_features = df[stat_cols].values.astype(np.float32)

    return {
        "stat": stat_features,
        "emb_context": emb_context,
        "emb_action": emb_action,
        "emb_obs": emb_obs,
        "emb_problem": emb_problem,
        "y": labels,
        "instance_ids": df["instance_id"].values,
        "trajectory_ids": df["trajectory_id"].values,
        "stat_names": stat_cols,
        "df": df,
    }


def instance_split(instance_ids, test_ratio=0.2, seed=42):
    rng = np.random.RandomState(seed)
    unique = np.unique(instance_ids)
    rng.shuffle(unique)
    n_test = max(1, int(len(unique) * test_ratio))
    test_set = set(unique[:n_test])
    return np.array([iid in test_set for iid in instance_ids])


def eval_ranking(y_prob, y_true, instance_ids, trajectory_ids):
    """Evaluate ranking metrics."""
    # Instance ranking
    inst_correct = 0
    inst_total = 0
    for iid in np.unique(instance_ids):
        mask = instance_ids == iid
        s_scores = y_prob[mask & (y_true == 1)]
        f_scores = y_prob[mask & (y_true == 0)]
        if len(s_scores) > 0 and len(f_scores) > 0:
            if s_scores.mean() > f_scores.mean():
                inst_correct += 1
            inst_total += 1

    # Trajectory pairwise
    traj_correct = 0
    traj_total = 0
    for iid in np.unique(instance_ids):
        mask = instance_ids == iid
        iid_probs = y_prob[mask]
        iid_labels = y_true[mask]
        iid_trajs = trajectory_ids[mask]

        for tid in np.unique(iid_trajs):
            tmask = iid_trajs == tid
            traj_mean = iid_probs[tmask].mean()
            traj_label = iid_labels[tmask][0]
            # Compare with each trajectory of opposite label
            for tid2 in np.unique(iid_trajs):
                if tid2 == tid:
                    continue
                tmask2 = iid_trajs == tid2
                traj2_label = iid_labels[tmask2][0]
                if traj_label == traj2_label:
                    continue
                traj2_mean = iid_probs[tmask2].mean()
                if traj_label == 1 and traj_mean > traj2_mean:
                    traj_correct += 1
                elif traj_label == 0 and traj_mean < traj2_mean:
                    traj_correct += 1
                traj_total += 1

    return {
        "instance_ranking": inst_correct / inst_total if inst_total else 0,
        "instance_total": inst_total,
        "trajectory_pairwise": traj_correct / traj_total if traj_total else 0,
        "trajectory_total": traj_total,
    }


def main():
    data_dir = "data/swebench/semantic"
    print("Loading data...")
    data = load_data(data_dir)
    n = len(data["y"])
    print(f"  {n} samples, success_rate={data['y'].mean():.3f}")

    # Split
    test_mask = instance_split(data["instance_ids"], test_ratio=0.2, seed=42)
    train_mask = ~test_mask

    # PCA reduce embeddings: 384 → 32 each
    pca_dim = 32
    print(f"\nPCA: 384 → {pca_dim} per embedding field...")

    pca_results = {}
    reduced_embs = {}
    for name in ["emb_context", "emb_action", "emb_obs", "emb_problem"]:
        pca = PCA(n_components=pca_dim, random_state=42)
        pca.fit(data[name][train_mask])
        reduced = pca.transform(data[name])
        reduced_embs[name] = reduced
        var = pca.explained_variance_ratio_.sum()
        pca_results[name] = var
        print(f"  {name}: {var:.3f} variance explained")

    # Build feature matrices
    X_stat = data["stat"]
    X_emb = np.hstack([reduced_embs[k] for k in ["emb_context", "emb_action", "emb_obs", "emb_problem"]])
    X_full = np.hstack([X_stat, X_emb])

    y = data["y"]
    inst_ids = data["instance_ids"]
    traj_ids = data["trajectory_ids"]

    print(f"\nFeature dims: stat={X_stat.shape[1]}, emb_pca={X_emb.shape[1]}, full={X_full.shape[1]}")

    results = {}

    # ═══════════════════════════════════════════════════════════════════
    # Model A: LightGBM on stat + PCA embeddings
    # ═══════════════════════════════════════════════════════════════════
    print(f"\n{'='*60}")
    print("Model A: LightGBM (stat + PCA embeddings)")
    print(f"{'='*60}")

    dtrain = lgb.Dataset(X_full[train_mask], label=y[train_mask])
    dval = lgb.Dataset(X_full[test_mask], label=y[test_mask], reference=dtrain)

    params = {
        "objective": "binary", "metric": "auc",
        "learning_rate": 0.05, "num_leaves": 63, "max_depth": 8,
        "min_child_samples": 50, "subsample": 0.8, "colsample_bytree": 0.5,
        "verbose": -1, "seed": 42, "is_unbalance": True,
    }
    lgb_model = lgb.train(
        params, dtrain, num_boost_round=500,
        valid_sets=[dval], valid_names=["val"],
        callbacks=[lgb.early_stopping(30), lgb.log_evaluation(200)],
    )

    y_prob_lgb = lgb_model.predict(X_full[test_mask])
    auc_lgb = roc_auc_score(y[test_mask], y_prob_lgb)
    f1_lgb = f1_score(y[test_mask], (y_prob_lgb >= 0.5).astype(int), zero_division=0)
    rank_lgb = eval_ranking(y_prob_lgb, y[test_mask], inst_ids[test_mask], traj_ids[test_mask])

    print(f"  AUC={auc_lgb:.4f}  F1={f1_lgb:.4f}")
    print(f"  Instance Ranking: {rank_lgb['instance_ranking']:.3f} ({rank_lgb['instance_total']} instances)")
    print(f"  Trajectory Pairwise: {rank_lgb['trajectory_pairwise']:.3f} ({rank_lgb['trajectory_total']} pairs)")

    results["lgb_stat_pca"] = {"auc": auc_lgb, "f1": f1_lgb, **rank_lgb}

    # ═══════════════════════════════════════════════════════════════════
    # Model B: MLP on stat + PCA embeddings
    # ═══════════════════════════════════════════════════════════════════
    print(f"\n{'='*60}")
    print("Model B: MLP (stat + PCA embeddings)")
    print(f"{'='*60}")

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_full[train_mask])
    X_test_scaled = scaler.transform(X_full[test_mask])

    mlp = MLPClassifier(
        hidden_layer_sizes=(256, 128, 64),
        activation="relu",
        max_iter=100,
        early_stopping=True,
        validation_fraction=0.15,
        batch_size=1024,
        learning_rate_init=0.001,
        random_state=42,
        verbose=True,
    )
    mlp.fit(X_train_scaled, y[train_mask])

    y_prob_mlp = mlp.predict_proba(X_test_scaled)[:, 1]
    auc_mlp = roc_auc_score(y[test_mask], y_prob_mlp)
    f1_mlp = f1_score(y[test_mask], (y_prob_mlp >= 0.5).astype(int), zero_division=0)
    rank_mlp = eval_ranking(y_prob_mlp, y[test_mask], inst_ids[test_mask], traj_ids[test_mask])

    print(f"\n  AUC={auc_mlp:.4f}  F1={f1_mlp:.4f}")
    print(f"  Instance Ranking: {rank_mlp['instance_ranking']:.3f} ({rank_mlp['instance_total']} instances)")
    print(f"  Trajectory Pairwise: {rank_mlp['trajectory_pairwise']:.3f} ({rank_mlp['trajectory_total']} pairs)")

    results["mlp_stat_pca"] = {"auc": auc_mlp, "f1": f1_mlp, **rank_mlp}

    # ═══════════════════════════════════════════════════════════════════
    # Model C: LightGBM stat only (ablation)
    # ═══════════════════════════════════════════════════════════════════
    print(f"\n{'='*60}")
    print("Model C: LightGBM (stat only, ablation)")
    print(f"{'='*60}")

    dtrain_s = lgb.Dataset(X_stat[train_mask], label=y[train_mask])
    dval_s = lgb.Dataset(X_stat[test_mask], label=y[test_mask], reference=dtrain_s)
    lgb_stat = lgb.train(
        params, dtrain_s, num_boost_round=500,
        valid_sets=[dval_s], valid_names=["val"],
        callbacks=[lgb.early_stopping(30), lgb.log_evaluation(200)],
    )

    y_prob_stat = lgb_stat.predict(X_stat[test_mask])
    auc_stat = roc_auc_score(y[test_mask], y_prob_stat)
    f1_stat = f1_score(y[test_mask], (y_prob_stat >= 0.5).astype(int), zero_division=0)
    rank_stat = eval_ranking(y_prob_stat, y[test_mask], inst_ids[test_mask], traj_ids[test_mask])

    print(f"  AUC={auc_stat:.4f}  F1={f1_stat:.4f}")
    print(f"  Instance Ranking: {rank_stat['instance_ranking']:.3f}")
    print(f"  Trajectory Pairwise: {rank_stat['trajectory_pairwise']:.3f}")

    results["lgb_stat_only"] = {"auc": auc_stat, "f1": f1_stat, **rank_stat}

    # ═══════════════════════════════════════════════════════════════════
    # Summary
    # ═══════════════════════════════════════════════════════════════════
    print(f"\n{'='*60}")
    print("SUMMARY (no gold-answer features)")
    print(f"{'='*60}")
    print(f"{'Model':35s} {'AUC':>6s} {'InstRank':>9s} {'TrajPair':>9s}")
    print("-" * 62)
    for name, r in results.items():
        print(f"  {name:33s} {r['auc']:.4f} {r['instance_ranking']:>8.3f} {r['trajectory_pairwise']:>8.3f}")

    # Save
    Path("results").mkdir(exist_ok=True)
    with open("results/semantic_q_results.json", "w") as f:
        json.dump(results, f, indent=2, default=lambda x: float(x) if isinstance(x, (np.floating, np.integer)) else x)
    lgb_model.save_model("results/q_lgb_pca.txt")
    print(f"\nSaved to results/")


if __name__ == "__main__":
    main()
