"""Multi-Parameter Optimization (MPO) desirability scoring.

Maps raw properties to [0,1] desirabilities and combines them into a single
weighted score (geometric mean, so any zero-desirability property tanks the
candidate — the standard MPO behavior). Weights + desirability targets are
configurable per project; sensible defaults are provided.
"""
from __future__ import annotations

from dataclasses import dataclass, field


def _ramp_up(x: float, lo: float, hi: float) -> float:
    """0 below lo, 1 above hi, linear between (higher is better)."""
    if x <= lo:
        return 0.0
    if x >= hi:
        return 1.0
    return (x - lo) / (hi - lo)


def _ramp_down(x: float, lo: float, hi: float) -> float:
    """1 below lo, 0 above hi (lower is better)."""
    if x <= lo:
        return 1.0
    if x >= hi:
        return 0.0
    return 1.0 - (x - lo) / (hi - lo)


@dataclass
class MPOConfig:
    # (weight, direction, lo, hi); direction 'up' = higher better, 'down' = lower better.
    components: dict[str, tuple[float, str, float, float]] = field(
        default_factory=lambda: {
            # key -> (weight, direction, lo, hi)
            "qed": (1.0, "up", 0.2, 0.9),
            "affinity_kcal_mol": (1.5, "down_neg", -12.0, -6.0),  # more negative better
            "sa_score": (0.8, "down", 2.0, 6.0),
            "hERG": (1.0, "down", 0.3, 0.8),
            "AMES": (0.6, "down", 0.3, 0.8),
            "DILI": (0.6, "down", 0.4, 0.9),
        }
    )


def desirability(key: str, value: float, cfg: MPOConfig) -> float | None:
    spec = cfg.components.get(key)
    if spec is None or value is None:
        return None
    _, direction, lo, hi = spec
    if direction == "up":
        return _ramp_up(value, lo, hi)
    if direction == "down":
        return _ramp_down(value, lo, hi)
    if direction == "down_neg":
        # affinity: value=-12 (lo) -> 1 (great); value=-6 (hi) -> 0 (weak)
        return _ramp_down(value, lo, hi)
    return None


def mpo_score(properties: dict[str, float], cfg: MPOConfig | None = None) -> dict:
    """Return {'mpo': float|None, 'desirabilities': {...}} for a property dict."""
    cfg = cfg or MPOConfig()
    desis: dict[str, float] = {}
    weights: dict[str, float] = {}
    for key, (w, *_rest) in cfg.components.items():
        if key in properties and properties[key] is not None:
            d = desirability(key, float(properties[key]), cfg)
            if d is not None:
                desis[key] = round(d, 3)
                weights[key] = w

    if not desis:
        return {"mpo": None, "desirabilities": {}}

    # Weighted geometric mean.
    import math

    total_w = sum(weights.values())
    log_sum = sum(weights[k] * math.log(max(desis[k], 1e-6)) for k in desis)
    mpo = math.exp(log_sum / total_w)
    return {"mpo": round(mpo, 3), "desirabilities": desis}
