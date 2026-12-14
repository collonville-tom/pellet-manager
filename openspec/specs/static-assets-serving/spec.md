# static-assets-serving Specification

## Purpose

Exposer et servir de manière fiable les ressources statiques de l'application (feuilles CSS et scripts JavaScript) sous le préfixe `/pellet_mgmt_app/static/` afin qu'elles restent accessibles derrière un reverse proxy routé par préfixe, en développement comme en production.

## Requirements

### Requirement: Préfixage des URLs de fichiers statiques sous `/pellet_mgmt_app/static/`
Le système SHALL référencer dans toutes les pages HTML rendues (`/pellet_mgmt_app/stock/`, `/pellet_mgmt_app/historique/`, `/pellet_mgmt_app/dashboard/`) l'ensemble des feuilles de style et scripts statiques de l'application sous le préfixe `/pellet_mgmt_app/static/` et ne MUST jamais émettre d'URL statique racine `/static/`.

#### Scenario: Référencement préfixé de la feuille de style globale
- **GIVEN** l'application démarrée
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/stock/`, `/pellet_mgmt_app/historique/` ou `/pellet_mgmt_app/dashboard/`
- **THEN** le HTML retourné référence la feuille de style personnalisée à l'adresse `/pellet_mgmt_app/static/pellet_mgmt_app/css/style.css`
- **AND** aucune balise de ressource statique ne pointe vers `/static/pellet_mgmt_app/`

#### Scenario: Référencement préfixé du script du tableau de bord
- **GIVEN** au moins une consommation normale enregistrée dans le système
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** le HTML retourné référence le script du tableau de bord à l'adresse `/pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js`

### Requirement: Service HTTP fiable des ressources statiques en développement et en production
Le système SHALL servir directement en HTTP 200 les ressources statiques existantes sous `/pellet_mgmt_app/static/` (avec un type MIME adapté pour CSS et JavaScript) aussi bien en mode développement qu'en mode production (débogage désactivé), et SHALL retourner un statut HTTP 404 pour toute ressource statique inexistante.

#### Scenario: Chargement réussi du CSS et du JS du tableau de bord en mode production
- **GIVEN** l'application configurée en mode production (débogage désactivé) avec ses ressources statiques collectées
- **WHEN** un client demande `GET /pellet_mgmt_app/static/pellet_mgmt_app/css/style.css` et `GET /pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js`
- **THEN** le système répond avec un statut HTTP 200 pour chaque ressource et retourne le contenu CSS/JavaScript attendu

#### Scenario: Ressource statique inexistante
- **GIVEN** l'application démarrée en développement ou en production
- **WHEN** un client demande `GET /pellet_mgmt_app/static/pellet_mgmt_app/js/inexistant.js`
- **THEN** le système répond avec un statut HTTP 404 sans erreur serveur

#### Scenario: Interprétation booléenne stricte du mode de débogage
- **GIVEN** la variable d'environnement `DEBUG` configurée à `False`
- **WHEN** l'application charge sa configuration
- **THEN** le mode de débogage est effectivement désactivé (les outils de débogage ne sont pas exposés) tout en conservant le service HTTP 200 des ressources statiques
