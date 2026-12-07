# consumption-dashboard Specification

## Purpose

Fournir un tableau de bord graphique dédié permettant de comparer la consommation de granulés d'une saison de chauffe à l'autre grâce à un lissage par moyenne glissante sur 7 jours.

## Requirements

### Requirement: Accès au tableau de bord et état vide
Le système SHALL exposer une page dédiée « Tableau de bord » sur `/pellet_mgmt_app/dashboard/`, accessible depuis un lien dans la barre de navigation globale, et afficher un message explicite lorsqu'aucune consommation normale n'est disponible.

#### Scenario: Accès nominal avec données de consommation
- **GIVEN** au moins une consommation normale enregistrée dans le système
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** le système répond avec un statut HTTP 200 et affiche le graphique de comparaison des saisons ainsi que le lien de navigation vers le tableau de bord

#### Scenario: Affichage sans aucune consommation normale
- **GIVEN** aucune consommation enregistrée dans le système ou uniquement des sacs marqués comme perte
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** le système répond avec un statut HTTP 200 et affiche un message indiquant qu'aucune donnée de consommation n'est disponible pour générer le graphique

#### Scenario: Méthode HTTP non supportée sur le tableau de bord
- **WHEN** un client envoie une requête POST vers `/pellet_mgmt_app/dashboard/`
- **THEN** le système répond avec un statut HTTP 405 et ne modifie aucune donnée

### Requirement: Découpage et superposition par saison de chauffe
Le système SHALL regrouper les consommations par saison de chauffe allant du 1er septembre de l'année N au 31 août de l'année N+1 (libellée `N-(N+1)`), afficher une courbe distincte pour chaque saison contenant au moins une consommation normale et aligner toutes les saisons sur un axe calendaire commun du 1er septembre au 31 août sans décalage lors des années bissextiles.

#### Scenario: Rattachement d'une date à sa saison de chauffe
- **GIVEN** une consommation normale enregistrée le 15 novembre 2024 et une autre enregistrée le 10 février 2025
- **WHEN** le système construit les séries saisonnières du tableau de bord
- **THEN** les deux consommations sont rattachées à la même saison `2024-2025`

#### Scenario: Séparation de deux saisons consécutives
- **GIVEN** une consommation normale enregistrée le 31 août 2025 et une autre enregistrée le 1er septembre 2025
- **WHEN** le système construit les séries saisonnières du tableau de bord
- **THEN** la consommation du 31 août 2025 appartient à la saison `2024-2025` et celle du 1er septembre 2025 appartient à la saison `2025-2026`, générant deux courbes distinctes

#### Scenario: Alignement des saisons bissextiles et non bissextiles
- **GIVEN** une saison couvrant un 29 février (ex. `2023-2024`) et une saison non bissextile (ex. `2024-2025`)
- **WHEN** le système superpose les deux saisons sur l'axe calendaire commun
- **THEN** le 1er mars des deux saisons s'aligne sur la même position de l'axe horizontal et le point du 29 février est absent (`null`) pour la saison non bissextile

### Requirement: Exclusion des pertes dans le tableau de bord
Le système MUST exclure toutes les entrées marquées comme perte (`isPerte` vrai) des courbes de consommation et des totaux affichés sur le tableau de bord.

#### Scenario: Filtrage des sacs perdus
- **GIVEN** 7 consommations normales et 3 pertes enregistrées au cours d'une même semaine de la saison `2025-2026`
- **WHEN** l'utilisateur consulte le tableau de bord
- **THEN** seules les 7 consommations normales sont comptabilisées dans la courbe lissée et dans le total de la saison

### Requirement: Calcul de la moyenne glissante sur 7 jours
Le système SHALL calculer, pour chaque jour `J` d'une saison affichée, la moyenne quotidienne en sacs par jour sur la fenêtre glissante de 7 jours `[J-6 .. J]` (somme des consommations normales sur ces 7 jours divisée par 7), en arrêtant le tracé de la saison en cours à la date du jour pour ne pas tracer de valeurs futures.

#### Scenario: Calcul exact de la moyenne glissante sur 7 jours
- **GIVEN** 7 consommations normales réparties sur les 7 jours consécutifs se terminant à la date `J` (par exemple 1 sac chaque jour)
- **WHEN** le système calcule le point de courbe à la date `J`
- **THEN** la valeur calculée pour le jour `J` est égale à `1.0` sac/jour (et `0.57` sac/jour pour 4 sacs consommés sur les 7 jours)

#### Scenario: Continuité de la fenêtre en début de saison
- **GIVEN** 7 consommations normales enregistrées du 26 août au 1er septembre de l'année N
- **WHEN** le système calcule la valeur du 1er septembre pour la saison `N-(N+1)`
- **THEN** la fenêtre glissante `[26 août .. 1er septembre]` prend en compte les consommations de fin août dans le calcul du point du 1er septembre

#### Scenario: Troncature de la saison en cours à la date du jour
- **GIVEN** une saison en cours dont la date de fin (31 août) est postérieure à la date du jour
- **WHEN** le système génère la courbe de cette saison
- **THEN** les points postérieurs à la date du jour sont absents (`null`) et ne sont pas tracés à zéro dans le futur

### Requirement: Synthèse du total consommé par saison
Le système SHALL afficher sur le tableau de bord, en complément du graphique, le total de sacs normalement consommés pour chaque saison de chauffe présentée.

#### Scenario: Affichage des totaux par saison
- **GIVEN** 120 consommations normales sur la saison `2024-2025` et 85 consommations normales sur la saison `2025-2026`
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** le tableau de bord affiche le libellé de chaque saison (`2024-2025`, `2025-2026`) associé à son total respectif (`120` et `85` sacs)

### Requirement: Lissage graphique des courbes
Le système SHALL appliquer un lissage graphique aux courbes tracées sur le tableau de bord afin d'éliminer le rendu en escalier lié aux consommations quotidiennes discrètes, tout en conservant la moyenne glissante sur 7 jours (en sacs/jour) comme base de calcul et en la rendant lisible au survol.

#### Scenario: Rendu lissé des courbes sans marches d'escalier
- **GIVEN** une ou plusieurs saisons contenant des consommations normales quotidiennes discrètes (0 ou 1 sac par jour)
- **WHEN** le tableau de bord affiche le graphique multi-courbes
- **THEN** les courbes sont tracées avec un lissage graphique continu éliminant l'effet escalier et les infobulles au survol affichent la valeur en sacs/jour

### Requirement: Contrôle de visibilité des courbes par saison
Le système SHALL fournir, sur chaque ligne du tableau de synthèse par saison de chauffe, un contrôle interactif (case à cocher ou interrupteur, activé par défaut) permettant d'afficher ou de masquer la courbe correspondante sur le graphique sans rechargement de la page, en restant synchronisé avec la légende du graphique.

#### Scenario: Contrôles activés par défaut au chargement
- **GIVEN** plusieurs saisons de chauffe affichées sur le tableau de bord
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** chaque ligne du tableau de synthèse comporte un contrôle d'affichage activé par défaut et associé à sa saison

#### Scenario: Masquage et réaffichage d'une courbe depuis le tableau de synthèse
- **GIVEN** deux saisons (`2024-2025` et `2025-2026`) affichées sur le graphique
- **WHEN** l'utilisateur désactive puis réactive le contrôle de la saison `2024-2025` dans le tableau de synthèse
- **THEN** la courbe `2024-2025` est immédiatement masquée puis réaffichée sur le graphique sans rechargement de page, et son état dans la légende du graphique reste synchronisé
