"""AuroraCast V1 : régression logistique par descente de gradient, en Python seul (TP4A).

Question : le Kp atteindra-t-il 4 au moins une fois dans les H heures qui suivent l'émission ?
C'est un POTENTIEL d'aurore (activité géomagnétique), pas une aurore observée.

Le script, sans aucune bibliothèque extérieure (ni numpy, ni scikit-learn) :
  1. contrôle le CSV (colonnes, dates, doublons, bornes physiques, cibles) et s'arrête à la
     première ligne invalide, sans rien écrire ;
  2. sépare dans le temps, avec une zone d'exclusion de H heures avant chaque coupure ;
  3. prépare les variables : médiane de l'apprentissage pour les valeurs manquantes, puis
     centrage-réduction avec la moyenne et l'écart type de l'apprentissage ;
  4. apprend les poids par descente de gradient sur l'entropie croisée (+ pénalité L2) ;
  5. choisit le seuil d'alerte sur la validation (F1 maximal) ;
  6. compare le modèle à des références simples, sur exactement les mêmes tranches ;
  7. écrit outputs/model.json et outputs/metrics.json (avec le SHA-256 du CSV).

    python3 train_v1.py auroracast_kp.csv                       # horizon 24 h
    python3 train_v1.py auroracast_kp.csv --horizon 6
    python3 train_v1.py auroracast_kp.csv --sans kp_max_24h_27d  # retirer une variable
    python3 train_v1.py auroracast_kp.csv --test                 # + test final (une seule fois)
"""

import argparse
import csv
import hashlib
import json
import math
import platform
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

# ------------------------------------------------------------------ réglages
HORIZON = 24                       # heures : 6, 24 ou 48
LEARNING_RATE = 0.5                # taille du pas de la descente de gradient
EPOCHS = 400                       # nombre de mises à jour des poids (lot complet)
L2 = 0.001                         # pénalité L2 (jamais appliquée à la constante w0)
TOLERANCE = 1e-5                   # arrêt anticipé si la norme du gradient passe dessous
VALIDATION_START = datetime(2022, 1, 1, tzinfo=timezone.utc)
TEST_START = datetime(2024, 1, 1, tzinfo=timezone.utc)

FEATURES = ["kp", "kp_mean_24h", "kp_max_24h", "kp_max_24h_27d",
            "bz_mean_3h", "bz_min_6h", "bt_mean_3h", "speed_mean_6h", "density_mean_6h",
            "f107", "doy_sin", "doy_cos"]
BOUNDS = {"kp": (0, 9), "kp_mean_24h": (0, 9), "kp_max_24h": (0, 9), "kp_max_24h_27d": (0, 9),
          "bz_mean_3h": (-100, 100), "bz_min_6h": (-100, 100), "bt_mean_3h": (0, 100),
          "speed_mean_6h": (150, 2000), "density_mean_6h": (0, 150), "f107": (50, 500),
          "doy_sin": (-1, 1), "doy_cos": (-1, 1)}
HORIZONS = (6, 24, 48)
KP_EVENT = 4.0


class DataError(ValueError):
    """Donnée refusée par une règle de qualité."""


# ------------------------------------------------------------------ lecture et contrôles
def parse_time(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def load(path, horizon):
    """Lit et contrôle le CSV. Renvoie [(time_utc, {variable: valeur ou None}, cible 0/1)].
    Les tranches dont la cible est vide (futur encore inconnu) sont écartées et comptées."""
    target = f"aurora_kp4_{horizon}h"
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in ["time_utc", "issued_at", target, *FEATURES] if c not in (reader.fieldnames or [])]
        if missing:
            raise DataError(f"Colonnes manquantes : {missing}")
        data, seen, previous, unknown = [], set(), None, 0
        for line, r in enumerate(reader, start=2):          # ligne 1 = en-tête
            try:
                t = parse_time(r["time_utc"])
                issued = parse_time(r["issued_at"])
            except ValueError:
                raise DataError(f"Ligne {line} : date invalide ({r['time_utc']!r})") from None
            if t.tzinfo is None or t.minute or t.second or t.hour % 3:
                raise DataError(f"Ligne {line} : tranche non alignée sur 3 h UTC ({r['time_utc']})")
            if issued - t != timedelta(hours=3):
                raise DataError(f"Ligne {line} : issued_at doit valoir time_utc + 3 h")
            if t in seen:
                raise DataError(f"Ligne {line} : doublon de time_utc ({r['time_utc']})")
            if previous is not None and t < previous:
                raise DataError(f"Ligne {line} : ordre chronologique rompu")
            seen.add(t)
            previous = t
            x = {}
            for c in FEATURES:
                v = r[c].strip()
                if v == "":
                    x[c] = None
                    continue
                try:
                    v = float(v)
                except ValueError:
                    raise DataError(f"Ligne {line} : {c} n'est pas un nombre ({r[c]!r})") from None
                lo, hi = BOUNDS[c]
                if not math.isfinite(v) or not lo <= v <= hi:
                    raise DataError(f"Ligne {line} : {c} = {r[c]} hors des bornes physiques [{lo}, {hi}]")
                x[c] = v
            y = r[target].strip()
            if y not in ("0", "1", ""):
                raise DataError(f"Ligne {line} : cible {target} = {y!r} (attendu 0, 1 ou vide)")
            if y == "":
                unknown += 1
                continue
            data.append((t, x, int(y)))
    if len(data) < 30 or len({t.date() for t, _, _ in data}) < 10:
        raise DataError("Moins de 30 lignes ou de 10 dates avec une cible connue")
    return data, unknown


