# Design

## Context

Voir `proposal.md` pour la motivation et le périmètre. L'application `pellet_mgmt_app` repose actuellement sur des fichiers plats à la racine (`views.py`, `services.py`, `weather.py`, `forms.py`, `models.py`, `tests.py`) et un template `dashboard.html` incluant 200 lignes de JavaScript inline.

Points de couplage identifiés à préserver ou adapter proprement :
- `pellet_mgmt_proj/urls.py` importe `from pellet_mgmt_app import views` et référence `views.stock`, `views.historique`, `views.dashboard`.
- `pellet_mgmt_app/models.py` porte les modèles `PelletType` et `Consomation` référencés par les migrations existantes (`0001_initial.py`).
- `pellet_mgmt_app/templates/base.html` charge déjà les assets locaux via `{% static 'pellet_mgmt_app/...' %}` (`Dockerfile` copie l'intégralité de `pellet_mgmt_app/`).
- La suite actuelle compte 45 tests couvrant les modèles, le calcul de stock, les vues, la pagination SQL, le tableau de bord saisonnier et le client météo Open-Meteo (avec des `patch(...)` ciblant aujourd'hui `pellet_mgmt_app.services` et `pellet_mgmt_app.weather`, et un test inspectant le JS inline dans `/dashboard/`).

## Goals / Non-Goals

**Goals:**
- Réorganiser `pellet_mgmt_app` en sous-modules cohérents par domaine fonctionnel tout en restant 100 % idiomatique Django.
- Ramener les fonctions métier, vues et fonctions JS à des unités courtes et mono-responsabilité (cible < 25 lignes par fonction).
- Supprimer les duplications identifiées (`StockView` dans `stock`/`historique`, configuration Chart.js dupliquée entre consommation et température).
- Préserver un comportement strictement iso-fonctionnel verrouillé par un filet de sécurité de tests de caractérisation posé **avant** tout refactoring, puis exécuté à chaque incrément.

**Non-Goals:**
- Changer les URLs, contrats HTTP, requêtes métier existantes ou le rendu visuel.
- Remplacer les lectures `request.POST.get(...)` historiques de `stock`/`historique` par de nouveaux formulaires (hors périmètre de ce refactoring pur ; le formulaire `HistoriquePaginationForm` existant est conservé tel quel).
- Optimiser les requêtes de `StockView.update_stat()` (déplacé tel quel dans `services/stock.py` pour rester strictement iso-fonctionnel).

## Decisions

### 1. Filet de sécurité : tests de caractérisation avant toute modification de production
- **Choix** : Avant de déplacer ou découper le moindre fichier applicatif, combler les trous de couverture identifiés dans `pellet_mgmt_app/tests.py` et faire passer l'ensemble sur le code actuel non modifié :
  - **Stock & Historique** : persistance complète de tous les champs lors d'un POST `/stock/` (`name`, `prix_unite`, `poid_sac`, `quantite_initiale`, `date_achat`), rendu des compteurs `calculateStock` (consommé, pertes, restant) sur `/stock/` et `/historique/`, enregistrement d'une perte (`isPerte=True`) via POST `/historique/`, et suppression en cascade `PelletType -> Consomation`.
  - **Météo (`weather.py`)** : tolérance à l'échec du complément récent `forecast` (conservation des données d'archive sans lever `WeatherFetchError`) et court-circuit sans appel HTTP lorsque `start_date > effective_end`.
  - **Tableau de bord (`services.py` / `dashboard.html`)** : contrat complet du payload (`labels`, `datasets`, `weather_datasets`, `seasons_summary`, `has_data`, `weather_available`), cohérence des couleurs par saison entre les trois structures et rendu du tableau de synthèse.
- **Rationale** : Un refactoring Clean Code n'est fiable que si les comportements existants — y compris les branches secondaires des fonctions de 57 L et 125 L qu'on s'apprête à découper — sont verrouillés en amont. Les assertions métier de ces tests restent intactes pendant tout le refactoring (seuls les chemins d'import / `patch(...)` et la vérification de `dashboard.js` évoluent mécaniquement).

