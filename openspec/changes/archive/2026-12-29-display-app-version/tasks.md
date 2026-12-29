# Tasks

## 1. Service de lecture de version et context processor

- [x] 1.1 Créer `pellet_mgmt_app/services/version.py` exposant `UNKNOWN_VERSION = "inconnue"`, `read_app_version(version_file: Path | None = None) -> str` (nettoyage des espaces/retours ligne, repli gracieux sur `"inconnue"` si absent, vide ou illisible) et `get_app_version() -> str` mis en cache via `@lru_cache(maxsize=1)`.
- [x] 1.2 Créer `pellet_mgmt_app/context_processors.py` (`app_version(request)`) et l'enregistrer dans `TEMPLATES[0]["OPTIONS"]["context_processors"]` dans `pellet_mgmt_proj/settings.py`.
- [x] 1.3 Ajouter les tests unitaires du service et du context processor dans `pellet_mgmt_app/tests/test_version.py` (nominal, espaces/CRLF, fichier absent, fichier vide) et vérifier via `python manage.py test pellet_mgmt_app.tests.test_version`.

## 2. Pied de page commun dans l'IHM et packaging Docker

- [x] 2.1 Créer le partiel `pellet_mgmt_app/templates/partials/_footer.html` affichant `Version {{ app_version }}` dans un `<footer>` Bootstrap 5 discret, et l'intégrer dans `pellet_mgmt_app/templates/base.html` avec une mise en page flex verticale (`d-flex flex-column min-vh-100` sur `<body>`, `<main class="container mt-4 flex-grow-1">`) sans script inline.
- [x] 2.2 Ajouter `COPY ./VERSION /usr/src/pellet_mgmt_proj/VERSION` dans `Dockerfile` sans modifier la valeur actuelle de `VERSION`.
- [x] 2.3 Compléter `pellet_mgmt_app/tests/test_version.py` pour vérifier le rendu de `<footer>` et `Version <numéro>` sur `/pellet_mgmt_app/stock/`, `/pellet_mgmt_app/historique/` et `/pellet_mgmt_app/dashboard/`, le rendu du repli `Version inconnue`, ainsi que la présence de `COPY ./VERSION` dans `Dockerfile` ; vérifier via `python manage.py test pellet_mgmt_app.tests.test_version`.

## 3. Passe Clean Code & Clean Architecture

- [x] 3.1 Auditer tous les fichiers créés ou modifiés (`git diff`) : contrôler que chaque fonction applicative reste sous ~25 lignes avec faible imbrication, que les vues restent intouchées et découplées de la lecture de version, qu'il n'existe aucun script inline ni duplication dans les templates, puis ré-exécuter l'intégralité de la suite de tests.

## 4. Vérification finale

- [x] 4.1 Exécuter la suite complète (`python manage.py test`) et vérifier qu'aucune migration manquante n'existe (`python manage.py makemigrations --check --dry-run`).

## Workflow follow-up

- Après validation de l'implémentation, archiver le changement (`openspec archive`) afin de créer la spec principale `app-version-display`.
