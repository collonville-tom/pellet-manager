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

### Requirement: Calcul de la moyenne glissante paramétrable
Le système SHALL calculer, pour chaque jour `J` d'une saison de consommation affichée, la moyenne quotidienne en sacs par jour sur une fenêtre glissante paramétrable de `N` jours (`1 <= N <= 30`, `7` par défaut) couvrant `[J-(N-1) .. J]` (somme des consommations normales divisée par `N`), en arrêtant le tracé de la saison en cours à la date du jour pour ne pas tracer de valeurs futures.

#### Scenario: Calcul exact de la moyenne glissante sur 7 jours
- **GIVEN** 7 consommations normales réparties sur les 7 jours consécutifs se terminant à la date `J` (par exemple 1 sac chaque jour)
- **WHEN** le système calcule le point de courbe à la date `J` avec la fenêtre par défaut (`7` jours)
- **THEN** la valeur calculée pour le jour `J` est égale à `1.0` sac/jour (et `0.57` sac/jour pour 4 sacs consommés sur les 7 jours)

#### Scenario: Calcul aux bornes de la fenêtre paramétrable (1 jour et 30 jours)
- **GIVEN** des consommations normales enregistrées sur plusieurs jours consécutifs se terminant à la date `J`
- **WHEN** le système calcule le point de courbe à la date `J` avec une fenêtre de `1` jour puis de `30` jours
- **THEN** pour `1` jour la valeur correspond au nombre brut de sacs consommés le jour `J`, et pour `30` jours elle vaut la somme sur `[J-29 .. J]` divisée par `30` (arrondie au centième)

#### Scenario: Continuité de la fenêtre en début de saison
- **GIVEN** des consommations normales enregistrées en août précédant le 1er septembre de l'année N (jusqu'au 3 août pour une fenêtre maximale de 30 jours)
- **WHEN** le système calcule la valeur du 1er septembre pour la saison `N-(N+1)` avec une fenêtre de `N` jours (`1 <= N <= 30`)
- **THEN** la fenêtre glissante `[1er sept - (N-1) jours .. 1er sept]` prend en compte les consommations d'août dans le calcul du point du 1er septembre

#### Scenario: Troncature de la saison en cours à la date du jour
- **GIVEN** une saison en cours dont la date de fin (31 août) est postérieure à la date du jour
- **WHEN** le système génère la courbe de cette saison quelle que soit la fenêtre choisie (`1` à `30` jours)
- **THEN** les points postérieurs à la date du jour sont absents (`null`) et ne sont pas tracés à zéro dans le futur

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

### Requirement: Lissage graphique des courbes
Le système SHALL appliquer un lissage graphique adapté aux courbes tracées sur le tableau de bord afin d'éliminer l'effet escalier sur les fenêtres lissées tout en évitant tout sur-lissage lorsque la fenêtre de consommation vaut 1 jour, en affichant dans les infobulles la moyenne glissante exacte correspondante en sacs/jour.

#### Scenario: Rendu lissé des courbes sans marches d'escalier
- **GIVEN** une ou plusieurs saisons contenant des consommations normales quotidiennes discrètes (0 ou 1 sac par jour)
- **WHEN** le tableau de bord affiche le graphique de consommation avec une fenêtre supérieure à 1 jour (par défaut `7` jours)
- **THEN** les courbes sont tracées avec un lissage graphique continu adapté à la fenêtre et les infobulles au survol affichent la moyenne glissante exacte en sacs/jour

#### Scenario: Rendu fidèle au quotidien lorsque la fenêtre vaut 1 jour
- **GIVEN** une ou plusieurs saisons contenant des consommations normales quotidiennes
- **WHEN** l'utilisateur règle la fenêtre de consommation à `1` jour
- **THEN** aucun sur-lissage centré multi-jours n'est appliqué au tracé et les infobulles affichent la consommation quotidienne exacte en sacs/jour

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

### Requirement: Contrôle interactif de la fenêtre de lissage de consommation
Le système SHALL fournir, sur la carte du graphique de consommation lorsqu'il existe des données, un curseur interactif borné de 1 à 30 jours (défaut 7 jours) synchronisé avec le paramètre GET `?window=<N>`, permettant d'ajuster en temps réel la fenêtre de lissage du graphique de consommation seul sans recharger la page, avec repli gracieux sur 7 jours pour toute valeur invalide ou hors bornes.