### 2. Découpage en packages par couche, sous-divisés par domaine fonctionnel
- **Choix** : Remplacer les fichiers plats par les packages suivants :
  ```text
  pellet_mgmt_app/
    models.py
    forms.py
    views/
      __init__.py          # ré-exporte stock, historique, dashboard
      stock.py
      historique.py
      dashboard.py
    services/
      __init__.py          # façade publique des services
      stock.py             # StockView + get_stock_summaries()
      historique.py        # pagination SQL (get_paginated_consommations)
      calendar.py          # constantes, saisons (01/09 -> 31/08), slots 366j
      weather.py           # client Open-Meteo découpé
      dashboard.py         # moyennes glissantes 7j et assemblage tableau de bord
    templates/
      partials/
        _pagination.html
        _season_summary.html
      ...
    static/pellet_mgmt_app/
      css/style.css
      js/dashboard.js
    tests/
      __init__.py
      test_models.py
      test_stock.py
      test_historique.py
      test_dashboard.py
      test_weather.py
  ```
- **Rationale** : Conventionnel Django (`python manage.py test` découvre nativement `tests/test_*.py`), zéro friction sur les dépendances transverses (`views/historique.py` appelle `services/stock.py` et `services/historique.py`), et `pellet_mgmt_proj/urls.py` reste inchangé grâce à `views/__init__.py`.
- **Alternative considérée** : *Tranches verticales par domaine* (`pellet_mgmt_app/stock/`, `historique/`, `dashboard/` regroupant chacun vues/services/tests) — écartée car, sur un projet d'environ 2 200 lignes, elle multiplie les micro-fichiers de 15 lignes et laisse `models.py` à la racine pour les migrations Django.

### 3. Décomposition fine des services (`services/`)
- **`services/calendar.py`** : Regroupe les constantes (`SEASON_START_MONTH`, `FRENCH_MONTHS`, `CALENDAR_SLOTS`, `CALENDAR_LABELS`) et les fonctions pures `get_heating_season`, `format_season_label`, `resolve_season_slot_date`.
- **`services/weather.py`** (remplace `pellet_mgmt_app/weather.py`) : Découpe `fetch_douai_daily_mean_temperatures` (57 L -> ~20 L) en helpers dédiés :
  - `_build_weather_cache_key(start_date, end_date)`
  - `_fetch_archive_temperatures(start_date, end_date)`
  - `_fetch_recent_temperatures()`
  - `_merge_missing_temperatures(temperatures, recent, start_date, end_date)`
  - `_request_json` et `_parse_daily_mean_temperatures` conservés courts et lisibles.
- **`services/dashboard.py`** : Découpe `build_seasonal_consumption_data` (125 L -> ~25 L) en fonctions pures courtes :
  - `fetch_daily_normal_consumption_counts()`
  - `_group_totals_by_season(counts)`
  - `_fetch_weather_for_seasons(...)`
  - `_compute_rolling_consumption(counts, current_date)`
  - `_compute_rolling_temperature(daily_temperatures, current_date)`
  - `_compute_season_average_temperature(daily_temperatures, season_start, cutoff_date)`
  - `_build_single_season_data(...)`
  - `build_seasonal_consumption_data(...)` et `get_seasonal_consumption_dashboard_data(...)`.
- **`services/stock.py`** : Extrait `StockView` hors de `views.py` et ajoute `get_stock_summaries()` qui centralise l'instanciation et `update_stat()`, supprimant la duplication entre `views/stock.py` et `views/historique.py`.
- **`services/historique.py`** : Isolé avec `_resolve_page_size`, `_resolve_page_number`, `get_paginated_consommations`.
- **`services/__init__.py`** : Ré-exporte les points d'entrée publics pour garder des imports lisibles.

