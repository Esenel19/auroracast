"""Étape 17 : PR AUC par année de validation glissante (2018-2023), un graphique par horizon, un seul axe."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
SERIES = {"V1": "#257de0", "V2-C": "#f47230", "V2-D": "#00b894", "frequence_sachant_kp": "#f2a600"}
LABELS = {"V1": "V1 logistique", "V2-C": "V2-C forêt", "V2-D": "V2-D boosting",
          "frequence_sachant_kp": "référence : fréquence sachant le Kp"}


def main():
    (HERE / "graphiques").mkdir(exist_ok=True)
    res = json.loads((HERE / "matrice.json").read_text(encoding="utf-8"))["horizons"]
    for h, rows in res.items():
        fig, ax = plt.subplots(figsize=(7, 4.2))
        for m, color in SERIES.items():
            years = sorted(rows[m]["par_annee"])
            ax.plot([int(y) for y in years], [rows[m]["par_annee"][y]["pr_auc"] for y in years], color=color,
                    linewidth=2, marker="o", markersize=5, label=f"{LABELS[m]} (moy. {rows[m]['pr_auc_moyenne']:.3f})")
        ax.set_title(f"{h} h : PR AUC par année de validation glissante", loc="left", color="#333333", fontsize=11)
        ax.set_xlabel("année prédite (modèle appris sur les années précédentes)", color="#333333")
        ax.set_ylabel("PR AUC", color="#333333")
        ax.set_ylim(0, 0.8)
        ax.grid(color="#e5e5e5", linewidth=0.8)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.legend(frameon=False, fontsize=8.5, loc="lower right")
        fig.tight_layout()
        fig.savefig(HERE / "graphiques" / f"matrice_pr_auc_{h}h.png", dpi=130)
        plt.close(fig)


if __name__ == "__main__":
    main()
