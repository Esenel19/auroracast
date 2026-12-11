"""Étape 16 : diagrammes de fiabilité (validation 2022-2023), lus dans resultats_calibration.json.
Un seul axe par graphique ; couleurs dans un ordre fixe, attachées au candidat ou à la méthode.

    python tp6/graphiques.py
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
OUT = HERE / "graphiques"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
TEXT, GRID, DIAG = "#333333", "#e5e5e5", "#999999"
PRODUCTION = {"6": "V1", "24": "V2-C", "48": "V2-C"}    # V1 = même objectif que la logistique de production à 6 h


def _axes(title):
    fig, ax = plt.subplots(figsize=(6.2, 5.2))
    ax.plot([0, 1], [0, 1], color=DIAG, linewidth=1, linestyle="--", label="calibration parfaite")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_title(title, loc="left", color=TEXT, fontsize=10.5)
    ax.set_xlabel("probabilité annoncée (moyenne de la classe)", color=TEXT)
    ax.set_ylabel("fréquence observée des événements Kp ≥ 4", color=TEXT)
    ax.grid(color=GRID, linewidth=0.8)
    ax.tick_params(colors=TEXT)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return fig, ax


def _curve(ax, rows, color, label):
    rows = [r for r in rows if r["n"] >= 20]                 # classes trop petites : non tracées
    ax.plot([r["p_moyenne"] for r in rows], [r["frequence_observee"] for r in rows], color=color, linewidth=2,
            marker="o", markersize=5, label=label)


def _save(fig, ax, name):
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=130)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    v1 = json.loads((HERE / "resultats_calibration.json").read_text(encoding="utf-8"))["horizons"]
    v2 = json.loads((HERE / "resultats_calibration_croisee.json").read_text(encoding="utf-8"))["horizons"]
    for h in v2:
        fig, ax = _axes(f"{h} h : 5 candidats bruts (appris 2010-2021, validation 2022-23)")
        for color, (name, c) in zip(SERIES, v2[h]["candidats"].items(), strict=True):
            _curve(ax, c["brute"]["fiabilite"], color, f"{name} (ECE {c['brute']['ece']:.3f})")
        _save(fig, ax, f"fiabilite_brute_{h}h.png")
        name = PRODUCTION[h]
        for res, tag, label in ((v1, "2020_2021", "calibré sur 2020-2021"),
                                (v2, "croisee", "calibré hors échantillon 2010-2021")):
            c = res[h]["candidats"][name]
            fig, ax = _axes(f"{h} h : {name}, {label}")
            for color, m in zip(SERIES, ("brute", "sigmoide", "isotone"), strict=False):
                _curve(ax, c[m]["fiabilite"], color, f"{m} (ECE {c[m]['ece']:.3f}, Brier {c[m]['brier']:.4f})")
            _save(fig, ax, f"calibration_{tag}_{name}_{h}h.png")
    print("\n".join(sorted(p.name for p in OUT.glob("*.png"))))


if __name__ == "__main__":
    main()
