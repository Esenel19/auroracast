"""TP5A AuroraCast : fonctions de coût et dérivées, vérifiées en Python (sans bibliothèque).

1. Exercices communs de l'énoncé (MAE, MSE, RMSE, Huber, pentes, dérivées, gradient, L1 / L2,
   entropie croisée), chaque calcul « à la main » étant vérifié ici à 1e-6 près.
2. Application au modèle V1 d'AuroraCast (régression logistique, tp4a/train_v1.py) : on recalcule
   le coût RÉELLEMENT optimisé (entropie croisée + L2/2 × somme des w² hors constante) avec les poids
   enregistrés, on vérifie le gradient analytique par différences finies, et on regarde quelles
   tranches coûtent le plus cher (erreurs très confiantes).

Aucun nouveau modèle n'est entraîné : on relit model.json (étape 10, Cloud Shell).

    python3 tp5a/analyse_cout.py                       # tout, depuis la racine du dépôt
    python3 tp5a/analyse_cout.py --out tp5a/resultats.json
"""

import argparse
import json
import math
import sys
from pathlib import Path

EPS = 1e-15              # borne explicite des probabilités avant ln : ln(0) = -inf


# ------------------------------------------------------------------ métriques et pertes
def huber(e, delta):
    """Quadratique près de zéro (e²/2), linéaire au-delà de delta : δ(|e| - δ/2)."""
    a = abs(e)
    return e * e / 2 if a <= delta else delta * (a - delta / 2)


def metrics(y, p, delta=2.0):
    if len(y) != len(p) or not y:
        raise ValueError("Tailles incompatibles")
    if not all(math.isfinite(v) for v in list(y) + list(p)):
        raise ValueError("Valeur non finie")
    errors = [pred - real for real, pred in zip(y, p, strict=True)]
    n = len(errors)
    mse = sum(e * e for e in errors) / n
    return {
        "n": n,
        "erreurs": errors,
        "erreur_moyenne_signee": sum(errors) / n,
        "somme_abs": sum(abs(e) for e in errors),
        "somme_carres": sum(e * e for e in errors),
        "mae": sum(abs(e) for e in errors) / n,
        "mse": mse,
        "rmse": math.sqrt(mse),
        "demi_mse": mse / 2,
        "huber": sum(huber(e, delta) for e in errors) / n,
        "delta": delta,
    }


