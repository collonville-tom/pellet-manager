# Design : Valeurs par défaut du formulaire de saisie de consommation

## Context

Voir `proposal.md` pour la motivation et le périmètre fonctionnel.

Actuellement, sur `/pellet_mgmt_app/historique/` :
- `pellet_mgmt_app/views/historique.py` lit directement `request.POST.get("type")`, `request.POST.get("date")` et `request.POST.get("isPerte")` sans formulaire Django ni validation structurée (une date vide ou un identifiant inexistant lève une exception non gérée).
- `pellet_mgmt_app/templates/historique.html` rend un `<select name="type">` brut itérant sur `pelletType` (ordre brut de la table `PelletType`) sans attribut `selected`, ainsi qu'un `<input type="date" name="date" required>` sans attribut `value` et libellé `Today:`.
- La vue appelle déjà `get_stock_summaries()` (qui calcule `quantite_restante` pour chaque `PelletType`) et `get_paginated_consommations()` (qui interroge `Consomation` par ordre `("-date", "-id")`).

Contraintes structurantes :
- Compatibilité stricte **PostgreSQL 15** (production/Docker) et **SQLite** (CI/tests via `python manage.py test`).
- Stack server-side Django 5.1 + Bootstrap 5.3 + CSS statique, sans toolchain JS.
- Aucune évolution de modèle : `startContaineur.sh` (`makemigrations` + `migrate`) ne doit produire aucune migration.

## Goals / Non-Goals

**Goals :**
- Isoler dans le service `pellet_mgmt_app/services/historique.py` le calcul déterministe du lot par défaut et le regroupement des lots (**En stock** / **Épuisés**).
- Remplacer la lecture brute de `request.POST` par un `ConsomationCreateForm` Django dans `pellet_mgmt_app/forms.py` avec validation complète et messages en français.
- Fournir un rendu HTML clair et compatible multi-navigateurs (y compris Safari macOS/iOS) distinguant les lots épuisés tout en les gardant sélectionnables.
- Maintenir des requêtes ORM simples et bornées, identiques sur PostgreSQL 15 et SQLite.

**Non-Goals :**
- Refactoring global de `services/stock.py` (`get_stock_summaries`) ou des autres formulaires (`/stock/`).
- Blocage de saisie sur stock épuisé ou négatif.
- Persistance de préférences utilisateur en session ou en base de données.

## Decisions

### 1. Résolution de la pré-sélection et des groupes dans `services/historique.py`

**Choix retenu :** ajouter dans `pellet_mgmt_app/services/historique.py` des fonctions dédiées construisant la configuration du sélecteur à partir de la liste `summaries: list[StockView]` déjà calculée par la vue et du dernier `type_id` consommé :
- Requête unique et portable (PostgreSQL 15 & SQLite) pour le dernier type consommé :
  `Consomation.objects.order_by("-date", "-id").values_list("type_id", flat=True).first()`.
  *(Note : après un POST réussi, cette fonction est appelée **après** la création de la consommation et le recalcul de `get_stock_summaries()`, afin que la bascule automatique vers un autre lot en stock soit immédiate dès que le dernier sac d'un lot est consommé.)*
- Partitionnement de `summaries` en deux listes triées :
  - `in_stock`: `quantite_restante > 0`, triées par `(date_achat, id)` croissant (FIFO déterministe).
  - `depleted`: `quantite_restante <= 0`, triées par `(date_achat, id)` décroissant (lots épuisés les plus récents en haut du groupe secondaire) ou croissant — retenons `(date_achat, id)` décroissant pour garder les lots récemment vidés facilement accessibles en cas de rattrapage.
- Cascade de choix `default_pellet_type_id` :
  1. `last_consumed_type_id` s'il appartient à `in_stock`.
  2. Sinon `in_stock[0].id` (le plus ancien achat encore en stock, FIFO) si `in_stock` est non vide.
  3. Sinon `last_consumed_type_id` s'il appartient à `depleted` (ex. tous épuisés avec historique).
  4. Sinon `depleted[0].id` (dernier lot du catalogue si tous épuisés sans historique).
  5. Sinon `None` (catalogue vide).

**Alternatives écartées :**
- *Logique dans le template Django* : interdite par la séparation des couches et difficile à tester unitairement.
- *Requêtes SQL spécifiques PostgreSQL (`DISTINCT ON`, window functions)* : inutilement complexes et incompatibles avec SQLite ; la liste des `StockView` est déjà en mémoire dans la vue.

### 2. Date locale du jour via `timezone.localdate()`

**Choix retenu :** calculer la date par défaut côté serveur via `django.utils.timezone.localdate()` (formatée `YYYY-MM-DD` pour `<input type="date">`), et non `datetime.date.today()`.

**Raison :** dans un conteneur Docker souvent configuré en UTC, `date.today()` peut diverger d'un jour entre 22h et minuit par rapport à `TIME_ZONE = 'Europe/Paris'`. `timezone.localdate()` garantit la date locale française et reste facilement testable via `unittest.mock.patch` ou `override_settings`.

### 3. Validation POST par `ConsomationCreateForm`

**Choix retenu :** définir `ConsomationCreateForm(forms.Form)` dans `pellet_mgmt_app/forms.py` avec :
- `type = forms.ModelChoiceField(queryset=PelletType.objects.all(), required=True, ...)`
- `date = forms.DateField(required=True, ...)`
- `isPerte = forms.BooleanField(required=False)`

Comportement dans `views/historique.py` :
- **GET** : construire la configuration par défaut (`default_type_id`, `default_date`, options groupées) sans erreur de formulaire.
- **POST valide** : créer l'objet `Consomation` via `form.cleaned_data`, puis recalculer `stock_summaries` et les valeurs par défaut fraîches (date du jour + cascade mise à jour, ce qui déclenche la bascule immédiate si le lot vient d'atteindre 0), et retourner HTTP 200 en page 1 (avec conservation de `page_size`).
- **POST invalide** : ne rien enregistrer, retourner HTTP 200 en conservant les erreurs du formulaire (affichées en alerte Bootstrap dans le template) et la sélection/date soumises pour faciliter la correction.

