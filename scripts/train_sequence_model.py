"""Test whether sequence modeling improves over snapshot features.

Compares:
  M1: LightGBM on current-step statistics (snapshot)
  M2: LightGBM on action sequence n-gram features (captures order)
  M3: Simple RNN-like features (running statistics with decay)

If M2 or M3 >> M1, then sequence/temporal modeling is valuable.
If M2 ≈ M1, then action order doesn't matter much.
"""

from __future__ import annotations

import json
from pathlib import Path
from collections import Counter

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.metrics import roc_auc_score
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression


# ═══════════════════════════════════════════════════════════════════════
# Load parsed trajectories and build sequence features
# ═══════════════════════════════════════════════════════════════════════

ACTION_TYPES = ["think", "search", "read_file", "edit_file", "write_file",
                "validate", "run_command", "finish"]
AT_TO_IDX = {a: i for i, a in enumerate(ACTION_TYPES)}


def load_trajectories(path="data/swebench/transitions.jsonl"):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def build_sequence_features(traj: dict) -> list[dict]:
    """For each step t in trajectory, build features that capture sequence patterns."""
    transitions = traj["transitions"]
    success = traj["final_success"]
    instance_id = traj["instance_id"]
    traj_id = f"{instance_id}_{traj['model']}"

    rows = []
    action_history = []  # list of action_type strings

    for t, tr in enumerate(transitions):
        atype = tr["action"]["action_type"]
        has_error = tr["observation"].get("has_error", False)
        action_history.append((atype, has_error))

        # ── Snapshot features (M1 baseline) ──
        s = tr["state_before"]
        snap = {
            "step": s.get("step", t),
            "num_searches": s.get("num_searches", 0),
            "num_reads": s.get("num_reads", 0),
            "num_edits": s.get("num_edits", 0),
            "num_writes": s.get("num_writes", 0),
            "num_validates": s.get("num_validates", 0),
            "num_commands": s.get("num_commands", 0),
            "num_errors": s.get("num_errors", 0),
            "repeated_action_count": s.get("repeated_action_count", 0),
        }

        # ── Sequence features (M2: n-grams + patterns) ──
        seq = {}

        # Bigram counts: how often did pattern (A→B) occur?
        for i in range(1, len(action_history)):
            prev_a = action_history[i-1][0]
            curr_a = action_history[i][0]
            key = f"bg_{prev_a}_{curr_a}"
            seq[key] = seq.get(key, 0) + 1

        # Trigram: last 3 action types as combined feature
        if len(action_history) >= 3:
            tri = f"{action_history[-3][0]}_{action_history[-2][0]}_{action_history[-1][0]}"
        elif len(action_history) >= 2:
            tri = f"_{action_history[-2][0]}_{action_history[-1][0]}"
        else:
            tri = f"__{action_history[-1][0]}"

        # Error patterns
        recent_5 = action_history[-5:]
        seq["recent_error_count"] = sum(1 for _, e in recent_5 if e)
        seq["recent_error_ratio"] = seq["recent_error_count"] / len(recent_5)

        # Consecutive same-action count
        consec = 1
        for i in range(len(action_history) - 2, -1, -1):
            if action_history[i][0] == action_history[-1][0]:
                consec += 1
            else:
                break
        seq["consecutive_same_action"] = consec

        # Phase detection: what fraction of actions so far are read vs edit vs run
        total = len(action_history)
        seq["read_ratio"] = sum(1 for a, _ in action_history if a == "read_file") / total
        seq["edit_ratio"] = sum(1 for a, _ in action_history if a == "edit_file") / total
        seq["search_ratio"] = sum(1 for a, _ in action_history if a == "search") / total
        seq["error_ratio_all"] = sum(1 for _, e in action_history if e) / total

        # Edit-after-read pattern (good): count of (read → edit) transitions
        read_then_edit = sum(1 for i in range(1, len(action_history))
                            if action_history[i-1][0] == "read_file" and action_history[i][0] == "edit_file")
        seq["read_then_edit_count"] = read_then_edit

        # Error-then-retry pattern (bad): count of (error → same action)
        error_retry = sum(1 for i in range(1, len(action_history))
                         if action_history[i-1][1] and action_history[i][0] == action_history[i-1][0])
        seq["error_retry_count"] = error_retry

        # Time since last edit
        last_edit = -1
        for i in range(len(action_history) - 1, -1, -1):
            if action_history[i][0] == "edit_file":
                last_edit = i
                break
        seq["steps_since_edit"] = t - last_edit if last_edit >= 0 else t + 1

        # Time since last error
        last_err = -1
        for i in range(len(action_history) - 1, -1, -1):
            if action_history[i][1]:
                last_err = i
                break
        seq["steps_since_error"] = t - last_err if last_err >= 0 else t + 1

        # ── Decayed features (M3: exponential moving average) ──
        decay = {}
        alpha = 0.3  # decay factor
        ema_error = 0.0
        ema_edit = 0.0
        ema_read = 0.0
        for i, (a, e) in enumerate(action_history):
            ema_error = alpha * float(e) + (1 - alpha) * ema_error
            ema_edit = alpha * float(a == "edit_file") + (1 - alpha) * ema_edit
            ema_read = alpha * float(a == "read_file") + (1 - alpha) * ema_read
        decay["ema_error"] = ema_error
        decay["ema_edit"] = ema_edit
        decay["ema_read"] = ema_read

        # Current action one-hot
        action_oh = {f"a_{at}": (1 if atype == at else 0) for at in ACTION_TYPES}

        row = {
            **snap, **seq, **decay, **action_oh,
            "obs_has_error": int(has_error),
            "final_success": int(success),
            "instance_id": instance_id,
            "trajectory_id": traj_id,
        }
        rows.append(row)

    return rows


