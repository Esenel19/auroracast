"""Export du jeu de données réel AuroraCast pour le TP4A (retour TP3, étape 8).

Lit la vue ``v_training_kp`` de l'entrepôt Neon, jusqu'à une date de coupure FIXE (pour que
l'export soit refaisable à l'identique), contrôle sa qualité, puis écrit :

    tp4a/data/auroracast_kp.csv              une ligne par tranche de 3 h, 12 variables, 3 cibles
    tp4a/data/auroracast_kp_provenance.json  requête, coupure, version du code, contrôles, SHA-256

L'adresse de la base est saisie de façon masquée (--saisir) ou lue dans .env ; elle n'est jamais écrite.

    python tp4a/export_dataset.py --coupure 2026-12-08 --saisir   # adresse Neon en saisie masquée
    python tp4a/export_dataset.py --verifier        # recontrôle le CSV existant, sans base

Code de sortie : 0 si tous les contrôles bloquants passent, 1 sinon (rien n'est écrit).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "tp4a" / "data"
CSV_NAME = "auroracast_kp.csv"
PROV_NAME = "auroracast_kp_provenance.json"
START = "2010-01-01"

FEATURES = ["kp", "kp_mean_24h", "kp_max_24h", "kp_max_24h_27d",
            "bz_mean_3h", "bz_min_6h", "bt_mean_3h", "speed_mean_6h", "density_mean_6h",
            "f107", "doy_sin", "doy_cos"]
TARGETS = ["aurora_kp4_6h", "aurora_kp4_24h", "aurora_kp4_48h"]
COLUMNS = ["time_utc", "issued_at", *FEATURES, *TARGETS]

# bornes physiques (contrôle bloquant) : unité, minimum, maximum
BOUNDS = {
    "kp": ("indice 0-9", 0, 9), "kp_mean_24h": ("indice 0-9", 0, 9), "kp_max_24h": ("indice 0-9", 0, 9),
    "kp_max_24h_27d": ("indice 0-9", 0, 9),
    "bz_mean_3h": ("nT", -100, 100), "bz_min_6h": ("nT", -100, 100), "bt_mean_3h": ("nT", 0, 100),
    "speed_mean_6h": ("km/s", 150, 2000), "density_mean_6h": ("particules/cm³", 0, 150),
    "f107": ("sfu", 50, 500), "doy_sin": ("sans unité", -1, 1), "doy_cos": ("sans unité", -1, 1),
}
QUERY = (f"SELECT {', '.join(COLUMNS)} FROM v_training_kp "
         "WHERE time_utc >= %s AND time_utc < %s ORDER BY time_utc")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def git_commit() -> str | None:
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _iso(v) -> str:
    return v.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, datetime):
        return _iso(v)
    return repr(round(float(v), 6))


def read_view(database_url: str, cutoff: str) -> tuple[list[list[str]], str]:
    """Lignes de la vue (en texte, prêtes pour le CSV) et définition SQL de la vue."""
    import psycopg

    with psycopg.connect(database_url) as conn:
        conn.execute("SET TIME ZONE 'UTC'")
        viewdef = conn.execute("SELECT pg_get_viewdef('v_training_kp'::regclass, true)").fetchone()[0]
        rows = conn.execute(QUERY, (START, cutoff)).fetchall()
    return [[_cell(v) for v in r] for r in rows], viewdef


def check(rows: list[list[str]], cutoff: str) -> dict:
    """Contrôles de qualité. « bloquant » : l'export est refusé si l'un d'eux échoue."""
    idx = {c: i for i, c in enumerate(COLUMNS)}
    times = [r[0] for r in rows]
    parsed = [datetime.fromisoformat(t.replace("Z", "+00:00")) for t in times]
    steps = [(b - a).total_seconds() / 3600 for a, b in zip(parsed, parsed[1:], strict=False)]
    holes = [(times[i], times[i + 1], s) for i, s in enumerate(steps) if s != 3]

    out_of_bounds, not_finite, missing = {}, {}, {}
    for c in FEATURES:
        _, lo, hi = BOUNDS[c]
        vals = [r[idx[c]] for r in rows]
        missing[c] = sum(v == "" for v in vals)
        nums = [float(v) for v in vals if v != ""]
        not_finite[c] = sum(not math.isfinite(x) for x in nums)
        out_of_bounds[c] = sum(math.isfinite(x) and not lo <= x <= hi for x in nums)

    targets = {}
    for t in TARGETS:
        vals = [r[idx[t]] for r in rows]
        known = [v for v in vals if v != ""]
        targets[t] = {"connues": len(known), "inconnues": len(vals) - len(known),
                      "positifs": known.count("1"),
                      "taux_positifs": round(known.count("1") / len(known), 4) if known else None,
                      "valeurs_invalides": sum(v not in ("", "0", "1") for v in vals)}

    issued_ok = all(
        datetime.fromisoformat(r[1].replace("Z", "+00:00")) - p == timedelta(hours=3)
        for r, p in zip(rows, parsed, strict=True))
    last = parsed[-1] if parsed else None
    bloquants = {
        "au_moins_30_lignes_et_10_dates": len(rows) >= 30 and len({t[:10] for t in times}) >= 10,
        "aucun_doublon_time_utc": len(set(times)) == len(times),
        "ordre_chronologique": times == sorted(times),
        "tranches_alignees_sur_3h": all(p.hour % 3 == 0 and p.minute == 0 and p.second == 0 for p in parsed),
        "issued_at_egal_time_utc_plus_3h": issued_ok,
        "aucune_valeur_non_finie": sum(not_finite.values()) == 0,
        "aucune_valeur_hors_bornes": sum(out_of_bounds.values()) == 0,
        "cibles_0_1_ou_vides": all(v["valeurs_invalides"] == 0 for v in targets.values()),
        "rien_apres_la_coupure": last is None or _iso(last) < cutoff,
    }
    return {
        "lignes": len(rows),
        "premiere_tranche": times[0] if times else None,
        "derniere_tranche": times[-1] if times else None,
        "trous_de_la_serie": {"nombre": len(holes), "tranches_manquantes": int(sum(s / 3 - 1 for _, _, s in holes)),
                              "plus_long_h": max((s for _, _, s in holes), default=0),
                              "exemples": [{"apres": a, "avant": b, "ecart_h": s}
                                           for a, b, s in sorted(holes, key=lambda h: -h[2])[:5]]},
        "valeurs_manquantes_par_variable": missing,
        "valeurs_non_finies": not_finite,
        "valeurs_hors_bornes": out_of_bounds,
        "cibles": targets,
        "controles_bloquants": bloquants,
        "tous_les_controles_passent": all(bloquants.values()),
    }


