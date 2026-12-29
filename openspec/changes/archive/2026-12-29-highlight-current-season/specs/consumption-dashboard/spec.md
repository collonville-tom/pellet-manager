# Spec Delta : consumption-dashboard

## ADDED Requirements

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
