# Proposition : Redirection des URLs racines vers la page Historique

## Why

L'accès direct à la racine du site (`/`) ou à la racine de l'application (`/pellet_mgmt_app/`) renvoie actuellement une erreur HTTP 404. Rediriger automatiquement ces points d'entrée vers `/pellet_mgmt_app/historique/` permet d'enregistrer immédiatement une nouvelle consommation de sac à la volée dès l'ouverture de l'application.

## What Changes

- Rediriger les requêtes vers `/` (racine du site) et `/pellet_mgmt_app/` (racine de l'application) vers `/pellet_mgmt_app/historique/` via une redirection temporaire HTTP 302.
- Faire pointer le titre de la barre de navigation (« Gestionnaire de Pellets ») vers la racine `/` (au lieu de `#`), offrant un retour direct à la page par défaut depuis n'importe quel écran.
- Ajouter une suite de tests dédiée vérifiant les redirections HTTP 302, la résolution finale HTTP 200 vers la page Historique, le comportement sur les méthodes HTTP non autorisées ou sous-chemins inconnus, ainsi que le lien de la barre de navigation.

## Out of Scope

- Aucune modification des URLs existantes (`/pellet_mgmt_app/stock/`, `/pellet_mgmt_app/historique/`, `/pellet_mgmt_app/dashboard/`, `/admin/`).
- Aucune redirection permanente (HTTP 301), afin de conserver la liberté de changer ultérieurement la page par défaut sans problème de cache navigateur.
- Aucune modification du formulaire d'historique, des modèles de données, ni de la configuration serveur/reverse proxy externe.

## Capabilities

### New Capabilities

- `app-navigation`: routage des points d'entrée racines de l'application vers la page par défaut (`/pellet_mgmt_app/historique/`) et lien principal de retour accueil dans la barre de navigation.

### Modified Capabilities

*(Aucune capacité existante modifiée.)*

## Impact

- **Code applicatif** : `pellet_mgmt_proj/urls.py`, `pellet_mgmt_app/templates/base.html` et un fichier de tests dédié `pellet_mgmt_app/tests/test_navigation.py`.
- **Base de données & migrations** : aucun impact sur le schéma PostgreSQL 15 ou SQLite ; aucune migration requise (`startContaineur.sh` inchangé).
- **Environnement & CI/CD** : aucune nouvelle variable d'environnement (`.env` / `test.env` inchangés) et aucune dépendance Python ajoutée (`Dockerfile` / `Jenkinsfile` inchangés).
- **Versioning** : aucune modification de `VERSION` dans ce changement ; `VERSION` devra être incrémenté lors du prochain merge `develop` → `main` pour déclencher une release Docker.
