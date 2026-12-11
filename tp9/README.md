# Étape 19 (TP9) : démonstration complète

Deux temps :
- **`demo.py`**, en local : la démonstration rejouable des 7 points demandés ;
- **`lire_production.sh`**, dans Cloud Shell, en lecture seule : l'application réelle, telle qu'elle
  tourne.

Aucune ressource n'est créée.

## 1. Démonstration locale : `python tp9/demo.py` (~1 min)

Elle utilise le code de production (`src/auroracast`), une **vraie API uvicorn** et le CSV réel. Chaque
contrôle a son résultat **attendu écrit avant**, comparé à l'obtenu. Sortie :
[`sortie_demo.txt`](sortie_demo.txt) ; détail : `demo.json`.

**Résultat : 21 contrôles conformes sur 21** (11/12/2026).

| Partie | Ce qu'on montre | Résultat |
| --- | --- | --- |
| **A. Prévisions** | les 3 forêts de production servies par `/api/previsions` et `/api/models` ; prédiction à la demande | 3 × `DATA_OK` ; seuils 0,31 / 0,26 / 0,30 ; version et empreinte servies ; tempête 96 % (alerte), calme 0 % |
| **B. Calibration** | fiabilité sur le test 2024+ (étape 17), dérive des 90 derniers jours (étape 18) | ECE 0,018 / 0,029 / 0,050 ; pire classe à 24 h : 0,75 annoncé pour 0,85 observé ; dérive −0,2 / −1,6 / −1,3 pt, pas d'alerte |
| **C. Seuil** | seuils de production = décision figée ; un seuil retouché est détecté | identiques ; retouche du 24 h détectée ; au seuil 0,26 : rappel 0,76 > précision 0,56 |
| **D. Coupure de collecte** | la **vraie** coupure du 05 au 16/11/2026, rejouée | 07/11 15:00 (dernière tranche le 05/11) : 3 × `PREDICTION_UNAVAILABLE`, là où, sans les états, les mêmes modèles auraient affiché 0,4 % / 9 % / 21 % sans rien signaler ; 10/11 : 3 × `DATA_INCOMPLETE` (vent solaire absent) |
| **E. Données périmées** | la prévision du 08/12 relue **aujourd'hui** par l'API ; vieillissement selon l'âge des données | 3 × `PREDICTION_UNAVAILABLE` (85 h), santé « dégradé » ; à 1 h tout OK, à 5 h tout STALE, à 7 h le 6 h tombe, à 30 h le 24 h, à 50 h le 48 h |
| **F. Restauration d'un modèle** | fichier 24 h tronqué, puis restauré depuis la sauvegarde | seul le 24 h tombe, API en vie ; après restauration, même SHA-256 et mêmes probabilités |
| **G. Nettoyage** | serveurs, ports, dossier temporaire, dépôt, cloud | tout arrêté et supprimé, aucun fichier parasite, aucun appel à Azure ni à Neon |

**Premier essai : 20 sur 21** ([`sortie_demo_essai1.txt`](sortie_demo_essai1.txt)). L'écart venait de
**mon attendu**, pas du code. J'avais étiqueté « +5 h » un instant où les données avaient en réalité
6 h. Le contrôle compte maintenant explicitement **l'âge des données**, et le palier de 7 h a été
ajouté. La règle n'a pas été modifiée.

**Défaut trouvé en préparant la démonstration, et corrigé** : l'API chargeait les modèles sans
protection. Un fichier corrompu aurait fait tomber `/api/health`, `/api/models` et `/api/predict`
(erreur 500), alors que l'étape 18 ne protégeait que la prévision. Désormais, un fichier illisible est
écarté et listé dans `/api/health` (`modeles_illisibles`). C'est couvert par un test de
`tests/test_api.py`, et la partie F le montre.

## 2. Production, en lecture seule : `bash tp9/lire_production.sh` (Cloud Shell)

Le script retrouve l'application, interroge `/api/health`, `/api/previsions` et `/api/models` (GET
seulement), résume l'état de chaque horizon, puis liste les dernières exécutions des tâches
planifiées. Archive : `preuves_tp9.tar.gz`.

Ce qu'on doit y voir :
- l'**image** du dernier déploiement, avec les états de fraîcheur ;
- des **forêts aux 3 horizons** dès le premier entraînement qui suit le 11/12 ;
- l'avertissement « `f107` absent », réel depuis le 31/10 (collecte GFZ non planifiée).

## 3. Déroulé conseillé pour la présentation (≈ 10 min)

1. **Problème** : des prévisions probabilistes **fiables** à 3 horizons, des données **disponibles à
   temps**, des probabilités **calibrées**.
2. **A** : l'application et l'API, avec une probabilité, un seuil, une classe, une version et un état
   par horizon.
3. **B et C** : la calibration (la forêt est calibrée, l'écart de 2025 était une dérive) et le seuil
   (figé sur 6 années, avant la lecture du test).
4. **D et E** : la coupure de novembre. Avant, l'application affichait des probabilités sans rien
   dire ; maintenant, elle répond « indisponible » ou « incomplet ».
5. **F** : un modèle cassé n'emporte pas les autres, et la restauration est vérifiée par empreinte.
6. **G** : on laisse tout propre.
7. **Limites** : le Kp définitif et OMNI sont utilisés à l'apprentissage (problème C) ; le test
   2024+ avait déjà été vu (seul un test prospectif est vierge) ; la règle de dérive n'est pas un
   test statistique.
