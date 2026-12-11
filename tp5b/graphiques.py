"""TP5B : graphiques à partir des CSV (essais/, regression_historique.csv, v1_convergence.csv).
Un seul axe par graphique ; le cas divergent est tracé à part pour ne pas écraser les autres.

    python3 tp5b/graphiques.py            # après gradient_descent.py, regression.py, application_v1.py
"""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
OUT = HERE / "graphiques"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]   # ordre fixe, jamais recyclé
TEXT, GRID = "#333333", "#e5e5e5"


def _read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _style(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left", color=TEXT, fontsize=11)
    ax.set_xlabel(xlabel, color=TEXT)
    ax.set_ylabel(ylabel, color=TEXT)
    ax.grid(color=GRID, linewidth=0.8)
    ax.tick_params(colors=TEXT)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def _save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=130)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    conv = [0.01, 0.1, 0.5, 0.9]
    for col, ylabel, name, log in (("w", "coefficient w", "w_selon_iteration.png", False),
                                   ("cost", "coût J(w) (échelle log)", "cout_selon_iteration.png", True)):
        fig, ax = plt.subplots(figsize=(7, 4))
        for c, a in zip(SERIES, conv, strict=False):
            rows = _read(HERE / "essais" / f"lr_{a}.csv")
            ys = [max(float(r[col]), 1e-16) if log else float(r[col]) for r in rows]
            ax.plot([int(r["iteration"]) for r in rows], ys, color=c, linewidth=2, label=f"α = {a}")
        if col == "w":
            ax.axhline(3, color="#999999", linewidth=1, linestyle="--")
        if log:
            ax.set_yscale("log")
        ax.legend(frameon=False)
        _style(ax, f"J(w) = (w − 3)² : {ylabel.split(' (')[0]} selon l'itération (α convergents)", "itération", ylabel)
        _save(fig, name)

    rows = _read(HERE / "essais" / "lr_1.1.csv")
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot([int(r["iteration"]) for r in rows], [float(r["w"]) for r in rows], color=SERIES[4], linewidth=2, marker="o", markersize=4)
    _style(ax, "α = 1,1 : divergence en oscillant (écart × −1,2 à chaque pas)", "itération", "coefficient w")
    _save(fig, "divergence_alpha_1_1.png")

    rows = _read(HERE / "regression_historique.csv")[:200]
    it = [int(r["iteration"]) for r in rows]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(it, [float(r["mse"]) for r in rows], color=SERIES[0], linewidth=2)
    ax.set_yscale("log")
    _style(ax, "Droite p = wx + b : MSE selon l'itération (200 premières)", "itération", "MSE (échelle log)")
    _save(fig, "regression_mse.png")
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(it, [float(r["w"]) for r in rows], color=SERIES[0], linewidth=2, label="w (cible 2)")
    ax.plot(it, [float(r["b"]) for r in rows], color=SERIES[1], linewidth=2, label="b (cible 1)")
    ax.legend(frameon=False)
    _style(ax, "Droite p = wx + b : coefficients selon l'itération", "itération", "valeur du coefficient")
    _save(fig, "regression_coefficients.png")

    rows = _read(HERE / "v1_convergence.csv")
    fig, ax = plt.subplots(figsize=(7, 4))
    for c, lr in zip(SERIES, ("0.05", "0.5", "5"), strict=False):
        sel = [r for r in rows if r["taux"] == lr]
        ax.plot([int(r["iteration"]) for r in sel], [float(r["cout"]) for r in sel], color=c, linewidth=2, marker="o",
                markersize=4, label=f"taux {lr.replace('.', ',')}")
    ax.legend(frameon=False)
    _style(ax, "V1 AuroraCast (24 h) : coût d'apprentissage selon l'itération", "itération", "entropie croisée + L2")
    _save(fig, "v1_cout_selon_iteration.png")
    print("\n".join(sorted(p.name for p in OUT.glob("*.png"))))


if __name__ == "__main__":
    main()
