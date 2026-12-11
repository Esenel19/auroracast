#!/usr/bin/env bash
# TP4B AuroraCast, étape 13 : les 9 scénarios d'incident, dans Azure Cloud Shell (Bash), ~ 3 min.
#
#   bash tp4b/lancer_scenarios.sh
#
# Rien n'est créé sur Azure. Le CSV source n'est jamais modifié : chaque scénario part d'une copie.
set -uo pipefail

P=preuves_tp4b_scenarios
rm -rf "$P" tp4b_travail/scenarios && mkdir -p "$P"

echo "== Prévol (identifiants masqués)"
az account show --query "{abonnement:name, etat:state, type_utilisateur:user.type}" --output json | tee "$P/prevol_compte.json"
python3 --version | tee "$P/prevol_python.txt"
git log --oneline -1 | tee "$P/version_code.txt"
sha256sum tp4a/data/auroracast_kp.csv tp4a/train_v1.py tp4b/train_cloud.py tp4b/audit_cloud.py tp4b/scenarios.py | tee "$P/empreintes.txt"

echo "== Les 9 scénarios"
python3 tp4b/scenarios.py --out "$P" 2>&1 | tee "$P/sortie.txt"
echo "code retour des scénarios : ${PIPESTATUS[0]}" | tee -a "$P/sortie.txt"

echo "== Fin"
sha256sum tp4a/data/auroracast_kp.csv tp4a/train_v1.py | tee "$P/empreintes_apres.txt"
gzip -c tp4b_travail/scenarios/s7.csv > "$P/incident_s7_mauvais_horizon.csv.gz"     # un incident conservé
cp -r tp4b_travail/scenarios/s9_seuil_modifie "$P/s9_seuil_modifie"
tar -czf tp4b_scenarios.tar.gz "$P" && sha256sum tp4b_scenarios.tar.gz
echo "À télécharger : auroracast/tp4b_scenarios.tar.gz"
