"""AuroraCast TP4B : auditer les artefacts du TP4A, reproduire, provoquer un incident, restaurer.

Adaptation d'audit_cloud.py (ORION) à une CLASSIFICATION probabiliste (Kp >= 4 dans les H heures) :
pas de MAE, mais PR AUC, Brier, log-loss ; pas de « date de split » seule, mais des périodes
vérifiées avec leur zone d'exclusion ; et le test final doit rester intact.

À lancer depuis la racine du dépôt. Quatre branches :

    python3 tp4b/audit_cloud.py audit      [--input CSV] [--outputs DOSSIER]   # code 0 si tout est vrai, 2 sinon
    python3 tp4b/audit_cloud.py reproduce  [--input CSV]                       # 2 entraînements, comparés
    python3 tp4b/audit_cloud.py incident   [--input CSV]                       # 3 copies invalides, DOIVENT être refusées
    python3 tp4b/audit_cloud.py restore    [--input CSV] [--preuves DOSSIER]   # source fiable, ré-entraînement, comparaison

Le CSV source n'est JAMAIS modifié : les incidents et les reproductions travaillent sur des copies
dans tp4b_travail/.
"""

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import train_cloud as tc  # règles métier, même dossier

TRAIN = HERE / "train_cloud.py"
WORK = Path("tp4b_travail")
MIN_VALIDATION_ROWS = 1000          # ~ 4 mois de tranches de 3 h ; la validation 2022-2023 en compte ~ 5 800
MAX_GRADIENT_NORM = 1e-3            # convergence de la descente de gradient
VOLATILE = ("execute_le", "duree_s", "fichier")   # champs qui changent à chaque exécution, par nature

NE_PROUVE_PAS = {
    "input_sha256_matches": "que les données sont vraies (un CSV faux mais inchangé a la même empreinte)",
    "input_matches_provenance": "que l'extraction elle-même était correcte",
    "model_matches_metrics": "que le modèle est bon",
    "metrics_valid": "que les scores sont bons (seulement qu'ils sont des nombres possibles)",
    "temporal_split": "l'absence de fuite par les variables elles-mêmes (voir docs/disponibilite_variables.md)",
    "validation_rows": "un échantillon suffisant pour les événements rares (Kp >= 4 : ~ 21 % à 24 h)",
    "convergence": "que le minimum atteint est le meilleur modèle possible",
    "test_untouched": "que le test n'a jamais été regardé hors de ce script",
    "beats_frequency_reference": "que le modèle bat une référence exigeante (persistance du Kp)",
    "business_rules": "que toutes les erreurs possibles sont couvertes (4 règles seulement)",
}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _provenance(args):
    return args.provenance or str(Path(args.input).with_name(tc.PROVENANCE_NAME))


def child_env():
    """Processus fils en UTF-8 (sous Windows, la console n'est pas en UTF-8 par défaut)."""
    return {**os.environ, "PYTHONIOENCODING": "utf-8"}


def run_train(csv_path, out, provenance, *extra):
    """Lance l'entraînement dans un processus fils ; son code retour est distinct de celui de l'audit."""
    return subprocess.run([sys.executable, str(TRAIN), str(csv_path), "--provenance", str(provenance),
                           "--out", str(out), *extra], check=False, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=child_env())


def normalized_metrics(path):
    m = _json(path)
    return {k: v for k, v in m.items() if k not in VOLATILE}


