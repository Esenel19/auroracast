"""Prévision des prochaines 48 h par lieu, avec le code couleur, pour l'interface web.

    python -m auroracast.app.predict --out site              # DATABASE_URL lu dans .env
    python -m auroracast.app.predict --now 2026-10-29T09:00Z  # rejouer une date passée

Pour chaque lieu et chaque heure, trois conditions doivent être réunies :

  activité  probabilité de Kp >= 4 (modèles 6, 24, 48 h)   forte / possible / faible
            chaque heure prend le plus court horizon qui la couvre : h+0 à h+5 → 6 h,
            h+6 à h+23 → 24 h, h+24 à h+47 → 48 h
  ciel noir hauteur du Soleil <= -12° (astronomy)          oui / non
  ciel      nébulosité et brouillard prévus (MET Norway)    dégagé / partiel / couvert

  vert   = activité forte  ET ciel noir ET dégagé           conditions favorables
  rouge  = activité faible OU pas noir  OU couvert          conditions défavorables
  orange = tous les autres cas                              conditions incertaines

Chaque horizon porte un état de fraîcheur (DATA_OK, DATA_INCOMPLETE, DATA_STALE,
PREDICTION_UNAVAILABLE, voir freshness.py), sa version de modèle et ses avertissements. Un modèle
absent ou illisible rend SON horizon indisponible sans bloquer les autres ; les heures qu'il
couvrait prennent l'horizon disponible le plus proche, ou une activité « inconnue » (jamais verte).

Écrit forecast.json, lu par la page web/index.html et par l'API (/api/previsions).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import joblib
import pandas as pd

from auroracast.app import freshness as fr
from auroracast.model.train import (
    FEATURES,
    HORIZONS,
    SelectColumns,  # noqa: F401 — compat : modèles picklés sous __main__ (train.py lancé en -m)
    model_file,
)

HOURS = 48
DARK_SUN_ALT = -12.0            # fin du crépuscule nautique : le ciel est assez noir
CLEAR_MAX, COVERED_MIN = 40.0, 80.0   # nébulosité totale (%)
FOG_COVERED = 50.0              # brouillard (%) : ciel bouché
SOURCES = [
    "Kp : GFZ Potsdam (CC BY 4.0) et NOAA SWPC",
    "Vent solaire : NASA OMNIWeb et NOAA SWPC",
    "Prévisions météo : MET Norway (CC BY 4.0)",
    "Position du Soleil et de la Lune : calcul PyEphem",
]


# ------------------------------------------------------------------------- règles
def activity(p: float, threshold: float) -> str:
    if p >= threshold:
        return "forte"
    return "possible" if p >= threshold / 2 else "faible"


def sky(cloud: float | None, fog: float | None) -> str:
    if cloud is None or pd.isna(cloud):
        return "inconnu"
    if cloud >= COVERED_MIN or (fog is not None and not pd.isna(fog) and fog >= FOG_COVERED):
        return "couvert"
    return "degage" if cloud < CLEAR_MAX else "partiel"


def color(act: str, dark: bool, sky_state: str) -> str:
    if act == "faible" or not dark or sky_state == "couvert":
        return "rouge"
    if act == "forte" and sky_state == "degage":
        return "vert"
    return "orange"


COLOR_RANK = {"rouge": 0, "orange": 1, "vert": 2}


def horizon_for(hour_ahead: int, available) -> int | None:
    """Plus court horizon disponible qui couvre l'heure (0 = l'heure en cours) ; None si aucun."""
    if not available:
        return None
    covering = [h for h in sorted(available) if hour_ahead < h]
    return covering[0] if covering else max(available)


UNKNOWN_ACTIVITY = {"horizon_h": None, "niveau": "inconnue"}


# ------------------------------------------------------------------------- données
def _query(conn, sql: str, params=None) -> pd.DataFrame:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


def read_inputs(database_url: str, now: datetime) -> dict:
    import psycopg

    end = now + timedelta(hours=HOURS)
    with psycopg.connect(database_url) as conn:
        conn.execute("SET TIME ZONE 'UTC'")
        latest = _query(conn, f"SELECT time_utc, {', '.join(FEATURES)} FROM v_training_kp "
                              "WHERE time_utc + INTERVAL '3 hours' <= %s ORDER BY time_utc DESC LIMIT 1", (now,))
        locations = _query(conn, "SELECT location_id, code, name, lat, lon FROM dim_location ORDER BY lat DESC")
        astro = _query(conn, "SELECT location_id, time_utc, sun_alt_deg, night_phase, moon_alt_deg, moon_illum_pct "
                             "FROM fact_astronomy WHERE time_utc >= %s AND time_utc < %s", (now, end))
        weather = _query(conn, """
            SELECT DISTINCT ON (location_id, target_time) location_id, target_time AS time_utc, issued_at,
                   cloud_cover_pct, cloud_low_pct, fog_pct, temp_c, wind_speed_ms, symbol_code
            FROM fact_weather_forecast
            WHERE target_time >= %s AND target_time < %s AND issued_at <= %s
            ORDER BY location_id, target_time, issued_at DESC""", (now, end, now))
        kp_fc = _query(conn, """
            SELECT DISTINCT ON (target_time) target_time AS time_utc, kp, noaa_scale
            FROM fact_kp_forecast WHERE target_time >= %s - INTERVAL '3 hours' AND target_time < %s
              AND issued_at <= %s ORDER BY target_time, issued_at DESC""", (now, end, now))
    return {"latest": latest, "locations": locations, "astro": astro, "weather": weather, "kp_fc": kp_fc}


# ------------------------------------------------------------------------- prévision
def _num(v, nd=1):
    return None if v is None or pd.isna(v) else round(float(v), nd)


def _utc(ts) -> str:
    return pd.Timestamp(ts).tz_convert("UTC").isoformat().replace("+00:00", "Z")


def horizon_block(h: int, now: datetime, x: pd.DataFrame | None, emitted, bundle: dict | None,
                  info: dict | None = None, load_error: str | None = None) -> dict:
    """Prévision d'UN horizon avec son état ; une erreur ici n'atteint jamais les autres horizons."""
    info = info or {}
    p, error = None, load_error
    if bundle is not None and x is not None:
        try:
            p = float(bundle["model"].predict_proba(x)[0, 1])
            if not 0 <= p <= 1:
                raise ValueError(f"probabilité hors de [0, 1] : {p}")
        except Exception as e:  # noqa: BLE001 — voulu : toute panne d'un modèle reste confinée à son horizon (INC-014)
            p, error = None, f"{type(e).__name__} : {e}"
    absent = [] if x is None else fr.missing(x.iloc[0].to_dict())
    entrees = {"tranche_emise_utc": None if emitted is None else _utc(emitted), "variables_absentes": absent,
               "modele_disponible": p is not None, "erreur_modele": error,
               "modele_entraine_utc": info.get("entraine_utc"), "derive": info.get("derive")}
    return with_state(h, now, {
        "horizon_h": h, "probabilite_brute": None if p is None else round(p, 4),
        "seuil_alerte": None if bundle is None else float(bundle["threshold"]),
        "version": {"entraine_utc": info.get("entraine_utc"), "sha256_modele": info.get("sha256"),
                    "algorithme": info.get("algorithme")},
        "entrees": entrees})


def with_state(h: int, now: datetime, block: dict) -> dict:
    """(Re)calcule l'état à l'instant `now` : appelé à la génération, puis à chaque lecture par l'API."""
    e = block["entrees"]
    emitted = pd.Timestamp(e["tranche_emise_utc"]).to_pydatetime() if e["tranche_emise_utc"] else None
    trained = pd.Timestamp(e["modele_entraine_utc"]).to_pydatetime() if e.get("modele_entraine_utc") else None
    st = fr.assess(h, now, emitted, e["variables_absentes"], e["modele_disponible"], e.get("erreur_modele"),
                   trained, e.get("derive"))
    served = st["etat"] != fr.PREDICTION_UNAVAILABLE
    p, t = block["probabilite_brute"], block["seuil_alerte"]
    return {**block, "etat": st["etat"], "avertissements": st["avertissements"],
            "probabilite": p if served else None,
            "niveau": activity(p, t) if served else "inconnue",
            "alerte": (p >= t) if served else None,
            "fraicheur": {"emise_utc": e["tranche_emise_utc"], "age_donnees_h": st["age_donnees_h"],
                          "evaluee_utc": _utc(now)}}


