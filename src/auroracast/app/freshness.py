"""États de fraîcheur d'une prévision, par horizon (étape 18).

    DATA_OK                  données à l'heure et complètes : la prévision est servie telle quelle
    DATA_INCOMPLETE          vent solaire manquant : le modèle a remplacé les trous par la médiane de
                             l'apprentissage (étape 5) ; prévision servie, avec avertissement
    DATA_STALE               dernière tranche de Kp plus vieille que prévu (collecte manquée) ;
                             prévision servie, avec avertissement
    PREDICTION_UNAVAILABLE   aucune probabilité servie : modèle absent ou illisible, Kp absent, ou la
                             fenêtre prévue est déjà entièrement écoulée (âge des données >= horizon)

L'âge se mesure depuis l'ÉMISSION de la prévision (fin de la dernière tranche de 3 h connue). Il est
recalculé à chaque lecture (API) : une prévision OK à 09:00 devient STALE si la collecte s'arrête.
Les règles sont des constantes, justifiées par les délais mesurés à l'étape 7 (Kp NOAA ≈ 10 min,
vent RTSW ≈ 5 min, collecte toutes les 3 h).
"""

from __future__ import annotations

import math
from datetime import datetime

DATA_OK = "DATA_OK"
DATA_INCOMPLETE = "DATA_INCOMPLETE"
DATA_STALE = "DATA_STALE"
PREDICTION_UNAVAILABLE = "PREDICTION_UNAVAILABLE"
SEVERITY = (DATA_OK, DATA_INCOMPLETE, DATA_STALE, PREDICTION_UNAVAILABLE)

STALE_AFTER_H = 4.0          # une tranche se termine toutes les 3 h ; + délai de publication et de collecte
MODEL_OLD_AFTER_H = 48.0     # entraînement quotidien : deux entraînements manqués
ESSENTIAL = ("kp",)          # sans Kp actuel, le modèle n'a plus son signal principal (étape 11)
SOLAR_WIND = ("bz_mean_3h", "bz_min_6h", "bt_mean_3h", "speed_mean_6h", "density_mean_6h")
KP_HISTORY = ("kp_mean_24h", "kp_max_24h", "kp_max_24h_27d")
SLOW = ("f107",)             # varie lentement : son absence est signalée sans dégrader l'état


def missing(values: dict) -> list[str]:
    return [k for k, v in values.items() if v is None or (isinstance(v, float) and math.isnan(v))]


def _age_h(now: datetime, then: datetime | None) -> float | None:
    return None if then is None else round((now - then).total_seconds() / 3600, 2)


def assess(horizon_h: int, now: datetime, emitted_at: datetime | None, absent: list[str],
           model_available: bool, model_error: str | None = None, trained_at: datetime | None = None,
           drift: dict | None = None) -> dict:
    """État et avertissements d'un horizon. `absent` : variables manquantes de la dernière tranche."""
    state, warnings = DATA_OK, []

    def worse(s, message):
        nonlocal state
        state = max(state, s, key=SEVERITY.index)
        warnings.append(message)

    age = _age_h(now, emitted_at)
    if not model_available:
        worse(PREDICTION_UNAVAILABLE, f"modèle {horizon_h} h indisponible" + (f" : {model_error}" if model_error else ""))
    if emitted_at is None:
        worse(PREDICTION_UNAVAILABLE, "aucune tranche de Kp connue")
    elif age >= horizon_h:
        worse(PREDICTION_UNAVAILABLE, f"données vieilles de {age:.1f} h : la fenêtre prévue ({horizon_h} h) est écoulée")
    elif age > STALE_AFTER_H:
        worse(DATA_STALE, f"dernière tranche de Kp émise il y a {age:.1f} h (attendu : moins de {STALE_AFTER_H:g} h)")
    if age is not None and age < 0:
        worse(PREDICTION_UNAVAILABLE, "tranche émise dans le futur : horloge ou donnée incohérente")
    gone = [v for v in ESSENTIAL if v in absent]
    if gone:
        worse(PREDICTION_UNAVAILABLE, f"variable indispensable absente : {', '.join(gone)}")
    wind = [v for v in SOLAR_WIND + KP_HISTORY if v in absent]
    if wind:
        worse(DATA_INCOMPLETE, f"{len(wind)} variable(s) absente(s), remplacée(s) par la médiane : {', '.join(wind)}")
    slow = [v for v in SLOW if v in absent]
    if slow:
        warnings.append(f"{', '.join(slow)} absent (variable lente, effet faible ; collecte GFZ à la main)")
    if trained_at is not None and (old := _age_h(now, trained_at)) > MODEL_OLD_AFTER_H:
        warnings.append(f"modèle entraîné il y a {old / 24:.1f} jours (entraînement quotidien attendu)")
    if drift and drift.get("alerte"):
        warnings.append(f"dérive : sur les {drift['jours']} derniers jours, {drift['p_moyenne']:.0%} annoncés en moyenne "
                        f"pour {drift['taux_observe']:.0%} observés ; probabilités à lire avec prudence")
    return {"etat": state, "age_donnees_h": age, "avertissements": warnings}
