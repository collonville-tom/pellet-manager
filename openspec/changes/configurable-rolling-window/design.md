# Design

## Context

Voir `proposal.md` (section *Why*) pour la motivation.

État actuel du tableau de bord :
- `pellet_mgmt_app/services/dashboard.py` fixe `ROLLING_WINDOW_DAYS = 7` et l'utilise à la fois pour la consommation (`_compute_rolling_consumption`) et pour la météo (`_compute_rolling_temperature`, `_fetch_weather_for_seasons`).
- `pellet_mgmt_app/views/dashboard.py` expose `@require_GET def dashboard(request)` sans paramètres GET, en transmettant `chart_data` (via `json_script`) au template `dashboard.html`.
- `pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js` trace les deux graphiques Chart.js (`seasonalConsumptionChart` et `seasonalWeatherChart`) avec un lissage centré fixe `smoothCenteredSeries(series.data, 3)` et synchronise la visibilité des saisons avec `partials/_season_summary.html`.
- `pellet_mgmt_app/forms.py` fournit déjà `HistoriquePaginationForm` comme modèle de validation GET avec repli gracieux.
- `pellet_mgmt_app/tests/test_dashboard.py` teste le contrat exact des clés de `get_seasonal_consumption_dashboard_data` (ligne 429), ce qui devra refléter l'ajout de `window_days`.

## Goals / Non-Goals

**Goals :**
- Permettre à l'utilisateur d'ajuster fluidement la fenêtre de moyenne glissante de consommation de `1` à `15` jours (défaut `7`) via un curseur Bootstrap 5 sans rechargement de page ni appel météo supplémentaire.
- Garantir la parité mathématique exacte (au centième près) entre le calcul serveur Python (`?window=N`) et le recalcul temps réel JavaScript, y compris aux bords de saison (fin août), pour les années bissextiles (29 février / 1er mars) et à la troncature `today`.
- Maintenir le graphique des températures de Douai strictement figé sur une moyenne glissante de 7 jours.
- Conserver une URL synchronisée (`?window=N`) et un fonctionnement dégradé `<noscript>` via formulaire GET standard.

