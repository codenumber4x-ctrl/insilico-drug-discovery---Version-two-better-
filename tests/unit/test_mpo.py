"""MPO desirability scoring tests."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.services.mpo_scoring import MPOConfig, desirability, mpo_score


def test_desirability_directions():
    cfg = MPOConfig()
    # QED: higher better
    assert desirability("qed", 0.9, cfg) == 1.0
    assert desirability("qed", 0.2, cfg) == 0.0
    # affinity: more negative better
    assert desirability("affinity_kcal_mol", -12.0, cfg) == 1.0
    assert desirability("affinity_kcal_mol", -6.0, cfg) == 0.0
    assert 0.4 < desirability("affinity_kcal_mol", -9.0, cfg) < 0.6
    # hERG: lower better
    assert desirability("hERG", 0.1, cfg) == 1.0
    assert desirability("hERG", 0.9, cfg) == 0.0


def test_mpo_ranks_strong_over_weak():
    strong = mpo_score({"qed": 0.8, "affinity_kcal_mol": -11.0, "sa_score": 2.5, "hERG": 0.1})
    weak = mpo_score({"qed": 0.3, "affinity_kcal_mol": -6.5, "sa_score": 5.5, "hERG": 0.9})
    assert strong["mpo"] > weak["mpo"]
    # A zero-desirability property (hERG 0.9) collapses the geometric-mean MPO.
    assert weak["mpo"] < 0.1


def test_mpo_empty():
    assert mpo_score({})["mpo"] is None
