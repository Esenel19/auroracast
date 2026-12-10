#!/usr/bin/env bash
# Les 4 expériences guidées du TP4A, adaptées à AuroraCast (étape 11). À lancer depuis la
# racine du dépôt, dans Azure Cloud Shell (Bash). Durée : environ 4 minutes.
#
#   bash tp4a/experiences/lancer.sh
#
# Le script train_v1.py n'est JAMAIS modifié : chaque expérience change UNE chose par une
# option de la ligne de commande, et écrit dans son propre dossier experiences/<nom>/.
set -euo pipefail

CSV=tp4a/data/auroracast_kp.csv
OUT=experiences
mkdir -p "$OUT"

echo "== Préparation : version de référence protégée"
sha256sum tp4a/train_v1.py "$CSV" | tee "$OUT/empreintes_avant.txt"
python3 tp4a/export_dataset.py --verifier > "$OUT/verification_csv.json"

echo "== Référence (taux 0,5, 12 variables)"
python3 tp4a/train_v1.py "$CSV" --out "$OUT/reference"

echo "== A — taux d'apprentissage : 0,05 puis 5 (référence : 0,5)"
python3 tp4a/train_v1.py "$CSV" --taux 0.05 --out "$OUT/A_taux_0.05"
python3 tp4a/train_v1.py "$CSV" --taux 5 --out "$OUT/A_taux_5" || echo "taux 5 : entraînement refusé (voir ci-dessus)"

echo "== B — retirer f107 (variable dont la date de disponibilité posait problème)"
python3 tp4a/train_v1.py "$CSV" --sans f107 --out "$OUT/B_sans_f107"

echo "== C — donnée invalide : Kp = -3 sur la première ligne de données"
python3 - "$CSV" "$OUT/C_invalide.csv" <<'PY'
import csv, sys
with open(sys.argv[1], newline="", encoding="utf-8") as f:
    rows = list(csv.reader(f))
rows[1][rows[0].index("kp")] = "-3"
with open(sys.argv[2], "w", newline="", encoding="utf-8") as f:
    csv.writer(f, lineterminator="\n").writerows(rows)
PY
if python3 tp4a/train_v1.py "$OUT/C_invalide.csv" --out "$OUT/C_invalide" 2> "$OUT/C_erreur.txt"; then
  echo "ANOMALIE : le CSV invalide a été accepté" && exit 1
fi
cat "$OUT/C_erreur.txt"
echo "Restauration : le CSV d'origine est toujours accepté"
python3 tp4a/train_v1.py "$CSV" --iterations 1 --out "$OUT/C_restauration" > /dev/null && echo "restauration OK"

echo "== D — autre référence : fréquence de Kp >= 4 sachant le Kp actuel"
python3 tp4a/experiences/baseline_kp.py "$CSV" --out "$OUT/D_baseline_kp.json"

echo "== Bilan"
python3 tp4a/experiences/bilan.py "$OUT"
sha256sum tp4a/train_v1.py | tee "$OUT/empreintes_apres.txt"
cmp -s <(head -1 "$OUT/empreintes_avant.txt") "$OUT/empreintes_apres.txt" && echo "train_v1.py intact"
tar -czf experiences.tar.gz "$OUT" && sha256sum experiences.tar.gz
echo "À télécharger : experiences.tar.gz"