def write_csv(rows: list[list[str]], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(COLUMNS)
        w.writerows(rows)


def read_csv(path: Path) -> list[list[str]]:
    with path.open(newline="", encoding="utf-8") as f:
        r = csv.reader(f)
        header = next(r)
        if header != COLUMNS:
            raise ValueError(f"colonnes inattendues : {header}")
        return list(r)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--coupure", help="date de coupure exclue, AAAA-MM-JJ (UTC)")
    p.add_argument("--out", default=str(OUT_DIR))
    p.add_argument("--verifier", action="store_true", help="recontrôler le CSV existant sans base")
    p.add_argument("--saisir", action="store_true",
                   help="demander l'adresse de la base en saisie masquée (au lieu de .env)")
    args = p.parse_args(argv)
    out = Path(args.out)
    csv_path, prov_path = out / CSV_NAME, out / PROV_NAME

    if args.verifier:
        if not (csv_path.exists() and prov_path.exists()):
            print(f"Rien à vérifier : {csv_path} ou {prov_path.name} absent (l'export n'a pas encore réussi).",
                  file=sys.stderr)
            return 1
        prov = json.loads(prov_path.read_text(encoding="utf-8"))
        rows = read_csv(csv_path)
        report = check(rows, prov["coupure_exclue"])
        same = sha256(csv_path) == prov["fichier"]["sha256"]
        print(json.dumps({"sha256_identique": same, **report["controles_bloquants"]}, indent=2, ensure_ascii=False))
        return 0 if same and report["tous_les_controles_passent"] else 1

    if not args.coupure:
        p.error("--coupure est obligatoire pour un export (date fixe, refaisable)")
    cutoff = f"{args.coupure}T00:00:00Z"
    if args.saisir:
        import getpass
        url = getpass.getpass("Adresse de la base Neon (saisie masquée) : ").strip()
    else:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
        url = os.environ.get("DATABASE_URL")
    if not url:
        p.error("adresse de la base manquante (--saisir, ou DATABASE_URL dans .env)")

    rows, viewdef = read_view(url, cutoff)
    report = check(rows, cutoff)
    # la vue de la base doit être celle du dépôt : fenêtres en heures (problème E corrigé)
    report["controles_bloquants"]["vue_a_jour_fenetres_en_heures"] = "RANGE BETWEEN" in viewdef and "ROWS BETWEEN" not in viewdef
    report["tous_les_controles_passent"] = all(report["controles_bloquants"].values())
    if not report["tous_les_controles_passent"]:
        failed = [k for k, v in report["controles_bloquants"].items() if not v]
        print(json.dumps(report, indent=2, ensure_ascii=False))
        print(f"EXPORT REFUSÉ : contrôles en échec {failed}. Rien n'est écrit.", file=sys.stderr)
        return 1

    out.mkdir(parents=True, exist_ok=True)
    write_csv(rows, csv_path)
    schema = ROOT / "sql" / "schema.sql"
    prov = {
        "jeu": "AuroraCast — Kp >= 4 au moins une fois dans les 6, 24 ou 48 h (potentiel d'aurore)",
        "extrait_le": _iso(datetime.now(UTC)),
        "source": {"base": "entrepôt PostgreSQL Neon du projet (adresse non publiée)", "vue": "v_training_kp",
                   "requete": QUERY.replace("%s", "{}").format(f"'{START}'", f"'{cutoff}'"),
                   "sha256_definition_vue": hashlib.sha256(viewdef.encode()).hexdigest()},
        "coupure_exclue": cutoff,
        "code": {"commit_git": git_commit(), "sha256_sql_schema": sha256(schema) if schema.exists() else None},
        "donnees_amont": {
            "kp": "GFZ Potsdam (CC BY 4.0), complété par NOAA SWPC (domaine public) pour les jours récents",
            "vent_solaire": "OMNIWeb NASA/GSFC, complété par NOAA SWPC RTSW",
            "f107": "GFZ Potsdam (CC BY 4.0)",
        },
        "granularite": "une ligne par tranche de 3 h (time_utc = début de tranche, UTC) ; "
                       "prévision émise à issued_at = time_utc + 3 h",
        "colonnes": {
            "time_utc": "début de la tranche de 3 h (ISO 8601, UTC)",
            "issued_at": "instant d'émission de la prévision (fin de la tranche)",
            **{c: f"{BOUNDS[c][0]} ; connue à issued_at (voir docs/disponibilite_variables.md)" for c in FEATURES},
            **{t: f"1 si Kp >= 4 au moins une fois dans les {t.split('_')[-1]} après issued_at, 0 sinon, "
                  "vide si la fenêtre n'est pas entièrement connue" for t in TARGETS},
        },
        "controles": report,
        "fichier": {"nom": CSV_NAME, "octets": csv_path.stat().st_size, "sha256": sha256(csv_path)},
        "limites": ["Le Kp historique est le Kp définitif du GFZ, alors que le temps réel utilise le Kp estimé "
                    "NOAA (écart mesuré : docs/disponibilite_variables.md).",
                    "Le vent solaire historique est OMNI (retraité), le temps réel est RTSW.",
                    "Aucune vérité terrain sur les aurores observées : la cible est un potentiel géomagnétique.",
                    "SHA-256 prouve l'identité du fichier, pas l'exactitude des données."],
    }
    prov_path.write_text(json.dumps(prov, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"lignes": report["lignes"], "sha256": prov["fichier"]["sha256"],
                      "fichier": str(csv_path.relative_to(ROOT))}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