def split(data, horizon):
    """Apprentissage < 2022 - H ; validation 2022 → 2024 - H ; test >= 2024.
    La zone d'exclusion retire les tranches dont la cible tombe dans la période suivante."""
    gap = timedelta(hours=horizon)
    train = [d for d in data if d[0] < VALIDATION_START - gap]
    valid = [d for d in data if VALIDATION_START <= d[0] < TEST_START - gap]
    test = [d for d in data if d[0] >= TEST_START]
    if not train or not valid:
        raise DataError("Séparation impossible : apprentissage ou validation vide")
    return train, valid, test


# ------------------------------------------------------------------ préparation
def median(values):
    s = sorted(values)
    n = len(s)
    return (s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2) if n else 0.0


def fit_preparation(train, features):
    """Médiane, moyenne et écart type de chaque variable, calculés sur l'APPRENTISSAGE seul."""
    prep = {}
    for c in features:
        known = [x[c] for _, x, _ in train if x[c] is not None]
        med = median(known)
        filled = [x[c] if x[c] is not None else med for _, x, _ in train]
        mean = sum(filled) / len(filled)
        std = math.sqrt(sum((v - mean) ** 2 for v in filled) / len(filled)) or 1.0
        prep[c] = {"mediane": med, "moyenne": mean, "ecart_type": std, "manquantes_apprentissage": len(train) - len(known)}
    return prep


def vector(x, features, prep):
    """[1, z1, ..., zk] : 1 pour la constante, puis les variables centrées-réduites."""
    out = [1.0]
    for c in features:
        v = x[c] if x[c] is not None else prep[c]["mediane"]
        out.append((v - prep[c]["moyenne"]) / prep[c]["ecart_type"])
    return out


