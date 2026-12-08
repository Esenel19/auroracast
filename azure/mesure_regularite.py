"""Régularité réelle d'une collecte planifiée toutes les 3 h (minute 17), mesurée sur ses traces.

    git log origin/raw-data --format=%s | python3 azure/mesure_regularite.py github 2026-11-21 2026-12-08
    az storage blob list ... --query "[].name" -o tsv | python3 azure/mesure_regularite.py azure 2026-11-21 2026-12-08

Lit sur l'entrée standard une ligne par passage contenant son horodatage (message de commit
« Collecte NOAA 2026-11-21T03:41Z » côté GitHub, nom de manifeste « run_20261121T032012Z.jsonl »
côté Azure), puis compare au calendrier prévu (00:17, 03:17, … UTC) : passages observés et prévus,
retard au créneau, plus long trou, trous de plus de 6 h et de plus de 20 h (profondeur du flux NOAA
de vent solaire : au-delà, des mesures sont perdues).
"""
from __future__ import annotations

import itertools
import json
import re
import statistics
import sys
from datetime import UTC, datetime, timedelta

PATTERNS = [(re.compile(r"(\d{4}-\d\d-\d\dT\d\d:\d\d)Z"), "%Y-%m-%dT%H:%M"),
            (re.compile(r"run_(\d{8}T\d{6})Z"), "%Y%m%dT%H%M%S")]
EVERY_H, MINUTE, NOAA_DEPTH_H = 3, 17, 20


def parse(lines, source: str) -> list[datetime]:
    out = set()
    for line in lines:
        if source == "github" and not line.startswith("Collecte NOAA"):
            continue
        if source == "azure" and "noaa/manifests/" not in line:
            continue
        for pat, fmt in PATTERNS:
            m = pat.search(line)
            if m:
                out.add(datetime.strptime(m.group(1), fmt).replace(tzinfo=UTC))
                break
    return sorted(out)


def measure(runs: list[datetime], start: datetime, end: datetime) -> dict:
    sel = [r for r in runs if start <= r < end]
    expected = int((end - start).total_seconds() // (EVERY_H * 3600))
    delays = []
    for r in sel:
        slot = r.replace(hour=(r.hour // EVERY_H) * EVERY_H, minute=MINUTE, second=0, microsecond=0)
        if slot > r:
            slot -= timedelta(hours=EVERY_H)
        delays.append((r - slot).total_seconds() / 60)
    bounds = [start] + sel + [end]
    gaps = [(b - a).total_seconds() / 3600 for a, b in itertools.pairwise(bounds)]
    q = sorted(delays)
    return {
        "periode": [start.date().isoformat(), (end - timedelta(days=1)).date().isoformat()],
        "passages_observes": len(sel), "passages_prevus": expected,
        "taux": round(len(sel) / expected, 3) if expected else None,
        "retard_min": {"mediane": round(statistics.median(q)), "p90": round(q[int(0.9 * (len(q) - 1))]),
                       "max": round(q[-1])} if q else None,
        "plus_long_trou_h": round(max(gaps), 1),
        "trous_plus_de_6h": sum(g > 6 for g in gaps),
        "trous_plus_de_20h": sum(g > NOAA_DEPTH_H for g in gaps),
    }


def main(argv: list[str]) -> int:
    source, start, end = argv[1], argv[2], argv[3]
    runs = parse(sys.stdin.read().splitlines(), source)
    res = {"source": source, **measure(runs, datetime.fromisoformat(start).replace(tzinfo=UTC),
                                       datetime.fromisoformat(end).replace(tzinfo=UTC))}
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
