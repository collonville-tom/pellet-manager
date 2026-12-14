# Proposal

## Why

La page d'historique (`/pellet_mgmt_app/historique/`) charge et affiche actuellement l'intégralité des consommations enregistrées depuis l'origine, avec des requêtes N+1 sur le type de sac. À mesure que les saisons s'accumulent, le volume de données transférées, le nombre de requêtes SQL et la longueur du tableau HTML dégradent à la fois les performances et la lisibilité de la page.

## What Changes

- Ajout d'une pagination classique par numéro de page (`?page=N`) gérée côté accès aux données (requête SQL limitée à la tranche affichée avec jointure sur le type de sac et tri déterministe décroissant par date puis identifiant).
- Ajout d'un sélecteur configurable du nombre d'entrées par page (`?page_size=S`) limité à une liste blanche (`10`, `25`, `50`, `100`), avec **`25` par défaut**.
- Ajout des contrôles de pagination dans l'IHM Bootstrap 5 de l'historique (navigation `Précédent` / numéros de page avec ellipse / `Suivant`, résumé du nombre d'entrées et de pages, conservation de `page_size` dans les liens de navigation).
- Gestion tolérante des paramètres d'URL invalides ou hors bornes (repli gracieux sans erreur 404/500) et retour en page 1 lors d'un changement de taille de page ou après l'ajout d'une consommation en POST (statut HTTP 200 préservé).

### Hors périmètre (Out of Scope)

- Aucun filtre ou moteur de recherche sur l'historique (par type de sac, période ou perte).
- Aucune refonte du formulaire d'ajout de consommation ni du bloc de calcul de stock (`StockView` / `calculateStock.html`).
- Aucune pagination sur les autres pages (`stock`, `dashboard`).
- Aucune modification du modèle de données ni ajout d'index SQL.

## Capabilities

### New Capabilities

_(Aucune)_

### Modified Capabilities

- `consumption-tracking`: L'exigence de consultation de l'historique des consommations évolue pour paginer la liste côté base de données et côté interface (`?page` et `?page_size` parmi `10`, `25`, `50`, `100` avec `25` par défaut), avec tri déterministe et repli gracieux sur les paramètres invalides ou hors bornes.

## Impact

- **Code applicatif** : `pellet_mgmt_app/services.py` (service de pagination ORM + validation des paramètres), `pellet_mgmt_app/views.py` (vue `historique`), `pellet_mgmt_app/templates/historique.html` (sélecteur de taille de page et navigation Bootstrap 5), `pellet_mgmt_app/tests.py` (tests unitaires de service, de requêtes SQL et de vue).
- **Schéma PostgreSQL / migrations** : aucun changement de schéma, aucune migration de données ni breaking change.
- **Dépendances & environnement** : aucune nouvelle dépendance Python (`Dockerfile` / `Jenkinsfile` inchangés), aucune nouvelle variable d'environnement (`.env` / `test.env` inchangés).
- **Versioning (`VERSION`)** : aucune modification immédiate ; le fichier `VERSION` devra être incrémenté (version mineure) avant le prochain merge `develop` -> `main` pour déclencher la release Docker Jenkins.