def build_forecast(inputs: dict, bundles: dict, now: datetime, metrics: dict | None = None,
                   model_info: dict | None = None, load_errors: dict | None = None) -> dict:
    """bundles : {horizon_h: {"model", "threshold"}}, éventuellement partiel ou vide."""
    latest = inputs["latest"]
    model_info, load_errors = model_info or {}, load_errors or {}
    row = None if latest.empty else latest.iloc[[0]]
    x = None if row is None else row[FEATURES].apply(pd.to_numeric, errors="coerce").astype(float)
    emitted = None if row is None else pd.Timestamp(row["time_utc"].iloc[0]) + pd.Timedelta(hours=3)
    blocks = [horizon_block(h, now, x, emitted, bundles.get(h), model_info.get(h),
                            load_errors.get(h, None if h in bundles else "fichier du modèle absent"))
              for h in HORIZONS]
    acts = {b["horizon_h"]: b for b in blocks if b["probabilite"] is not None}

    kp_fc = inputs["kp_fc"].copy()
    kp_fc["time_utc"] = pd.to_datetime(kp_fc["time_utc"], utc=True)
    hours = pd.date_range(pd.Timestamp(now).floor("h"), periods=HOURS, freq="h")
    out_locations = []
    for loc in inputs["locations"].itertuples():
        a = inputs["astro"][inputs["astro"]["location_id"] == loc.location_id].copy()
        w = inputs["weather"][inputs["weather"]["location_id"] == loc.location_id].copy()
        for df in (a, w):
            df["time_utc"] = pd.to_datetime(df["time_utc"], utc=True)
        a, w = a.set_index("time_utc"), w.set_index("time_utc")
        rows = []
        for i, h in enumerate(hours):
            hz = horizon_for(i, acts)
            act = acts[hz] if hz is not None else UNKNOWN_ACTIVITY
            ar = a.loc[h] if h in a.index else None
            wr = w.loc[h] if h in w.index else None
            sun = None if ar is None else float(ar["sun_alt_deg"])
            dark = sun is not None and sun <= DARK_SUN_ALT
            cloud = None if wr is None else wr["cloud_cover_pct"]
            fog = None if wr is None else wr["fog_pct"]
            s = sky(cloud, fog)
            slot = kp_fc[(kp_fc["time_utc"] <= h) & (kp_fc["time_utc"] + pd.Timedelta(hours=3) > h)]
            rows.append({
                "time_utc": h.isoformat().replace("+00:00", "Z"),
                "couleur": color(act["niveau"], dark, s), "horizon_h": act["horizon_h"], "activite": act["niveau"],
                "ciel_noir": dark, "ciel": s,
                "soleil_deg": _num(sun), "phase": None if ar is None else ar["night_phase"],
                "nuages_pct": _num(cloud, 0), "nuages_bas_pct": None if wr is None else _num(wr["cloud_low_pct"], 0),
                "brouillard_pct": _num(fog, 0),
                "temp_c": None if wr is None else _num(wr["temp_c"]),
                "vent_ms": None if wr is None else _num(wr["wind_speed_ms"]),
                "lune_pct": None if ar is None else _num(ar["moon_illum_pct"], 0),
                "lune_haute": ar is not None and float(ar["moon_alt_deg"]) > 0,
                "kp_noaa": None if slot.empty else _num(slot.iloc[-1]["kp"], 2),
            })
        issued = None if w.empty else pd.Timestamp(w["issued_at"].max()).isoformat().replace("+00:00", "Z")
        summary = {}
        for span in (24, 48):
            part = rows[:span]
            best = max(part, key=lambda r: COLOR_RANK[r["couleur"]])
            summary[f"{span}h"] = {
                "couleur": best["couleur"],
                "meilleure_heure_utc": best["time_utc"] if best["couleur"] != "rouge" else None,
                "heures_noires": sum(r["ciel_noir"] for r in part),
                "heures_vertes": sum(r["couleur"] == "vert" for r in part),
                "heures_orange": sum(r["couleur"] == "orange" for r in part)}
        out_locations.append({
            "code": loc.code, "nom": loc.name, "lat": round(float(loc.lat), 4), "lon": round(float(loc.lon), 4),
            **summary["24h"], "resume": summary, "meteo_emise_utc": issued, "heures": rows,
        })

    def val(col, nd):
        return None if row is None else _num(row[col].iloc[0], nd)

    return {
        "genere_utc": now.isoformat().replace("+00:00", "Z"),
        "activite": {"horizons": blocks,
                     "kp_actuel": val("kp", 2), "kp_max_24h": val("kp_max_24h", 2),
                     "bz_nt": val("bz_mean_3h", 1), "vitesse_kms": val("speed_mean_6h", 0),
                     "tranche_kp_utc": None if row is None else _utc(row["time_utc"].iloc[0])},
        "regles": {"ciel_noir_soleil_deg": DARK_SUN_ALT, "degage_max_pct": CLEAR_MAX,
                   "couvert_min_pct": COVERED_MIN, "brouillard_couvert_pct": FOG_COVERED},
        "modele": metrics or {},
        "lieux": out_locations,
        "sources": SOURCES,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="site")
    parser.add_argument("--models", default="models")
    parser.add_argument("--now", default=None, help="date de référence UTC (par défaut : maintenant)")
    parser.add_argument("--database-url", default=None)
    args = parser.parse_args(argv)

    from dotenv import load_dotenv
    load_dotenv()
    url = args.database_url or os.environ.get("DATABASE_URL")
    if not url:
        parser.error("DATABASE_URL manquant (fichier .env ou --database-url)")
    now = (pd.Timestamp(args.now).tz_convert("UTC") if args.now else pd.Timestamp(datetime.now(UTC))).floor("h")
    now = now.to_pydatetime()

    models = Path(args.models)
    bundles, load_errors, info, metrics = {}, {}, {}, {}
    for h in HORIZONS:                                   # un fichier illisible ne bloque pas les autres
        f = models / model_file(h)
        if not f.exists():
            continue
        try:
            bundles[h] = joblib.load(f)
        except Exception as e:  # noqa: BLE001 — fichier illisible (version de scikit-learn, INC-014) : horizon seul
            load_errors[h] = f"{type(e).__name__} : {e}"
            continue
        info[h] = {"sha256": hashlib.sha256(f.read_bytes()).hexdigest()[:16]}
        mf = models / f"metrics_{h}h.json"
        if mf.exists():
            m = json.loads(mf.read_text(encoding="utf-8"))
            t = m["modele"]["test"]
            info[h].update({"entraine_utc": m.get("entraine_le"), "derive": m.get("derive_recente"),
                            "algorithme": m.get("reglage", {}).get("algorithme")})
            metrics[f"{h}h"] = {"entraine_utc": m.get("entraine_le"), "roc_auc_test": t["roc_auc"],
                                "precision_test": t["precision"], "rappel_test": t["rappel"]}
    data = build_forecast(read_inputs(url, now), bundles, now, metrics, info, load_errors)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "forecast.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    for a in data["activite"]["horizons"]:
        p = "—" if a["probabilite"] is None else f"{a['probabilite']:.0%}"
        print(f"Probabilité Kp >= 4 dans les {a['horizon_h']:2} h : {p} ({a['niveau']}, {a['etat']})"
              + "".join(f"\n    ! {w}" for w in a["avertissements"]))
    for loc in data["lieux"]:
        print(f"  {loc['nom']:10} {loc['couleur']:7} heures noires {loc['heures_noires']:2}  "
              f"vertes {loc['heures_vertes']:2}  orange {loc['heures_orange']:2}")
    if not any(a["probabilite"] is not None for a in data["activite"]["horizons"]):
        print("Aucun horizon disponible : forecast.json écrit en mode dégradé (activité inconnue).")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
