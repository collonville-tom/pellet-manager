# Design

## Context

Voir `proposal.md` (section *Why*) pour la motivation.

Situation actuelle dans le dépôt :
- `pellet_mgmt_proj/urls.py` expose toutes les vues applicatives sous le préfixe `/pellet_mgmt_app/` (`stock/`, `historique/`, `dashboard/`), qui correspond au routage du reverse proxy (`https://collonvillethomas.freeboxos.fr`).
- `pellet_mgmt_proj/settings.py` définit `STATIC_URL = 'static/'` (résolu en `/static/`), ne définit pas `STATIC_ROOT`, n'inclut aucun middleware de service statique pour la production, et lit `DEBUG = env("DEBUG")` (chaîne de caractères non convertie en booléen).
- `startContaineur.sh` exécute `makemigrations`, `migrate`, puis `python manage.py runserver 0.0.0.0:8000` sans `collectstatic`.
- `Dockerfile` et `Jenkinsfile` installent les paquets Python via `pip install` en doublon (sans `whitenoise`).

## Goals / Non-Goals

**Goals :**
- Aligner les URLs de tous les fichiers statiques sous `/pellet_mgmt_app/static/` pour une compatibilité transparente avec le reverse proxy existant.
- Servir les fichiers statiques de manière autonome et fiable depuis le conteneur Django en `DEBUG=True` comme en `DEBUG=False`.
- Corriger le cast booléen de `DEBUG` (`env.bool("DEBUG", default=False)`) afin d'éviter l'activation involontaire du mode debug et de `django-debug-toolbar` quand `DEBUG=False`.
- Maintenir la synchronisation stricte des dépendances entre `Dockerfile` et `Jenkinsfile`.

**Non-Goals :**
- Changer le serveur applicatif (`runserver` -> Gunicorn) ou ajouter un conteneur Nginx.
- Modifier le reverse proxy externe ou les URLs des vues applicatives.
- Introduire un manifeste hashé (`CompressedManifestStaticFilesStorage`) qui imposerait `collectstatic` avant chaque commande `manage.py test` (garder un fonctionnement fluide en CI/tests).

## Decisions

### 1. Préfixe `STATIC_URL = '/pellet_mgmt_app/static/'`
- **Choix** : définir `STATIC_URL = '/pellet_mgmt_app/static/'` dans `pellet_mgmt_proj/settings.py`.
- **Justification** : tous les templates utilisent déjà la balise Django `{% static '...' %}` (`base.html`, `dashboard.html`). Changer `STATIC_URL` réécrit automatiquement toutes les URLs générées en `/pellet_mgmt_app/static/...`, ce qui traverse nativement la règle `/pellet_mgmt_app/*` du reverse proxy sans toucher aux templates ni au proxy.
- **Alternative considérée** : configurer une règle `/static/*` dédiée sur le reverse proxy — fragile en multi-applications (collision potentielle sur `/static/` entre plusieurs apps hébergées sur le même domaine).

### 2. Service statique autonome via WhiteNoise (`WhiteNoiseMiddleware`)
- **Choix** :
  - Ajouter `whitenoise` dans `Dockerfile` et `Jenkinsfile` (les deux listes `pip install` synchronisées).
  - Placer `'whitenoise.middleware.WhiteNoiseMiddleware'` dans `MIDDLEWARE` immédiatement après `'django.middleware.security.SecurityMiddleware'`.
  - Définir `STATIC_ROOT = BASE_DIR / 'staticfiles'` et ajouter `staticfiles/` dans `.gitignore`.
  - Exécuter `python manage.py collectstatic --noinput` au démarrage dans `startContaineur.sh` juste avant `runserver`.
- **Justification** : WhiteNoise sert `/pellet_mgmt_app/static/...` en mémoire/disque avec en-têtes HTTP propres aussi bien en `DEBUG=True` qu'en `DEBUG=False`, reste léger (~1 dépendance Python pure, zéro binaire natif) et ne nécessite aucun changement de `docker-compose.yml` ni de reverse proxy.
- **Alternative considérée** : `runserver --insecure` — solution non recommandée en production, sans compression ni cache, et couplée à `runserver`.

### 3. Correction booléenne `DEBUG = env.bool("DEBUG", default=False)`
- **Choix** : remplacer `DEBUG = env("DEBUG")` par `DEBUG = env.bool("DEBUG", default=False)` dans `pellet_mgmt_proj/settings.py`.
- **Justification** : `env("DEBUG")` retournait `"False"` (vrai en booléen Python), gardant `debug_toolbar` et les pages d'erreur détaillées actifs en production. `env.bool("DEBUG", default=False)` interprète correctement `"True"`/`"False"` depuis `.env` et `test.env` (qui contiennent déjà `DEBUG=True`).

