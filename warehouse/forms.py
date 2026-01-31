from django import forms
from django.core.exceptions import ValidationError
from .models import Entrepot, Produit, MouvementStock, ProduitAutorise

# تعريف القائمة محلياً في Forms لضمان ظهورها في القوائم المنسدلة (Dropdown)
# مع العلم أن التحقق الحقيقي يتم الآن عبر ENUM أو CHECK في pgAdmin
WILAYAS_MAURITANIE = [
    ("Hodh Ech Chargui", "Hodh Ech Chargui"), ("Hodh El Gharbi", "Hodh El Gharbi"),
    ("Assaba", "Assaba"), ("Gorgol", "Gorgol"), ("Brakna", "Brakna"),
    ("Trarza", "Trarza"), ("Adrar", "Adrar"), ("Dakhlet Nouadhibou", "Dakhlet Nouadhibou"),
    ("Tagant", "Tagant"), ("Guidimakha", "Guidimakha"), ("Tiris Zemmour", "Tiris Zemmour"),
    ("Nouakchott Nord", "Nouakchott Nord"), ("Nouakchott Ouest", "Nouakchott Ouest"),
    ("Nouakchott Sud", "Nouakchott Sud"),
]

class BaseForm(forms.ModelForm):
    """كلاس أساسي لتطبيق تنسيقات Bootstrap على جميع الحقول تلقائياً"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            f.widget.attrs.update({"class": "form-control"})

class ProduitAutoriseForm(BaseForm):
    class Meta:
        model = ProduitAutorise
        fields = ["nom", "image", "prix_base"]
        widgets = {
            "prix_base": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
        }

class EntrepotForm(BaseForm):
    class Meta:
        model = Entrepot
        # On ne garde que les champs que vous voulez afficher
        fields = ['nom', 'ville']
        widgets = {
            'ville': forms.Select(choices=WILAYAS_MAURITANIE),
        }
# warehouse/forms.py

class ProduitForm(forms.ModelForm):
    # إضافة حقل الولاية للاختيار المسبق إذا أردت
    wilaya = forms.ChoiceField(choices=WILAYAS_MAURITANIE, required=False, label="Wilaya")

    class Meta:
        model = Produit
        fields = ['produit_autorise', 'entrepot', 'quantite'] # قللنا الحقول لتبسيط الإضافة

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": "form-control"})

class MouvementStockForm(BaseForm):
    class Meta:
        model = MouvementStock
        fields = ['produit', 'quantite', 'entrepot_source', 'entrepot_destination', 'type_mouvement', 'notes']

    def clean(self):
        cleaned = super().clean()
        q = cleaned.get("quantite")

        if q and q <= 0:
            raise ValidationError("La quantité doit être supérieure à 0.")
        return cleaned

class ImportProduitExcelForm(forms.Form):
    fichier = forms.FileField(label="Fichier Excel (.xlsx)", widget=forms.FileInput(attrs={"class": "form-control"}))