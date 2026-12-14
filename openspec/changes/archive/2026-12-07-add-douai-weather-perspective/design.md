# Design

## Context

Voir `proposal.md` pour la motivation et `specs/consumption-dashboard/spec.md` pour les exigences ajoutées et modifiées.

Le tableau de bord (`/pellet_mgmt_app/dashboard/`) repose actuellement sur :
- `pellet_mgmt_app/services.py` (agrégation ORM compatible PostgreSQL 15 / SQLite + séries saisonnières 366 jours en Python pur),
- `pellet_mgmt_app/views.py` (`dashboard` en `@require_GET`),
- `pellet_mgmt_app/templates/dashboard.html` (Chart.js 4.4.7 via CDN, `json_script`, lissage graphique `smoothCenteredSeries` et interrupteurs `.season-toggle`).

Contrainte clé du besoin : **aucune modification du schéma de base de données** (pas de modèle ni de migration) et récupération **à la volée** des températures de Douai (France).

## Goals / Non-Goals

**Goals:**
- Récupérer à la volée les températures moyennes quotidiennes de Douai (`50.3714°N, 3.0800°E`, `Europe/Paris`) sans dépendance Python supplémentaire et sans stockage en base de données.
- Minimiser la latence et les appels sortants grâce à un appel agrégé sur la plage globale des saisons + mise en cache mémoire temporaire.
- Aligner visuellement et fonctionnellement le graphique de températures sous le graphique de consommation (même axe 366 jours, mêmes couleurs, même contrôle de visibilité synchronisé).
- Garantir une dégradation gracieuse totale en cas de panne/timeout réseau et des tests unitaires/vues 100 % hors-ligne.

**Non-Goals:**
- Ne pas introduire de stockage persistant (base de données, fichier disque ou Redis).
- Ne pas introduire de dépendance externe Python (`requests`, `httpx`, etc.).
- Ne pas ajouter de formulaire ni de sélection de ville.

## Decisions

