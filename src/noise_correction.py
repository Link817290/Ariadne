"""Noise-aware label correction for agent trajectories.

Problem: final_success is a noisy label for step-level quality.
  - "Successful" trajectories may contain bad steps (lucky fixes, unnecessary detours)
  - "Failed" trajectories may contain good steps (correct approach, one mistake at the end)

Solution: Apply CORES²-inspired confidence-based sample sieving.

Reference:
  - Cheng et al., "Learning with Instance-Dependent Label Noise: A Sample Sieve Approach" (ICLR 2021)
  - Zhu et al., "Learning with Noisy Labels Revisited" (2021)

Methods:
  1. Soft labeling: replace binary 0/1 with ORM probability
  2. Confidence sieving: only trust high-confidence labels
  3. Noise transition estimation: P(observed_label | true_label)
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression


def soft_label(orm_scores: np.ndarray, original_labels: np.ndarray,
               alpha: float = 0.7) -> np.ndarray:
    """Replace hard labels with soft labels blending ORM prediction and original.

    soft_y = α * orm_score + (1 - α) * original_label

    This handles cases where:
      - original_label=1 but orm_score=0.3 → soft=0.51 (probably lucky success)
      - original_label=0 but orm_score=0.8 → soft=0.56 (probably near-miss)
    """
    return alpha * orm_scores + (1 - alpha) * original_labels


def confidence_sieve(orm_scores: np.ndarray, original_labels: np.ndarray,
                     confidence_threshold: float = 0.3) -> np.ndarray:
    """CORES²-inspired sample sieving: return mask of high-confidence samples.

    A sample is "confident" if ORM and original label agree:
      - label=1 and orm_score > 0.5 + threshold → confident positive
      - label=0 and orm_score < 0.5 - threshold → confident negative
      - otherwise → uncertain, should be down-weighted or excluded

    Returns boolean mask (True = confident).
    """
    confident_positive = (original_labels == 1) & (orm_scores > 0.5 + confidence_threshold)
    confident_negative = (original_labels == 0) & (orm_scores < 0.5 - confidence_threshold)
    return confident_positive | confident_negative


def estimate_noise_transition(orm_scores: np.ndarray, original_labels: np.ndarray,
                              n_bins: int = 10) -> dict:
    """Estimate noise transition matrix T.

    T[i][j] = P(observed_label = j | true_label = i)

    Uses ORM scores as proxy for "true label":
      - High ORM score → likely truly successful
      - Low ORM score → likely truly failed

    Returns:
      T: 2x2 matrix [[P(obs=0|true=0), P(obs=1|true=0)],
                      [P(obs=0|true=1), P(obs=1|true=1)]]
      stats: diagnostic info
    """
    # Split into "likely true positive" and "likely true negative" by ORM
    likely_positive = orm_scores > 0.7  # high ORM → probably truly good
    likely_negative = orm_scores < 0.3  # low ORM → probably truly bad

    if likely_positive.sum() < 10 or likely_negative.sum() < 10:
        return {"T": [[0.9, 0.1], [0.1, 0.9]], "stats": {"insufficient_data": True}}

    # P(observed=1 | likely_true=1) — true positive rate
    tpr = original_labels[likely_positive].mean()
    # P(observed=0 | likely_true=0) — true negative rate
    tnr = 1 - original_labels[likely_negative].mean()

    T = [
        [tnr, 1 - tnr],      # [P(obs=0|true=0), P(obs=1|true=0)]
        [1 - tpr, tpr],       # [P(obs=0|true=1), P(obs=1|true=1)]
    ]

    return {
        "T": T,
        "stats": {
            "true_positive_rate": float(tpr),
            "true_negative_rate": float(tnr),
            "flip_rate_0to1": float(1 - tnr),  # false success labels
            "flip_rate_1to0": float(1 - tpr),   # false failure labels
            "n_likely_positive": int(likely_positive.sum()),
            "n_likely_negative": int(likely_negative.sum()),
        },
    }


def correct_labels(original_labels: np.ndarray, orm_scores: np.ndarray,
                   T: list[list[float]]) -> np.ndarray:
    """Apply noise transition matrix to correct labels.

    Uses Bayes rule:
      P(true=1 | observed, orm) ∝ P(observed | true=1) * P(true=1 | orm)

    Returns corrected soft labels.
    """
    T = np.array(T)
    prior_positive = orm_scores  # use ORM as prior
    prior_negative = 1 - orm_scores

    # Likelihood
    p_obs_given_pos = np.where(original_labels == 1, T[1, 1], T[1, 0])
    p_obs_given_neg = np.where(original_labels == 1, T[0, 1], T[0, 0])

    # Posterior
    numerator = p_obs_given_pos * prior_positive
    denominator = numerator + p_obs_given_neg * prior_negative
    denominator = np.clip(denominator, 1e-10, None)

    return numerator / denominator


class NoiseCorrectedTrainer:
    """Train models with noise-corrected labels.

    Pipeline:
      1. Train initial ORM on raw labels
      2. Use ORM scores to estimate noise
      3. Correct labels using noise transition matrix
      4. Retrain on corrected labels
    """

    def __init__(self, confidence_threshold: float = 0.3, alpha: float = 0.7):
        self.confidence_threshold = confidence_threshold
        self.alpha = alpha

    def correct(self, orm_scores: np.ndarray, original_labels: np.ndarray) -> dict:
        """Run full noise correction pipeline."""
        # Step 1: Estimate noise
        noise = estimate_noise_transition(orm_scores, original_labels)

        # Step 2: Confidence sieve
        confident_mask = confidence_sieve(orm_scores, original_labels, self.confidence_threshold)

        # Step 3: Correct labels
        corrected = correct_labels(original_labels, orm_scores, noise["T"])

        # Step 4: Soft blend
        soft = soft_label(orm_scores, original_labels, self.alpha)

        return {
            "corrected_labels": corrected,
            "soft_labels": soft,
            "confident_mask": confident_mask,
            "noise_transition": noise,
            "stats": {
                "n_total": len(original_labels),
                "n_confident": int(confident_mask.sum()),
                "n_uncertain": int((~confident_mask).sum()),
                "confidence_ratio": float(confident_mask.mean()),
                "label_flip_rate": float(np.abs(corrected - original_labels).mean()),
            },
        }
