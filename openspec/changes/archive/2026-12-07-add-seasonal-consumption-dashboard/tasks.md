# Tasks

## 1. Service de calcul des séries saisonnières (moyenne glissante 7 jours)

- [x] 1.1 Créer `pellet_mgmt_app/services.py` avec la logique de découpage en saisons de chauffe (`01/09/N` → `31/08/(N+1)`), l'agrégation ORM en une requête (`Consomation.objects.filter(isPerte=False).values('date').annotate(total=Count('id'))`), l'axe calendaire commun de 366 jours (incluant le 29 février), le calcul de la moyenne glissante sur 7 jours (`[J-6 .. J] / 7`, arrondi à 2 décimales) avec troncature à `today` pour la saison en cours, et le calcul du total par saison ; vérifier l'import du module et la structure retournée.
- [x] 1.2 Ajouter les tests unitaires du service dans `pellet_mgmt_app/tests.py` couvrant le rattachement aux saisons (`31/08` vs `01/09`), l'exclusion des pertes (`isPerte=True`), la moyenne glissante sur 7 jours (dont la continuité fin août → début septembre), l'alignement des années bissextiles (`29/02` présent sur `2023-2024` et `None` sur `2024-2025`, `01/03` au même index), la troncature à `today` pour la saison courante et le cas sans consommation normale ; vérifier avec `python manage.py test pellet_mgmt_app.tests`.

## 2. Vue, route et interface Tableau de bord

- [x] 2.1 Ajouter la vue `dashboard` décorée par `@require_GET` dans `pellet_mgmt_app/views.py` et enregistrer la route `path('pellet_mgmt_app/dashboard/', views.dashboard, name='dashboard')` dans `pellet_mgmt_proj/urls.py` ; vérifier que `reverse('dashboard')` résout vers `/pellet_mgmt_app/dashboard/`.
- [x] 2.2 Mettre à jour `pellet_mgmt_app/templates/base.html` pour ajouter le lien de navigation « Tableau de bord » (`{% url 'dashboard' %}`) et un bloc optionnel `{% block extra_scripts %}{% endblock %}` ; vérifier que les pages existantes `stock` et `historique` rendent sans erreur.
- [x] 2.3 Créer `pellet_mgmt_app/templates/dashboard.html` affichant le graphique multi-courbes Chart.js (chargé via CDN dans `extra_scripts`, données injectées via `json_script`, `spanGaps: true`, ticks mensuels sur l'axe X, infobulles en `sacs/jour`), le tableau récapitulatif des totaux par saison, ainsi que le message d'état vide lorsqu'aucune consommation normale n'existe ; vérifier le rendu HTML dans les tests de vue.
- [x] 2.4 Ajouter les tests de vue dans `pellet_mgmt_app/tests.py` vérifiant l'accès GET 200 avec données (présence du script JSON, des saisons et de leurs totaux, exclusion des pertes), l'état vide (base vide ou uniquement des pertes), le lien de navigation « Tableau de bord » sur les pages existantes et le rejet HTTP 405 sur POST `/pellet_mgmt_app/dashboard/` ; vérifier avec `python manage.py test pellet_mgmt_app.tests`.

## 3. Vérification d'intégration

- [x] 3.1 Exécuter la suite complète `python manage.py test` et vérifier que tous les tests existants et nouveaux passent en mode SQLite (`test.env`).
- [x] 3.2 Vérifier qu'aucune migration n'est nécessaire (`python manage.py makemigrations --check --dry-run`) et qu'aucun fichier d'infrastructure (`Dockerfile`, `Jenkinsfile`, `test.env`) ne nécessite d'ajustement.

## 4. Lissage graphique et contrôle de visibilité par saison

- [x] 4.1 Mettre à jour `pellet_mgmt_app/templates/dashboard.html` pour appliquer le lissage graphique anti-escalier côté rendu (passe de lissage centrée sur 7 jours sur les points non-nuls + `cubicInterpolationMode: 'monotone'` et `tension: 0.4` dans Chart.js, tout en affichant la moyenne glissante 7 jours exacte dans l'infobulle) ; vérifier la structure du script généré dans le rendu HTML.
- [x] 4.2 Ajouter dans `pellet_mgmt_app/templates/dashboard.html` une colonne « Afficher » avec un interrupteur Bootstrap (`.season-toggle`, coché par défaut, lié par `data-season-index`) sur chaque ligne du tableau « Synthèse par saison de chauffe » et synchroniser de façon bidirectionnelle son état avec la visibilité des courbes et la légende Chart.js ; vérifier la présence des contrôles dans le rendu HTML.
- [x] 4.3 Compléter les tests de vue dans `pellet_mgmt_app/tests.py` pour vérifier la présence des interrupteurs d'affichage par saison (cochés par défaut, indexés par saison) et de la configuration de lissage dans `dashboard.html`, puis exécuter la suite complète `python manage.py test`.

## Workflow follow-up

- Vérifier visuellement le rendu du graphique en local (`./rebuild.sh` ou `python manage.py runserver`) avec des données sur plusieurs saisons.
- Archiver le changement (`openspec archive`) une fois l'implémentation validée.
- Incrémenter `VERSION` (`1.1.0` → `1.2.0`) avant le merge `develop` → `main` pour la release Jenkins.
