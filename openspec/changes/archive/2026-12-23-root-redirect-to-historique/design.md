# Design : Redirection des URLs racines vers la page Historique

## Context

Voir `proposal.md` pour la motivation et le périmètre fonctionnel.

Actuellement :
- `pellet_mgmt_proj/urls.py` ne déclare que `admin/`, `pellet_mgmt_app/stock/`, `pellet_mgmt_app/historique/` et `pellet_mgmt_app/dashboard/`. Les requêtes sur `/` et `/pellet_mgmt_app/` aboutissent à une erreur HTTP 404.
- `pellet_mgmt_app/templates/base.html` affiche `<a class="navbar-brand" href="#">Gestionnaire de Pellets</a>`, rendant le clic sur le titre inopérant.

## Goals / Non-Goals

**Goals :**
- Rediriger `/` et `/pellet_mgmt_app/` vers la route nommée `historique` (`/pellet_mgmt_app/historique/`) en HTTP 302.
- Utiliser une résolution par nom de route (`pattern_name="historique"` et `{% url 'home' %}`) pour éviter toute URL codée en dur.
- Maintenir le comportement HTTP 404 standard sur toute URL inconnue.

**Non-Goals :**
- Déplacer ou renommer les URLs existantes (`/pellet_mgmt_app/...`).
- Introduire une vue personnalisée ou une logique de session/préférence pour choisir la page d'accueil.

## Decisions

### 1. Redirection HTTP 302 via `RedirectView.as_view(pattern_name="historique", permanent=False)`

**Choix retenu :** déclarer deux routes explicites dans `pellet_mgmt_proj/urls.py` :
- `path("", RedirectView.as_view(pattern_name="historique", permanent=False), name="home")`
- `path("pellet_mgmt_app/", RedirectView.as_view(pattern_name="historique", permanent=False), name="app_home")`

**Raison :**
- `RedirectView` est une vue générique intégrée à Django (`django.views.generic.RedirectView`), sans aucune vue métier à maintenir.
- `pattern_name="historique"` résout dynamiquement la cible via le reverse routing Django.
- `permanent=False` émet un code HTTP 302 (redirection temporaire), évitant la mise en cache agressive HTTP 301 côté navigateur si la page par défaut venait à changer plus tard (ex. vers le tableau de bord).
- `query_string` reste à `False` (valeur par défaut), sans propager de paramètres arbitraires non attendus.

**Alternatives écartées :**
- *HTTP 301 (`permanent=True`)* : risque de cache navigateur persistant si la cible par défaut évolue.
- *Servir directement `views.historique` sur `/` sans redirection* : dupliquerait l'URL canonique de l'historique et risquerait de casser les formulaires/liens relatifs ou le référencement interne.
- *Redirection catch-all (`re_path(r".*", ...)`) *: masquerait les vraies erreurs 404 (y compris fichiers statiques ou URLs mal saisies).

### 2. Lien du titre dans `base.html`

**Choix retenu :** remplacer `href="#"` par `href="{% url 'home' %}"` dans `pellet_mgmt_app/templates/base.html`.

**Raison :** exploite le nom de route `home` (qui résout vers `/`), évite les URLs codées en dur dans les templates et reste automatiquement cohérent si la cible de redirection de `home` change un jour.

### 3. Compatibilité bases de données, migrations et infrastructure

- **PostgreSQL 15 & SQLite** : aucun accès base de données introduit par le routage ; comportement strictement identique sur les deux moteurs.
- **Migrations (`startContaineur.sh`)** : aucune modification de modèle → aucune migration générée ni requise (`python manage.py makemigrations --check --dry-run` inchangé).
- **Infrastructure & configuration** : aucune modification nécessaire de `Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env` ou `test.env`.

### Clean Code & Clean Architecture

- **Organisation cible des fichiers/modules** :
  - `pellet_mgmt_proj/urls.py` : déclaration centralisée des routes racines (`home`, `app_home`) via `RedirectView`, sans logique métier.
  - `pellet_mgmt_app/templates/base.html` : lien `navbar-brand` relié via `{% url 'home' %}`.
  - `pellet_mgmt_app/tests/test_navigation.py` : fichier de tests dédié au domaine de navigation/routage racine (isolé des tests de stock, d'historique et de tableau de bord).
- **Frontières entre couches** :
  - Le routage HTTP reste strictement dans `urls.py` ; aucune couche service, modèle ou formulaire n'est couplée à cette redirection.
  - La présentation (`base.html`) référence uniquement le nom de route `home`.
- **Granularité visée** :
  - Toutes les fonctions/méthodes de test restent courtes (< 25 lignes) et mono-responsabilité ; aucune fonction applicative supplémentaire n'est nécessaire grâce à `RedirectView`.
- **Filet de sécurité (tests de caractérisation)** :
  - Le routage des pages existantes (`/stock/`, `/historique/`, `/dashboard/`) est déjà couvert par les suites existantes ; le nouveau fichier `test_navigation.py` ajoute une couverture dédiée aux redirections racines, au 404 sur routes inconnues et au lien de navigation.

## Risks / Trade-offs

- **[Interaction avec `django-debug-toolbar` en mode `DEBUG=True`]** → `debug_toolbar` est préfixé sous `__debug__/` et concaténé avant `urlpatterns` dans `urls.py`, sans aucun conflit avec `""` ou `"pellet_mgmt_app/"`.
- **[Accès sans slash final `/pellet_mgmt_app`]** → `CommonMiddleware` (`APPEND_SLASH = True` par défaut dans Django) redirige automatiquement `/pellet_mgmt_app` vers `/pellet_mgmt_app/`, qui redirige ensuite vers `/pellet_mgmt_app/historique/`.

## Migration Plan

Aucune migration de base de données ni action manuelle de déploiement requise. Déploiement et rollback standard via le pipeline Jenkins et l'image Docker.