def instance_split(ids, ratio=0.2, seed=42):
    rng = np.random.RandomState(seed)
    u = np.unique(ids)
    rng.shuffle(u)
    n = max(1, int(len(u) * ratio))
    test = set(u[:n])
    return np.array([i in test for i in ids])


def eval_model(y_true, y_prob, instance_ids, trajectory_ids, name):
    auc = roc_auc_score(y_true, y_prob)

    # Instance ranking
    ic = it = 0
    for iid in np.unique(instance_ids):
        m = instance_ids == iid
        sp = y_prob[m & (y_true == 1)]
        fp = y_prob[m & (y_true == 0)]
        if len(sp) > 0 and len(fp) > 0:
            if sp.mean() > fp.mean(): ic += 1
            it += 1

    # Trajectory pairwise
    tc = tt = 0
    for iid in np.unique(instance_ids):
        m = instance_ids == iid
        for tid in np.unique(trajectory_ids[m]):
            tm = (trajectory_ids == tid) & m
            t_mean = y_prob[tm].mean()
            t_label = y_true[tm][0]
            for tid2 in np.unique(trajectory_ids[m]):
                if tid2 == tid: continue
                tm2 = (trajectory_ids == tid2) & m
                t2_label = y_true[tm2][0]
                if t_label == t2_label: continue
                t2_mean = y_prob[tm2].mean()
                if (t_label == 1 and t_mean > t2_mean) or (t_label == 0 and t_mean < t2_mean):
                    tc += 1
                tt += 1

    ir = ic / it if it > 0 else 0
    tp = tc / tt if tt > 0 else 0

    print(f"  {name:40s} AUC={auc:.4f}  InstRank={ir:.3f}({it})  TrajPair={tp:.3f}({tt})")
    return {"auc": auc, "instance_ranking": ir, "trajectory_pairwise": tp}


