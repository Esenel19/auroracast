"""Étape 17 appliquée : la production suit la décision figée (tp7/decision.json) et garde son seuil d'un entraînement à l'autre."""

import json
from pathlib import Path

import pytest

from auroracast.model import train as tm

ROOT = Path(__file__).resolve().parents[1]
REAL_CONFIG = ROOT / "src" / "auroracast" / "model" / "config.json"


def test_production_config_matches_frozen_decision():
    decision = json.loads((ROOT / "tp7" / "decision.json").read_text(encoding="utf-8"))["horizons"]
    config = json.loads(REAL_CONFIG.read_text(encoding="utf-8"))["horizons"]
    for h, d in decision.items():
        assert d["modele"] == "V2-C" and config[h]["algorithme"] == "foret_aleatoire"
        assert config[h]["seuil_alerte"] == d["seuil"]
        assert config[h]["features"] == d["features"]


def _config(tmp_path, monkeypatch, **extra):
    f = tmp_path / "config.json"
    f.write_text(json.dumps({"horizons": {"24": {"algorithme": "regression_logistique", **extra}}}), encoding="utf-8")
    monkeypatch.setattr(tm, "CONFIG_FILE", f)


def test_frozen_threshold_is_used(training_df, tmp_path, monkeypatch):
    _config(tmp_path, monkeypatch, seuil_alerte=0.42)
    _, res = tm.train(training_df, 24)
    assert res["seuil_alerte"] == 0.42 and res["seuil_origine"] == "fige_config"
    assert res["modele"]["test"]["seuil"] == 0.42


def test_without_frozen_threshold_validation_is_used(training_df):
    _, res = tm.train(training_df, 24)
    assert res["seuil_origine"] == "validation_2022_2023"


@pytest.mark.parametrize("bad", [0.01, 0.99, "0.3", -1])
def test_invalid_threshold_refused(tmp_path, monkeypatch, bad):
    _config(tmp_path, monkeypatch, seuil_alerte=bad)
    with pytest.raises(ValueError, match="seuil_alerte"):
        tm.model_config(24)
