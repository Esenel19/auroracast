# Secrets : historique Git, journaux et artefacts (C15, C16)

Demande de Jérémie (retour TP3, § 8) : une analyse des fichiers actuels (C1) ne garantit pas qu'aucun
secret n'a été enregistré auparavant dans l'historique ; vérifier aussi que les secrets ne sont pas
affichés dans les journaux des workflows ni transmis dans les artefacts.

## Les trois contrôles et ce qu'ils prouvent

| Contrôle | Ce qu'il lit | Prouve | Ne prouve pas |
| --- | --- | --- | --- |
| C1 | les fichiers suivis **aujourd'hui** | aucun motif de secret dans l'état actuel | rien sur le passé |
| **C15** | **chaque version de chaque fichier** de l'historique Git (objets blob), sur toutes les références disponibles | aucun motif connu ni fichier interdit (`.env`, clé JSON, clé SSH, certificat) n'a **jamais** été enregistré | qu'un secret de forme inconnue n'existe pas ; qu'un secret n'a pas fuité ailleurs (copie, capture) |
| **C16** | le texte et le YAML des workflows | aucune commande n'affiche un secret ou tout l'environnement (`set -x`, `printenv`, `echo $SECRET`) ; aucun artefact publié n'emporte un dossier entier ou un `.env` | le contenu réel des journaux déjà produits (voir les limites) |

C15 refuse de conclure sur un clone superficiel (`git clone --depth 1`), car l'historique y est
incomplet. Dans la CI, l'historique complet de `main` est donc récupéré avant le prévol.

## Audit réel du 08/12/2026, toutes les branches

`historique_toutes_branches.json` :

| Branche | Commits | Versions de fichiers analysées | Secrets | Fichiers interdits |
| --- | --- | --- | --- | --- |
| main | 88 | 321 | 0 | 0 |
| raw-data (données brutes) | 133 | 787 | 0 | 0 |
| models | 29 | 144 | 0 | 0 |
| clean-data | 1 | 2 | 0 | 0 |
| fix/history-selectcolumns-compat | 82 | 305 | 0 | 0 |
| fix/notebook-imports | 32 | 117 | 0 | 0 |
| **Total (sans doublon)** | **251** | **1 254** | **0** | **0** |

Vérifications complémentaires faites à la main :

- le code ne cite l'adresse de la base que pour signaler son **absence** (`load.py`, `jobs.py`),
  jamais sa valeur ;
- les manifestes de collecte publiés dans `raw-data` ne contiennent **aucune adresse e-mail** : le
  contact sert d'en-tête HTTP (`User-Agent`) mais n'est pas enregistré ;
- les secrets sont séparés par usage : la connexion Neon est dans Key Vault (Azure) et dans les
  secrets GitHub ; Azure n'a **aucun** secret dans GitHub (fédération OIDC, identifiants publics en
  variables) ;
- les artefacts publiés sont limités : `site/` pour GitHub Pages (prévisions, suivi, analyse, pages
  HTML), et l'image Docker, qui ne contient aucun secret (`.dockerignore` exclut `.env`).

## Tests de non-régression (`tests/test_preflight.py`)

| Test | Scénario | Attendu |
| --- | --- | --- |
| `test_secret_removed_from_files_is_still_found_in_history` | une adresse PostgreSQL avec mot de passe et une clé AWS sont ajoutées, puis retirées au commit suivant | C1 ne voit rien ; **C15 trouve les deux**, avec le commit qui les a introduites |
| `test_forbidden_file_committed_once_is_found` | un `.env` entré une fois, puis supprimé et ignoré | C15 signale `.env` |
| `test_shallow_clone_cannot_prove_anything` | clone avec `--depth 1` | C15 déclare l'historique incomplet |
| `test_log_exposure_is_detected` | `set -x`, `printenv`, `echo "$NEON_DATABASE_URL"`, artefact `path: .` | les 4 risques signalés ; le `--password-stdin` est accepté |
| `test_repository_history_is_clean`, `test_repository_workflows_do_not_expose_secrets` | le vrai dépôt | aucun secret, aucune commande à risque |

Les faux secrets des tests sont assemblés à l'exécution, pour que le fichier de test ne déclenche
pas lui-même C1.

## Limites

- Les motifs couvrent les formes connues (clé Azure, chaîne de connexion, clé privée, clé Google,
  jeton GitHub, clé AWS, adresse PostgreSQL avec mot de passe). Un secret d'une autre forme
  échapperait au contrôle.
- Les journaux **déjà produits** par GitHub Actions ne sont pas relus automatiquement (leur lecture
  demande une authentification). GitHub masque les secrets enregistrés, mais pas une valeur qui en
  est dérivée ; C16 empêche donc d'écrire les commandes qui les afficheraient.
- Si un secret était trouvé dans l'historique, le supprimer ne suffirait pas : il faudrait d'abord
  le **révoquer** (changer le mot de passe), puis réécrire l'historique.
