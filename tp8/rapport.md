# Étape 18 (TP8) : états de fraîcheur et API par horizon

**Date** : 11/12/2026. Code de production modifié (`src/auroracast/`), tests à jour (285 réussis),
répétition locale sur le CSV réel. Aucune ressource cloud créée ; le déploiement passe par la CI
habituelle.

Le problème de départ (étape 5) : pendant la coupure du 05 au 16/11, l'application continuait
d'afficher une probabilité **sans rien signaler**. Le vent solaire manquant était remplacé par la
médiane, et une prévision vieille de plusieurs jours restait affichée comme si elle était fraîche.

## 1. Les quatre états ([`freshness.py`](../src/auroracast/app/freshness.py))

| État | Quand | Probabilité servie ? |
| --- | --- | --- |
| `DATA_OK` | dernière tranche de Kp émise il y a **moins de 4 h**, variables présentes | oui |
| `DATA_INCOMPLETE` | une ou plusieurs variables du vent solaire ou de l'historique du Kp absentes : le modèle les a remplacées par la médiane de l'apprentissage | oui, avec avertissement |
| `DATA_STALE` | dernière tranche émise il y a **plus de 4 h** (au moins une collecte manquée), mais moins que l'horizon | oui, avec avertissement |
| `PREDICTION_UNAVAILABLE` | modèle absent ou illisible, **Kp actuel absent**, tranche dans le futur, ou données plus vieilles que l'horizon (la fenêtre prévue est déjà écoulée) | **non** (`probabilite = null`, activité « inconnue », jamais de vert) |

**Pourquoi ces seuils** (délais mesurés à l'étape 7) :
- une tranche se termine toutes les 3 h ; le Kp NOAA est publié en 10 min environ, et la collecte
  passe à h + 17 min. Au-delà de **4 h**, au moins une collecte a donc été manquée ;
- une prévision « dans les H heures » émise à t porte sur [t ; t + H]. Une fois **t + H dépassé**,
  elle ne parle plus que du passé : on ne la sert plus. Ce seuil dépend de l'horizon, si bien qu'une
  même panne coupe le 6 h bien avant le 48 h ;
- **le Kp actuel est indispensable** : il porte l'essentiel du signal (étape 11 : la référence
  « Kp actuel » seule atteint une PR AUC de 0,51). Le remplacer par une médiane reviendrait à
  inventer l'information principale ;
- **`f107`**, variable lente, ne dégrade pas l'état : elle produit seulement un avertissement. Elle
  est vide depuis le 31/10 (collecte GFZ à la main, étape 5), et la répétition le signale bien.

Quand plusieurs causes se cumulent, l'état retenu est **le pire** (OK < INCOMPLETE < STALE <
UNAVAILABLE), et **toutes les raisons** sont listées dans `avertissements`.

**Avertissements sans changement d'état** : `f107` absent, modèle entraîné il y a plus de
48 h (deux entraînements quotidiens manqués), et **dérive** (§ 3).

## 2. Un modèle absent ne bloque pas les autres ([`predict.py`](../src/auroracast/app/predict.py))

Avant, `predict.py` **s'arrêtait** s'il ne trouvait aucun modèle, et une erreur de `joblib.load` ou
de `predict_proba` sur un seul horizon faisait tomber toute la prévision. C'est le cas réel
d'INC-014 : des forêts enregistrées en 1.9.1 étaient illisibles en 1.10.

Maintenant :
- **chargement horizon par horizon** : un fichier absent ou illisible rend seulement **son**
  horizon `PREDICTION_UNAVAILABLE`, avec l'erreur en avertissement ;
- **prédiction horizon par horizon** : une exception, ou une probabilité hors de [0 ; 1], reste
  confinée à son horizon ;
- les heures que couvrait un horizon indisponible passent à **l'horizon disponible le plus
  proche** (24 h absent : les heures 6 à 23 sont prises par le 48 h) ;
- **sans aucun modèle**, `forecast.json` est quand même écrit, avec l'activité « inconnue » (la
  nuit noire et la météo restent utiles, et rien n'est vert). La commande renvoie le code 1, pour
  que la tâche planifiée signale la panne.

## 3. Alerte de dérive (promise à l'étape 16, [`train.py`](../src/auroracast/model/train.py) `recent_drift`)