**Alternative écartée :**
- *Garder `request.POST.get(...)` dans la vue* : ne protège pas contre les dates manquantes/malformées ou identifiants inexistants, et contrevient à la direction architecturale du projet.

### 4. Structuration HTML & CSS des options (compatibilité navigateurs)

**Choix retenu :** rendre les options du `<select name="type">` via un partiel ou un bloc dédié utilisant :
- `<optgroup label="En stock">` (uniquement si `in_stock` est non vide) avec libellé `Nom (X restant(s))`.
- `<optgroup label="Épuisés">` (uniquement si `depleted` est non vide) avec libellé explicite (`Nom (épuisé)` si `0`, ou `Nom (épuisé : -1)` si négatif), classe CSS `.pellet-option-depleted` (`color: #6c757d;`), **sans** attribut `disabled`.

**Raison :** les menus `<select>` natifs de Safari (macOS/iOS) ignorent souvent la propriété CSS `color` sur `<option>`. L'association `<optgroup>` + libellé explicite + classe CSS grisée garantit une distinction visuelle claire sur tous les navigateurs tout en maintenant la sélection possible.

### 5. Compatibilité bases de données, migrations et infrastructure

- **PostgreSQL 15 & SQLite** : les requêtes ORM utilisées (`order_by("-date", "-id").values_list("type_id", flat=True).first()`, `PelletType.objects.all()`) produisent du SQL ANSI standard strictement identique sur les deux moteurs.
- **Migrations (`startContaineur.sh`)** : aucune modification de `pellet_mgmt_app/models.py` → aucune migration générée ni nécessaire ; vérification via `python manage.py makemigrations --check --dry-run`.
- **Infrastructure & configuration** : aucune modification requise de `Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env` ou `test.env`.

### Clean Code & Clean Architecture

- **Organisation cible des fichiers/modules** :
  - `pellet_mgmt_app/services/historique.py` : règles métier pures de l'historique (pagination existante + résolution du lot par défaut + construction des options groupées).
  - `pellet_mgmt_app/forms.py` : formulaires de validation (`HistoriquePaginationForm` existant + `ConsomationCreateForm`).
  - `pellet_mgmt_app/views/historique.py` : contrôleur HTTP mince orchestrant validation, création, pagination et assemblage du contexte.
  - `pellet_mgmt_app/templates/partials/_consommation_form.html` (inclus depuis `pellet_mgmt_app/templates/historique.html`) : présentation isolée du formulaire de consommation, avec libellés français et alertes d'erreur Bootstrap.
  - `pellet_mgmt_app/static/pellet_mgmt_app/css/style.css` : style dédié `.pellet-option-depleted` (aucun style inline dans les templates).
  - `pellet_mgmt_app/tests/test_historique.py` : tests unitaires de service, tests du formulaire et tests d'intégration de la vue/template, regroupés par classe de responsabilité.
- **Frontières entre couches** :
  - *Domaine / Service* (`services/historique.py`) : aucune dépendance à `HttpRequest`, `QueryDict` ou au rendu HTML ; manipule des structures Python typées (`dataclass` ou dictionnaires typés) et des requêtes ORM ciblées.
  - *Validation d'entrée* (`forms.py`) : responsabilité unique de validation/typage des données POST.
  - *Contrôleur* (`views/historique.py`) : aucune logique métier de cascade/tri ni calcul de date locale en dur ; délègue aux services et au formulaire.
  - *Présentation* (`templates/` et `style.css`) : rendu déclaratif sans calcul métier ni CSS inline.
- **Granularité visée** :
  - Chaque fonction/méthode applicative créée ou modifiée reste sous **25 lignes**, avec une responsabilité unique et une imbrication faible (extraction de petits helpers dédiés : `_get_last_consumed_type_id`, `_format_option_label`, `resolve_default_pellet_type_id`, `build_pellet_type_selector_groups`).
- **Filet de sécurité (tests de caractérisation)** :
  - Avant de refactorer la soumission POST de `views/historique.py` vers `ConsomationCreateForm`, vérifier/compléter les tests de caractérisation existants dans `tests/test_historique.py` (GET initial, POST normal, POST perte, rejet CSRF 403, conservation de `page_size`).

## Risks / Trade-offs

- **[Rendu natif `<option>` sur Safari macOS/iOS]** → Certains navigateurs ignorent `color` sur `<option>` ; mitigé par la séparation en `<optgroup label="Épuisés">` et le libellé explicite `(épuisé)` en complément de la classe CSS `.pellet-option-depleted`.
- **[Soumission POST invalide sur le formulaire existant]** → Passer d'une exception non gérée (HTTP 500) à une validation Django retournant HTTP 200 avec message d'erreur améliore la robustesse sans casser aucun scénario existant (les tests existants soumettent des données valides ou sans CSRF).
- **[Pluralisation / libellés de stock dans les options]** → Utiliser un helper Python dédié (`1 restant` vs `2 restants`, `épuisé` vs `épuisé : -2`) afin d'éviter toute logique conditionnelle verbeuse dans le template Django.

## Migration Plan

Aucune migration de base de données ni action manuelle de déploiement requise. Le changement se déploie normalement via le pipeline Jenkins existant (tests SQLite -> build Docker -> déploiement sur PostgreSQL 15). Un rollback revient simplement à l'image Docker précédente sans impact sur les données.
