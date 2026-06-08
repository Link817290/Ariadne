"""Unified trajectory quality scorer: combines ORM + PRM + noise correction.

This is the main interface for scoring agent trajectories.

Architecture:
  Layer 1 (ORM):   Fast behavioral pattern scoring → P(success)
  Layer 2 (PRM):   LLM semantic evaluation → step-level quality
  Layer 3 (Noise): CORES²-style label correction → cleaned scores

Output: a quality score per trajectory that can be used to:
  1. Filter training data for SFT
  2. Rank trajectories (Best-of-N selection)
  3. Early-stop bad trajectories
  4. Diagnose agent failure patterns

Usage:
    scorer = TrajectoryScorer(orm_model_path="results/orm.txt")
    scores = scorer.score(trajectories)
    filtered = scorer.filter(trajectories, threshold=0.6)
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


class TrajectoryScorer:
    """Unified scoring interface."""

    def __init__(self, orm=None, prm=None, weights=None):
        """
        Args:
            orm: trained ORM instance (or None to skip)
            prm: PRM instance with LLM access (or None to skip)
            weights: {"orm": 0.4, "prm": 0.6} for combining scores
        """
        self.orm = orm
        self.prm = prm
        self.weights = weights or {"orm": 0.4, "prm": 0.6}

    def score(self, trajs: list[dict], use_prm: bool = True,
              max_prm_steps: int = 15) -> list[dict]:
        """Score a batch of trajectories.

        Returns list of dicts with:
          - orm_score: P(success) from behavioral model
          - prm_progress: avg step progress from LLM
          - prm_quality: avg step quality from LLM
          - combined_score: weighted combination
          - diagnosis: failure pattern tags
        """
        results = []

        # ORM scoring (fast, batch)
        orm_scores = None
        if self.orm:
            df = self.orm.build_dataset(trajs)
            orm_scores = self.orm.predict(df)

        # PRM scoring (slow, per-trajectory)
        prm_scores = None
        if use_prm and self.prm:
            prm_results = self.prm.score_batch(trajs, max_steps=max_prm_steps)
            prm_scores = prm_results

        for i, traj in enumerate(trajs):
            result = {
                "instance_id": traj["instance_id"],
                "model": traj.get("model", ""),
                "final_success": traj["final_success"],
                "num_steps": traj["num_steps"],
            }

            # ORM
            if orm_scores is not None:
                result["orm_score"] = float(orm_scores[i])

            # PRM
            if prm_scores and i < len(prm_scores):
                ps = prm_scores[i]
                result["prm_progress"] = ps["avg_progress"]
                result["prm_quality"] = ps["avg_quality"]
                result["prm_steps"] = ps["scored_steps"]
                # Normalize to 0-1
                result["prm_score"] = (ps["avg_progress"] + ps["avg_quality"]) / 20.0

            # Combined score
            orm_s = result.get("orm_score", 0.5)
            prm_s = result.get("prm_score", 0.5)
            w = self.weights
            result["combined_score"] = w["orm"] * orm_s + w["prm"] * prm_s

            # Diagnosis
            result["diagnosis"] = self._diagnose(traj, result)

            results.append(result)

        return results

    def _diagnose(self, traj: dict, scores: dict) -> list[str]:
        """Identify failure patterns."""
        tags = []
        steps = traj["steps"]
        n = len(steps)

        # Behavioral patterns
        error_count = sum(1 for s in steps if s["observation"]["has_error"])
        if error_count / max(n, 1) > 0.4:
            tags.append("HIGH_ERROR_RATE")

        # Repeated actions
        max_repeat = 1
        cur = 1
        for i in range(1, n):
            if steps[i]["action_type"] == steps[i-1]["action_type"]:
                cur += 1
                max_repeat = max(max_repeat, cur)
            else:
                cur = 1
        if max_repeat > 4:
            tags.append("EXCESSIVE_REPETITION")

        # No edits
        edits = sum(1 for s in steps if s["action_type"] == "edit_file")
        if edits == 0 and n > 5:
            tags.append("NO_EDITS")

        # No reads before edit
        first_edit = next((i for i, s in enumerate(steps) if s["action_type"] == "edit_file"), n)
        first_read = next((i for i, s in enumerate(steps) if s["action_type"] == "read_file"), n)
        if first_edit < first_read:
            tags.append("EDIT_BEFORE_READ")

        # Long trajectory
        if n > 30:
            tags.append("VERY_LONG")

        # Low ORM
        if scores.get("orm_score", 1) < 0.2:
            tags.append("LOW_ORM_SCORE")

        # Low PRM
        if scores.get("prm_score", 1) < 0.3:
            tags.append("LOW_PRM_SCORE")

        return tags

    def filter(self, trajs: list[dict], threshold: float = 0.5,
               use_prm: bool = False) -> tuple[list[dict], list[dict]]:
        """Split trajectories into high-quality and low-quality.

        Returns (high_quality, low_quality).
        """
        scores = self.score(trajs, use_prm=use_prm)
        high = []
        low = []
        for traj, score in zip(trajs, scores):
            if score["combined_score"] >= threshold:
                high.append(traj)
            else:
                low.append(traj)
        return high, low

    def rank(self, trajs: list[dict], use_prm: bool = False) -> list[dict]:
        """Rank trajectories by quality score (best first)."""
        scores = self.score(trajs, use_prm=use_prm)
        indexed = list(enumerate(scores))
        indexed.sort(key=lambda x: -x[1]["combined_score"])
        return [{"rank": rank, "trajectory": trajs[idx], **scores[idx]}
                for rank, (idx, _) in enumerate(indexed)]
