# consumption-tracking Specification

## Purpose

Permettre à l'utilisateur d'enregistrer chaque sac de granulés consommé ou perdu et de consulter l'historique chronologique de ses consommations.

## Requirements

### Requirement: Consultation de l'historique des consommations
Le système SHALL afficher sur la page d'historique (`/pellet_mgmt_app/historique/`, accessible depuis le lien de navigation « Historique ») une liste paginée des consommations et pertes enregistrées, triées de façon déterministe par date décroissante puis par ordre inverse d'enregistrement, en ne chargeant depuis le stockage de données que la tranche de la page affichée et en indiquant le nom du type de sac, la date et l'indicateur de perte.

#### Scenario: Affichage chronologique inversé de l'historique
- **GIVEN** 30 consommations enregistrées à des dates différentes
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/` sans paramètre de pagination
- **THEN** le système répond avec un statut HTTP 200 et affiche uniquement les 25 entrées les plus récentes, classées de la date la plus récente à la plus ancienne, avec le nom du type de sac, la date et l'indicateur de perte
- **AND** l'interface indique la page courante (`1`), le nombre total de pages (`2`) et le nombre total d'entrées (`30`)

#### Scenario: Ordre déterministe sur une même date entre deux pages
- **GIVEN** 15 consommations enregistrées à la même date et une taille de page de 10 entrées
- **WHEN** l'utilisateur consulte la page 1 (`?page=1&page_size=10`) puis la page 2 (`?page=2&page_size=10`)
- **THEN** la page 1 affiche les 10 entrées les plus récemment enregistrées et la page 2 affiche les 5 restantes, sans aucun doublon ni entrée manquante entre les deux pages

#### Scenario: Affichage lorsque l'historique est vide
- **GIVEN** aucune consommation enregistrée dans le système
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/`
- **THEN** le système répond avec un statut HTTP 200, affiche le tableau d'historique sans ligne de données et n'affiche pas de barre de navigation multi-pages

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

### Requirement: Navigation entre les pages et sélection de la taille de page
Le système SHALL fournir sur `/pellet_mgmt_app/historique/` un sélecteur de taille de page proposant exactement les options `10`, `25` (par défaut), `50` et `100` entrées par page via le paramètre d'URL `page_size`, ainsi que des contrôles de navigation (`Précédent`, numéros de page, `Suivant`) conservant la taille sélectionnée et masqués lorsqu'une seule page suffit.

#### Scenario: Navigation vers une page suivante en conservant la taille choisie
- **GIVEN** 35 consommations enregistrées et une taille de page sélectionnée à `10`
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/?page=2&page_size=10`
- **THEN** le système répond avec un statut HTTP 200 et affiche les entrées 11 à 20
- **AND** les liens `Précédent`, numéros de page et `Suivant` conservent le paramètre `page_size=10`

#### Scenario: Changement de taille de page avec retour en première page
- **GIVEN** 60 consommations enregistrées et l'utilisateur sur la page 3 avec 10 entrées par page
- **WHEN** l'utilisateur sélectionne `50` entrées par page dans le sélecteur
- **THEN** le système affiche la page 1 contenant les 50 entrées les plus récentes (`page_size=50`) et met à jour le nombre total de pages à `2`

#### Scenario: Masquage des contrôles de navigation lorsqu'une seule page suffit
- **GIVEN** 12 consommations enregistrées et la taille de page par défaut de `25`
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/`
- **THEN** le système répond avec un statut HTTP 200, affiche les 12 entrées et masque la barre de navigation `Précédent`/`Suivant`

#### Scenario: Contrôles de navigation condensés pour un grand nombre de pages
- **GIVEN** un historique couvrant plus de 10 pages (par exemple 150 consommations avec `page_size=10`)
- **WHEN** l'utilisateur consulte une page intermédiaire (par exemple `?page=8&page_size=10`)
- **THEN** la barre de navigation affiche la page courante, ses pages voisines, les extrémités et un marqueur d'ellipse plutôt que l'ensemble exhaustif des numéros de page

### Requirement: Gestion des paramètres de pagination invalides et ajout de consommation
Le système MUST rejeter toute valeur de taille de page hors de la liste autorisée (`10`, `25`, `50`, `100`) en revenant à `25` par défaut, appliquer un repli gracieux sur les numéros de page invalides ou hors bornes sans erreur serveur, et afficher la première page après l'enregistrement d'une nouvelle consommation.

#### Scenario: Numéro de page invalide ou inférieur ou égal à zéro
- **GIVEN** 30 consommations enregistrées
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/` avec `?page=abc`, `?page=0` ou `?page=-3`
- **THEN** le système répond avec un statut HTTP 200 et affiche la page 1

#### Scenario: Numéro de page supérieur au nombre total de pages
- **GIVEN** 30 consommations enregistrées (2 pages avec la taille par défaut de 25)
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/?page=99`
- **THEN** le système répond avec un statut HTTP 200 et affiche la dernière page existante (page 2, 5 entrées)

#### Scenario: Taille de page invalide, négative ou hors liste autorisée
- **GIVEN** 40 consommations enregistrées
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/` avec `?page_size=abc`, `?page_size=-10` ou `?page_size=9999`
- **THEN** le système répond avec un statut HTTP 200, applique la taille par défaut de `25` entrées par page et ne charge ni n'affiche plus de 25 entrées

#### Scenario: Retour en première page après ajout d'une consommation
- **GIVEN** 60 consommations enregistrées et une taille de page active de `50`
- **WHEN** l'utilisateur soumet le formulaire d'ajout de consommation en POST avec une taille de page de `50`
- **THEN** le système enregistre la consommation, répond avec un statut HTTP 200 et affiche la page 1 de l'historique mise à jour avec la taille de page `50`
