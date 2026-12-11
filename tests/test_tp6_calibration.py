"""Étape 16 : périodes disjointes, test jamais utilisé, calibrateurs et mesures de fiabilité."""

import importlib.util
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("calibration_tp6", ROOT / "tp6" / "calibration.py")
cal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cal)


def _series():
    t, out = datetime(2018, 1, 1, tzinfo=UTC), []
    while t < datetime(2025, 1, 1, tzinfo=UTC):
        out.append((t, {}, 0))
        t += timedelta(hours=3)
    return out


def test_periods_are_disjoint_with_exclusion_zone_and_no_test():
    for h in (6, 24, 48):
        fit, c, val = cal.periods(_series(), h)
        assert fit[-1][0] < cal.CAL_START - timedelta(hours=h) <= c[0][0] - timedelta(hours=h)
        assert c[-1][0] < cal.tv.VALIDATION_START - timedelta(hours=h)
        assert val[0][0] == cal.tv.VALIDATION_START and val[-1][0] < cal.tv.TEST_START - timedelta(hours=h)


def test_reliability_and_ece():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.05, 0.05, 0.95, 0.95])
    rows, ece = cal.reliability(y, p)
    assert [r["n"] for r in rows] == [2, 2] and abs(ece - 0.05) < 1e-12
    _, ece_bad = cal.reliability(np.array([0, 0, 0, 0]), np.array([0.9] * 4))
    assert abs(ece_bad - 0.9) < 1e-12


def test_calibrators_fix_a_shifted_model_on_calibration_data():
    rng = np.random.default_rng(0)
    true = rng.uniform(0.01, 0.6, 20000)
    y = (rng.uniform(size=true.size) < true).astype(int)
    shifted = np.clip(true * 1.6, 0, 1)                      # modèle trop confiant
    fns, platt = cal.calibrators(shifted, y)
    before = cal.reliability(y, shifted)[1]
    for m in ("sigmoide", "isotone"):
        after = cal.reliability(y, fns[m](shifted))[1]
        assert after < before / 3
    assert np.all(np.diff(fns["isotone"](np.linspace(0, 1, 50))) >= 0)   # isotone = croissante
    assert platt["a"] > 0


def test_score_keys():
    s = cal.score(np.array([0, 1, 0, 1]), np.array([0.2, 0.8, 0.3, 0.6]))
    assert {"log_loss", "brier", "ece", "pr_auc", "roc_auc", "fiabilite"} <= s.keys()
