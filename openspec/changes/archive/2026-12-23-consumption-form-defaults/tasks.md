# Tasks

## 1. Filet de sécurité (tests de caractérisation)

- [x] 1.1 Vérifier et compléter dans `pellet_mgmt_app/tests/test_historique.py` les tests de caractérisation du comportement existant de `/pellet_mgmt_app/historique/` (affichage GET du formulaire avec jeton CSRF, enregistrement POST normal et perte, rejet CSRF HTTP 403, conservation de `page_size`) et confirmer qu'ils passent via `python manage.py test pellet_mgmt_app.tests.test_historique` avant toute modification du code applicatif.

## 2. Service de valeurs par défaut et regroupement des lots

- [x] 2.1 Implémenter dans `pellet_mgmt_app/services/historique.py` la résolution du dernier type consommé (tri `("-date", "-id")`), la cascade déterministe de pré-sélection (`resolve_default_pellet_type_id` : dernier consommé si stock > 0, sinon plus ancien achat en stock FIFO départagé par `id`, sinon dernier consommé ou dernier lot du catalogue) et la construction des groupes d'options (`En stock` trié FIFO, puis `Épuisés` sélectionnables avec libellés explicites).
- [x] 2.2 Ajouter les tests unitaires dédiés dans `pellet_mgmt_app/tests/test_historique.py` couvrant tous les cas de la cascade (dernier consommé en stock, bascule FIFO après épuisement, historique vide, tous lots épuisés avec/sans historique, catalogue vide, ordre et libellés des groupes) et vérifier leur exécution via `python manage.py test pellet_mgmt_app.tests.test_historique`.

## 3. Formulaire Django de saisie de consommation

- [x] 3.1 Ajouter `ConsomationCreateForm` dans `pellet_mgmt_app/forms.py` pour valider `type` (`ModelChoiceField` sur tous les `PelletType`, y compris épuisés), `date` (`DateField` requis) et `isPerte` (`BooleanField` optionnel), avec des messages d'erreur en français.
- [x] 3.2 Ajouter les tests unitaires de `ConsomationCreateForm` dans `pellet_mgmt_app/tests/test_historique.py` (soumission normale, perte, lot épuisé autorisé, date absente/invalide, type absent/inexistant) et vérifier via `python manage.py test pellet_mgmt_app.tests.test_historique`.

## 4. Vue, template et styles du formulaire d'historique

- [x] 4.1 Mettre à jour `pellet_mgmt_app/views/historique.py` pour déléguer la validation POST à `ConsomationCreateForm`, calculer la date par défaut locale via `timezone.localdate()`, recalculer la synthèse de stock et la configuration du sélecteur après un POST réussi (bascule immédiate si un lot tombe à 0), et conserver les valeurs saisies avec les erreurs en cas de POST invalide.
- [x] 4.2 Extraire le formulaire dans le partiel `pellet_mgmt_app/templates/partials/_consommation_form.html` (inclus depuis `pellet_mgmt_app/templates/historique.html`) avec libellé de date en français, date pré-remplie (`YYYY-MM-DD`), `<optgroup label="En stock">` / `<optgroup label="Épuisés">` (uniquement si non vides), options épuisées sélectionnables portant la classe CSS dédiée (`.pellet-option-depleted` dans `pellet_mgmt_app/static/pellet_mgmt_app/css/style.css`) et affichage des erreurs de validation.
- [x] 4.3 Ajouter les tests d'intégration vue/template dans `pellet_mgmt_app/tests/test_historique.py` couvrant : pré-remplissage de la date locale en GET et réinitialisation après POST d'une date passée, pré-sélection du type de sac et bascule immédiate après consommation du dernier sac d'un lot, rendu des `<optgroup>` et classe grisée sans `disabled`, soumission valide sur lot épuisé (stock passant à `-1`), et rejet gracieux des POST invalides (date ou type manquant/invalide) ; vérifier via `python manage.py test pellet_mgmt_app.tests.test_historique`.

## 5. Passe Clean Code & Clean Architecture

- [x] 5.1 Passer en revue l'ensemble du diff (fichiers créés et modifiés), vérifier que toutes les fonctions/méthodes applicatives restent courtes (< 25 lignes), que la séparation des couches est respectée (aucune logique métier dans la vue ou le template, aucun style inline), éliminer toute duplication résiduelle et ré-exécuter l'intégralité de la suite de tests (`python manage.py test`).

## 6. Vérification finale

- [x] 6.1 Exécuter la suite complète `python manage.py test` (SQLite via `test.env`) et `python manage.py makemigrations --check --dry-run` pour confirmer zéro régression et aucune migration requise (compatibilité PostgreSQL 15 / SQLite et `startContaineur.sh`).
