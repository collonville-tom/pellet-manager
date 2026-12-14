from __future__ import annotations

from django import forms

HISTORIQUE_PAGE_SIZE_CHOICES: tuple[int, ...] = (10, 25, 50, 100)
HISTORIQUE_DEFAULT_PAGE_SIZE: int = 25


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