# ------------------------------------------------------------------ modèle
def sigmoid(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def predict(w, x):
    return sigmoid(sum(a * b for a, b in zip(w, x)))


def log_loss(y, p):
    eps = 1e-12
    return -sum(t * math.log(max(q, eps)) + (1 - t) * math.log(max(1 - q, eps)) for t, q in zip(y, p)) / len(y)


def train_gd(X, y, learning_rate=None, epochs=None, l2=None):
    """Descente de gradient sur J(w) = entropie croisée moyenne + L2/2 × somme(w_j², j >= 1)."""
    learning_rate = LEARNING_RATE if learning_rate is None else learning_rate
    epochs = EPOCHS if epochs is None else epochs
    l2 = L2 if l2 is None else l2
    k, n = len(X[0]), len(X)
    w = [0.0] * k
    history, stop = [], "nombre maximal d'itérations"
    for epoch in range(1, epochs + 1):
        grad = [0.0] * k
        for xi, yi in zip(X, y):
            err = predict(w, xi) - yi                     # dérivée de l'entropie croisée par rapport à z
            for j in range(k):
                grad[j] += err * xi[j] / n
        for j in range(1, k):
            grad[j] += l2 * w[j]                          # pénalité L2, sauf sur la constante w0
        norm = math.sqrt(sum(g * g for g in grad))
        for j in range(k):
            w[j] -= learning_rate * grad[j]
        if not all(math.isfinite(v) for v in w):
            raise FloatingPointError(f"Divergence à l'itération {epoch} : taux d'apprentissage trop grand ?")
        if epoch == 1 or epoch % 50 == 0 or norm < TOLERANCE:
            p = [predict(w, xi) for xi in X]
            cost = log_loss(y, p) + l2 / 2 * sum(v * v for v in w[1:])
            history.append({"iteration": epoch, "cout": round(cost, 6), "norme_gradient": round(norm, 8)})
        if norm < TOLERANCE:
            stop = f"norme du gradient < {TOLERANCE}"
            break
    return w, history, stop, epoch


# ------------------------------------------------------------------ métriques
def roc_auc(y, p):
    """Probabilité qu'un positif reçoive une note plus haute qu'un négatif (rangs, ex aequo moyennés)."""
    pairs = sorted(zip(p, y))
    ranks, i = [0.0] * len(pairs), 0
    while i < len(pairs):
        j = i
        while j + 1 < len(pairs) and pairs[j + 1][0] == pairs[i][0]:
            j += 1
        for k in range(i, j + 1):
            ranks[k] = (i + j) / 2 + 1
        i = j + 1
    pos = sum(y)
    neg = len(y) - pos
    if not pos or not neg:
        return None
    return (sum(r for r, (_, t) in zip(ranks, pairs) if t) - pos * (pos + 1) / 2) / (pos * neg)


def pr_auc(y, p):
    """Précision moyenne (average precision), comme scikit-learn : somme des (R_k - R_k-1) × P_k."""
    pos = sum(y)
    if not pos:
        return None
    order = sorted(range(len(p)), key=lambda i: -p[i])
    tp = fp = 0
    ap, prev_recall, i = 0.0, 0.0, 0
    while i < len(order):
        j = i
        while j < len(order) and p[order[j]] == p[order[i]]:     # ex aequo traités ensemble
            tp += y[order[j]]
            fp += 1 - y[order[j]]
            j += 1
        recall = tp / pos
        ap += (recall - prev_recall) * tp / (tp + fp)
        prev_recall, i = recall, j
    return ap


def at_threshold(y, p, threshold):
    tp = sum(1 for t, q in zip(y, p) if q >= threshold and t)
    fp = sum(1 for t, q in zip(y, p) if q >= threshold and not t)
    fn = sum(1 for t, q in zip(y, p) if q < threshold and t)
    tn = len(y) - tp - fp - fn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    specificity = tn / (tn + fp) if tn + fp else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"seuil": threshold, "precision": precision, "rappel": recall, "f1": f1,
            "balanced_accuracy": (recall + specificity) / 2, "vp": tp, "fp": fp, "fn": fn, "vn": tn}


def metrics(y, p, threshold, probabiliste=True):
    out = {"n": len(y), "taux_positifs": sum(y) / len(y)}
    if probabiliste:
        out.update({"log_loss": log_loss(y, p), "brier": sum((q - t) ** 2 for t, q in zip(y, p)) / len(y),
                    "roc_auc": roc_auc(y, p), "pr_auc": pr_auc(y, p)})
    out.update(at_threshold(y, p, threshold))
    return {k: (round(v, 6) if isinstance(v, float) else v) for k, v in out.items()}


def best_threshold(y, p):
    """Seuil d'alerte qui maximise le F1 sur la VALIDATION (jamais sur le test)."""
    grid = [round(0.05 + 0.01 * i, 2) for i in range(91)]
    return max(grid, key=lambda t: at_threshold(y, p, t)["f1"])


def baselines(train, part):
    """Références simples, apprises sur l'apprentissage seulement, notées sur `part`."""
    rate = sum(y for _, _, y in train) / len(train)
    months = {}
    for t, _, y in train:
        months.setdefault(t.month, []).append(y)
    by_month = {m: sum(v) / len(v) for m, v in months.items()}
    y = [d[2] for d in part]

    def kp24(x):
        return x["kp_max_24h"] if x["kp_max_24h"] is not None else 0.0

    return {
        "classe_majoritaire": metrics(y, [0.0] * len(part), 0.5, probabiliste=False),
        "frequence_historique": metrics(y, [rate] * len(part), 0.5),
        "climatologie_mensuelle": metrics(y, [by_month.get(t.month, rate) for t, _, _ in part], rate),
        "persistance_kp_max_24h": metrics(y, [float(kp24(x) >= KP_EVENT) for _, x, _ in part], 0.5,
                                          probabiliste=False),
        "regle_kp3_et_bz_sud": metrics(
            y, [float((x["kp"] or 0) >= 3 and (x["bz_mean_3h"] or 0) < 0) for _, x, _ in part], 0.5,
            probabiliste=False),
    }


