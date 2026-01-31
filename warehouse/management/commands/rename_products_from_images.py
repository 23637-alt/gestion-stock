from django.core.management.base import BaseCommand
from warehouse.models import ProduitAutorise
from django.core.files import File
from django.conf import settings
from pathlib import Path
import unicodedata


class Command(BaseCommand):
    help = "Link images from media/catalogue to products and rename them from image filenames"

    # أسماء خاصة لا تطابق قاعدة الاسم الافتراضية
    ALIASES = {
        "tilda": "tilda_riz.png",
        "vacherit": "vache_rit.png",
    }

    def normalize(self, text: str) -> str:
        """
        - lowercase
        - remove accents
        - remove spaces, hyphens, underscores
        """
        text = text.lower()
        text = unicodedata.normalize("NFD", text)
        text = "".join(c for c in text if unicodedata.category(c) != "Mn")
        return text.replace("-", "").replace("_", "").replace(" ", "")

    def handle(self, *args, **kwargs):
        media_catalogue = Path(settings.MEDIA_ROOT) / "catalogue"

        if not media_catalogue.exists():
            self.stderr.write(f"❌ Dossier introuvable: {media_catalogue}")
            return

        for produit in ProduitAutorise.objects.all():
            key = self.normalize(produit.nom)

            # اختيار اسم الملف (alias أو افتراضي)
            filename = self.ALIASES.get(key, f"{key}.png")
            image_path = media_catalogue / filename

            if not image_path.exists():
                self.stdout.write(f"⏭ {produit.nom} (image introuvable)")
                continue

            # ربط الصورة إذا لم تكن مربوطة
            if not produit.image:
                with open(image_path, "rb") as f:
                    produit.image.save(filename, File(f), save=False)

            # إعادة التسمية من اسم الصورة
            new_name = image_path.stem.capitalize()
            if produit.nom != new_name:
                old = produit.nom
                produit.nom = new_name
                produit.save()
                self.stdout.write(f"✔ {old} → {new_name} (lié à {filename})")
            else:
                produit.save()
                self.stdout.write(f"⏭ {produit.nom} déjà correct")
