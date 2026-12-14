# Proposal

## Why

Toutes les routes de l'application sont exposées sous le préfixe `/pellet_mgmt_app/` derrière le reverse proxy, mais les fichiers statiques étaient publiés à la racine (`/static/`). Le reverse proxy ne routant pas `/static/`, les navigateurs reçoivent des erreurs HTTP 404 sur `style.css` et `dashboard.js`, ce qui empêche le tracé des deux graphiques du tableau de bord et l'application des styles personnalisés.

## What Changes

- Déplacement de l'URL publique des fichiers statiques sous le préfixe applicatif : `STATIC_URL = '/pellet_mgmt_app/static/'`, afin que tous les assets (`style.css`, `dashboard.js`, etc.) soient routés nativement par le reverse proxy sans modifier sa configuration.
- Ajout d'un service statique fiable en développement comme en production (`DEBUG=False`) via **WhiteNoise** (`WhiteNoiseMiddleware`, `STATIC_ROOT = BASE_DIR / 'staticfiles'`, exécution non-interactive de `collectstatic --noinput` au démarrage dans `startContaineur.sh`).
- Correction du typage de la variable `DEBUG` dans `settings.py` (`env.bool("DEBUG", default=False)` au lieu de `env("DEBUG")` qui renvoyait une chaîne toujours vraie).
- Synchronisation de la dépendance Python `whitenoise` dans `Dockerfile` et `Jenkinsfile`, ajout de `staticfiles/` dans `.gitignore`, et couverture par des tests Django dédiés vérifiant les URLs préfixées et le service HTTP 200 (y compris en `DEBUG=False`).

### Hors périmètre (Out of Scope)

- Remplacement de `runserver` par Gunicorn/uWSGI.
- Auto-hébergement des dépendances CDN externes (Bootstrap 5.3, Chart.js).
- Modification de la configuration du reverse proxy externe ou des routes applicatives existantes (`/pellet_mgmt_app/stock/`, `/historique/`, `/dashboard/`).
- Refactoring des scripts JS ou des feuilles CSS applicatives.

## Capabilities

### New Capabilities
- `static-assets-serving`: Exposition et service fiables des fichiers statiques de l'application sous le préfixe `/pellet_mgmt_app/static/` en environnement de développement comme en production (`DEBUG=False`).

### Modified Capabilities
- *(Aucune capacité existante modifiée)*

## Impact

- **Configuration & démarrage** :
  - `pellet_mgmt_proj/settings.py` (`STATIC_URL`, `STATIC_ROOT`, `WhiteNoiseMiddleware`, `DEBUG = env.bool("DEBUG", default=False)`)
  - `startContaineur.sh` (ajout de `python manage.py collectstatic --noinput`)
  - `.gitignore` (ajout de `staticfiles/`)
- **Dépendances & CI/CD** :
  - `Dockerfile` et `Jenkinsfile` (ajout synchronisé de `whitenoise` dans `pip install`)
- **Tests** :
  - `pellet_mgmt_app/tests/test_static_assets.py` (vérification des URLs statiques générées dans les templates, service HTTP 200 de `style.css` et `dashboard.js` sous `DEBUG=False`, 404 sur asset inexistant)
- **Schéma PostgreSQL & migrations** : aucun impact (aucune modification de modèle ni de migration).
- **Variables d'environnement** : aucune nouvelle variable requise (`DEBUG` est déjà présente dans `.env` et `test.env`).
- **Fichier `VERSION`** : incrément de patch recommandé (ex. `1.2.1` → `1.2.2`) lors de la prochaine release `develop` → `main` afin de déployer le correctif en production.
