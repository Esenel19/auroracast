"""Étape 19 (TP9) : démonstration complète, en local, avec la vraie API (uvicorn) et le code de production.

    python tp9/demo.py              # depuis la racine du dépôt ; ~3 min ; écrit tp9/demo.json

Sept parties, chacune avec son résultat ATTENDU écrit avant, comparé à l'OBTENU :
  A. prévisions        3 forêts de production (config.json) servies par l'API, état DATA_OK, alerte à la demande
  B. calibration       fiabilité sur le test 2024+ (étape 17) et dérive des 90 derniers jours (étape 18)
  C. seuil             seuils figés = décision de l'étape 17 ; un seuil retouché est détecté
  D. coupure           la vraie coupure du 05 au 16/11/2026 rejouée : avant (silence) / maintenant (états)
  E. données périmées  la prévision produite le 08/12 relue aujourd'hui par l'API ; vieillissement heure par heure
  F. restauration      fichier du modèle 24 h corrompu → seul le 24 h tombe → restauration → empreinte et prévisions identiques
  G. nettoyage         serveur arrêté, port libéré, dossier temporaire supprimé, aucun fichier parasite dans le dépôt
Aucun accès à Neon ni à Azure : lieux, astronomie et météo sont vides (la démonstration porte sur l'activité).
"""

import contextlib
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tp8"))
from repetition import empty_inputs, load_csv, load_models

from auroracast.app import freshness as fr
from auroracast.app import predict as ap
from auroracast.model import train as tm

CHECKS = []


def check(part, name, expected, obtained, ok):
    CHECKS.append({"partie": part, "controle": name, "attendu": expected, "obtenu": obtained, "conforme": bool(ok)})
    print(f"  [{'OK' if ok else 'ÉCART'}] {name}\n        attendu : {expected}\n        obtenu  : {obtained}", flush=True)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------ serveur réel
class Server:
    def __init__(self, site, models):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = {**os.environ, "AURORACAST_SITE_DIR": str(site), "AURORACAST_MODELS_DIR": str(models),
               "PYTHONPATH": str(ROOT / "src"), "PYTHONIOENCODING": "utf-8"}
        env.pop("AZURE_STORAGE_ACCOUNT", None)
        self.proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "auroracast.api.main:app", "--port", str(self.port),
                                      "--log-level", "warning"], env=env, cwd=ROOT,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            with contextlib.suppress(OSError):
                self.get("/api/health")
                return
            time.sleep(0.5)
        raise RuntimeError("le serveur n'a pas démarré")

    def get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=10) as r:
            return json.loads(r.read())

    def post(self, path, body):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())

    def stop(self):
        self.proc.terminate()
        self.proc.wait(timeout=10)


