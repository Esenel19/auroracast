"""TP5B (étape 15) : tests de comportement demandés par l'énoncé (§ 07, étape 8)."""

import importlib.util
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tp5b" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gd, rg = _load("gradient_descent"), _load("regression")


def test_hand_table_alpha_0_1():
    h = gd.run(0.1)
    assert len(h) == 31
    expected_w = [0, 0.6, 1.08, 1.464, 1.7712]
    assert all(abs(row[1] - w) < 1e-9 for row, w in zip(h[:5], expected_w, strict=True))
    assert h[0][2:] == [9.0, -6.0]


def test_stop_statuses():
    assert gd.run_with_stop(0.5)[0] == "CONVERGE"
    assert gd.run_with_stop(0.01, max_steps=100)[0] == "LIMITE"        # limite atteinte, mais converge lentement
    assert gd.run_with_stop(1.1)[0] == "LIMITE"                        # diverge sans débordement en 1 000 pas
    status, history, msg = gd.run_with_stop(2.0)
    assert status == "NON_FINI" and "arrêt numérique" in msg and all(math.isfinite(r[1]) for r in history)


def test_exact_predictions_give_zero_cost_and_gradient():
    assert rg.evaluate([1, 2, 3, 4], [3, 5, 7, 9], 2.0, 1.0) == (0.0, 0.0, 0.0)


def test_different_sizes_refused():
    with pytest.raises(ValueError, match="tailles"):
        rg.evaluate([1, 2], [1], 0, 0)


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
def test_non_finite_refused(bad):
    with pytest.raises(ValueError, match="NaN ou infinie"):
        rg.evaluate([1, bad], [1, 2], 0, 0)


@pytest.mark.parametrize("alpha", [0, -0.1, float("nan")])
def test_non_positive_rate_refused_before_training(alpha):
    with pytest.raises(ValueError, match="Taux"):
        rg.train(rg.X, rg.Y, alpha=alpha)
    with pytest.raises(ValueError, match="Taux"):
        gd.run_with_stop(alpha)


def test_excessive_rate_stops_with_documented_error():
    with pytest.raises(FloatingPointError, match="non finis"):
        rg.train(rg.X, rg.Y, alpha=1.0, steps=5000)


def test_first_update_matches_manual_calculation():
    cost, dw, db = rg.evaluate(rg.X, rg.Y, 0.0, 0.0)
    assert (cost, dw, db) == (41.0, -35.0, -12.0)
    assert abs(rg.evaluate(rg.X, rg.Y, 1.75, 0.6)[0] - 1.12875) < 1e-9


def test_gradient_matches_finite_differences():
    c = rg.finite_difference_check(rg.X, rg.Y)
    assert c["ecart_dw"] < 1e-5 and c["ecart_db"] < 1e-5


def test_logistic_step_lowers_log_loss():
    s = rg.logistic_step()
    assert s["p"] == 0.5 and s["dw"] == -1.0 and s["db"] == -0.5
    assert s["log_loss_apres"] < s["log_loss_avant"]
