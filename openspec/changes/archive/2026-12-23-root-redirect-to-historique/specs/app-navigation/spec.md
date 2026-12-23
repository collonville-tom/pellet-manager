# Spec Delta — app-navigation

## Purpose

Assurer le routage des points d'entrée racines de l'application vers la page d'accueil par défaut et fournir un lien de retour accueil cohérent dans la barre de navigation principale.

## ADDED Requirements

### Requirement: Redirection des URLs racines vers la page Historique
Le système SHALL rediriger temporairement (HTTP 302) toute requête GET vers la racine du site (`/`) ou vers la racine de l'application (`/pellet_mgmt_app/`) vers la page Historique (`/pellet_mgmt_app/historique/`), sans intercepter les routes inexistantes ni modifier les routes applicatives existantes.

#### Scenario: Accès à la racine du site
- **WHEN** l'utilisateur envoie une requête GET sur `/`
- **THEN** le système répond avec une redirection temporaire HTTP 302 vers `/pellet_mgmt_app/historique/`
- **AND** le suivi de la redirection répond avec un statut HTTP 200 affichant la page Historique

#### Scenario: Accès à la racine de l'application
- **WHEN** l'utilisateur envoie une requête GET sur `/pellet_mgmt_app/`
- **THEN** le système répond avec une redirection temporaire HTTP 302 vers `/pellet_mgmt_app/historique/`

#### Scenario: Préservation du statut 404 sur les chemins inconnus
- **WHEN** l'utilisateur envoie une requête GET sur `/chemin-inexistant/` ou `/pellet_mgmt_app/inconnu/`
- **THEN** le système répond avec un statut HTTP 404 et n'effectue aucune redirection par défaut

#### Scenario: Conservation des routes applicatives existantes
- **WHEN** l'utilisateur envoie une requête GET sur `/pellet_mgmt_app/stock/`, `/pellet_mgmt_app/historique/` ou `/pellet_mgmt_app/dashboard/`
- **THEN** chaque page répond directement avec un statut HTTP 200 sans redirection

### Requirement: Lien d'accueil du titre dans la barre de navigation
Le système SHALL relier le titre principal « Gestionnaire de Pellets » de la barre de navigation à la racine `/` afin que l'utilisateur puisse revenir à la page par défaut depuis n'importe quel écran de l'application.

#### Scenario: Lien du titre de la barre de navigation vers la racine
- **WHEN** l'utilisateur consulte `/pellet_mgmt_app/stock/`, `/pellet_mgmt_app/historique/` ou `/pellet_mgmt_app/dashboard/`
- **THEN** le lien « Gestionnaire de Pellets » dans la barre de navigation possède un attribut `href="/"` (et non `#`)
- **AND** la navigation vers ce lien redirige l'utilisateur vers `/pellet_mgmt_app/historique/`
