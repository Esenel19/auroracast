# Les 4 expériences du TP4A dans Azure Cloud Shell (étape 11)

**Date** : 10/12/2026. **Environnement** : Azure Cloud Shell (Bash), session éphémère, **0 €**, aucune ressource Azure créée.
**Code** : commit `a91904e`. **Commande unique** : `bash tp4a/experiences/lancer.sh`.
**Données** : `tp4a/data/auroracast_kp.csv`, SHA-256 `9cdbdb3b…cdaf6c8`, identique à l'étape 10.
**Règle** : `train_v1.py` n'est jamais modifié ; chaque expérience change **une seule chose** par une option.
Empreinte de `train_v1.py` avant et après : `b06aa6a9bc59091270ca2a73f1a30d600ecdcb43dfb8c42114349822569a142c`, d'où le message « train_v1.py intact ».

Mêmes chiffres, au millième près, que ma répétition locale sous Windows : le calcul est déterministe (pas de hasard, lot complet).

## Résultats (validation 2022-2023, horizon 24 h, événement Kp ≥ 4)

| Expérience | PR AUC | Brier | log-loss | F1 | coût final | norme du gradient |
| --- | --- | --- | --- | --- | --- | --- |
| A — taux 0,05 | 0,5953 | 0,1625 | 0,5051 | 0,5679 | 0,3588 | 2,14e-02 |
| **A — taux 0,5 (référence V1)** | **0,5975** | 0,1628 | 0,5092 | 0,5668 | **0,3554** | **3,89e-04** |
| A — taux 5 | 0,4926 | 0,2047 | 0,6353 | 0,5023 | 0,4295 | 2,47e-01 |
| B — sans `f107` | 0,5972 | 0,1635 | 0,5121 | 0,5676 | | |
| D — fréquence sachant le Kp actuel | 0,5060 | 0,1737 | 0,5364 | 0,5127 | | |
| Réf. fréquence historique | 0,2802 | 0,2127 | 0,6266 | 0,0000 | | |
| Réf. climatologie mensuelle | 0,3151 | 0,2116 | 0,6263 | 0,3912 | | |

Sur 400 itérations, coût et norme du gradient mesurés sur l'apprentissage ; métriques sur la validation.

## Lecture

**A — Taux d'apprentissage.** Le taux règle la taille du pas de la descente de gradient.
- **0,05 (trop petit)** : après 400 itérations, la norme du gradient vaut encore 0,021, 55 fois plus qu'avec 0,5. La descente **n'a pas fini** de converger et le coût reste plus haut (0,3588 contre 0,3554). Les métriques de validation restent proches, car le modèle est déjà « à peu près » au bon endroit ; un Brier et une log-loss légèrement meilleurs viennent de poids moins extrêmes, pas d'un meilleur apprentissage.
- **5 (trop grand)** : les pas dépassent le minimum, la descente **oscille** (gradient 0,25, 600 fois la référence) et le coût remonte à 0,43. Le modèle se dégrade nettement : PR AUC 0,49 contre 0,60.
- **0,5 est le bon réglage** : coût le plus bas et gradient presque nul. Une seule exécution ne suffit pas à juger d'un taux : il faut regarder **l'historique de convergence** (dans `metrics.json`), pas seulement le score final.

**B — Retirer `f107`.** C'est la variable dont la date de disponibilité posait problème (problème E de la fiche) et elle est **vide en temps réel depuis le 31/10/2026**. Sans elle : PR AUC 0,5972 contre 0,5975, Brier 0,1635 contre 0,1628. La perte est **négligeable** (moins de 0,001). Puisqu'elle n'apporte presque rien et qu'elle est fragile en exploitation, c'est un argument pour la retirer de V2 (à confirmer en TP6 sur les autres horizons).

**C — Donnée invalide.** Un Kp de −3 placé sur la première ligne est **refusé avant tout calcul** : « Ligne 2 : kp = -3 hors des bornes physiques [0, 9]. Aucun entraînement, aucun fichier écrit. » Le dossier de sortie n'existe pas. Le CSV d'origine est ensuite de nouveau accepté (restauration). Le contrôle bloque bien, et dit **où** et **pourquoi**.

**D — Une référence plus exigeante.** La fréquence historique ne regarde rien de la situation ; ici, on regarde **le Kp actuel** :

| Kp actuel | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Part suivie d'un Kp ≥ 4 en 24 h | 6 % | 11 % | 20 % | 41 % | 69 % | 87 % | 95 % | 100 % | 100 % |

Cette table de 9 cases, sans aucun calcul de gradient, atteint déjà une PR AUC de 0,51 (contre 0,28). **L'essentiel du signal est la persistance de l'activité.** V1 reste meilleur sur toutes les métriques (PR AUC +0,09, Brier −0,011, F1 +0,05) : les 11 autres variables (vent solaire, Bz, récurrence à 27 jours…) apportent un gain réel, mais **modeste**. C'est la référence à battre dans les TP suivants, plutôt que la fréquence historique, trop facile.

## Limites

- Une seule coupure (validation 2022-2023), un seul horizon (24 h) ; le test 2024 n'est pas utilisé.
- Les écarts de quelques millièmes (B) ne sont pas testés statistiquement ; ils indiquent seulement l'ordre de grandeur.
- Les probabilités ne sont pas encore calibrées (TP6).

## Fichiers

Archive téléchargée depuis Cloud Shell : [`experiences.tar.gz`](experiences.tar.gz) (1,2 Mo, empreinte vérifiée après téléchargement), SHA-256 `a6626d0d7a2577f3650aa2edbf1f37b3b7080300a6e1a043d1218003bd250330`
(tous les `metrics.json` et `model.json`, le CSV invalide, le message d'erreur, les empreintes avant et après).
