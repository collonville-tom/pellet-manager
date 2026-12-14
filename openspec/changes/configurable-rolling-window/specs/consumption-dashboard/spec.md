# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: Calcul de la moyenne glissante sur 7 jours`
- TO: `### Requirement: Calcul de la moyenne glissante paramétrable`

## MODIFIED Requirements

### Requirement: Calcul de la moyenne glissante paramétrable
Le système SHALL calculer, pour chaque jour `J` d'une saison de consommation affichée, la moyenne quotidienne en sacs par jour sur une fenêtre glissante paramétrable de `N` jours (`1 <= N <= 15`, `7` par défaut) couvrant `[J-(N-1) .. J]` (somme des consommations normales divisée par `N`), en arrêtant le tracé de la saison en cours à la date du jour pour ne pas tracer de valeurs futures.

#### Scenario: Calcul exact de la moyenne glissante sur 7 jours
- **GIVEN** 7 consommations normales réparties sur les 7 jours consécutifs se terminant à la date `J` (par exemple 1 sac chaque jour)
- **WHEN** le système calcule le point de courbe à la date `J` avec la fenêtre par défaut (`7` jours)
- **THEN** la valeur calculée pour le jour `J` est égale à `1.0` sac/jour (et `0.57` sac/jour pour 4 sacs consommés sur les 7 jours)

#### Scenario: Calcul aux bornes de la fenêtre paramétrable (1 jour et 15 jours)
- **GIVEN** des consommations normales enregistrées sur plusieurs jours consécutifs se terminant à la date `J`
- **WHEN** le système calcule le point de courbe à la date `J` avec une fenêtre de `1` jour puis de `15` jours
- **THEN** pour `1` jour la valeur correspond au nombre brut de sacs consommés le jour `J`, et pour `15` jours elle vaut la somme sur `[J-14 .. J]` divisée par `15` (arrondie au centième)

#### Scenario: Continuité de la fenêtre en début de saison
- **GIVEN** des consommations normales enregistrées fin août précédant le 1er septembre de l'année N (jusqu'au 18 août pour une fenêtre maximale de 15 jours)
- **WHEN** le système calcule la valeur du 1er septembre pour la saison `N-(N+1)` avec une fenêtre de `N` jours (`1 <= N <= 15`)
- **THEN** la fenêtre glissante `[1er sept - (N-1) jours .. 1er sept]` prend en compte les consommations de fin août dans le calcul du point du 1er septembre

#### Scenario: Troncature de la saison en cours à la date du jour
- **GIVEN** une saison en cours dont la date de fin (31 août) est postérieure à la date du jour
- **WHEN** le système génère la courbe de cette saison quelle que soit la fenêtre choisie (`1` à `15` jours)
- **THEN** les points postérieurs à la date du jour sont absents (`null`) et ne sont pas tracés à zéro dans le futur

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

## ADDED Requirements

### Requirement: Contrôle interactif de la fenêtre de lissage de consommation
Le système SHALL fournir, sur la carte du graphique de consommation lorsqu'il existe des données, un curseur interactif borné de 1 à 15 jours (défaut 7 jours) synchronisé avec le paramètre GET `?window=<N>`, permettant d'ajuster en temps réel la fenêtre de lissage du graphique de consommation seul sans recharger la page, avec repli gracieux sur 7 jours pour toute valeur invalide ou hors bornes.

#### Scenario: Affichage par défaut du curseur à 7 jours
- **GIVEN** au moins une consommation normale enregistrée dans le système
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/` sans paramètre `window`
- **THEN** le système répond avec un statut HTTP 200 et affiche sur la carte de consommation un curseur borné de `1` à `15` positionné sur `7` jours, accompagné de son libellé de valeur courante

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
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/` avec `?window=abc`, `?window=0`, `?window=-3` ou `?window=30`
- **THEN** le système répond avec un statut HTTP 200 et applique automatiquement la fenêtre par défaut de `7` jours sans erreur

#### Scenario: Absence du curseur sur un tableau de bord vide
- **GIVEN** aucune consommation normale enregistrée dans le système
- **WHEN** l'utilisateur ouvre `/pellet_mgmt_app/dashboard/`
- **THEN** le message d'état vide s'affiche sans curseur de fenêtre de lissage
