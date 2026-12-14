# Design

## Context

Voir `proposal.md` pour la motivation et `specs/consumption-dashboard/spec.md` pour le contrat comportemental.

Aujourd'hui, l'application repose sur un modèle unique de suivi (`Consomation` avec `date: DateField` et `isPerte: BooleanField`), deux vues fonctionnelles (`stock`, `historique`) sans couche service dédiée, et des templates Django utilisant Bootstrap 5.3 via CDN sans chaîne de build JS/Node. L'exécution en production utilise PostgreSQL 15 tandis que les tests (`python manage.py test`) basculent automatiquement sur SQLite.

## Goals / Non-Goals

**Goals:**
- Introduire une couche service dédiée (`pellet_mgmt_app/services.py`) réalisant l'agrégation en une seule requête ORM compatible PostgreSQL 15 et SQLite, puis le calcul de la moyenne glissante sur 7 jours en Python pur.
- Superposer fidèlement les saisons de chauffe (1er septembre → 31 août) sur un axe commun sans décalage calendaire les années bissextiles.
- Rendre un graphique interactif côté client via Chart.js (CDN) avec injection sécurisée des données via le filtre Django `json_script`.
- Maintenir une empreinte d'infrastructure inchangée (aucune migration, aucune dépendance Python, aucune nouvelle variable d'environnement).

**Non-Goals:**
- Ne pas introduire d'API JSON REST séparée ni de pipeline de bundling frontend (Vite/Webpack).
- Ne pas refactorer `StockView` ni les vues `stock`/`historique` dans ce changement.
- Ne pas ajouter d'index ou de table matérialisée tant que le volume personnel reste faible (quelques centaines de sacs par saison).

## Decisions

