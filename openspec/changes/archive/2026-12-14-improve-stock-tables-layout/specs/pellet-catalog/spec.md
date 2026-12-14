# Spec Delta

## MODIFIED Requirements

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
