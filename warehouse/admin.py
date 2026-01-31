from django.contrib import admin
from .models import Entrepot, Produit, ProduitAutorise, MouvementStock

# ==========================================
# 1. PRODUIT AUTORISÉ ADMIN
# ==========================================
@admin.register(ProduitAutorise)
class ProduitAutoriseAdmin(admin.ModelAdmin):
    list_display = ("nom", "prix_base")
    search_fields = ("nom",)


# ==========================================
# 2. PRODUIT (STOCK) ADMIN
# ==========================================
@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    list_display = ("produit_autorise", "quantite", "entrepot")
    search_fields = ("produit_autorise__nom",)
    list_filter = ("entrepot",)


# ==========================================
# 3. MOUVEMENTS INLINE (Entrants)
# ==========================================
class MouvementEntrantInline(admin.TabularInline):
    model = MouvementStock
    fk_name = "entrepot_destination"
    fields = ("produit", "quantite", "entrepot_source", "type_mouvement", "date_mouvement")
    readonly_fields = fields
    verbose_name_plural = "Mouvements Entrants"
    can_delete = False
    max_num = 10
    show_change_link = True


# ==========================================
# 4. MOUVEMENTS INLINE (Sortants)
# ==========================================
class MouvementSortantInline(admin.TabularInline):
    model = MouvementStock
    fk_name = "entrepot_source"
    fields = ("produit", "quantite", "entrepot_destination", "type_mouvement", "date_mouvement")
    readonly_fields = fields
    verbose_name_plural = "Mouvements Sortants"
    can_delete = False
    max_num = 10
    show_change_link = True


# ==========================================
# 5. ENTREPOT ADMIN
# ==========================================
@admin.register(Entrepot)
class EntrepotAdmin(admin.ModelAdmin):
    list_display = ("nom", "ville", "gestionnaire", "date_creation")
    search_fields = ("nom", "ville")
    list_filter = ("ville", "gestionnaire")

    inlines = [MouvementEntrantInline, MouvementSortantInline]


# ==========================================
# 6. MOUVEMENT ADMIN
# ==========================================
@admin.register(MouvementStock)
class MouvementStockAdmin(admin.ModelAdmin):
    list_display = (
        "produit",
        "quantite",
        "entrepot_source",
        "entrepot_destination",
        "type_mouvement",
        "date_mouvement",
    )
    list_filter = (
        "type_mouvement",
        "date_mouvement",
        "entrepot_source",
        "entrepot_destination",
    )
    search_fields = ("produit__produit_autorise__nom",)
    raw_id_fields = ("produit", "entrepot_source", "entrepot_destination")
from django.contrib import admin
from .models import Entrepot, Produit, ProduitAutorise, MouvementStock, DemandeProduit, DemandeEntrepot

# ==========================================
# 1. إدارة طلبات المنتجات (الجديد)
# ==========================================
@admin.register(DemandeProduit)
class DemandeProduitAdmin(admin.ModelAdmin):
    list_display = ("produit_autorise", "quantite", "entrepot", "gestionnaire", "statut", "date_demande")
    list_filter = ("statut", "entrepot", "date_demande")
    search_fields = ("produit_autorise__nom", "gestionnaire__username")
    list_editable = ("statut",) # يسمح للمدير بتغيير الحالة مباشرة من الجدول
    raw_id_fields = ("produit_autorise", "entrepot", "gestionnaire")

# ==========================================
# 2. إدارة طلبات إنشاء المستودعات
# ==========================================
@admin.register(DemandeEntrepot)
class DemandeEntrepotAdmin(admin.ModelAdmin):
    list_display = ("nom_entrepot", "wilaya", "utilisateur", "statut", "date_demande")
    list_filter = ("statut", "wilaya")
    search_fields = ("nom_entrepot", "utilisateur__username")


