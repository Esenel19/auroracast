"""TP5B § 06 à 08 : droite p = w x + b apprise par descente de gradient (MSE), en Python standard,
puis une mise à jour de classification binaire et les approfondissements L2 et Huber.

    python3 tp5b/regression.py            # depuis la racine du dépôt ; écrit dans tp5b/
"""

import csv
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
X = [1, 2, 3, 4]
Y = [3, 5, 7, 9]


def _check(x, y):
    if len(x) != len(y) or not y:
        raise ValueError("Listes vides ou de tailles différentes")
    if not all(math.isfinite(v) for v in list(x) + list(y)):
        raise ValueError("Valeur NaN ou infinie")


def evaluate(x, y, w, b, l2=0.0, huber_delta=None):
    """Coût et gradient (∂J/∂w, ∂J/∂b). MSE par défaut ; + l2 × w² (b non pénalisé) ;
    avec huber_delta, le gradient de la perte devient e si |e| <= δ, sinon δ × signe(e)."""
    _check(x, y)
    if not (math.isfinite(w) and math.isfinite(b)):
        raise ValueError("Coefficient non fini")
    p = [w * v + b for v in x]
    e = [a - t for a, t in zip(p, y, strict=True)]
    n = len(y)
    if huber_delta is None:
        cost = sum(r * r for r in e) / n
        g = [2 * r for r in e]                                    # dérivée de e² par rapport à e
    else:
        d = huber_delta
        cost = sum(r * r / 2 if abs(r) <= d else d * (abs(r) - d / 2) for r in e) / n
        g = [r if abs(r) <= d else d * math.copysign(1, r) for r in e]
    dw = sum(gi * v for gi, v in zip(g, x, strict=True)) / n
    db = sum(g) / n
    return cost + l2 * w * w, dw + 2 * l2 * w, db


def train(x, y, alpha=0.05, steps=1000, l2=0.0, huber_delta=None):
    if not (isinstance(alpha, (int, float)) and math.isfinite(alpha) and alpha > 0):
        raise ValueError("Taux d'apprentissage : nombre fini strictement positif attendu")
    w, b, history = 0.0, 0.0, []
    for i in range(steps):
        cost, dw, db = evaluate(x, y, w, b, l2, huber_delta)      # coût DES coefficients enregistrés
        history.append([i, w, b, cost, dw, db])
        w, b = w - alpha * dw, b - alpha * db                     # mise à jour SIMULTANÉE
        if not (math.isfinite(w) and math.isfinite(b)):
            raise FloatingPointError(f"Coefficients non finis après la mise à jour {i + 1}")
    final_cost = evaluate(x, y, w, b, l2, huber_delta)[0]         # coût APRÈS la dernière mise à jour
    return w, b, final_cost, history


def finite_difference_check(x, y, w=1.0, b=0.5, h=1e-5):
    _, dw, db = evaluate(x, y, w, b)
    num_dw = (evaluate(x, y, w + h, b)[0] - evaluate(x, y, w - h, b)[0]) / (2 * h)
    num_db = (evaluate(x, y, w, b + h)[0] - evaluate(x, y, w, b - h)[0]) / (2 * h)
    return {"dw": dw, "num_dw": num_dw, "ecart_dw": abs(dw - num_dw),
            "db": db, "num_db": num_db, "ecart_db": abs(db - num_db)}


def sigmoid(z):
    return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))


def logistic_step(x=2.0, y=1, w=0.0, b=0.0, alpha=0.1):
    def loss(w_, b_):
        p_ = sigmoid(w_ * x + b_)
        return -(y * math.log(p_) + (1 - y) * math.log(1 - p_))
    z = w * x + b
    p = sigmoid(z)
    dw, db = (p - y) * x, p - y
    w2, b2 = w - alpha * dw, b - alpha * db
    return {"z": z, "p": p, "dw": dw, "db": db, "w_apres": w2, "b_apres": b2,
            "z_apres": w2 * x + b2, "p_apres": sigmoid(w2 * x + b2),
            "log_loss_avant": loss(w, b), "log_loss_apres": loss(w2, b2)}


def main():
    first = [[v, t, 0.0, -t, t * t, -t * v] for v, t in zip(X, Y, strict=True)]
    c0, dw0, db0 = evaluate(X, Y, 0.0, 0.0)
    w1, b1 = -0.05 * dw0, -0.05 * db0
    c1 = evaluate(X, Y, w1, b1)[0]
    w, b, final_cost, history = train(X, Y)
    with (HERE / "regression_historique.csv").open("w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f, lineterminator="\n")
        wr.writerow(["iteration", "w", "b", "mse", "dw", "db"])
        wr.writerows(history)

    y_extreme = [*Y[:-1], 40]                                     # copie avec une cible extrême
    deep = {
        "L2_lambda_0": dict(zip(("w", "b", "cout"), train(X, Y, l2=0.0)[:3], strict=True)),
        "L2_lambda_0_1": dict(zip(("w", "b", "cout"), train(X, Y, l2=0.1)[:3], strict=True)),
        "cible_extreme_y4_40": {
            "MSE": dict(zip(("w", "b", "cout"), train(X, y_extreme)[:3], strict=True)),
            "Huber_delta_1": dict(zip(("w", "b", "cout"), train(X, y_extreme, alpha=0.1, steps=5000, huber_delta=1.0)[:3], strict=True)),
        },
    }
    result = {
        "premiere_mise_a_jour": {"tableau_x_y_p_e_e2_ex": first, "mse": c0, "dw": dw0, "db": db0,
                                 "w1": w1, "b1": b1, "mse_apres": c1},
        "apres_1000_mises_a_jour": {"w": w, "b": b, "mse_finale_recalculee": final_cost,
                                    "prediction_x_5": w * 5 + b, "derniere_mse_enregistree": history[-1][3]},
        "differences_finies_w1_b0_5": finite_difference_check(X, Y),
        "classification_x2_y1": logistic_step(),
        "approfondissements": deep,
    }
    (HERE / "resultats_regression.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                                    encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(w, b, w * 5 + b)


if __name__ == "__main__":
    main()
