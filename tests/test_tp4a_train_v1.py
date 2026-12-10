"""train_v1.py (TP4A, étape 9) : Python seul, mais mêmes résultats que scikit-learn ;
chaque règle de qualité refuse la donnée sans rien écrire ; zone d'exclusion respectée."""

import csv
import importlib.util
import json
import math
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("train_v1", ROOT / "tp4a" / "train_v1.py")
tv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tv)

HEADER = ["time_utc", "issued_at", *tv.FEATURES, "aurora_kp4_6h", "aurora_kp4_24h", "aurora_kp4_48h"]


def _write(path, start="2021-06-01", days=400, seed=0):
    rng = random.Random(seed)
    t = datetime.fromisoformat(start).replace(tzinfo=UTC)
    rows = []
    for _ in range(days * 8):
        kp = rng.uniform(0, 7)
        bz = rng.gauss(0, 4)
        x = [kp, kp, min(9, kp + 1), rng.uniform(0, 6), bz, bz - 2, abs(bz) + 4, 400 + 50 * kp,
             rng.uniform(1, 10), rng.uniform(70, 200), 0.5, 0.5]
        z = -5 + 1.2 * kp - 0.3 * bz + rng.gauss(0, 1)
        rows.append([t.strftime("%Y-%m-%dT%H:%M:%SZ"), (t + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     *[round(v, 4) for v in x], int(z > 0), int(z > -1), int(z > -2)])
        t += timedelta(hours=3)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)
    return rows


@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    path = tmp_path_factory.mktemp("tp4a") / "jeu.csv"
    _write(path)
    return path


def test_descente_de_gradient_egale_scikit_learn():
    rng = np.random.default_rng(1)
    X = rng.normal(size=(600, 3))
    y = (X @ [1.5, -1.0, 0.5] + rng.normal(size=600) > 0).astype(int)
    rows = [[1.0, *map(float, r)] for r in X]
    l2 = 0.01
    w, history, stop, _ = tv.train_gd(rows, list(y), learning_rate=1.0, epochs=5000, l2=l2)
    ref = LogisticRegression(C=1 / (l2 * len(y)), tol=1e-10, max_iter=10000).fit(X, y)
    assert stop.startswith("norme du gradient")
    assert w[0] == pytest.approx(ref.intercept_[0], abs=1e-3)
    assert w[1:] == pytest.approx(list(ref.coef_[0]), abs=1e-3)
    costs = [h["cout"] for h in history]
    assert costs == sorted(costs, reverse=True)                    # le coût ne remonte jamais


def test_metriques_egales_scikit_learn():
    rng = np.random.default_rng(2)
    y = list((rng.random(500) < 0.2).astype(int))
    p = list(np.clip(np.round(rng.random(500), 2), 0.01, 0.99))   # ex aequo ; ni 0 ni 1 (log)
    m = tv.metrics(y, p, 0.5)
    assert m["roc_auc"] == pytest.approx(roc_auc_score(y, p), abs=1e-6)
    assert m["pr_auc"] == pytest.approx(average_precision_score(y, p), abs=1e-6)
    assert m["brier"] == pytest.approx(brier_score_loss(y, p), abs=1e-6)
    assert m["log_loss"] == pytest.approx(log_loss(y, p), abs=1e-5)


def test_execution_complete(dataset, tmp_path):
    out = tmp_path / "outputs"
    assert tv.main([str(dataset), "--out", str(out), "--iterations", "200"]) == 0
    model = json.loads((out / "model.json").read_text(encoding="utf-8"))
    res = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    assert res["sha256_input"] == tv.sha256(dataset) and res["test_evalue"] is False
    assert "test" not in res["modele"]                            # test final non regardé par défaut
    assert model["poids"]["kp"] > 0 and model["poids"]["bz_mean_3h"] < 0
    v = res["modele"]["validation"]
    assert v["pr_auc"] > res["references"]["validation"]["frequence_historique"]["pr_auc"]
    assert v["brier"] < res["references"]["validation"]["frequence_historique"]["brier"]


def test_zone_exclusion(dataset):
    data, _ = tv.load(dataset, 24)
    train, valid, _ = tv.split(data, 24)
    assert train[-1][0] + timedelta(hours=24) < tv.VALIDATION_START
    assert valid[0][0] == tv.VALIDATION_START


def test_variable_retiree(dataset, tmp_path):
    assert tv.main([str(dataset), "--out", str(tmp_path), "--iterations", "20", "--sans", "kp_max_24h_27d"]) == 0
    model = json.loads((tmp_path / "model.json").read_text(encoding="utf-8"))
    assert "kp_max_24h_27d" not in model["poids"] and len(model["poids"]) == 11


@pytest.mark.parametrize(("colonne", "valeur", "message"), [
    ("kp", "-3", "hors des bornes"),
    ("speed_mean_6h", "inf", "hors des bornes"),
    ("bz_mean_3h", "abc", "n'est pas un nombre"),
    ("aurora_kp4_24h", "2", "cible"),
    ("time_utc", "pas-une-date", "date invalide"),
    ("issued_at", "2021-06-01T00:00:00Z", "issued_at"),
])
def test_donnee_invalide_refusee_sans_rien_ecrire(dataset, tmp_path, colonne, valeur, message, capsys):
    rows = list(csv.reader(dataset.open(encoding="utf-8")))
    rows[5][HEADER.index(colonne)] = valeur
    bad = tmp_path / "invalide.csv"
    with bad.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    out = tmp_path / "outputs"
    assert tv.main([str(bad), "--out", str(out)]) == 1
    err = capsys.readouterr().err
    assert "Ligne 6" in err and message in err
    assert not out.exists()


def test_doublon_refuse(dataset, tmp_path, capsys):
    rows = list(csv.reader(dataset.open(encoding="utf-8")))
    rows.insert(4, rows[3])
    bad = tmp_path / "doublon.csv"
    with bad.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    assert tv.main([str(bad), "--out", str(tmp_path / "o")]) == 1
    assert "doublon" in capsys.readouterr().err


def test_taux_trop_grand_signale(dataset, tmp_path, capsys):
    code = tv.main([str(dataset), "--out", str(tmp_path / "o"), "--taux", "1e6", "--iterations", "50"])
    if code == 1:
        assert "Divergence" in capsys.readouterr().err
    else:                                                          # pas de NaN : le coût, lui, explose
        res = json.loads((tmp_path / "o" / "metrics.json").read_text(encoding="utf-8"))
        assert res["convergence"]["historique"][-1]["cout"] > res["convergence"]["historique"][0]["cout"]


def test_sigmoid_stable():
    assert tv.sigmoid(1000) == 1.0 and tv.sigmoid(-1000) == 0.0 and math.isclose(tv.sigmoid(0), 0.5)


def test_experience_d_reference_kp(dataset, tmp_path):
    spec_d = importlib.util.spec_from_file_location("baseline_kp", ROOT / "tp4a" / "experiences" / "baseline_kp.py")
    bk = importlib.util.module_from_spec(spec_d)
    spec_d.loader.exec_module(bk)
    out = tmp_path / "d.json"
    assert bk.main([str(dataset), "--out", str(out)]) == 0
    res = json.loads(out.read_text(encoding="utf-8"))
    freqs = [v["frequence"] for v in res["table_frequence_par_kp"].values()]
    assert freqs == sorted(freqs)                           # plus le Kp actuel est haut, plus l'événement est fréquent
    assert res["validation_rows"] > 0 and 0 <= res["validation"]["brier"] <= 1
