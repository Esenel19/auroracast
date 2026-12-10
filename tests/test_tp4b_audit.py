"""TP4B (étape 12) : les 3 règles métier refusent chacune leur incident, la source n'est jamais
touchée, et un audit sur un CSV modifié ÉCHOUE (code 2)."""

import importlib.util
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tp4b"))
sys.path.insert(0, str(ROOT / "tests"))
from test_tp4a_train_v1 import _write  # même jeu synthétique que le TP4A

spec = importlib.util.spec_from_file_location("audit_cloud", ROOT / "tp4b" / "audit_cloud.py")
ac = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ac)
tc = ac.tc


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    csv_path = tmp_path / "data" / "auroracast_kp.csv"
    csv_path.parent.mkdir()
    _write(csv_path)
    # comme le vrai jeu : extraction 6 h après la dernière émission, cibles encore inconnues vidées
    extracted = {}

    def blank_unknown(rows):
        last = datetime.fromisoformat(rows[-1]["issued_at"])
        extracted["t"] = last + timedelta(hours=6)
        for r in rows:
            for h in (24, 48):
                if datetime.fromisoformat(r["issued_at"]) + timedelta(hours=h) > extracted["t"]:
                    r[f"aurora_kp4_{h}h"] = ""

    ac._copy_with(csv_path, csv_path, blank_unknown)
    (csv_path.parent / tc.PROVENANCE_NAME).write_text(json.dumps(
        {"extrait_le": extracted["t"].isoformat(), "fichier": {"sha256": ac.sha(csv_path)}}), encoding="utf-8")
    return csv_path


def test_rules_pass_on_clean_data(workspace):
    counts = tc.check_rules(workspace, tc.extraction_time(workspace.with_name(tc.PROVENANCE_NAME)))
    assert set(counts.values()) == {3200}


@pytest.mark.parametrize("name", list(ac.SCENARIOS))
def test_each_rule_rejects_its_incident(workspace, tmp_path, name):
    copy = tmp_path / f"{name}.csv"
    ac._copy_with(workspace, copy, ac.SCENARIOS[name])
    with pytest.raises(tc.BusinessRuleError, match=name[:2]):
        tc.check_rules(copy, tc.extraction_time(workspace.with_name(tc.PROVENANCE_NAME)))


def test_future_extraction_is_rejected(workspace):
    with pytest.raises(tc.BusinessRuleError, match="R2"):
        tc.check_rules(workspace, tc.extraction_time(workspace.with_name(tc.PROVENANCE_NAME))- timedelta(days=30))


def test_incident_command_rejects_all_and_keeps_source(workspace, capsys):
    before = ac.sha(workspace)
    assert ac.main(["incident", "--input", str(workspace)]) == 0
    out = capsys.readouterr().out
    assert out.count("Incident correctement rejeté") == 3 and "NON détecté" not in out
    assert ac.sha(workspace) == before


def test_audit_fails_on_modified_csv(workspace, tmp_path, capsys):
    assert tc.main([str(workspace), "--out", "outputs", "--iterations", "50"]) == 0
    capsys.readouterr()
    ac.main(["audit", "--input", str(workspace)])
    first = json.loads(capsys.readouterr().out)
    assert first["checks"]["input_sha256_matches"] and first["checks"]["business_rules"]
    modified = tmp_path / "variation.csv"
    ac._copy_with(workspace, modified, lambda rows: rows[0].update(f107="77.0"))
    assert ac.main(["audit", "--input", str(modified), "--provenance",
                    str(workspace.with_name(tc.PROVENANCE_NAME))]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["checks"]["input_sha256_matches"] is False and report["tous_vrais"] is False
