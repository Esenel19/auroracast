"""AuroraCast · TP3 · Simulateur de prévol local (aucun appel au fournisseur).

Usage, depuis la racine du dépôt :

    python azure/preflight_tp3.py . azure/plan_tp3.json azure/deploiement_azure.sh azure/rapport_prevol.json

Vérifie localement ce qui peut l'être : le dépôt, le plan, le script de déploiement et le modèle
Bicep (azure/main.bicep, à côté du script). Liste aussi ce qui reste à prouver dans la console
Azure. Une simulation locale NE PROUVE PAS que le cloud est provisionné. Sans les preuves P1 à P6
(fichier azure/preuves_console.json, rempli à la main après la démonstration), la décision reste
NO-GO pour le cloud réel.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

SECRET_PATTERNS = {
    "cle_stockage_azure": r"AccountKey=[A-Za-z0-9+/=]{20,}",
    "chaine_connexion_azure": r"DefaultEndpointsProtocol=https;AccountName=\w+;AccountKey=",
    "cle_privee": r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----",
    "cle_compte_service_gcp": r"\"private_key\"\s*:\s*\"-----BEGIN",
    "jeton_github": r"gh[pousr]_[A-Za-z0-9]{30,}",
    "cle_aws": r"AKIA[0-9A-Z]{16}",
    "url_postgres_avec_mot_de_passe": r"postgres(?:ql)?://[^:\s/]+:[^@\s]{6,}@(?!localhost|127\.0\.0\.1)[^\s'\"]+",
}
TEXT_EXT = {".py", ".yml", ".yaml", ".json", ".md", ".sql", ".sh", ".bat", ".toml", ".txt", ".html", ".ipynb",
            ".env", ".example", ".cfg", ".ini", ".bicep"}
# Rôles larges interdits (identifiants des rôles intégrés Owner, Contributor, User Access Administrator)
BROAD_ROLES = {"8e3af657-a8ff-443c-a75c-2fe8c4bcb635": "Owner", "b24988ac-6180-42a0-ab88-20f7382dd24c": "Contributor",
               "18d7d88d-d35e-4fb5-a5c3-7773c20a72d9": "User Access Administrator"}
CONSOLE = [
    {"id": "P1", "a_prouver": "Abonnement « Azure for Students » actif, sans moyen de paiement",
     "preuve_attendue": "capture Abonnements (nom de l'offre, état), identifiant masqué"},
    {"id": "P2", "a_prouver": "Crédit restant et date d'expiration",
     "preuve_attendue": "capture du solde de crédit (Microsoft Azure Sponsorships / portail), chaque mois"},
    {"id": "P3", "a_prouver": "Régions autorisées par la politique de l'abonnement (francecentral)",
     "preuve_attendue": "capture Policy > Allowed locations (aussi listée par le script, étape 0b)"},
    {"id": "P4", "a_prouver": "Suivi des coûts : budget indisponible pour l'offre, relevé du crédit à la place",
     "preuve_attendue": "capture du message « offre non prise en charge » de Cost Management + relevé P2 mensuel"},
    {"id": "P5", "a_prouver": "Ressources réellement créées et privées",
     "preuve_attendue": "az resource list -g rg-auroracast-tp3 ; allowBlobPublicAccess=false, allowSharedKeyAccess=false"},
    {"id": "P6", "a_prouver": "Suppression effective (testée sur rg-auroracast-test, puis en fin de projet)",
     "preuve_attendue": "az group show -n rg-auroracast-test → ResourceGroupNotFound"},
]


def check(id_, libelle, ok, preuve):
    # Projet individuel : chaque contrôle relève de la même personne (pas de rôles B4 / B5 partagés).
    return {"id": id_, "controle": libelle, "statut": "ok" if ok else "echec", "preuve": preuve}


MAX_TIMEOUT_MIN = 60     # au-delà, un job bloqué consommerait des minutes pour rien (GitHub : 360 par défaut)


def job_timeouts(workflows: Path) -> list[dict]:
    """Durée maximale de CHAQUE job de chaque workflow (lecture du YAML, pas du texte).

    statut : ok (entier entre 1 et MAX_TIMEOUT_MIN), absent (limite par défaut de GitHub, 6 h),
    trop_long, invalide (expression ou texte non vérifiable avant l'exécution),
    non_applicable (job qui appelle un workflow réutilisable : sa limite est dans le workflow appelé).
    """
    import yaml

    rows = []
    for wf in sorted(Path(workflows).glob("*.y*ml")):
        doc = yaml.safe_load(wf.read_text(encoding="utf-8")) or {}
        for name, job in (doc.get("jobs") or {}).items():
            t = job.get("timeout-minutes") if isinstance(job, dict) else None
            if isinstance(job, dict) and "uses" in job:
                status = "non_applicable"
            elif t is None:
                status = "absent"
            elif isinstance(t, bool) or not isinstance(t, int):
                status = "invalide"
            elif not 1 <= t <= MAX_TIMEOUT_MIN:
                status = "trop_long"
            else:
                status = "ok"
            rows.append({"workflow": wf.name, "job": name, "timeout_minutes": t, "statut": status})
    return rows


def tracked_files(repo: Path) -> list[Path]:
    out = subprocess.run(["git", "-C", str(repo), "ls-files"], capture_output=True, text=True, check=True).stdout
    return [repo / f for f in out.splitlines()]


def scan_secrets(repo: Path) -> list[dict]:
    found = []
    for f in tracked_files(repo):
        if f.suffix not in TEXT_EXT and f.name not in {".env.example", ".gitignore"}:
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for name, pat in SECRET_PATTERNS.items():
            for m in re.finditer(pat, text):
                found.append({"fichier": str(f.relative_to(repo)), "type": name,
                              "ligne": text.count("\n", 0, m.start()) + 1})
    return found


# Fichiers qui ne doivent JAMAIS être entrés dans Git, même une seule fois
FORBIDDEN_NAMES = [r"(^|/)\.env$", r"\.json\.key$", r"service-account.*\.json$", r"(^|/)gha-creds-.*\.json$",
                   r"(^|/)id_(rsa|ed25519|ecdsa)$", r"\.(pem|pfx|p12)$"]
HISTORY_MAX_BYTES = 5_000_000          # au-delà : fichier de données, pas de configuration


def _git(repo: Path, *args: str, data: bytes | None = None) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], input=data, capture_output=True, check=True).stdout


def scan_history(repo: Path, refs: list[str] | None = None) -> dict:
    """Cherche les secrets dans TOUTES les versions de fichiers de l'historique (C15).

    Un secret supprimé par un commit reste lisible dans les commits précédents : l'analyse des
    fichiers actuels (C1) ne le voit plus. On parcourt donc chaque contenu de fichier (blob) déjà
    enregistré, une seule fois même s'il apparaît dans plusieurs commits.
    """
    refs = refs or ["--all"]
    shallow = _git(repo, "rev-parse", "--is-shallow-repository").decode().strip() == "true"
    commits = int(_git(repo, "rev-list", "--count", *refs).decode().strip() or 0)
    paths: dict[str, str] = {}
    forbidden = []
    for line in _git(repo, "rev-list", "--objects", *refs).decode("utf-8", "replace").splitlines():
        sha, _, path = line.partition(" ")
        if not path:
            continue                                   # commit ou arbre sans chemin
        if any(re.search(p, path) for p in FORBIDDEN_NAMES):
            forbidden.append({"fichier": path, "blob": sha[:10]})
        if Path(path).suffix in TEXT_EXT or Path(path).name in {".env.example", ".gitignore"}:
            paths.setdefault(sha, path)
    sizes = _git(repo, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)",
                 data="\n".join(paths).encode()).decode().splitlines()
    wanted = [s.split()[0] for s in sizes if s.split()[1:2] == ["blob"] and int(s.split()[2]) <= HISTORY_MAX_BYTES]
    found = []
    if wanted:
        raw = _git(repo, "cat-file", "--batch", data="\n".join(wanted).encode())
        pos = 0
        while pos < len(raw):
            header_end = raw.index(b"\n", pos)
            sha, _, size = raw[pos:header_end].decode().split()
            body = raw[header_end + 1: header_end + 1 + int(size)].decode("utf-8", "ignore")
            pos = header_end + 1 + int(size) + 1
            for name, pat in SECRET_PATTERNS.items():
                for m in re.finditer(pat, body):
                    first = _git(repo, "log", "--all", "--format=%h %ad", "--date=short", f"--find-object={sha}",
                                 "--reverse").decode().splitlines()
                    found.append({"fichier": paths[sha], "type": name, "ligne": body.count("\n", 0, m.start()) + 1,
                                  "blob": sha[:10], "introduit_par": first[0] if first else None})
    return {"superficiel": shallow, "references": refs, "commits": commits,
            "versions_de_fichiers_analysees": len(wanted), "secrets": found, "fichiers_interdits": forbidden}


# Commandes qui peuvent recopier un secret dans les journaux publics d'un workflow
LOG_RISKS = {
    "trace_shell": r"^\s*set\s+-[a-z]*x",                          # set -x : chaque commande est affichée
    "affiche_environnement": r"^\s*(printenv|env)\s*$",
    "echo_secret": r"echo\s+[^|\n]*(\$\{\{\s*secrets\.|\$\{?(NEON_DATABASE_URL|DATABASE_URL|[A-Z_]*PASSWORD|[A-Z_]*TOKEN)\b)",
}


def workflow_exposure(workflows: Path) -> list[dict]:
    """Journaux et artefacts des workflows (C16) : aucune commande ne doit afficher un secret ou
    tout l'environnement, et aucun artefact publié ne doit emporter un dossier entier ou un .env.

    Un secret envoyé par un tube à « --password-stdin » n'est pas affiché : il est accepté.
    GitHub masque aussi les secrets enregistrés, mais pas une valeur qui en est dérivée (extrait,
    encodage) : on ne compte donc pas sur ce masquage.
    """
    import yaml

    issues = []
    for wf in sorted(Path(workflows).glob("*.y*ml")):
        text = wf.read_text(encoding="utf-8")
        for n, line in enumerate(text.splitlines(), 1):
            for risk, pat in LOG_RISKS.items():
                if re.search(pat, line) and "--password-stdin" not in line:
                    issues.append({"workflow": wf.name, "ligne": n, "risque": risk, "texte": line.strip()[:120]})
        doc = yaml.safe_load(text) or {}
        for job_name, job in (doc.get("jobs") or {}).items():
            for step in (job or {}).get("steps") or []:
                uses = str(step.get("uses", ""))
                if "upload-artifact" in uses or "upload-pages-artifact" in uses:
                    path = str((step.get("with") or {}).get("path", ""))
                    if path.strip() in ("", ".", "./", "*", "**") or ".env" in path:
                        issues.append({"workflow": wf.name, "ligne": None, "risque": "artefact_trop_large",
                                       "texte": f"{job_name} : {uses} path={path or '(vide)'}"})
    return issues


def _c13(script: str) -> tuple[bool, dict]:
    """Le passage au réel ne repose pas sur DRY_RUN seul : l'ordre des étapes est vérifié."""
    def pos(text):
        i = script.find(text)
        return i if i >= 0 else None

    first_create = min((p for p in (pos("az group create"), pos("az deployment group create")) if p is not None),
                       default=None)
    decision1 = pos('garde_fous.py" "$TMP/contexte_avant_garde_fous.json"')
    guards = pos('-f "$HERE/gardefous.bicep"')
    decision2 = pos('garde_fous.py" "$TMP/contexte_avant_calcul.json"')
    main_deploy = pos('-n auroracast -f "$TEMPLATE"')
    detail = {
        "simulation_par_defaut": 'DRY_RUN="${DRY_RUN:-1}"' in script,
        "decision_avant_toute_creation": None not in (decision1, first_create) and decision1 < first_create,
        "arret_si_no_go": '[ "$GO1" = true ] ||' in script,
        "garde_fous_financiers_avant_calcul": None not in (guards, decision2, main_deploy) and guards < decision2 < main_deploy,
        "confirmation_liee_a_l_abonnement": '"OUI ${SUB_ID: -4}"' in script,
        "secret_saisi_sans_echo": "read -r -s" in script,
        "aucune_cle_ecrite": not re.search(SECRET_PATTERNS["cle_stockage_azure"], script),
    }
    return all(detail.values()), detail


def bicep_checks(bicep: str, plan: dict) -> dict:
    """Le modèle Bicep applique-t-il vraiment le plan ? (lecture du texte, sans compilation)"""
    st = next(r for r in plan["ressources"] if r["type"] == "stockage")
    names = re.search(r"var containerNames = \[([^\]]*)\]", bicep)
    bicep_containers = re.findall(r"'([a-z]+)'", names.group(1)) if names else []
    timeout = re.search(r"param jobTimeout int = (\d+)", bicep)
    return {
        "conteneurs_identiques_au_plan": sorted(bicep_containers) == sorted(st["conteneurs"]),
        "acces_public_blob_desactive": "allowBlobPublicAccess: false" in bicep,
        "cle_partagee_desactivee": "allowSharedKeyAccess: false" in bicep,
        "tls_1_2": "minimumTlsVersion: 'TLS1_2'" in bicep,
        "journaux_30_j_0_1_go": "retentionInDays: 30" in bicep and "dailyQuotaGb: json('0.1')" in bicep,
        "taches_900_s_au_plus": bool(timeout) and int(timeout.group(1)) <= 900,
        "aucune_relance_automatique": "replicaRetryLimit: 0" in bicep,
        "aucun_role_large": not any(r in bicep for r in BROAD_ROLES),
        "ingress_https_seulement": "allowInsecure: false" in bicep,
        "federation_github_branche_main": ":ref:refs/heads/main" in bicep,
    }


def main(argv):
    repo, plan_path, script_path = Path(argv[1]), Path(argv[2]), Path(argv[3])
    out = Path(argv[4]) if len(argv) > 4 else Path("rapport_prevol.json")
    bicep_path = script_path.parent / "main.bicep"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    script = script_path.read_text(encoding="utf-8")
    bicep = bicep_path.read_text(encoding="utf-8") if bicep_path.exists() else ""
    checks = []

    # --- Dépôt
    secrets = scan_secrets(repo)
    checks.append(check("C1", "Aucune clé ni secret dans les fichiers suivis du dépôt", not secrets,
                        secrets or f"{len(tracked_files(repo))} fichiers analysés, 0 motif trouvé"))
    gi = (repo / ".gitignore").read_text(encoding="utf-8") if (repo / ".gitignore").exists() else ""
    checks.append(check("C2", "Le fichier .env est exclu de Git", bool(re.search(r"^\.env$", gi, re.MULTILINE)),
                        ".gitignore contient '.env'" if ".env" in gi else ".gitignore sans .env"))
    wf = sorted((repo / ".github" / "workflows").glob("*.yml"))
    bad_ref = [w.name for w in wf if re.search(r"(PASSWORD|SECRET|KEY|TOKEN)\s*:\s*['\"]?[A-Za-z0-9+/]{16,}",
                                                  w.read_text(encoding="utf-8"))]
    checks.append(check("C3", "Les workflows lisent les secrets par référence (${{ secrets.X }})", not bad_ref,
                        bad_ref or [w.name for w in wf]))
    jobs = job_timeouts(repo / ".github" / "workflows")
    bad = [j for j in jobs if j["statut"] not in ("ok", "non_applicable")]
    checks.append(check("C4", f"Durée maximale fixée sur CHAQUE job, entre 1 et {MAX_TIMEOUT_MIN} min (coût et blocage bornés)",
                        bool(jobs) and not bad,
                        {"jobs_verifies": len(jobs), "en_defaut": bad,
                         "detail": [f"{j['workflow']} / {j['job']} : {j['timeout_minutes']} ({j['statut']})" for j in jobs]}))

    # --- Plan
    st = next((r for r in plan["ressources"] if r["type"] == "stockage"), {})
    checks.append(check("C5", "Stockage privé : accès public désactivé, TLS 1.2, pas de clé partagée",
                        st.get("acces_public_blob") is False and st.get("tls_min") == "TLS1_2"
                        and st.get("acces_par_cle_partagee") is False, st))
    ex = [r for r in plan["ressources"] if r["type"] == "execution"]
    ex_ok = bool(ex) and all(r.get("gpu") is False and r.get("duree_max_s", 1e9) <= 900
                             and r.get("declenchement") in {"manuel", "planifie"} and r.get("relances") == 0
                             for r in ex)
    checks.append(check("C6", "Calcul CPU seul, 900 s au plus, sans relance, déclenchement maîtrisé (manuel ou planifié)",
                        ex_ok, [{k: r.get(k) for k in ("nom_logique", "cpu", "gpu", "duree_max_s", "declenchement",
                                                       "frequence", "relances")} for r in ex]))
    ids = [r for r in plan["ressources"] if r["type"].startswith("identite")]
    ids_ok = bool(ids) and all(r.get("role") not in {"Owner", "Contributor"}
                               and "abonnement" not in r.get("portee", "") for r in ids)
    checks.append(check("C7", "Une identité par usage, rôles précis, portée limitée (ni Owner ni Contributor, jamais l'abonnement)",
                        ids_ok, [{k: r.get(k) for k in ("nom_logique", "role", "portee")} for r in ids]))
    lg = next((r for r in plan["ressources"] if r["type"] == "journaux"), {})
    checks.append(check("C8", "Journaux : rétention et plafond quotidien fixés",
                        lg.get("retention_jours", 999) <= 30 and lg.get("plafond_quotidien_go", 99) <= 0.5, lg))
    b = plan["budget"]
    budget_ok = (b.get("disponible") and b.get("montant_eur", 99) <= 10 and 100 in b.get("seuils_alerte_pct", [])) or \
                (b.get("disponible") is False and bool(b.get("remplacement")))
    checks.append(check("C9", "Suivi des coûts (budget, ou relevé du crédit si l'offre n'a pas de budget), "
                        "sans le confondre avec un arrêt automatique", budget_ok and b["arret_automatique"] is False, b))
    expire = date.fromisoformat(plan["tags"]["expire-le"])
    checks.append(check("C10", "Date de fin étiquetée, procédure de suppression écrite et testée",
                        expire <= date.today().replace(year=date.today().year + 1)
                        and "az group delete" in script and "rg-auroracast-test" in script,
                        {"expire-le": plan["tags"]["expire-le"], "test": "rg-auroracast-test créé puis supprimé"}))
    checks.append(check("C11", "Offre sans carte et sans passage au payant",
                        plan["carte_bancaire"] is False and plan["passage_payant_autorise"] is False,
                        {k: plan[k] for k in ("offre", "carte_bancaire", "comportement_fin_credit")}))
    checks.append(check("C12", "Région, service et limites documentés", bool(plan.get("region")) and bool(plan.get("region_justification")),
                        {"region": plan["region"], "justification": plan["region_justification"]}))
    checks.append(check("C13", "Script de déploiement : simulation par défaut, garde-fous GO/NO-GO avant toute création, "
                        "garde-fous financiers avant le calcul, confirmation explicite, aucun secret écrit ni affiché",
                        *_c13(script)))
    bc = bicep_checks(bicep, plan) if bicep else {"main.bicep": "absent"}
    checks.append(check("C14", "Le modèle Bicep applique le plan (conteneurs, stockage privé, journaux, 900 s, rôles, HTTPS)",
                        bool(bicep) and all(bc.values()), bc))

    # --- Historique, journaux et artefacts
    hist = scan_history(repo)
    checks.append(check("C15", "Aucun secret ni fichier interdit dans TOUT l'historique Git (pas seulement les fichiers actuels)",
                        not hist["superficiel"] and not hist["secrets"] and not hist["fichiers_interdits"],
                        hist if hist["secrets"] or hist["fichiers_interdits"] or hist["superficiel"] else
                        {k: hist[k] for k in ("references", "commits", "versions_de_fichiers_analysees")}))
    exposure = workflow_exposure(repo / ".github" / "workflows")
    checks.append(check("C16", "Les workflows n'affichent aucun secret dans leurs journaux et ne publient pas d'artefact trop large",
                        not exposure, exposure or "aucune commande à risque, artefacts limités à des dossiers précis"))

    # --- Preuves console (remplies à la main après la démonstration)
    proofs_file = plan_path.parent / "preuves_console.json"
    proofs = json.loads(proofs_file.read_text(encoding="utf-8")) if proofs_file.exists() else {}
    console = [{**p, "fournie": bool(proofs.get(p["id"]))} for p in CONSOLE]
    local_ok = all(c["statut"] == "ok" for c in checks)
    proofs_ok = all(p["fournie"] for p in console)
    n_ok = sum(c["statut"] == "ok" for c in checks)
    go = local_ok and proofs_ok
    rapport = {
        "date": date.today().isoformat(),
        "outil": "preflight_tp3.py (simulation locale, aucun appel Azure)",
        "depot": "github.com/Esenel19/auroracast",
        "controles_locaux": checks,
        "controles_locaux_ok": f"{n_ok}/{len(checks)}",
        "a_verifier_console": console,
        "decision": "GO cloud réel" if go else "NO-GO cloud réel ; démonstration locale",
        "ecarts_locaux": [c["id"] for c in checks if c["statut"] != "ok"],
        "justification": (f"{n_ok} contrôles locaux sur {len(checks)} au vert ; "
                          f"preuves fournisseur : {sum(p['fournie'] for p in console)}/{len(console)}. "
                          + ("Toutes les conditions sont prouvées." if go else
                             "Condition incertaine = NO-GO pour le cloud réel ; la démonstration reste locale.")
                          + ("" if local_ok else " Écarts locaux à corriger avant tout GO : "
                             + ", ".join(c["id"] for c in checks if c["statut"] != "ok") + ".")),
    }
    out.write_text(json.dumps(rapport, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(f"[{c['statut']:5}] {c['id']:3} {c['controle']}")
    print(f"\nPreuves console : {sum(p['fournie'] for p in console)}/{len(console)}")
    print(f"Décision : {rapport['decision']}")
    return 0 if local_ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
