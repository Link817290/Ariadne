"""Main pipeline: download data → train ORM → run PRM → noise correction → evaluate.

Usage:
    # Full pipeline
    python scripts/run_pipeline.py --num-samples 5000 --prm-samples 50

    # Skip download (use existing data)
    python scripts/run_pipeline.py --skip-download --prm-samples 50

    # ORM only (no LLM needed)
    python scripts/run_pipeline.py --skip-download --skip-prm
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, brier_score_loss

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_loader import load_from_huggingface, load_from_jsonl, save_to_jsonl
from src.orm import ORM, FEATURE_COLS
from src.noise_correction import NoiseCorrectedTrainer


def instance_split(ids, labels, ratio=0.2, seed=42):
    """Split by instance, ensuring test set has both classes."""
    rng = np.random.RandomState(seed)

    # Group instances by whether they have any success
    inst_labels = {}
    for iid, y in zip(ids, labels):
        if iid not in inst_labels:
            inst_labels[iid] = set()
        inst_labels[iid].add(int(y))

    # Instances with both outcomes go to test first
    mixed = [iid for iid, ys in inst_labels.items() if len(ys) > 1]
    only_fail = [iid for iid, ys in inst_labels.items() if ys == {0}]
    only_success = [iid for iid, ys in inst_labels.items() if ys == {1}]

    rng.shuffle(mixed)
    rng.shuffle(only_fail)
    rng.shuffle(only_success)

    n_test = max(1, int(len(inst_labels) * ratio))
    # Put some mixed in test, keep most in train
    n_mixed_test = max(1, min(len(mixed) // 3, n_test))
    test_ids = set(mixed[:n_mixed_test])
    remaining = n_test - len(test_ids)
    if remaining > 0:
        pool = only_fail + only_success
        rng.shuffle(pool)
        test_ids.update(pool[:remaining])

    return np.array([i in test_ids for i in ids])


def evaluate_orm(orm, df_test, name=""):
    y = df_test["final_success"].values
    if len(np.unique(y)) < 2:
        print(f"  [{name}] SKIP: need both classes")
        return {}
    p = orm.predict(df_test)
    auc = roc_auc_score(y, p)
    brier = brier_score_loss(y, p)

    # Best-of-N: per instance, does top-scored trajectory succeed?
    df_test = df_test.copy()
    df_test["orm_score"] = p
    bon_correct = 0
    bon_total = 0
    for iid, group in df_test.groupby("instance_id"):
        if group["final_success"].nunique() < 2:
            continue
        best_idx = group["orm_score"].idxmax()
        if group.loc[best_idx, "final_success"] == 1:
            bon_correct += 1
        bon_total += 1

    bon = bon_correct / bon_total if bon_total else 0

    print(f"  [{name}] AUC={auc:.4f}  Brier={brier:.4f}  Best-of-N={bon:.3f}({bon_total} instances)")
    return {"auc": auc, "brier": brier, "best_of_n": bon}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--num-samples", type=int, default=5000)
    parser.add_argument("--data-path", default="data/swebench/parsed.jsonl")
    parser.add_argument("--skip-download", action="store_true")
    parser.add_argument("--skip-prm", action="store_true")
    parser.add_argument("--prm-samples", type=int, default=50)
    parser.add_argument("--prm-workers", type=int, default=4)
    args = parser.parse_args()

    results = {}

    # ═══ Step 1: Load data ═══
    print("=" * 60)
    print("Step 1: Load trajectories")
    print("=" * 60)

    if args.skip_download and Path(args.data_path).exists():
        print(f"  Loading from {args.data_path}...")
        trajs = load_from_jsonl(args.data_path)
    else:
        print(f"  Downloading {args.num_samples} from HuggingFace...")
        trajs = load_from_huggingface(args.num_samples)
        save_to_jsonl(trajs, args.data_path)

    success = sum(1 for t in trajs if t["final_success"])
    print(f"  Total: {len(trajs)} trajectories ({success} success, {len(trajs)-success} fail)")

    # ═══ Step 2: Train ORM ═══
    print(f"\n{'='*60}")
    print("Step 2: Train ORM (trajectory-level)")
    print("=" * 60)

    orm = ORM()
    df = orm.build_dataset(trajs)
    print(f"  Dataset: {len(df)} rows, {df['final_success'].mean():.3f} success rate")

    test_mask = instance_split(df["instance_id"].values, df["final_success"].values, 0.2, seed=42)
    df_train = df[~test_mask]
    df_test = df[test_mask]

    print(f"  Train: {len(df_train)}, Test: {len(df_test)}")

    orm.train(df_train)
    results["orm_raw"] = evaluate_orm(orm, df_test, "ORM (raw labels)")

    # Feature importance
    fi = orm.feature_importance()
    print(f"  Top features: {[f[0] for f in fi[:8]]}")
    results["top_features"] = [(n, float(v)) for n, v in fi[:10]]

    # ═══ Step 3: Noise correction ═══
    print(f"\n{'='*60}")
    print("Step 3: Noise correction (CORES2-inspired)")
    print("=" * 60)

    orm_scores_all = orm.predict(df)
    original_labels = df["final_success"].values

    corrector = NoiseCorrectedTrainer(confidence_threshold=0.3, alpha=0.7)
    correction = corrector.correct(orm_scores_all, original_labels)

    noise = correction["noise_transition"]
    stats = correction["stats"]
    print(f"  Noise transition matrix:")
    print(f"    P(obs=fail | true=fail)    = {noise['T'][0][0]:.3f}")
    print(f"    P(obs=success | true=fail) = {noise['T'][0][1]:.3f}  (false success)")
    print(f"    P(obs=fail | true=success) = {noise['T'][1][0]:.3f}  (false failure)")
    print(f"    P(obs=success | true=success) = {noise['T'][1][1]:.3f}")
    print(f"  Confident samples: {stats['n_confident']}/{stats['n_total']} ({stats['confidence_ratio']:.1%})")
    print(f"  Label flip rate: {stats['label_flip_rate']:.3f}")

    results["noise_correction"] = {
        "transition_matrix": noise["T"],
        "stats": {k: float(v) if isinstance(v, (np.floating, float)) else v for k, v in stats.items()},
    }

    # Retrain ORM on corrected labels
    print(f"\n  Retraining ORM with corrected labels...")
    df_corrected = df.copy()
    df_corrected["final_success"] = correction["corrected_labels"]

    orm_corrected = ORM()
    orm_corrected.train(df_corrected[~test_mask])

    # Evaluate on ORIGINAL test labels (ground truth)
    df_test_orig = df[test_mask].copy()
    results["orm_corrected"] = evaluate_orm(orm_corrected, df_test_orig, "ORM (corrected labels)")

    # Confident-only training
    confident_mask = correction["confident_mask"]
    train_confident = df[~test_mask & confident_mask]
    if len(train_confident) > 50 and train_confident["final_success"].nunique() > 1:
        print(f"\n  Training on confident samples only ({len(train_confident)} rows)...")
        orm_confident = ORM()
        orm_confident.train(train_confident)
        results["orm_confident"] = evaluate_orm(orm_confident, df_test_orig, "ORM (confident only)")

    # ═══ Step 4: PRM (optional) ═══
    if not args.skip_prm:
        print(f"\n{'='*60}")
        print("Step 4: PRM (LLM step-level scoring)")
        print("=" * 60)

        from src.prm import PRM
        prm = PRM(workers=args.prm_workers)

        # Balance sample
        success_trajs = [t for t in trajs if t["final_success"]][:args.prm_samples // 2]
        fail_trajs = [t for t in trajs if not t["final_success"]][:args.prm_samples // 2]
        sample = success_trajs + fail_trajs
        print(f"  Scoring {len(sample)} trajectories ({len(success_trajs)} success, {len(fail_trajs)} fail)")

        prm_results = prm.score_batch(sample)
        prm.save_scores(prm_results, "data/swebench/prm_scores.jsonl")

        # Analyze
        s_progress = [r["avg_progress"] for r in prm_results if r["final_success"]]
        f_progress = [r["avg_progress"] for r in prm_results if not r["final_success"]]
        s_quality = [r["avg_quality"] for r in prm_results if r["final_success"]]
        f_quality = [r["avg_quality"] for r in prm_results if not r["final_success"]]

        print(f"\n  PRM Results:")
        print(f"    Success: progress={np.mean(s_progress):.2f}, quality={np.mean(s_quality):.2f}")
        print(f"    Fail:    progress={np.mean(f_progress):.2f}, quality={np.mean(f_quality):.2f}")
        delta_p = np.mean(s_progress) - np.mean(f_progress)
        delta_q = np.mean(s_quality) - np.mean(f_quality)
        print(f"    Δ progress: {delta_p:+.2f}")
        print(f"    Δ quality:  {delta_q:+.2f}")

        results["prm"] = {
            "success_progress": float(np.mean(s_progress)),
            "fail_progress": float(np.mean(f_progress)),
            "delta_progress": float(delta_p),
            "delta_quality": float(delta_q),
            "n_scored": len(prm_results),
        }

    # ═══ Summary ═══
    print(f"\n{'='*60}")
    print("SUMMARY")
    print("=" * 60)
    for name, r in results.items():
        if isinstance(r, dict) and "auc" in r:
            print(f"  {name:25s} AUC={r['auc']:.4f}  Brier={r['brier']:.4f}  BoN={r.get('best_of_n',0):.3f}")

    # Save
    Path("results").mkdir(exist_ok=True)
    with open("results/pipeline_results.json", "w") as f:
        json.dump(results, f, indent=2,
                  default=lambda x: float(x) if isinstance(x, (np.floating, np.integer)) else x)
    orm.save("results/orm_model.txt")
    print(f"\nSaved to results/")


if __name__ == "__main__":
    main()
