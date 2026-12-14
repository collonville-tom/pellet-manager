# Spec Delta

## MODIFIED Requirements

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