### 1. Source météo externe : Open-Meteo (sans clé API) via `urllib.request`
- **Choix** : Créer un module dédié `pellet_mgmt_app/weather.py` interrogeant l'API publique gratuite Open-Meteo pour Douai (`DOUAI_LATITUDE = 50.3714`, `DOUAI_LONGITUDE = 3.0800`, `timezone = "Europe/Paris"`, `daily = "temperature_2m_mean"`) via `urllib.request.urlopen` (bibliothèque standard Python, timeout de 5 secondes) :
  - Requête principale sur `https://archive-api.open-meteo.com/v1/archive` pour la plage globale `[earliest_season_start - 6 jours .. latest_cutoff_date]` (un seul appel pour toutes les saisons).
  - Si `latest_cutoff_date` se situe dans les 7 derniers jours (zone où l'archive ERA5 d'Open-Meteo peut avoir 2 à 5 jours de latence), requête complémentaire sur `https://api.open-meteo.com/v1/forecast?daily=temperature_2m_mean&past_days=7&forecast_days=0` pour combler uniquement les dates manquantes récentes (sans faire échouer l'ensemble si ce complément échoue).
- **Pourquoi** :
  - Gratuit, sans clé API (aucun secret à gérer dans `.env` ou `test.env`), historique couvrant plusieurs décennies.
  - `urllib.request` évite d'ajouter une dépendance Python à synchroniser dans `Dockerfile` et `Jenkinsfile`.
- **Alternatives considérées** :
  - *Météo-France / OpenWeatherMap* : nécessite une clé API / authentification OAuth ou un plan payant pour l'historique multi-années.
  - *Bibliothèque `requests`* : ajouterait une dépendance externe inutile pour deux appels `GET` JSON simples.

### 2. Mise en cache temporaire en mémoire (sans base de données)
- **Choix** : Utiliser `django.core.cache.cache` (backend `LocMemCache` par défaut dans Django, 100 % en mémoire, zéro table en base) avec une clé déterministe incluant les coordonnées et la plage `(start_date, end_date)` :
  - TTL de **24 heures** si `end_date` est antérieure à `today - 7 jours` (données historiques figées).
  - TTL de **6 heures** si la plage inclut les 7 derniers jours (saison en cours).
  - Ne jamais mettre en cache une erreur réseau (permet une reprise immédiate au rechargement suivant).
- **Pourquoi** : Évite les appels Open-Meteo répétés et la latence à chaque actualisation de `/pellet_mgmt_app/dashboard/` tout en respectant strictement la contrainte « aucune modification de la base de données ».

### 3. Calcul des séries météo et de la moyenne par saison dans `pellet_mgmt_app/services.py`
- **Choix** :
  - Étendre `build_seasonal_consumption_data(...)` / `get_seasonal_consumption_dashboard_data(...)` avec un paramètre optionnel injectable `weather_fetcher` (par défaut `fetch_douai_daily_mean_temperatures`) et un bloc `try/except WeatherFetchError` assurant la dégradation gracieuse.
  - Si `has_data` est `False`, aucun appel météo n'est déclenché.
  - Pour chaque saison affichée, construire en Python pur (100 % compatible PostgreSQL 15 et SQLite) :
    - `weather_datasets` : une série alignée sur `CALENDAR_SLOTS` (366 positions), même `label` et même `color` que la série de consommation ; pour chaque jour valide `d <= cutoff_date`, calculer la moyenne sur les valeurs météo disponibles dans `[d - 6 .. d]` (arrondie à 2 décimales), ou `None` si aucune mesure n'est disponible dans cette fenêtre (et `None` pour le `29/02` non bissextile ou après `cutoff_date`).
    - `avg_temp` dans chaque entrée de `seasons_summary` : moyenne arithmétique arrondie au dixième (`round(sum / count, 1)`) des températures quotidiennes observées dans `[01/09/N .. cutoff_date]`, ou `None` si indisponible.
    - Un booléen `weather_available` (`True` si la récupération a réussi avec au moins une mesure, `False` sinon).
- **Pourquoi** : Garde toute la logique métier testable unitairement en Python pur sans accès réseau ni SQL spécifique au moteur de base de données.

### 4. Double graphique Chart.js et synchronisation unifiée (`dashboard.html`)
- **Choix** :
  - Injecter un seul payload JSON via `{{ chart_data|json_script:"seasonal-consumption-data" }}` contenant `labels`, `datasets` (consommation) et `weather_datasets` (températures, liste vide si `weather_available` est `False`).
  - Afficher une seconde carte juste sous le graphique de consommation :
    - Si `weather_available` : `<canvas id="seasonalWeatherChart">` (hauteur `360px`), même axe X mensuel, axe Y en `°C` (sans `beginAtZero: true` pour bien lire les températures négatives et positives), même lissage graphique `smoothCenteredSeries(series.data, 3)` + `cubicInterpolationMode: 'monotone'` + `tension: 0.4`, infobulle affichant la valeur exacte de la moyenne 7 jours (`${value.toFixed(1)} °C`).
    - Sinon : une alerte Bootstrap `alert-warning` discrète indiquant que les données météo de Douai sont temporairement indisponibles.
  - Dans le tableau « Synthèse par saison de chauffe », ajouter la colonne `Température moyenne (°C)` affichant `{{ season.avg_temp|floatformat:1 }} °C` ou `—`.
  - Centraliser la visibilité dans une fonction JS `setSeasonVisibility(index, visible)` qui met à jour `consumptionChart`, `weatherChart` (s'il existe) et le switch `.season-toggle[data-season-index="${index}"]` ; brancher cette fonction sur les switches ET sur le `plugins.legend.onClick` des deux graphiques.

### 5. Impact infrastructure, migrations et configuration
- **Modèles & migrations** : aucune modification de `pellet_mgmt_app/models.py` → aucune migration générée, compatibilité totale avec `startContaineur.sh` et PostgreSQL 15 / SQLite.
- **`Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env`, `test.env`** : aucune mise à jour nécessaire.

## Risks / Trade-offs

- **[Indisponibilité ou latence d'Open-Meteo] →** Timeout strict de 5 s, capture des erreurs réseau/JSON (`WeatherFetchError`), cache mémoire `LocMemCache` (6h/24h) et affichage dégradé propre sans jamais bloquer le graphique de consommation.
- **[Cache mémoire perdu au redémarrage du conteneur] →** Acceptable et cohérent avec la contrainte « à la volée sans base de données » ; le premier affichage après redémarrage ré-interroge Open-Meteo puis remet en cache.
- **[Appels réseau accidentels pendant `python manage.py test`] →** Les tests unitaires passent un `weather_fetcher` simulé et les tests de vue mockent `fetch_douai_daily_mean_temperatures` via `unittest.mock.patch` (garantit une CI Jenkins 100 % déterministe et hors-ligne).

## Migration Plan

Aucune migration de base de données ni changement d'environnement ou de dépendance. Déploiement standard via `develop` → CI Jenkins (`python manage.py test` + build Docker) → incrément de `VERSION` → merge sur `main`.
