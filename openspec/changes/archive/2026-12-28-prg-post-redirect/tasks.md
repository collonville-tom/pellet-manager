# Tasks

## 1. Bandeau de messages flash dans le gabarit de base

- [x] 1.1 Créer le partiel `pellet_mgmt_app/templates/partials/_messages.html` rendant les messages Django (`django.contrib.messages`) sous forme d'alertes Bootstrap 5 fermables (`alert-dismissible fade show`, bouton `aria-label="Fermer"`, correspondance `error` -> `alert-danger`).
- [x] 1.2 Inclure `partials/_messages.html` dans `pellet_mgmt_app/templates/base.html` en haut du conteneur principal avant `{% block content %}` sans script inline.

## 2. Pattern PRG et confirmation sur `/pellet_mgmt_app/historique/`

- [x] 2.1 Refactorer `pellet_mgmt_app/views/historique.py` pour distinguer `GET`, `POST` valide (sauvegarde, émission du message flash « Consommation enregistrée. » ou « Perte enregistrée. », redirection `HTTP 302` vers `/pellet_mgmt_app/historique/` avec `?page_size=<N>` uniquement si différent de `25`) et `POST` invalide (rendu `HTTP 200` direct avec erreurs et saisies conservées, sans message flash).
- [x] 2.2 Mettre à jour et compléter `pellet_mgmt_app/tests/test_historique.py` pour vérifier les redirections `302` (consommation normale, perte, lot épuisé, conservation de `page_size=50`, URL propre pour `page_size=25` ou invalide), l'affichage unique du bandeau de confirmation après `follow=True`, l'absence de doublon au rechargement `GET`, et le maintien du `200` sans redirection sur `POST` invalide ; vérifier via `python manage.py test pellet_mgmt_app.tests.test_historique`.

## 3. Pattern PRG et confirmation sur `/pellet_mgmt_app/stock/`

- [x] 3.1 Mettre à jour `pellet_mgmt_app/views/stock.py` pour émettre le message flash « Type de sac ajouté. » après création d'un `PelletType` en `POST` et retourner `redirect("stock")` (`HTTP 302`).
- [x] 3.2 Mettre à jour et compléter `pellet_mgmt_app/tests/test_stock.py` pour vérifier la redirection `302` vers `/pellet_mgmt_app/stock/`, la persistance complète et l'affichage du lot + bandeau fermable « Type de sac ajouté. » après `follow=True`, ainsi que la disparition du bandeau et l'absence de doublon au rechargement `GET` ; vérifier via `python manage.py test pellet_mgmt_app.tests.test_stock`.

## 4. Incrément de version

- [x] 4.1 Mettre à jour le fichier `VERSION` de `1.4.0` à `1.4.1`.

## 5. Passe Clean Code & Clean Architecture

- [x] 5.1 Auditer tous les fichiers créés ou modifiés (`git diff`) : contrôler que chaque fonction applicative reste sous ~25 lignes avec faible imbrication, que les vues restent minces (orchestration HTTP uniquement, sans logique métier ni SQL direct), qu'il n'existe aucun bloc dupliqué ni script inline dans les templates, puis ré-exécuter l'intégralité de la suite de tests.

## 6. Vérification finale

- [x] 6.1 Exécuter la suite complète (`python manage.py test`) et vérifier qu'aucune migration manquante n'existe (`python manage.py makemigrations --check --dry-run`).

## Workflow follow-up

- Après validation de l'implémentation, archiver le changement (`openspec archive`) afin de synchroniser les specs principales `consumption-tracking` et `pellet-catalog`.
