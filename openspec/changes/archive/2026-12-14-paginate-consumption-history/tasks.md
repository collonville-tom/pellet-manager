# Tasks

## 1. Validation des paramètres et service de pagination SQL

- [x] 1.1 Créer `pellet_mgmt_app/forms.py` avec les constantes de taille de page autorisées (`10`, `25`, `50`, `100`, défaut `25`) et `HistoriquePaginationForm` pour valider `page` et `page_size` avec repli gracieux, et vérifier les cas valides/invalides par des tests unitaires via `python manage.py test pellet_mgmt_app`
- [x] 1.2 Implémenter `get_paginated_consommations(page, page_size)` dans `pellet_mgmt_app/services.py` en utilisant `Consomation.objects.select_related("type").order_by("-date", "-id")`, `Paginator` et `get_elided_page_range`, et vérifier par des tests unitaires (`assertNumQueries` + contrôle des résultats entre pages sur une même date et sur historique vide) via `python manage.py test pellet_mgmt_app` que seules 2 requêtes SQL bornées sont exécutées sans N+1 ni doublon/omission

## 2. Intégration dans la vue et le template d'historique

- [x] 2.1 Mettre à jour la vue `historique` dans `pellet_mgmt_app/views.py` pour valider les paramètres via `HistoriquePaginationForm`, consommer `get_paginated_consommations` et forcer le retour en page 1 tout en conservant `page_size` après un POST (HTTP 200), puis vérifier par des tests de vue (`?page=abc`, `?page=0`, `?page=-3`, `?page=99`, `?page_size=abc`, `?page_size=-10`, `?page_size=9999`, navigation multi-pages et POST avec `page_size=50`) via `python manage.py test pellet_mgmt_app`
- [x] 2.2 Mettre à jour `pellet_mgmt_app/templates/historique.html` pour ajouter le sélecteur de taille de page (`10`, `25`, `50`, `100` en GET avec retour page 1), le champ caché `page_size` dans le formulaire POST, le résumé de pagination (page courante, nombre de pages, total d'entrées) et la barre de navigation Bootstrap 5 (`Précédent`, numéros avec ellipse, `Suivant`) propageant `page_size` et masquée sur 0 ou 1 page, puis vérifier le rendu HTML de chaque état via `python manage.py test pellet_mgmt_app`

## 3. Vérification globale d'intégration

- [x] 3.1 Exécuter `python manage.py test` et `python manage.py makemigrations --check --dry-run` pour confirmer que l'ensemble de la suite de tests passe sans régression sur SQLite et qu'aucune modification de schéma/migration n'a été introduite
