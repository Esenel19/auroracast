"""AuroraCast TP4B, étape 13 : les 9 scénarios d'incident demandés par le formateur.

Chaque scénario part d'une COPIE du CSV de référence (jamais modifié), change une seule chose,
lance le pipeline (train_cloud.py : 4 règles métier puis train_v1.py) dans un processus fils et
compare le résultat obtenu au résultat ATTENDU, écrit avant de lancer :

    REFUS                     le pipeline s'arrête (code 1), aucun fichier écrit
    ACCEPTÉ                   donnée valide : entraînement normal (code 0)
    ACCEPTÉ_AVEC_AVERTISSEMENT  entraînement normal, mais un avertissement est écrit sur stderr
    AUDIT_EN_ÉCHEC            les artefacts ont été modifiés après coup : l'audit renvoie 2

    python3 tp4b/scenarios.py                  # depuis la racine du dépôt, ~ 3 min
    python3 tp4b/scenarios.py --seulement 7    # un seul scénario

Code retour : 0 si les 9 résultats obtenus sont les résultats attendus, 1 sinon.
"""

import argparse
import csv
import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_cloud as ac  # même dossier
import train_cloud as tc

tv = tc.tv
WORK = Path("tp4b_travail") / "scenarios"


# ------------------------------------------------------------------ modifications (sur une copie)
def _t(text):
    return datetime.fromisoformat(text)


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def doublon(fields, rows):
    rows.insert(101, dict(rows[100]))
    return f"ligne 102 recopiée juste après elle-même ({rows[100]['time_utc']})"


def date_incoherente(fields, rows):
    r = rows[100]
    r["issued_at"] = _iso(_t(r["time_utc"]) + timedelta(hours=6))
    return f"ligne 102 : issued_at = time_utc + 6 h ({r['issued_at']}) au lieu de + 3 h"


def variable_manquante(fields, rows):
    fields.remove("bz_mean_3h")
    for r in rows:
        r.pop("bz_mean_3h")
    return "colonne bz_mean_3h supprimée (une colonne absente n'est pas une valeur manquante)"


def valeur_non_finie(fields, rows):
    rows[100]["speed_mean_6h"] = "nan"
    return "ligne 102 : speed_mean_6h = nan"


GAP = (datetime(2015, 3, 10, tzinfo=UTC), datetime(2015, 3, 14, tzinfo=UTC))


def coupure_de_collecte(fields, rows):
    """Coupure SIMULÉE comme la vue la produirait : tranches retirées, et cibles dont la fenêtre
    tombe dans le trou rendues vides (la vue les met à NULL quand le compte de tranches est incomplet)."""
    removed = {_t(r["time_utc"]) for r in rows if GAP[0] <= _t(r["time_utc"]) < GAP[1]}
    rows[:] = [r for r in rows if _t(r["time_utc"]) not in removed]
    blanked = dict.fromkeys(tv.HORIZONS, 0)
    for r in rows:
        t = _t(r["time_utc"])
        for h in tv.HORIZONS:
            if any(t + timedelta(hours=k) in removed for k in range(3, h + 1, 3)) and r[f"aurora_kp4_{h}h"]:
                r[f"aurora_kp4_{h}h"] = ""
                blanked[h] += 1
    return (f"{len(removed)} tranches retirées du {_iso(GAP[0])} au {_iso(GAP[1])} (4 jours, trou non déclaré) ; "
            f"cibles devenues inconnues : " + ", ".join(f"{h} h = {n}" for h, n in blanked.items()))


def donnee_future(fields, rows):
    r = dict(rows[-1])
    t = datetime(2026, 12, 8, 15, tzinfo=UTC)
    r.update(time_utc=_iso(t), issued_at=_iso(t + timedelta(hours=3)),
             aurora_kp4_6h="", aurora_kp4_24h="", aurora_kp4_48h="")
    rows.append(r)
    return f"tranche ajoutée {r['time_utc']}, émise à {r['issued_at']}, après l'extraction (08/12 15:18 UTC)"


def mauvais_horizon(fields, rows):
    for r in rows:
        r["aurora_kp4_24h"] = r["aurora_kp4_48h"]
    return "colonne aurora_kp4_24h remplacée par la cible à 48 h (règles R1 à R3 toujours respectées)"


