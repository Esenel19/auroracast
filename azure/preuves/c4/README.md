# Contrôle C4 : durée maximale de chaque job GitHub Actions (non-régression)

Demande de Jérémie (retour TP3, § 7) : vérifier **chaque job**, et pas seulement la présence de
`timeout-minutes` dans un fichier ; fournir le workflow corrigé, les rapports avant et après, les
tests, et la preuve que le contrôle détecte toujours une configuration incorrecte.

## Ce qui a changé dans le contrôle

| | Ancien C4 (17/11) | Nouveau C4 (08/12) |
| --- | --- | --- |
| Lecture | texte du fichier, comptage par expression régulière | YAML analysé, job par job (`job_timeouts`) |
| Règle | autant de `timeout-minutes` que de jobs, fichier entier | chaque job : entier entre 1 et 60 min |
| Exception | tout fichier contenant `deploy-pages` était dispensé | aucune ; seul un appel de workflow réutilisable est « non applicable » |
| Résultat | statut par fichier | statut par job : `ok`, `absent`, `trop_long`, `invalide`, `non_applicable` |

L'exception `deploy-pages` cachait un vrai défaut : le job `application` de `transform.yml`
n'avait aucune limite, et tournait donc avec la limite par défaut de GitHub (6 heures).

## Les preuves, dans l'ordre

| Fichier | État du dépôt | C4 | Jobs en défaut |
| --- | --- | --- | --- |
| `1_depot_17-11_096b6ae.json` | commit `096b6ae`, la version vue par Jérémie (rejouée avec le nouveau contrôle) | échec | `ci.yml / tests`, `transform.yml / application` |
| `2_depot_08-12_avant_correction.json` | dépôt du 08/12, avant correction (`ci.yml` déjà corrigé le 20/11) | échec | `transform.yml / application` |
| `3_depot_08-12_apres_correction.json` | après ajout de `timeout-minutes: 10` au job `application` | ok | aucun (10 jobs vérifiés) |
| `4_tests_non_regression.txt` | tests `tests/test_preflight.py` | 10 réussis | — |

Le rapport 2 est la preuve que le contrôle **détecte une configuration incorrecte réelle**, et pas
seulement un cas fabriqué. Les tests ajoutent les cas qui n'existent pas dans le dépôt : un job
limité et un autre non dans le même fichier, une valeur à 0 ou à 360, une expression `${{ }}`,
un texte, un booléen, un appel de workflow réutilisable. Ils tournent dans la CI à chaque envoi :
si quelqu'un retire une limite ou réintroduit une exception, la CI échoue.

## Workflows corrigés

- `.github/workflows/ci.yml`, job `tests` : `timeout-minutes: 15` (20/11).
- `.github/workflows/transform.yml`, job `application` : `timeout-minutes: 10` (08/12).

Pour rejouer : `python azure/preflight_tp3.py . azure/plan_tp3.json azure/deploiement_azure.sh azure/rapport_prevol.json`
puis `python -m pytest tests/test_preflight.py`.
