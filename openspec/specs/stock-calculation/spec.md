# stock-calculation Specification

## Purpose

Calculer pour chaque type de sac de granulés les quantités consommées, perdues et restantes à partir du stock initial et des événements enregistrés, et afficher cette synthèse sur les écrans de l'application.

## Requirements

### Requirement: Calcul des quantités par type de sac
Le système SHALL calculer pour chaque type de sac sa quantité consommée (nombre d'événements normaux associés), son nombre de sacs perdus (nombre d'événements marqués comme perte associés) et sa quantité restante égale à `quantité initiale - quantité consommée - sacs perdus`.

#### Scenario: Calcul avec consommations normales et pertes
- **GIVEN** un type de sac ayant une quantité initiale de 10, 2 consommations normales et 1 perte enregistrées
- **WHEN** le système calcule la synthèse de stock de ce type de sac
- **THEN** la quantité consommée vaut 2, le nombre de sacs perdus vaut 1 et la quantité restante vaut 7

#### Scenario: Calcul sans aucune consommation ni perte
- **GIVEN** un type de sac ayant une quantité initiale de 50 et aucune entrée de consommation ou de perte
- **WHEN** le système calcule la synthèse de stock de ce type de sac
- **THEN** la quantité consommée vaut 0, le nombre de sacs perdus vaut 0 et la quantité restante vaut 50

#### Scenario: Dépassement du stock initial (comportement actuel)
- **GIVEN** un type de sac dont la somme des consommations normales et des pertes dépasse la quantité initiale
- **WHEN** le système calcule la synthèse de stock de ce type de sac
- **THEN** la quantité restante calculée reflète la différence exacte et peut être négative sans blocage

### Requirement: Affichage partagé de la synthèse de stock
Le système SHALL afficher sur `/pellet_mgmt_app/stock/` et `/pellet_mgmt_app/historique/` un tableau partagé, lisible et responsive de synthèse du stock présentant pour chaque type de sac son nom, sa quantité initiale, sa quantité consommée, sa quantité restante mise en valeur (y compris en cas de stock épuisé ou négatif) et le nombre de sacs perdus, avec des en-têtes en français corrigés et un état vide explicite lorsqu'aucun type n'existe.

#### Scenario: Visibilité de la synthèse sur les deux écrans
- **GIVEN** au moins un type de sac enregistré dans le système
- **WHEN** l'utilisateur consulte `/pellet_mgmt_app/stock/` ou `/pellet_mgmt_app/historique/`
- **THEN** la section « Stock de granulés » affiche un tableau structuré et responsive comportant les cinq colonnes (« Type de sac », « Quantité initiale », « Quantité consommée », « Quantité restante », « Sacs perdus ») avec les compteurs calculés pour chaque type

#### Scenario: Mise à jour immédiate après enregistrement d'une consommation
- **GIVEN** un type de sac disposant d'une quantité restante de 10 sur la page d'historique
- **WHEN** l'utilisateur enregistre une consommation normale ou une perte pour ce type de sac sur `/pellet_mgmt_app/historique/`
- **THEN** le tableau de synthèse affiché dans la réponse indique immédiatement une quantité restante de 9 et incrémente le compteur correspondant (quantité consommée ou sacs perdus)

#### Scenario: Distinction visuelle d'un stock épuisé ou négatif
- **GIVEN** un type de sac dont la quantité restante est inférieure ou égale à zéro
- **WHEN** l'utilisateur consulte `/pellet_mgmt_app/stock/` ou `/pellet_mgmt_app/historique/`
- **THEN** la quantité restante exacte reste affichée (y compris si elle est négative) et bénéficie d'un marqueur visuel d'alerte distinct d'un stock disponible positif

#### Scenario: Affichage lorsque aucun type de sac n'est enregistré
- **GIVEN** aucun type de sac enregistré dans le système
- **WHEN** l'utilisateur consulte `/pellet_mgmt_app/stock/` ou `/pellet_mgmt_app/historique/`
- **THEN** le système répond avec un statut HTTP 200
- **AND** la section « Stock de granulés » affiche un message explicite indiquant qu'aucun stock n'est disponible plutôt qu'un tableau vide sans explication
