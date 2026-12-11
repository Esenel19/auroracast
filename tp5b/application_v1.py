"""TP5B § 08, étape 9 : relier la descente de gradient au modèle V1 d'AuroraCast.

V1 (tp4a/train_v1.py) programme DÉJÀ sa descente de gradient : on réutilise ses essais au lieu
d'en créer de nouveaux.
  1. Première itération de V1 expliquée et recalculée (w = 0, taux 0,5, apprentissage 2010-2021).
  2. Courbes de convergence des essais de taux de l'étape 11 (0,05 / 0,5 / 5), relues dans
     l'archive téléchargée de Cloud Shell, sans ré-entraînement.

    python3 tp5b/application_v1.py           # depuis la racine du dépôt
"""

import csv
import io
import json
import math
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tp4a"))
import train_v1 as tv  # V1, jamais modifié

ARCHIVE = ROOT / "tp4a" / "preuves" / "experiences" / "experiences.tar.gz"
RUNS = {"0.05": "experiences/A_taux_0.05/metrics.json", "0.5": "experiences/reference/metrics.json",
        "5": "experiences/A_taux_5/metrics.json"}


def first_iteration(csv_path=ROOT / "tp4a" / "data" / "auroracast_kp.csv", lr=tv.LEARNING_RATE, l2=tv.L2):
    data, _ = tv.load(csv_path, tv.HORIZON)
    train, _, _ = tv.split(data, tv.HORIZON)
    prep = tv.fit_preparation(train, tv.FEATURES)
    X = [tv.vector(x, tv.FEATURES, prep) for _, x, _ in train]
    Y = [t for _, _, t in train]
    n, k = len(X), len(X[0])
    w = [0.0] * k                                                    # 1. initialisation
    p = [tv.predict(w, xi) for xi in X]                              # 2. prédiction : sigmoïde(0) = 0,5
    cost0 = tv.log_loss(Y, p)                                        # 3. coût = ln 2
    grad = [sum((pi - yi) * xi[j] for xi, yi, pi in zip(X, Y, p)) / n for j in range(k)]   # 4. gradient
    w1 = [wj - lr * gj for wj, gj in zip(w, grad)]                   # 5. mise à jour (L2 × 0 = 0 ici)
    p1 = [tv.predict(w1, xi) for xi in X]                            # 6. on recalcule le coût
    cost1 = tv.log_loss(Y, p1) + l2 / 2 * sum(v * v for v in w1[1:])
    names = ["constante_w0", *tv.FEATURES]
    return {
        "n_apprentissage": n, "taux_positifs": sum(Y) / n, "taux": lr,
        "cout_initial": cost0, "ln2": math.log(2),
        "gradient_initial": dict(zip(names, grad)),
        "gradient_constante_egal_0_5_moins_taux_positifs": 0.5 - sum(Y) / n,
        "w_apres_1_iteration": dict(zip(names, w1)),
        "cout_apres_1_iteration": cost1,
        "norme_gradient_initiale": math.sqrt(sum(g * g for g in grad)),
    }


def convergence_curves():
    out = {}
    with tarfile.open(ARCHIVE) as tar:
        for lr, member in RUNS.items():
            m = json.load(io.TextIOWrapper(tar.extractfile(member), encoding="utf-8"))
            out[lr] = {"historique": m["convergence"]["historique"], "arret": m["convergence"]["arret"],
                       "pr_auc_validation": m["modele"]["validation"]["pr_auc"]}
    return out


def main():
    res = {"premiere_iteration_v1": first_iteration(), "courbes_etape_11": convergence_curves()}
    with (HERE / "v1_convergence.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["taux", "iteration", "cout", "norme_gradient"])
        for lr, c in res["courbes_etape_11"].items():
            w.writerows([lr, h["iteration"], h["cout"], h["norme_gradient"]] for h in c["historique"])
    (HERE / "resultats_application_v1.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n",
                                                        encoding="utf-8")
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
