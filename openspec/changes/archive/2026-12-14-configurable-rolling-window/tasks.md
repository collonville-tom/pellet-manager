# Tasks

## 1. Tests de caractérisation

- [x] 1.1 Vérifier que la suite existante `pellet_mgmt_app.tests.test_dashboard` passe avant toute modification et compléter si nécessaire un test de caractérisation confirmant le comportement par défaut à 7 jours (consommation et météo) via `python manage.py test pellet_mgmt_app.tests.test_dashboard`.

## 2. Validation GET de la fenêtre de lissage

- [x] 2.1 Ajouter `DASHBOARD_ROLLING_WINDOW_MIN = 1`, `DASHBOARD_ROLLING_WINDOW_MAX = 30`, `DASHBOARD_ROLLING_WINDOW_DEFAULT = 7` et `DashboardFilterForm` (`get_window_days()`) dans `pellet_mgmt_app/forms.py`, et ajouter `DashboardFilterFormTest` dans `pellet_mgmt_app/tests/test_dashboard.py` couvrant défaut (7), bornes valides (`1`, `7`, `30`) et replis gracieux (`abc`, `""`, `0`, `-3`, `31`, `999`), vérifié via `python manage.py test pellet_mgmt_app.tests.test_dashboard.DashboardFilterFormTest`.

## 3. Service métier paramétrable (consommation seule)

- [x] 3.1 Paramétrer `build_seasonal_consumption_data` et `get_seasonal_consumption_dashboard_data` dans `pellet_mgmt_app/services/dashboard.py` avec `window_days: int = ROLLING_WINDOW_DAYS` (normalisé défensivement dans `[1..30]`), isoler `WEATHER_ROLLING_WINDOW_DAYS = 7` pour les appels/calculs météo, exposer `window_days` dans le payload ainsi que `daily_counts` (366 slots) et `preamble_counts` (29 jours du 3 au 31 août) sur chaque dataset de consommation.
- [x] 3.2 Compléter `SeasonalConsumptionServiceTest` dans `pellet_mgmt_app/tests/test_dashboard.py` pour vérifier le calcul exact aux bornes `window_days=1`, `7` et `30`, la continuité août (`3..31 août` -> `1er sept.`), la parité de reconstruction depuis `preamble_counts` + `daily_counts` (y compris 29 fév./1er mars et troncature à `today`) et l'invariance de la météo à 7 jours, puis valider via `python manage.py test pellet_mgmt_app.tests.test_dashboard.SeasonalConsumptionServiceTest`.

## 4. Vue, curseur UI et recalcul interactif côté client

- [x] 4.1 Brancher `DashboardFilterForm(request.GET)` dans `pellet_mgmt_app/views/dashboard.py` pour transmettre `window_days` (ainsi que `window_min` et `window_max`) au service, au contexte et au JSON `chart_data`.
- [x] 4.2 Créer le partiel `pellet_mgmt_app/templates/partials/_consumption_window_control.html` (curseur Bootstrap `form-range` de `1` à `30`, libellé dynamique de valeur et fallback `<noscript>` en GET), l'intégrer dans l'en-tête de la carte de consommation de `pellet_mgmt_app/templates/dashboard.html` (caché sur état vide) et ajouter la règle CSS minimale de largeur du curseur dans `pellet_mgmt_app/static/pellet_mgmt_app/css/style.css`.
- [x] 4.3 Mettre à jour `pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js` pour recalculer instantanément la moyenne glissante (`1..30` jours) du graphique de consommation seul à partir de `preamble_counts` + `daily_counts`, adapter le lissage visuel (`halfWindow = 0` et `tension = 0` à 1 jour ; `halfWindow = 3` à 7+ jours), mettre à jour les libellés (badge curseur, titre carte, axe Y) et synchroniser `?window=N` via `history.replaceState` sans toucher au graphique météo ni aux interrupteurs de visibilité des saisons.
- [x] 4.4 Compléter `DashboardViewTest` dans `pellet_mgmt_app/tests/test_dashboard.py` pour vérifier le rendu par défaut (`window=7`), l'initialisation via `?window=12` et `?window=30`, le repli gracieux sur valeurs invalides (`abc`, `0`, `-2`, `31`), l'absence du curseur sur état vide, le contrat JSON mis à jour et les symboles attendus dans `dashboard.js`, puis valider via `python manage.py test pellet_mgmt_app.tests.test_dashboard`.

## 5. Passe Clean Code & Clean Architecture

- [x] 5.1 Auditer l'ensemble du diff (vérifier via AST/inspection que chaque fonction Python et JS créée/modifiée reste < 25 lignes, aucun `<script>`/`<style>` inline dans les templates, séparation stricte formulaire / service / vue / présentation, absence de duplication), appliquer tout refactoring iso-fonctionnel nécessaire et revalider via `python manage.py test`.

## 6. Vérification finale

- [x] 6.1 Exécuter l'intégralité de la suite de tests (`python manage.py test`) et contrôler l'absence de migration pendante (`python manage.py makemigrations --check --dry-run`) pour confirmer zéro régression sur SQLite et la compatibilité PostgreSQL/Docker.