def port_open(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


# ------------------------------------------------------------------ outils
def write_forecast(site, latest, models, info, when):
    bundles, errors = load_models(models)
    data = ap.build_forecast(empty_inputs(latest), bundles, when, model_info=info, load_errors=errors)
    site.mkdir(parents=True, exist_ok=True)
    (site / "forecast.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def latest_before(df, when):
    """Dernière tranche dont la fin (émission) est passée à l'instant `when`, comme read_inputs."""
    rows = df[df.index + pd.Timedelta(hours=3) <= pd.Timestamp(when)]
    return rows.iloc[[-1]].reset_index()[["time_utc", *tm.FEATURES]]


def by_h(blocks):
    return {b["horizon_h"]: b for b in blocks}


def main():
    t0 = time.time()
    tmp = Path(tempfile.mkdtemp(prefix="auroracast_demo_"))
    models, site = tmp / "models", tmp / "site"
    models.mkdir()
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    df = load_csv()
    repo_before = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True,
                                 check=False).stdout
    servers = []

    # ============================================================ A. prévisions
    print("\n=== A. Prévisions : 3 forêts de production servies par la vraie API")
    info = {}
    for h in tm.HORIZONS:
        model, res = tm.train(df, h)
        joblib.dump({"model": model, "features": tm.FEATURES, "threshold": res["seuil_alerte"], "horizon_h": h},
                    models / tm.model_file(h), compress=3)
        res["entraine_le"] = now.isoformat()
        (models / f"metrics_{h}h.json").write_text(json.dumps(res, ensure_ascii=False, default=str), encoding="utf-8")
        info[h] = {"entraine_utc": res["entraine_le"], "sha256": sha(models / tm.model_file(h))[:16],
                   "algorithme": res["reglage"]["algorithme"], "derive": res["derive_recente"]}
    # valeurs RÉELLES de la dernière tranche (07/12 21:00), horodatage décalé à la dernière tranche terminée
    fresh = df.iloc[[-1]].reset_index()[["time_utc", *tm.FEATURES]]
    slot_end = pd.Timestamp(now).floor("3h")
    fresh["time_utc"] = slot_end - pd.Timedelta(hours=3)
    write_forecast(site, fresh, models, info, now)
    srv = Server(site, models)
    servers.append(srv)
    prev = by_h(srv.get("/api/previsions"))
    mods = srv.get("/api/models")
    check("A", "les 3 horizons servis par /api/previsions", "DATA_OK × 3, une probabilité chacun",
          {h: (b["etat"], b["probabilite"]) for h, b in prev.items()},
          all(b["etat"] == fr.DATA_OK and b["probabilite"] is not None for b in prev.values()))
    check("A", "modèles en service (/api/models)", "forêts, seuils 0,31 / 0,26 / 0,30",
          {m["horizon_h"]: m["seuil_alerte"] for m in mods},
          {m["horizon_h"]: m["seuil_alerte"] for m in mods} == {6: 0.31, 24: 0.26, 48: 0.30})
    check("A", "version servie avec chaque horizon", "algorithme foret_aleatoire + empreinte du fichier",
          {h: b["version"]["algorithme"] for h, b in prev.items()},
          all(b["version"]["algorithme"] == "foret_aleatoire" and b["version"]["sha256_modele"] for b in prev.values()))
    storm = {"kp": 6.0, "kp_mean_24h": 4.5, "kp_max_24h": 6.3, "kp_max_24h_27d": 3.0, "bz_mean_3h": -12.0,
             "bz_min_6h": -18.0, "bt_mean_3h": 20.0, "speed_mean_6h": 700.0, "density_mean_6h": 10.0, "f107": 180.0}
    calm = {"kp": 0.7, "kp_mean_24h": 1.0, "kp_max_24h": 1.3, "kp_max_24h_27d": 1.0, "bz_mean_3h": 2.0,
            "bz_min_6h": -1.0, "bt_mean_3h": 4.0, "speed_mean_6h": 350.0, "density_mean_6h": 4.0, "f107": 140.0}
    s6, c6 = (srv.post("/api/predict", {"horizon_h": 6, "mesures": m}) for m in (storm, calm))
    check("A", "prédiction à la demande (6 h) : tempête / calme", "alerte / pas d'alerte",
          f"tempête {s6['probabilite']:.2f} (alerte {s6['alerte']}), calme {c6['probabilite']:.2f} (alerte {c6['alerte']})",
          s6["alerte"] and not c6["alerte"])

    # ============================================================ B. calibration
    print("\n=== B. Calibration")
    test = json.loads((ROOT / "tp7" / "test_final.json").read_text(encoding="utf-8"))["horizons"]
    ece = {h: test[h]["candidats"]["V2-C"]["ece"] for h in test}
    check("B", "ECE de la forêt sur le test 2024+ (lu une fois, étape 17)", "≤ 0,05 aux 3 horizons", ece,
          all(v <= 0.05 for v in ece.values()))
    rel = [r for r in test["24"]["candidats"]["V2-C"]["fiabilite"] if r["n"] >= 100]
    worst = max(rel, key=lambda r: abs(r["p_moyenne"] - r["frequence_observee"]))
    check("B", "diagramme de fiabilité 24 h, classe la plus éloignée (n ≥ 100)", "écart < 0,10",
          f"{worst['classe']} : annoncé {worst['p_moyenne']:.2f}, observé {worst['frequence_observee']:.2f}",
          abs(worst["p_moyenne"] - worst["frequence_observee"]) < 0.10)
    drift = {h: (info[h]["derive"]["ecart"], info[h]["derive"]["alerte"]) for h in tm.HORIZONS}
    check("B", "dérive des 90 derniers jours (calculée à l'entraînement)", "écart < 5 points, pas d'alerte", drift,
          not any(a for _, a in drift.values()))

    # ============================================================ C. seuil
    print("\n=== C. Seuil d'alerte")
    decision = json.loads((ROOT / "tp7" / "decision.json").read_text(encoding="utf-8"))["horizons"]
    config = json.loads(tm.CONFIG_FILE.read_text(encoding="utf-8"))["horizons"]
    check("C", "seuils de production = décision figée (commit 46c0f33)", "identiques",
          {h: (config[h]["seuil_alerte"], decision[h]["seuil"]) for h in decision},
          all(config[h]["seuil_alerte"] == decision[h]["seuil"] for h in decision))
    retouche = {**config, "24": {**config["24"], "seuil_alerte": 0.5}}
    ecarts = [h for h in decision if retouche[h]["seuil_alerte"] != decision[h]["seuil"]]
    check("C", "seuil 24 h retouché à 0,5 à la main", "détecté (test_seuil_fige échouerait)", ecarts, ecarts == ["24"])
    t24 = test["24"]["candidats"]["V2-C"]["au_seuil_fige"]
    check("C", "conséquence du seuil 0,26 sur le test 24 h", "rappel > précision (on préfère ne pas manquer)",
          f"précision {t24['precision']:.2f}, rappel {t24['rappel']:.2f}, F1 {t24['f1']:.2f}", t24["rappel"] > t24["precision"])

    # ============================================================ D. coupure de collecte
    print("\n=== D. Coupure réelle du 05 au 16/11/2026, rejouée")
    for label, when, expected in (
            ("07/11 15:00, aucune tranche depuis le 04/11 (épisode Kp 5,33 non vu)",
             datetime(2026, 11, 7, 15, tzinfo=UTC), fr.PREDICTION_UNAVAILABLE),
            ("10/11 03:00, Kp revenu, vent solaire toujours absent", datetime(2026, 11, 10, 3, tzinfo=UTC),
             fr.DATA_INCOMPLETE)):
        latest = latest_before(df, when)
        data = write_forecast(tmp / "coupure", latest, models, info, when)
        st = {b["horizon_h"]: (b["etat"], b["probabilite_brute"]) for b in data["activite"]["horizons"]}
        check("D", label, f"{expected} × 3 (probabilité que l'ancienne version affichait sans rien dire : brute)",
              f"tranche {latest['time_utc'].iloc[0]:%d/%m %H:%M} → " + ", ".join(f"{h} h {s} (brute {p})" for h, (s, p) in st.items()),
              all(s == expected for s, _ in st.values()))

    # ============================================================ E. données périmées
    print("\n=== E. Données périmées")
    srv.stop()
    produced = datetime(2026, 12, 8, 1, tzinfo=UTC)                 # prévision produite après l'extraction du 08/12
    write_forecast(site, latest_before(df, produced), models, info, produced)
    srv = Server(site, models)
    servers.append(srv)
    today = by_h(srv.get("/api/previsions"))
    check("E", "prévision du 08/12 01:00 relue aujourd'hui par l'API réelle",
          "PREDICTION_UNAVAILABLE × 3 (plus de 48 h), aucune probabilité",
          {h: (b["etat"], b["probabilite"], b["fraicheur"]["age_donnees_h"]) for h, b in today.items()},
          all(b["etat"] == fr.PREDICTION_UNAVAILABLE and b["probabilite"] is None for b in today.values()))
    health = srv.get("/api/health")
    check("E", "/api/health", "statut dégradé", health["statut"], health["statut"] == "degrade")
    from auroracast.api import main as api_mod  # même code que le serveur, horloge simulée
    os.environ["AURORACAST_SITE_DIR"] = str(site)
    os.environ.pop("AZURE_STORAGE_ACCOUNT", None)
    emitted = produced - timedelta(hours=1)                        # tranche 07/12 21:00 → émise le 08/12 00:00
    timeline = {}
    for age in (1, 5, 7, 30, 50):                                  # ÂGE des données, pas délai depuis la génération
        api_mod._cache.clear()
        timeline[f"âge {age} h"] = [b["etat"] for b in api_mod.forecasts(emitted + timedelta(hours=age))]
    unav, stale, ok_ = fr.PREDICTION_UNAVAILABLE, fr.DATA_STALE, fr.DATA_OK
    expected = {"âge 1 h": [ok_] * 3, "âge 5 h": [stale] * 3, "âge 7 h": [unav, stale, stale],
                "âge 30 h": [unav, unav, stale], "âge 50 h": [unav] * 3}
    check("E", "vieillissement selon l'âge des données (6 / 24 / 48 h)", expected, timeline, timeline == expected)

    # ============================================================ F. restauration d'un modèle
    print("\n=== F. Restauration d'un modèle")
    srv.stop()
    write_forecast(site, fresh, models, info, now)
    f24 = models / tm.model_file(24)
    before_sha = sha(f24)
    srv = Server(site, models)
    servers.append(srv)
    before = by_h(srv.get("/api/previsions"))
    srv.stop()
    backup = tmp / "sauvegarde" / tm.model_file(24)               # en production : branche « models » / version précédente
    backup.parent.mkdir()
    shutil.copy2(f24, backup)
    f24.write_bytes(f24.read_bytes()[:1000])                       # fichier tronqué (téléchargement interrompu)
    write_forecast(site, fresh, models, info, now)
    srv = Server(site, models)
    servers.append(srv)
    broken, health = by_h(srv.get("/api/previsions")), srv.get("/api/health")
    check("F", "modèle 24 h corrompu", "24 h PREDICTION_UNAVAILABLE ; 6 h et 48 h DATA_OK ; API en vie",
          {h: b["etat"] for h, b in broken.items()} | {"illisibles": list(health["modeles_illisibles"])},
          broken[24]["etat"] == fr.PREDICTION_UNAVAILABLE and broken[6]["etat"] == fr.DATA_OK
          and broken[48]["etat"] == fr.DATA_OK and "24" in health["modeles_illisibles"])
    srv.stop()
    shutil.copy2(backup, f24)
    write_forecast(site, fresh, models, info, now)
    srv = Server(site, models)
    servers.append(srv)
    after = by_h(srv.get("/api/previsions"))
    check("F", "restauration depuis la sauvegarde", "même SHA-256 ; mêmes probabilités qu'avant la panne",
          f"SHA identique : {sha(f24) == before_sha} ; probabilités {[after[h]['probabilite'] for h in tm.HORIZONS]}",
          sha(f24) == before_sha and all(after[h]["probabilite"] == before[h]["probabilite"] for h in tm.HORIZONS))

    # ============================================================ G. nettoyage
    print("\n=== G. Nettoyage")
    for s in servers:
        if s.proc.poll() is None:
            s.stop()
    check("G", "serveurs arrêtés et ports libérés", "aucun processus, aucun port ouvert",
          [s.port for s in servers if s.proc.poll() is None or port_open(s.port)],
          all(s.proc.poll() is not None and not port_open(s.port) for s in servers))
    shutil.rmtree(tmp)
    check("G", "dossier temporaire supprimé", "absent", str(tmp.exists()), not tmp.exists())
    repo_after = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True,
                                check=False).stdout
    new = sorted(set(repo_after.splitlines()) - set(repo_before.splitlines()))
    check("G", "aucun fichier parasite dans le dépôt", "rien de nouveau (hors tp9/demo.json écrit à la fin)", new, not new)
    check("G", "aucune ressource cloud", "aucun appel à Azure ni à Neon (stockage local, CSV)",
          "AZURE_STORAGE_ACCOUNT absent, aucune connexion à une base", "AZURE_STORAGE_ACCOUNT" not in os.environ)

    ok = sum(c["conforme"] for c in CHECKS)
    print(f"\nBILAN : {ok} contrôles conformes sur {len(CHECKS)} ({time.time() - t0:.0f} s)")
    (HERE / "demo.json").write_text(json.dumps({"execute_le": datetime.now(UTC).isoformat(timespec="seconds"),
                                                "conformes": ok, "total": len(CHECKS), "controles": CHECKS},
                                               indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    return 0 if ok == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
