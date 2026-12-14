# Design

## Context

Voir `proposal.md` (section *Why*) pour la motivation.

Côté implémentation actuelle :
- Le design global repose sur `pellet_mgmt_app/templates/base.html` (Bootstrap 5.3 via CDN, navbar `navbar-dark bg-dark`, conteneur `.container.mt-4`) et `pellet_mgmt_app/static/pellet_mgmt_app/css/style.css` (fond `#f8f9fa`).
- Le tableau de bord (`dashboard.html` et `partials/_season_summary.html`) a déjà établi le vocabulaire visuel de référence : en-tête de page (`h1` + sous-titre `text-muted`), cartes sobres (`card shadow-sm mb-4`, `card-header`, `card-body p-0`) et tableaux responsives (`table-responsive`, `table table-striped align-middle mb-0`).
- À l'inverse, `pellet_mgmt_app/templates/stock.html` et `pellet_mgmt_app/templates/calculateStock.html` (inclus à la fois par `stock.html` et `historique.html`) rendent des balises `<table>` brutes sans `<thead>`/`<tbody>`, sans classes Bootstrap, avec un formulaire brut intercalé entre les deux tableaux et plusieurs coquilles dans les intitulés.
- Le test existant `StockViewTest.test_stock_and_historique_render_calculate_stock_counters` (`pellet_mgmt_app/tests/test_stock.py:101`) vérifie actuellement la chaîne exacte `<td>47</td>`, ce qui devra être adapté proprement lors de l'introduction des classes d'alignement et du badge sur la quantité restante.

## Goals / Non-Goals

**Goals :**
- Aligner visuellement les tableaux « Types de granulés » et « Stock de granulés » sur le langage visuel épuré déjà présent dans le tableau de bord (cartes sobres Bootstrap 5.3, tableaux aérés et responsives, typographie tabulaire).
- Rendre les deux tableaux lisibles sur écran large comme sur mobile sans ajouter de JavaScript ni de dépendance externe.
- Assurer une cohérence immédiate sur les deux écrans partageant la synthèse de stock (`/pellet_mgmt_app/stock/` et `/pellet_mgmt_app/historique/`) sans dupliquer le markup.
- Préserver intégralement les routes, contrats POST/CSRF, modèles, calculs métier (`services/stock.py`) et la compatibilité PostgreSQL 15 / SQLite.

**Non-Goals :**
- Modifier la logique métier de calcul de stock (`services/stock.py`), les modèles (`models.py`) ou les vues Python (`views/stock.py`, `views/historique.py`).
- Refactorer la soumission POST de `/stock/` vers un Django `ModelForm` (hors périmètre de cette évolution purement visuelle ; les champs POST existants restent inchangés).
- Refondre le formulaire de consommation ou le tableau d'historique de `historique.html` (seul le bloc inclus « Stock de granulés » y bénéficie de la nouvelle carte).
- Introduire du tri dynamique, des filtres, une bibliothèque d'icônes ou une toolchain CSS/JS.

## Decisions

### 1. Vocabulaire visuel épuré aligné sur le tableau de bord
- **Choix** : encapsuler chaque tableau dans une carte Bootstrap `card shadow-sm mb-4` avec un en-tête sobre (`card-header bg-white py-3 d-flex justify-content-between align-items-center`) affichant le titre (`h2.h5.mb-0`) et un compteur discret (`text-muted small`), puis un `card-body p-0` contenant un `<div class="table-responsive">` et une table `<table class="table table-hover align-middle mb-0 pellet-table">` avec `<thead class="table-light">`.
- **Justification** : réutilise exactement les primitives Bootstrap 5.3 déjà chargées dans `base.html` et reprises dans `partials/_season_summary.html`, en évitant toute surcharge visuelle (pas de couleurs criardes, pas d'ombres lourdes, pas d'icônes superflues).
- **Alternatives considérées** :
  - *Conserver des tableaux sans carte (comme `historique.html`)* : moins structuré visuellement sur une page comportant deux tableaux et un formulaire ; s'écarte du rendu plus soigné de `dashboard.html`.
  - *Ajouter une librairie CSS/DataTables ou des icônes CDN* : inutile pour quelques lots de sacs et contraire à la contrainte de simplicité sans dépendance supplémentaire.

