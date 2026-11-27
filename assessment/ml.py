"""
Deferred time-series ML review aids (DTW reference similarity & per-athlete Isolation Forest).
Retained in the architecture per README Sections 5 & 10, gated by minimum comparable session count
so models are never fit to 2-3 pilot sessions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import numpy as np

MIN_COMPARABLE_SESSIONS_FOR_ANOMALY = 10


@dataclass
class MLReviewAidResult:
    status: str  # insufficient_evidence | review_indicated | within_protocol
    method: str
    score: Optional[float]
    reason: str


def check_per_athlete_anomaly(
    comparable_feature_vectors: List[List[float]],
    current_vector: List[float],
) -> MLReviewAidResult:
    """
    Per-athlete Isolation Forest review aid.
    Explicitly abstains until at least MIN_COMPARABLE_SESSIONS_FOR_ANOMALY comparable sessions exist.
    """
    if len(comparable_feature_vectors) < MIN_COMPARABLE_SESSIONS_FOR_ANOMALY:
        return MLReviewAidResult(
            status="insufficient_evidence",
            method="isolation_forest",
            score=None,
            reason=(
                f"Requires at least {MIN_COMPARABLE_SESSIONS_FOR_ANOMALY} comparable sessions; "
                f"only {len(comparable_feature_vectors)} available."
            ),
        )
    try:
        from sklearn.ensemble import IsolationForest

        x_hist = np.asarray(comparable_feature_vectors, dtype=np.float64)
        x_curr = np.asarray([current_vector], dtype=np.float64)
        clf = IsolationForest(random_state=42, contamination=0.1)
        clf.fit(x_hist)
        score = float(clf.decision_function(x_curr)[0])
        pred = int(clf.predict(x_curr)[0])
        return MLReviewAidResult(
            status="review_indicated" if pred == -1 else "within_protocol",
            method="isolation_forest",
            score=round(score, 4),
            reason="Review aid only; not a technique verdict.",
        )
    except ImportError:
        return MLReviewAidResult(
            status="insufficient_evidence",
            method="isolation_forest",
            score=None,
            reason="scikit-learn not installed in current runtime.",
        )
