"""Disponibilité réelle des données (retour TP3, étape 7, problème C).

Mesure, sur les fichiers bruts archivés (branche raw-data) et sur une collecte GFZ récente :

  1. le délai de publication de chaque source : à l'instant de collecte, quelle est la donnée
     la plus récente disponible ?
  2. les révisions du Kp NOAA : une tranche change-t-elle de valeur d'une collecte à l'autre ?
  3. l'écart entre le Kp disponible en temps réel (NOAA, estimé) et le Kp utilisé pour
     l'apprentissage (GFZ, provisoire puis définitif) : erreur moyenne et accord sur Kp >= 4.

Usage (depuis la racine du dépôt) :
    git archive origin/raw-data gfz omni noaa/kp_observed noaa/solar_wind_mag \
        noaa/solar_wind_plasma | tar -x -C /chemin/raw
    python -m auroracast.collect.gfz --out /chemin/frais        # Kp GFZ à jour
    PYTHONPATH=src python scripts/mesure_disponibilite.py /chemin/raw /chemin/frais
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

KP_EVENT = 4.0


def _q(s: pd.Series) -> dict:
    """Médiane et quantiles d'une série de durées en heures."""
    s = s.dropna()
    if s.empty:
        return {"n": 0}
    return {"n": int(len(s)), "min_h": round(float(s.min()), 2), "mediane_h": round(float(s.median()), 2),
            "p90_h": round(float(s.quantile(0.9)), 2), "max_h": round(float(s.max()), 2)}


def noaa_kp_collections(raw: Path) -> pd.DataFrame:
    """Toutes les valeurs de Kp NOAA, collecte par collecte : (collecte, tranche, kp)."""
    from auroracast.transform.common import collected_at
    from auroracast.transform.space_weather import _noaa_json

    rows = []
    for path, data in _noaa_json(raw, "kp_observed"):
        at = collected_at(path)
        rows += [(at, pd.Timestamp(r["time_tag"]).tz_localize("UTC"), float(r["Kp"]))
                 for r in data if isinstance(r, dict) and "time_tag" in r and r.get("Kp") is not None]
    return pd.DataFrame(rows, columns=["collecte", "tranche", "kp"])


def kp_delay(coll: pd.DataFrame) -> dict:
    """Âge de la dernière tranche disponible à chaque collecte (heures après la FIN de la tranche),
    et retard de première apparition de chaque tranche."""
    last = coll.groupby("collecte")["tranche"].max()
    age = (pd.Series(last.index, index=last.index) - (last + pd.Timedelta(hours=3))).dt.total_seconds() / 3600
    first = coll.groupby("tranche")["collecte"].min()
    # seulement les tranches nées pendant l'archivage (la première collecte voit 7 jours d'un coup)
    first = first[first.index > coll["collecte"].min()]
    appear = (first - (first.index + pd.Timedelta(hours=3))).dt.total_seconds() / 3600
    return {"age_derniere_tranche_a_la_collecte": _q(age),
            "premiere_apparition_apres_fin_de_tranche": _q(appear)}


def kp_revisions(coll: pd.DataFrame) -> dict:
    """Part des tranches dont la valeur NOAA change entre la première et la dernière collecte."""
    g = coll.sort_values("collecte").groupby("tranche")["kp"]
    first, last, n = g.first(), g.last(), g.size()
    seen = n[n > 1].index
    changed = (first[seen] != last[seen])
    crossed = ((first[seen] >= KP_EVENT) != (last[seen] >= KP_EVENT))
    return {"tranches_vues_plusieurs_fois": int(len(seen)), "valeur_modifiee": int(changed.sum()),
            "part_modifiee": round(float(changed.mean()), 3) if len(seen) else None,
            "franchit_le_seuil_4": int(crossed.sum()),
            "ecart_absolu_max": round(float((last[seen] - first[seen]).abs().max()), 2) if len(seen) else None}


def rtsw_delay(raw: Path) -> dict:
    """Âge de la dernière minute de vent solaire à chaque collecte (en heures)."""
    from auroracast.transform.common import collected_at
    from auroracast.transform.space_weather import _noaa_json

    out = {}
    for source in ("solar_wind_mag", "solar_wind_plasma"):
        ages = []
        for path, data in _noaa_json(raw, source):
            tags = [r["time_tag"] for r in data if isinstance(r, dict) and r.get("active") is True]
            if tags:
                ages.append((collected_at(path) - pd.Timestamp(max(tags)).tz_localize("UTC")).total_seconds() / 3600)
        out[source] = _q(pd.Series(ages))
    return out


