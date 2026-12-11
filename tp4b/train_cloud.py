"""AuroraCast TP4B : train_v1.py + 4 règles de validation MÉTIER, appliquées avant l'entraînement.

Le TP4B demande d'adapter les validations « sur une copie ». Pour ne pas toucher à la version de
référence du TP4A (son empreinte SHA-256 est une preuve), ce script n'en recopie pas le code : il
contrôle d'abord les règles ci-dessous sur TOUT le fichier, puis appelle train_v1.main() sans
rien changer (mêmes contrôles ligne par ligne, mêmes calculs, mêmes fichiers de sortie).

Les contrôles de train_v1.py sont TECHNIQUES (format, dates, doublons, bornes physiques). Les
règles ci-dessous sont MÉTIER : une valeur peut être dans ses bornes et pourtant impossible.

  R1 — cohérence physique du Kp
       kp <= kp_max_24h et kp_mean_24h <= kp_max_24h (la fenêtre de 24 h contient la tranche
       courante, son maximum ne peut pas être plus petit que le Kp actuel ni que la moyenne).
       Violation : valeur corrompue, colonnes interverties, fenêtre décalée.
  R2 — disponibilité temporelle (pas de donnée venue du futur)
       une cible à H heures n'est connue que si sa fenêtre est terminée à l'extraction :
       issued_at + H <= extrait_le (fichier de provenance). Aucune tranche émise après l'extraction.
       Violation : fuite d'information du futur, horloge fausse, fichier retouché.
  R3 — cibles emboîtées
       Kp >= 4 dans les 6 h  =>  aussi dans les 24 h  =>  aussi dans les 48 h (les fenêtres
       commencent au même instant et s'allongent).
       Violation : mauvais horizon, colonnes de cible interverties ou recalculées à part.

  R4 — cibles recalculées depuis le Kp (ajoutée à l'étape 13)
       aurora_kp4_H vaut 1 si et seulement si un Kp >= 4 apparaît dans les tranches de t + 3 h à
       t + H ; elle est VIDE si l'une de ces tranches manque (trou de collecte). Vérifiable sur
       toute ligne dont la fenêtre est contenue dans le fichier (les dernières lignes utilisent un
       Kp postérieur à la coupure : non vérifiables, et comptées).
       Violation : mauvais horizon (colonne d'une autre fenêtre), cible recalculée autrement,
       trou de collecte non répercuté sur les cibles.

Avertissement (pas un refus) : trous de collecte. Un trou est normal dans des données réelles,
mais il doit être DÉCLARÉ dans la provenance ; un trou non déclaré est signalé sur stderr.

Conséquence d'une violation : arrêt immédiat (fail-fast), message sur stderr, code retour 1,
aucun fichier écrit.

    python3 tp4b/train_cloud.py tp4a/data/auroracast_kp.csv [options de train_v1.py]
    python3 tp4b/train_cloud.py copie.csv --provenance tp4a/data/auroracast_kp_provenance.json
"""

import csv
import itertools
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tp4a"))
import train_v1 as tv  # version de référence du TP4A, jamais modifiée

PROVENANCE_NAME = "auroracast_kp_provenance.json"
TOLERANCE = 1e-6                    # arrondis du CSV (6 décimales)


class BusinessRuleError(ValueError):
    """Donnée refusée par une règle métier."""


def extraction_time(provenance):
    return datetime.fromisoformat(json.loads(Path(provenance).read_text(encoding="utf-8"))["extrait_le"])


def _num(text):
    text = text.strip()
    return None if text == "" else float(text)


