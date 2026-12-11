"""Courbes précision-rappel sur le test 2024+, pour la décision FIGÉE de l'étape 17 (rien n'est choisi ici).

Mêmes modèles que tp7/test_final.py : appris sur tout ce qui précède 2024 - H, notés sur le test. Le script
vérifie d'abord que la décision est committée et inchangée (même garde-fou que test_final.py), puis que
l'aire sous chaque courbe redonne la PR AUC déjà publiée dans test_final.json.

    python tp7/courbes_pr.py          # écrit tp7/courbes_pr.json et tp7/graphiques/courbe_pr_{6,24,48}h.png
"""

import json
import sys
from datetime import timedelta
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import precision_recall_curve

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_final as tf

mx, c1, tv = tf.mx, tf.c1, tf.tv
SERIES = {"V2-C": ("#257de0", "forêt (modèle retenu)"),
          "frequence_sachant_kp": ("#f47230", "référence : fréquence sachant le Kp")}
TEXT, GRID, CHANCE = "#333333", "#e5e5e5", "#999999"


def curve(y, p):
    precision, recall, thresholds = precision_recall_curve(y, p)
    return precision, recall, thresholds


def main():
    tf.check_decision()                                     # décision committée et inchangée, sinon refus
    decision = json.loads(tf.DECISION.read_text(encoding="utf-8"))["horizons"]
    published = json.loads(tf.RESULT.read_text(encoding="utf-8"))["horizons"]
    (HERE / "graphiques").mkdir(exist_ok=True)
    out = {}
    for h_text, d in decision.items():
        h = int(h_text)
        data, _ = tv.load(c1.CSV, h)
        train = [r for r in data if r[0] < tv.TEST_START - timedelta(hours=h)]
        test = [r for r in data if r[0] >= tv.TEST_START]
        y = np.array([r[2] for r in test])
        rate = float(y.mean())
        fig, ax = plt.subplots(figsize=(6.4, 5.2))
        ax.axhline(rate, color=CHANCE, linewidth=1, linestyle="--", label=f"hasard (taux de positifs {rate:.0%})")
        res = {"taux_positifs": round(rate, 4), "n": len(y), "modeles": {}}
        for m, (color, label) in SERIES.items():
            p = np.clip(mx.predict_fold(m, train, test, h), 0, 1)
            precision, recall, _ = curve(y, p)
            ap = tv.pr_auc(y.tolist(), p.tolist())
            ref = published[h_text]["candidats"][m]["pr_auc"]
            if abs(ap - ref) > 1e-3:
                raise AssertionError(f"{h} h {m} : PR AUC {ap:.4f} ≠ {ref} publiée à l'étape 17")
            ax.plot(recall, precision, color=color, linewidth=2, drawstyle="steps-post",
                    label=f"{label} (PR AUC {ap:.2f})")
            pts = {}
            for t in (d["seuil"], 0.10, 0.50):
                a = tv.at_threshold(y.tolist(), p.tolist(), t)
                pts[str(t)] = {"rappel": round(a["rappel"], 4), "precision": round(a["precision"], 4),
                               "alertes": a["vp"] + a["fp"]}
            res["modeles"][m] = {"pr_auc": round(ap, 4), "pr_auc_publiee": ref, "points": pts,
                                 "courbe": {"rappel": [round(v, 4) for v in recall[::25]],
                                            "precision": [round(v, 4) for v in precision[::25]]}}
            if m == "V2-C":
                s = pts[str(d["seuil"])]
                ax.plot(s["rappel"], s["precision"], "o", color=color, markersize=9, markeredgecolor="white",
                        markeredgewidth=2, zorder=5)
                ax.annotate(f"seuil figé {d['seuil']:.2f}\nrappel {s['rappel']:.0%}, précision {s['precision']:.0%}",
                            (s["rappel"], s["precision"]), xytext=(-150, -55), textcoords="offset points",
                            color=TEXT, fontsize=8.5, arrowprops={"arrowstyle": "-", "color": CHANCE})
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1.02)
        ax.set_title(f"{h} h : précision-rappel sur le test 2024 → 12/2026", loc="left", color=TEXT, fontsize=11)
        ax.set_xlabel("rappel (part des événements Kp ≥ 4 signalés)", color=TEXT)
        ax.set_ylabel("précision (part des alertes justes)", color=TEXT)
        ax.grid(color=GRID, linewidth=0.8)
        ax.tick_params(colors=TEXT)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.legend(frameon=False, fontsize=8.5, loc="upper right")
        fig.tight_layout()
        fig.savefig(HERE / "graphiques" / f"courbe_pr_{h}h.png", dpi=130)
        plt.close(fig)
        out[h_text] = res
        f = res["modeles"]["V2-C"]
        print(f"{h:>2} h  forêt PR AUC {f['pr_auc']:.3f} (publiée {f['pr_auc_publiee']})  "
              + "  ".join(f"seuil {t} : R {v['rappel']:.2f} P {v['precision']:.2f} ({v['alertes']} alertes)"
                          for t, v in f["points"].items()))
    (HERE / "courbes_pr.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
