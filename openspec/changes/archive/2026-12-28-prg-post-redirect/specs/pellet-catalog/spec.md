# Spec Delta : pellet-catalog

## MODIFIED Requirements

### Requirement: Enregistrement d'un nouveau type de sac
Le système SHALL permettre d'ajouter un nouveau type de sac via un formulaire POST protégé par jeton CSRF sur `/pellet_mgmt_app/stock/` en renseignant le nom (100 caractères maximum), le prix unitaire en euros (au centime près), la date d'achat, le poids unitaire par sac en kilogrammes et la quantité initiale en stock, puis rediriger en HTTP 302 vers `/pellet_mgmt_app/stock/` avec un message de confirmation fermable affiché une seule fois.

#### Scenario: Ajout réussi d'un type de sac
- **WHEN** l'utilisateur soumet le formulaire d'ajout sur `/pellet_mgmt_app/stock/` avec un nom, un prix unitaire, une date d'achat, un poids unitaire et un stock initial valides ainsi qu'un jeton CSRF valide
- **THEN** le système persiste le nouveau type de sac avec les valeurs fournies
- **AND** le système répond avec une redirection HTTP 302 vers `/pellet_mgmt_app/stock/`
- **AND** la page de stock chargée en GET après redirection répond en HTTP 200 en incluant le nouveau type de sac et un bandeau fermable de confirmation « Type de sac ajouté. »

#### Scenario: Affichage unique du bandeau de confirmation et absence de doublon au rafraîchissement
- **GIVEN** l'utilisateur vient d'ajouter un type de sac et a suivi la redirection vers `/pellet_mgmt_app/stock/`
- **WHEN** l'utilisateur recharge ensuite `/pellet_mgmt_app/stock/` en GET
- **THEN** aucun type de sac supplémentaire n'est créé et le bandeau de confirmation n'est plus affiché

#### Scenario: Soumission sans jeton CSRF valide
- **WHEN** une requête POST est envoyée vers `/pellet_mgmt_app/stock/` sans jeton CSRF valide
- **THEN** le système rejette la requête avec un statut HTTP 403 et ne crée aucun type de sac

#### Scenario: Contrainte de saisie côté formulaire
- **WHEN** l'utilisateur consulte le formulaire d'ajout sur `/pellet_mgmt_app/stock/`
- **THEN** les champs nom, prix unitaire, date d'achat, poids unitaire et stock initial sont marqués comme requis dans le formulaire HTML
