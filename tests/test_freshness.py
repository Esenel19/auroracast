"""Étape 18 : états de fraîcheur par horizon, modèle absent non bloquant, état recalculé à la lecture, dérive."""

import json
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest

from auroracast.app import freshness as fr
from auroracast.app import predict as ap
from auroracast.model import train as tm
from auroracast.model.train import FEATURES
from test_app_predict import (  # même dossier, ajouté au chemin par pytest
    NOW,
    FakeModel,
    bundles,
    inputs,
)

EMIS = NOW - timedelta(hours=3)                   # fixture : tranche 09:00 → émise 12:00, lue à 15:00


def states(data):
    return {b["horizon_h"]: b["etat"] for b in data["activite"]["horizons"]}


def with_latest(**values):
    i = inputs()
    for k, v in values.items():
        i["latest"].loc[0, k] = v
    return i


# ------------------------------------------------------------------ règles
def test_rules_order_and_thresholds():
    ok = fr.assess(24, NOW, EMIS, [], True)
    assert ok == {"etat": fr.DATA_OK, "age_donnees_h": 3.0, "avertissements": []}
    assert fr.assess(24, NOW, NOW - timedelta(hours=5), [], True)["etat"] == fr.DATA_STALE
    assert fr.assess(6, NOW, NOW - timedelta(hours=6), [], True)["etat"] == fr.PREDICTION_UNAVAILABLE
    assert fr.assess(48, NOW, NOW - timedelta(hours=30), [], True)["etat"] == fr.DATA_STALE
    assert fr.assess(24, NOW, EMIS, ["bz_mean_3h"], True)["etat"] == fr.DATA_INCOMPLETE
    s = fr.assess(24, NOW, NOW - timedelta(hours=5), ["bz_mean_3h"], True)
    assert s["etat"] == fr.DATA_STALE and len(s["avertissements"]) == 2          # le pire état, toutes les raisons
    assert fr.assess(24, NOW, NOW + timedelta(hours=1), [], True)["etat"] == fr.PREDICTION_UNAVAILABLE
    assert fr.assess(24, NOW, None, [], True)["etat"] == fr.PREDICTION_UNAVAILABLE


def test_slow_variable_old_model_and_drift_only_warn():
    s = fr.assess(24, NOW, EMIS, ["f107"], True, trained_at=NOW - timedelta(days=4),
                  drift={"alerte": True, "jours": 90, "p_moyenne": 0.30, "taux_observe": 0.42})
    assert s["etat"] == fr.DATA_OK and len(s["avertissements"]) == 3
    assert any("dérive" in w for w in s["avertissements"])


# ------------------------------------------------------------------ scénarios sur la prévision réelle
def test_all_ok_serves_three_probabilities():
    data = ap.build_forecast(inputs(), bundles(0.6, 0.6, 0.05), NOW)
    assert states(data) == {6: fr.DATA_OK, 24: fr.DATA_OK, 48: fr.DATA_OK}
    b = data["activite"]["horizons"][1]
    assert b["probabilite"] == 0.6 and b["seuil_alerte"] == 0.24 and b["niveau"] == "forte" and b["alerte"] is True
    assert b["fraicheur"]["emise_utc"] == "2026-10-29T12:00:00Z" and b["fraicheur"]["age_donnees_h"] == 3.0


def test_missing_solar_wind_is_incomplete_not_hidden():
    data = ap.build_forecast(with_latest(bz_mean_3h=None, speed_mean_6h=None), bundles(0.6, 0.6, 0.05), NOW)
    assert set(states(data).values()) == {fr.DATA_INCOMPLETE}
    assert all(b["probabilite"] is not None for b in data["activite"]["horizons"])


def test_missing_kp_makes_every_horizon_unavailable_and_never_green():
    data = ap.build_forecast(with_latest(kp=None), bundles(0.9, 0.9, 0.9), NOW)
    assert set(states(data).values()) == {fr.PREDICTION_UNAVAILABLE}
    assert all(b["probabilite"] is None for b in data["activite"]["horizons"])
    assert {h["activite"] for h in data["lieux"][0]["heures"]} == {"inconnue"}
    assert "vert" not in {h["couleur"] for h in data["lieux"][0]["heures"]}


def test_stale_collection_degrades_per_horizon():
    late = NOW + timedelta(hours=4)                     # collecte arrêtée : données de 12:00 lues à 19:00
    data = ap.build_forecast(inputs(), bundles(0.6, 0.6, 0.05), late)
    assert states(data) == {6: fr.PREDICTION_UNAVAILABLE, 24: fr.DATA_STALE, 48: fr.DATA_STALE}


def test_absent_model_does_not_block_the_others():
    b = bundles(0.6, 0.6, 0.05)
    del b[24]
    data = ap.build_forecast(inputs(), b, NOW)
    assert states(data) == {6: fr.DATA_OK, 24: fr.PREDICTION_UNAVAILABLE, 48: fr.DATA_OK}
    assert "fichier du modèle absent" in data["activite"]["horizons"][1]["avertissements"][0]
    assert {h["horizon_h"] for h in data["lieux"][0]["heures"][6:24]} == {48}   # relais par le 48 h


