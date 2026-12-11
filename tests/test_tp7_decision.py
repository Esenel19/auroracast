"""Étape 17 : le test final ne se lit qu'avec une décision committée et inchangée ; le test n'entre pas dans la matrice."""

import importlib.util
import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tp7"))
spec = importlib.util.spec_from_file_location("test_final_tp7", ROOT / "tp7" / "test_final.py")
tf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tf)
mx = tf.mx


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.invalid")
    _git(tmp_path, "config", "user.name", "t")
    d = tmp_path / "decision.json"
    d.write_text(json.dumps({"horizons": {"24": {"modele": "V2-C", "seuil": 0.26}}}), encoding="utf-8")
    return tmp_path, d, tmp_path / "test_final.json"


def test_uncommitted_decision_is_refused(repo):
    root, d, r = repo
    with pytest.raises(tf.Refus, match="pas committé"):
        tf.check_decision(root, d, r)


def test_modified_decision_is_refused(repo):
    root, d, r = repo
    _git(root, "add", "decision.json")
    _git(root, "commit", "-qm", "décision")
    assert tf.check_decision(root, d, r)[0]
    d.write_text(d.read_text(encoding="utf-8").replace("0.26", "0.5"), encoding="utf-8")
    with pytest.raises(tf.Refus, match="modifié"):
        tf.check_decision(root, d, r)


def test_new_decision_after_reading_test_is_refused(repo):
    root, d, r = repo
    _git(root, "add", "decision.json")
    _git(root, "commit", "-qm", "décision")
    r.write_text(json.dumps({"decision_sha256": "ancienne"}), encoding="utf-8")
    with pytest.raises(tf.Refus, match="déjà été lu"):
        tf.check_decision(root, d, r)


def test_matrix_never_sees_test_rows():
    t, data = datetime(2023, 12, 25, tzinfo=UTC), []
    while t < datetime(2024, 1, 10, tzinfo=UTC):
        data.append((t, {}, 0))
        t += timedelta(hours=3)
    for h in (6, 24, 48):
        kept = mx.working_data(data, h)
        assert kept[-1][0] < mx.tv.TEST_START - timedelta(hours=h)
        assert all(val[-1][0] < mx.tv.TEST_START - timedelta(hours=h) for _, _, val in mx.folds(kept, h) if val)


def test_decision_rule_tie_goes_to_lower_brier_then_simpler():
    rows = {m: {"pr_auc_moyenne": 0.5, "reunies": {"brier": 0.1}} for m in mx.ELIGIBLE}
    rows["V2-C"]["pr_auc_moyenne"] = 0.504
    assert mx.decide(rows)[0] == "V1"                         # ex aequo à 0,005 et même Brier : le plus simple
    rows["V2-D"]["reunies"]["brier"] = 0.09
    assert mx.decide(rows)[0] == "V2-D"
    rows["V2-C"]["pr_auc_moyenne"] = 0.52
    assert mx.decide(rows)[0] == "V2-C"