# ------------------------------------------------------------------ programme principal
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv")
    ap.add_argument("--horizon", type=int, default=HORIZON, choices=HORIZONS)
    ap.add_argument("--taux", type=float, default=LEARNING_RATE, help="taux d'apprentissage")
    ap.add_argument("--iterations", type=int, default=EPOCHS)
    ap.add_argument("--l2", type=float, default=L2)
    ap.add_argument("--sans", default="", help="variables à retirer, séparées par des virgules")
    ap.add_argument("--test", action="store_true", help="évaluer aussi le test final (2024 →)")
    ap.add_argument("--out", default="outputs")
    args = ap.parse_args(argv)

    removed = [c for c in args.sans.split(",") if c]
    unknown_vars = set(removed) - set(FEATURES)
    if unknown_vars:
        ap.error(f"variables inconnues : {sorted(unknown_vars)}")
    features = [c for c in FEATURES if c not in removed]
    started = time.time()
    try:
        data, unknown = load(args.csv, args.horizon)
        train, valid, test = split(data, args.horizon)
    except (DataError, OSError) as e:
        print(f"DONNÉES REFUSÉES : {e}. Aucun entraînement, aucun fichier écrit.", file=sys.stderr)
        return 1

    prep = fit_preparation(train, features)
    X = {name: [vector(x, features, prep) for _, x, _ in part] for name, part in
         (("apprentissage", train), ("validation", valid), ("test", test))}
    Y = {name: [y for _, _, y in part] for name, part in
         (("apprentissage", train), ("validation", valid), ("test", test))}
    try:
        w, history, stop, epochs_done = train_gd(X["apprentissage"], Y["apprentissage"], args.taux, args.iterations, args.l2)
    except FloatingPointError as e:
        print(f"ENTRAÎNEMENT INVALIDE : {e}. Aucun fichier écrit.", file=sys.stderr)
        return 1
    proba = {name: [predict(w, x) for x in X[name]] for name in X}
    threshold = best_threshold(Y["validation"], proba["validation"])

    parts = ["apprentissage", "validation"] + (["test"] if args.test and test else [])
    named = {"apprentissage": train, "validation": valid, "test": test}
    target = f"aurora_kp4_{args.horizon}h"
    period = {n: [named[n][0][0].isoformat(), named[n][-1][0].isoformat()] if named[n] else None for n in named}
    model = {
        "modele": "régression logistique, descente de gradient (Python seul)",
        "cible": target, "horizon_h": args.horizon,
        "evenement": f"Kp >= {KP_EVENT} au moins une fois dans les {args.horizon} h après issued_at (potentiel)",
        "variables": features, "variables_retirees": removed,
        "constante_w0": w[0], "poids": dict(zip(features, w[1:])),
        "preparation": prep, "seuil_alerte": threshold,
        "periodes": period, "zone_exclusion_h": args.horizon,
    }
    result = {
        "fichier": args.csv, "sha256_input": sha256(args.csv),
        "cible": target, "horizon_h": args.horizon,
        "train_rows": len(train), "validation_rows": len(valid), "test_rows": len(test) if args.test else None,
        "cibles_inconnues_ecartees": unknown,
        "split_date": VALIDATION_START.date().isoformat(), "test_date": TEST_START.date().isoformat(),
        "zone_exclusion_h": args.horizon,
        "reglages": {"taux_apprentissage": args.taux, "iterations_max": args.iterations, "l2": args.l2,
                     "tolerance": TOLERANCE},
        "convergence": {"iterations_faites": epochs_done, "arret": stop, "historique": history},
        "seuil_alerte": threshold,
        "modele": {n: metrics(Y[n], proba[n], threshold) for n in parts},
        "references": {n: baselines(train, named[n]) for n in parts if n != "apprentissage"},
        "test_evalue": bool(args.test and test),
        "duree_s": round(time.time() - started, 1),
        "python": platform.python_version(), "machine": platform.platform(),
        "execute_le": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "model.json").write_text(json.dumps(model, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    v = result["modele"]["validation"]
    refs = result["references"]["validation"]
    print(json.dumps({
        "train_rows": len(train), "validation_rows": len(valid), "split_date": result["split_date"],
        "horizon_h": args.horizon, "seuil_alerte": threshold, "iterations": epochs_done,
        "pr_auc_v1": v["pr_auc"], "brier_v1": v["brier"], "log_loss_v1": v["log_loss"], "f1_v1": v["f1"],
        "pr_auc_frequence_historique": refs["frequence_historique"]["pr_auc"],
        "brier_frequence_historique": refs["frequence_historique"]["brier"],
        "f1_persistance": refs["persistance_kp_max_24h"]["f1"],
        "sha256_input": result["sha256_input"], "duree_s": result["duree_s"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
