# Tasks

## 1. Identification de la saison de chauffe courante côté service

- [ ] 1.1 Mettre à jour `pellet_mgmt_app/services/dashboard.py` pour calculer `is_current = (season == get_heating_season(ctx.reference_today))` et exposer `"is_current"` sur chaque entrée de `datasets`, `weather_datasets` et `seasons_summary`.
- [ ] 1.2 Ajouter les tests unitaires dans `pellet_mgmt_app/tests/test_dashboard.py` (`SeasonalConsumptionServiceTest`) vérifiant `is_current` sur `datasets`, `weather_datasets` et `seasons_summary` (cas avec saison en cours présente et cas limite où la saison calendaire courante est vide) ; exécuter `python manage.py test pellet_mgmt_app.tests.test_dashboard`.

## 2. Rendu visuel des courbes et du tableau de synthèse

- [ ] 2.1 Ajouter dans `pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js` les helpers purs `hexToRgba` et `resolveSeriesStyle` (constantes `CURRENT_SEASON_WIDTH = 3.5`, `PAST_SEASON_WIDTH = 1.75`, `DEFAULT_SEASON_WIDTH = 2`, `PAST_SEASON_ALPHA = 0.35`, `order: 0` vs `1`, traits pleins continus sans `borderDash`) et les brancher dans `buildLineDatasets` afin de couvrir automatiquement le graphique de consommation et le graphique des températures (y compris le cas où aucune saison n'a `is_current`).
- [ ] 2.2 Mettre à jour `pellet_mgmt_app/templates/partials/_season_summary.html` pour afficher la saison courante (`season.is_current`) en gras avec le badge Bootstrap « En cours » (sans script inline).
- [ ] 2.3 Ajouter les tests d'intégration dans `pellet_mgmt_app/tests/test_dashboard.py` (`DashboardViewTest`) couvrant la présence de `is_current` dans le payload JSON, l'affichage du badge « En cours » uniquement sur la saison courante (et son absence si la saison courante est vide), ainsi que la présence des helpers de transparence (`hexToRgba`, `resolveSeriesStyle`) et l'absence de `borderDash` dans `dashboard.js` ; exécuter `python manage.py test pellet_mgmt_app.tests.test_dashboard`.

## 3. Passe Clean Code & Clean Architecture

- [ ] 3.1 Auditer tous les fichiers modifiés (`git diff`) : contrôler que chaque fonction Python et JS ajoutée ou modifiée reste sous ~25 lignes avec faible imbrication, que `views/dashboard.py` reste mince et intouchée, qu'il n'existe aucun bloc dupliqué ni script inline dans les templates, puis ré-exécuter l'intégralité de la suite de tests.

## 4. Vérification finale

- [ ] 4.1 Exécuter la suite complète (`python manage.py test`) et vérifier qu'aucune migration manquante n'existe (`python manage.py makemigrations --check --dry-run`).

## Workflow follow-up

- Après validation de l'implémentation, archiver le changement (`openspec archive`) afin de synchroniser la spec principale `consumption-dashboard`.
