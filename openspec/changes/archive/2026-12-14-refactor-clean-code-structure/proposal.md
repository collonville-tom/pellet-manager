# Proposal

## Why

Au fil des évolutions fonctionnelles (tableau de bord saisonnier, météo de Douai, pagination de l'historique), le code de `pellet_mgmt_app` s'est concentré dans quelques fichiers monolithiques (`tests.py` de 876 lignes, `services.py` de 306 lignes avec une fonction de 125 lignes, `dashboard.html` mêlant 200 lignes de JavaScript inline dupliqué et `views.py` mélangeant vues et logique métier `StockView`). Une réorganisation Clean Code iso-fonctionnelle améliore la lisibilité, limite le couplage entre domaines et facilite la maintenance future.

## What Changes

- Découpage des couches applicatives en packages organisés par domaine fonctionnel (`views/`, `services/`, `tests/`) avec façades `__init__.py` propres.
- Déplacement de la logique de calcul de stock (`StockView`) hors des vues vers le domaine `services/stock.py`, et suppression de la duplication entre les vues `stock` et `historique`.
- Décomposition des fonctions longues en petites unités ciblées et testables (< 25 lignes par fonction) :
  - `build_seasonal_consumption_data` (125 lignes) découpée entre `services/calendar.py` et `services/dashboard.py`.
  - `fetch_douai_daily_mean_temperatures` (57 lignes) découpée dans `services/weather.py`.
  - Vues `stock` et `historique` simplifiées via des helpers dédiés.
- Extraction des 200 lignes de JavaScript inline de `dashboard.html` vers `static/pellet_mgmt_app/js/dashboard.js` avec factorisation des deux configurations Chart.js dupliquées, et découpage des blocs HTML réutilisables/lourds dans `templates/partials/` (`_pagination.html`, `_season_summary.html`).
- Découpage de la suite monolithique `tests.py` en modules ciblés par domaine (`tests/test_models.py`, `test_stock.py`, `test_historique.py`, `test_dashboard.py`, `test_weather.py`) en maintenant l'intégralité de la couverture existante.

### Hors périmètre (Out of Scope)

- Aucun changement de comportement fonctionnel, d'URL, de libellé utilisateur ou de rendu visuel.
- Aucune refonte des formulaires POST existants (`stock`, `historique`) ni modification de la logique de calcul de stock (pas de changement des requêtes métier de `StockView` au-delà de son extraction propre).
- Aucune modification des modèles Django (`pellet_mgmt_app/models.py`) ni création de migration de base de données.
- Aucun ajout de dépendance Python ou de toolchain frontend Node/JS.

## Capabilities

### New Capabilities

_(Aucune — refactoring interne iso-fonctionnel avec `skip_specs: true` dans `.openspec.yaml`.)_

### Modified Capabilities

_(Aucune — toutes les exigences et scénarios existants de `pellet-catalog`, `stock-calculation`, `consumption-tracking` et `consumption-dashboard` restent inchangés.)_

## Impact

- **Code applicatif** : réorganisation interne de `pellet_mgmt_app/` (`views/`, `services/`, `tests/`, `templates/partials/`, `static/pellet_mgmt_app/js/dashboard.js`, suppression des anciens fichiers plats remplacés `views.py`, `services.py`, `weather.py`, `tests.py`). `pellet_mgmt_proj/urls.py` et `pellet_mgmt_app/models.py` restent inchangés.
- **Schéma PostgreSQL / migrations** : aucun changement de schéma, aucune migration ni breaking change.
- **Dépendances & environnement** : aucune nouvelle dépendance Python (`Dockerfile`, `Jenkinsfile`, `docker-compose.yml` inchangés), aucune nouvelle variable d'environnement (`.env`, `test.env` inchangés).
- **Versioning (`VERSION`)** : aucune modification immédiate ; un incrément de version (patch) pourra être appliqué avant le prochain merge `develop` -> `main` si ce refactoring fait l'objet d'une release dédiée.
