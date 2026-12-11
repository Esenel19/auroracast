"""Étape 18 : répétition locale de la chaîne de prévision réelle (src/auroracast) sur le CSV exporté.

1. entraîne les 3 forêts de production (config.json, seuils figés) comme train.py, et mesure la dérive récente ;
2. écrit les modèles dans un dossier temporaire, puis rejoue `predict` avec la dernière tranche réelle ;
3. joue les incidents : collecte arrêtée, vent solaire absent, Kp absent, modèle 24 h absent,
   fichier 48 h corrompu, aucun modèle ; et l'API qui relit une prévision vieillissante.
Aucun accès à Neon ni à Azure : lieux, astronomie et météo sont vides (seule l'activité est testée ici).

    python tp8/repetition.py
"""

import json
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auroracast.app import freshness as fr
from auroracast.app import predict as ap
from auroracast.model import train as tm

HERE = Path(__file__).resolve().parent


def load_csv():
    df = pd.read_csv(ROOT / "tp4a" / "data" / "auroracast_kp.csv")
    df["time_utc"] = pd.to_datetime(df["time_utc"], utc=True)
    df = df.set_index("time_utc")
    for c in tm.FEATURES:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    for h in tm.HORIZONS:
        t = tm.target(h)
        df[t] = df[t].map(lambda v: None if pd.isna(v) else bool(int(v))).astype(object)
    return df


def empty_inputs(latest):
    cols = {"locations": ["location_id", "code", "name", "lat", "lon"],
            "astro": ["location_id", "time_utc", "sun_alt_deg", "night_phase", "moon_alt_deg", "moon_illum_pct"],
            "weather": ["location_id", "time_utc", "issued_at", "cloud_cover_pct", "cloud_low_pct", "fog_pct",
                        "temp_c", "wind_speed_ms", "symbol_code"],
            "kp_fc": ["time_utc", "kp", "noaa_scale"]}
    return {"latest": latest, **{k: pd.DataFrame(columns=v) for k, v in cols.items()}}


def load_models(folder):
    """Comme predict.main : chargement horizon par horizon, une erreur reste confinée."""
    bundles, errors = {}, {}
    for h in tm.HORIZONS:
        f = folder / tm.model_file(h)
        if not f.exists():
            continue
        try:
            bundles[h] = joblib.load(f)
        except Exception as e:  # noqa: BLE001 — même règle que predict.main
            errors[h] = f"{type(e).__name__} : {e}"
    return bundles, errors


def summary(data):
    return {b["horizon_h"]: {"etat": b["etat"], "probabilite": b["probabilite"], "niveau": b["niveau"],
                             "avertissements": b["avertissements"]} for b in data["activite"]["horizons"]}


def main():
    df = load_csv()
    info, out = {}, {"entrainement": {}, "scenarios": {}}
    tmp = Path(tempfile.mkdtemp(prefix="auroracast_tp8_"))
    for h in tm.HORIZONS:
        model, res = tm.train(df, h)
        joblib.dump({"model": model, "features": tm.FEATURES, "threshold": res["seuil_alerte"], "horizon_h": h},
                    tmp / tm.model_file(h), compress=3)
        info[h] = {"entraine_utc": "2026-12-11T10:13:00+00:00", "sha256": "repetition",
                   "algorithme": res["reglage"]["algorithme"], "derive": res["derive_recente"]}
        out["entrainement"][h] = {"algorithme": res["reglage"]["algorithme"], "seuil": res["seuil_alerte"],
                                  "seuil_origine": res["seuil_origine"], "derive_recente": res["derive_recente"]}
        print(h, out["entrainement"][h], flush=True)

    last = df.iloc[[-1]].reset_index()[["time_utc", *tm.FEATURES]]
    emitted = last["time_utc"].iloc[0] + pd.Timedelta(hours=3)
    now = emitted.to_pydatetime() + timedelta(hours=1)
    bundles, errors = load_models(tmp)

    def run(name, latest=last, b=bundles, err=errors, when=now):
        data = ap.build_forecast(empty_inputs(latest), b, when, model_info=info, load_errors=err)
        out["scenarios"][name] = summary(data)
        print(f"\n== {name}")
        for h, s in out["scenarios"][name].items():
            p = "—" if s["probabilite"] is None else f"{s['probabilite']:.2f}"
            print(f"  {h:>2} h  {s['etat']:<23} p = {p:<5} {s['niveau']:<9} " + " | ".join(s["avertissements"]))
        return data

    ok = run("1. nominal (dernière tranche réelle, lue 1 h après émission)")
    run("2. collecte arrêtée depuis 8 h", when=now + timedelta(hours=7))
    run("3. collecte arrêtée depuis 30 h", when=now + timedelta(hours=29))
    run("4. vent solaire absent (coupure RTSW)", latest=last.assign(bz_mean_3h=None, bz_min_6h=None, bt_mean_3h=None,
                                                                     speed_mean_6h=None, density_mean_6h=None))
    run("5. Kp absent", latest=last.assign(kp=None))
    run("6. modèle 24 h absent", b={h: v for h, v in bundles.items() if h != 24}, err={})
    (tmp / tm.model_file(48)).write_bytes(b"fichier tronque")
    b2, e2 = load_models(tmp)
    run("7. fichier du modèle 48 h corrompu", b=b2, err=e2)
    run("8. aucun modèle", b={}, err={h: "dossier models vide" for h in tm.HORIZONS})

    # API : la même prévision nominale relue plus tard
    site = tmp / "site"
    site.mkdir()
    (site / "forecast.json").write_text(json.dumps(ok, ensure_ascii=False), encoding="utf-8")
    import os
    os.environ.pop("AZURE_STORAGE_ACCOUNT", None)
    os.environ["AURORACAST_SITE_DIR"] = str(site)
    from auroracast.api import main as api
    out["api_relecture"] = {}
    for hours in (0, 5, 8, 30, 50):
        api._cache.clear()
        blocks = api.forecasts(now + timedelta(hours=hours))
        out["api_relecture"][f"+{hours} h"] = {b["horizon_h"]: b["etat"] for b in blocks}
        print(f"API relue {hours:>2} h plus tard : " + ", ".join(f"{b['horizon_h']} h {b['etat']}" for b in blocks))
    out["etats_possibles"] = list(fr.SEVERITY)
    (HERE / "repetition.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str) + "\n",
                                          encoding="utf-8")


if __name__ == "__main__":
    main()