#### Scenario: Affichage par défaut du curseur à 7 jours
- **GIVEN** au moins une consommation normale enregistrée dans le système
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/` sans paramètre `window`
- **THEN** le système répond avec un statut HTTP 200 et affiche sur la carte de consommation un curseur borné de `1` à `30` positionné sur `7` jours, accompagné de son libellé de valeur courante

#### Scenario: Ajustement interactif sans rechargement ni impact sur la météo
- **GIVEN** le tableau de bord affiché avec des données de consommation et des données météo de Douai, et une saison masquée via son interrupteur
- **WHEN** l'utilisateur déplace le curseur de fenêtre de `7` vers `14` jours
- **THEN** le graphique de consommation, son titre et le libellé de son axe vertical sont mis à jour immédiatement pour 14 jours sans rechargement de page, la visibilité des saisons est préservée et le graphique des températures de Douai reste inchangé sur 7 jours

#### Scenario: Initialisation via paramètre URL valide
- **GIVEN** au moins une consommation normale enregistrée dans le système
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/?window=12`
- **THEN** le système répond avec un statut HTTP 200, positionne le curseur sur `12` et génère initialement les séries de consommation avec une fenêtre glissante de 12 jours

#### Scenario: Repli gracieux pour une valeur de fenêtre invalide ou hors bornes
- **GIVEN** au moins une consommation normale enregistrée dans le système
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/` avec `?window=abc`, `?window=0`, `?window=-3` ou `?window=31`
- **THEN** le système répond avec un statut HTTP 200 et applique automatiquement la fenêtre par défaut de `7` jours sans erreur

#### Scenario: Absence du curseur sur un tableau de bord vide
- **GIVEN** aucune consommation normale enregistrée dans le système
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** le message d'état vide s'affiche sans curseur de fenêtre de lissage

### Requirement: Mise en évidence visuelle de la saison de chauffe en cours
Le système SHALL distinguer visuellement la saison de chauffe en cours sur les graphiques de consommation et de température en traits pleins continus (sans tirets) — courbe courante plus épaisse, opaque et au premier plan, saisons passées plus fines, semi-transparentes et en arrière-plan — ainsi que par un libellé en gras avec badge « En cours » dans le tableau de synthèse, en conservant un tracé plein normal si la saison courante est vide.

#### Scenario: Mise en évidence sur les deux graphiques lorsque la saison en cours possède des données
- **GIVEN** des consommations normales sur une saison passée (`2024-2025`) et sur la saison de chauffe en cours (`2025-2026`, la date locale du jour étant comprise entre le 1er septembre 2025 et le 31 août 2026)
- **WHEN** l'utilisateur consulte `/pellet_mgmt_app/dashboard/`
- **THEN** la courbe `2025-2026` est tracée en trait plein continu plus épais, 100 % opaque et dessinée au premier plan sur le graphique de consommation et sur le graphique des températures
- **AND** la courbe `2024-2025` est tracée en trait plein continu plus fin, semi-transparent (sans tirets ni pointillés) et dessinée en arrière-plan sur les deux graphiques

#### Scenario: Distinction visuelle dans le tableau de synthèse par saison
- **GIVEN** des consommations normales sur une saison passée (`2024-2025`) et sur la saison de chauffe en cours (`2025-2026`)
- **WHEN** l'utilisateur consulte `/pellet_mgmt_app/dashboard/`
- **THEN** la ligne de la saison `2025-2026` dans le tableau « Synthèse par saison de chauffe » affiche son libellé en gras avec un badge « En cours »
- **AND** la ligne de la saison `2024-2025` ne porte pas le badge « En cours »

#### Scenario: Conservation du tracé normal lorsque la saison calendaire en cours est encore vide
- **GIVEN** la date locale du jour appartient à la saison `2026-2027` mais seules les saisons passées (`2024-2025`, `2025-2026`) contiennent des consommations normales
- **WHEN** l'utilisateur consulte `/pellet_mgmt_app/dashboard/`
- **THEN** aucune saison affichée n'est marquée « En cours » et toutes les courbes conservent un tracé plein continu normal à opacité pleine (non atténué)

#### Scenario: Préservation du style lors des interactions du tableau de bord
- **GIVEN** le tableau de bord affiché avec la saison en cours mise en évidence et au moins une saison passée atténuée
- **WHEN** l'utilisateur modifie la fenêtre de moyenne glissante (`1` à `30` jours) ou masque puis réaffiche une saison via son interrupteur
- **THEN** la distinction visuelle (épaisseur, opacité, ordre de dessin, absence de tirets) reste préservée sans régression
