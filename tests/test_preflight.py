"""Non-régression du prévol TP3 : le contrôle C4 doit toujours détecter un job sans durée maximale.

Chaque test écrit un workflow fictif dans un dossier temporaire : on vérifie que le contrôle
échoue quand il doit échouer, pas seulement qu'il réussit sur le vrai dépôt.
"""

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("yaml")
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("preflight_tp3", ROOT / "azure" / "preflight_tp3.py")
pf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pf)


def _workflow(tmp_path, name, jobs_yaml):
    d = tmp_path / "workflows"
    d.mkdir(exist_ok=True)
    (d / name).write_text("name: essai\non: push\njobs:\n" + jobs_yaml, encoding="utf-8")
    return d


def _status(rows):
    return {(r["workflow"], r["job"]): r["statut"] for r in rows}


def test_every_job_is_checked_not_only_the_file(tmp_path):
    # Le cas réel de transform.yml : un job limité, un autre non, dans le MÊME fichier.
    d = _workflow(tmp_path, "transform.yml", """
  transform:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps: [{run: echo ok}]
  application:
    runs-on: ubuntu-latest
    steps: [{uses: actions/deploy-pages@v4}]
""")
    st = _status(pf.job_timeouts(d))
    assert st == {("transform.yml", "transform"): "ok", ("transform.yml", "application"): "absent"}


@pytest.mark.parametrize(("value", "expected"), [
    ("15", "ok"), ("60", "ok"), ("0", "trop_long"), ("360", "trop_long"),
    ("${{ inputs.limite }}", "invalide"), ("'15'", "invalide"), ("true", "invalide"),
])
def test_timeout_values(tmp_path, value, expected):
    d = _workflow(tmp_path, "w.yml", f"""
  job:
    runs-on: ubuntu-latest
    timeout-minutes: {value}
    steps: [{{run: echo ok}}]
""")
    assert pf.job_timeouts(d)[0]["statut"] == expected


def test_reusable_workflow_call_is_not_applicable(tmp_path):
    d = _workflow(tmp_path, "w.yml", """
  appel:
    uses: ./.github/workflows/autre.yml
""")
    assert pf.job_timeouts(d)[0]["statut"] == "non_applicable"


def test_repository_workflows_all_have_a_limit():
    """Le vrai dépôt : chaque job a une durée maximale (sinon la CI échoue ici)."""
    rows = pf.job_timeouts(ROOT / ".github" / "workflows")
    assert rows and all(r["statut"] in ("ok", "non_applicable") for r in rows), \
        [r for r in rows if r["statut"] not in ("ok", "non_applicable")]
