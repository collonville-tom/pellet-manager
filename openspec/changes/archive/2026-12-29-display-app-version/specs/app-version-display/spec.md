# Spec Delta : app-version-display

## Purpose

Permettre à l'utilisateur d'identifier rapidement la version de l'application déployée depuis n'importe quel écran de l'interface web, à partir de la source unique `VERSION`.

## ADDED Requirements

### Requirement: Résolution de la version applicative depuis le fichier VERSION
Le système SHALL lire le numéro de version applicative depuis le fichier racine `VERSION` en supprimant les espaces et retours à la ligne superflus, embarquer ce fichier dans l'image de déploiement, et MUST appliquer un repli gracieux sur le libellé `inconnue` sans erreur serveur si le fichier est absent, vide ou illisible.

#### Scenario: Lecture nominale du fichier VERSION
- **GIVEN** le fichier racine `VERSION` contient `1.4.1`
- **WHEN** l'application résout sa version courante
- **THEN** la version résolue est `1.4.1`

#### Scenario: Nettoyage des espaces et retours à la ligne
- **GIVEN** le fichier `VERSION` contient `  1.5.0\r\n`
- **WHEN** l'application résout sa version courante
- **THEN** la version résolue est `1.5.0` sans caractère blanc superflu

#### Scenario: Repli gracieux lorsque le fichier VERSION est absent ou vide
- **GIVEN** le fichier `VERSION` est introuvable, illisible ou ne contient que des espaces
- **WHEN** l'application résout sa version courante
- **THEN** le système ne lève aucune erreur et retourne le libellé de repli `inconnue`

#### Scenario: Disponibilité du fichier VERSION dans le packaging conteneur
- **WHEN** l'image applicative de déploiement est construite
- **THEN** le fichier `VERSION` est copié à la racine du répertoire applicatif du conteneur afin d'être lisible en production

### Requirement: Affichage de la version dans le pied de page commun
Le système SHALL afficher le numéro de version applicative sous la forme `Version <numéro>` dans un pied de page discret et cohérent présent sur l'ensemble des pages principales de l'application (`/pellet_mgmt_app/stock/`, `/pellet_mgmt_app/historique/` et `/pellet_mgmt_app/dashboard/`).

#### Scenario: Présence du numéro de version sur tous les écrans principaux
- **GIVEN** le fichier racine `VERSION` contient `1.4.1`
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/stock/`, `/pellet_mgmt_app/historique/` ou `/pellet_mgmt_app/dashboard/`
- **THEN** chaque page répond en HTTP 200 et affiche un élément `<footer>` contenant `Version 1.4.1`

#### Scenario: Affichage du libellé de repli lorsque la version est indisponible
- **GIVEN** la version applicative ne peut pas être lue depuis `VERSION`
- **WHEN** l'utilisateur ouvre une page principale de l'application
- **THEN** la page répond normalement en HTTP 200 et le pied de page affiche `Version inconnue`
