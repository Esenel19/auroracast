"""Étape 17 (TP7), partie 2 : lecture UNIQUE du test final 2024+ avec la décision figée (problème B).

Garde-fous, vérifiés avant de lire une seule tranche du test :
  1. tp7/decision.json existe, est suivi par Git et identique à sa version committée (aucune retouche après coup) ;
  2. le CSV est celui sur lequel la décision a été prise (même SHA-256) ;
  3. si le test a déjà été lu (test_final.json), la décision doit être la même : on peut relire, pas re-décider.
Le modèle retenu est appris sur tout ce qui précède 2024 - H ; le seuil est celui de la décision, jamais réglé ici.
Les références sont notées sur le test pour situer le résultat, sans rien choisir.

    python tp7/test_final.py
"""

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import matrice as mx

c1, cc, tv = mx.c1, mx.cc, mx.tv
DECISION = HERE / "decision.json"
RESULT = HERE / "test_final.json"


class Refus(RuntimeError):
    pass


def check_decision(root=ROOT, decision=DECISION, result=RESULT):
    rel = decision.relative_to(root).as_posix()
    tracked = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%H", "--", rel],
                             capture_output=True, text=True, check=False).stdout.strip()
    if not tracked:
        raise Refus(f"{rel} n'est pas committé : figer la décision avant de lire le test")
    if subprocess.run(["git", "-C", str(root), "diff", "--quiet", "HEAD", "--", rel], check=False).returncode:
        raise Refus(f"{rel} a été modifié depuis son commit : la décision ne se retouche pas après coup")
    sha = hashlib.sha256(decision.read_bytes()).hexdigest()
    if result.exists():
        before = json.loads(result.read_text(encoding="utf-8"))["decision_sha256"]
        if before != sha:
            raise Refus("Le test a déjà été lu avec une autre décision : on ne re-décide pas après avoir vu le test")
    return tracked, sha


def main():
    commit, sha = check_decision()
    decision = json.loads(DECISION.read_text(encoding="utf-8"))
    csv_sha = hashlib.sha256(c1.CSV.read_bytes()).hexdigest()
    if csv_sha != decision["csv_sha256"]:
        raise Refus("Le CSV n'est pas celui de la décision")
    out = {"lu_le": datetime.now(UTC).isoformat(timespec="seconds"), "decision_commit": commit,
           "decision_sha256": sha, "csv_sha256": csv_sha, "horizons": {}}
    for h_text, d in decision["horizons"].items():
        h = int(h_text)
        data, unknown = tv.load(c1.CSV, h)
        train = [r for r in data if r[0] < tv.TEST_START - timedelta(hours=h)]
        test = [r for r in data if r[0] >= tv.TEST_START]
        y = np.array([r[2] for r in test])
        res = {"modele": d["modele"], "seuil_fige": d["seuil"], "n_apprentissage": len(train), "n_test": len(test),
               "test_debut": test[0][0].isoformat(), "test_fin": test[-1][0].isoformat(),
               "cibles_encore_inconnues": unknown, "taux_positifs": round(float(y.mean()), 4), "candidats": {}}
        for m in (d["modele"], *mx.REFERENCES):
            p = np.clip(mx.predict_fold(m, train, test, h), 0, 1)
            s = c1.score(y, p)
            res["candidats"][m] = {
                **{k: round(s[k], 4) for k in ("pr_auc", "roc_auc", "brier", "log_loss", "ece", "p_moyenne")},
                "fiabilite": s["fiabilite"],
                "au_seuil_fige": {k: (round(v, 4) if isinstance(v, float) else v)
                                  for k, v in tv.at_threshold(y.tolist(), p.tolist(), d["seuil"]).items()}}
            if m == d["modele"]:
                res["par_annee"] = {}
                for year in sorted({r[0].year for r in test}):
                    idx = np.array([r[0].year == year for r in test])
                    sy = c1.score(y[idx], p[idx])
                    res["par_annee"][year] = {"n": int(idx.sum()), "taux_positifs": round(float(y[idx].mean()), 4),
                                              "pr_auc": round(sy["pr_auc"], 4), "ece": round(sy["ece"], 4),
                                              "p_moyenne": round(sy["p_moyenne"], 4),
                                              "f1_au_seuil": round(tv.at_threshold(y[idx].tolist(), p[idx].tolist(),
                                                                                   d["seuil"])["f1"], 4)}
        out["horizons"][h_text] = res
        r = res["candidats"][d["modele"]]
        print(f"TEST {h:>2} h  {d['modele']}  PR AUC {r['pr_auc']:.3f}  Brier {r['brier']:.4f}  ECE {r['ece']:.3f}  "
              f"F1 {r['au_seuil_fige']['f1']:.3f} (seuil {d['seuil']})  |  références PR AUC "
              + ", ".join(f"{m} {res['candidats'][m]['pr_auc']:.3f}" for m in mx.REFERENCES), flush=True)
    RESULT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except Refus as e:
        print(f"REFUS : {e}")
        sys.exit(1)
