"""Étape 16, variante 2 : calibrateur appris sur des prédictions HORS ÉCHANTILLON couvrant tout le cycle 2010-2021.

La variante 1 (calibration.py) calibre sur 2020-2021, minimum solaire : le calibrateur apprend à baisser des
probabilités qui sont trop basses en 2022-2023. Ici :
  1. pour chaque année Y de 2010 à 2021, le candidat est appris sur les autres années (zone d'exclusion de H heures
     autour de Y, préparation refaite sur ces années seulement) et prédit l'année Y ;
  2. les calibrateurs (sigmoïde, isotone) sont appris sur ces 12 années de prédictions hors échantillon ;
  3. le candidat final est appris sur 2010-2021 (exactement `train_v1.split`), calibré, puis noté sur 2022-2023.
Le test 2024+ n'est jamais utilisé. V1 et V2-A passent ici par la logistique de scikit-learn, qui optimise le même
objectif (C = 1 / (L2 × n), mêmes poids : tests/test_tp4a_train_v1.py), la descente en Python pur étant trop lente
pour 13 apprentissages par horizon.

    python tp6/calibration_croisee.py
"""

import json
from datetime import UTC, datetime, timedelta

import calibration as c1
import numpy as np
from sklearn.linear_model import LogisticRegression

tv = c1.tv


def fit(name, part, h):
    if name not in ("V1", "V2-A"):
        features, prep, predict, _ = c1.fit_candidate(name, part, h)
        return features, prep, predict
    features = [f for f in tv.FEATURES if not (name == "V2-A" and f == "f107")]
    prep = tv.fit_preparation(part, features)
    X, y = c1.matrix(part, features, prep)
    m = LogisticRegression(C=1 / (tv.L2 * len(X)), max_iter=2000).fit(X, y)
    return features, prep, (lambda Z: m.predict_proba(Z)[:, 1])


def out_of_fold(name, train, h):
    gap = timedelta(hours=h)
    p_all, y_all = [], []
    for year in range(2010, 2022):
        start, end = datetime(year, 1, 1, tzinfo=UTC), datetime(year + 1, 1, 1, tzinfo=UTC)
        block = [d for d in train if start <= d[0] < end]
        rest = [d for d in train if d[0] < start - gap or d[0] >= end + gap]
        features, prep, predict = fit(name, rest, h)
        X, y = c1.matrix(block, features, prep)
        p_all.append(predict(X))
        y_all.append(y)
    return np.concatenate(p_all), np.concatenate(y_all)


def main():
    out = {"variante": "calibrateur appris sur les prédictions hors échantillon 2010-2021 (blocs annuels)",
           "csv_sha256": c1.hashlib.sha256(c1.CSV.read_bytes()).hexdigest(), "test_utilise": False, "horizons": {}}
    for h in tv.HORIZONS:
        data, _ = tv.load(c1.CSV, h)
        train, val, _ = tv.split(data, h)
        out["horizons"][str(h)] = {"n_hors_echantillon": len(train), "n_validation": len(val), "candidats": {}}
        for name in c1.CANDIDATES:
            p_oof, y_oof = out_of_fold(name, train, h)
            cals, platt = c1.calibrators(p_oof, y_oof)
            features, prep, predict = fit(name, train, h)
            Xv, yv = c1.matrix(val, features, prep)
            pv = predict(Xv)
            res = {"platt": platt, "hors_echantillon_brut": {k: round(v, 6) for k, v in c1.score(y_oof, p_oof).items()
                                                             if k != "fiabilite"}}
            for m in c1.METHODS:
                s = c1.score(yv, np.clip(cals[m](pv), 0, 1))
                res[m] = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in s.items()}
            out["horizons"][str(h)]["candidats"][name] = res
            print(f"  {h:>2} h  {name:<5}" + "".join(
                f"  {m}: LL {res[m]['log_loss']:.4f} Brier {res[m]['brier']:.4f} ECE {res[m]['ece']:.4f} "
                f"PR {res[m]['pr_auc']:.3f} p̄ {res[m]['p_moyenne']:.3f}" for m in c1.METHODS), flush=True)
    (c1.HERE / "resultats_calibration_croisee.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n",
                                                                encoding="utf-8")


if __name__ == "__main__":
    main()
