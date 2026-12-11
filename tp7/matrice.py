"""Étape 17 (TP7), partie 1 : matrice horizons × modèles sur la VALIDATION GLISSANTE, puis décision figée.

Le test 2024+ n'est PAS lu ici (problème B) : les données sont coupées à 2024 - H avant tout calcul.

Validation glissante, fenêtre croissante : pour chaque année Y de 2018 à 2023, chaque modèle est appris sur
tout ce qui précède Y (zone d'exclusion de H heures), préparation comprise, puis prédit l'année Y. Six années
couvrent le minimum (2018-2020) et la montée (2021-2023) du cycle solaire. La dernière année s'arrête à
2024 - H : sa cible ne déborde pas sur le test.

Règle de décision, écrite AVANT de voir les résultats :
  1. éligibles : V1, V2-A, V2-C, V2-D (V2-B écarté à l'étape 16 : probabilités volontairement décalées) ;
  2. critère : PR AUC moyenne des 6 années (chaque année compte autant) ;
  3. à moins de 0,005 du meilleur, on prend le plus petit Brier (toutes années réunies), puis le plus simple
     (V1 < V2-A < V2-D < V2-C, du moins au plus complexe) ;
  4. seuil d'alerte : celui qui maximise le F1 sur les prédictions des 6 années réunies du modèle retenu.

    python tp7/matrice.py           # écrit matrice.json, decision.json (à committer AVANT tp7/test_final.py)
"""

import hashlib
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tp6"))
import calibration as c1
import calibration_croisee as cc

tv = c1.tv
YEARS = tuple(range(2018, 2024))
ELIGIBLE = ("V1", "V2-A", "V2-D", "V2-C")           # ordre = du plus simple au plus complexe
MODELS = ("V1", "V2-A", "V2-B", "V2-C", "V2-D")
REFERENCES = ("frequence_historique", "frequence_sachant_kp")
TIE = 0.005


def working_data(data, h):
    """Tout ce qui précède le test, moins la zone d'exclusion : le test n'entre dans aucun calcul."""
    return [d for d in data if d[0] < tv.TEST_START - timedelta(hours=h)]


def folds(data, h):
    gap = timedelta(hours=h)
    for year in YEARS:
        start, end = datetime(year, 1, 1, tzinfo=UTC), datetime(year + 1, 1, 1, tzinfo=UTC)
        yield year, [d for d in data if d[0] < start - gap], [d for d in data if start <= d[0] < end]


def kp_class(x):
    return int(x["kp"]) if x["kp"] is not None else -1


def reference(name, train):
    rate = sum(d[2] for d in train) / len(train)
    if name == "frequence_historique":
        return lambda part: np.full(len(part), rate)
    counts = {}
    for _, x, y in train:
        n, k = counts.get(kp_class(x), (0, 0))
        counts[kp_class(x)] = (n + 1, k + y)
    table = {c: k / n for c, (n, k) in counts.items()}
    return lambda part: np.array([table.get(kp_class(x), rate) for _, x, _ in part])


def predict_fold(name, train, val, h):
    if name in REFERENCES:
        return reference(name, train)(val)
    features, prep, predict = cc.fit(name, train, h)
    return predict(c1.matrix(val, features, prep)[0])


def threshold_scan(y, p):
    best = max((tv.at_threshold(y.tolist(), p.tolist(), t) for t in [round(0.05 + 0.01 * i, 2) for i in range(91)]),
               key=lambda r: r["f1"])
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in best.items()}


def decide(rows):
    best = max(rows[m]["pr_auc_moyenne"] for m in ELIGIBLE)
    close = [m for m in ELIGIBLE if rows[m]["pr_auc_moyenne"] >= best - TIE]
    return min(close, key=lambda m: (round(rows[m]["reunies"]["brier"], 4), ELIGIBLE.index(m))), close


def run_horizon(data, h):
    data = working_data(data, h)
    pooled = {m: ([], []) for m in MODELS + REFERENCES}
    per_year = {m: {} for m in MODELS + REFERENCES}
    for year, train, val in folds(data, h):
        y = np.array([d[2] for d in val])
        for m in MODELS + REFERENCES:
            p = np.clip(predict_fold(m, train, val, h), 0, 1)
            s = c1.score(y, p)
            per_year[m][year] = {"n": len(val), "taux_positifs": round(float(y.mean()), 4),
                                 **{k: round(s[k], 4) for k in ("pr_auc", "brier", "log_loss", "ece", "p_moyenne")}}
            pooled[m][0].append(y)
            pooled[m][1].append(p)
        print(f"  {h:>2} h  {year} : " + "  ".join(f"{m} {per_year[m][year]['pr_auc']:.3f}" for m in MODELS + REFERENCES),
              flush=True)
    rows = {}
    for m in MODELS + REFERENCES:
        y, p = np.concatenate(pooled[m][0]), np.concatenate(pooled[m][1])
        s = c1.score(y, p)
        rows[m] = {"pr_auc_moyenne": round(float(np.mean([v["pr_auc"] for v in per_year[m].values()])), 4),
                   "pr_auc_ecart_type": round(float(np.std([v["pr_auc"] for v in per_year[m].values()])), 4),
                   "annees_gagnees": 0,
                   "reunies": {k: round(s[k], 4) for k in ("pr_auc", "brier", "log_loss", "ece", "roc_auc")},
                   "seuil_f1_reunies": threshold_scan(y, p), "par_annee": per_year[m]}
    for year in YEARS:
        rows[max(ELIGIBLE, key=lambda m: per_year[m][year]["pr_auc"])]["annees_gagnees"] += 1
    choice, close = decide(rows)
    by_year = {year: tv.best_threshold(pooled[choice][0][i].tolist(), pooled[choice][1][i].tolist())
               for i, year in enumerate(YEARS)}
    return rows, {"modele": choice, "ex_aequo_a_0_005": close, "seuil": rows[choice]["seuil_f1_reunies"]["seuil"],
                  "seuil_f1_reunies": rows[choice]["seuil_f1_reunies"], "seuil_par_annee": by_year,
                  "features": [f for f in tv.FEATURES if not (choice == "V2-A" and f == "f107")]}


def main():
    csv_sha = hashlib.sha256(c1.CSV.read_bytes()).hexdigest()
    matrix, decision = {}, {}
    for h in tv.HORIZONS:
        data, _ = tv.load(c1.CSV, h)
        matrix[str(h)], decision[str(h)] = run_horizon(data, h)
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    (HERE / "matrice.json").write_text(json.dumps({"execute_le": stamp, "csv_sha256": csv_sha, "annees": YEARS,
                                                   "horizons": matrix}, indent=1, ensure_ascii=False) + "\n",
                                       encoding="utf-8")
    (HERE / "decision.json").write_text(json.dumps({
        "decide_le": stamp, "csv_sha256": csv_sha, "regle": __doc__.split("Règle de décision")[1].split("    python")[0].strip(),
        "matrice_sha256": hashlib.sha256((HERE / "matrice.json").read_bytes()).hexdigest(),
        "test_lu_pour_decider": False, "horizons": decision}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for h, d in decision.items():
        print(f"DÉCISION {h:>2} h : {d['modele']} (ex aequo {d['ex_aequo_a_0_005']}), seuil {d['seuil']}")


if __name__ == "__main__":
    main()