def gfz_status(fresh: Path) -> dict:
    """Statut du Kp et dernier F10.7 dans la collecte GFZ la plus récente."""
    from auroracast.transform.common import collected_at
    from auroracast.transform.space_weather import gfz_tables

    kp, daily, meta = gfz_tables(fresh)
    at = collected_at(Path(meta["gfz_file"]))
    kp = kp.dropna(subset=["kp"])
    last = kp["time"].max()
    last_def = kp.loc[kp["status"] == "definitive", "time"].max()
    f107 = daily.dropna(subset=["f107_obs"])["date"].max()
    return {"collecte": at.isoformat(),
            "derniere_tranche": last.isoformat(),
            "age_derniere_tranche_h": round((at - last - pd.Timedelta(hours=3)).total_seconds() / 3600, 1),
            "derniere_tranche_definitive": last_def.isoformat(),
            "retard_du_definitif_jours": round((at - last_def).total_seconds() / 86400, 1),
            "dernier_f107": str(f107.date()),
            "age_f107_jours": round((at - f107).total_seconds() / 86400, 1)}


def kp_gap(coll: pd.DataFrame, fresh: Path) -> dict:
    """Écart entre le Kp NOAA disponible en temps réel (dernière valeur vue) et le Kp GFZ."""
    from auroracast.transform.space_weather import gfz_tables

    gfz, _, _ = gfz_tables(fresh)
    gfz = gfz.dropna(subset=["kp"]).set_index("time")
    noaa = coll.sort_values("collecte").groupby("tranche")["kp"].last()
    out = {}
    for status in ("definitive", "preliminary"):
        ref = gfz.loc[gfz["status"] == status, "kp"]
        common = noaa.index.intersection(ref.index)
        if not len(common):
            out[status] = {"n": 0}
            continue
        a, b = noaa[common], ref[common]
        ea, eb = a >= KP_EVENT, b >= KP_EVENT
        out[status] = {
            "n": int(len(common)), "du": common.min().isoformat(), "au": common.max().isoformat(),
            "ecart_moyen_noaa_moins_gfz": round(float((a - b).mean()), 3),
            "ecart_absolu_moyen": round(float((a - b).abs().mean()), 3),
            "ecart_absolu_max": round(float((a - b).abs().max()), 2),
            "kp4_gfz": int(eb.sum()), "kp4_noaa": int(ea.sum()),
            "kp4_accord": int((ea & eb).sum()), "kp4_noaa_seul": int((ea & ~eb).sum()),
            "kp4_gfz_seul": int((~ea & eb).sum()),
        }
    return out


def omni_status(raw: Path) -> dict:
    """Dernière heure valide d'OMNI dans l'archive, et date de cette collecte."""
    from auroracast.transform.common import collected_at
    from auroracast.transform.space_weather import omni_hourly

    df, meta = omni_hourly(raw)
    files = sorted((raw / "omni" / "manifests").glob("**/run_*Z.jsonl"))  # date de la dernière collecte
    at = max(collected_at(p) for p in files) if files else None
    last = df["time"].max() if len(df) else None
    return {"collecte": at.isoformat() if at is not None else None,
            "derniere_heure_valide": last.isoformat() if last is not None else None,
            "retard_jours": round((at - last).total_seconds() / 86400, 1) if at is not None and last is not None
            else None}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__)
        return 2
    raw, fresh = Path(argv[0]), Path(argv[1])
    coll = noaa_kp_collections(raw)
    out = {
        "kp_noaa": {"collectes": int(coll["collecte"].nunique()),
                    "du": coll["collecte"].min().isoformat(), "au": coll["collecte"].max().isoformat(),
                    **kp_delay(coll), "revisions": kp_revisions(coll)},
        "vent_solaire_rtsw": rtsw_delay(raw),
        "gfz": gfz_status(fresh),
        "omni": omni_status(raw),
        "ecart_kp_noaa_gfz": kp_gap(coll, fresh),
    }
    print(json.dumps(out, indent=2, ensure_ascii=False, default=lambda o: o.item() if isinstance(o, np.generic) else str(o)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
