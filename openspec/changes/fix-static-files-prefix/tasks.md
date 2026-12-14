# Tasks

## 1. Tests de caractérisation

- [ ] 1.1 Exécuter la suite de tests existante (`python manage.py test`) avant toute modification pour disposer d'une référence verte sur l'ensemble des écrans et vérifications actuelles.

## 2. Synchronisation des dépendances et démarrage conteneur

- [ ] 2.1 Ajouter `whitenoise` dans la commande `pip install` de `Dockerfile` et de `Jenkinsfile` (les deux fichiers strictement synchronisés), ajouter `staticfiles/` dans `.gitignore` et ajouter `python manage.py collectstatic --noinput` avant `runserver` dans `startContaineur.sh`, puis vérifier que l'image Docker se reconstruit proprement (`docker build`).

## 3. Configuration des fichiers statiques préfixés et tests dédiés

- [ ] 3.1 Mettre à jour `pellet_mgmt_proj/settings.py` pour configurer `DEBUG = env.bool("DEBUG", default=False)`, `STATIC_URL = '/pellet_mgmt_app/static/'`, `STATIC_ROOT = BASE_DIR / 'staticfiles'` et insérer `'whitenoise.middleware.WhiteNoiseMiddleware'` immédiatement après `'django.middleware.security.SecurityMiddleware'` dans `MIDDLEWARE`.
- [ ] 3.2 Créer `pellet_mgmt_app/tests/test_static_assets.py` couvrant le référencement préfixé `/pellet_mgmt_app/static/pellet_mgmt_app/css/style.css` sur `/stock/`, `/historique/` et `/dashboard/`, le référencement `/pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js` sur `/dashboard/`, l'absence d'URL racine `/static/pellet_mgmt_app/`, le service HTTP 200 de `style.css` et `dashboard.js` sous `DEBUG=False` (via `collectstatic` dans un répertoire temporaire isolé), le retour HTTP 404 sur un asset inexistant et le typage booléen de `settings.DEBUG`, puis valider via `python manage.py test pellet_mgmt_app.tests.test_static_assets`.

## 4. Passe Clean Code & Clean Architecture

- [ ] 4.1 Auditer l'ensemble du diff (vérifier que chaque méthode de `test_static_assets.py` reste < 25 lignes, aucun artefact généré dans le working tree, synchronisation exacte de `Dockerfile` et `Jenkinsfile`, aucun secret dans `.env`/`test.env`, séparation propre configuration vs tests), appliquer tout ajustement iso-fonctionnel nécessaire et revalider via `python manage.py test`.

## 5. Vérification finale

- [ ] 5.1 Exécuter l'intégralité de la suite de tests (`python manage.py test`), contrôler l'absence de migration pendante (`python manage.py makemigrations --check --dry-run`) et vérifier `python manage.py collectstatic --noinput --dry-run` pour confirmer la compatibilité SQLite et PostgreSQL/Docker.
