"""TP5B § 03 à 05 : descente de gradient sur J(w) = (w − 3)², en Python standard.

1. Premiers essais (squelette de l'énoncé) : 30 mises à jour depuis w = 0, pour 5 taux,
   un CSV par taux dans essais/ (31 lignes de données + en-tête).
2. Essais avec critère d'arrêt (étape 4) : |gradient| < 1e-6, limite de 1 000 mises à jour,
   statut CONVERGE, LIMITE ou NON_FINI (OverflowError interceptée), dans essais_arret/.

    python3 tp5b/gradient_descent.py            # depuis la racine du dépôt ; écrit dans tp5b/
"""

import csv
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALPHAS = [0.01, 0.1, 0.5, 0.9, 1.1]
TOL = 1e-6


def J(w):
    return (w - 3) ** 2


def dJ(w):
    return 2 * (w - 3)


def run(alpha, steps=30, w0=0.0):
    """Squelette de l'énoncé : l'état AVANT chaque mise à jour est enregistré."""
    w = w0
    history = []
    for i in range(steps + 1):
        cost = J(w)
        gradient = dJ(w)
        if not math.isfinite(cost):
            raise ValueError("Cout non fini")
        history.append([i, w, cost, gradient])
        if i < steps:
            w = w - alpha * gradient
    return history


def run_with_stop(alpha, max_steps=1000, tol=TOL, w0=0.0):
    """Étape 4 : arrêt sur |gradient| < tol, limite d'itérations, valeurs non finies détectées.
    Renvoie (statut, historique, message). Une valeur non finie n'est JAMAIS remplacée par 0."""
    if not (isinstance(alpha, (int, float)) and math.isfinite(alpha) and alpha > 0):
        raise ValueError("Taux d'apprentissage : nombre fini strictement positif attendu")
    w, history = w0, []
    for i in range(max_steps + 1):
        try:
            cost, gradient = J(w), dJ(w)
        except OverflowError:
            return "NON_FINI", history, f"arrêt numérique à l'itération {i} : dépassement en calculant (w − 3)², w = {w:.3e}"
        if not (math.isfinite(cost) and math.isfinite(gradient)):
            return "NON_FINI", history, f"coût ou gradient non fini à l'itération {i}"
        history.append([i, w, cost, gradient])
        if abs(gradient) < tol:
            return "CONVERGE", history, f"|gradient| < {tol} à l'itération {i}"
        if i == max_steps:
            break
        new_w = w - alpha * gradient
        if not math.isfinite(new_w):
            return "NON_FINI", history, f"coefficient non fini après la mise à jour {i + 1}"
        w = new_w
    return "LIMITE", history, f"{max_steps} mises à jour sans |gradient| < {tol} (ce n'est pas forcément une divergence)"


def behaviour(alpha):
    f = 1 - 2 * alpha                     # l'écart au minimum est multiplié par f à chaque pas
    if abs(f) >= 1:
        return "diverge" if abs(f) > 1 else "oscille sans converger"
    if f == 0:
        return "converge en une mise à jour"
    return "converge en oscillant" if f < 0 else "converge sans oscillation"


def _write(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["iteration", "w", "cost", "gradient"])
        w.writerows(rows)


def main():
    first, stop = HERE / "essais", HERE / "essais_arret"
    first.mkdir(exist_ok=True)
    stop.mkdir(exist_ok=True)
    summary = {"premiers_essais_30_mises_a_jour": [], "essais_avec_arret_1000": [], "depart_w_5": None}
    for alpha in ALPHAS:
        h = run(alpha)
        _write(first / f"lr_{alpha}.csv", h)
        summary["premiers_essais_30_mises_a_jour"].append(
            {"alpha": alpha, "facteur_1_moins_2alpha": round(1 - 2 * alpha, 4), "w_final": h[-1][1],
             "cout_final": h[-1][2], "comportement": behaviour(alpha), "lignes_de_donnees": len(h)})
    for alpha in [*ALPHAS, 2.0]:                       # 2,0 ajouté : divergence assez rapide pour déborder
        status, h, msg = run_with_stop(alpha)
        _write(stop / f"lr_{alpha}.csv", h)
        summary["essais_avec_arret_1000"].append(
            {"alpha": alpha, "statut": status, "message": msg, "iterations": h[-1][0] if h else 0,
             "w_final": h[-1][1] if h else None, "cout_final": h[-1][2] if h else None})
    summary["depart_w_5"] = run(0.1, steps=2, w0=5.0)
    (HERE / "resultats_gradient_descent.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                                                          encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