### 4. Compatibilité base de données, migrations et infrastructure
- **PostgreSQL 15 & SQLite** : aucune modification de modèle ni de requête ORM ; compatibilité PostgreSQL 15 et SQLite totalement préservée.
- **Migrations (`startContaineur.sh`)** : aucune migration Django générée ; `python manage.py makemigrations --check --dry-run` reste propre et non-interactif.
- **Infrastructure & fichiers de config** :
  - `Dockerfile` : ajout de `whitenoise` dans `RUN pip install ...`.
  - `Jenkinsfile` : ajout de `whitenoise` dans `sh "pip install ..."` du stage `Test`.
  - `startContaineur.sh` : ajout de `python manage.py collectstatic --noinput` (non-interactif).
  - `docker-compose.yml`, `.env`, `test.env` : aucune modification nécessaire (`DEBUG` déjà présent dans `.env` et `test.env`).
- **Couches Django (Forms / Services)** : aucune logique métier ajoutée ; modification strictement limitée à la configuration statique/middleware et aux tests.

### Clean Code & Clean Architecture

- **Organisation cible des fichiers et regroupement fonctionnel** :
  - `pellet_mgmt_proj/settings.py` : configuration centralisée des statiques (`STATIC_URL`, `STATIC_ROOT`, `WhiteNoiseMiddleware`) et du booléen `DEBUG`.
  - `startContaineur.sh` : script d'entrée minimaliste (migrations + `collectstatic --noinput` + serveur).
  - `Dockerfile`, `Jenkinsfile`, `.gitignore` : synchronisation propre de la dépendance `whitenoise` et exclusion de `staticfiles/`.
  - `pellet_mgmt_app/tests/test_static_assets.py` : module de test dédié et cohérent par domaine (distinct de `test_dashboard.py` et `test_stock.py`), testant les URLs préfixées, le service HTTP 200 sous `DEBUG=False`, le 404 sur asset inconnu et le typage booléen de `DEBUG`.
- **Frontières entre couches** :
  - Couche infrastructure/configuration uniquement (`settings.py`, démarrage conteneur, CI/Docker) ; aucun couplage dans les vues, formulaires, services ou modèles.
- **Seuils de granularité visés** :
  - Chaque méthode de test dans `pellet_mgmt_app/tests/test_static_assets.py` reste courte (**< 25 lignes**) et isolée (répertoire temporaire via `tempfile.TemporaryDirectory()` pour `collectstatic`, aucun effet de bord sur le dépôt).
- **Tests de caractérisation en amont** :
  - Vérifier que les tests existants (`test_dashboard.py`, `test_stock.py`, `test_historique.py`) passent au vert avant modification afin d'assurer l'absence de régression sur les assertions HTML existantes (ex. `pellet_mgmt_app/js/dashboard.js`).

## Risks / Trade-offs

- **[Image Docker locale sans `whitenoise` tant qu'elle n'est pas reconstruite]** Le conteneur local actuel (`pellet-manager-pellet_manager:latest`) n'a pas encore `whitenoise` installé → **Mitigation** : reconstruire l'image locale (`docker build` ou `./rebuild.sh`) lors de `openspec apply` et vérifier que `Dockerfile` et `Jenkinsfile` sont synchronisés.
- **[Tests exécutés sans `collectstatic` préalable]** Dans `python manage.py test`, `STATIC_ROOT` (`staticfiles/`) peut ne pas exister encore → **Mitigation** : les tests de service statique en `DEBUG=False` exécutent `collectstatic --noinput` dans un `TemporaryDirectory()` isolé via `@override_settings(DEBUG=False, STATIC_ROOT=...)` sans polluer le workspace, et les autres tests de vues ne dépendent pas d'un manifeste précompilé.
- **[Cache navigateur après mise à jour]** Un navigateur ayant mis en cache l'ancienne page HTML ou un 404 pourrait nécessiter un rafraîchissement → **Mitigation** : le changement d'URL de `/static/...` vers `/pellet_mgmt_app/static/...` contourne naturellement tout ancien cache sur `/static/...`.

## Migration Plan

- Aucune migration de base de données.
- Lors du déploiement de la nouvelle image Docker, `startContaineur.sh` exécute automatiquement `python manage.py collectstatic --noinput` avant de démarrer le serveur.
- Rollback immédiat par redéploiement de l'image précédente sans impact sur les données.
