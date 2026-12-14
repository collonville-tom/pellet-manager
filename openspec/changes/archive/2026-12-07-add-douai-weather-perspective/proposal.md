# Proposal

## Why

Comparer la consommation de granulés d'une saison de chauffe à l'autre ne suffit pas à interpréter les écarts sans connaître la rigueur météorologique de chaque hiver. Intégrer à la volée les températures moyennes quotidiennes de Douai (France) sur le tableau de bord permet de mettre immédiatement en perspective la consommation avec la météo de chaque saison, sans alourdir la base de données.

## What Changes

- Récupération à la volée des températures moyennes quotidiennes historiques de **Douai, France** (sans aucune persistance en base de données, avec mise en cache mémoire temporaire et dégradation gracieuse en cas d'indisponibilité du service météo).
- Ajout d'un **second graphique dédié** juste en dessous du graphique de consommation sur `/pellet_mgmt_app/dashboard/`, affichant pour chaque saison de chauffe la **température moyenne quotidienne (°C) lissée sur 7 jours**, alignée sur le même axe calendaire (`01/09` → `31/08`) et avec les mêmes couleurs par saison.
- Extension des **interrupteurs de visibilité par saison** du tableau de synthèse (et des légendes) pour afficher ou masquer simultanément la saison concernée sur les deux graphiques (consommation et température).
- Ajout d'une colonne **« Température moyenne (°C) »** dans le tableau « Synthèse par saison de chauffe » résumant la rigueur météorologique de chaque saison.
- **Hors périmètre (Out of Scope)** :
  - Tout stockage ou table météo en base de données (PostgreSQL ou SQLite).
  - Interface de sélection ou gestion multi-villes (le lieu de résidence est fixé à Douai, France).
  - Autres métriques météo (température minimale/maximale, DJU, précipitations, vent, ensoleillement).
  - Prévisions météorologiques futures ou calcul de consommation normalisée par degré.

## Capabilities

### New Capabilities

### Modified Capabilities
- `consumption-dashboard`: Ajout de la récupération météo à la volée pour Douai, du second graphique de températures moyennes lissées sur 7 jours aligné par saison, de la colonne température moyenne dans le tableau de synthèse et de la synchronisation des interrupteurs sur les deux graphiques.

## Impact

- **Code applicatif** : nouveau module client météo (`pellet_mgmt_app/weather.py`), enrichissement de `pellet_mgmt_app/services.py`, `pellet_mgmt_app/views.py`, `pellet_mgmt_app/templates/dashboard.html` et `pellet_mgmt_app/tests.py`.
- **Dépendances Python** : aucune (appels HTTP réalisés via `urllib.request` de la bibliothèque standard Python et cache mémoire intégré de Django) — aucun changement requis dans `Dockerfile` ni `Jenkinsfile`.
- **Schéma PostgreSQL / Migrations** : aucun impact, aucune modification de modèle, aucune migration générée.
- **Variables d'environnement** : aucune variable obligatoire ajoutée (aucun impact sur `.env` ni `test.env`).
- **Dépendance réseau externe** : appel sortant HTTPS à la volée vers l'API publique gratuite Open-Meteo (sans clé API), avec timeout court et dégradation gracieuse si indisponible.
- **Versioning (`VERSION`)** : fonctionnalité mineure — incrémenter `VERSION` (ex. `1.2.0` → `1.3.0`, ou regrouper dans `1.2.0` si livré avec le dashboard) avant le merge `develop` → `main`.
