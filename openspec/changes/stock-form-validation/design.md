# Design

## Context

Voir `proposal.md` (section *Why*) pour la motivation. Actuellement, `pellet_mgmt_app/views/stock.py` instancie directement `PelletType.objects.create(...)` depuis `request.POST.get(...)`, sans formulaire Django ni gestion d'erreurs, alors que la vue `/historique/` utilise déjà un pattern éprouvé (`ConsomationCreateForm` dans `pellet_mgmt_app/forms.py`, aide de construction de contexte dans la vue, bandeau Bootstrap `alert-danger` et conservation des valeurs saisies dans `_consommation_form.html`).

## Goals / Non-Goals

**Goals :**
- Aligner `/pellet_mgmt_app/stock/` sur le pattern de validation serveur par `forms.Form` déjà en place sur `/historique/`.
- Garantir qu'aucune requête `POST` invalide ne puisse déclencher une erreur HTTP 500 ou une `IntegrityError`/`DataError` en base (PostgreSQL 15 comme SQLite).
- Conserver les noms de champs POST (`nom`, `prix`, `date`, `poid`, `stock`) et la structure visuelle Bootstrap 5 existante.

**Non-Goals :**
- Modifier le modèle `PelletType` ou introduire une migration Django.
- Introduire du JavaScript client pour la validation (les contraintes HTML5 viennent uniquement en complément de la validation serveur).

## Decisions

