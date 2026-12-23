# Tasks

## 1. Routage des URLs racines vers Historique

- [ ] 1.1 Ajouter dans `pellet_mgmt_proj/urls.py` les routes nommées `home` (`""`) et `app_home` (`"pellet_mgmt_app/"`) utilisant `RedirectView.as_view(pattern_name="historique", permanent=False)`.
- [ ] 1.2 Créer `pellet_mgmt_app/tests/test_navigation.py` couvrant les redirections HTTP 302 de `/` et `/pellet_mgmt_app/` vers `/pellet_mgmt_app/historique/` (et la résolution finale HTTP 200), la préservation du statut HTTP 404 sur les routes inconnues et l'accès direct HTTP 200 aux routes existantes, puis vérifier via `python manage.py test pellet_mgmt_app.tests.test_navigation`.

## 2. Lien d'accueil dans la barre de navigation

- [ ] 2.1 Mettre à jour `pellet_mgmt_app/templates/base.html` pour relier le titre « Gestionnaire de Pellets » (`navbar-brand`) à `{% url 'home' %}` au lieu de `#`.
- [ ] 2.2 Compléter `pellet_mgmt_app/tests/test_navigation.py` pour vérifier que le lien `navbar-brand` pointe vers `/` (et non `#`) sur `/pellet_mgmt_app/stock/`, `/pellet_mgmt_app/historique/` et `/pellet_mgmt_app/dashboard/`, puis vérifier via `python manage.py test pellet_mgmt_app.tests.test_navigation`.

## 3. Passe Clean Code & Clean Architecture

- [ ] 3.1 Passer en revue le diff complet (`urls.py`, `base.html`, `test_navigation.py`), vérifier le respect des couches (aucune logique métier dans les routes ou templates, pas d'URL en dur), la concision des méthodes (< 25 lignes) et ré-exécuter l'intégralité de la suite de tests (`python manage.py test`).

## 4. Vérification finale

- [ ] 4.1 Exécuter `python manage.py test` (SQLite via `test.env`) et `python manage.py makemigrations --check --dry-run` pour confirmer zéro régression et aucune migration générée (compatibilité PostgreSQL 15 / SQLite et `startContaineur.sh`).
