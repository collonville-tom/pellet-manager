# Design : Pattern Post/Redirect/Get (PRG) et messages flash de confirmation

## Context

Voir `proposal.md` (section *Why*) pour la motivation fonctionnelle (ticket [#17](https://github.com/collonville-tom/pellet-manager/issues/17)).

État actuel observé dans le code :
- `pellet_mgmt_app/views/historique.py` valide le `POST` via `ConsomationCreateForm` (`_handle_consommation_post`), puis poursuit systématiquement sur `render(request, "historique.html", context)` en `HTTP 200` (valide comme invalide). Le formulaire `_consommation_form.html` transmet déjà `<input type="hidden" name="page_size" value="{{ page_size }}">`.
- `pellet_mgmt_app/views/stock.py` persiste le lot dans `_create_pellet_type_from_post` puis rend `stock.html` en `HTTP 200`.
- `django.contrib.messages` est déjà activé dans `pellet_mgmt_proj/settings.py` (`INSTALLED_APPS`, `MessageMiddleware` et context processor `django.contrib.messages.context_processors.messages`), mais `pellet_mgmt_app/templates/base.html` ne rend pas encore les messages flash.

## Goals / Non-Goals

**Goals :**
- Retourner une redirection `HTTP 302` après tout `POST` réussi sur `/pellet_mgmt_app/historique/` et `/pellet_mgmt_app/stock/`.
- Conserver `page_size` dans la redirection de `/pellet_mgmt_app/historique/` uniquement lorsqu'il diffère de la valeur par défaut (`25`), en validant via `HistoriquePaginationForm`.
- Conserver le rendu direct `HTTP 200` avec erreurs et valeurs saisies lorsqu'un `POST` sur `/pellet_mgmt_app/historique/` est invalide.
- Afficher les messages flash Django dans un bandeau Bootstrap 5 fermable partagé par toutes les pages via `base.html`.
- Incrémenter `VERSION` à `1.4.1`.

**Non-Goals :**
- Ajouter `PelletTypeCreateForm` ou la validation serveur sur `/pellet_mgmt_app/stock/` (périmètre du ticket [#18](https://github.com/collonville-tom/pellet-manager/issues/18)).
- Modifier les modèles, les requêtes SQL de stock ou le design des tableaux.

## Decisions

### 1. Construction de l'URL de redirection sur `/historique/`
- **Décision** : créer un helper dédié `_build_historique_redirect_url(page_size: int) -> str` dans `pellet_mgmt_app/views/historique.py` qui résout `reverse("historique")` et ajoute `?page_size=<N>` uniquement si `page_size != HISTORIQUE_DEFAULT_PAGE_SIZE` (`25`). La résolution de `page_size` en `POST` s'appuie sur `HistoriquePaginationForm` (source `request.POST` si présent, sinon `request.GET`) afin de rejeter toute valeur invalide et retomber sur `25`.
- **Alternative écartée** : ajouter systématiquement `?page_size=25` sur chaque redirection. Écartée pour garder une URL propre dans le cas nominal et cohérente avec le chargement initial GET.

### 2. Séparation succès / erreur dans `_handle_consommation_post`
- **Décision** : distinguer explicitement les trois issues possibles sur `/historique/` :
  - `GET` → rendu normal de la page ;
  - `POST` valide → `entry = form.save()`, ajout du message flash (`"Perte enregistrée."` si `entry.isPerte` sinon `"Consommation enregistrée."`), retour `redirect(_build_historique_redirect_url(page_size))` ;
  - `POST` invalide → rendu direct `HTTP 200` avec `invalid_form` (erreurs + saisies conservées, aucun message flash).
- **Alternative écartée** : faire retourner `None` à `_handle_consommation_post` à la fois pour `GET` et pour `POST` valide (comportement actuel), ce qui empêche la vue de savoir si un `POST` vient de réussir pour déclencher la redirection.

### 3. Affichage centralisé des messages flash via un partiel Bootstrap
- **Décision** : créer `pellet_mgmt_app/templates/partials/_messages.html` inclus dans `pellet_mgmt_app/templates/base.html` en haut du `<div class="container mt-4">` (juste avant `{% block content %}`). Chaque message est rendu en `<div class="alert alert-... alert-dismissible fade show" role="alert">` avec un bouton de fermeture accessible (`aria-label="Fermer"`).
- **Correspondance des tags** : mapper `error` vers `danger` (soit dans le template via condition simple, soit via `MESSAGE_TAGS` si plusieurs niveaux sont utilisés — un mapping simple dans `_messages.html` évite de toucher `settings.py` tout en restant compatible avec Bootstrap 5 : `success` → `alert-success`, `error` → `alert-danger`, `warning` → `alert-warning`, défaut `alert-info`).
- **Alternative écartée** : dupliquer le bloc `{% if messages %}` dans `historique.html` et `stock.html`. Écartée pour éviter toute duplication et rendre le mécanisme réutilisable pour les évolutions futures.

### 4. Compatibilité PostgreSQL 15 / SQLite, migrations et infrastructure
- **Base de données** : aucune modification de `pellet_mgmt_app/models.py`, aucune requête ORM nouvelle, aucune migration à créer ni exécuter (`startContaineur.sh` reste strictement iso-comportemental en PostgreSQL 15 et en SQLite lors de `python manage.py test`).
- **Stockage des messages** : le backend par défaut de `django.contrib.messages` (`FallbackStorage`, cookie signé avec repli session) ne nécessite aucune table ni configuration supplémentaire.
- **Infrastructure & dépendances** : aucune modification nécessaire dans `Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env` ni `test.env`. Seul le fichier `VERSION` passe de `1.4.0` à `1.4.1`.

### Clean Code & Clean Architecture

- **Organisation cible des fichiers** :
  - `pellet_mgmt_app/views/historique.py` : orchestration HTTP uniquement (validation via `ConsomationCreateForm` / `HistoriquePaginationForm`, redirection PRG, émission du message flash, délégation des données aux services `pellet_mgmt_app/services/historique.py` et `stock.py`).
  - `pellet_mgmt_app/views/stock.py` : orchestration HTTP fine (création, message flash, redirection `redirect("stock")`, lecture via `get_stock_summaries()`).
  - `pellet_mgmt_app/templates/partials/_messages.html` + inclusion dans `pellet_mgmt_app/templates/base.html` : séparation nette du composant d'alerte flash réutilisable, sans script inline.
  - `pellet_mgmt_app/tests/test_historique.py` et `pellet_mgmt_app/tests/test_stock.py` : tests organisés par domaine couvrant PRG (`302`), préservation de `page_size`, message flash unique après redirection, et maintien du `200` sur erreur.
- **Frontières entre couches** :
  - Les vues restent minces et ne portent aucune logique de calcul métier ou de requête SQL directe.
  - Les formulaires Django (`ConsomationCreateForm`, `HistoriquePaginationForm`) conservent la validation des entrées.
  - Aucune logique de présentation dans les vues (les messages sont de simples libellés métier courts, le balisage Bootstrap vit uniquement dans `_messages.html`).
- **Seuils de granularité visés** :
  - Chaque fonction/helper dans `views/historique.py` et `views/stock.py` reste **strictement inférieure à 25 lignes**, avec une responsabilité unique et une imbrication minimale (`<= 2` niveaux).
- **Filet de sécurité (tests)** :
  - Les vues `/historique/` et `/stock/` disposent déjà d'une suite de tests complète (`test_historique.py` et `test_stock.py`) ; les tests existants vérifiant `status_code == 200` sur `POST` valide seront mis à jour vers `302` + `follow=True` et enrichis de cas dédiés (redirection `page_size`, consommation unique du message flash, non-redirection sur erreur).

## Risks / Trade-offs

- **[Tests existants cassés par le passage 200 → 302]** → Mettre à jour explicitement les tests de `POST` valide dans `test_historique.py` et `test_stock.py` pour vérifier d'abord la redirection `302` (`Location` attendue) puis le rendu `GET` via `follow=True`.
- **[Soumission invalide sur `/stock/` non validée côté serveur]** → Comportement volontairement inchangé dans ce changement (hors périmètre, suivi par le ticket [#18](https://github.com/collonville-tom/pellet-manager/issues/18)).