À chaque entraînement, les **90 derniers jours** de cibles connues sont prédits par un modèle appris
**avant** eux (zone d'exclusion de H heures). Si la probabilité moyenne annoncée s'écarte de plus de
**5 points** de la fréquence observée, un avertissement « dérive » accompagne chaque prévision de
l'horizon. Le résultat est enregistré dans `metrics_{h}h.json` (`derive_recente`).

Sur les données réelles (90 jours jusqu'au 07/12/2026) :

| Horizon | Annoncé en moyenne | Observé | Écart | Alerte |
| --- | --- | --- | --- | --- |
| 6 h | 6,8 % | 7,0 % | −0,2 pt | non |
| 24 h | 18,8 % | 20,4 % | −1,6 pt | non |
| 48 h | 32,3 % | 33,6 % | −1,3 pt | non |

Aujourd'hui, il n'y a pas de dérive. Au maximum de 2025, le même calcul aurait donné environ
−12 points à 48 h (étape 17 : 46 % annoncés pour 58 % observés), et l'alerte se serait déclenchée.

## 4. API par horizon ([`api/main.py`](../src/auroracast/api/main.py))

| Route | Réponse |
| --- | --- |
| `GET /api/previsions` | les 3 horizons |
| `GET /api/previsions/{6,24,48}` | un horizon ; **toujours 200 avec son état**, même indisponible ; 404 pour un horizon inconnu |
| `GET /api/health` | ajoute `etats` par horizon ; `statut = "ok"` seulement si les 3 sont `DATA_OK` |

Chaque horizon contient :
- `probabilite`, `seuil_alerte`, `niveau` (forte, possible, faible ou inconnue) et `alerte` ;
- `version` : date d'entraînement, empreinte SHA-256 du fichier du modèle, algorithme ;
- `fraicheur` : émission, âge des données, heure de l'évaluation ;
- `etat` et `avertissements`.

**L'état est recalculé à chaque lecture**, à partir des entrées enregistrées dans
`forecast.json`. Si la tâche `transform` s'arrête, la prévision servie se dégrade **toute seule** au
fil des heures, sans qu'aucun programme ait besoin de tourner.

Le site affiche l'état et les avertissements sous chaque horizon. Un horizon indisponible montre
« – » et « Activité inconnue », jamais un 0 %.

## 5. Répétition sur les données réelles ([`repetition.py`](repetition.py), [`sortie_repetition.txt`](sortie_repetition.txt))

Les forêts de production (config de l'étape 17) sont entraînées sur le CSV, puis la vraie fonction
`build_forecast` est jouée sur la dernière tranche réelle (07/12/2026 21:00) :

| Scénario | 6 h | 24 h | 48 h |
| --- | --- | --- | --- |
| 1. nominal, lu 1 h après l'émission | OK (0,01) | OK (0,05) | OK (0,15) |
| 2. collecte arrêtée depuis 8 h | **indisponible** (fenêtre écoulée) | STALE (0,05) | STALE (0,15) |
| 3. collecte arrêtée depuis 30 h | indisponible | **indisponible** | STALE (0,15) |
| 4. vent solaire absent (coupure RTSW) | INCOMPLETE (0,01) | INCOMPLETE (0,07) | INCOMPLETE (**0,20 : « possible »**) |
| 5. Kp absent | indisponible | indisponible | indisponible |
| 6. modèle 24 h absent | OK | **indisponible** | OK |
| 7. fichier 48 h corrompu (`KeyError` au chargement) | OK | OK | **indisponible** |
| 8. aucun modèle | indisponible | indisponible | indisponible (`forecast.json` écrit quand même) |

Relecture par l'API de la prévision nominale, sans la recalculer :

| Relue après | 6 h | 24 h | 48 h |
| --- | --- | --- | --- |
| 0 h | OK | OK | OK |
| 5 h | indisponible | STALE | STALE |
| 30 h | indisponible | indisponible | STALE |
| 50 h | indisponible | indisponible | indisponible |

**Le scénario 4 justifie `DATA_INCOMPLETE`** : sans vent solaire, la probabilité à 48 h passe de
0,15 à 0,20, et la classe de « faible » à « possible », uniquement à cause des médianes inventées.
Avant cette étape, rien ne l'aurait signalé.

L'avertissement « `f107` absent » apparaît dans tous les scénarios : c'est la situation réelle
depuis le 31/10 (tâche GFZ non planifiée, étape 5).

## 6. Tests (`tests/test_freshness.py`, 15 tests ; `tests/test_api.py` adapté)

Les règles et seuils de chaque état, le pire état avec toutes les raisons, les avertissements sans
changement d'état, les 8 scénarios ci-dessus sur `build_forecast`, la version servie, la relecture
de l'API à +0, +10 et +30 h, les routes par horizon (200 même indisponible, 404 si inconnu), l'API
sans `forecast.json`, et la dérive mesurée hors échantillon, qui se déclenche sur un régime
artificiellement plus actif.

## 7. Limites

- La fenêtre de dérive de 90 jours contient environ 680 tranches, très corrélées entre elles :
  l'écart moyen est bruité, et le seuil de 5 points est un choix prudent, pas un test statistique.
- `DATA_STALE` ne regarde que le Kp. Une collecte qui ramènerait du Kp sans vent solaire est vue
  comme `DATA_INCOMPLETE`, ce qui est voulu.
- La météo et l'astronomie n'ont pas encore d'état propre : la météo manquante est déjà signalée
  heure par heure (« ciel inconnu »).
- L'état décrit les **entrées** du modèle, pas la qualité de la prévision ; les données temps réel
  restent différentes des données d'apprentissage (problème C).
