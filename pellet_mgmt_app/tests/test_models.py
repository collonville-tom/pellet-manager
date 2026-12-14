from datetime import date

from django.test import TestCase

from pellet_mgmt_app.models import Consomation, PelletType


class PelletModelTest(TestCase):
    def setUp(self):
        self.pellet_type = PelletType.objects.create(
            name="Pellet Premium",
            date_achat=date.today(),
            prix_unite=5.50,
            poid_sac=15,
            quantite_initiale=100,
        )

    def test_pellet_type_creation(self):
        """Vérifie la création d'un type de pellet avec les bonnes valeurs."""
        self.assertEqual(self.pellet_type.name, "Pellet Premium")
        self.assertEqual(float(self.pellet_type.prix_unite), 5.50)
        self.assertEqual(self.pellet_type.quantite_initiale, 100)

    def test_consommation_creation(self):
        """Vérifie la création d'une consommation liée à un type de pellet."""
        consomation = Consomation.objects.create(
            type=self.pellet_type,
            date=date.today(),
            isPerte=False,
        )
        self.assertEqual(consomation.type.name, "Pellet Premium")
        self.assertFalse(consomation.isPerte)

    def test_deleting_pellet_type_cascades_consommations(self):
        """Vérifie la suppression en cascade des consommations et pertes d'un type de sac."""
        Consomation.objects.create(type=self.pellet_type, date=date(2025, 11, 1), isPerte=False)
        Consomation.objects.create(type=self.pellet_type, date=date(2025, 11, 2), isPerte=True)

        self.pellet_type.delete()

        self.assertEqual(Consomation.objects.count(), 0)
