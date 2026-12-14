# pellet-catalog Specification

## Purpose

Permettre à l'utilisateur de consulter la liste de ses lots de sacs de granulés achetés et d'enregistrer de nouveaux types de sacs avec leurs caractéristiques d'achat.

## Requirements

### Requirement: Consultation du catalogue de types de sacs
Le système SHALL afficher sur la page de gestion du stock (`/pellet_mgmt_app/stock/`, accessible depuis le lien de navigation « Stock ») l'ensemble des types de sacs enregistrés avec leur nom, leur prix unitaire en euros, leur date d'achat et leur poids unitaire en kilogrammes.

#### Scenario: Affichage de types de sacs existants
- **GIVEN** un ou plusieurs types de sacs enregistrés dans le système
- **WHEN** l'utilisateur ouvre la page de gestion du stock (`/pellet_mgmt_app/stock/`)
- **THEN** le système répond avec un statut HTTP 200 et affiche chaque type de sac avec son nom, son prix unitaire, sa date d'achat et son poids par sac

#### Scenario: Affichage lorsque le catalogue est vide
- **GIVEN** aucun type de sac enregistré dans le système
- **WHEN** l'utilisateur ouvre la page de gestion du stock (`/pellet_mgmt_app/stock/`)
- **THEN** le système répond avec un statut HTTP 200 et affiche le tableau du catalogue sans ligne de données

### Requirement: Enregistrement d'un nouveau type de sac
Le système SHALL permettre d'ajouter un nouveau type de sac via un formulaire POST protégé par jeton CSRF sur `/pellet_mgmt_app/stock/` en renseignant le nom (100 caractères maximum), le prix unitaire en euros (au centime près), la date d'achat, le poids unitaire par sac en kilogrammes et la quantité initiale en stock.

#### Scenario: Ajout réussi d'un type de sac
- **WHEN** l'utilisateur soumet le formulaire d'ajout sur `/pellet_mgmt_app/stock/` avec un nom, un prix unitaire, une date d'achat, un poids unitaire et un stock initial valides ainsi qu'un jeton CSRF valide
- **THEN** le système persiste le nouveau type de sac avec les valeurs fournies
- **AND** le système répond avec un statut HTTP 200 en affichant la page de stock incluant le nouveau type de sac

#### Scenario: Soumission sans jeton CSRF valide
- **WHEN** une requête POST est envoyée vers `/pellet_mgmt_app/stock/` sans jeton CSRF valide
- **THEN** le système rejette la requête avec un statut HTTP 403 et ne crée aucun type de sac

#### Scenario: Contrainte de saisie côté formulaire
- **WHEN** l'utilisateur consulte le formulaire d'ajout sur `/pellet_mgmt_app/stock/`
- **THEN** les champs nom, prix unitaire, date d'achat, poids unitaire et stock initial sont marqués comme requis dans le formulaire HTML
