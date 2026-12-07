# Spec Delta

## ADDED Requirements

### Requirement: Récupération à la volée des données météo de Douai
Le système SHALL récupérer à la volée les températures moyennes quotidiennes historiques de Douai (France) pour les saisons de chauffe affichées, sans aucune persistance en base de données, avec mise en cache temporaire en mémoire et dégradation gracieuse si le service météo externe est indisponible.

#### Scenario: Récupération réussie sans stockage en base
- **GIVEN** au moins une consommation normale enregistrée pour une ou plusieurs saisons de chauffe
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/` et que le service météo externe répond avec les températures moyennes quotidiennes de Douai
- **THEN** le système utilise les températures récupérées à la volée pour alimenter le tableau de bord sans écrire aucune donnée météo en base de données

#### Scenario: Dégradation gracieuse en cas d'indisponibilité météo
- **GIVEN** au moins une consommation normale enregistrée et un service météo externe inaccessible, en erreur ou en timeout
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** le système répond avec un statut HTTP 200, affiche normalement le graphique de consommation et les totaux de sacs, et affiche un message discret indiquant que les données météo de Douai sont temporairement indisponibles

#### Scenario: Aucun appel météo lorsque le tableau de bord est vide
- **GIVEN** aucune consommation normale enregistrée dans le système
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** le système affiche l'état vide sans interroger le service météo externe

### Requirement: Graphique comparatif des températures moyennes par saison
Le système SHALL afficher, juste en dessous du graphique de consommation, un second graphique dédié comparant pour chaque saison de chauffe la température moyenne quotidienne de Douai (°C) lissée par moyenne glissante sur 7 jours (`[J-6 .. J]`), aligné sur le même axe calendaire (`01/09` → `31/08`, gestion bissextile identique), avec les mêmes couleurs par saison, une troncature à la date du jour et un lissage graphique anti-escalier.

#### Scenario: Superposition des courbes de température par saison
- **GIVEN** des consommations normales et des données météo disponibles sur les saisons `2024-2025` et `2025-2026`
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** le système affiche le graphique des températures moyennes (°C) sous le graphique de consommation, avec une courbe par saison partageant le même libellé, la même couleur et le même axe calendaire de 366 jours

#### Scenario: Calcul exact de la moyenne glissante sur 7 jours des températures
- **GIVEN** 7 températures moyennes quotidiennes consécutives se terminant à la date `J` (par exemple `2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0` °C)
- **WHEN** le système calcule le point de température à la date `J`
- **THEN** la valeur calculée pour le jour `J` vaut `5.0` °C (et ignore les jours sans mesure météo si la fenêtre est incomplète, ou vaut `null` si aucune mesure n'est disponible dans la fenêtre)

#### Scenario: Troncature de la saison en cours et alignement bissextile
- **GIVEN** une saison bissextile (`2023-2024`) et une saison en cours non bissextile dont la fin est postérieure à la date du jour
- **WHEN** le système génère les séries de température
- **THEN** le point du 29 février est `null` pour la saison non bissextile, le 1er mars est aligné au même index, et les dates postérieures à la date du jour valent `null`

## MODIFIED Requirements

### Requirement: Synthèse du total consommé par saison
Le système SHALL afficher sur le tableau de bord, en complément des graphiques, le total de sacs normalement consommés ainsi que la température moyenne observée à Douai (°C) pour chaque saison de chauffe présentée (ou un tiret lorsque les données météo sont indisponibles).

#### Scenario: Affichage des totaux par saison
- **GIVEN** 120 consommations normales sur la saison `2024-2025` et 85 consommations normales sur la saison `2025-2026`
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** le tableau de bord affiche le libellé de chaque saison (`2024-2025`, `2025-2026`) associé à son total respectif (`120` et `85` sacs)

#### Scenario: Affichage de la température moyenne par saison
- **GIVEN** des températures quotidiennes disponibles pour la saison `2024-2025` (moyenne `10.4` °C) et indisponibles lorsque le service météo est en erreur
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** la colonne « Température moyenne (°C) » affiche la moyenne arrondie au dixième (ex. `10.4 °C`) quand la météo est disponible, ou `—` lorsqu'elle est indisponible

### Requirement: Contrôle de visibilité des courbes par saison
Le système SHALL fournir, sur chaque ligne du tableau de synthèse par saison de chauffe, un contrôle interactif (case à cocher ou interrupteur, activé par défaut) permettant d'afficher ou de masquer simultanément la courbe correspondante sur le graphique de consommation et sur le graphique de température sans rechargement de la page, en restant synchronisé avec les légendes des deux graphiques.

#### Scenario: Contrôles activés par défaut au chargement
- **GIVEN** plusieurs saisons de chauffe affichées sur le tableau de bord
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** chaque ligne du tableau de synthèse comporte un contrôle d'affichage activé par défaut et associé à sa saison

#### Scenario: Masquage et réaffichage d'une courbe depuis le tableau de synthèse
- **GIVEN** deux saisons (`2024-2025` et `2025-2026`) affichées sur le graphique de consommation et sur le graphique de température
- **WHEN** l'utilisateur désactive puis réactive le contrôle de la saison `2024-2025` dans le tableau de synthèse
- **THEN** la courbe `2024-2025` est immédiatement masquée puis réaffichée sur les deux graphiques sans rechargement de page, et son état dans les légendes des deux graphiques reste synchronisé
