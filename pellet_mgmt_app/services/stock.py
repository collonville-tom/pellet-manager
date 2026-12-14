from __future__ import annotations

from pellet_mgmt_app.models import Consomation, PelletType


class StockView:
    """Agrège les compteurs de consommation, pertes et stock restant pour un type de sac."""

    def __init__(self, pellet_type: PelletType) -> None:
        self.id = pellet_type.id
        self.name = pellet_type.name
        self.date_achat = pellet_type.date_achat
        self.prix_unite = pellet_type.prix_unite
        self.poid_sac = pellet_type.poid_sac
        self.quantite_initiale = pellet_type.quantite_initiale
        self.quantite_consomme: int | str = "TBD"
        self.perte: int | str = "TBD"
        self.quantite_restante: int | str = "TBD"

    def update_stat(self) -> None:
        self.quantite_consomme = Consomation.objects.filter(type=self.id, isPerte=False).count()
        self.perte = Consomation.objects.filter(type=self.id, isPerte=True).count()
        self.quantite_restante = self.quantite_initiale - self.quantite_consomme - self.perte


def get_stock_summaries() -> list[StockView]:
    """Construit la liste des états de stock à jour pour tous les types de sacs."""
    summaries = [StockView(obj) for obj in PelletType.objects.all()]
    for summary in summaries:
        summary.update_stat()
    return summaries