### 1. Requête ORM agrégée + calcul glissant en Python pur (`pellet_mgmt_app/services.py`)
- **Choix** : Exécuter une seule requête ORM `Consomation.objects.filter(isPerte=False).values('date').annotate(total=Count('id'))` retournant un dictionnaire `{date: int}`, puis calculer les saisons et la moyenne glissante sur 7 jours en Python pur (fenêtre glissante en complexité linéaire `O(366)` par saison).
- **Pourquoi** :
  - 100 % identique et compatible entre **PostgreSQL 15** et **SQLite** (évite les fonctions SQL spécifiques comme `generate_series`, `WINDOW` ou `DATE_TRUNC`).
  - Évite tout problème N+1 et rend le calcul directement testable unitairement en passant une date de référence `today` (sans dépendre de l'horloge système dans les tests).
- **Alternatives considérées** :
  - *Window function SQL (`OVER (ORDER BY date RANGE BETWEEN INTERVAL '6 days' PRECEDING AND CURRENT ROW)`)* : syntaxe non portable vers SQLite (qui ne supporte pas `INTERVAL` sur des `DATE` de la même manière et ne génère pas les jours à zéro sans `generate_series`).
  - *Calcul directement dans la vue* : écarté pour respecter la séparation logique métier / présentation.

### 2. Axe calendaire commun sur 366 jours (incluant le 29 février)
- **Choix** : Définir un axe X fixe de 366 positions correspondant aux couples `(mois, jour)` du `01/09` au `31/08` d'une année de référence bissextile (ex. `2023-09-01` → `2024-08-31`), avec des libellés français lisibles (`"01 sept."`, `"02 sept."`, ..., `"29 févr."`, ..., `"31 août"`).
  - Pour une saison non bissextile, l'entrée correspondant au `29/02` vaut `None` (`null` en JSON).
  - Côté Chart.js, l'option `spanGaps: true` est activée uniquement pour combler le point `29/02` d'une saison non bissextile — ou, pour éviter de relier artificiellement des valeurs futures, les points postérieurs à `today` sur la saison en cours sont également `null` en fin de série (Chart.js ne trace rien après le dernier point non-nul même avec `spanGaps: true`).
- **Pourquoi** : Garantit un alignement exact au jour près avant et après février entre saisons bissextiles (`2023-2024`) et non bissextiles (`2024-2025`), sans perdre les données du 29 février.
- **Alternative considérée** : Ignorer le 29 février (365 jours) → perte silencieuse d'un jour de consommation les années bissextiles.

### 3. Définition de la saison et fenêtre glissante aux bornes
- **Choix** :
  - Une date `d` appartient à la saison `(d.year, d.year + 1)` si `d.month >= 9`, sinon à `(d.year - 1, d.year)`. Libellé : `f"{start_year}-{end_year}"`.
  - Seules les saisons ayant au moins une consommation normale (`isPerte=False`) dans `[01/09/N .. 31/08/(N+1)]` sont affichées, triées chronologiquement.
  - Pour chaque jour valide `d` de la saison (jusqu'à `min(end_date, today)` où `today = timezone.localdate()` en `Europe/Paris`), la moyenne glissante vaut `round(sum(counts.get(d - timedelta(days=k), 0) for k in range(7)) / 7, 2)`. Les consommations de fin août (`26/08`..`31/08`) présentes dans le dictionnaire global `counts` participent naturellement à la fenêtre glissante des 1er–6 septembre.
  - Le total affiché par saison reste strictement la somme des consommations normales dont la date appartient à `[01/09/N .. 31/08/(N+1)]`.
- **Pourquoi** : Formule mathématique exacte, continue aux transitions de saison, sans effet de bord artificiel au 1er septembre ni ligne plate dans le futur pour la saison courante.

### 4. Rendu graphique via Chart.js (CDN) + `json_script` et vue `@require_GET`
- **Choix** :
  - Vue `dashboard(request)` décorée avec `@require_GET` (renvoie automatiquement HTTP 405 sur POST/PUT/DELETE) montée sur `path('pellet_mgmt_app/dashboard/', views.dashboard, name='dashboard')`.
  - Template `pellet_mgmt_app/templates/dashboard.html` étendant `base.html`, injectant les données via `{{ chart_data|json_script:"seasonal-consumption-data" }}` et chargeant Chart.js 4.x depuis jsDelivr CDN (cohérent avec Bootstrap 5.3.2 dans `base.html`).
  - Palette fixe de couleurs contrastées (cyclée par index de saison) et info-bulle affichant la date (ex. `15 janv.`), la saison et la valeur exacte de la moyenne glissante sur 7 jours en `sacs/jour`.
  - **Lissage graphique anti-escalier** : une moyenne glissante simple sur des entiers `0/1` crée des plateaux discrets (multiples de `1/7`). Côté rendu (`dashboard.html`), chaque courbe applique une passe de lissage centrée sur 7 jours sur les points non-nuls (sans déphasage temporel, tout en conservant les `null` pour le `29/02` non bissextile et après `today`), combinée à `cubicInterpolationMode: 'monotone'` et `tension: 0.4` dans Chart.js. Les données brutes de la moyenne glissante 7 jours sont conservées sur le dataset pour rester affichées avec exactitude dans les infobulles au survol.
  - **Contrôle de visibilité par saison dans le tableau de synthèse** : ajout d'une colonne « Afficher » contenant un interrupteur Bootstrap (`form-check form-switch`, classe `.season-toggle`, `data-season-index`, coché par défaut) sur chaque ligne de `seasons_summary`. Un écouteur `change` pilote `chart.setDatasetVisibility(index, checked); chart.update();` et un callback `plugins.legend.onClick` met à jour l'état du switch correspondant lors d'un clic sur la légende Chart.js (synchronisation bidirectionnelle).
  - Ajout d'un bloc optionnel `{% block extra_scripts %}` dans `base.html` afin de ne charger Chart.js que sur la page Tableau de bord.
- **Alternatives considérées** :
  - *Rendu SVG serveur (matplotlib/pygal)* : ajouterait des dépendances Python lourdes à synchroniser dans `Dockerfile` et `Jenkinsfile`, sans interactivité (infobulles, masquage de saison au clic sur la légende).
  - *Fichier Chart.js vendored en statique* : envisageable ultérieurement si un fonctionnement 100 % hors-ligne est requis, mais incohérent avec Bootstrap déjà chargé via CDN.

### 5. Impact infrastructure, migrations et configuration
- **Modèles & migrations** : aucune modification de `pellet_mgmt_app/models.py` → aucune migration générée, compatibilité totale avec `startContaineur.sh` et les données PostgreSQL existantes.
- **`Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env`, `test.env`** : aucune mise à jour nécessaire (aucune dépendance Python ni variable d'environnement ajoutée).

## Risks / Trade-offs

- **[Dépendance CDN Chart.js] →** Si le poste client n'a pas accès à Internet, le canvas du graphique ne se rendra pas ; le tableau récapitulatif des totaux par saison reste toutefois rendu côté serveur en HTML/Bootstrap. (Mitigation future si besoin : héberger `chart.umd.min.js` dans `pellet_mgmt_app/static/`.)
- **[Données futures saisies par erreur] →** Si un utilisateur saisit manuellement une consommation datée dans le futur sur la saison en cours, la troncature à `today` masque les points futurs sur la courbe mais le total de la saison inclut cette consommation. → Acceptable pour ce périmètre ; une validation de date sur le formulaire d'historique relève d'un changement séparé.
- **[Densité de l'axe X (366 points)] →** Afficher 366 libellés en abscisse serait illisible. → Configurer les ticks Chart.js pour n'afficher que les repères de début de mois (`Sept.`, `Oct.`, ..., `Août`) tout en conservant les 366 points détaillés dans les infobulles au survol.

## Migration Plan

Aucune migration de base de données ni changement d'environnement. Le déploiement suit le flux habituel : fusion vers `develop`, validation CI Jenkins (`python manage.py test` + build image Docker), incrément de `VERSION` (`1.1.0` → `1.2.0`) puis merge vers `main`. Rollback trivial par redéploiement de l'image `1.1.0`.
