"""Expérience D : une référence plus exigeante que la fréquence historique.

« Fréquence de Kp >= 4 dans les H heures, sachant le Kp actuel » : on range les tranches
d'apprentissage par Kp actuel (0, 1, 2, … 9, Kp arrondi à l'entier inférieur) et on calcule,
pour chaque classe, la part de tranches suivies d'un Kp >= 4. Cette table apprise sur
l'apprentissage SEUL sert de probabilité pour la validation. Elle n'utilise qu'une variable,
et aucun calcul de gradient.

Équivalent AuroraCast de la « moyenne par magasin » d'ORION : même séparation, même zone
d'exclusion et mêmes métriques que train_v1.py (fonctions importées du script lui-même).

    python3 tp4a/experiences/baseline_kp.py tp4a/data/auroracast_kp.csv [--horizon 24] [--out fichier.json]
"""

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import train_v1 as tv  # même dossier tp4a/ : mêmes contrôles, séparation et métriques


def kp_class(x):
    return math.floor(x["kp"]) if x["kp"] is not None else -1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv")
    ap.add_argument("--horizon", type=int, default=tv.HORIZON, choices=tv.HORIZONS)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    data, _ = tv.load(args.csv, args.horizon)
    train, valid, _ = tv.split(data, args.horizon)
    rate = sum(y for _, _, y in train) / len(train)
    counts = {}
    for _, x, y in train:
        n, k = counts.get(kp_class(x), (0, 0))
        counts[kp_class(x)] = (n + 1, k + y)
    table = {c: k / n for c, (n, k) in sorted(counts.items())}

    y_tr = [y for _, _, y in train]
    p_tr = [table.get(kp_class(x), rate) for _, x, _ in train]
    y_va = [y for _, _, y in valid]
    p_va = [table.get(kp_class(x), rate) for _, x, _ in valid]
    threshold = tv.best_threshold(y_va, p_va)       # même règle de seuil que V1 (validation)
    result = {
        "experience": "D — référence « fréquence sachant le Kp actuel »",
        "horizon_h": args.horizon, "sha256_input": tv.sha256(args.csv),
        "train_rows": len(train), "validation_rows": len(valid),
        "table_frequence_par_kp": {str(c): {"tranches": counts[c][0], "frequence": round(table[c], 4)}
                                   for c in table},
        "seuil_alerte": threshold,
        "apprentissage": tv.metrics(y_tr, p_tr, threshold),
        "validation": tv.metrics(y_va, p_va, threshold),
    }
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    v = result["validation"]
    print(json.dumps({"pr_auc": v["pr_auc"], "brier": v["brier"], "f1": v["f1"], "seuil": threshold,
                      "table": {c: round(f, 3) for c, f in table.items()}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
