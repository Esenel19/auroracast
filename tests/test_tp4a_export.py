"""Export du jeu TP4A (étape 8) : contrôles de qualité, CSV, vérification par SHA-256."""

import importlib.util
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("export_dataset", ROOT / "tp4a" / "export_dataset.py")
ex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ex)

T0 = datetime(2026, 1, 1, tzinfo=UTC)
CUT = "2026-02-01T00:00:00Z"


def _rows(n=120):
    rows = []
    for i in range(n):
        t = T0 + timedelta(hours=3 * i)
        feats = [2.0, 2.0, 3.0, 1.0, -1.0, -3.0, 5.0, 400.0, 4.0, 120.0, 0.1, 0.9]
        rows.append([ex._cell(t), ex._cell(t + timedelta(hours=3)), *map(ex._cell, feats),
                     ex._cell(i % 5 == 0), ex._cell(i % 3 == 0), ""])
    return rows


def test_jeu_propre_passe_tous_les_controles():
    rep = ex.check(_rows(), CUT)
    assert rep["tous_les_controles_passent"], rep["controles_bloquants"]
    assert rep["trous_de_la_serie"]["nombre"] == 0
    assert rep["cibles"]["aurora_kp4_6h"]["positifs"] == 24 and rep["cibles"]["aurora_kp4_48h"]["connues"] == 0


def test_chaque_defaut_est_detecte():
    idx = {c: i for i, c in enumerate(ex.COLUMNS)}
    cases = {
        "aucun_doublon_time_utc": lambda r: r.insert(5, list(r[4])),
        "aucune_valeur_hors_bornes": lambda r: r[3].__setitem__(idx["kp"], "12.0"),
        "aucune_valeur_non_finie": lambda r: r[3].__setitem__(idx["bz_mean_3h"], "inf"),
        "cibles_0_1_ou_vides": lambda r: r[3].__setitem__(idx["aurora_kp4_24h"], "2"),
        "issued_at_egal_time_utc_plus_3h": lambda r: r[3].__setitem__(1, r[3][0]),
        "rien_apres_la_coupure": lambda r: r.append([ex._cell(datetime(2026, 3, 1, tzinfo=UTC))] + r[-1][1:]),
    }
    for name, mutate in cases.items():
        rows = _rows()
        mutate(rows)
        rep = ex.check(rows, CUT)
        assert rep["controles_bloquants"][name] is False, name
        assert not rep["tous_les_controles_passent"]


def test_trou_compte_sans_bloquer():
    rows = [r for i, r in enumerate(_rows()) if not 40 <= i < 45]
    rep = ex.check(rows, CUT)
    assert rep["trous_de_la_serie"] == {**rep["trous_de_la_serie"], "nombre": 1, "tranches_manquantes": 5,
                                        "plus_long_h": 18.0}
    assert rep["tous_les_controles_passent"]


def test_verifier_detecte_un_fichier_modifie(tmp_path):
    rows = _rows()
    ex.write_csv(rows, tmp_path / ex.CSV_NAME)
    prov = {"coupure_exclue": CUT, "fichier": {"sha256": ex.sha256(tmp_path / ex.CSV_NAME)}}
    (tmp_path / ex.PROV_NAME).write_text(json.dumps(prov), encoding="utf-8")
    assert ex.main(["--verifier", "--out", str(tmp_path)]) == 0
    with (tmp_path / ex.CSV_NAME).open("a", encoding="utf-8") as f:
        f.write(",".join(rows[-1]) + "\n")                     # une ligne en double
    assert ex.main(["--verifier", "--out", str(tmp_path)]) == 1


def test_verifier_sans_export_message_clair(tmp_path, capsys):
    assert ex.main(["--verifier", "--out", str(tmp_path)]) == 1
    assert "Rien à vérifier" in capsys.readouterr().err
