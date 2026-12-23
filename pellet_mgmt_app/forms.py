from __future__ import annotations

from django import forms

from pellet_mgmt_app.models import Consomation, PelletType

HISTORIQUE_PAGE_SIZE_CHOICES: tuple[int, ...] = (10, 25, 50, 100)
HISTORIQUE_DEFAULT_PAGE_SIZE: int = 25

DASHBOARD_ROLLING_WINDOW_MIN: int = 1
DASHBOARD_ROLLING_WINDOW_MAX: int = 30
DASHBOARD_ROLLING_WINDOW_DEFAULT: int = 7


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
