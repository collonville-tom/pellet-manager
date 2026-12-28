# Proposal : Pattern Post/Redirect/Get (PRG) et messages de confirmation sur `/historique/` et `/stock/`

## Why

Actuellement, un `POST` réussi sur `/pellet_mgmt_app/historique/` ou `/pellet_mgmt_app/stock/` répond directement en `HTTP 200` au lieu d'effectuer une redirection (`HTTP 302`). Un simple rafraîchissement (`F5`) ou un retour arrière sur mobile re-soumet le formulaire et crée un sac consommé ou un lot de granulés en double (ticket GitHub [#17](https://github.com/collonville-tom/pellet-manager/issues/17)). Corriger ce bug permet également de publier une version patch `1.4.1` pour valider la chaîne de déploiement.

## What Changes

- Appliquer le pattern **Post/Redirect/Get (PRG)** sur `/pellet_mgmt_app/historique/` :
  - Après un `POST` valide, rediriger en `HTTP 302` vers `/pellet_mgmt_app/historique/` (retour en page 1) en conservant `?page_size=<N>` uniquement lorsque la taille de page diffère de la valeur par défaut (`25`).
  - Conserver le rendu direct en `HTTP 200` lorsque le formulaire est invalide afin d'afficher les erreurs de validation et préserver les saisies.
- Appliquer le pattern **Post/Redirect/Get (PRG)** sur `/pellet_mgmt_app/stock/` :
  - Après un `POST` valide, rediriger en `HTTP 302` vers `/pellet_mgmt_app/stock/`.
- Afficher les messages flash Django (`django.contrib.messages`, déjà activé) dans le gabarit de base via un bandeau Bootstrap fermable (`alert-dismissible`) pour confirmer visuellement chaque création après redirection (*« Consommation enregistrée. »*, *« Perte enregistrée. »*, *« Type de sac ajouté. »*).
- Incrémenter la version applicative de `1.4.0` à `1.4.1` dans `VERSION`.

### Hors périmètre (Out of Scope)

- Ajout d'un `Django Form` et de la validation serveur sur `/pellet_mgmt_app/stock/` (traité séparément dans le ticket [#18](https://github.com/collonville-tom/pellet-manager/issues/18)).
- Modification du modèle de données, de la logique de calcul du stock, du tableau de bord ou de la modernisation visuelle de la table d'historique ([#23](https://github.com/collonville-tom/pellet-manager/issues/23)).
- Édition ou suppression d'entrées existantes ([#22](https://github.com/collonville-tom/pellet-manager/issues/22)).

## Capabilities

### New Capabilities

- Aucune nouvelle capacité autonome.

### Modified Capabilities

- `consumption-tracking` : une soumission `POST` valide sur `/pellet_mgmt_app/historique/` retourne désormais une redirection `HTTP 302` vers la première page (en préservant `page_size` non par défaut) suivie d'un message flash de confirmation affiché sur le `GET` résultant ; les soumissions invalides conservent un rendu direct `HTTP 200`.
- `pellet-catalog` : une soumission `POST` valide sur `/pellet_mgmt_app/stock/` retourne désormais une redirection `HTTP 302` vers `/pellet_mgmt_app/stock/` suivie d'un message flash de confirmation affiché sur le `GET` résultant.

## Impact

- **Code applicatif** : `pellet_mgmt_app/views/historique.py`, `pellet_mgmt_app/views/stock.py`, `pellet_mgmt_app/templates/base.html` (et un partiel dédié pour les messages flash si pertinent).
- **Tests** : `pellet_mgmt_app/tests/test_historique.py` et `pellet_mgmt_app/tests/test_stock.py` (adaptation des assertions `200` -> `302` + suivi `follow=True` et vérification des messages flash).
- **Base de données (PostgreSQL 15 / SQLite)** : aucun changement de schéma, aucune migration requise, aucun breaking change sur les données existantes.
- **Variables d'environnement & dépendances** : aucune variable ajoutée dans `.env` / `test.env`, aucune nouvelle dépendance dans `Dockerfile` / `Jenkinsfile` (`django.contrib.messages` est déjà configuré dans `settings.py`).
- **Versioning / Release** : mise à jour de `VERSION` de `1.4.0` à `1.4.1` (patch bugfix déclenchant le build/tag Docker au merge `develop` -> `main`).