def modification_valide(fields, rows):
    r = rows[0]
    old = r["f107"]
    r["f107"] = "77.0" if old != "77.0" else "77.1"
    return {"ligne": 2, "time_utc": r["time_utc"], "colonne": "f107", "ancienne_valeur": old, "nouvelle_valeur": r["f107"]}


def _copy(src, dst, change):
    with open(src, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields, rows = list(reader.fieldnames), list(reader)
    note = change(fields, rows)
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return note


# id, nom, résultat attendu, modification (None : scénario sur les artefacts)
SCENARIOS = [
    (1, "doublon", "REFUS", doublon),
    (2, "date incohérente", "REFUS", date_incoherente),
    (3, "variable manquante", "REFUS", variable_manquante),
    (4, "valeur non finie", "REFUS", valeur_non_finie),
    (5, "coupure de collecte", "ACCEPTÉ_AVEC_AVERTISSEMENT", coupure_de_collecte),
    (6, "donnée future", "REFUS", donnee_future),
    (7, "mauvais horizon", "REFUS", mauvais_horizon),
    (8, "modification valide", "ACCEPTÉ", modification_valide),
    (9, "changement de seuil", "AUDIT_EN_ÉCHEC", None),
]


def _layer(stderr):
    if "(règle métier)" in stderr:
        return "règle métier " + stderr.split("(règle métier) : ")[1][:2]
    if "DONNÉES REFUSÉES" in stderr:
        return "contrôle technique (train_v1.py)"
    return ""


def _last_line(text, prefix):
    lines = [x for x in text.strip().splitlines() if x.startswith(prefix)]
    return lines[-1] if lines else ""


# ------------------------------------------------------------------ scénario 9 : seuil
def threshold_change(args, reference):
    """Un seuil d'alerte modifié À LA MAIN dans model.json, sans ré-entraîner ni re-mesurer."""
    out = WORK / "s9_seuil_modifie"
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(reference, out)
    model = json.loads((out / "model.json").read_text(encoding="utf-8"))
    old = model["seuil_alerte"]
    new = 0.5 if old != 0.5 else 0.6
    model["seuil_alerte"] = new
    (out / "model.json").write_text(json.dumps(model, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(HERE / "audit_cloud.py"), "audit", "--input", args.input,
                        "--outputs", str(out)], check=False, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=ac.child_env())
    report = json.loads(p.stdout) if p.stdout.strip().startswith("{") else {}

    # effet du seuil sur la validation : mêmes probabilités, autres alertes
    data, _ = tv.load(args.input, model["horizon_h"])
    _, valid, _ = tv.split(data, model["horizon_h"])
    w = [model["constante_w0"], *[model["poids"][c] for c in model["variables"]]]
    proba = [tv.predict(w, tv.vector(x, model["variables"], model["preparation"])) for _, x, _ in valid]
    y = [t for _, _, t in valid]
    effect = {}
    for label, s in (("seuil_choisi_sur_la_validation", old), ("seuil_modifie", new)):
        m = tv.metrics(y, proba, s)
        effect[label] = {k: m[k] for k in ("seuil", "vp", "fp", "fn", "precision", "rappel", "f1", "pr_auc", "brier")}
    return {
        "code_retour": p.returncode,
        "obtenu": "AUDIT_EN_ÉCHEC" if p.returncode == 2 else ("AUDIT_OK" if p.returncode == 0 else "ERREUR"),
        "detecte_par": "audit : " + ", ".join(k for k, v in report.get("checks", {}).items() if not v),
        "modification": f"model.json : seuil_alerte {old} -> {new}, sans ré-entraîner ni recalculer metrics.json",
        "effet_sur_la_validation": effect,
    }


# ------------------------------------------------------------------ exécution
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", default="tp4a/data/auroracast_kp.csv")
    ap.add_argument("--provenance", default="tp4a/data/" + tc.PROVENANCE_NAME)
    ap.add_argument("--seulement", type=int, default=None)
    ap.add_argument("--out", default="preuves_tp4b_scenarios")
    args = ap.parse_args(argv)

    WORK.mkdir(parents=True, exist_ok=True)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    before = ac.sha(args.input)
    reference = WORK / "reference"
    results = []
    for sid, name, expected, change in SCENARIOS:
        if args.seulement and sid != args.seulement:
            continue
        print(f"== Scénario {sid} : {name} (attendu : {expected})", flush=True)
        if change is None:
            if not (reference / "model.json").exists():
                p = ac.run_train(args.input, reference, args.provenance)
                if p.returncode != 0:
                    print(p.stderr, file=sys.stderr)
                    return 1
            r = threshold_change(args, reference)
            r.update(id=sid, scenario=name, attendu=expected)
        else:
            copy, run_out = WORK / f"s{sid}.csv", WORK / f"s{sid}_outputs"
            shutil.rmtree(run_out, ignore_errors=True)
            note = _copy(args.input, copy, change)
            p = ac.run_train(copy, run_out, args.provenance)
            warning = _last_line(p.stderr, "AVERTISSEMENT")
            if p.returncode != 0:
                got = "REFUS" if not run_out.exists() else "ÉCHEC_AVEC_FICHIERS"
            else:
                got = "ACCEPTÉ_AVEC_AVERTISSEMENT" if warning else "ACCEPTÉ"
            r = {"id": sid, "scenario": name, "attendu": expected, "obtenu": got,
                 "modification": note, "sha256_copie": ac.sha(copy), "code_retour": p.returncode,
                 "detecte_par": _layer(p.stderr) or ("avertissement de train_cloud.py" if warning else "—"),
                 "message": _last_line(p.stderr, "DONNÉES REFUSÉES") or warning or None,
                 "sortie_creee": run_out.exists()}
            if got.startswith("ACCEPTÉ"):
                m = json.loads((run_out / "metrics.json").read_text(encoding="utf-8"))
                r["validation"] = {k: m["modele"]["validation"][k] for k in ("pr_auc", "brier", "f1")}
                r["train_rows"], r["validation_rows"] = m["train_rows"], m["validation_rows"]
            if sid == 8:
                journal = {"date": datetime.now(UTC).isoformat(timespec="seconds"), "auteur": "étudiante (scénario 8)",
                           "fichier_source": args.input, "copie": str(copy), **note,
                           "motif": "correction d'une valeur F10.7 (exemple de modification légitime)",
                           "sha256_avant": before, "sha256_apres": r["sha256_copie"],
                           "regles_controlees": "techniques (train_v1.py) et métier R1 à R4 : toutes respectées"}
                (out / "journal_modifications.json").write_text(json.dumps([journal], indent=2, ensure_ascii=False) + "\n",
                                                                encoding="utf-8")
                r["modification"] = f"ligne 2, f107 {note['ancienne_valeur']} -> {note['nouvelle_valeur']} (journal écrit)"
        r["conforme"] = r["obtenu"] == r["attendu"]
        results.append(r)
        print(f"   obtenu : {r['obtenu']} (code {r['code_retour']}) — {r['detecte_par']}"
              f" — {'CONFORME' if r['conforme'] else 'NON CONFORME'}", flush=True)
        if r.get("message"):
            print(f"   {r['message']}", flush=True)

    after = ac.sha(args.input)
    summary = {"source": args.input, "sha256_source_avant": before, "sha256_source_apres": after,
               "source_inchangee": before == after, "scenarios": results,
               "tous_conformes": all(r["conforme"] for r in results) and before == after}
    (out / "scenarios.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = ["| # | Scénario | Attendu | Obtenu | Code | Détecté par | Conforme |", "| --- | --- | --- | --- | --- | --- | --- |"]
    lines += [f"| {r['id']} | {r['scenario']} | {r['attendu']} | {r['obtenu']} | {r['code_retour']} | {r['detecte_par']} | "
              f"{'oui' if r['conforme'] else 'NON'} |" for r in results]
    lines += ["", f"Source inchangée : {before == after} (sha256 {after})",
              f"Tous conformes : {summary['tous_conformes']}"]
    (out / "scenarios.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(["", *lines]))
    return 0 if summary["tous_conformes"] else 1


if __name__ == "__main__":
    sys.exit(main())
