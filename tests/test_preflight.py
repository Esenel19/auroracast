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


# ------------------------------------------------------------------ C15 : historique Git
# Faux secrets assemblés à l'exécution : ce fichier de test ne contient lui-même aucun motif.
FAKE_AWS = "AKIA" + "Z" * 16
FAKE_PG = "postgresql://auroracast:" + "motdepasse123" + "@ep-exemple.neon.tech/db"


def _git(repo, *args):
    import subprocess
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _repo(tmp_path):
    repo = tmp_path / "depot"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    return repo


def _commit(repo, msg):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg)


def test_secret_removed_from_files_is_still_found_in_history(tmp_path):
    repo = _repo(tmp_path)
    (repo / "config.py").write_text(f'URL = "{FAKE_PG}"\nCLE = "{FAKE_AWS}"\n', encoding="utf-8")
    _commit(repo, "ajout avec secrets")
    (repo / "config.py").write_text('URL = None\n', encoding="utf-8")
    _commit(repo, "secret retiré")
    assert pf.scan_secrets(repo) == []                       # C1 : les fichiers actuels sont propres…
    hist = pf.scan_history(repo)
    types = {s["type"] for s in hist["secrets"]}
    assert types == {"url_postgres_avec_mot_de_passe", "cle_aws"}   # … mais l'historique les garde
    assert hist["commits"] == 2 and all(s["introduit_par"] for s in hist["secrets"])


def test_forbidden_file_committed_once_is_found(tmp_path):
    repo = _repo(tmp_path)
    (repo / ".env").write_text("DATABASE_URL=x\n", encoding="utf-8")
    _commit(repo, "oubli du .env")
    (repo / ".env").unlink()
    (repo / ".gitignore").write_text(".env\n", encoding="utf-8")
    _commit(repo, "correction")
    hist = pf.scan_history(repo)
    assert [f["fichier"] for f in hist["fichiers_interdits"]] == [".env"]


def test_shallow_clone_cannot_prove_anything(tmp_path):
    src = _repo(tmp_path)
    for i in range(2):
        (src / "a.txt").write_text(str(i), encoding="utf-8")
        _commit(src, f"c{i}")
    clone = tmp_path / "clone"
    import subprocess
    subprocess.run(["git", "clone", "-q", "--depth", "1", src.as_uri(), str(clone)], check=True, capture_output=True)
    assert pf.scan_history(clone)["superficiel"] is True      # C15 échoue : historique incomplet


def test_repository_history_is_clean():
    hist = pf.scan_history(ROOT, ["HEAD"])
    if hist["superficiel"]:
        pytest.skip("clone superficiel : historique incomplet")
    assert hist["secrets"] == [] and hist["fichiers_interdits"] == [], hist


# ------------------------------------------------------------------ C16 : journaux et artefacts
def test_log_exposure_is_detected(tmp_path):
    d = _workflow(tmp_path, "fuite.yml", """
  job:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - run: |
          set -x
          printenv
          echo "$NEON_DATABASE_URL"
          echo "${{ secrets.GITHUB_TOKEN }}" | docker login ghcr.io -u moi --password-stdin
      - uses: actions/upload-artifact@v4
        with:
          path: .
      - uses: actions/upload-pages-artifact@v3
        with:
          path: site
""")
    risks = sorted(i["risque"] for i in pf.workflow_exposure(d))
    assert risks == ["affiche_environnement", "artefact_trop_large", "echo_secret", "trace_shell"]


def test_repository_workflows_do_not_expose_secrets():
    assert pf.workflow_exposure(ROOT / ".github" / "workflows") == []