### 2. Lisibilité des données numériques et mise en valeur discrète du stock restant
- **Choix** :
  - Aligner le texte à gauche (`text-start`) et toutes les valeurs numériques (prix, poids, quantités) à droite (`text-end`) avec une classe utilitaire `.pellet-num` appliquant `font-variant-numeric: tabular-nums` dans `style.css`.
  - Formater les valeurs du catalogue avec leurs unités explicites (`floatformat:2` + `€`, `floatformat:"-2"` + `kg`, date compacte `d/m/Y`).
  - Dans la synthèse de stock, mettre en valeur la colonne « Quantité restante » via un badge pill doux Bootstrap 5.3 :
    - `quantite_restante > 0` : `badge rounded-pill bg-success-subtle text-success-emphasis border border-success-subtle`
    - `quantite_restante <= 0` : `badge rounded-pill bg-danger-subtle text-danger-emphasis border border-danger-subtle`
  - Atténuer les zéros non critiques sur « Sacs perdus » (`text-muted` quand `0`, `text-warning-emphasis fw-medium` quand `> 0`) pour garder un rendu calme et lisible d'un coup d'œil.
- **Justification** : l'œil repère immédiatement l'état du stock restant et les éventuelles pertes ou ruptures, tout en conservant un design épuré.
- **Alternative considérée** : colorer toute la ligne (`table-danger`) — jugé trop agressif visuellement par rapport au style sobre souhaité.

### 3. États vides explicites et hiérarchie de la page Stock
- **Choix** :
  - Lorsque `pelletType` est vide, afficher dans `card-body py-4 text-center text-muted` un message clair en français dans chacune des deux cartes plutôt qu'un tableau vide.
  - Sur `stock.html`, présenter les blocs dans un ordre de lecture naturel :
    1. En-tête de page (`h1` + sous-titre discret `text-muted`).
    2. Carte **Stock de granulés** (via `{% include 'calculateStock.html' %}`) — vision immédiate du stock disponible.
    3. Carte **Types de granulés** — catalogue détaillé des lots achetés.
    4. Carte **Ajouter un type de sac** — formulaire horizontal responsive (`row g-3`) utilisant `form-label`, `form-control`, `btn btn-dark`, en conservant exactement `method="POST"`, `action="{% url 'stock' %}"`, `{% csrf_token %}` et les noms de champs existants (`nom`, `prix`, `date`, `poid`, `stock`, `required`, `step="0.01"`).
- **Justification** : évite de couper visuellement les deux tableaux par un formulaire brut au milieu de la page, tout en gardant l'ajout accessible immédiatement en bas de page.
- **Alternative considérée** : laisser le formulaire brut entre les deux cartes — casserait l'esthétique épurée demandée sur la page Stock.

