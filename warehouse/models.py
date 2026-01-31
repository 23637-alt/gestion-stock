from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User


# ====================================================
# 1. جدول المستودعات (Entrepot)
# ====================================
class Entrepot(models.Model):
    nom = models.CharField(max_length=150)
    ville = models.CharField(max_length=50)  # الاختيارات تدار في الـ Form أو SQL
    gestionnaire = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    capacite_max = models.PositiveIntegerField(default=100000)
    date_creation = models.DateField(auto_now_add=True)

    class Meta:
        db_table = 'warehouse_entrepot'  # الربط بالجدول في pgAdmin

    def __str__(self):
        return self.nom


# ====================================================
# 2. جدول كتالوج المنتجات (ProduitAutorise)
# ====================================
class ProduitAutorise(models.Model):
    nom = models.CharField(max_length=100, unique=True)
    image = models.ImageField(upload_to="catalogue/", blank=True, null=True)
    prix_base = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        db_table = 'warehouse_produitautorise'

    def __str__(self):
        return self.nom


# ====================================================
# 3. جدول المخزون الفعلي (Produit)
# ====================================
class Produit(models.Model):
    # احذف التكرار واترك تعريفاً واحداً فقط
    entrepot = models.ForeignKey(
        Entrepot,
        on_delete=models.CASCADE,
        related_name='produits'
    )
    produit_autorise = models.ForeignKey(ProduitAutorise, on_delete=models.CASCADE)
    quantite = models.PositiveIntegerField(default=0)
    stock_min = models.PositiveIntegerField(default=500)
    stock_max = models.PositiveIntegerField(default=20000)

    class Meta:
        db_table = 'warehouse_produit'
        unique_together = ('produit_autorise', 'entrepot')


# ====================================================
# 4. جدول حركات المخزون (MouvementStock)
# ====================================
class MouvementStock(models.Model):
    STATUT_CHOICES = [
        ('PENDING', 'En attente'),
        ('COMPLETED', 'Confirmé'),
        ('CANCELLED', 'Annulé'),
    ]

    TYPE_MVT = [
        ('ENTREE', 'Entrée'),
        ('SORTIE', 'Sortie'),
        ('TRANSFERT', 'Transfert'),
    ]

    produit = models.ForeignKey(Produit, on_delete=models.CASCADE)
    entrepot_source = models.ForeignKey(Entrepot, on_delete=models.SET_NULL, related_name="sorties", null=True,
                                        blank=True)
    entrepot_destination = models.ForeignKey(Entrepot, on_delete=models.SET_NULL, related_name="entrees", null=True,
                                             blank=True)
    quantite = models.PositiveIntegerField()
    type_mouvement = models.CharField(max_length=15, choices=TYPE_MVT)
    statut = models.CharField(max_length=10, choices=STATUT_CHOICES, default='PENDING')
    date_mouvement = models.DateTimeField(default=timezone.now)
    date_reception = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'warehouse_mouvementstock'

    def __str__(self):
        return f"{self.type_mouvement} - {self.quantite}"


from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User, Group

@receiver(post_save, sender=User)
def set_default_group(sender, instance, created, **kwargs):
    if created:
        # جعل المستخدم "Staff" ليتمكن من دخول لوحة التحكم
        instance.is_staff = True
        # إضافة المستخدم لمجموعة الجيستيونير التي أنشأتها
        group, _ = Group.objects.get_or_create(name='Gestionnaire Entrepot')
        instance.groups.add(group)
        instance.save()












from django.db import models
from django.contrib.auth.models import User

class DemandeEntrepot(models.Model):
    STATUT_CHOICES = [
        ('PENDING', 'En attente'),
        ('APPROVED', 'Approuvé'),
        ('REJECTED', 'Refusé'),
    ]

    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE)
    nom_entrepot = models.CharField(max_length=100)
    wilaya = models.CharField(max_length=100)
    date_demande = models.DateTimeField(auto_now_add=True)
    statut = models.CharField(max_length=10, choices=STATUT_CHOICES, default='PENDING')

    def __str__(self):
        return f"{self.utilisateur.username} - {self.nom_entrepot}"



from django.db import models
from django.contrib.auth.models import User

class DemandeProduit(models.Model):
    STATUT_CHOICES = [
        ('en_attente', 'En attente'),
        ('approuvee', 'Approuvée'),
        ('rejetee', 'Rejetée'),
    ]

    # استبدل on_relative بـ on_delete
    gestionnaire = models.ForeignKey(User, on_delete=models.CASCADE)
    # نربطه بـ ProduitAutorise لأنه الكتالوج المعتمد لديك
    produit_autorise = models.ForeignKey('ProduitAutorise', on_delete=models.CASCADE)
    entrepot = models.ForeignKey('Entrepot', on_delete=models.CASCADE)
    quantite = models.PositiveIntegerField()
    date_demande = models.DateTimeField(auto_now_add=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')

    def __str__(self):
        return f"{self.produit_autorise.nom} - {self.quantite}"
