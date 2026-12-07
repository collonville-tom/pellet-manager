# Tasks

## 1. Client météo Open-Meteo (Douai) et cache mémoire

- [x] 1.1 Créer `pellet_mgmt_app/weather.py` implémentant `WeatherFetchError` et `fetch_douai_daily_mean_temperatures(start_date, end_date, today=None)` via `urllib.request` (coordonnées Douai `50.3714, 3.0800`, fuseau `Europe/Paris`, `temperature_2m_mean`, timeout 5 s, appel principal `archive-api.open-meteo.com/v1/archive` + complément `api.open-meteo.com/v1/forecast` si la plage couvre les 7 derniers jours, cache mémoire `django.core.cache.cache` 24h historique / 6h récent sans mise en cache des erreurs) ; vérifier l'import du module et la gestion d'erreurs.
- [x] 1.2 Ajouter les tests unitaires du client météo dans `pellet_mgmt_app/tests.py` (en mockant `urllib.request.urlopen` sans appel réseau réel) couvrant le parsing JSON Open-Meteo, le complément récent pour les 7 derniers jours, l'utilisation du cache mémoire au second appel et la levée de `WeatherFetchError` en cas d'erreur réseau/timeout/JSON invalide ; vérifier avec `python manage.py test pellet_mgmt_app.tests`.

## 2. Intégration météo dans le service de calcul saisonnier

- [x] 2.1 Étendre `pellet_mgmt_app/services.py` pour injecter `weather_fetcher` (par défaut `fetch_douai_daily_mean_temperatures`), appeler la météo uniquement si `has_data` est vrai sur `[min_start - 6j .. max_cutoff]`, calculer `weather_datasets` (moyenne glissante 7 jours en °C alignée sur les 366 slots avec mêmes labels/couleurs et gestion bissextile/troncature `today`), ajouter `avg_temp` (arrondi au dixième) dans `seasons_summary` et exposer `weather_available` avec dégradation gracieuse sur `WeatherFetchError` ; vérifier la structure retournée par les fonctions de service.
- [x] 2.2 Ajouter les tests unitaires dans `pellet_mgmt_app/tests.py` couvrant la moyenne glissante 7 jours des températures (fenêtre complète, incomplète et vide), la moyenne globale par saison (`avg_temp`), l'alignement bissextile (`29/02`/`01/03`) et la troncature à `today`, l'absence d'appel météo en état vide et la dégradation gracieuse (`weather_available=False`, `avg_temp=None`) lorsque `weather_fetcher` échoue ; vérifier avec `python manage.py test pellet_mgmt_app.tests`.

## 3. Vue, double graphique Chart.js et synchronisation des contrôles

- [x] 3.1 Mettre à jour la vue `dashboard` dans `pellet_mgmt_app/views.py` pour transmettre `weather_datasets` dans `chart_data` et `weather_available` dans le contexte du template ; vérifier que la vue reste `@require_GET` et compatible avec les tests existants.
- [x] 3.2 Mettre à jour `pellet_mgmt_app/templates/dashboard.html` pour ajouter la carte du second graphique météo (`#seasonalWeatherChart`, températures moyennes lissées sur 7 jours à Douai en °C, lissage `smoothCenteredSeries` + `cubicInterpolationMode: 'monotone'`, alerte discrète si `weather_available` est faux), ajouter la colonne « Température moyenne (°C) » dans le tableau « Synthèse par saison de chauffe » (valeur formatée ou `—`), et centraliser la visibilité dans `setSeasonVisibility(index, visible)` synchronisée entre les interrupteurs du tableau et les légendes des deux graphiques ; vérifier le rendu HTML.
- [x] 3.3 Mettre à jour et compléter les tests de vue dans `pellet_mgmt_app/tests.py` (en mockant `fetch_douai_daily_mean_temperatures` pour rester 100 % hors-ligne) vérifiant l'affichage nominal du second graphique `#seasonalWeatherChart`, des `weather_datasets` JSON et de la colonne « Température moyenne (°C) », la synchronisation de visibilité (`setSeasonVisibility`), la dégradation gracieuse (HTTP 200 + alerte météo indisponible + `—` dans le tableau) et l'absence d'appel météo lorsque la base est vide ; vérifier avec `python manage.py test pellet_mgmt_app.tests`.

## 4. Vérification d'intégration

- [x] 4.1 Exécuter la suite complète `python manage.py test` en mode SQLite (`test.env`) et vérifier que tous les tests passent sans aucun appel réseau sortant.
- [x] 4.2 Vérifier qu'aucune migration de base de données n'est générée (`python manage.py makemigrations --check --dry-run`) et qu'aucun fichier d'infrastructure (`Dockerfile`, `Jenkinsfile`, `test.env`) n'a été modifié.

## Workflow follow-up

- Vérifier visuellement les deux graphiques (consommation + températures de Douai) et les interrupteurs synchronisés en local (`./rebuild.sh`).
- Archiver le changement (`openspec archive`) une fois l'implémentation validée.
- Incrémenter `VERSION` avant le merge `develop` → `main` pour la release Jenkins.
