from rest_framework import serializers
from django.contrib.auth.models import User
from .models import (
    Entrepot,
    Produit,
    MouvementStock,
    ProduitAutorise,
    DemandeEntrepot,
    DemandeProduit
)

# 1. محول بيانات الكتالوج (المنتجات المسموح بها)
class ProduitAutoriseSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProduitAutorise
        fields = '__all__'

# 2. محول بيانات المستودعات
class EntrepotSerializer(serializers.ModelSerializer):
    produits_count = serializers.IntegerField(read_only=True, default=0)
    total_quantite = serializers.FloatField(read_only=True, default=0.0)
    gestionnaire_name = serializers.ReadOnlyField(source='gestionnaire.username')

    class Meta:
        model = Entrepot
        fields = ['id', 'nom', 'ville', 'gestionnaire_name', 'produits_count', 'total_quantite']

# 3. محول بيانات المنتجات داخل المستودعات
class ProduitSerializer(serializers.ModelSerializer):
    nom_produit = serializers.ReadOnlyField(source='produit_autorise.nom')

    class Meta:
        model = Produit
        fields = ['id', 'nom_produit', 'quantite', 'stock_min', 'entrepot']
from rest_framework import serializers
from .models import MouvementStock


class MouvementSerializer(serializers.ModelSerializer):
    produit_nom = serializers.ReadOnlyField(
        source='produit.produit_autorise.nom'
    )
    source_nom = serializers.ReadOnlyField(source='entrepot_source.nom')
    dest_nom = serializers.ReadOnlyField(source='entrepot_destination.nom')

    # 🔹 عرض نوع الحركة (مقروء)
    type_display = serializers.SerializerMethodField()

    # 🔹 معلومات المستودع الوجهة
    entrepot_destination = serializers.SerializerMethodField()

    def get_type_display(self, obj):
        return obj.get_type_mouvement_display()

    def get_entrepot_destination(self, obj):
        if obj.entrepot_destination:
            return {
                'id': obj.entrepot_destination.id,
                'nom': obj.entrepot_destination.nom,
            }
        return None

    class Meta:
        model = MouvementStock
        fields = [
            'id',
            'produit_nom',
            'quantite',
            'type_mouvement',
            'type_display',   # ✅ الآن أصبح صالحًا
            'date_mouvement',
            'source_nom',
            'dest_nom',
            'statut',
            'notes',
            'entrepot_destination',
        ]

# 5. محول بيانات طلبات المستودعات (تم إصلاح الحقول بناءً على الموديل الخاص بك)
class DemandeEntrepotSerializer(serializers.ModelSerializer):
    username = serializers.ReadOnlyField(source='utilisateur.username')

    class Meta:
        model = DemandeEntrepot
        fields = ['id', 'username', 'nom_entrepot', 'wilaya', 'statut', 'date_demande']

# 6. محول بيانات طلبات المنتجات (تم إصلاح الحقول بناءً على الموديل الخاص بك)
class DemandeProduitSerializer(serializers.ModelSerializer):
    produit_nom = serializers.ReadOnlyField(source='produit_autorise.nom')
    entrepot_nom = serializers.ReadOnlyField(source='entrepot.nom')
    demandeur_username = serializers.ReadOnlyField(source='gestionnaire.username')

    class Meta:
        model = DemandeProduit
        fields = [
            'id',
            'produit_autorise',
            'produit_nom',
            'entrepot',
            'entrepot_nom',
            'quantite',
            'statut',
            'date_demande',
            'demandeur_username'
        ]