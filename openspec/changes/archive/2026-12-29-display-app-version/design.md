# Design : Affichage du numéro de version dans le pied de page

## Context

Voir `proposal.md` (section *Why*) pour la motivation (ticket [#35](https://github.com/collonville-tom/pellet-manager/issues/35)).

État actuel observé dans le dépôt :
- Le fichier racine `VERSION` contient la version courante (`1.4.1`) et sert déjà de source unique de vérité à `Jenkinsfile` et au pipeline de déploiement Swarm.
- `Dockerfile` copie `pellet_mgmt_proj/`, `pellet_mgmt_app/`, `manage.py` et `startContaineur.sh` dans `/usr/src/pellet_mgmt_proj/`, mais ne copie pas `./VERSION`.
- `pellet_mgmt_app/templates/base.html` fournit la mise en page commune (navbar Bootstrap 5 + conteneur principal) sans pied de page (`<footer>`).
- Les vues `stock`, `historique` et `dashboard` étendent toutes `base.html`.

## Goals / Non-Goals

**Goals :**
- Lire le numéro de version depuis `BASE_DIR / "VERSION"` via un service dédié mis en cache en mémoire, avec repli gracieux sur `"inconnue"`.
- Injecter `app_version` automatiquement dans tous les templates via un context processor Django sans modifier aucune vue existante.
- Rendre un pied de page Bootstrap 5 discret, accessible et collé en bas de page (`<footer>`) via un partiel réutilisable inclus dans `base.html`.
- Embarquer `VERSION` dans l'image Docker via `Dockerfile`.

**Non-Goals :**
- Modifier la valeur contenue dans `VERSION` (décision utilisateur : conserver la version courante jusqu'au regroupement des prochaines fonctionnalités).
- Ajouter d'autres métadonnées (commit Git, date de build, lien externe).

## Decisions

### 1. Lecture isolée et mise en cache dans `pellet_mgmt_app/services/version.py`
- **Décision** : créer `pellet_mgmt_app/services/version.py` exposant :
  - `UNKNOWN_VERSION = "inconnue"` ;
  - `read_app_version(version_file: Path | None = None) -> str` qui lit le fichier UTF-8, appelle `.strip()`, et retourne `UNKNOWN_VERSION` sur `OSError` ou chaîne vide ;
  - `get_app_version() -> str` décoré avec `@lru_cache(maxsize=1)` qui délègue à `read_app_version(settings.BASE_DIR / "VERSION")`.
- **Rationale** : évite toute lecture disque répétitive sur chaque requête HTTP tout en permettant des tests unitaires déterministes (passage d'un chemin temporaire à `read_app_version` ou `get_app_version.cache_clear()`).
- **Alternative écartée** : lire `VERSION` directement dans `settings.py` en tant que constante globale. Écartée car plus difficile à tester proprement avec différents scénarios de fichier absent/vide et couplant la logique métier au module de configuration.

### 2. Exposition globale via un context processor Django
- **Décision** : créer `pellet_mgmt_app/context_processors.py` contenant `app_version(request: HttpRequest) -> dict[str, str]` retournant `{"app_version": get_app_version()}` et l'enregistrer dans `TEMPLATES[0]["OPTIONS"]["context_processors"]` dans `pellet_mgmt_proj/settings.py`.
- **Rationale** : zéro duplication dans les vues (`stock.py`, `historique.py`, `dashboard.py`) et garantie que tout futur écran héritant de `base.html` affichera automatiquement la version.
- **Alternative écartée** : passer `app_version` dans le dictionnaire de contexte de chaque vue. Écartée pour éviter la duplication et le risque d'oubli.

### 3. Pied de page discret et sticky-bottom dans `base.html` / `partials/_footer.html`
- **Décision** :
  - Créer `pellet_mgmt_app/templates/partials/_footer.html` rendant un `<footer class="mt-auto py-3 border-top bg-white text-muted small">` avec un conteneur affichant `Version {{ app_version }}` (ex. aligné sobrement au centre ou à droite, facile à repérer).
  - Passer `<body class="d-flex flex-column min-vh-100">` et `<main class="container mt-4 flex-grow-1">` dans `pellet_mgmt_app/templates/base.html`, puis inclure `{% include 'partials/_footer.html' %}` après `</main>`.
- **Rationale** : aucun CSS personnalisé complexe ni script inline ; le pied de page reste toujours en bas d'écran même sur une page courte (catalogue vide, tableau de bord vide) et lisible sur mobile.

### 4. Compatibilité PostgreSQL 15 / SQLite, migrations et infrastructure
- **Base de données & migrations** : aucun changement dans `pellet_mgmt_app/models.py`, aucune requête ORM ajoutée, aucune migration Django à créer ; compatibilité PostgreSQL 15 et SQLite strictement inchangée (`startContaineur.sh` non impacté).
- **`Dockerfile`** : ajouter `COPY ./VERSION /usr/src/pellet_mgmt_proj/VERSION` dans la section `# copy project` pour garantir la présence du fichier `VERSION` dans le conteneur de production.
- **Autres fichiers infra** : aucune modification nécessaire dans `Jenkinsfile`, `docker-compose.yml`, `.env` ni `test.env` (aucune nouvelle dépendance Python ni variable d'environnement).

### Clean Code & Clean Architecture

- **Organisation cible des fichiers** :
  - `pellet_mgmt_app/services/version.py` : couche service/domaine chargée de la résolution de version et de la gestion du repli.
  - `pellet_mgmt_app/context_processors.py` : adaptateur mince de couche présentation exposant le service aux templates.
  - `pellet_mgmt_app/templates/partials/_footer.html` + `pellet_mgmt_app/templates/base.html` : séparation du composant visuel de pied de page, sans logique ni script inline.
  - `pellet_mgmt_app/tests/test_version.py` : tests unitaires (service + repli) et tests d'intégration (rendu `<footer>` sur les 3 écrans + contrat `Dockerfile`).
- **Frontières entre couches** :
  - Les vues (`views/stock.py`, `views/historique.py`, `views/dashboard.py`) ne sont pas touchées et ne portent aucune logique de versionnement.
  - Le context processor reste strictement un passe-plat d'une ligne vers `get_app_version()`.
- **Seuils de granularité visés** :
  - Chaque fonction applicative reste **très courte (< 15 lignes, bien sous le seuil de 25 lignes)**, typée et mono-responsabilité.
- **Filet de sécurité (tests)** :
  - La navigation et le rendu global sont déjà couverts par `pellet_mgmt_app/tests/test_navigation.py` ; les tests dédiés dans `test_version.py` sécuriseront le service, le repli gracieux, les 3 écrans et le `Dockerfile`.

## Risks / Trade-offs

- **[Oubli de `COPY ./VERSION` dans `Dockerfile` lors de futurs refactors]** → Couvert par un test de contrat dans `test_version.py` vérifiant la présence de l'instruction `COPY ./VERSION` dans `Dockerfile`.
- **[Cache `lru_cache` persistant entre tests unitaires si `BASE_DIR` ou le fichier est patché]** → `read_app_version(path)` accepte un chemin explicite sans cache et les tests utilisant `get_app_version()` nettoient le cache (`cache_clear()`) en `setUp`/`tearDown`.