### 1. Validation portée par `PelletTypeCreateForm(forms.Form)` sans changement de modèle
- **Choix** : créer `PelletTypeCreateForm(forms.Form)` dans `pellet_mgmt_app/forms.py` avec une méthode `save() -> PelletType`, sans ajouter de `validators` sur `PelletType`.
- **Raison** : cohérence directe avec `ConsomationCreateForm`, zéro migration générée (aucun risque sur `startContaineur.sh` ni sur d'éventuelles données historiques en production), et possibilité d'exposer exactement les noms de champs HTML attendus (`nom`, `prix`, `date`, `poid`, `stock`) tout en les mappant vers les colonnes historiques du modèle (`name`, `prix_unite`, `date_achat`, `poid_sac`, `quantite_initiale`).
- **Alternative écartée** : `ModelForm` avec renommage de champs ou validateurs modèle (imposerait soit de renommer les attributs HTML et casser les tests/contrats existants, soit de générer une migration inutile).

### 2. Règles et bornes de validation serveur alignées sur le métier et PostgreSQL
- `nom = forms.CharField(required=True, max_length=100, strip=True)` : rejette les chaînes vides ou composées uniquement d'espaces ; autorise les doublons de noms entre lots distincts.
- `prix = forms.DecimalField(required=True, max_digits=5, decimal_places=2, min_value=Decimal("0.01"), max_value=Decimal("999.99"))` : strictement positif et borné à la précision exacte du `DecimalField(max_digits=5, decimal_places=2)`.
- `date = forms.DateField(required=True, input_formats=["%Y-%m-%d"])` : garantit un format ISO cohérent avec `<input type="date">` ; dates futures acceptées.
- `poid = forms.DecimalField(required=True, max_digits=5, decimal_places=2, min_value=Decimal("0.01"), max_value=Decimal("999.99"))` : strictement positif et borné à la précision du modèle.
- `stock = forms.IntegerField(required=True, min_value=1, max_value=2_147_483_647)` : strictement positif et borné à l'entier signé 32 bits (`INTEGER` PostgreSQL) afin d'éviter toute `DataError` en production même sur des entiers géants acceptés par SQLite.
- Chaque champ définit des `error_messages` explicites en français (`required`, `invalid`, `min_value`, `max_value`, `max_length`, `max_digits`, `max_decimal_places`, `max_whole_digits`).

### 3. Pré-remplissage en GET et conservation des saisies en cas d'erreur POST
- En `GET`, la vue injecte les valeurs par défaut via un helper dédié :
  - `date` : `timezone.localdate().isoformat()` (fuseau `Europe/Paris`, identique à `/historique/`).
  - `poid` : `"15"` (modifiable par l'utilisateur).
  - `nom`, `prix`, `stock` : `""`.
- En `POST` invalide, la vue répond en HTTP 200 en ré-affichant `stock.html` avec :
  - `pellet_type_form_errors` : liste plate des messages d'erreur en français (rendue dans un bandeau `alert alert-danger` identique à `_consommation_form.html`) ;
  - `pellet_type_form_values` : dictionnaire des chaînes soumises (`nom`, `prix`, `date`, `poid`, `stock`) afin que les `<input value="...">` conservent intégralement la saisie de l'utilisateur.
- En `POST` valide, la vue appelle `form.save()`, ajoute `messages.success(request, "Type de sac ajouté.")` et redirige en HTTP 302 (`redirect("stock")`).

### Clean Code & Clean Architecture

- **Séparation des couches** :
  - `pellet_mgmt_app/forms.py` : règles de validation, constantes de bornes (`PELLET_DECIMAL_MIN`, `PELLET_DECIMAL_MAX`, `PELLET_DEFAULT_WEIGHT`, `PELLET_STOCK_MIN`, `PELLET_STOCK_MAX`), messages d'erreur en français et persistance via `PelletTypeCreateForm.save()`.
  - `pellet_mgmt_app/views/stock.py` : orchestration mince (délégation à `_handle_pellet_type_post`, `_build_pellet_type_form_context` et `get_stock_summaries`).
  - `pellet_mgmt_app/templates/partials/_pellet_type_form.html` : rendu pur Bootstrap 5 sans logique métier ni script inline.
- **Granularité & non-duplication** : chaque fonction applicative reste **≤ 25 lignes**, avec une imbrication ≤ 3 et une responsabilité unique. Un helper partagé simple (ex. `flatten_form_errors(form: forms.Form) -> list[str]` dans `pellet_mgmt_app/forms.py`) peut être réutilisé entre `views/historique.py` et `views/stock.py` pour éviter toute duplication de logique d'extraction d'erreurs.
- **Filet de sécurité** : `pellet_mgmt_app/tests/test_stock.py` contient déjà les tests de caractérisation nominaux (GET, POST PRG, persistance, CSRF, présence des champs requis). Ils resteront verts et seront complétés par des tests dédiés sur `PelletTypeCreateForm` et la vue `stock`.

## Compatibilité PostgreSQL 15 / SQLite & Infrastructure

- **Base de données** : aucune modification de `pellet_mgmt_app/models.py` et aucune migration générée (`python manage.py makemigrations --check --dry-run` inchangé, démarrage non-interactif de `startContaineur.sh` intact). La borne supérieure `2_147_483_647` sur `stock` et `max_digits=5, decimal_places=2` sur `prix`/`poid` garantissent un comportement identique entre SQLite (CI/tests) et PostgreSQL 15 (production).
- **Dépendances & configuration** : aucune dépendance Python ajoutée, aucune variable d'environnement ajoutée ; `Dockerfile`, `Jenkinsfile`, `docker-compose.yml`, `.env` et `test.env` ne nécessitent aucune mise à jour.

## Risks / Trade-offs

- **[Décimales saisies avec virgule en locale FR vs point HTML5]** → `<input type="number" step="0.01">` soumet toujours un point décimal au serveur quel que soit le navigateur ; pour couvrir aussi d'éventuelles soumissions directes, `DecimalField` en mode standard Django (`localize=False`) valide proprement le format numérique attendu sans ambiguïté.
- **[Données historiques éventuelles en production avec prix ou stock à 0]** → Comme la validation est appliquée uniquement à la création via `PelletTypeCreateForm` et non sur une contrainte SQL, aucun lot existant en base n'est impacté.