def check_rules(path, extracted_at):
    """Contrôle les 3 règles sur tout le fichier ; lève BusinessRuleError à la première violation.
    Renvoie le nombre de lignes contrôlées par règle."""
    checked = {"R1_coherence_kp": 0, "R2_disponibilite": 0, "R3_cibles_emboitees": 0,
               "R4_cibles_recalculees": 0, "R4_non_verifiables_fin_de_fichier": 0}
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for line, r in enumerate(rows, start=2):
        kp, mean, peak = _num(r["kp"]), _num(r["kp_mean_24h"]), _num(r["kp_max_24h"])
        if peak is not None:
            if kp is not None and kp > peak + TOLERANCE:
                raise BusinessRuleError(f"R1, ligne {line} : kp = {kp} > kp_max_24h = {peak}")
            if mean is not None and mean > peak + TOLERANCE:
                raise BusinessRuleError(f"R1, ligne {line} : kp_mean_24h = {mean} > kp_max_24h = {peak}")
            checked["R1_coherence_kp"] += 1

        issued = datetime.fromisoformat(r["issued_at"])
        if issued > extracted_at:
            raise BusinessRuleError(f"R2, ligne {line} : tranche émise le {r['issued_at']}, "
                                    f"après l'extraction ({extracted_at.isoformat()})")
        for h in tv.HORIZONS:
            if r[f"aurora_kp4_{h}h"].strip() != "" and issued + timedelta(hours=h) > extracted_at:
                raise BusinessRuleError(f"R2, ligne {line} : aurora_kp4_{h}h connue alors que sa fenêtre "
                                        f"finit le {(issued + timedelta(hours=h)).isoformat()}, après "
                                        f"l'extraction ({extracted_at.isoformat()})")
        checked["R2_disponibilite"] += 1

        y = {h: r[f"aurora_kp4_{h}h"].strip() for h in tv.HORIZONS}
        for short, long_ in ((6, 24), (24, 48)):
            if y[short] == "1" and y[long_] == "0":
                raise BusinessRuleError(f"R3, ligne {line} : aurora_kp4_{short}h = 1 mais "
                                        f"aurora_kp4_{long_}h = 0 (la fenêtre de {long_} h contient celle de {short} h)")
        checked["R3_cibles_emboitees"] += 1

    kp_at = {}
    for r in rows:
        v = _num(r["kp"])
        if v is not None:
            kp_at[datetime.fromisoformat(r["time_utc"])] = v
    last = max(kp_at) if kp_at else None
    for line, r in enumerate(rows, start=2):
        t = datetime.fromisoformat(r["time_utc"])
        for h in tv.HORIZONS:
            y = r[f"aurora_kp4_{h}h"].strip()
            if last is None or t + timedelta(hours=h) > last:
                checked["R4_non_verifiables_fin_de_fichier"] += 1
                continue
            window = [kp_at.get(t + timedelta(hours=k)) for k in range(3, h + 1, 3)]
            if any(v is None for v in window):
                if y != "":
                    raise BusinessRuleError(f"R4, ligne {line} : aurora_kp4_{h}h = {y} alors que sa fenêtre "
                                            f"contient un trou de collecte (elle devrait être vide)")
            else:
                expected = "1" if max(window) >= tv.KP_EVENT else "0"
                if y != expected:
                    raise BusinessRuleError(f"R4, ligne {line} : aurora_kp4_{h}h = {y or 'vide'} alors que le Kp "
                                            f"des tranches t+3 h à t+{h} h donne {expected} (max {max(window)})")
            checked["R4_cibles_recalculees"] += 1
    return checked


def gaps(path):
    """Trous de la série (tranches de 3 h manquantes) : [(dernière tranche avant, première après, tranches manquantes)]."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        times = sorted({datetime.fromisoformat(r["time_utc"]) for r in csv.DictReader(f)})
    return [(a, b, int((b - a) / timedelta(hours=3)) - 1)
            for a, b in itertools.pairwise(times) if b - a > timedelta(hours=3)]


def undeclared_gaps(path, provenance):
    """Trous absents de la liste déclarée dans la provenance (début et fin de chaque trou)."""
    try:
        declared = json.loads(Path(provenance).read_text(encoding="utf-8"))["controles"]["trous_de_la_serie"]
        known = {(datetime.fromisoformat(e["apres"]), datetime.fromisoformat(e["avant"]))
                 for e in declared.get("exemples", [])}
    except (OSError, KeyError, ValueError):
        known = set()
    return [g for g in gaps(path) if (g[0], g[1]) not in known]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    provenance = None
    if "--provenance" in argv:
        i = argv.index("--provenance")
        provenance = argv[i + 1]
        del argv[i:i + 2]
    if not argv or argv[0].startswith("-"):
        print("usage : train_cloud.py FICHIER.csv [--provenance FICHIER.json] [options de train_v1.py]",
              file=sys.stderr)
        return 2
    path = argv[0]
    provenance = provenance or str(Path(path).with_name(PROVENANCE_NAME))
    try:
        checked = check_rules(path, extraction_time(provenance))
    except (BusinessRuleError, KeyError) as e:
        print(f"DONNÉES REFUSÉES (règle métier) : {e}. Aucun entraînement, aucun fichier écrit.", file=sys.stderr)
        return 1
    except (OSError, ValueError) as e:
        print(f"DONNÉES REFUSÉES : {e}. Aucun entraînement, aucun fichier écrit.", file=sys.stderr)
        return 1
    print(f"Règles métier respectées : {json.dumps(checked)}", file=sys.stderr)
    extra = undeclared_gaps(path, provenance)
    if extra:
        print(f"AVERTISSEMENT : trous de collecte non déclarés dans la provenance ({len(extra)} au total, "
              f"{sum(g[2] for g in extra)} tranches manquantes) : "
              + "; ".join(f"{a.isoformat()} -> {b.isoformat()} ({n})" for a, b, n in extra), file=sys.stderr)
    return tv.main(argv)


if __name__ == "__main__":
    sys.exit(main())