class Broken:
    def predict_proba(self, x):
        raise AttributeError("'RandomForestClassifier' object has no attribute 'monotonic_cst'")


def test_broken_model_is_confined_to_its_horizon():
    b = bundles(0.6, 0.6, 0.05)
    b[6] = {"model": Broken(), "threshold": 0.31}
    del b[48]                                           # fichier 48 h illisible au chargement (comme INC-014)
    data = ap.build_forecast(inputs(), b, NOW, load_errors={48: "UnpicklingError : version"})
    assert states(data) == {6: fr.PREDICTION_UNAVAILABLE, 24: fr.DATA_OK, 48: fr.PREDICTION_UNAVAILABLE}
    assert "monotonic_cst" in data["activite"]["horizons"][0]["avertissements"][0]


def test_no_model_at_all_still_writes_a_degraded_forecast():
    data = ap.build_forecast(inputs(), {}, NOW)
    assert set(states(data).values()) == {fr.PREDICTION_UNAVAILABLE}
    assert len(data["lieux"][0]["heures"]) == 48 and "vert" not in {h["couleur"] for h in data["lieux"][0]["heures"]}


def test_version_is_reported():
    info = {24: {"entraine_utc": "2026-10-29T10:13:00+00:00", "sha256": "abcd", "algorithme": "foret_aleatoire"}}
    data = ap.build_forecast(inputs(), bundles(0.6, 0.6, 0.05), NOW, model_info=info)
    assert data["activite"]["horizons"][1]["version"] == {"entraine_utc": "2026-10-29T10:13:00+00:00",
                                                          "sha256_modele": "abcd", "algorithme": "foret_aleatoire"}


# ------------------------------------------------------------------ API : état recalculé à la lecture
@pytest.fixture
def api_site(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from auroracast.api import main as api
    monkeypatch.delenv("AZURE_STORAGE_ACCOUNT", raising=False)
    monkeypatch.setenv("AURORACAST_SITE_DIR", str(tmp_path))
    monkeypatch.setenv("AURORACAST_MODELS_DIR", str(tmp_path / "models"))
    b = bundles(0.6, 0.6, 0.05)
    del b[48]
    data = ap.build_forecast(inputs(), b, NOW)
    (tmp_path / "forecast.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    api._cache.clear()
    return api


def test_api_recomputes_state_when_forecast_ages(api_site):
    fresh = {b["horizon_h"]: b for b in api_site.forecasts(NOW)}
    assert fresh[24]["etat"] == fr.DATA_OK and fresh[24]["probabilite"] == 0.6
    assert fresh[48]["etat"] == fr.PREDICTION_UNAVAILABLE and fresh[48]["probabilite"] is None
    old = {b["horizon_h"]: b for b in api_site.forecasts(NOW + timedelta(hours=10))}   # transform arrêtée
    assert old[6]["probabilite"] is None and old[24]["etat"] == fr.DATA_STALE and old[24]["probabilite"] == 0.6
    gone = {b["horizon_h"]: b for b in api_site.forecasts(NOW + timedelta(hours=30))}
    assert gone[24]["etat"] == fr.PREDICTION_UNAVAILABLE and gone[24]["probabilite"] is None


def test_api_routes_per_horizon(api_site):
    from fastapi.testclient import TestClient
    c = TestClient(api_site.app)
    assert [b["horizon_h"] for b in c.get("/api/previsions").json()] == [6, 24, 48]
    one = c.get("/api/previsions/48")
    assert one.status_code == 200 and one.json()["etat"] == fr.PREDICTION_UNAVAILABLE
    assert c.get("/api/previsions/12").status_code == 404
    assert set(c.get("/api/previsions/24").json()) >= {"probabilite", "seuil_alerte", "niveau", "version",
                                                       "fraicheur", "avertissements", "etat"}


def test_api_without_forecast_file(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from auroracast.api import main as api
    monkeypatch.delenv("AZURE_STORAGE_ACCOUNT", raising=False)
    monkeypatch.setenv("AURORACAST_SITE_DIR", str(tmp_path))
    api._cache.clear()
    assert {b["etat"] for b in api.forecasts(NOW)} == {fr.PREDICTION_UNAVAILABLE}


# ------------------------------------------------------------------ dérive à l'entraînement
def test_recent_drift_is_measured_out_of_sample(training_df):
    d = tm.recent_drift(training_df, 24, tm.model_config(24))
    assert d["jours"] == 90 and d["n"] >= 30 and isinstance(d["alerte"], bool)
    assert abs(d["ecart"] - (d["p_moyenne"] - d["taux_observe"])) < 1e-3
    shifted = training_df.copy()
    recent = shifted.index >= shifted.index.max() - pd.Timedelta(days=90)
    shifted.loc[recent, tm.target(24)] = True                            # régime soudain très actif
    assert tm.recent_drift(shifted, 24, tm.model_config(24))["alerte"] is True


def test_missing_helper():
    assert fr.missing({"a": None, "b": float("nan"), "c": 1.0}) == ["a", "b"]
    assert FakeModel(0.2).predict_proba(pd.DataFrame([dict.fromkeys(FEATURES, 1.0)]))[0, 1] == 0.2
    assert datetime(2026, 1, 1, tzinfo=UTC) < NOW