### 4. Allègement des vues (`views/`)
- Chaque module de `views/` se concentre sur le cycle requête/réponse HTTP (~10-15 L par vue) :
  - `views/stock.py` : `_create_pellet_type_from_post(post_data)` + `stock(request)`.
  - `views/historique.py` : `_create_consommation_from_post(post_data)` + `_resolve_pagination_params(request)` + `historique(request)`.
  - `views/dashboard.py` : `dashboard(request)` décorée par `@require_GET`.

### 5. Extraction du JS et découpage des templates
- **`static/pellet_mgmt_app/js/dashboard.js`** : Extrait tout le script inline de `dashboard.html` et factorise les deux initialisations Chart.js quasi identiques dans une fabrique unique `createSeasonalChart(canvas, config)` (paramétrée par `labels`, `datasets`, `yTitle`, `beginAtZero`, `formatTooltipValue`, `onLegendClick`), accompagnée de petits helpers (`smoothCenteredSeries`, `buildLineDatasets`, `formatMonthTick`, `setSeasonVisibility`, `bindSeasonToggles`).
- **`templates/partials/_season_summary.html`** : Extrait le bloc carte + tableau de synthèse par saison hors de `dashboard.html`.
- **`templates/partials/_pagination.html`** : Extrait la barre de résumé + sélecteur `page_size` et/ou la navigation Bootstrap 5 hors de `historique.html` (ou deux includes / blocs clairs afin que `historique.html` reste concis).

### 6. Réorganisation de la suite de tests (`tests/`)
- Remplacer `pellet_mgmt_app/tests.py` par un package `pellet_mgmt_app/tests/` découpé par domaine (`test_models.py`, `test_stock.py`, `test_historique.py`, `test_dashboard.py`, `test_weather.py`).
- Mettre à jour les cibles de `patch(...)` pour pointer vers les modules effectifs (`pellet_mgmt_app.services.dashboard.fetch_douai_daily_mean_temperatures` et `pellet_mgmt_app.services.weather.urllib.request.urlopen`).
- Dans `test_dashboard.py`, adapter le test qui inspectait le JS inline afin qu'il vérifie :
  1. l'inclusion de `pellet_mgmt_app/js/dashboard.js` dans le HTML de `/dashboard/`,
  2. la présence des fonctions/options attendues (`smoothCenteredSeries`, `cubicInterpolationMode: 'monotone'`, `tension: 0.4`, `setSeasonVisibility`, `setDatasetVisibility`) dans le fichier statique résolu via `django.contrib.staticfiles.finders.find`.

### 7. Compatibilité PostgreSQL 15 / SQLite, migrations et infrastructure
- **Double moteur DB** : Aucune requête ORM ni type de champ n'est modifié dans sa sémantique ; compatibilité PostgreSQL 15 et SQLite strictement conservée.
- **Migrations / `startContaineur.sh`** : `pellet_mgmt_app/models.py` et `pellet_mgmt_app/migrations/` sont intacts ; `makemigrations --check --dry-run` doit rester `No changes detected`.
- **Infrastructure & config** : Aucune modification requise sur `Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env` ou `test.env` (`Dockerfile` copie déjà récursivement tout `pellet_mgmt_app/`, incluant les nouveaux sous-packages et `static/pellet_mgmt_app/js/`).

## Risks / Trade-offs

- **[Conflit fichier plat vs package Python]** (ex. laisser `services.py` et `services/` ou `tests.py` et `tests/` en parallèle) → Supprimer chaque fichier plat au moment exact où son package de remplacement est créé, et lancer `python manage.py test` après chaque étape.
- **[Cibles de mock cassées lors du déplacement des modules]** → Mettre à jour les chemins `patch(...)` dans les tests déplacés et vérifier qu'aucun test ne dépend accidentellement d'un appel réseau réel ou d'un ancien import.
- **[Chargement de `dashboard.js` en statique]** → Réutilise exactement `{% static 'pellet_mgmt_app/js/dashboard.js' %}` déjà fonctionnel pour `style.css` ; un test dédié vérifie la résolution du fichier via `staticfiles.finders` et sa présence dans le rendu HTML.