def main():
    print("Loading trajectories...")
    trajs = load_trajectories()
    print(f"  {len(trajs)} trajectories")

    print("Building sequence features...")
    all_rows = []
    for traj in trajs:
        all_rows.extend(build_sequence_features(traj))
    df = pd.DataFrame(all_rows).fillna(0)
    print(f"  {len(df)} steps, {df.columns.size} features")

    y = df["final_success"].values.astype(np.float32)
    inst_ids = df["instance_id"].values
    traj_ids = df["trajectory_id"].values
    test_mask = instance_split(inst_ids, 0.2, seed=42)
    train_mask = ~test_mask

    if y[test_mask].sum() == 0:
        print("SKIP: no positive in test")
        return

    # Feature groups
    snap_cols = ["step", "num_searches", "num_reads", "num_edits", "num_writes",
                 "num_validates", "num_commands", "num_errors", "repeated_action_count"]
    action_cols = [f"a_{at}" for at in ACTION_TYPES]
    obs_cols = ["obs_has_error"]

    seq_cols = [c for c in df.columns if c.startswith(("bg_", "recent_", "consecutive_",
                "read_ratio", "edit_ratio", "search_ratio", "error_ratio_all",
                "read_then_edit", "error_retry", "steps_since"))]
    decay_cols = ["ema_error", "ema_edit", "ema_read"]

    m1_cols = snap_cols + action_cols + obs_cols
    m2_cols = m1_cols + seq_cols
    m3_cols = m1_cols + decay_cols
    m_full_cols = m1_cols + seq_cols + decay_cols

    params = {"objective": "binary", "metric": "auc", "learning_rate": 0.05,
              "num_leaves": 31, "max_depth": 6, "verbose": -1, "seed": 42,
              "is_unbalance": True, "min_child_samples": 50}

    print(f"\nTraining... (train={train_mask.sum()}, test={test_mask.sum()})")
    print(f"  Success rate: train={y[train_mask].mean():.3f}, test={y[test_mask].mean():.3f}")
    print()

    results = {}
    for name, cols in [
        ("M1: Snapshot only", m1_cols),
        ("M2: Snapshot + Sequence n-grams", m2_cols),
        ("M3: Snapshot + Decay (EMA)", m3_cols),
        ("M_full: Snapshot + Sequence + Decay", m_full_cols),
    ]:
        available = [c for c in cols if c in df.columns]
        X_tr = df.loc[train_mask, available].values.astype(np.float32)
        X_te = df.loc[test_mask, available].values.astype(np.float32)

        dt = lgb.Dataset(X_tr, label=y[train_mask])
        dv = lgb.Dataset(X_te, label=y[test_mask], reference=dt)
        model = lgb.train(params, dt, 500, valid_sets=[dv], valid_names=["val"],
                         callbacks=[lgb.early_stopping(30), lgb.log_evaluation(0)])
        p = model.predict(X_te)
        r = eval_model(y[test_mask], p, inst_ids[test_mask], traj_ids[test_mask], name)
        r["n_features"] = len(available)
        results[name] = r

        if name == "M_full: Snapshot + Sequence + Decay":
            fi = sorted(zip(available, model.feature_importance(importance_type="gain")),
                       key=lambda x: -x[1])
            print(f"\n  Top features (full model):")
            for fn, fv in fi[:15]:
                if fv > 0:
                    print(f"    {fn:35s} {fv:.0f}")

    # Summary
    print(f"\n{'='*70}")
    print("SEQUENCE vs SNAPSHOT COMPARISON")
    print(f"{'='*70}")
    for name, r in results.items():
        print(f"  {name:45s} AUC={r['auc']:.4f}  IR={r['instance_ranking']:.3f}  TP={r['trajectory_pairwise']:.3f}  ({r['n_features']} feat)")

    m1_auc = results["M1: Snapshot only"]["auc"]
    m_full_auc = results["M_full: Snapshot + Sequence + Decay"]["auc"]
    delta = m_full_auc - m1_auc
    print(f"\n  Sequence improvement: Δ AUC = {delta:+.4f}")
    if delta > 0.02:
        print(f"  → SIGNIFICANT: sequence/temporal features help, consider RNN/Transformer")
    elif delta > 0.005:
        print(f"  → MODEST: some value in sequence features, but simple features are close")
    else:
        print(f"  → MINIMAL: sequence order doesn't matter much, snapshot is sufficient")

    Path("results").mkdir(exist_ok=True)
    with open("results/sequence_comparison.json", "w") as f:
        json.dump(results, f, indent=2,
                 default=lambda x: float(x) if isinstance(x, (np.floating, np.integer)) else x)


if __name__ == "__main__":
    main()
