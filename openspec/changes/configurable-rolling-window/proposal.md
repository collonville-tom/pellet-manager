# Proposal

## Why

Sur le tableau de bord des consommations, la fenêtre de moyenne glissante est aujourd'hui figée à 7 jours, ce qui empêche l'utilisateur d'observer soit les variations fines au plus près du quotidien (1 à 3 jours), soit une tendance plus lissée (jusqu'à 15 jours). Rendre cette fenêtre ajustable via un curseur interactif (1 à 15 jours, défaut 7 jours) offre une lecture beaucoup plus souple des courbes de consommation sans alourdir l'interface.

## What Changes

- Ajout d'un contrôle interactif par **curseur (slider) de 1 à 15 jours** (valeur par défaut : **7 jours**) dans la carte du graphique de consommation de granulés sur `/pellet_mgmt_app/dashboard/`.
- Paramétrage de la fenêtre glissante `[J-(N-1) .. J]` pour le graphique de consommation uniquement :
  - Validation côté serveur du paramètre GET `?window=<N>` via un formulaire Django dédié avec repli gracieux sur 7 jours pour toute valeur absente, non numérique ou hors `[1..15]`.
  - Recalcul instantané des courbes de consommation côté client lors du déplacement du curseur (sans rechargement de page ni nouvel appel météo), en conservant exactement le même calcul mathématique (continuité fin août, alignement bissextile du 29 février, troncature à la date du jour, infobulles exactes) et en préservant la visibilité des saisons sélectionnées.
  - Mise à jour dynamique des libellés affichés (valeur courante du curseur, titre de la carte et libellé de l'axe Y) et synchronisation de l'URL (`?window=N`), avec repli fonctionnel `<noscript>` en GET.
  - Adaptation du lissage graphique visuel en fonction de la fenêtre choisie (aucun sur-lissage à 1 jour, comportement actuel préservé à 7 jours).
- Le graphique des températures moyennes à Douai reste inchangé sur sa moyenne glissante fixe de 7 jours.

### Hors périmètre (Out of Scope)

- Variabilisation de la fenêtre de lissage sur le graphique des températures moyennes à Douai (reste fixé à 7 jours).
- Persistance en base de données ou en profil utilisateur de la préférence de fenêtre choisie.
- Fenêtres supérieures à 15 jours ou agrégations mensuelles/hebdomadaires calendaires.
- Ajout de bibliothèques frontend externes ou d'API REST dédiée.

## Capabilities

### New Capabilities
- *(Aucune nouvelle capacité)*

### Modified Capabilities
- `consumption-dashboard`: Variabilisation de la fenêtre de moyenne glissante (1 à 15 jours, défaut 7 jours) sur le graphique de consommation via curseur interactif et paramètre GET `?window=N`, avec adaptation du lissage graphique et conservation de la fenêtre fixe à 7 jours pour la météo.

## Impact

- **Backend Django** :
  - `pellet_mgmt_app/forms.py` (ajout d'un `DashboardFilterForm` avec bornes `1..15` et défaut `7`)
  - `pellet_mgmt_app/services/dashboard.py` (paramètre `window_days` dans le calcul de consommation et exposition des comptes quotidiens + préambule de fin août pour le recalcul instantané)
  - `pellet_mgmt_app/views/dashboard.py` (lecture/validation de `?window=` via le formulaire et passage au contexte)
- **Frontend (templates & JS)** :
  - `pellet_mgmt_app/templates/dashboard.html` (curseur Bootstrap `form-range` dans l'en-tête/corps de la carte de consommation, libellés dynamiques, fallback `<noscript>`)
  - `pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js` (recalcul instantané de la moyenne glissante `1..15` jours et mise à jour du graphique de consommation uniquement)
- **Tests** :
  - `pellet_mgmt_app/tests/test_dashboard.py` (tests formulaire, service `window_days` aux bornes `1`/`7`/`15`, vue `?window=` valide/invalide, parité du préambule et contrat JS/HTML)
- **Schéma PostgreSQL & migrations** : aucun impact (aucune modification de modèle ni de migration).
- **Variables d'environnement & dépendances** : aucun impact (`Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env`, `test.env` inchangés).
- **Fichier `VERSION`** : pas de changement requis dans cette proposition (incrément mineur à prévoir avant le prochain merge `develop` -> `main`).
