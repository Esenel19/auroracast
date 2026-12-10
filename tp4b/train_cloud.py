"""AuroraCast TP4B : train_v1.py + 3 règles de validation MÉTIER, appliquées avant l'entraînement.

Le TP4B demande d'adapter les validations « sur une copie ». Pour ne pas toucher à la version de
référence du TP4A (son empreinte SHA-256 est une preuve), ce script n'en recopie pas le code : il
contrôle d'abord les 3 règles ci-dessous sur TOUT le fichier, puis appelle train_v1.main() sans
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

Conséquence d'une violation : arrêt immédiat (fail-fast), message sur stderr, code retour 1,
aucun fichier écrit.

    python3 tp4b/train_cloud.py tp4a/data/auroracast_kp.csv [options de train_v1.py]
    python3 tp4b/train_cloud.py copie.csv --provenance tp4a/data/auroracast_kp_provenance.json
"""

import csv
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
    checked = {"R1_coherence_kp": 0, "R2_disponibilite": 0, "R3_cibles_emboitees": 0}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for line, r in enumerate(csv.DictReader(f), start=2):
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
    return checked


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
    return tv.main(argv)


if __name__ == "__main__":
    sys.exit(main())
