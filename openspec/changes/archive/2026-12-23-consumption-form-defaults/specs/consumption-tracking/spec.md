# Spec Delta — consumption-tracking

## MODIFIED Requirements

### Requirement: Enregistrement d'une consommation normale ou d'une perte
Le système SHALL permettre d'enregistrer la consommation d'un sac via un formulaire POST protégé par jeton CSRF sur `/pellet_mgmt_app/historique/` en sélectionnant un type de sac existant (y compris un lot épuisé), une date (requise dans le formulaire) et une case optionnelle indiquant une perte (non cochée par défaut), et MUST rejeter toute soumission invalide sans enregistrer d'entrée.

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

#### Scenario: Enregistrement sur un lot déjà épuisé
- **GIVEN** un type de sac existant dans le catalogue dont la quantité restante vaut `0`
- **WHEN** l'utilisateur sélectionne explicitement ce lot et soumet le formulaire sur `/pellet_mgmt_app/historique/` avec une date valide
- **THEN** le système enregistre la consommation sans blocage, répond avec un statut HTTP 200 et affiche une quantité restante de `-1` dans la synthèse de stock

#### Scenario: Soumission avec date manquante ou invalide
- **GIVEN** un type de sac existant dans le catalogue
- **WHEN** une requête POST est envoyée vers `/pellet_mgmt_app/historique/` avec ce type de sac mais sans date ou avec une date au format invalide
- **THEN** le système n'enregistre aucune consommation, répond avec un statut HTTP 200 et affiche un message d'erreur de validation en français sur le formulaire

#### Scenario: Soumission avec type de sac manquant ou inexistant
- **GIVEN** un catalogue de granulés existant
- **WHEN** une requête POST est envoyée vers `/pellet_mgmt_app/historique/` sans type de sac ou avec un identifiant de type de sac inexistant
- **THEN** le système n'enregistre aucune consommation, répond avec un statut HTTP 200 et affiche un message d'erreur de validation en français sur le formulaire

#### Scenario: Soumission sans jeton CSRF valide
- **WHEN** une requête POST est envoyée vers `/pellet_mgmt_app/historique/` sans jeton CSRF valide
- **THEN** le système rejette la requête avec un statut HTTP 403 et n'enregistre aucune consommation

## ADDED Requirements

### Requirement: Pré-remplissage de la date de consommation par défaut
Le système SHALL pré-remplir le champ de date du formulaire de consommation sur `/pellet_mgmt_app/historique/` avec la date locale du jour (`Europe/Paris`, au format `YYYY-MM-DD`) et un libellé en français, tout en laissant cette date librement modifiable par l'utilisateur.

#### Scenario: Affichage initial avec la date locale du jour
- **GIVEN** la date locale courante est le `2026-01-15`
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/` en GET
- **THEN** le champ de date du formulaire de consommation est pré-rempli avec la valeur `2026-01-15` et libellé en français

#### Scenario: Réinitialisation à la date du jour après un enregistrement réussi
- **GIVEN** la date locale courante est le `2026-01-15` et un type de sac existant
- **WHEN** l'utilisateur enregistre une consommation valide pour une date antérieure (`2026-01-10`)
- **THEN** la consommation est enregistrée à la date `2026-01-10`
- **AND** le formulaire réaffiché dans la réponse propose de nouveau `2026-01-15` comme date par défaut

### Requirement: Pré-sélection par défaut du type de sac
Le système SHALL pré-sélectionner automatiquement dans le formulaire de consommation le dernier type de sac consommé s'il dispose encore d'un stock restant strictement positif (`> 0`) ; à défaut, le lot encore en stock (`> 0`) ayant la date d'achat la plus ancienne (FIFO, départagé par ordre de création) ; à défaut si tous les lots sont épuisés (`<= 0`), le dernier lot consommé ou le dernier lot du catalogue.

#### Scenario: Pré-sélection du dernier lot consommé encore en stock
- **GIVEN** un lot A acheté le `2025-10-01` (stock restant `10`) et un lot B acheté le `2025-11-01` (stock restant `5`)
- **AND** la consommation la plus récente de l'historique concerne le lot B
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/`
- **THEN** le lot B est pré-sélectionné par défaut dans la liste des types de sacs

#### Scenario: Bascule FIFO lorsque le dernier lot consommé est épuisé
- **GIVEN** un lot A acheté le `2025-09-01` (stock restant `0`), un lot B acheté le `2025-10-01` (stock restant `8`) et un lot C acheté le `2025-11-01` (stock restant `20`)
- **AND** la consommation la plus récente de l'historique concerne le lot A
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/`
- **THEN** le lot B (achat le plus ancien encore en stock) est pré-sélectionné par défaut

#### Scenario: Sélection FIFO lorsque l'historique est vide
- **GIVEN** aucune consommation enregistrée, un lot A acheté le `2025-11-01` (stock restant `20`) et un lot B acheté le `2025-10-01` (stock restant `15`)
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/`
- **THEN** le lot B (achat le plus ancien encore en stock) est pré-sélectionné par défaut

#### Scenario: Repli lorsque tous les lots sont épuisés
- **GIVEN** un lot A (stock restant `0`) et un lot B (stock restant `-1`), la dernière consommation concernant le lot A
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/`
- **THEN** le lot A est pré-sélectionné par défaut

#### Scenario: Bascule immédiate après consommation du dernier sac d'un lot
- **GIVEN** un lot A acheté le `2025-10-01` avec un stock restant de `1` et un lot B acheté le `2025-11-01` avec un stock restant de `15`
- **WHEN** l'utilisateur enregistre une consommation sur le lot A via POST
- **THEN** le stock restant du lot A passe à `0`
- **AND** le formulaire réaffiché dans la réponse pré-sélectionne immédiatement le lot B

#### Scenario: Catalogue vide
- **GIVEN** aucun type de sac enregistré dans le système
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/`
- **THEN** le système répond avec un statut HTTP 200 sans erreur et le sélecteur de type de sac ne comporte aucune option sélectionnée

### Requirement: Structuration et distinction visuelle des lots dans le sélecteur
Le système SHALL regrouper les options du sélecteur de type de sac sur `/pellet_mgmt_app/historique/` en affichant d'abord les lots disposant d'un stock positif (`> 0`, triés par date d'achat croissante puis ordre de création, avec leur stock restant) puis les lots épuisés (`<= 0`), visuellement distingués en grisé avec un libellé explicite d'épuisement tout en demeurant sélectionnables.

#### Scenario: Affichage groupé avec lots en stock et lots épuisés sélectionnables
- **GIVEN** un lot A acheté le `2025-09-01` (stock restant `0`), un lot B acheté le `2025-11-01` (stock restant `12`) et un lot C acheté le `2025-10-01` (stock restant `4`)
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/`
- **THEN** le sélecteur affiche un groupe « En stock » contenant le lot C puis le lot B (avec leur stock restant) suivi d'un groupe « Épuisés » contenant le lot A avec un libellé explicite d'épuisement et une classe visuelle grisée
- **AND** l'option du lot A ne porte pas d'attribut bloquant sa sélection (`disabled`)

#### Scenario: Absence de groupe vide lorsque tous les lots ont du stock ou sont épuisés
- **GIVEN** uniquement des lots disposant d'un stock restant strictement positif
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/`
- **THEN** le sélecteur affiche le groupe « En stock » et n'affiche pas de groupe « Épuisés » vide
