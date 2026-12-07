# Proposal

## Why

Le projet `pellet-manager` vient d'initialiser OpenSpec, mais ne dispose encore d'aucune spécification dans `openspec/specs/`. Formaliser dès maintenant le comportement réel actuel (« as-is ») de l'application établit une source de vérité partagée pour que toutes les futures évolutions s'appuient sur des deltas propres et traçables.

## What Changes

- Formalisation des trois capacités métier existantes de l'application sous forme de spécifications de référence (« as-is »), sans modifier le comportement applicatif ni le code existant.
- **Hors périmètre (Out of Scope)** :
  - Aucune modification de code applicatif, de modèles Django, de vues, de templates ou de tests.
  - Aucune ajout de validation serveur, de pattern Post/Redirect/Get, de blocage de stock négatif, d'édition/suppression, ni de route racine `/` (ces sujets relèveront de futurs changements dédiés).
  - Aucune modification d'infrastructure (Docker, Jenkins, dépendances Python).

## Capabilities

### New Capabilities
- `pellet-catalog`: Consultation et enregistrement des types de sacs de granulés (lots achetés : nom, prix unitaire, date d'achat, poids par sac et stock initial).
- `consumption-tracking`: Enregistrement des consommations normales et des pertes de sacs, consultation de l'historique par date décroissante et suppression en cascade liée au type de sac.
- `stock-calculation`: Calcul par type de sac des quantités consommées, perdues et restantes, et affichage partagé de cette synthèse sur les écrans Stock et Historique.

### Modified Capabilities

## Impact

- **Code & API** : aucun changement de code, d'URL ou de contrat HTTP.
- **Schéma PostgreSQL / Migrations** : aucun impact, aucune migration générée.
- **Variables d'environnement** : aucun impact sur `.env` ni `test.env`.
- **Versioning (`VERSION`)** : aucun incrément requis (ajout uniquement d'artefacts de spécification dans `openspec/`).
