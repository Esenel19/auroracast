"""TP5A (étape 14) : tests demandés par l'énoncé (§ 08) sur analyse_cout.py."""

import importlib.util
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("analyse_cout", ROOT / "tp5a" / "analyse_cout.py")
ac = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ac)


def test_hand_calculations_to_1e_6():
    m = ac.metrics([20, 25, 30, 15, 40], [18, 30, 27, 16, 28])
    assert m["erreurs"] == [-2, 5, -3, 1, -12]
    assert abs(m["mae"] - 4.6) < 1e-6 and abs(m["mse"] - 36.6) < 1e-6
    assert abs(m["rmse"] - math.sqrt(36.6)) < 1e-6 and abs(m["huber"] - 7.3) < 1e-6


def test_exact_predictions_give_zero():
    m = ac.metrics([1, 2, 3], [1, 2, 3])
    assert m["mae"] == m["mse"] == m["rmse"] == m["huber"] == 0


def test_empty_list_is_refused():
    with pytest.raises(ValueError, match="Tailles"):
        ac.metrics([], [])


def test_different_sizes_are_refused():
    with pytest.raises(ValueError, match="Tailles"):
        ac.metrics([1, 2, 3], [1, 2])


def test_non_finite_is_refused():
    with pytest.raises(ValueError, match="non finie"):
        ac.metrics([1, 2], [1, float("nan")])


def test_huber_branches_and_continuity():
    assert ac.huber(2, 2) == 2.0 and ac.huber(5, 2) == 8.0 and ac.huber(-12, 1) == 11.5
    assert abs(ac.huber(2 + 1e-9, 2) - ac.huber(2, 2)) < 1e-6           # pas de saut à |e| = δ


def test_log_loss_protected_at_the_bounds():
    assert math.isfinite(ac.log_loss([1, 0], [0.0, 1.0]))               # ln(0) évité par epsilon
    assert abs(ac.log_loss_one(1, 0.0) + math.log(ac.EPS)) < 1e-9
    assert abs(ac.log_loss([1, 0, 1, 0], [0.9, 0.2, 0.7, 0.8]) - 0.573654) < 1e-6
    with pytest.raises(ValueError):
        ac.log_loss_one(1, 1.2)


def test_exercises_derivatives_match_finite_differences():
    ex = ac.exercices()
    for v in ex["ex6_derivees_en_2"].values():
        assert abs(v["a_la_main"] - v["differences_finies"]) < 1e-4
    for row in ex["ex7_cout_modele"]:
        assert abs(row["J"] - row["J_factorise"]) < 1e-6 and abs(row["J_prime"] - row["J_prime_numerique"]) < 1e-4