### 4. Compatibilité base de données, migrations et infrastructure
- **PostgreSQL 15 & SQLite** : aucune requête ORM, aucun modèle et aucune vue ne sont modifiés ; la compatibilité PostgreSQL 15 (production/Docker) et SQLite (`python manage.py test`) est totalement préservée.
- **Migrations (`startContaineur.sh`)** : aucune migration Django requise ; `python manage.py makemigrations --check --dry-run` restera propre et non-interactif.
- **Dépendances & configuration** : aucun paquet Python ni variable d'environnement ajouté ; `Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env` et `test.env` restent inchangés.
- **Couches Django (Forms / Services)** : aucune logique métier n'est ajoutée dans les templates ni dans les vues ; la vue `views/stock.py` continue de déléguer le calcul à `services/stock.py` (`get_stock_summaries`). Les règles d'affichage dans les templates se limitent strictement à la présentation (formatage d'unités, classes conditionnelles d'état visuel et affichage conditionnel de l'état vide).

### Clean Code & Clean Architecture

- **Organisation cible des fichiers et regroupement fonctionnel** :
  - `pellet_mgmt_app/templates/stock.html` : template léger d'assemblage (~15 lignes) contenant uniquement l'en-tête de page et les inclusions des partiels.
  - `pellet_mgmt_app/templates/partials/_stock_summary.html` : carte et tableau partagés « Stock de granulés » (~50 lignes).
  - `pellet_mgmt_app/templates/calculateStock.html` : conservé comme point d'inclusion canonique (`{% block calculateStock %}{% include 'partials/_stock_summary.html' %}{% endblock %}`) afin que `stock.html` et `historique.html` bénéficient tous deux de la mise à jour sans modifier `historique.html` ni casser d'éventuelles références existantes.
  - `pellet_mgmt_app/templates/partials/_pellet_types_table.html` : carte et tableau « Types de granulés » (~45 lignes).
  - `pellet_mgmt_app/templates/partials/_pellet_type_form.html` : carte formulaire « Ajouter un type de sac » (~45 lignes).
  - `pellet_mgmt_app/static/pellet_mgmt_app/css/style.css` : styles minimaux et mutualisés (`.pellet-table`, `.pellet-num`, espacement discret des cellules et en-têtes) sans aucun bloc `<style>` ou `<script>` inline dans les templates.
- **Frontières entre couches** :
  - Couche présentation uniquement (templates + CSS statique) : aucune requête DB, aucun calcul arithmétique et aucune mutation d'état dans les templates.
  - Couche vues (`views/stock.py`, `views/historique.py`) et couche service (`services/stock.py`) inchangées.
- **Seuils de granularité visés** :
  - Chaque partiel HTML reste court, mono-responsabilité et lisible (< 60 lignes), sans duplication de markup entre `/stock/` et `/historique/`.
  - Chaque méthode de test ajoutée ou mise à jour dans `pellet_mgmt_app/tests/test_stock.py` reste courte (< 25 lignes), ciblée sur un comportement observable et sans logique dupliquée.
- **Tests de caractérisation en amont** :
  - Avant toute modification de template, renforcer `pellet_mgmt_app/tests/test_stock.py` pour caractériser le comportement existant (accès GET `/stock/` et `/historique/` avec et sans types de sacs, présence des champs requis du formulaire POST et mise à jour des compteurs après consommation) afin de disposer d'un filet de sécurité vert avant refactorisation des templates.

## Risks / Trade-offs

- **[Test existant couplé au HTML brut]** `StockViewTest.test_stock_and_historique_render_calculate_stock_counters` vérifie actuellement `<td>47</td>` littéralement → **Mitigation** : adapter l'assertion dans la même itération pour vérifier la valeur affichée (`47`) dans la structure enrichie (badge/cellule alignée), tout en conservant les vérifications sur le contexte et les deux routes (`/stock/` et `/historique/`).
- **[Changement d'orthographe des titres et en-têtes]** La correction de « granulet », « Data achat », « Poid (kg) » et « Quantité consommé » modifie le texte rendu → **Mitigation** : vérifier l'ensemble de la suite de tests existante (aucun test actuel ne dépend de ces fautes) et couvrir les nouveaux libellés français corrects par des tests dédiés.
- **[Cohérence visuelle avec `historique.html`]** L'ajout d'une carte soignée pour « Stock de granulés » en haut de `historique.html` crée un contraste léger avec le tableau d'historique situé dessous → **Mitigation** : conserver un style Bootstrap neutre (`card shadow-sm`, palette sobre `#f8f9fa` / blanc / gris) pour que la cohabitation reste naturelle et harmonieuse ; la mise en carte du tableau d'historique pourra faire l'objet d'un changement ultérieur si souhaité.

## Migration Plan

- Aucune migration de base de données ni action manuelle en production.
- Déploiement standard via build Docker (les fichiers statiques et templates sont embarqués dans l'image).
- Rollback immédiat par simple retour au commit précédent sans impact sur les données.
