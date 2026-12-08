"""Analyse de coupure (retour TP3, étape 5) : détection des trous et des fenêtres qui débordent."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("analyse_coupure", ROOT / "azure" / "analyse_coupure.py")
ac = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ac)

T0 = pd.Timestamp("2026-11-01T00:00Z")


def _slots(n, skip=()):
    return pd.Series([T0 + pd.Timedelta(hours=3 * i) for i in range(n) if i not in skip])


def test_serie_continue_rien_a_signaler():
    s = _slots(40)
    assert ac.missing_slots(s, T0, T0 + pd.Timedelta(hours=120)) == []
    for n in ac.HORIZONS.values():
        assert ac.horizon_overreach(s, n).empty
    assert ac.window_overreach(s).empty


def test_trou_de_kp_compte_et_cible_hors_horizon():
    s = _slots(60, skip=range(20, 30))  # 10 tranches absentes (30 h)
    miss = ac.missing_slots(s, T0, T0 + pd.Timedelta(hours=180))
    assert len(miss) == 10 and miss[0] == T0 + pd.Timedelta(hours=60)
    r6 = ac.horizon_overreach(s, 2)  # les 2 tranches juste avant le trou
    assert len(r6) == 2 and r6["portee_h"].max() == 6 + 30
    assert len(ac.horizon_overreach(s, 16)) == 16
    w = ac.window_overreach(s)  # les 7 tranches juste après le trou
    assert len(w) == 7 and w["portee_h"].max() == 24 + 30


def test_variables_de_vent_vides_dans_le_trou():
    hours = pd.date_range(T0, periods=48, freq="1h")
    bz = np.where((hours >= T0 + pd.Timedelta(hours=10)) & (hours < T0 + pd.Timedelta(hours=30)), np.nan, -2.0)
    wind = pd.DataFrame({"time": hours, "bz_gsm": bz, "bt": 5.0, "speed": 400.0, "density": 3.0})
    f = ac.wind_features(wind)
    # moyenne sur 3 h vide de la 3e à la 20e heure du trou, minimum sur 6 h vide à partir de la 6e
    assert f["bz_mean_3h"].isna().sum() == 20 - 2
    assert f["bz_min_6h"].isna().sum() == 20 - 5
    assert f["speed_mean_6h"].notna().all()
