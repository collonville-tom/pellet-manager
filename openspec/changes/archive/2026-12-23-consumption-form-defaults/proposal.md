# Proposition : Valeurs par défaut du formulaire de saisie de consommation

## Why

Sur la page `/pellet_mgmt_app/historique/`, le formulaire d'enregistrement d'une consommation de sac ne pré-remplit pas la date et laisse le navigateur sélectionner par défaut le premier lot créé dans le catalogue, souvent épuisé. Au quotidien, cela oblige à ressaisir systématiquement la date du jour et à rechercher le bon lot de granulés, avec un risque d'imputer par erreur un sac sur un ancien lot vide.

## What Changes

- Pré-remplir le champ de date du formulaire de consommation avec la date locale du jour (`Europe/Paris`, format `YYYY-MM-DD`) à chaque affichage (GET et après POST), tout en laissant la date modifiable, et passer son libellé en français (`Date de consommation`).
- Pré-sélectionner automatiquement le type de sac par défaut selon une cascade déterministe :
  1. Le dernier type de sac consommé (normal ou perte, selon l'ordre de l'historique `-date`, `-id`) s'il dispose encore d'un stock restant strictement positif (`> 0`).
  2. Sinon (dernier lot consommé épuisé ou historique vide), le lot encore en stock (`> 0`) dont la date d'achat est la plus ancienne (FIFO, départagé par identifiant croissant).
  3. En repli si tous les lots sont épuisés (`<= 0`), le dernier lot consommé (ou le lot le plus récent du catalogue si aucun historique n'existe).
- Organiser la liste déroulante des types de sacs en deux groupes (`<optgroup>`) : **En stock** (triés par date d'achat croissante puis identifiant) puis **Épuisés**.
- Garder les lots épuisés **sélectionnables** (aucun blocage serveur) tout en les distinguant visuellement (style grisé et libellé explicite de stock restant / épuisé).
- Remplacer la lecture brute de `request.POST` lors de la saisie d'une consommation par un formulaire Django validé avec gestion explicite des erreurs de soumission.

## Out of Scope

- Aucune modification du modèle de données ni de migration de schéma.
- Aucun blocage serveur empêchant d'enregistrer une consommation sur un lot épuisé ou en stock négatif (le comportement de `stock-calculation` est conservé).
- Aucune modification de la page `/pellet_mgmt_app/stock/`, du tableau de bord `/pellet_mgmt_app/dashboard/`, ni de la pagination de l'historique.
- Aucun ajout de dépendance Python ou de toolchain JavaScript.

## Capabilities

### New Capabilities

*(Aucune nouvelle capacité.)*

### Modified Capabilities

- `consumption-tracking`: ajout des exigences de valeurs par défaut (date locale du jour et pré-sélection déterministe du type de sac en cascade), de structuration visuelle de la liste des types de sacs (lots en stock vs lots épuisés grisés mais sélectionnables), et de validation des soumissions invalides du formulaire de consommation.

## Impact

- **Code applicatif** : `pellet_mgmt_app/services/historique.py` (résolution du type par défaut et construction des options groupées), `pellet_mgmt_app/forms.py` (formulaire de création de consommation), `pellet_mgmt_app/views/historique.py`, `pellet_mgmt_app/templates/historique.html`, `pellet_mgmt_app/static/pellet_mgmt_app/css/style.css` et `pellet_mgmt_app/tests/test_historique.py`.
- **Base de données & migrations** : aucun impact sur le schéma PostgreSQL 15 ou SQLite ; aucune migration requise (`startContaineur.sh` reste non-interactif).
- **Environnement & CI/CD** : aucune nouvelle variable d'environnement (`.env` / `test.env` inchangés) et aucune nouvelle dépendance (`Dockerfile` / `Jenkinsfile` inchangés).
- **Versioning** : aucune modification de `VERSION` dans ce changement ; le fichier `VERSION` devra être incrémenté lors du passage sur `main` pour déclencher une nouvelle release Docker.
