# Spec Delta : consumption-tracking

## MODIFIED Requirements

### Requirement: Enregistrement d'une consommation normale ou d'une perte
Le système SHALL permettre d'enregistrer une consommation ou une perte via un formulaire POST protégé par jeton CSRF sur `/pellet_mgmt_app/historique/` (type de sac existant y compris épuisé, date requise, case « Perte » optionnelle), rediriger en HTTP 302 après succès avec un bandeau de confirmation fermable affiché une fois, et MUST rejeter toute soumission invalide en HTTP 200 sans rien enregistrer.

#### Scenario: Enregistrement d'une consommation normale
- **GIVEN** un type de sac existant dans le catalogue
- **WHEN** l'utilisateur soumet le formulaire sur `/pellet_mgmt_app/historique/` pour ce type de sac et une date donnée sans cocher la case « Perte »
- **THEN** le système enregistre une entrée de consommation normale (`isPerte` faux) associée à ce type de sac et à cette date
- **AND** le système répond avec une redirection HTTP 302 vers `/pellet_mgmt_app/historique/`
- **AND** la page d'historique chargée en GET après redirection répond en HTTP 200 avec l'historique mis à jour et un bandeau fermable de confirmation « Consommation enregistrée. »

#### Scenario: Enregistrement d'une perte de sac
- **GIVEN** un type de sac existant dans le catalogue
- **WHEN** l'utilisateur soumet le formulaire sur `/pellet_mgmt_app/historique/` pour ce type de sac et une date donnée en cochant la case « Perte »
- **THEN** le système enregistre une entrée marquée comme perte (`isPerte` vrai) associée à ce type de sac et à cette date
- **AND** le système répond avec une redirection HTTP 302 vers `/pellet_mgmt_app/historique/`
- **AND** la page d'historique chargée en GET après redirection répond en HTTP 200 avec l'historique mis à jour et un bandeau fermable de confirmation « Perte enregistrée. »

#### Scenario: Enregistrement sur un lot déjà épuisé
- **GIVEN** un type de sac existant dans le catalogue dont la quantité restante vaut `0`
- **WHEN** l'utilisateur sélectionne explicitement ce lot et soumet le formulaire sur `/pellet_mgmt_app/historique/` avec une date valide
- **THEN** le système enregistre la consommation sans blocage et répond avec une redirection HTTP 302 vers `/pellet_mgmt_app/historique/`
- **AND** la page chargée en GET après redirection affiche une quantité restante de `-1` dans la synthèse de stock ainsi que le bandeau de confirmation

#### Scenario: Affichage unique du bandeau de confirmation et absence de doublon au rafraîchissement
- **GIVEN** l'utilisateur vient d'enregistrer une consommation et a suivi la redirection vers `/pellet_mgmt_app/historique/`
- **WHEN** l'utilisateur recharge ensuite la page en GET
- **THEN** aucune nouvelle consommation n'est enregistrée et le bandeau de confirmation n'est plus affiché

#### Scenario: Soumission avec date manquante ou invalide
- **GIVEN** un type de sac existant dans le catalogue
- **WHEN** une requête POST est envoyée vers `/pellet_mgmt_app/historique/` avec ce type de sac mais sans date ou avec une date au format invalide
- **THEN** le système n'enregistre aucune consommation, répond directement avec un statut HTTP 200 sans redirection et affiche un message d'erreur de validation en français sur le formulaire sans bandeau de confirmation

#### Scenario: Soumission avec type de sac manquant ou inexistant
- **GIVEN** un catalogue de granulés existant
- **WHEN** une requête POST est envoyée vers `/pellet_mgmt_app/historique/` sans type de sac ou avec un identifiant de type de sac inexistant
- **THEN** le système n'enregistre aucune consommation, répond directement avec un statut HTTP 200 sans redirection et affiche un message d'erreur de validation en français sur le formulaire sans bandeau de confirmation

#### Scenario: Soumission sans jeton CSRF valide
- **WHEN** une requête POST est envoyée vers `/pellet_mgmt_app/historique/` sans jeton CSRF valide
- **THEN** le système rejette la requête avec un statut HTTP 403 et n'enregistre aucune consommation

### Requirement: Gestion des paramètres de pagination invalides et ajout de consommation
Le système MUST rejeter toute valeur de taille de page hors de la liste autorisée (`10`, `25`, `50`, `100`) en revenant à `25` par défaut, appliquer un repli gracieux sur les numéros de page invalides ou hors bornes sans erreur serveur, et rediriger vers la première page après l'enregistrement d'une nouvelle consommation en préservant la taille de page non par défaut.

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
- **THEN** le système enregistre la consommation et répond avec une redirection HTTP 302 vers `/pellet_mgmt_app/historique/?page_size=50`
- **AND** la page chargée en GET après redirection affiche la page 1 mise à jour avec la taille de page `50`

#### Scenario: Retour en première page après ajout avec taille par défaut ou invalide
- **GIVEN** 30 consommations enregistrées
- **WHEN** l'utilisateur soumet le formulaire d'ajout de consommation en POST avec `page_size=25` ou une valeur de `page_size` invalide
- **THEN** le système enregistre la consommation et répond avec une redirection HTTP 302 vers `/pellet_mgmt_app/historique/` sans paramètre de requête superflu
- **AND** la page chargée en GET après redirection affiche la page 1 avec la taille par défaut de `25`

### Requirement: Pré-remplissage de la date de consommation par défaut
Le système SHALL pré-remplir le champ de date du formulaire de consommation sur `/pellet_mgmt_app/historique/` avec la date locale du jour (`Europe/Paris`, au format `YYYY-MM-DD`) et un libellé en français, tout en laissant cette date librement modifiable par l'utilisateur.

#### Scenario: Affichage initial avec la date locale du jour
- **GIVEN** la date locale courante est le `2026-01-15`
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/` en GET
- **THEN** le champ de date du formulaire de consommation est pré-rempli avec la valeur `2026-01-15` et libellé en français

#### Scenario: Réinitialisation à la date du jour après un enregistrement réussi
- **GIVEN** la date locale courante est le `2026-01-15` et un type de sac existant
- **WHEN** l'utilisateur enregistre une consommation valide pour une date antérieure (`2026-01-10`)
- **THEN** la consommation est enregistrée à la date `2026-01-10` et le système redirige en HTTP 302 vers `/pellet_mgmt_app/historique/`
- **AND** le formulaire réaffiché sur la page GET résultante propose de nouveau `2026-01-15` comme date par défaut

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
- **THEN** le stock restant du lot A passe à `0` et le système redirige en HTTP 302 vers `/pellet_mgmt_app/historique/`
- **AND** le formulaire réaffiché sur la page GET résultante pré-sélectionne immédiatement le lot B

#### Scenario: Catalogue vide
- **GIVEN** aucun type de sac enregistré dans le système
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/historique/`
- **THEN** le système répond avec un statut HTTP 200 sans erreur et le sélecteur de type de sac ne comporte aucune option sélectionnée
