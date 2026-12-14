# Design

## Context

Voir `proposal.md` pour la motivation et le périmètre. Dans l'état actuel :
- `pellet_mgmt_app/views.py` (`historique`) exécute `Consomation.objects.all().order_by("-date")` et passe l'intégralité du `QuerySet` à `pellet_mgmt_app/templates/historique.html`.
- Le template accède à `{{ consommation.type.name }}` dans la boucle sans `select_related`, générant une requête SQL par ligne (problème N+1).
- `pellet_mgmt_app/services.py` centralise déjà la logique d'accès aux données du tableau de bord (`dashboard`) mais ne couvre pas encore l'historique.
- L'application tourne sur PostgreSQL 15 en Docker et sur SQLite lors de `python manage.py test`.

## Goals / Non-Goals

**Goals:**
- Ne charger depuis la base de données que les entrées de la page demandée (`LIMIT`/`OFFSET`) avec une jointure unique sur `PelletType` (suppression du N+1).
- Garantir un ordre de pagination strictement déterministe même lorsque plusieurs consommations partagent la même date.
- Valider proprement les paramètres de pagination utilisateur (`page`, `page_size`) sans lecture brute dispersée dans la vue et avec repli gracieux en HTTP 200.
- Maintenir une compatibilité totale avec PostgreSQL 15, SQLite et le comportement POST existant (HTTP 200).

**Non-Goals:**
- Refactoriser `StockView` ou le formulaire de création de consommation existant.
- Modifier le modèle `Consomation` ou ajouter une migration de schéma/d'index.
- Introduire une dépendance JavaScript ou une pagination côté client.

## Decisions

### 1. Pagination SQL via `Paginator` Django dans `pellet_mgmt_app/services.py`
- **Choix** : Créer une fonction dédiée dans `pellet_mgmt_app/services.py` (ex. `get_paginated_consommations(page=1, page_size=25)`) qui construit le `QuerySet` :
  ```python
  Consomation.objects.select_related("type").order_by("-date", "-id")
  ```
  puis applique `django.core.paginator.Paginator(queryset, resolved_page_size)` et `paginator.get_page(page)`.
- **Tri déterministe** : L'ajout de `-id` en second critère garantit qu'un ensemble de sacs consommés le même jour conserve un ordre stable entre les pages (aucun doublon ni oubli lors de la navigation).
- **Tranche SQL et élimination du N+1** : `Paginator` exécute un `SELECT COUNT(*)` pour le nombre total d'entrées, suivi d'un seul `SELECT ... INNER JOIN ... ORDER BY date DESC, id DESC LIMIT S OFFSET O` pour la page courante (2 requêtes SQL fixes pour le listing, indépendamment de la taille de page).
- **Plage de pages condensée** : Utiliser `paginator.get_elided_page_range(number=page_obj.number, on_each_side=2, on_ends=1)` (natif Django) pour exposer une liste de numéros de page bornée avec ellipse (`paginator.ELLIPSIS`) lorsque l'historique dépasse quelques pages.
- **Alternatives considérées** :
  - *Pagination keyset / curseur* : évite `OFFSET`, mais interdit l'accès direct par numéro de page et complique l'affichage du total de pages ; surdimensionnée pour un historique domestique.
  - *Pagination côté client (JS)* : ne résout pas l'accès aux données (charge toujours toute la table en mémoire et dans le HTML).

### 2. Validation des paramètres par Django `Form` et liste blanche serveur
- **Choix** : Définir les constantes `HISTORIQUE_PAGE_SIZE_CHOICES = (10, 25, 50, 100)` et `HISTORIQUE_DEFAULT_PAGE_SIZE = 25`, et valider les paramètres `page` / `page_size` via un formulaire dédié `HistoriquePaginationForm` dans `pellet_mgmt_app/forms.py` (utilisé par la vue `historique` et appuyé par une validation défensive côté service).
- **Règles de repli** :
  - Si `page_size` est absent, non entier ou hors `{10, 25, 50, 100}`, repli sur `25` (empêche une requête du type `?page_size=999999` de contourner la pagination).
  - `Paginator.get_page(page)` gère nativement les valeurs de `page` non numériques ou `<= 0` (repli page 1) ainsi que les numéros supérieurs à `num_pages` (repli dernière page), tout en retournant un objet `Page` vide sans erreur si la table est vide.
- **Alternative considérée** : Lecture brute de `request.GET.get(...)` dans `views.py` avec `try/except ValueError` — écartée pour suivre la direction architecturale du projet (Django `Form` pour les entrées utilisateur + service dédié).

### 3. Conservation de `page_size` et comportement après POST
- **GET** :
  - Les liens de navigation (`Précédent`, numéros de page, `Suivant`) propagent `?page=<n>&page_size=<page_size>`.
  - Le sélecteur de taille de page est un petit formulaire `<form method="GET" action="{% url 'historique' %}">` sans champ `page`, ce qui renvoie automatiquement en page 1 lors d'un changement de taille (soumission automatique via `onchange="this.form.submit()"` complétée par un bouton de validation discret si JS est désactivé).
- **POST (ajout d'une consommation)** :
  - Le formulaire POST inclut un champ caché `<input type="hidden" name="page_size" value="{{ page_size }}">`.
  - Après l'enregistrement de la consommation, la vue force `page = 1` tout en relisant `page_size` depuis les paramètres soumis (repli `25` si absent/invalide), et rend `historique.html` en HTTP 200 afin de préserver la compatibilité avec la spec `consumption-tracking` et les tests existants.

### 4. Compatibilité PostgreSQL 15 / SQLite et infrastructure
- **Double moteur DB** : Les requêtes générées par `Paginator` + `select_related("type")` + `order_by("-date", "-id")` (`COUNT(*)`, `INNER JOIN`, `ORDER BY ... DESC`, `LIMIT`, `OFFSET`) sont du SQL standard 100 % identique et compatible sur PostgreSQL 15 et SQLite.
- **Migrations / `startContaineur.sh`** : Aucun changement dans `pellet_mgmt_app/models.py` ni dans `pellet_mgmt_app/migrations/` ; `makemigrations` et `migrate` au démarrage du conteneur restent des no-op non-interactifs sans impact sur les données existantes.
- **Fichiers d'infrastructure & config** : Aucune mise à jour nécessaire sur `Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env` ou `test.env`.

## Risks / Trade-offs

- **[Coût de `OFFSET` sur très gros volume]** → Négligeable à l'échelle d'un foyer (quelques milliers de sacs au plus). Si le volume croissait fortement, un index composite sur `(date DESC, id DESC)` pourrait être ajouté ultérieurement via une migration dédiée sans changer le contrat d'interface.
- **[Décalage d'une ligne entre deux pages en cas d'ajout concurrent]** → Acceptable dans un contexte mono-utilisateur ; le tri `("-date", "-id")` assure la cohérence tant qu'aucune insertion n'intervient entre deux clics.
- **[Maintien du HTTP 200 après POST (sans PRG 302)]** → Choix délibéré pour rester compatible avec le contrat `consumption-tracking` existant et les tests actuels (`ViewsTest.test_add_consommation_post`), sans risque sur le périmètre pagination.