**Non-Goals :**
- Modifier la fenêtre glissante du graphique météo de Douai.
- Persister le réglage de fenêtre en base de données ou en session/cookie.
- Introduire un endpoint AJAX dédié (toutes les données brutes nécessaires pour `1..15` jours tiennent déjà dans quelques centaines d'entiers par saison dans le JSON initial).

## Decisions

### 1. Validation GET via Django `Form` (`DashboardFilterForm`)
- **Choix** : ajouter dans `pellet_mgmt_app/forms.py` les constantes `DASHBOARD_ROLLING_WINDOW_MIN = 1`, `DASHBOARD_ROLLING_WINDOW_MAX = 15`, `DASHBOARD_ROLLING_WINDOW_DEFAULT = 7` et la classe `DashboardFilterForm(forms.Form)` exposant `get_window_days() -> int`.
- **Comportement** : si `window` est absent, vide, non entier ou hors `[1..15]`, `get_window_days()` renvoie `7` sans lever d'exception ni bloquer le rendu (HTTP 200).
- **Justification** : respecte la direction architecturale du projet (Django `Form` plutôt que `request.GET.get(...)` brut dans la vue) et reprend exactement le pattern déjà validé pour `HistoriquePaginationForm`.
- **Alternative considérée** : renvoyer HTTP 400 pour une valeur invalide — moins résilient pour une URL partagée ou modifiée à la main.

### 2. Séparation des fenêtres consommation vs météo dans `services/dashboard.py`
- **Choix** :
  - Conserver `ROLLING_WINDOW_DAYS = 7` (et `WEATHER_ROLLING_WINDOW_DAYS = 7`) pour la rétrocompatibilité des imports existants et pour la météo (`_fetch_weather_for_seasons` et `_compute_rolling_temperature` restent sur `7` jours).
  - Ajouter un paramètre optionnel `window_days: int = ROLLING_WINDOW_DAYS` sur `build_seasonal_consumption_data` et `get_seasonal_consumption_dashboard_data` (normalisé défensivement dans `[1..15]`, repli sur `7`).
  - Stocker `window_days` dans `_DashboardBuildContext` pour `_compute_rolling_consumption(counts, current_date, window_days)`.
  - Exposer dans chaque dataset de consommation :
    - `data` : série déjà lissée sur `window_days` (préserve 100 % du contrat existant),
    - `daily_counts` : liste de 366 valeurs alignées sur `CALENDAR_SLOTS` (`int` pour tout jour réel `<= cutoff_date`, `None` pour un 29 février inexistant ou un jour futur `> cutoff_date`),
    - `preamble_counts` : liste de `14` entiers (`DASHBOARD_ROLLING_WINDOW_MAX - 1`) couvrant du 18 août au 31 août précédant le 1er septembre de la saison.
  - Exposer `window_days` au premier niveau du retour service et dans `chart_data` (`window_days`, `min_window`, `max_window`).
- **Justification** : permet un recalcul côté client O(366) instantané (< 1 ms) sans aucune requête réseau supplémentaire, tout en garantissant que le rendu serveur (`?window=12`) calcule exactement les mêmes points.
- **Alternative considérée** : recharger la page entière à chaque mouvement du curseur ou créer une API JSON dédiée — un rechargement rend un `<input type="range">` saccadé et relance la vue complète ; une API REST ajoute une route et de la latence réseau inutile pour ~380 petits entiers par saison.

### 3. Parité mathématique et lissage graphique adaptatif côté client (`dashboard.js`)
- **Choix** :
  - Recalcul exact de la moyenne glissante sur `N` jours (`computeRollingSeries(preambleCounts, dailyCounts, windowDays)`) en accumulant les jours calendaires réels dans une liste `realDays = [...preambleCounts]` :
    - pour chaque slot `0..365`, si `dailyCounts[i] === null`, produire `null` sans l'ajouter à `realDays` (gère à l'identique l'absence du 29 février non bissextile et la troncature après `cutoff_date`) ;
    - sinon ajouter `dailyCounts[i]` à `realDays`, sommer les `N` derniers éléments et arrondir `Math.round((sum / N) * 100) / 100`.
  - Lissage graphique visuel adaptatif pour la consommation uniquement :
    - `resolveSmoothingHalfWindow(windowDays)` : `0` si `windowDays === 1`, sinon `Math.min(3, Math.floor((windowDays - 1) / 2))` (soit `3` pour `windowDays >= 7`, strictement identique au rendu actuel à 7 jours, et `0` à 1 jour pour ne pas masquer les pics quotidiens) ;
    - `tension` : `0` si `windowDays === 1`, sinon `0.4`.
    - Les infobulles lisent toujours `rawData` (la moyenne glissante exacte à `N` jours).
  - Mise à jour en place des datasets du graphique de consommation (`dataset.rawData`, `dataset.data`, `dataset.tension`) + titre de l'axe Y + libellé du curseur + titre de la carte + `consumptionChart.update('none')`, **sans recréer l'instance Chart.js** afin de préserver intégralement la visibilité des saisons masquées/affichées.
  - Synchronisation non intrusive de l'URL via `window.history.replaceState` (`?window=N`), avec garde-fou si `history.replaceState` n'est pas disponible.
- **Justification** : zéro scintillement, préservation naturelle de l'état des interrupteurs de saisons et parité mathématique stricte avec le service Python.

### 4. Intégration UI épurée dans `dashboard.html`
- **Choix** :
  - Placer le contrôle dans un partiel dédié `pellet_mgmt_app/templates/partials/_consumption_window_control.html` inclus dans l'en-tête de la carte de consommation (`card-header d-flex flex-wrap justify-content-between align-items-center gap-3`).
  - Utiliser uniquement des composants Bootstrap 5.3 natifs : `<label>`, `<input type="range" class="form-range" min="1" max="15" step="1" value="{{ window_days }}">`, un badge discret affichant la valeur (`7 jours` / `1 jour`), et un `<noscript><button type="submit" ...>Appliquer</button></noscript>`.
  - Remplacer dans le sous-titre de page la mention figée « sur 7 jours » par une formulation neutre cohérente (« moyenne glissante ajustable (sacs/jour, hors pertes) et températures moyennes à Douai (7 jours) »), et mettre à jour le titre de la carte de consommation dynamiquement.

### 5. Compatibilité base de données, migrations et infrastructure
- **PostgreSQL 15 & SQLite** : la requête ORM unique `fetch_daily_normal_consumption_counts()` reste strictement inchangée ; compatibilité totale PostgreSQL 15 et SQLite.
- **Migrations (`startContaineur.sh`)** : aucune modification de modèle, aucune migration générée (`python manage.py makemigrations --check --dry-run` propre).
- **Dépendances & configuration** : aucun paquet Python, aucune bibliothèque JS supplémentaire et aucune variable d'environnement ajoutés (`Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env`, `test.env` inchangés).

### Clean Code & Clean Architecture

- **Organisation cible des fichiers et regroupement fonctionnel** :
  - `pellet_mgmt_app/forms.py` : ajout de `DashboardFilterForm` et de ses bornes (`DASHBOARD_ROLLING_WINDOW_MIN/MAX/DEFAULT`) au côté de `HistoriquePaginationForm`.
  - `pellet_mgmt_app/services/dashboard.py` : logique métier pure (normalisation défensive de `window_days`, calcul glissant paramétrable, construction de `daily_counts` et `preamble_counts` via des helpers dédiés).
  - `pellet_mgmt_app/views/dashboard.py` : vue fine (< 25 lignes) instanciant `DashboardFilterForm(request.GET)` et transmettant `window_days` au service et au contexte.
  - `pellet_mgmt_app/templates/partials/_consumption_window_control.html` : partiel court et focalisé (< 30 lignes) pour le curseur Bootstrap 5.
  - `pellet_mgmt_app/templates/dashboard.html` : inclusion du partiel sans `<script>` ni `<style>` inline (largeur discrète du curseur gérée dans `style.css`).
  - `pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js` : fonctions courtes et mono-responsabilité (`computeRollingSeries`, `resolveSmoothingHalfWindow`, `updateConsumptionChartWindow`, `bindWindowSlider`).
  - `pellet_mgmt_app/tests/test_dashboard.py` : classes de tests cohérentes par domaine (`DashboardFilterFormTest`, `SeasonalConsumptionServiceTest`, `DashboardViewTest`).
- **Frontières entre couches** :
  - Validation des entrées GET isolée dans `forms.py`.
  - Calculs métier et préparation des séries isolés dans `services/dashboard.py`.
  - Vue HTTP fine (`views/dashboard.py`) et présentation pure (`templates/` + `js/dashboard.js` + `css/style.css`).
- **Seuils de granularité visés** :
  - Chaque fonction Python et JavaScript créée ou modifiée reste **< 25 lignes**, avec faible imbrication et nommage explicite.
  - Aucun bloc `<script>` ou `<style>` inline dans les templates HTML.
- **Tests de caractérisation en amont** :
  - Vérifier que la suite existante `pellet_mgmt_app.tests.test_dashboard` passe intégralement avant modification, et ajouter si besoin un test de caractérisation sur la séparation consommation/météo avant de paramétrer `services/dashboard.py`.

## Risks / Trade-offs

- **[Divergence de calcul entre Python et JS]** Un écart d'arrondi ou de gestion du 29 février entre le backend et le frontend provoquerait un léger saut au premier mouvement du curseur → **Mitigation** : algorithme identique basé sur `preamble_counts` (14 jours de fin août) + `daily_counts` (skipping `null`) et test unitaire vérifiant que la reconstruction depuis `preamble_counts` + `daily_counts` produit exactement `dataset["data"]` pour `window_days` = `1`, `7` et `15` (y compris 1er sept., 29 fév., 1er mars).
- **[Sur-lissage visuel à `window=1`]** Conserver `smoothCenteredSeries(..., 3)` quand l'utilisateur choisit `1 jour` masquerait les variations journalières → **Mitigation** : lissage visuel proportionnel (`halfWindow = 0` et `tension = 0` à 1 jour, `halfWindow = 3` et `tension = 0.4` à 7+ jours).
- **[Contrat de test existant sur les clés du payload]** `test_dashboard_payload_contract_colors_and_summary_table_structure` vérifie l'ensemble exact `set(result.keys())` → **Mitigation** : mettre à jour cette assertion explicitement pour inclure `window_days` (et couvrir `daily_counts` / `preamble_counts` sur les datasets).

## Migration Plan

- Aucune migration de base de données ni modification d'infrastructure.
- Déploiement standard par build Docker ; rollback immédiat sans impact sur les données.
