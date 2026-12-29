# Proposal : Mettre en évidence les courbes de la saison de chauffe en cours

## Why

Sur le tableau de bord (`/pellet_mgmt_app/dashboard/`), toutes les saisons de chauffe sont actuellement tracées avec la même épaisseur (`2px`), la même opacité (100 %) et le même plan de dessin. Dès que plusieurs saisons se superposent, la saison en cours devient difficile à distinguer rapidement des années passées (ticket GitHub [#32](https://github.com/collonville-tom/pellet-manager/issues/32)).

## What Changes

- Identifier côté service (`pellet_mgmt_app/services/dashboard.py`) la saison de chauffe en cours (`1er sept. – 31 août` contenant la date locale du jour) et exposer un indicateur booléen `is_current` dans chaque série de consommation, chaque série météo et chaque ligne de synthèse.
- Appliquer sur les **deux graphiques** (consommation de granulés et températures moyennes à Douai) un traitement visuel en **traits pleins continus** (sans tirets ni pointillés) lorsque la saison en cours dispose de données :
  - **Saison en cours** : trait plein plus épais (`3.5px`), couleur 100 % opaque, tracée au premier plan (`order: 0`).
  - **Saisons passées** : trait plein plus fin (`1.75px`), couleur atténuée en transparence (`~35 %` d'opacité), tracées en arrière-plan (`order: 1`).
- Préserver un tracé plein normal opaque (`2px`) pour toutes les saisons affichées si la saison calendaire en cours ne comporte encore aucune consommation (ex. début septembre).
- Distinguer la saison en cours dans le tableau **Synthèse par saison de chauffe** (`partials/_season_summary.html`) par un libellé en gras et un badge discret « En cours ».

### Hors périmètre (Out of Scope)

- Utilisation de tirets ou pointillés (`borderDash`) sur les courbes (explicitement écarté pour garder les graphiques lisibles).
- Modification de la palette de couleurs des saisons ou ajout d'un contrôle utilisateur pour régler l'opacité/épaisseur.
- Modification du calcul de moyenne glissante, du curseur 1..30 j ou de la récupération météo.
- Incrément du fichier `VERSION` (la version de release sera fixée ultérieurement).

## Capabilities

### New Capabilities

- Aucune nouvelle capacité autonome.

### Modified Capabilities

- `consumption-dashboard`: ajout d'une exigence de mise en évidence visuelle de la saison de chauffe en cours (traits pleins continus plus épais/opaques au premier plan vs saisons passées plus fines/semi-transparentes en arrière-plan sur les deux graphiques, badge « En cours » dans la synthèse, et conservation du rendu normal lorsque la saison courante n'a pas encore de données).

## Impact

- **Code applicatif** : `pellet_mgmt_app/services/dashboard.py`, `pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js`, `pellet_mgmt_app/templates/partials/_season_summary.html`.
- **Tests** : `pellet_mgmt_app/tests/test_dashboard.py` (couverture de `is_current`, cas nominal avec saison courante, cas limite début de saison vide, badge « En cours », contrat des helpers JS et non-régression des contrôles existants).
- **Base de données (PostgreSQL 15 / SQLite)** : aucun changement de schéma, aucune migration, aucun impact sur les données existantes.
- **Variables d'environnement, Docker & CI** : aucune modification de `.env`, `test.env`, `Dockerfile`, `Jenkinsfile` ni `docker-compose.yml`.
- **Fichier `VERSION`** : conservé en l'état (`1.4.1`).
