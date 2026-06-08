"""Validate Heimdall's 5 theoretical hypotheses using real SWE-bench data.

Hypothesis 1: Markov approximation — P(Y|s_t) ≈ P(Y|h_t)
Hypothesis 2: Bellman consistency — V(s_t) ≈ r_t + γV(s_{t+1})
Hypothesis 3: Probability calibration — V(s_t) is a well-calibrated probability
Hypothesis 4: Information gain — IG actions reduce entropy
Hypothesis 5: Path improvement — (needs online test, skip for now)

Uses: data/swebench/semantic/ (embeddings + features + labels)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from sklearn.neural_network import MLPClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, brier_score_loss
import lightgbm as lgb


def load_data(data_dir="data/swebench/semantic"):
    d = Path(data_dir)
    emb_ctx = np.load(d / "emb_context.npy").astype(np.float32)
    emb_act = np.load(d / "emb_action.npy").astype(np.float32)
    emb_obs = np.load(d / "emb_obs.npy").astype(np.float32)
    emb_prb = np.load(d / "emb_problem.npy").astype(np.float32)
    df = pd.read_csv(d / "features.csv")
    labels = np.load(d / "labels.npy").astype(np.float32)
    stat_cols = [c for c in df.columns if c not in ("final_success", "instance_id", "trajectory_id", "step_idx")]
    return {
        "stat": df[stat_cols].values.astype(np.float32),
        "emb_ctx": emb_ctx, "emb_act": emb_act, "emb_obs": emb_obs, "emb_prb": emb_prb,
        "y": labels,
        "instance_ids": df["instance_id"].values,
        "trajectory_ids": df["trajectory_id"].values,
        "step_idx": df["step_idx"].values if "step_idx" in df.columns else np.zeros(len(labels)),
        "stat_cols": stat_cols,
        "df": df,
    }


def instance_split(ids, ratio=0.2, seed=42):
    rng = np.random.RandomState(seed)
    u = np.unique(ids)
    rng.shuffle(u)
    n = max(1, int(len(u) * ratio))
    test = set(u[:n])
    return np.array([i in test for i in ids])


# ═══════════════════════════════════════════════════════════════════════
# Hypothesis 1: Markov Approximation
# P(Y=1|s_t) ≈ P(Y=1|h_t)
# Compare: M1 using only current-step features vs M2 using history features
# ═══════════════════════════════════════════════════════════════════════

def test_h1_markov(data):
    print("=" * 60)
    print("H1: Markov Approximation — P(Y|s_t) ≈ P(Y|h_t)")
    print("=" * 60)

    stat = data["stat"]
    y = data["y"]
    test_mask = instance_split(data["instance_ids"])
    train_mask = ~test_mask

    if y[test_mask].sum() == 0 or (1 - y[test_mask]).sum() == 0:
        print("  SKIP: test set needs both classes\n")
        return {}

    # M1: Current state features only (Markov)
    # These are the instantaneous features: step, num_X, error_ratio, etc.
    params = {"objective": "binary", "metric": "auc", "learning_rate": 0.05,
              "num_leaves": 31, "verbose": -1, "seed": 42, "is_unbalance": True}

    dt1 = lgb.Dataset(stat[train_mask], label=y[train_mask])
    dv1 = lgb.Dataset(stat[test_mask], label=y[test_mask], reference=dt1)
    m1 = lgb.train(params, dt1, 300, valid_sets=[dv1], valid_names=["val"],
                   callbacks=[lgb.early_stopping(30), lgb.log_evaluation(0)])
    p1 = m1.predict(stat[test_mask])
    auc1 = roc_auc_score(y[test_mask], p1)

    # M2: History-enriched features (stat + context embedding which encodes recent history)
    pca = PCA(n_components=32, random_state=42)
    ctx_pca = pca.fit_transform(data["emb_ctx"])
    X_history = np.hstack([stat, ctx_pca])

    dt2 = lgb.Dataset(X_history[train_mask], label=y[train_mask])
    dv2 = lgb.Dataset(X_history[test_mask], label=y[test_mask], reference=dt2)
    m2 = lgb.train(params, dt2, 300, valid_sets=[dv2], valid_names=["val"],
                   callbacks=[lgb.early_stopping(30), lgb.log_evaluation(0)])
    p2 = m2.predict(X_history[test_mask])
    auc2 = roc_auc_score(y[test_mask], p2)

    delta = auc2 - auc1
    print(f"  M1 (Markov, stat only):    AUC = {auc1:.4f}")
    print(f"  M2 (History, stat+context): AUC = {auc2:.4f}")
    print(f"  Δ AUC = {delta:+.4f}")
    if abs(delta) < 0.02:
        print(f"  → Markov approximation is ACCEPTABLE (Δ < 0.02)")
    elif delta > 0.02:
        print(f"  → History helps significantly, Markov approximation is INSUFFICIENT")
    else:
        print(f"  → History hurts, Markov features are SUFFICIENT")
    print()
    return {"m1_auc": auc1, "m2_auc": auc2, "delta": delta}


# ═══════════════════════════════════════════════════════════════════════
# Hypothesis 2: Bellman Consistency
# V(s_t) ≈ r_t + γ V(s_{t+1})
# ═══════════════════════════════════════════════════════════════════════

def test_h2_bellman(data):
    print("=" * 60)
    print("H2: Bellman Consistency — V(s_t) ≈ r_t + γV(s_{t+1})")
    print("=" * 60)

    stat = data["stat"]
    y = data["y"]
    traj_ids = data["trajectory_ids"]
    step_idx = data["step_idx"]

    # Train V(s) model on all data
    test_mask = instance_split(data["instance_ids"])
    train_mask = ~test_mask

    if y[test_mask].sum() == 0:
        print("  SKIP: need positive examples in test\n")
        return {}

    params = {"objective": "binary", "metric": "auc", "learning_rate": 0.05,
              "num_leaves": 31, "verbose": -1, "seed": 42, "is_unbalance": True}
    dt = lgb.Dataset(stat[train_mask], label=y[train_mask])
    dv = lgb.Dataset(stat[test_mask], label=y[test_mask], reference=dt)
    model = lgb.train(params, dt, 200, valid_sets=[dv], valid_names=["val"],
                      callbacks=[lgb.early_stopping(30), lgb.log_evaluation(0)])

    # Predict V for all steps
    v_all = model.predict(stat)

    # Compute Bellman residuals on test set
    # For each consecutive (s_t, s_{t+1}) in same trajectory:
    #   residual = |V(s_t) - (r_t + γ * V(s_{t+1}))|
    # r_t = 0 for intermediate steps, r_T = Y for final step
    gamma = 0.99
    residuals = []

    # Group by trajectory
    df_temp = pd.DataFrame({
        "traj": traj_ids, "step": step_idx, "v": v_all, "y": y,
        "test": test_mask,
    })

    for traj_id, group in df_temp[df_temp["test"]].groupby("traj"):
        group = group.sort_values("step")
        vs = group["v"].values
        ys = group["y"].values
        T = len(vs)
        for t in range(T - 1):
            r_t = 0.0  # intermediate reward = 0
            bellman_target = r_t + gamma * vs[t + 1]
            residual = abs(vs[t] - bellman_target)
            residuals.append(residual)
        # Final step: r_T = Y
        if T > 0:
            r_T = ys[-1]
            residual = abs(vs[-1] - r_T)
            residuals.append(residual)

    residuals = np.array(residuals)
    mean_res = residuals.mean()
    median_res = np.median(residuals)
    max_res = residuals.max()

    print(f"  Bellman residual (|V(s_t) - [r_t + γV(s_t+1)]|):")
    print(f"    Mean:   {mean_res:.4f}")
    print(f"    Median: {median_res:.4f}")
    print(f"    Max:    {max_res:.4f}")
    print(f"    Std:    {residuals.std():.4f}")

    if mean_res < 0.1:
        print(f"  → Bellman consistency is STRONG (mean < 0.1)")
    elif mean_res < 0.2:
        print(f"  → Bellman consistency is MODERATE (mean < 0.2)")
    else:
        print(f"  → Bellman consistency is WEAK — V acts as static classifier, not value function")
    print()
    return {"mean": mean_res, "median": median_res, "max": max_res, "std": residuals.std()}


# ═══════════════════════════════════════════════════════════════════════
# Hypothesis 3: Probability Calibration
# V(s_t) should be a well-calibrated probability
# ═══════════════════════════════════════════════════════════════════════

def test_h3_calibration(data):
    print("=" * 60)
    print("H3: Probability Calibration — V(s_t) as true probability")
    print("=" * 60)

    stat = data["stat"]
    y = data["y"]
    test_mask = instance_split(data["instance_ids"])
    train_mask = ~test_mask

    if y[test_mask].sum() == 0:
        print("  SKIP\n")
        return {}

    params = {"objective": "binary", "metric": "auc", "learning_rate": 0.05,
              "num_leaves": 31, "verbose": -1, "seed": 42, "is_unbalance": True}
    dt = lgb.Dataset(stat[train_mask], label=y[train_mask])
    dv = lgb.Dataset(stat[test_mask], label=y[test_mask], reference=dt)
    model = lgb.train(params, dt, 200, valid_sets=[dv], valid_names=["val"],
                      callbacks=[lgb.early_stopping(30), lgb.log_evaluation(0)])

    v_pred = model.predict(stat[test_mask])
    y_test = y[test_mask]

    # Brier Score
    brier = brier_score_loss(y_test, v_pred)

    # ECE (Expected Calibration Error)
    n_bins = 10
    bin_edges = np.linspace(0, 1, n_bins + 1)
    ece = 0.0
    calibration_table = []

    for i in range(n_bins):
        mask = (v_pred >= bin_edges[i]) & (v_pred < bin_edges[i + 1])
        if mask.sum() == 0:
            continue
        bin_conf = v_pred[mask].mean()
        bin_acc = y_test[mask].mean()
        bin_size = mask.sum()
        ece += (bin_size / len(y_test)) * abs(bin_acc - bin_conf)
        calibration_table.append({
            "bin": f"[{bin_edges[i]:.1f}, {bin_edges[i+1]:.1f})",
            "count": int(bin_size),
            "predicted": round(bin_conf, 3),
            "actual": round(bin_acc, 3),
            "gap": round(abs(bin_acc - bin_conf), 3),
        })

    print(f"  Brier Score: {brier:.4f} (lower = better, 0 = perfect)")
    print(f"  ECE:         {ece:.4f} (lower = better, 0 = perfectly calibrated)")
    print(f"\n  Calibration table:")
    print(f"  {'Bin':20s} {'Count':>6s} {'Predicted':>10s} {'Actual':>8s} {'Gap':>6s}")
    for row in calibration_table:
        print(f"  {row['bin']:20s} {row['count']:6d} {row['predicted']:10.3f} {row['actual']:8.3f} {row['gap']:6.3f}")

    if ece < 0.05:
        print(f"\n  → Calibration is EXCELLENT (ECE < 0.05)")
    elif ece < 0.10:
        print(f"\n  → Calibration is ACCEPTABLE (ECE < 0.10)")
    else:
        print(f"\n  → Calibration is POOR — needs Platt scaling or isotonic regression")
    print()
    return {"brier": brier, "ece": ece, "calibration": calibration_table}


# ═══════════════════════════════════════════════════════════════════════
# Hypothesis 4: Information Gain
# High-IG actions should reduce entropy: IG(a_t) ↑ → H(Y|s_{t+1}) ↓
# ═══════════════════════════════════════════════════════════════════════

def test_h4_information_gain(data):
    print("=" * 60)
    print("H4: Information Gain — IG actions reduce uncertainty")
    print("=" * 60)

    stat = data["stat"]
    y = data["y"]
    traj_ids = data["trajectory_ids"]
    step_idx = data["step_idx"]
    df = data["df"]

    # Train V model
    test_mask = instance_split(data["instance_ids"])
    train_mask = ~test_mask

    if y[test_mask].sum() == 0:
        print("  SKIP\n")
        return {}

    params = {"objective": "binary", "metric": "auc", "learning_rate": 0.05,
              "num_leaves": 31, "verbose": -1, "seed": 42, "is_unbalance": True}
    dt = lgb.Dataset(stat[train_mask], label=y[train_mask])
    model = lgb.train(params, dt, 200, callbacks=[lgb.log_evaluation(0)])

    v_all = model.predict(stat)

    # Compute entropy at each step: H(Y|s_t) = -p*log(p) - (1-p)*log(1-p)
    def binary_entropy(p):
        p = np.clip(p, 1e-10, 1 - 1e-10)
        return -p * np.log2(p) - (1 - p) * np.log2(1 - p)

    h_all = binary_entropy(v_all)

    # For consecutive steps in same trajectory, compute ΔH
    # Then group by action type and see which actions reduce entropy most
    action_cols = [c for c in df.columns if c.startswith("a_")]
    action_types = [c.replace("a_", "") for c in action_cols]

    df_temp = pd.DataFrame({
        "traj": traj_ids, "step": step_idx, "h": h_all, "v": v_all,
    })
    for c in action_cols:
        df_temp[c] = df[c].values

    delta_h_by_action = {at: [] for at in action_types}

    for traj_id, group in df_temp.groupby("traj"):
        group = group.sort_values("step")
        hs = group["h"].values
        for t in range(len(hs) - 1):
            dh = hs[t] - hs[t + 1]  # positive = entropy decreased (good)
            row = group.iloc[t]
            for at in action_types:
                if row.get(f"a_{at}", 0) == 1:
                    delta_h_by_action[at].append(dh)
                    break

    print(f"  Entropy change (ΔH = H(s_t) - H(s_t+1)) by action type:")
    print(f"  {'Action':15s} {'Count':>6s} {'Mean ΔH':>9s} {'Median ΔH':>10s} {'% Reduced':>10s}")
    print(f"  {'-'*55}")

    ig_results = {}
    for at in action_types:
        dhs = delta_h_by_action[at]
        if len(dhs) < 10:
            continue
        dhs = np.array(dhs)
        mean_dh = dhs.mean()
        median_dh = np.median(dhs)
        pct_reduced = (dhs > 0).mean() * 100
        print(f"  {at:15s} {len(dhs):6d} {mean_dh:+9.4f} {median_dh:+10.4f} {pct_reduced:9.1f}%")
        ig_results[at] = {"mean_delta_h": mean_dh, "pct_reduced": pct_reduced, "count": len(dhs)}

    # Overall correlation: does positive ΔH correlate with success?
    all_dhs = []
    all_success = []
    for traj_id, group in df_temp.groupby("traj"):
        group = group.sort_values("step")
        hs = group["h"].values
        if len(hs) > 1:
            total_dh = hs[0] - hs[-1]  # total entropy reduction over trajectory
            all_dhs.append(total_dh)
            all_success.append(y[(df_temp["traj"] == traj_id).values][0])

    if len(all_dhs) > 10:
        corr = np.corrcoef(all_dhs, all_success)[0, 1]
        print(f"\n  Correlation(total ΔH, success) = {corr:.4f}")
        if corr > 0.1:
            print(f"  → POSITIVE correlation: entropy reduction predicts success")
        elif corr < -0.1:
            print(f"  → NEGATIVE correlation: unexpected, entropy increases in successful runs")
        else:
            print(f"  → WEAK correlation: entropy change is not a strong success signal")
    print()
    return ig_results


# ═══════════════════════════════════════════════════════════════════════
# Hypothesis 5: Linter Rules (Risk indicators)
# P(Y=0 | rule_triggered) > P(Y=0 | rule_not_triggered)
# ═══════════════════════════════════════════════════════════════════════

def test_h5_risk_rules(data):
    print("=" * 60)
    print("H5: Risk Rules — do error patterns predict failure?")
    print("=" * 60)

    df = data["df"]
    y = data["y"]

    # Define risk rules based on features
    rules = {
        "HIGH_ERROR_RATIO": df["error_ratio"] > 0.3 if "error_ratio" in df.columns else np.zeros(len(y), dtype=bool),
        "REPEATED_ACTIONS": df["repeated_action_count"] > 2 if "repeated_action_count" in df.columns else np.zeros(len(y), dtype=bool),
        "MANY_FAILED_SEARCHES": df["num_failed_searches"] > 3 if "num_failed_searches" in df.columns else np.zeros(len(y), dtype=bool),
        "LONG_TRAJECTORY": df["step"] > 30 if "step" in df.columns else np.zeros(len(y), dtype=bool),
        "NO_EDITS_LATE": (df["num_edits"] == 0) & (df["step"] > 10) if "num_edits" in df.columns and "step" in df.columns else np.zeros(len(y), dtype=bool),
        "MANY_ERRORS": df["num_errors"] > 5 if "num_errors" in df.columns else np.zeros(len(y), dtype=bool),
    }

    base_fail = (y == 0).mean()
    print(f"  Base failure rate: {base_fail:.3f}")
    print(f"\n  {'Rule':25s} {'Triggered':>9s} {'Fail|Trig':>10s} {'Fail|No':>8s} {'Lift':>6s}")
    print(f"  {'-'*62}")

    rule_results = {}
    for rule_name, triggered in rules.items():
        triggered = np.array(triggered, dtype=bool)
        n_trig = triggered.sum()
        if n_trig < 10 or (~triggered).sum() < 10:
            continue
        fail_if_trig = (y[triggered] == 0).mean()
        fail_if_not = (y[~triggered] == 0).mean()
        lift = fail_if_trig / base_fail if base_fail > 0 else 0

        print(f"  {rule_name:25s} {n_trig:9d} {fail_if_trig:10.3f} {fail_if_not:8.3f} {lift:6.2f}")
        rule_results[rule_name] = {"n": int(n_trig), "fail_rate": fail_if_trig, "lift": lift}

    print()
    return rule_results


# ═══════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════

def main():
    print("Loading data...\n")
    data = load_data()

    results = {}
    results["H1_markov"] = test_h1_markov(data)
    results["H2_bellman"] = test_h2_bellman(data)
    results["H3_calibration"] = test_h3_calibration(data)
    results["H4_information_gain"] = test_h4_information_gain(data)
    results["H5_risk_rules"] = test_h5_risk_rules(data)

    # Summary
    print("=" * 60)
    print("THEORY VALIDATION SUMMARY")
    print("=" * 60)

    h1 = results["H1_markov"]
    if h1:
        delta = h1.get("delta", 0)
        verdict = "PASS" if abs(delta) < 0.02 else ("PARTIAL" if abs(delta) < 0.05 else "FAIL")
        print(f"  H1 Markov:      {verdict} (Δ AUC = {delta:+.4f})")

    h2 = results["H2_bellman"]
    if h2:
        m = h2.get("mean", 1)
        verdict = "PASS" if m < 0.1 else ("PARTIAL" if m < 0.2 else "FAIL")
        print(f"  H2 Bellman:     {verdict} (mean residual = {m:.4f})")

    h3 = results["H3_calibration"]
    if h3:
        ece = h3.get("ece", 1)
        verdict = "PASS" if ece < 0.05 else ("PARTIAL" if ece < 0.10 else "FAIL")
        print(f"  H3 Calibration: {verdict} (ECE = {ece:.4f})")

    h4 = results["H4_information_gain"]
    # Check if validate/search actions have positive mean_delta_h
    if h4:
        validate_ig = h4.get("validate", {}).get("mean_delta_h", 0)
        print(f"  H4 Info Gain:   validate ΔH={validate_ig:+.4f}")

    print()

    Path("results").mkdir(exist_ok=True)
    with open("results/theory_validation.json", "w") as f:
        json.dump(results, f, indent=2, default=lambda x: float(x) if isinstance(x, (np.floating, np.integer)) else x)
    print("Saved to results/theory_validation.json")


if __name__ == "__main__":
    main()
