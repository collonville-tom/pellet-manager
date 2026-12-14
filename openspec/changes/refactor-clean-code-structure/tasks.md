# Tasks

## 1. Filet de sécurité : tests de caractérisation (avant tout refactoring)

- [ ] 1.1 Ajouter dans `pellet_mgmt_app/tests.py` les tests de caractérisation manquants sur `stock` et `historique` (persistance complète des champs d'un POST `/stock/`, rendu des compteurs `calculateStock` dans `/stock/` et `/historique/`, ajout d'une perte `isPerte=True` via POST `/historique/` et suppression en cascade `PelletType -> Consomation`) et vérifier qu'ils passent sur le code existant via `python manage.py test pellet_mgmt_app`
- [ ] 1.2 Ajouter dans `pellet_mgmt_app/tests.py` les tests de caractérisation manquants sur `weather.py` (échec toléré du complément récent `forecast` conservant l'archive, court-circuit sans appel réseau si `start_date > effective_end`) et sur le tableau de bord (contrat complet du payload, couleurs synchronisées entre `datasets`, `weather_datasets` et `seasons_summary`, rendu du tableau de synthèse) et vérifier qu'ils passent sur le code existant via `python manage.py test pellet_mgmt_app`

## 2. Découpage de la couche services (`pellet_mgmt_app/services/`)

- [ ] 2.1 Créer le package `pellet_mgmt_app/services/` (`calendar.py`, `weather.py`, `stock.py`, `historique.py`, `dashboard.py`, `__init__.py`) en découpant `build_seasonal_consumption_data` et `fetch_douai_daily_mean_temperatures` en fonctions courtes (< 25 lignes), extraire `StockView` et `get_stock_summaries()` dans `services/stock.py`, supprimer `pellet_mgmt_app/services.py` et `pellet_mgmt_app/weather.py`, puis mettre à jour les imports et cibles `patch(...)` des tests et vérifier que l'ensemble passe via `python manage.py test pellet_mgmt_app`
- [ ] 2.2 Ajouter des tests unitaires ciblés pour les nouvelles unités extraites (`services/calendar.py::resolve_season_slot_date`, `services/stock.py::get_stock_summaries`) et vérifier leur passage via `python manage.py test pellet_mgmt_app`

## 3. Découpage de la couche vues (`pellet_mgmt_app/views/`)

- [ ] 3.1 Créer le package `pellet_mgmt_app/views/` (`stock.py`, `historique.py`, `dashboard.py`, `__init__.py`) avec des vues courtes (< 20 lignes) déléguant à `get_stock_summaries()` et à des helpers dédiés, supprimer `pellet_mgmt_app/views.py`, et vérifier la compatibilité avec `pellet_mgmt_proj/urls.py` ainsi que l'ensemble des tests de vue via `python manage.py test pellet_mgmt_app`

## 4. Extraction de `dashboard.js` et partiels de templates

- [ ] 4.1 Extraire le script inline de `pellet_mgmt_app/templates/dashboard.html` vers `pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js` en factorisant les deux graphiques Chart.js dans une fabrique `createSeasonalChart` (fonctions < 25 lignes), référencer le script via `{% static %}`, et adapter le test du tableau de bord pour vérifier à la fois l'inclusion HTML du script et son contenu via `staticfiles.finders` avec `python manage.py test pellet_mgmt_app`
- [ ] 4.2 Extraire `pellet_mgmt_app/templates/partials/_season_summary.html` (depuis `dashboard.html`) et `pellet_mgmt_app/templates/partials/_pagination.html` (depuis `historique.html`), puis vérifier le rendu HTML identique de `/dashboard/` et `/historique/` via `python manage.py test pellet_mgmt_app`

## 5. Découpage de la suite de tests (`pellet_mgmt_app/tests/`)

- [ ] 5.1 Remplacer `pellet_mgmt_app/tests.py` par le package `pellet_mgmt_app/tests/` (`__init__.py`, `test_models.py`, `test_stock.py`, `test_historique.py`, `test_dashboard.py`, `test_weather.py`) en conservant l'intégralité des cas de test existants et de caractérisation, puis vérifier via `python manage.py test` que la découverte automatique exécute toute la suite sans perte de couverture

## 6. Vérification globale d'intégration et métriques Clean Code

- [ ] 6.1 Exécuter `python manage.py test`, `python manage.py makemigrations --check --dry-run` et un contrôle AST des tailles de fonctions dans `pellet_mgmt_app/` afin de confirmer l'absence de régression sur SQLite, l'absence de migration involontaire (`No changes detected`) et la réduction des fonctions applicatives sous 25 lignes
