# consumption-tracking Specification

## Purpose

Permettre à l'utilisateur d'enregistrer chaque sac de granulés consommé ou perdu et de consulter l'historique chronologique de ses consommations.

## Requirements

### Requirement: Consultation de l'historique des consommations
Le système SHALL afficher sur la page d'historique (`/pellet_mgmt_app/historique/`, accessible depuis le lien de navigation « Historique ») la liste de toutes les consommations et pertes enregistrées, triées par date décroissante, en indiquant pour chaque entrée le nom du type de sac, la date de consommation et s'il s'agit d'une perte.

#### Scenario: Affichage chronologique inversé de l'historique
- **GIVEN** plusieurs consommations enregistrées à des dates différentes
- **WHEN** l'utilisateur ouvre la page d'historique (`/pellet_mgmt_app/historique/`)
- **THEN** le système répond avec un statut HTTP 200 et affiche les entrées classées de la date la plus récente à la date la plus ancienne, avec le nom du type de sac, la date et l'indicateur de perte

#### Scenario: Affichage lorsque l'historique est vide
- **GIVEN** aucune consommation enregistrée dans le système
- **WHEN** l'utilisateur ouvre la page d'historique (`/pellet_mgmt_app/historique/`)
- **THEN** le système répond avec un statut HTTP 200 et affiche le tableau d'historique sans ligne de données

### Requirement: Enregistrement d'une consommation normale ou d'une perte
Le système SHALL permettre d'enregistrer la consommation d'un sac via un formulaire POST protégé par jeton CSRF sur `/pellet_mgmt_app/historique/` en sélectionnant un type de sac existant, une date (requise dans le formulaire) et une case optionnelle indiquant une perte (non cochée par défaut).

#### Scenario: Enregistrement d'une consommation normale
- **GIVEN** un type de sac existant dans le catalogue
- **WHEN** l'utilisateur soumet le formulaire sur `/pellet_mgmt_app/historique/` pour ce type de sac et une date donnée sans cocher la case « Perte »
- **THEN** le système enregistre une entrée de consommation normale (`isPerte` faux) associée à ce type de sac et à cette date
- **AND** le système répond avec un statut HTTP 200 en affichant la page d'historique mise à jour

#### Scenario: Enregistrement d'une perte de sac
- **GIVEN** un type de sac existant dans le catalogue
- **WHEN** l'utilisateur soumet le formulaire sur `/pellet_mgmt_app/historique/` pour ce type de sac et une date donnée en cochant la case « Perte »
- **THEN** le système enregistre une entrée marquée comme perte (`isPerte` vrai) associée à ce type de sac et à cette date
- **AND** le système répond avec un statut HTTP 200 en affichant la page d'historique mise à jour

#### Scenario: Soumission sans jeton CSRF valide
- **WHEN** une requête POST est envoyée vers `/pellet_mgmt_app/historique/` sans jeton CSRF valide
- **THEN** le système rejette la requête avec un statut HTTP 403 et n'enregistre aucune consommation

### Requirement: Suppression en cascade des consommations liées
Le système MUST supprimer automatiquement toutes les consommations et pertes associées à un type de sac lorsque ce type de sac est supprimé du système.

#### Scenario: Suppression d'un type de sac disposant d'un historique
- **GIVEN** un type de sac auquel sont rattachées une ou plusieurs entrées de consommation ou de perte
- **WHEN** ce type de sac est supprimé de la base de données
- **THEN** toutes les entrées de consommation et de perte rattachées à ce type de sac sont également supprimées
