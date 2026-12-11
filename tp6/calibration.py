"""Étape 16 (TP6) : candidats V1, V2-A à V2-D et calibration sur une période distincte (problème D).

Périodes (zone d'exclusion de H heures avant chaque coupure, comme `train_v1.split`) :
    ajustement   2010 → 2019        apprentissage des modèles ET de la préparation (médiane, moyenne, écart type)
    calibration  2020 → 2021        apprentissage des calibrateurs seulement (sigmoïde, isotone)
    validation   2022 → 2023        notation de tout ce qui précède
    test         2024 → …           JAMAIS chargé ici (problème B : réservé au verdict final)

Candidats (mêmes 12 variables, sauf V2-A) :
    V1    régression logistique par descente de gradient, `tp4a/train_v1.py` (importé, jamais modifié)
    V2-A  V1 sans f107 (étape 11 : perte < 0,001)
    V2-B  logistique scikit-learn pondérée (class_weight="balanced") : favorise le rappel, décale les probabilités
    V2-C  forêt aléatoire, réglages de production (config.json)
    V2-D  gradient boosting d'arbres (HistGradientBoosting) : descente de gradient dans l'espace des fonctions

    python tp6/calibration.py            # depuis la racine du dépôt (scikit-learn 1.9.1, comme la production)
"""

import hashlib
import json
import math
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tp4a"))
import train_v1 as tv

CSV = ROOT / "tp4a" / "data" / "auroracast_kp.csv"
CAL_START = datetime(2020, 1, 1, tzinfo=UTC)
SEED = 42
BINS = 10
EPS = 1e-15
PROD = json.loads((ROOT / "src" / "auroracast" / "model" / "config.json").read_text(encoding="utf-8"))["horizons"]
CANDIDATES = ("V1", "V2-A", "V2-B", "V2-C", "V2-D")
METHODS = ("brute", "sigmoide", "isotone")


def periods(data, h):
    gap = timedelta(hours=h)
    fit = [d for d in data if d[0] < CAL_START - gap]
    cal = [d for d in data if CAL_START <= d[0] < tv.VALIDATION_START - gap]
    val = [d for d in data if tv.VALIDATION_START <= d[0] < tv.TEST_START - gap]
    if any(d[0] >= tv.TEST_START for d in fit + cal + val):
        raise AssertionError("Une tranche du test est entrée dans les périodes de travail")
    return fit, cal, val


def matrix(part, features, prep):
    X = np.array([tv.vector(x, features, prep)[1:] for _, x, _ in part])
    return X, np.array([y for _, _, y in part])


def fit_candidate(name, fit, h):
    features = [f for f in tv.FEATURES if not (name == "V2-A" and f == "f107")]
    prep = tv.fit_preparation(fit, features)
    X, y = matrix(fit, features, prep)
    if name in ("V1", "V2-A"):
        w, _, stop, epochs = tv.train_gd(np.c_[np.ones(len(X)), X].tolist(), y.tolist())
        info = {"iterations": epochs, "arret": stop}
        return features, prep, (lambda Z: np.array([tv.predict(w, [1.0, *z]) for z in Z.tolist()])), info
    if name == "V2-B":
        m = LogisticRegression(C=1 / (tv.L2 * len(X)), class_weight="balanced", max_iter=1000).fit(X, y)
    elif name == "V2-C":
        c = PROD["48" if h == 48 else "24"]
        m = RandomForestClassifier(n_estimators=c["n_estimators"], max_samples=c["max_samples"],
                                   min_samples_leaf=c["min_samples_leaf"], max_features=c["max_features"],
                                   random_state=SEED, n_jobs=-1).fit(X, y)
    else:
        m = HistGradientBoostingClassifier(learning_rate=0.05, max_iter=300, max_leaf_nodes=15,
                                           min_samples_leaf=100, l2_regularization=1.0, early_stopping=False,
                                           random_state=SEED).fit(X, y)
    return features, prep, (lambda Z: m.predict_proba(Z)[:, 1]), {"modele": type(m).__name__}


def logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def calibrators(p_cal, y_cal):
    """Appris sur la période de calibration SEULEMENT. Sigmoïde = Platt (logistique sur logit(p)), sans pénalité."""
    platt = LogisticRegression(C=1e6, max_iter=1000).fit(logit(p_cal).reshape(-1, 1), y_cal)
    iso = IsotonicRegression(y_min=0, y_max=1, out_of_bounds="clip").fit(p_cal, y_cal)
    return {"brute": lambda p: p,
            "sigmoide": lambda p: platt.predict_proba(logit(p).reshape(-1, 1))[:, 1],
            "isotone": lambda p: iso.predict(p)}, {"a": float(platt.coef_[0, 0]), "b": float(platt.intercept_[0])}


def reliability(y, p):
    """10 classes de largeur 0,1 : probabilité moyenne annoncée contre fréquence observée."""
    idx = np.minimum((p * BINS).astype(int), BINS - 1)
    rows, ece = [], 0.0
    for k in range(BINS):
        s = idx == k
        if s.any():
            gap = abs(p[s].mean() - y[s].mean())
            ece += s.sum() / len(y) * gap
            rows.append({"classe": f"[{k / BINS:.1f} ; {(k + 1) / BINS:.1f}[", "n": int(s.sum()),
                         "p_moyenne": round(float(p[s].mean()), 4), "frequence_observee": round(float(y[s].mean()), 4)})
    return rows, ece


def score(y, p):
    pc = np.clip(p, EPS, 1 - EPS)
    rows, ece = reliability(y, p)
    yl, pl = y.tolist(), p.tolist()
    return {"log_loss": float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc))),
            "brier": float(np.mean((p - y) ** 2)), "ece": ece, "pr_auc": tv.pr_auc(yl, pl), "roc_auc": tv.roc_auc(yl, pl),
            "p_moyenne": float(p.mean()), "taux_positifs": float(y.mean()), "fiabilite": rows}


def run_horizon(data, h):
    fit, cal, val = periods(data, h)
    out = {"periodes": {n: {"n": len(p), "debut": p[0][0].isoformat(), "fin": p[-1][0].isoformat(),
                            "taux_positifs": round(sum(d[2] for d in p) / len(p), 4)}
                        for n, p in (("ajustement", fit), ("calibration", cal), ("validation", val))},
           "candidats": {}}
    for name in CANDIDATES:
        features, prep, predict, info = fit_candidate(name, fit, h)
        Xc, yc = matrix(cal, features, prep)
        Xv, yv = matrix(val, features, prep)
        pc, pv = predict(Xc), predict(Xv)
        cals, platt = calibrators(pc, yc)
        res = {"info": info, "platt": platt, "calibration_brute": {k: round(v, 6) for k, v in score(yc, pc).items()
                                                                     if k != "fiabilite"}}
        for m in METHODS:
            s = score(yv, np.clip(cals[m](pv), 0, 1))
            res[m] = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in s.items()}
        out["candidats"][name] = res
        print(f"  {h:>2} h  {name:<5}" + "".join(
            f"  {m}: LL {res[m]['log_loss']:.4f} Brier {res[m]['brier']:.4f} ECE {res[m]['ece']:.4f} PR {res[m]['pr_auc']:.3f}"
            for m in METHODS), flush=True)
    return out


def main():
    digest = hashlib.sha256(CSV.read_bytes()).hexdigest()
    result = {"execute_le": datetime.now(UTC).isoformat(timespec="seconds"), "csv_sha256": digest,
              "seed": SEED, "classes_fiabilite": BINS, "test_utilise": False, "horizons": {}}
    for h in tv.HORIZONS:
        data, _ = tv.load(CSV, h)
        result["horizons"][str(h)] = run_horizon(data, h)
    (HERE / "resultats_calibration.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n",
                                                     encoding="utf-8")
    if not math.isfinite(sum(c["brute"]["log_loss"] for r in result["horizons"].values()
                             for c in r["candidats"].values())):
        raise SystemExit("Log-loss non finie")


if __name__ == "__main__":
    main()
