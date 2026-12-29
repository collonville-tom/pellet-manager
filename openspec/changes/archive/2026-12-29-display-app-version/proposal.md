# Proposal : Afficher le numéro de version applicative dans l'IHM

## Why

L'interface web de `pellet-manager` n'affiche actuellement aucun numéro de version, ce qui empêche de vérifier d'un coup d'œil quelle release tourne en production après un déploiement (ticket GitHub [#35](https://github.com/collonville-tom/pellet-manager/issues/35)). Afficher dynamiquement la version lue depuis le fichier `VERSION` dans un pied de page commun rend cette information immédiatement trouvable sur tous les écrans.

## What Changes

- Exposer automatiquement le numéro de version applicative dans tous les templates Django à partir du fichier racine `VERSION` (source unique de vérité déjà utilisée par la CI/CD), avec repli gracieux (`inconnue`) si le fichier est absent, vide ou illisible.
- Ajouter un pied de page discret et cohérent (collé en bas de fenêtre même sur les pages courtes) dans le gabarit de base `pellet_mgmt_app/templates/base.html` via un partiel dédié, affichant la version courante (ex. `Version 1.4.1`) sur chaque écran (`/stock/`, `/historique/`, `/dashboard/`).
- Copier le fichier `VERSION` dans l'image Docker (`Dockerfile`) afin que la version réelle soit disponible en production dans le conteneur.

### Hors périmètre (Out of Scope)

- Modification de la valeur du fichier `VERSION` (le changement de numéro de version de release sera effectué séparément après regroupement de plusieurs fonctionnalités).
- Affichage du hash Git, de la date de build, de l'environnement ou d'une page « À propos » / changelog.
- Ajout d'un indicateur d'onglet actif dans la barre de navigation (ticket [#24](https://github.com/collonville-tom/pellet-manager/issues/24)).

## Capabilities

### New Capabilities

- `app-version-display`: lecture de la version applicative depuis la source unique `VERSION` (avec repli gracieux) et affichage dans le pied de page commun de toutes les pages web, y compris dans l'image Docker.

### Modified Capabilities

- Aucune capacité existante modifiée.

## Impact

- **Code applicatif** : nouveau service léger de lecture de version (`pellet_mgmt_app/services/version.py`), context processor Django (`pellet_mgmt_app/context_processors.py`), enregistrement dans `pellet_mgmt_proj/settings.py`, partiel `pellet_mgmt_app/templates/partials/_footer.html` inclus dans `pellet_mgmt_app/templates/base.html`.
- **Docker / Packaging** : ajout de `COPY ./VERSION /usr/src/pellet_mgmt_proj/VERSION` dans `Dockerfile`.
- **Tests** : nouveau module dédié `pellet_mgmt_app/tests/test_version.py` couvrant la lecture de `VERSION` (nominal, espaces/retours ligne, absent, vide), le rendu dans le pied de page sur `/stock/`, `/historique/` et `/dashboard/`, et la présence de `COPY ./VERSION` dans `Dockerfile`.
- **Base de données (PostgreSQL 15 / SQLite)** : aucun changement de schéma, aucune migration, aucun impact sur les données existantes.
- **Variables d'environnement & dépendances** : aucune variable ajoutée dans `.env` / `test.env`, aucune nouvelle dépendance Python dans `Dockerfile` / `Jenkinsfile`.
- **Fichier `VERSION`** : valeur conservée en l'état (`1.4.1`) ; le fichier est uniquement lu au runtime et embarqué dans le `Dockerfile`.
