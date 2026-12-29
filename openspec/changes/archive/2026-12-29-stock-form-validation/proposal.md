# Proposal

## Why

La vue de gestion du stock (`/pellet_mgmt_app/stock/`) lit actuellement les champs `request.POST.get(...)` bruts sans validation serveur (issue GitHub #18). Toute saisie vide, mal typée, nulle, négative ou hors capacité provoque une erreur HTTP 500 ou persiste des données incohérentes, tandis que le formulaire n'affiche aucun retour d'erreur et ne pré-remplit ni la date d'achat ni le poids usuel d'un sac.

## What Changes

- Introduire un formulaire Django dédié (`PelletTypeCreateForm`) pour valider côté serveur la création d'un type de sac (`nom`, `prix`, `date`, `poid`, `stock`) avec des bornes métier strictes :
  - `nom` requis, non vide après suppression des espaces périphériques, 100 caractères maximum (doublons de noms autorisés pour distinguer plusieurs lots) ;
  - `prix` décimal requis (2 décimales max), strictement positif (`0.01` à `999.99`) ;
  - `date` valide requise (`YYYY-MM-DD`, dates futures autorisées) ;
  - `poid` décimal requis (2 décimales max), strictement positif (`0.01` à `999.99`) ;
  - `stock` entier requis, strictement positif (`>= 1`, borné à l'entier 32 bits PostgreSQL).
- Afficher les messages d'erreur de validation en français dans un bandeau d'alerte dédié sur `/pellet_mgmt_app/stock/` en répondant en HTTP 200 sans persistance ni erreur 500, tout en conservant les valeurs saisies par l'utilisateur.
- Pré-remplir par défaut le formulaire en GET avec la date locale du jour (`Europe/Paris`) et un poids initial modifiable de `15` kg, et aligner les attributs HTML de contrainte (`min`, `max`, `step`).
- Conserver inchangé le flux nominal PRG (HTTP 302 + bandeau fermable « Type de sac ajouté. ») ainsi que les noms de champs POST (`nom`, `prix`, `date`, `poid`, `stock`).

## Out of Scope

- Ajout de validateurs au niveau du modèle Django `PelletType` (aucune évolution de schéma ni migration).
- Édition ou suppression d'un lot de granulés existant (traité dans un ticket distinct).
- Modification du calcul ou de l'affichage de la synthèse de stock (`stock-calculation`).

## Capabilities

### New Capabilities

_(Aucune nouvelle capacité.)_

### Modified Capabilities

- `pellet-catalog`: enrichir l'exigence « Enregistrement d'un nouveau type de sac » avec la validation serveur (champs requis, formats, valeurs strictement positives sur prix, poids et stock initial, bornes), l'affichage des erreurs sans HTTP 500 avec conservation des saisies, et le pré-remplissage par défaut de la date d'achat et du poids unitaire à 15 kg.

## Impact

- **Code applicatif** : `pellet_mgmt_app/forms.py`, `pellet_mgmt_app/views/stock.py`, `pellet_mgmt_app/templates/partials/_pellet_type_form.html`, `pellet_mgmt_app/tests/test_stock.py`.
- **Schéma PostgreSQL / migrations** : aucun impact (pas de changement de modèle, aucune migration générée, compatibilité PostgreSQL 15 et SQLite préservée).
- **Dépendances & environnement** : aucune nouvelle dépendance Python, aucune modification de `Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env` ou `test.env`.
- **Versioning** : pas d'incrément immédiat du fichier `VERSION` sur la branche de travail ; un incrément patch/mineur devra être envisagé avant le prochain merge `develop` → `main` déclenchant la release Jenkins.
