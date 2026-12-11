#!/usr/bin/env bash
# Étape 19 : lecture SEULE de l'application en production, dans Azure Cloud Shell (Bash), ~ 1 min.
#
#   bash tp9/lire_production.sh
#
# Aucune ressource créée ni modifiée : uniquement des « az … show / list » et des requêtes GET.
set -uo pipefail
P=preuves_tp9
rm -rf "$P" && mkdir -p "$P"

echo "== Prévol (identifiants masqués)"
az account show --query "{abonnement:name, etat:state}" -o json | tee "$P/prevol_compte.json"
git log --oneline -1 | tee "$P/version_code.txt"

echo "== Application"
RG=$(az containerapp list --query "[?name=='ca-auroracast-api'].resourceGroup | [0]" -o tsv)
URL=$(az containerapp show -n ca-auroracast-api -g "$RG" --query properties.configuration.ingress.fqdn -o tsv)
IMG=$(az containerapp show -n ca-auroracast-api -g "$RG" --query "properties.template.containers[0].image" -o tsv)
echo "image en service : ${IMG##*/}" | tee "$P/image.txt"
[ -n "$URL" ] || { echo "Application introuvable"; exit 1; }

echo "== API (GET)"
for route in api/health api/previsions api/models; do
  f="$P/$(echo "$route" | tr / _).json"
  for i in $(seq 1 10); do curl -fsS "https://$URL/$route" -o "$f" && break; sleep 6; done   # démarrage à froid
  echo "-- /$route"; python3 -m json.tool "$f" | head -60
done

echo "== Résumé par horizon"
python3 - "$P" <<'PY' | tee "$P/resume.txt"
import json, sys
p = sys.argv[1]
for b in json.load(open(f"{p}/api_previsions.json")):
    v = b.get("version") or {}
    prob = "—" if b["probabilite"] is None else f"{b['probabilite']:.0%}"
    print(f"{b['horizon_h']:>2} h  {b['etat']:<23} p = {prob:<5} seuil {b['seuil_alerte']}  "
          f"modèle {v.get('algorithme')} entraîné {str(v.get('entraine_utc'))[:16]}  âge données {b['fraicheur']['age_donnees_h']} h")
    for w in b["avertissements"]:
        print(f"      ! {w}")
h = json.load(open(f"{p}/api_health.json"))
print("santé :", h["statut"], h.get("etats"), "illisibles :", h.get("modeles_illisibles"))
PY

echo "== Dernières exécutions des tâches planifiées"
for job in $(az containerapp job list -g "$RG" --query "[].name" -o tsv); do
  az containerapp job execution list -n "$job" -g "$RG" \
    --query "[0:3].{tache:'$job', debut:properties.startTime, etat:properties.status}" -o table
done | tee "$P/taches.txt"

tar czf preuves_tp9.tar.gz "$P" && sha256sum preuves_tp9.tar.gz
echo "Télécharger preuves_tp9.tar.gz (Gérer les fichiers > Télécharger)."
