#!/usr/bin/env bash
# TP4B AuroraCast (étape 12) : prévol, audit, reproductibilité, incidents, restauration, audit qui échoue.
# À lancer depuis la racine du dépôt, dans Azure Cloud Shell (Bash). Durée : environ 5 minutes.
#
#   bash tp4b/lancer.sh
#
# Rien n'est créé sur Azure. Le CSV source n'est jamais modifié : tout se fait sur des copies.
set -uo pipefail          # pas de -e : certains codes retour non nuls sont ATTENDUS et enregistrés

CSV=tp4a/data/auroracast_kp.csv
P=preuves_tp4b
W=tp4b_travail
rm -rf "$P" "$W" outputs && mkdir -p "$P" "$W"

echo "== 3. Prévol sécurité et coût (identifiants masqués : seuls le nom, l'état et le type sont affichés)"
az account show --query "{abonnement:name, etat:state, type_utilisateur:user.type, cloud:environmentName}" --output json | tee "$P/prevol_compte.json"
python3 --version | tee "$P/prevol_python.txt"
echo "dossier : ~/${PWD#"$HOME"/}" | tee -a "$P/prevol_python.txt"
df -h "$HOME" | tail -1 | tee -a "$P/prevol_python.txt"     # stockage du shell (fichier de 5 Go, inclus dans Cloud Shell)

echo "== 4. Préparer et protéger l'état du TP4A"
cp "$CSV" "$P/input_reference.csv"
sha256sum "$CSV" | tee "$P/hash_input_avant.txt"
sha256sum tp4a/train_v1.py tp4b/train_cloud.py tp4b/audit_cloud.py | tee "$P/hash_code.txt"
python3 -m py_compile tp4a/train_v1.py tp4b/train_cloud.py tp4b/audit_cloud.py && echo "syntaxe OK"
python3 tp4b/train_cloud.py "$CSV" > "$P/entrainement_avant.json"
cp outputs/model.json "$P/model_avant.json"
cp outputs/metrics.json "$P/metrics_avant.json"

echo "== 5. Audit initial"
python3 tp4b/audit_cloud.py audit | tee "$P/audit_initial.json"
echo "== 6.4. Code retour de l'audit"
python3 tp4b/audit_cloud.py audit > /dev/null
echo "code retour audit : $?" | tee "$P/code_retour_audit.txt"

echo "== 7.0. Preuves préservées"
ls -lh "$P"
sha256sum "$CSV" "$P/input_reference.csv"

echo "== 7.1. Reproduire le calcul deux fois"
python3 tp4b/audit_cloud.py reproduce | tee "$P/reproductibilite.json"

echo "== 7.2. Incidents : 3 copies qui violent chacune une règle métier"
python3 tp4b/audit_cloud.py incident | tee "$P/incident.txt"
echo "code retour du test d'incident : ${PIPESTATUS[0]}" | tee -a "$P/incident.txt"
head -n 3 "$W/incident_R1_kp_superieur_au_max_24h.csv" | cut -c1-120
sha256sum "$CSV"

echo "== 7.3. Variation valide : f107 de la première ligne 76.9 -> 77.0"
cp "$CSV" "$W/variation_valide.csv"
python3 - "$W/variation_valide.csv" <<'PY'
import csv, sys
p = sys.argv[1]
with open(p, newline="", encoding="utf-8") as f:
    r = csv.DictReader(f); h = r.fieldnames; a = list(r)
a[0]["f107"] = "77.0" if a[0]["f107"] != "77.0" else "77.1"
with open(p, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=h, lineterminator="\n"); w.writeheader(); w.writerows(a)
PY
sha256sum "$CSV" "$W/variation_valide.csv" | tee "$P/variation_valide_hash.txt"
python3 tp4b/train_cloud.py "$W/variation_valide.csv" --provenance tp4a/data/auroracast_kp_provenance.json \
  --out "$W/out_variation" > /dev/null && echo "variation valide acceptée par les règles et l'entraînement" | tee -a "$P/variation_valide_hash.txt"

echo "== 7.4. Restaurer et auditer à nouveau"
python3 tp4b/audit_cloud.py restore | tee "$P/restauration.txt"
python3 tp4b/audit_cloud.py audit | tee "$P/audit_final.json"
sha256sum outputs/model.json "$P/model_avant.json" | tee -a "$P/restauration.txt"

echo "== 7.5. Un audit qui échoue : anciens artefacts, CSV modifié"
python3 tp4b/audit_cloud.py audit --input "$W/variation_valide.csv" > "$P/audit_echec.json"
echo "code retour : $?" | tee "$P/audit_echec_code.txt"
grep -E '"input_sha256_matches"|"input_matches_provenance"|"tous_vrais"' "$P/audit_echec.json"

echo "== Fin"
sha256sum tp4a/train_v1.py | tee "$P/hash_train_v1_apres.txt"
cmp -s <(head -1 "$P/hash_code.txt") "$P/hash_train_v1_apres.txt" && echo "train_v1.py intact"
cp -r "$W" "$P/travail" && rm -f "$P/travail/"*.csv "$P/input_reference.csv"   # CSV de 6,6 Mo : leurs empreintes suffisent
gzip -c "$W/incident_R1_kp_superieur_au_max_24h.csv" > "$P/incident_R1_kp_superieur_au_max_24h.csv.gz"  # 1 incident conservé
tar -czf tp4b_preuves.tar.gz "$P" && sha256sum tp4b_preuves.tar.gz
echo "À télécharger : tp4b_preuves.tar.gz"
