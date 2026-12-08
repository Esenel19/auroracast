"""Analyse d'une coupure de collecte (étape 5 du retour TP3).

Reconstruit les tables Kp et vent solaire à partir d'une copie de la branche raw-data,
exactement comme le fait la transformation, puis mesure pour une période donnée :

  - les tranches de 3 h sans Kp et les heures sans vent solaire ;
  - les variables du modèle qui deviennent vides (fenêtres de la vue v_training_kp) ;
  - les cibles dont la fenêtre « 6, 24 ou 48 h suivantes » déborde de l'horizon annoncé,
    parce que la vue compte des LIGNES (ROWS) et non des heures : un trou de Kp décale
    la fenêtre au-delà de la coupure ;
  - les moyennes « 24 h » qui couvrent en réalité plus de 24 h pour la même raison.

Usage (depuis la racine du dépôt) :
    git archive origin/raw-data gfz omni noaa/kp_observed noaa/solar_wind_mag \
        noaa/solar_wind_plasma | tar -x -C /chemin/raw
    PYTHONPATH=src python azure/analyse_coupure.py /chemin/raw 2026-11-05T06:00Z 2026-11-16T06:00Z
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

HORIZONS = {"6h": 2, "24h": 8, "48h": 16}  # nombre de tranches de 3 h, comme la vue
WIND_FEATURES = {  # variable : (colonne horaire, largeur en heures, agrégat), comme la vue
    "bz_mean_3h": ("bz_gsm", 3, "mean"),
    "bz_min_6h": ("bz_gsm", 6, "min"),
    "bt_mean_3h": ("bt", 3, "mean"),
    "speed_mean_6h": ("speed", 6, "mean"),
    "density_mean_6h": ("density", 6, "mean"),
}


def missing_slots(times: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> list[pd.Timestamp]:
    """Tranches de 3 h attendues dans [start, end[ et absentes de la série."""
    have = set(times)
    return [t for t in pd.date_range(start, end, freq="3h", inclusive="left") if t not in have]


def horizon_overreach(times: pd.Series, n: int) -> pd.DataFrame:
    """Tranches dont les n lignes suivantes couvrent plus de n x 3 h (fenêtre ROWS)."""
    t = pd.Series(sorted(times)).reset_index(drop=True)
    reach = (t.shift(-n) - t).dt.total_seconds() / 3600
    bad = reach > n * 3
    return pd.DataFrame({"time": t[bad], "portee_h": reach[bad]})


def window_overreach(times: pd.Series, n: int = 8) -> pd.DataFrame:
    """Tranches dont la moyenne sur n lignes (la ligne courante et les n - 1 précédentes) couvre plus de n x 3 h."""
    t = pd.Series(sorted(times)).reset_index(drop=True)
    span = (t - t.shift(n - 1)).dt.total_seconds() / 3600 + 3
    bad = span > n * 3
    return pd.DataFrame({"time": t[bad], "portee_h": span[bad]})


def wind_features(wind: pd.DataFrame) -> pd.DataFrame:
    """Variables de vent solaire à chaque heure, avec les fenêtres RANGE de la vue."""
    w = wind.set_index("time").sort_index()
    return pd.DataFrame({name: getattr(w[col].rolling(f"{h}h"), agg)()
                         for name, (col, h, agg) in WIND_FEATURES.items()})


def _span(ts) -> dict:
    ts = list(ts)
    return {"nombre": len(ts),
            "du": ts[0].isoformat() if ts else None,
            "au": ts[-1].isoformat() if ts else None}


def analyse(raw: Path, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    from auroracast.transform import space_weather as sw

    kp, daily, _ = sw.kp_3h(raw)
    wind, meta_wind = sw.solar_wind_hourly(raw)
    slots = pd.date_range(start, end, freq="3h", inclusive="left")

    hours = wind[(wind["time"] >= start) & (wind["time"] < end)]
    no_bz = hours[hours["bz_gsm"].isna()]
    feats = wind_features(wind).reindex(slots + pd.Timedelta(hours=2))  # dernière heure de la tranche

    recent = kp[kp["time"] >= start - pd.Timedelta(days=30)]["time"]
    f107 = daily.dropna(subset=["f107_obs"])["date"].max()
    return {
        "periode": {"debut": start.isoformat(), "fin": end.isoformat(), "tranches_3h": len(slots)},
        "kp": {
            "tranches_absentes": _span(missing_slots(kp["time"], start, end)),
            "derniere_tranche_gfz": kp[kp["source"] == "gfz"]["time"].max().isoformat(),
        },
        "vent_solaire": {
            "heures": len(hours),
            "heures_sans_bz": _span(no_bz["time"]),
            "sources_des_heures_vides": no_bz["source"].value_counts().to_dict(),
            "derniere_heure_omni": meta_wind.get("omni_last_valid"),
        },
        "variables_vides_sur_les_tranches": {c: int(feats[c].isna().sum()) for c in feats},
        "f107_derniere_valeur": None if pd.isna(f107) else str(f107.date()),
        "cibles_hors_horizon": {
            h: {**_span(r["time"]), "portee_max_h": None if r.empty else float(r["portee_h"].max())}
            for h, n in HORIZONS.items() for r in [horizon_overreach(recent, n)]
        },
        "kp_mean_24h_plus_de_24h": (lambda r: {**_span(r["time"]),
                                               "portee_max_h": None if r.empty else float(r["portee_h"].max())}
                                    )(window_overreach(recent)),
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 3:
        print(__doc__)
        return 2
    raw, start, end = Path(argv[0]), pd.Timestamp(argv[1]), pd.Timestamp(argv[2])
    print(json.dumps(analyse(raw, start, end), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
