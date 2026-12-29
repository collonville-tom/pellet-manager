# Design : Mise en évidence des courbes de la saison de chauffe en cours

## Context

Voir `proposal.md` (section *Why*) pour la motivation fonctionnelle (ticket [#32](https://github.com/collonville-tom/pellet-manager/issues/32)).

État actuel observé dans le code :
- `pellet_mgmt_app/services/dashboard.py` calcule les séries saisonnières à partir de `ctx.reference_today` et de `get_heating_season(...)` (du 1er septembre au 31 août), et produit trois listes alignées : `datasets`, `weather_datasets` et `seasons_summary`.
- `pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js` construit les datasets Chart.js via `buildLineDatasets(rawSeriesList, halfWindow, tension)` (partagé entre le graphique de consommation et le graphique des températures) avec un style uniforme : `borderColor: series.color`, `backgroundColor: series.color`, `borderWidth: 2`, sans propriété `order`.
- `pellet_mgmt_app/templates/partials/_season_summary.html` affiche la pastille de couleur et `{{ season.label }}` sans marquer la saison courante.

## Goals / Non-Goals

**Goals :**
- Identifier la saison de chauffe courante côté serveur (`season == get_heating_season(ctx.reference_today)`) et propager `is_current` dans `datasets`, `weather_datasets` et `seasons_summary`.
- Différencier les courbes côté client dans `dashboard.js` en **traits pleins continus** (aucun `borderDash`) dès qu'une série `is_current === true` est présente :
  - Saison en cours : `borderWidth: 3.5`, opacité `1` (`series.color`), `order: 0` (premier plan dans Chart.js).
  - Saisons passées : `borderWidth: 1.75`, opacité `0.35` (`hexToRgba(series.color, 0.35)`), `order: 1` (arrière-plan).
- Revenir au style uniforme (`borderWidth: 2`, opacité `1`, `order: 1`) si aucune série affichée n'a `is_current === true`.
- Marquer la saison courante dans `_season_summary.html` (`fw-semibold` + badge Bootstrap `En cours`).

**Non-Goals :**
- Ajouter `borderDash` / tirets ou pointillés sur les courbes (explicitement écarté pour éviter le flou visuel avec plusieurs courbes).
- Modifier la palette `SEASON_COLORS` ou la logique de moyenne glissante / météo.
- Incrémenter `VERSION`.

## Decisions

### 1. Calcul du drapeau `is_current` côté backend (`services/dashboard.py`)
- **Décision** : ajouter `current_season: tuple[int, int]` (ou calculer `season == get_heating_season(ctx.reference_today)`) dans `_DashboardBuildContext` / `_build_single_season_payload`, puis inclure `"is_current": is_current` dans `dataset`, `weather_dataset` et `summary`.
- **Rationale** : la logique métier de définition d'une saison de chauffe (`Europe/Paris`, coupure 1er septembre) appartient exclusivement à la couche service Python (déjà testée et déterministe grâce au paramètre `today`). Le JS reste ainsi purement dédié au rendu sans recalculer de date/fuseau horaire.
- **Alternative écartée** : deviner la saison courante en JavaScript depuis `new Date()` et le libellé `"2025-2026"`. Écartée pour éviter la duplication de règle métier et les écarts de fuseau horaire client/serveur.

### 2. Helpers dédiés de style visuel dans `dashboard.js`
- **Décision** : introduire deux helpers courts et purs dans `pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js` :
  - `hexToRgba(hexColor, alpha)` : convertit une couleur `#RRGGBB` en `rgba(r, g, b, alpha)` (avec repli sur `hexColor` si format inattendu).
  - `resolveSeriesStyle(series, hasCurrentSeason)` : retourne `{ borderColor, backgroundColor, borderWidth, order }` selon le tableau suivant :
    - `hasCurrentSeason && series.is_current` → `{ borderColor: series.color, backgroundColor: series.color, borderWidth: 3.5, order: 0 }`
    - `hasCurrentSeason && !series.is_current` → `{ borderColor: hexToRgba(series.color, 0.35), backgroundColor: hexToRgba(series.color, 0.35), borderWidth: 1.75, order: 1 }`
    - `!hasCurrentSeason` → `{ borderColor: series.color, backgroundColor: series.color, borderWidth: 2, order: 1 }`
  - `buildLineDatasets` calcule `const hasCurrentSeason = rawSeriesList.some((s) => Boolean(s.is_current));` et applique `resolveSeriesStyle` sur chaque série (sans `borderDash`, traits pleins continus garantis).
  - La mise à jour dynamique du curseur de fenêtre (`updateConsumptionChartWindow`) ne modifie que `rawData`, `data` et `tension`, préservant intact le style calculé.
- **Rationale** : `buildLineDatasets` alimente à la fois le graphique de consommation et le graphique des températures ; les deux héritent donc automatiquement et de façon cohérente du même comportement sans duplication.
- **Alternative écartée** : utiliser `borderDash` pour les saisons passées. Écartée à la demande de l'utilisateur car les tirets nuisent à la lisibilité lorsque plusieurs saisons se superposent.

### 3. Mise en évidence dans le tableau de synthèse (`_season_summary.html`)
- **Décision** : dans `pellet_mgmt_app/templates/partials/_season_summary.html`, lorsque `season.is_current` est vrai, afficher `<strong>{{ season.label }}</strong>` suivi de `<span class="badge text-bg-dark ms-2">En cours</span>` (sans script inline, 100 % Bootstrap 5).

### 4. Compatibilité PostgreSQL 15 / SQLite, migrations et infrastructure
- **Base de données & migrations** : aucune modification de modèle ni de requête SQL, aucune migration générée (`startContaineur.sh` strictement inchangé en PostgreSQL 15 et SQLite).
- **Infrastructure & dépendances** : aucune modification de `Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env`, `test.env` ni `VERSION`.

### Clean Code & Clean Architecture

- **Organisation cible des fichiers** :
  - `pellet_mgmt_app/services/dashboard.py` : règle métier `is_current` calculée au sein de la couche service existante.
  - `pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js` : helpers de présentation purs (`hexToRgba`, `resolveSeriesStyle`) isolés de `buildLineDatasets`, sans logique métier ni duplication entre les deux graphiques.
  - `pellet_mgmt_app/templates/partials/_season_summary.html` : rendu déclaratif Bootstrap 5 uniquement (zéro script inline).
  - `pellet_mgmt_app/tests/test_dashboard.py` : tests unitaires de service (`is_current` vrai/faux, saison courante vide) et tests de vue/contrat JS (`badge En cours`, `is_current` dans JSON, présence des helpers de transparence et absence de `borderDash`).
- **Frontières entre couches** :
  - `pellet_mgmt_app/views/dashboard.py` n'a besoin d'aucune modification : le contrat entre vue et service reste mince et transparent.
- **Seuils de granularité visés** :
  - Toutes les fonctions Python et JavaScript ajoutées ou modifiées restent **< 25 lignes** (cible ≤ 20 lignes), avec faible imbrication (`<= 2` niveaux) et responsabilité unique.
- **Filet de sécurité (tests)** :
  - `pellet_mgmt_app/tests/test_dashboard.py` couvre déjà le contrat de payload, les couleurs, la météo et le curseur de fenêtre ; nous l'étendons avec des assertions dédiées à `is_current`, au rendu du badge et au style JS.

## Risks / Trade-offs

- **[Lisibilité des courbes passées sur écran lumineux]** → L'opacité `0.35` avec `borderWidth: 1.75` en trait plein continu conserve la teinte reconnaissable sans masquer la courbe en cours (`3.5px`, opacité `1`, `order: 0`). La valeur est centralisée dans une constante JS (`PAST_SEASON_ALPHA = 0.35`) facilement ajustable si besoin.
- **[Cache navigateur sur `dashboard.js` en production]** → Fichier servi par WhiteNoise depuis `/pellet_mgmt_app/static/pellet_mgmt_app/js/dashboard.js` ; aucun changement de chemin ou de contrat requis.
