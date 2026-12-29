# Tasks

## 1. Filet de sécurité initial

- [ ] 1.1 Exécuter la suite de caractérisation existante (`python manage.py test pellet_mgmt_app.tests.test_stock --verbosity=0`) pour vérifier que le comportement nominal actuel (GET, POST PRG, persistance, CSRF) passe au vert avant modification.

## 2. Formulaire Django de validation (`PelletTypeCreateForm`)

- [ ] 2.1 Ajouter dans `pellet_mgmt_app/forms.py` les constantes de bornes (`PELLET_DECIMAL_MIN`, `PELLET_DECIMAL_MAX`, `PELLET_DEFAULT_WEIGHT`, `PELLET_STOCK_MIN`, `PELLET_STOCK_MAX`), le helper partagé `flatten_form_errors(form)` et la classe `PelletTypeCreateForm` (`nom`, `prix`, `date`, `poid`, `stock`) avec messages d'erreur en français et méthode `save() -> PelletType` ; vérifier par inspection que chaque méthode respecte le contrat de `design.md`.
- [ ] 2.2 Ajouter des tests unitaires sur `PelletTypeCreateForm` dans `pellet_mgmt_app/tests/test_stock.py` couvrant les cas valides (trim du nom, doublon de nom, date future, bornes `0.01`, `999.99`, `1`, `2147483647`) et invalides (champs manquants, nom vide/espaces/>100 car., prix/poids `<= 0` ou `> 999.99` ou `> 2` décimales ou non numériques, date invalide, stock `<= 0` ou décimal ou `> 2147483647`) et vérifier via `python manage.py test pellet_mgmt_app.tests.test_stock --verbosity=0`.

## 3. Intégration vue `/stock/` et template `_pellet_type_form.html`

- [ ] 3.1 Refactorer `pellet_mgmt_app/views/stock.py` pour valider les requêtes `POST` via `PelletTypeCreateForm` (PRG HTTP 302 + message flash sur succès, HTTP 200 avec erreurs et saisies conservées sur échec) et injecter en `GET` les valeurs par défaut (`date` locale du jour via `timezone.localdate()` et `poid="15"`), puis réutiliser `flatten_form_errors` dans `pellet_mgmt_app/views/historique.py` si pertinent ; vérifier via `python manage.py test pellet_mgmt_app.tests.test_stock pellet_mgmt_app.tests.test_historique --verbosity=0`.
- [ ] 3.2 Mettre à jour `pellet_mgmt_app/templates/partials/_pellet_type_form.html` pour afficher le bandeau d'erreurs `alert alert-danger` (aligné sur `_consommation_form.html`), lier les `value` de chaque champ (`nom`, `prix`, `date`, `poid`, `stock`) aux valeurs par défaut ou soumises, et ajouter les attributs HTML cohérents (`min`, `max`, `step`) sans script inline ; vérifier via les tests de vue.
- [ ] 3.3 Ajouter les tests d'intégration HTTP dans `pellet_mgmt_app/tests/test_stock.py` vérifiant le pré-remplissage GET (`date` du jour, `poid="15"`, attributs HTML `min`/`max`/`step`), le rejet HTTP 200 sans erreur 500 ni persistance sur POST invalide (prix/poids/stock nuls ou négatifs, champs vides/mal typés/hors bornes), l'affichage du bandeau d'erreurs en français et la conservation des saisies ; vérifier via `python manage.py test pellet_mgmt_app.tests.test_stock --verbosity=0`.

## 4. Passe Clean Code & Clean Architecture

- [ ] 4.1 Auditer le diff (taille des fonctions ≤ 25 lignes via AST/inspection, imbrication ≤ 3, séparation vue/formulaire/template, absence de duplication et de script inline, organisation des tests), refactorer si nécessaire, puis vérifier que toute la suite passe au vert (`python manage.py test --verbosity=0`).

## 5. Vérification finale

- [ ] 5.1 Exécuter la suite complète de tests Django (`python manage.py test --verbosity=0`) et vérifier l'absence de migration manquante (`python manage.py makemigrations --check --dry-run`) ainsi que la compatibilité sans modification de `Dockerfile`, `Jenkinsfile`, `.env` et `test.env`.
