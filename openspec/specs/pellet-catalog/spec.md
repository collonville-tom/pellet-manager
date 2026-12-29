# pellet-catalog Specification

## Purpose

Permettre à l'utilisateur de consulter la liste de ses lots de sacs de granulés achetés et d'enregistrer de nouveaux types de sacs avec leurs caractéristiques d'achat.

## Requirements

### Requirement: Consultation du catalogue de types de sacs
Le système SHALL afficher sur la page de gestion du stock (`/pellet_mgmt_app/stock/`, accessible depuis le lien de navigation « Stock ») un tableau lisible et responsive présentant l'ensemble des types de sacs enregistrés avec leurs en-têtes en français (« Type de sac », « Prix unitaire », « Date d'achat », « Poids »), leurs unités explicites (€ et kg), et un message d'état vide lorsqu'aucun type de sac n'est encore enregistré.

#### Scenario: Affichage de types de sacs existants
- **GIVEN** un ou plusieurs types de sacs enregistrés dans le système
- **WHEN** l'utilisateur ouvre la page de gestion du stock (`/pellet_mgmt_app/stock/`)
- **THEN** le système répond avec un statut HTTP 200
- **AND** la section « Types de granulés » affiche un tableau structuré (en-têtes distincts et corps de tableau) présentant pour chaque lot le nom du sac, son prix unitaire suivi de l'unité « € », sa date d'achat et son poids suivi de l'unité « kg »

#### Scenario: Affichage lorsque le catalogue est vide
- **GIVEN** aucun type de sac enregistré dans le système
- **WHEN** l'utilisateur ouvre la page de gestion du stock (`/pellet_mgmt_app/stock/`)
- **THEN** le système répond avec un statut HTTP 200
- **AND** la section « Types de granulés » affiche un message explicite indiquant qu'aucun type de sac n'est enregistré plutôt qu'un tableau vide sans explication

#### Scenario: Consultation sur écran étroit
- **GIVEN** un ou plusieurs types de sacs enregistrés dans le système
- **WHEN** l'utilisateur consulte `/pellet_mgmt_app/stock/` sur un écran de largeur réduite
- **THEN** le tableau du catalogue reste consultable via un conteneur à défilement horizontal sans déborder de la mise en page globale

### Requirement: Enregistrement d'un nouveau type de sac
Le système SHALL permettre d'ajouter un type de sac en POST protégé CSRF sur `/pellet_mgmt_app/stock/` avec validation serveur (nom requis, date valide, prix, poids et stock initial strictement positifs) et pré-remplissage GET (date du jour, poids `15` kg). Un POST valide SHALL rediriger en HTTP 302 ; un POST invalide SHALL répondre en HTTP 200 avec erreurs en français et saisies conservées.

#### Scenario: Ajout réussi d'un type de sac
- **WHEN** l'utilisateur soumet le formulaire d'ajout sur `/pellet_mgmt_app/stock/` avec un nom non vide (max 100 caractères), un prix unitaire strictement positif (`0.01` à `999.99`), une date d'achat valide (`YYYY-MM-DD`), un poids unitaire strictement positif (`0.01` à `999.99`) et un stock initial entier supérieur ou égal à `1` ainsi qu'un jeton CSRF valide
- **THEN** le système persiste le nouveau type de sac avec le nom nettoyé de ses espaces périphériques et les valeurs fournies (y compris si un autre lot porte déjà le même nom)
- **AND** le système répond avec une redirection HTTP 302 vers `/pellet_mgmt_app/stock/`
- **AND** la page de stock chargée en GET après redirection répond en HTTP 200 en incluant le nouveau type de sac et un bandeau fermable de confirmation « Type de sac ajouté. »

#### Scenario: Affichage unique du bandeau de confirmation et absence de doublon au rafraîchissement
- **GIVEN** l'utilisateur vient d'ajouter un type de sac et a suivi la redirection vers `/pellet_mgmt_app/stock/`
- **WHEN** l'utilisateur recharge ensuite `/pellet_mgmt_app/stock/` en GET
- **THEN** aucun type de sac supplémentaire n'est créé et le bandeau de confirmation n'est plus affiché

#### Scenario: Soumission sans jeton CSRF valide
- **WHEN** une requête POST est envoyée vers `/pellet_mgmt_app/stock/` sans jeton CSRF valide
- **THEN** le système rejette la requête avec un statut HTTP 403 et ne crée aucun type de sac

#### Scenario: Contrainte de saisie côté formulaire
- **WHEN** l'utilisateur consulte le formulaire d'ajout sur `/pellet_mgmt_app/stock/`
- **THEN** les champs nom, prix unitaire, date d'achat, poids unitaire et stock initial sont marqués comme requis dans le formulaire HTML
- **AND** les champs numériques exposent des bornes HTML cohérentes avec la validation métier (prix et poids de `0.01` à `999.99` au pas `0.01`, stock entier minimal à `1`)

#### Scenario: Pré-remplissage par défaut du formulaire en GET
- **WHEN** l'utilisateur ouvre la page `/pellet_mgmt_app/stock/` en GET
- **THEN** le champ date d'achat est pré-rempli avec la date locale du jour au format `YYYY-MM-DD`
- **AND** le champ poids unitaire est pré-rempli avec la valeur modifiable `15`

#### Scenario: Rejet d'un prix, d'un poids ou d'un stock initial nul ou négatif
- **WHEN** l'utilisateur soumet un formulaire POST sur `/pellet_mgmt_app/stock/` avec un prix unitaire inférieur ou égal à `0`, un poids unitaire inférieur ou égal à `0` ou un stock initial inférieur ou égal à `0`
- **THEN** le système répond avec un statut HTTP 200 sans déclencher d'erreur serveur
- **AND** aucun type de sac n'est créé
- **AND** un bandeau d'alerte affiche les messages d'erreur en français
- **AND** les valeurs saisies par l'utilisateur restent pré-remplies dans les champs du formulaire

#### Scenario: Rejet de champs manquants, vides, mal typés ou hors bornes
- **WHEN** l'utilisateur soumet un formulaire POST sur `/pellet_mgmt_app/stock/` avec un champ manquant, un nom vide ou composé uniquement d'espaces ou dépassant 100 caractères, une date invalide, un prix ou un poids non numérique ou dépassant `999.99` ou comportant plus de 2 décimales, ou un stock non entier ou hors plage entière autorisée
- **THEN** le système répond avec un statut HTTP 200 sans déclencher d'erreur serveur
- **AND** aucun type de sac n'est créé
- **AND** un bandeau d'alerte affiche les messages d'erreur en français
- **AND** les valeurs soumises restent affichées dans le formulaire pour permettre leur correction