def sigmoid(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def log_loss_one(y, p, eps=EPS):
    if y not in (0, 1):
        raise ValueError("Classe attendue : 0 ou 1")
    if not math.isfinite(p) or not 0 <= p <= 1:
        raise ValueError("Probabilité hors de [0, 1]")
    q = min(max(p, eps), 1 - eps)               # jamais ln(0)
    return -(y * math.log(q) + (1 - y) * math.log(1 - q))


def log_loss(y, p, eps=EPS):
    if len(y) != len(p) or not y:
        raise ValueError("Tailles incompatibles")
    return sum(log_loss_one(t, q, eps) for t, q in zip(y, p, strict=True)) / len(y)


def _r(v, d=6):
    return round(v, d) if isinstance(v, float) else v


# ------------------------------------------------------------------ exercices communs
def exercices():
    out = {}
    y, p = [20, 25, 30, 15, 40], [18, 30, 27, 16, 28]
    base = metrics(y, p)
    extreme = metrics(y, [*p[:-1], 0])
    out["ex1_3"] = {
        "base": {k: _r(v) for k, v in base.items()},
        "prevision_extreme": {k: _r(v) for k, v in extreme.items()},
        "variation_absolue": {k: _r(extreme[k] - base[k]) for k in ("mae", "mse", "rmse")},
        "variation_relative_pct": {k: _r((extreme[k] - base[k]) / base[k] * 100, 3) for k in ("mae", "mse", "rmse")},
    }
    out["ex4_huber"] = {
        "lignes_delta_2": [{"erreur": e, "abs": abs(e), "branche": "quadratique" if abs(e) <= 2 else "linéaire",
                            "huber": huber(e, 2), "e2_sur_2": e * e / 2} for e in base["erreurs"]],
        **{f"delta_{d}": {"base": _r(metrics(y, p, d)["huber"]), "extreme": _r(metrics(y, [*p[:-1], 0], d)["huber"])}
           for d in (1, 2, 5)},
        "demi_mse": {"base": _r(base["demi_mse"]), "extreme": _r(extreme["demi_mse"])},
    }
    out["ex5_pentes"] = [{"x": x, "B": [x, _r(x * x)], "pente": _r((x * x - 4) / (x - 2))} for x in (3, 2.5, 2.1, 2.01)]

    def num_deriv(f, w, h=1e-6):
        return (f(w + h) - f(w - h)) / (2 * h)
    funcs = {"f(w) = 7": (lambda w: 7, lambda w: 0),
             "f(w) = 3w² + 4w + 2": (lambda w: 3 * w * w + 4 * w + 2, lambda w: 6 * w + 4),
             "f(w) = w³ − 2w² + 5": (lambda w: w ** 3 - 2 * w * w + 5, lambda w: 3 * w * w - 4 * w),
             "J(w) = (2w − 6)²": (lambda w: (2 * w - 6) ** 2, lambda w: 2 * (2 * w - 6) * 2)}
    out["ex6_derivees_en_2"] = {k: {"a_la_main": d(2), "differences_finies": _r(num_deriv(f, 2))}
                                for k, (f, d) in funcs.items()}

    xs, ys = [1, 2, 3], [3, 6, 9]

    def J(w):
        return sum((w * x - t) ** 2 for x, t in zip(xs, ys, strict=True)) / 3

    def dJ(w):
        return 28 / 3 * (w - 3)                      # J(w) = 14/3 (w - 3)², J'(w) = 28/3 (w - 3)
    out["ex7_cout_modele"] = [{"w": w, "J": _r(J(w)), "J_factorise": _r(14 / 3 * (w - 3) ** 2), "J_prime": _r(dJ(w)),
                               "J_prime_numerique": _r(num_deriv(J, w)),
                               "direction": "augmenter w" if dJ(w) < 0 else ("minimum" if dJ(w) == 0 else "diminuer w")}
                              for w in (1, 3, 5)]

    x, t, w, b = 2, 7, 1, 1
    e = w * x + b - t
    out["ex8_gradient_une_obs"] = {"p": w * x + b, "e": e, "J": e * e, "dJ_dw": 2 * e * x, "dJ_db": 2 * e}
    rows = [{"x": x, "y": t, "p": x + 1, "e": x + 1 - t, "e2": (x + 1 - t) ** 2, "e_x": (x + 1 - t) * x}
            for x, t in zip(xs, ys, strict=True)]
    out["ex8_gradient_trois_obs"] = {"tableau": rows,
                                     "dJ_dw": _r(2 / 3 * sum(r["e_x"] for r in rows)),
                                     "dJ_db": _r(2 / 3 * sum(r["e"] for r in rows)),
                                     "J": _r(sum(r["e2"] for r in rows) / 3)}
    wv, mse = [2, -3, 4], 5
    out["ex9_penalites"] = [{"lambda": lam, "L1": _r(lam * sum(abs(v) for v in wv)), "L2": _r(lam * sum(v * v for v in wv)),
                             "cout_L1": _r(mse + lam * sum(abs(v) for v in wv)), "cout_L2": _r(mse + lam * sum(v * v for v in wv)),
                             "gradient_L2_2lw": [_r(2 * lam * v) for v in wv],
                             "gradient_L1_l_signe": [_r(lam * (1 if v > 0 else -1)) for v in wv]}
                            for lam in (0, 0.2, 0.5)]
    pairs = [(1, 0.9), (0, 0.2), (1, 0.7), (0, 0.8)]
    out["ex10_sigmoide"] = {str(z): _r(sigmoid(z)) for z in (-2, 0, 2)}
    out["ex10_entropie"] = {
        "lignes": [{"y": t, "p": q, "expression": f"-ln({q})" if t else f"-ln(1 - {q})", "perte": _r(log_loss_one(t, q))}
                   for t, q in pairs],
        "moyenne": _r(log_loss(*zip(*pairs, strict=True))),
        "moyenne_derniere_a_0_99": _r(log_loss([1, 0, 1, 0], [0.9, 0.2, 0.7, 0.99])),
        "perte_derniere_0_8": _r(log_loss_one(0, 0.8)), "perte_derniere_0_99": _r(log_loss_one(0, 0.99)),
        "accuracy_seuil_0_5": 0.75,
    }
    out["multiclasse"] = {"probas": [0.1, 0.7, 0.2], "somme": _r(0.1 + 0.7 + 0.2),
                          "classe_3": _r(-math.log(0.2)), "classe_2": _r(-math.log(0.7))}
    return out


# ------------------------------------------------------------------ application au modèle V1
def application(csv_path, model_path):
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "tp4a"))
    import train_v1 as tv

    model = json.loads(Path(model_path).read_text(encoding="utf-8"))
    h, feats, prep = model["horizon_h"], model["variables"], model["preparation"]
    data, _ = tv.load(csv_path, h)
    train, valid, _ = tv.split(data, h)
    w = [model["constante_w0"], *[model["poids"][c] for c in feats]]
    l2 = 0.001

    def cost_and_grad(weights, part):
        X = [tv.vector(x, feats, prep) for _, x, _ in part]
        Y = [t for _, _, t in part]
        n = len(X)
        P = [tv.predict(weights, xi) for xi in X]
        ce = -sum(t * math.log(max(q, 1e-12)) + (1 - t) * math.log(max(1 - q, 1e-12)) for t, q in zip(Y, P)) / n
        cost = ce + l2 / 2 * sum(v * v for v in weights[1:])
        grad = [sum((q - t) * xi[j] for xi, t, q in zip(X, Y, P)) / n + (l2 * weights[j] if j else 0.0)
                for j in range(len(weights))]
        return ce, cost, grad, Y, P

    ce, cost, grad, _, _ = cost_and_grad(w, train)
    # vérification du gradient analytique par différences finies (3 coordonnées)
    check = {}
    hstep = 1e-5
    for j, name in [(0, "constante_w0"), (1, feats[0]), (feats.index("bz_mean_3h") + 1, "bz_mean_3h")]:
        wp, wm = list(w), list(w)
        wp[j] += hstep
        wm[j] -= hstep
        num = (cost_and_grad(wp, train)[1] - cost_and_grad(wm, train)[1]) / (2 * hstep)
        check[name] = {"analytique": _r(grad[j], 9), "differences_finies": _r(num, 9), "ecart": _r(abs(grad[j] - num), 12)}

    vce, _, _, Y, P = cost_and_grad(w, valid)
    losses = sorted(((log_loss_one(t, q, 1e-12), t, q, d) for (d, _, t), q in zip(valid, P)), reverse=True)
    threshold = model["seuil_alerte"]
    return {
        "modele": str(model_path), "cible": model["cible"], "horizon_h": h,
        "fonction_optimisee": "J(w) = -1/n Σ [y ln p + (1-y) ln(1-p)] + 0,001/2 × Σ_{j>=1} w_j²  (tp4a/train_v1.py, train_gd, lignes 174 à 196)",
        "gradient": "∂J/∂w_j = 1/n Σ (p_i - y_i) x_ij + 0,001 × w_j (j >= 1) ; ∂J/∂w0 = 1/n Σ (p_i - y_i)",
        "apprentissage": {"periode": [train[0][0].isoformat(), train[-1][0].isoformat()], "n": len(train),
                          "entropie_croisee": _r(ce), "penalite_L2": _r(cost - ce, 9), "cout_total": _r(cost),
                          "norme_gradient": _r(math.sqrt(sum(g * g for g in grad)), 8)},
        "verification_gradient": check,
        "validation": {"periode": [valid[0][0].isoformat(), valid[-1][0].isoformat()], "n": len(valid),
                       "taux_positifs": _r(sum(Y) / len(Y)), "log_loss": _r(vce),
                       "log_loss_reference_frequence": _r(log_loss(Y, [sum(t for _, _, t in train) / len(train)] * len(Y))),
                       "brier": _r(sum((q - t) ** 2 for t, q in zip(Y, P)) / len(Y)),
                       "accuracy_seuil_0_5": _r(sum((q >= 0.5) == t for t, q in zip(Y, P)) / len(Y)),
                       f"accuracy_seuil_{threshold}": _r(sum((q >= threshold) == t for t, q in zip(Y, P)) / len(Y))},
        "pertes_les_plus_fortes_validation": [
            {"time_utc": d.isoformat(), "y": t, "p": _r(q, 4), "perte": _r(loss, 3)} for loss, t, q, d in losses[:8]],
        "part_du_cout_des_1pct_pires": _r(sum(x[0] for x in losses[:len(losses) // 100]) / sum(x[0] for x in losses), 4),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--csv", default="tp4a/data/auroracast_kp.csv")
    ap.add_argument("--model", default="tp4a/preuves/cloudshell/model.json")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    result = {"exercices": exercices(), "application_v1": application(args.csv, args.model)}
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
