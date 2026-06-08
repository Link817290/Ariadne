"""Build tabular dataset from raw trajectory JSONL files."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
from src.datasets import build_dataset_from_dir


def main():
    raw_dir = Path("data/raw")
    output_dir = Path("data/processed")
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Loading trajectories from {raw_dir}...")
    df = build_dataset_from_dir(raw_dir)

    print(f"Total samples: {len(df)}")
    print(f"  Chosen actions: {df['is_chosen'].sum()}")
    print(f"  Unchosen actions: {(~df['is_chosen']).sum()}")
    print(f"  Tasks: {df['task_id'].nunique()}")
    print(f"  Trajectories: {df['trajectory_id'].nunique()}")
    print(f"  Domains: {df['domain'].unique().tolist()}")
    print(f"  Success rate: {df[df['is_chosen']]['final_success'].mean():.3f}")
    print()

    # Per-domain stats
    for domain in sorted(df["domain"].unique()):
        d = df[(df["domain"] == domain) & df["is_chosen"]]
        print(f"  [{domain}] {len(d)} steps, {d['task_id'].nunique()} tasks, "
              f"success={d['final_success'].mean():.2f}")

    output_path = output_dir / "step_samples.csv"
    df.to_csv(output_path, index=False)
    print(f"\nSaved to {output_path}")


if __name__ == "__main__":
    main()
