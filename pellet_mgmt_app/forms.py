from __future__ import annotations

from decimal import Decimal

from django import forms

from pellet_mgmt_app.models import Consomation, PelletType

HISTORIQUE_PAGE_SIZE_CHOICES: tuple[int, ...] = (10, 25, 50, 100)
HISTORIQUE_DEFAULT_PAGE_SIZE: int = 25

DASHBOARD_ROLLING_WINDOW_MIN: int = 1
DASHBOARD_ROLLING_WINDOW_MAX: int = 30
DASHBOARD_ROLLING_WINDOW_DEFAULT: int = 7

PELLET_NAME_MAX_LENGTH: int = 100
PELLET_DECIMAL_MIN: Decimal = Decimal("0.01")
PELLET_DECIMAL_MAX: Decimal = Decimal("999.99")
PELLET_DEFAULT_WEIGHT: str = "15"
PELLET_STOCK_MIN: int = 1
PELLET_STOCK_MAX: int = 2_147_483_647


def flatten_form_errors(form: forms.Form) -> list[str]:
    """Aplatit les messages d'erreur d'un formulaire Django dans l'ordre des champs."""
    return [
        message
        for field_errors in form.errors.values()
        for message in field_errors
    ]


def _build_positive_decimal_field(label: str, unit: str) -> forms.DecimalField:
    """Construit un DecimalField strictement positif borné à 999,99 (max_digits=5, decimal_places=2)."""
    return forms.DecimalField(
        required=True,
        max_digits=5,
        decimal_places=2,
        min_value=PELLET_DECIMAL_MIN,
        max_value=PELLET_DECIMAL_MAX,
        error_messages={
            "required": f"Veuillez renseigner {label}.",
            "invalid": f"La valeur saisie pour {label} est invalide.",
            "min_value": f"La valeur de {label} doit être strictement positive (minimum 0,01 {unit}).",
            "max_value": f"La valeur de {label} ne peut pas dépasser 999,99 {unit}.",
            "max_digits": f"La valeur de {label} ne peut pas dépasser 5 chiffres au total.",
            "max_decimal_places": f"La valeur de {label} ne peut pas comporter plus de 2 décimales.",
            "max_whole_digits": f"La valeur de {label} ne peut pas dépasser 999,99 {unit}.",
        },
    )


class DashboardFilterForm(forms.Form):
    """Valide la fenêtre de moyenne glissante du tableau de bord avec repli gracieux."""

    window = forms.IntegerField(
        required=False,
        min_value=DASHBOARD_ROLLING_WINDOW_MIN,
        max_value=DASHBOARD_ROLLING_WINDOW_MAX,
    )

    def get_window_days(self) -> int:
        """Retourne une fenêtre entière dans [1..30], ou 7 par défaut."""
        if not self.is_bound or not self.is_valid():
            return DASHBOARD_ROLLING_WINDOW_DEFAULT
        value = self.cleaned_data.get("window")
        return value if value is not None else DASHBOARD_ROLLING_WINDOW_DEFAULT


class HistoriquePaginationForm(forms.Form):
    """Valide les paramètres de pagination de l'historique avec repli gracieux."""

    page = forms.CharField(required=False)
    page_size = forms.TypedChoiceField(
        required=False,
        choices=[(size, str(size)) for size in HISTORIQUE_PAGE_SIZE_CHOICES],
        coerce=int,
        empty_value=HISTORIQUE_DEFAULT_PAGE_SIZE,
    )

    def get_page_number(self) -> int:
        """Retourne un numéro de page entier >= 1 (repli sur 1 si absent, invalide ou <= 0)."""
        if self.is_valid():
            raw_page = self.cleaned_data.get("page")
        elif self.is_bound:
            raw_page = self.data.get("page")
        else:
            raw_page = None
        if raw_page is None:
            return 1
        try:
            parsed = int(str(raw_page).strip())
        except ValueError:
            return 1
        return parsed if parsed >= 1 else 1

    def get_page_size(self) -> int:
        """Retourne une taille de page dans la liste blanche, ou 25 par défaut."""
        if self.is_valid():
            return self.cleaned_data.get("page_size") or HISTORIQUE_DEFAULT_PAGE_SIZE
        raw_size = self.data.get("page_size") if self.is_bound else None
        try:
            parsed = int(raw_size)
        except (TypeError, ValueError):
            return HISTORIQUE_DEFAULT_PAGE_SIZE
        if parsed in HISTORIQUE_PAGE_SIZE_CHOICES:
            return parsed
        return HISTORIQUE_DEFAULT_PAGE_SIZE


class ConsomationCreateForm(forms.Form):
    """Valide l'enregistrement d'une consommation ou d'une perte de sac."""

    type = forms.ModelChoiceField(
        queryset=PelletType.objects.all(),
        required=True,
        error_messages={
            "required": "Veuillez sélectionner un type de sac.",
            "invalid_choice": "Le type de sac sélectionné est invalide ou inexistant.",
        },
    )
    date = forms.DateField(
        required=True,
        input_formats=["%Y-%m-%d"],
        error_messages={
            "required": "Veuillez renseigner une date de consommation.",
            "invalid": "La date de consommation saisie est invalide.",
        },
    )
    isPerte = forms.BooleanField(required=False)

    def save(self) -> Consomation:
        """Enregistre la consommation validée en base de données."""
        return Consomation.objects.create(
            type=self.cleaned_data["type"],
            date=self.cleaned_data["date"],
            isPerte=self.cleaned_data["isPerte"],
        )


class PelletTypeCreateForm(forms.Form):
    """Valide l'enregistrement d'un nouveau lot de sacs de granulés."""

    nom = forms.CharField(
        required=True,
        max_length=PELLET_NAME_MAX_LENGTH,
        strip=True,
        error_messages={
            "required": "Veuillez renseigner le nom du sac.",
            "max_length": f"Le nom du sac ne peut pas dépasser {PELLET_NAME_MAX_LENGTH} caractères.",
        },
    )
    prix = _build_positive_decimal_field("le prix unitaire", "€")
    date = forms.DateField(
        required=True,
        input_formats=["%Y-%m-%d"],
        error_messages={
            "required": "Veuillez renseigner la date d'achat.",
            "invalid": "La date d'achat saisie est invalide.",
        },
    )
    poid = _build_positive_decimal_field("le poids unitaire", "kg")
    stock = forms.IntegerField(
        required=True,
        min_value=PELLET_STOCK_MIN,
        max_value=PELLET_STOCK_MAX,
        error_messages={
            "required": "Veuillez renseigner le stock initial.",
            "invalid": "Le stock initial doit être un nombre entier valide.",
            "min_value": "Le stock initial doit être supérieur ou égal à 1.",
            "max_value": "Le stock initial dépasse la valeur maximale autorisée.",
        },
    )

    def save(self) -> PelletType:
        """Enregistre le nouveau type de sac validé en base de données."""
        return PelletType.objects.create(
            name=self.cleaned_data["nom"],
            date_achat=self.cleaned_data["date"],
            prix_unite=self.cleaned_data["prix"],
            poid_sac=self.cleaned_data["poid"],
            quantite_initiale=self.cleaned_data["stock"],
        )
