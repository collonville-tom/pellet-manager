# Proposal

## Why

Les tableaux « Types de granulet » (page Stock) et « Stock de granulet » (partagé entre Stock et Historique) sont aujourd'hui rendus en HTML brut sans habillage Bootstrap, sans structure `<thead>`/`<tbody>`, sans gestion responsive ni état vide explicite, et comportent plusieurs fautes d'orthographe dans leurs libellés. Harmoniser leur mise en page avec le design épuré déjà en place sur le tableau de bord (cartes sobres sur fond clair, tableaux aérés et lisibles) rend l'application visuellement cohérente et agréable à consulter sur ordinateur comme sur mobile.

## What Changes

- Refonte esthétique et structurelle du tableau **Types de granulés** sur `/pellet_mgmt_app/stock/` :
  - Encapsulation dans une carte sobre (`card shadow-sm`) avec en-tête clair, conteneur responsive, structure sémantique `<thead>`/`<tbody>`, alignement rigoureux des colonnes numériques (prix, poids) et affichage soigné des unités (`€`, `kg`).
  - Correction des libellés en français (« Types de granulés », « Date d'achat », « Poids (kg) ») et ajout d'un état vide lisible lorsqu'aucun type de sac n'est enregistré.
- Refonte esthétique et structurelle du tableau partagé **Stock de granulés** (inclus sur `/pellet_mgmt_app/stock/` et `/pellet_mgmt_app/historique/`) :
  - Même langage visuel épuré en carte sobre + tableau responsive harmonisé avec le tableau de bord.
  - Correction des libellés (« Stock de granulés », « Quantité consommée », « Sacs perdus »), alignement des compteurs numériques, mise en valeur discrète de la quantité restante (y compris stock épuisé ou négatif) et état vide explicite.
- Mise en cohérence visuelle de la page **Stock** (`/pellet_mgmt_app/stock/`) :
  - En-tête de page harmonisé avec le tableau de bord (titre + courte description) et habillage sobre du formulaire d'ajout de type de sac dans une carte Bootstrap afin qu'il s'intègre harmonieusement avec les deux tableaux, sans modifier les champs ni le contrat POST existant.
- Ajout de quelques règles CSS légères et réutilisables dans la feuille de style statique existante (`style.css`) pour garantir une typographie tabulaire nette et un style homogène sans surcharger le design.

### Hors périmètre (Out of Scope)

- Refonte du formulaire de consommation ou du tableau d'historique sur `/pellet_mgmt_app/historique/` (seul le bloc partagé « Stock de granulés » y est harmonisé).
- Ajout de tri interactif, de recherche/filtrage, de pagination sur le catalogue, d'édition ou de suppression de types de sacs.
- Refactoring du formulaire POST en Django `Form` / `ModelForm` ou modification des calculs métier dans `services/stock.py`.
- Ajout de bibliothèques frontend (JS/CSS), d'icônes externes ou de toolchain Node.

## Capabilities

### New Capabilities
- *(Aucune nouvelle capacité)*

### Modified Capabilities
- `pellet-catalog`: Présentation harmonisée, responsive et lisible du catalogue des types de sacs (en-têtes français corrigés, unités formatées, état vide explicite et intégration cohérente du formulaire d'ajout sur `/pellet_mgmt_app/stock/`).
- `stock-calculation`: Présentation harmonisée, responsive et lisible du tableau partagé de synthèse du stock sur `/pellet_mgmt_app/stock/` et `/pellet_mgmt_app/historique/` (en-têtes français corrigés, mise en valeur de la quantité restante et état vide explicite).

## Impact

- **Templates & statiques** :
  - `pellet_mgmt_app/templates/stock.html`
  - `pellet_mgmt_app/templates/calculateStock.html` (et extraction éventuelle de partiels dédiés dans `pellet_mgmt_app/templates/partials/`)
  - `pellet_mgmt_app/static/pellet_mgmt_app/css/style.css`
- **Tests** :
  - `pellet_mgmt_app/tests/test_stock.py` (tests de caractérisation et mise à jour des assertions de rendu HTML sur les tableaux et états vides)
- **Schéma PostgreSQL & migrations** : aucun impact (aucune modification de modèle ni de migration).
- **Variables d'environnement & dépendances** : aucun impact (`Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env`, `test.env` inchangés).
- **Fichier `VERSION`** : pas de changement requis dans cette proposition (incrément mineur/patch à envisager uniquement lors de la préparation d'une release `develop` -> `main`).