# ------------------------------------------------------------------ audit
def audit(args):
    out = Path(args.outputs)
    m, mod = _json(out / "metrics.json"), _json(out / "model.json")
    prov = _json(_provenance(args))
    h, v = m["horizon_h"], m["modele"]["validation"]
    per = mod["periodes"]
    gap = timedelta(hours=h)
    split = datetime.fromisoformat(m["split_date"] + "T00:00:00+00:00")
    test = datetime.fromisoformat(m["test_date"] + "T00:00:00+00:00")
    try:
        tc.check_rules(args.input, tc.extraction_time(_provenance(args)))
        rules, rules_msg = True, "R1 à R4 respectées"
    except (tc.BusinessRuleError, ValueError, KeyError) as e:
        rules, rules_msg = False, str(e)
    checks = {
        "input_sha256_matches": m["sha256_input"] == sha(args.input),
        "input_matches_provenance": prov["fichier"]["sha256"] == sha(args.input),
        "model_matches_metrics": mod["cible"] == m["cible"] and mod["horizon_h"] == h and mod["seuil_alerte"] == m["seuil_alerte"],
        "metrics_valid": all(isinstance(v.get(k), (int, float)) and math.isfinite(v[k]) for k in ("pr_auc", "brier", "log_loss"))
                         and 0 <= v["pr_auc"] <= 1 and 0 <= v["brier"] <= 1 and v["log_loss"] >= 0,
        "temporal_split": (m["zone_exclusion_h"] == h
                           and datetime.fromisoformat(per["apprentissage"][1]) < split - gap
                           and datetime.fromisoformat(per["validation"][0]) >= split
                           and datetime.fromisoformat(per["validation"][1]) < test - gap),
        "validation_rows": m["validation_rows"] >= MIN_VALIDATION_ROWS,
        "convergence": m["convergence"]["historique"][-1]["norme_gradient"] < MAX_GRADIENT_NORM,
        "test_untouched": m["test_evalue"] is False and "test" not in m["modele"],
        "beats_frequency_reference": v["pr_auc"] > m["references"]["validation"]["frequence_historique"]["pr_auc"],
        "business_rules": rules,
    }
    report = {
        "commande": "audit", "input": args.input, "outputs": str(out),
        "sha256_input_mesure": sha(args.input), "sha256_input_enregistre": m["sha256_input"],
        "checks": checks, "tous_vrais": all(checks.values()),
        "details": {"regles_metier": rules_msg, "validation_rows": m["validation_rows"],
                    "norme_gradient_finale": m["convergence"]["historique"][-1]["norme_gradient"],
                    "pr_auc_v1": v["pr_auc"],
                    "pr_auc_frequence_historique": m["references"]["validation"]["frequence_historique"]["pr_auc"],
                    "periodes": per, "zone_exclusion_h": m["zone_exclusion_h"]},
        "ne_prouve_pas": NE_PROUVE_PAS,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["tous_vrais"] else 2


# ------------------------------------------------------------------ reproduce
def reproduce(args):
    runs = []
    for i in (1, 2):
        out = WORK / f"repro_{i}"
        shutil.rmtree(out, ignore_errors=True)
        p = run_train(args.input, out, _provenance(args))
        if p.returncode != 0:
            print(p.stderr, file=sys.stderr)
            print(json.dumps({"commande": "reproduce", "erreur": f"entraînement {i} : code {p.returncode}"}))
            return 1
        runs.append(out)
    a, b = runs
    report = {
        "commande": "reproduce", "input": args.input, "sha256_input": sha(args.input),
        "sha256_model": [sha(a / "model.json"), sha(b / "model.json")],
        "same_model": sha(a / "model.json") == sha(b / "model.json"),
        "same_metrics": normalized_metrics(a / "metrics.json") == normalized_metrics(b / "metrics.json"),
        "champs_ignores": list(VOLATILE),
        "pourquoi_ignores": "date d'exécution, durée et chemin du fichier changent à chaque fois sans rien dire du calcul",
        "metrics_octet_pour_octet": sha(a / "metrics.json") == sha(b / "metrics.json"),
        "ne_prouve_pas": "qu'un résultat reproductible est un bon résultat : un modèle médiocre se reproduit aussi bien",
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["same_model"] and report["same_metrics"] else 2


# ------------------------------------------------------------------ incident
def _copy_with(src, dst, change):
    with open(src, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields, rows = reader.fieldnames, list(reader)
    note = change(rows)
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return note


def _r1(rows):
    rows[0]["kp"] = "9.0"                    # dans les bornes [0, 9], mais > kp_max_24h
    return f"ligne 2 : kp = 9.0 alors que kp_max_24h = {rows[0]['kp_max_24h']}"


def _r2(rows):
    last = rows[-1]
    last["aurora_kp4_48h"] = "0"             # cible remplie alors que sa fenêtre n'était pas finie
    return f"dernière ligne ({last['time_utc']}) : aurora_kp4_48h = 0 au lieu de vide"


def _r3(rows):
    i = next(i for i, r in enumerate(rows) if r["aurora_kp4_6h"] == "1")
    rows[i]["aurora_kp4_24h"] = "0"
    return f"ligne {i + 2} ({rows[i]['time_utc']}) : 6 h = 1 mais 24 h mis à 0"


SCENARIOS = {"R1_kp_superieur_au_max_24h": _r1, "R2_cible_connue_trop_tot": _r2, "R3_cibles_non_emboitees": _r3}


def incident(args):
    WORK.mkdir(exist_ok=True)
    before = sha(args.input)
    ok, lines = True, []
    for name, change in SCENARIOS.items():
        copy, out = WORK / f"incident_{name}.csv", WORK / f"out_incident_{name}"
        shutil.rmtree(out, ignore_errors=True)
        note = _copy_with(args.input, copy, change)
        p = run_train(copy, out, _provenance(args))
        rejected = p.returncode != 0 and not out.exists()
        ok &= rejected
        lines += [f"== Incident {name}", f"Modification (sur une copie) : {note}",
                  f"Copie : {copy}  sha256 {sha(copy)}",
                  f"Code retour du sous-processus d'entraînement : {p.returncode}",
                  f"stderr : {p.stderr.strip().splitlines()[-1] if p.stderr.strip() else '(vide)'}",
                  f"Dossier de sortie créé : {out.exists()}",
                  "Incident correctement rejeté" if rejected else "ERREUR : incident NON détecté", ""]
    after = sha(args.input)
    lines += [f"Source {args.input} inchangée : {before == after} (sha256 {after})",
              ("Code retour de CE test : 0 si les 3 incidents ont été rejetés (le scénario a réussi), "
              "alors que chaque entraînement a, lui, échoué (code 1).")]
    print("\n".join(lines))
    return 0 if ok and before == after else 1


# ------------------------------------------------------------------ restore
def restore(args):
    prov = _json(_provenance(args))
    src_ok = sha(args.input) == prov["fichier"]["sha256"]
    lines = [f"Source fiable : {args.input}, sha256 conforme à la provenance : {src_ok}"]
    if not src_ok:
        print("\n".join([*lines, "RESTAURATION IMPOSSIBLE : la source ne correspond plus à la provenance."]))
        return 1
    p = run_train(args.input, args.outputs, _provenance(args))
    lines.append(f"Ré-entraînement : code retour {p.returncode}")
    if p.returncode != 0:
        print("\n".join([*lines, p.stderr]))
        return 1
    ref = Path(args.preuves)
    same_model = sha(Path(args.outputs) / "model.json") == sha(ref / "model_avant.json")
    same_metrics = normalized_metrics(Path(args.outputs) / "metrics.json") == normalized_metrics(ref / "metrics_avant.json")
    lines += [f"model.json identique à {ref / 'model_avant.json'} : {same_model}",
              f"metrics.json identique à {ref / 'metrics_avant.json'} (hors {', '.join(VOLATILE)}) : {same_metrics}",
              "Restauration réussie" if same_model and same_metrics else "RESTAURATION INCOMPLÈTE"]
    print("\n".join(lines))
    return 0 if same_model and same_metrics else 2


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("commande", choices=("audit", "reproduce", "incident", "restore"))
    ap.add_argument("--input", default="tp4a/data/auroracast_kp.csv")
    ap.add_argument("--provenance", default=None, help="par défaut : à côté du CSV")
    ap.add_argument("--outputs", default="outputs")
    ap.add_argument("--preuves", default="preuves_tp4b")
    args = ap.parse_args(argv)
    if args.provenance is None and not Path(_provenance(args)).exists():
        args.provenance = "tp4a/data/" + tc.PROVENANCE_NAME
    return {"audit": audit, "reproduce": reproduce, "incident": incident, "restore": restore}[args.commande](args)


if __name__ == "__main__":
    sys.exit(main())
