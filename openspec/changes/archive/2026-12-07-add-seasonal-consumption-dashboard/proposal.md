# Proposal

## Why

L'historique tabulaire actuel ne permet pas de comparer facilement la consommation de granulés d'une saison de chauffe à l'autre, et une vue brute jour par jour est peu lisible car la consommation dépasse rarement un sac par jour. Un tableau de bord graphique superposant les saisons de chauffe avec un lissage en moyenne glissante sur 7 jours rend les tendances saisonnières et les écarts inter-annuels immédiatement visibles.

## What Changes

- Ajout d'une nouvelle page dédiée **Tableau de bord** (`/pellet_mgmt_app/dashboard/`), accessible depuis la barre de navigation.
- Affichage d'un graphique comparatif multi-courbes superposant les **saisons de chauffe** (du 1er septembre au 31 août, ex. `2024-2025`, `2025-2026`) sur un même axe temporel.
- Lissage des consommations normales (`isPerte = False`, pertes exclues) par **moyenne glissante sur 7 jours** (en sacs/jour sur la fenêtre `[J-6 .. J]`), complété par un **lissage graphique anti-escalier** des courbes superposées pour préserver la lisibilité.
- Affichage d'un récapitulatif synthétique par saison (total de sacs consommés) intégrant un **interrupteur d'affichage par saison** permettant d'afficher ou masquer la courbe correspondante sur le graphique, ainsi qu'un état vide explicite lorsqu'aucune consommation normale n'est enregistrée.
- Extraction du calcul des séries saisonnières dans une couche service dédiée, testable indépendamment des vues.
- **Hors périmètre (Out of Scope)** :
  - Prise en compte ou affichage des pertes (`isPerte = True`) sur le graphique.
  - Comparaison par année civile (janvier → décembre), filtres par type de sac, ou personnalisation dynamique de la taille de fenêtre.
  - Export d'image/CSV, statistiques de coûts/poids détaillées, ou modification de la route racine `/`.
  - Refonte des formulaires existants de `Stock` ou `Historique`.

## Capabilities

### New Capabilities
- `consumption-dashboard`: Tableau de bord graphique comparant les saisons de chauffe (1er septembre → 31 août) via une moyenne glissante sur 7 jours des consommations normales de sacs de granulés.

### Modified Capabilities

## Impact

- **Code applicatif** : nouveau module service de calcul (`pellet_mgmt_app/services.py`), nouvelle vue et route (`/pellet_mgmt_app/dashboard/` dans `pellet_mgmt_proj/urls.py`), nouveau template `pellet_mgmt_app/templates/dashboard.html`, ajout du lien de navigation dans `pellet_mgmt_app/templates/base.html`, nouveaux tests dans `pellet_mgmt_app/tests.py`.
- **Dépendances** : aucune nouvelle dépendance Python (Chart.js chargé via CDN côté template, comme Bootstrap 5) — aucun changement requis dans `Dockerfile` ni `Jenkinsfile`.
- **Schéma PostgreSQL / Migrations** : aucun impact sur les modèles existants, aucune migration à générer.
- **Variables d'environnement** : aucun impact sur `.env` ni `test.env`.
- **Versioning (`VERSION`)** : fonctionnalité mineure — incrémenter `VERSION` (ex. `1.1.0` → `1.2.0`) avant le prochain merge `develop` → `main`.
