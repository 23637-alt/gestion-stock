from django.core.management.base import BaseCommand
from warehouse.models import ProduitAutorise

class Command(BaseCommand):
    help = "Set a default base price for all existing products"

    DEFAULT_PRICE = 5000  # ← غيّر السعر الافتراضي هنا

    def handle(self, *args, **kwargs):
        for produit in ProduitAutorise.objects.all():

            # إذا كان المنتج لديه سعر، لا نغيره
            if produit.prix_base and produit.prix_base > 0:
                self.stdout.write(f"⏭ {produit.nom} déjà tarifé")
                continue

            produit.prix_base = self.DEFAULT_PRICE
            produit.save()

            self.stdout.write(
                f"✔ {produit.nom} → {self.DEFAULT_PRICE} MRU (prix par défaut)"
            )
