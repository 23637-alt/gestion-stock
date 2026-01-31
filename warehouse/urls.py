# warehouse/urls.py

from django.urls import path
from . import views
from django.contrib.auth import views as auth_views
from django.urls import path
from django.urls import path
from .api_views import DemandeListCreateAPI
from . import views      # لخدمة الـ HTML
from . import api_views
from django.urls import path
from .api_views import  DashboardStatsAPIView
app_name = "warehouse"
from django.urls import path
from .api_views import EntrepotListAPIView, EntrepotDetailAPIView,MouvementListAPIView


    # ... الروابط الحالية ...

urlpatterns = [

    path('', views.dashboard, name='dashboard'),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("rapports/", views.rapports_view, name="rapports"),
    path("rapports/pdf/", views.rapports_pdf, name="rapports_pdf"),


    path('mouvement/<int:pk>/confirmer/', views.confirmer_reception, name='confirmer_reception'),
    path("entrepots/", views.liste_entrepots, name="liste_entrepots"),
    path("entrepots/ajouter/", views.ajouter_entrepot, name="ajouter_entrepot"),
    path("entrepots/<int:pk>/", views.detail_entrepot, name="detail_entrepot"),
    path("entrepots/<int:pk>/modifier/", views.modifier_entrepot, name="modifier_entrepot"),
    path("entrepots/<int:pk>/supprimer/", views.supprimer_entrepot, name="supprimer_entrepot"),
    path('entrepots/<int:pk>/sortie/', views.sortie_produit, name='sortie_produit'),


    path("entrepots-par-wilaya/", views.entrepots_par_wilaya, name="entrepots_par_wilaya"),


    path("produits/", views.liste_produits, name="liste_produits"),
    path("produits/ajouter/", views.ajouter_produit, name="ajouter_produit"),
    path("produits/<int:pk>/modifier/", views.modifier_produit, name="modifier_produit"),
    path("produits/<int:pk>/supprimer/", views.supprimer_produit, name="supprimer_produit"),


    path("catalogue/", views.liste_produit_catalogue, name="catalogue_produits"),


    path("mouvements/", views.mouvements_list, name="mouvements_list"),
    path("entrepots/<int:pk>/mouvement/", views.ajouter_mouvement_entrepot, name="ajouter_mouvement_entrepot"),

    path(
        "produits/import-excel/",
        views.import_produits_excel,
        name="import_excel"
    ),
    path(
        "produits/catalogue/ajouter/",
        views.ajouter_produit_catalogue,
        name="ajouter_produit_catalogue"
    ),


    path("register/", views.register, name="register"),
    # ... (الأكواد السابقة)

    # تأكد من تعديل الأسماء (name) لتطابق ما نستخدمه في القوالب
    path('gestion/demandes-produits/', views.admin_liste_demandes, name='admin_liste_demandes_produits'),

    path('gestion/demande-produit/approuver/<int:pk>/', views.approuver_demande, name='approuver_demande_produit'),
    path('gestion/demande-produit/rejeter/<int:pk>/', views.rejeter_demande, name='rejeter_demande_produit'),

    # الرابط الخاص بطلبات المستودعات (إن وجد)


    path('gestion-demandes/rejeter/<int:pk>/', views.rejeter_demande, name='rejeter_demande'),
    path('entrepots/demander/', views.envoyer_demande_entrepot, name='envoyer_demande_entrepot'),
    path('gestion-demandes/', views.admin_liste_demandes, name='admin_liste_demandes'),
    path('gestion-demandes/approuver/<int:pk>/', views.approuver_demande, name='approuver_demande'),

    # --- نظام طلب المنتجات الجديد ---

    # 1. إرسال الطلب من قبل المسير
    path('demande-produit/envoyer/', views.envoyer_demande_produit, name='envoyer_demande_produit'),

    # 2. قائمة الطلبات للمدير (استخدمنا اسم "management" لتجنب تعارض الـ admin)
    path('management/demandes/', views.admin_liste_demandes, name='admin_liste_demandes_produits'),

    # 3. قبول ورفض الطلبات (تأكد أن الأسماء تطابق القالب و الـ View)
    path('management/approuver/<int:pk>/', views.approuver_demande_produit, name='approuver_demande_produit'),
    path('management/rejeter/<int:pk>/', views.rejeter_demande, name='rejeter_demande_produit'),
    path('management/demande/rejeter/<int:pk>/', views.rejeter_demande_produit, name='rejeter_demande_produit'),
    # الرابط القديم لطلب المستودع (اتركه كما هو إذا كنت تستخدمه)
    path('mes-demandes/', views.mes_demandes, name='mes_demandes'),
    path('api/demandes/', DemandeListCreateAPI.as_view(), name='api_demandes'),
    path('api/dashboard-stats/', DashboardStatsAPIView.as_view(), name='dashboard-stats'),
    path('api/entrepots/', EntrepotListAPIView.as_view(), name='api_liste_entrepots'),
    path('api/entrepots/<int:pk>/', EntrepotDetailAPIView.as_view(), name='api_detail_entrepot'),
    path('api/mouvements/', MouvementListAPIView.as_view(), name='api-mouvements'),

    # رابط تأكيد الاستلام للـ API (يجب أن يكون هنا أيضاً)
    path('api/mouvements/<int:id>/confirm/', api_views.ConfirmMovementAPIView.as_view(), name='api-confirm-mouvement'),
# warehouse/urls.py
    path('api/demandes/entrepot/', api_views.CreateDemandeEntrepotAPI.as_view(), name='api_create_demande_entrepot'),
    # أضف هذا المسار لإنشاء طلب المنتج
    path('api/demandes/produit/', api_views.CreateDemandeProduitAPI.as_view(), name='api_create_demande_produit'),

    # تأكد أن رابط الكتالوج مكتوب هكذا (لاحظ وجود api في المسار للتمييز)
    path('api/catalogue-produits/', views.api_liste_produit_catalogue, name='api_catalogue_list'),
    path('api/catalogue/', views.api_catalogue_list, name='api_catalogue_list'),
# روابط الـ API الخاصة بلوحة تحكم المدير في Flutter
    path('api/admin/demandes/', api_views.AdminDemandesListAPIView.as_view(), name='api_admin_demandes'),
    path('api/admin/demandes/decision/', api_views.AdminProcessDecisionAPIView.as_view(), name='api_admin_decision'),
# داخل urlpatterns في ملف warehouse/urls.py
    path('api/my-demandes/', api_views.MyDemandesAPIView.as_view(), name='api_my_demandes'),
    path('api/entrepot/<int:pk>/add-movement/', api_views.AddMovementAPIView.as_view(), name='api_add_movement'),
    path('api/entrepot/<int:pk>/sortie-client/', api_views.SortieProduitClientAPIView.as_view(), name='api_sortie_client'),
    path('api/user-info/', api_views.UserInfoAPIView.as_view(), name='api_user_info'),
    path('api/register/', api_views.api_register, name='api_register'),
]
