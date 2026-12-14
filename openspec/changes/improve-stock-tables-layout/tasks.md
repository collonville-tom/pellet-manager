# Tasks

## 1. Tests de caractérisation

- [x] 1.1 Ajouter dans `pellet_mgmt_app/tests/test_stock.py` des tests de caractérisation couvrant le rendu initial de `/pellet_mgmt_app/stock/` et `/pellet_mgmt_app/historique/` (catalogue vide, catalogue peuplé, champs requis du formulaire POST d'ajout de sac) et vérifier qu'ils passent sur le code existant via `python manage.py test pellet_mgmt_app.tests.test_stock`.

## 2. Styles statiques mutualisés

- [x] 2.1 Enrichir `pellet_mgmt_app/static/pellet_mgmt_app/css/style.css` avec les classes utilitaires légères pour les tableaux épurés (`.pellet-table`, `.pellet-num` avec `font-variant-numeric: tabular-nums`, style sobre des en-têtes) et vérifier par inspection que la feuille reste concise et cohérente avec `#f8f9fa` / Bootstrap 5.3.

## 3. Tableau partagé « Stock de granulés »

- [x] 3.1 Créer le partiel `pellet_mgmt_app/templates/partials/_stock_summary.html` (carte sobre `card shadow-sm mb-4`, conteneur `table-responsive`, structure `<thead>`/`<tbody>`, en-têtes français corrigés, alignement numérique, badge d'état sur la quantité restante positif vs `<= 0`, atténuation des pertes nulles et message d'état vide) puis faire déléguer `pellet_mgmt_app/templates/calculateStock.html` vers ce partiel sans modifier `historique.html`.
- [x] 3.2 Mettre à jour et compléter les tests de `pellet_mgmt_app/tests/test_stock.py` pour vérifier le rendu du tableau « Stock de granulés » sur `/stock/` et `/historique/` (en-têtes français, compteurs calculés, badge de stock positif / épuisé / négatif, conteneur responsive et état vide) et valider via `python manage.py test pellet_mgmt_app.tests.test_stock pellet_mgmt_app.tests.test_historique`.

## 4. Tableau « Types de granulés » et mise en page de `/stock/`

- [x] 4.1 Créer les partiels `pellet_mgmt_app/templates/partials/_pellet_types_table.html` (carte sobre, tableau responsive, en-têtes français corrigés, prix avec « € », poids avec « kg », date formatée et état vide explicite) et `pellet_mgmt_app/templates/partials/_pellet_type_form.html` (formulaire responsive dans une carte sobre conservant `{% csrf_token %}` et tous les champs POST `nom`, `prix`, `date`, `poid`, `stock` requis), puis recomposer `pellet_mgmt_app/templates/stock.html` avec son en-tête de page harmonisé.
- [x] 4.2 Ajouter dans `pellet_mgmt_app/tests/test_stock.py` les assertions couvrant le tableau « Types de granulés » (en-têtes corrigés, unités `€` et `kg`, structure `<thead>`/`<tbody>`, état vide) ainsi que la soumission POST valide et le rejet CSRF (HTTP 403), puis vérifier via `python manage.py test pellet_mgmt_app.tests.test_stock`.

## 5. Passe Clean Code & Clean Architecture

- [x] 5.1 Auditer l'ensemble du diff (taille des partiels HTML et des méthodes de test < 25 lignes, absence de styles/scripts inline dans les templates, absence de logique métier hors couche service, absence de duplication entre `/stock/` et `/historique/`), appliquer tout ajustement iso-fonctionnel nécessaire et revalider via `python manage.py test`.

## 6. Vérification finale

- [x] 6.1 Exécuter l'intégralité de la suite de tests (`python manage.py test`) et contrôler l'absence de migration pendante (`python manage.py makemigrations --check --dry-run`) pour confirmer zéro régression sur SQLite et la compatibilité avec le démarrage PostgreSQL/Docker.
