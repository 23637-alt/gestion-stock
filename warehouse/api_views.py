
from django.contrib.auth import authenticate

from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    DemandeEntrepot, DemandeProduit, Entrepot,
    Produit, MouvementStock, ProduitAutorise
)
from .serializers import (
    DemandeEntrepotSerializer, DemandeProduitSerializer,
    EntrepotSerializer, ProduitSerializer, MouvementSerializer
)


# --- 1. نظام تسجيل الدخول (Authentication) ---

@api_view(['POST'])
def login_view(request):
    username = request.data.get('username')
    password = request.data.get('password')
    user = authenticate(username=username, password=password)

    if user:
        refresh = RefreshToken.for_user(user)
        role = 'user'
        if user.is_superuser or user.groups.filter(name='Direction').exists():
            role = 'admin'
        elif user.groups.filter(name='Gestionnaire Entrepot').exists():
            role = 'gestionnaire'

        return Response({
            'access': str(refresh.access_token),
            'role': role,
            'username': user.username
        })
    return Response({'error': 'Identifiants invalides'}, status=status.HTTP_401_UNAUTHORIZED)


# --- 2. إحصائيات لوحة التحكم (Dashboard) ---
class DemandeListCreateAPI(generics.ListCreateAPIView):
    serializer_class = DemandeEntrepotSerializer

    def get_queryset(self):
        # الموبايل سيعرض فقط طلبات المستخدم المسجل حالياً
        return DemandeEntrepot.objects.filter(utilisateur=self.request.user)

    def perform_create(self, serializer):
        # ربط الطلب تلقائياً بالمستخدم الذي أرسله من الهاتف
        serializer.save(utilisateur=self.request.user)






from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db import connection
import json

class DashboardStatsAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        entrepot_id = request.query_params.get('entrepot')
        p_entrepot_id = int(entrepot_id) if entrepot_id and entrepot_id.isdigit() else None

        with connection.cursor() as cursor:
            cursor.execute("SELECT * FROM get_user_dashboard_stats(%s, %s)", [request.user.id, p_entrepot_id])
            row = cursor.fetchone()

            def parse_json(data):
                if isinstance(data, str):
                    return json.loads(data)
                return data if data is not None else []

            # معالجة البيانات المستخرجة من الدالة
            repartition = parse_json(row[0])
            top_products = parse_json(row[1])
            alerts = parse_json(row[2])
            totals = parse_json(row[3]) if row[3] else {'valeur_globale': 0, 'count_entrepots': 0}

        return Response({
            "valeur_totale": totals.get('valeur_globale', 0),
            "nombre_entrepots": totals.get('count_entrepots', 0),
            "repartition_stock": repartition, # للرسم البياني الدائري
            "produits_top": top_products,      # للرسم البياني الأعمدة
            "alertes": alerts,                 # لقائمة التنبيهات
        })


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.db.models import Count, Sum, Q
from .models import Entrepot, Produit, MouvementStock
from .serializers import EntrepotSerializer, ProduitSerializer, MouvementSerializer


class EntrepotListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        entrepots = Entrepot.objects.annotate(
            produits_count=Count('produits'),
            total_quantite=Sum("produits__quantite")
        ).order_by("nom")

        # منطق التصفية للمسيرين
        if user.groups.filter(name='Gestionnaire Entrepot').exists() and not user.is_superuser:
            entrepots = entrepots.filter(gestionnaire=user)

        serializer = EntrepotSerializer(entrepots, many=True)
        return Response(serializer.data)


# warehouse/api_views.py

class EntrepotDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            entrepot = Entrepot.objects.get(pk=pk)
            produits = Produit.objects.filter(entrepot=entrepot).select_related("produit_autorise")

            # جلب آخر 10 حركات
            mouvements = MouvementStock.objects.filter(
                Q(entrepot_destination=entrepot) | Q(entrepot_source=entrepot)
            ).order_by("-date_mouvement")[:10]

            return Response({
                "entrepot": EntrepotSerializer(entrepot).data,
                "produits": ProduitSerializer(produits, many=True).data,
                "mouvements": MouvementSerializer(mouvements, many=True).data,
                "stats": {
                    # استخدام الحقول الصحيحة للمخطط البياني
                    "labels": [p.produit_autorise.nom for p in produits],
                    "quantities": [float(p.quantite) for p in produits],
                    "stock_min_levels": [float(p.stock_min) for p in produits],
                }
            })
        except Entrepot.DoesNotExist:
            return Response({"error": "Entrepot non trouvé"}, status=status.HTTP_404_NOT_FOUND)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q
from .models import MouvementStock, Entrepot
from .serializers import MouvementSerializer


class MouvementListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        search = request.GET.get('search', '')

        mouvements = MouvementStock.objects.select_related(
            'produit__produit_autorise',
            'entrepot_source',
            'entrepot_destination'
        ).order_by('-date_mouvement')

        # فلترة حسب الصلاحيات
        is_gestionnaire = user.groups.filter(name='Gestionnaire Entrepot').exists()
        if is_gestionnaire and not user.is_superuser:
            mes_entrepots = Entrepot.objects.filter(gestionnaire=user)
            mouvements = mouvements.filter(
                Q(entrepot_source__in=mes_entrepots) |
                Q(entrepot_destination__in=mes_entrepots)
            ).distinct()

        if search:
            mouvements = mouvements.filter(
                Q(produit__produit_autorise__nom__icontains=search) |
                Q(notes__icontains=search)
            )

        # إضافة type_display
        results = []
        for m in mouvements:
            data = MouvementSerializer(m).data

            # تحديد نوع العرض بناءً على دور المستخدم
            if m.type_mouvement == 'TRANSFERT' or (m.entrepot_source and m.entrepot_destination):
                if is_gestionnaire and m.entrepot_destination and m.entrepot_destination.gestionnaire == user:
                    data['type_display'] = "Entrée (Transfert)"
                else:
                    data['type_display'] = "Transfert (Sortie)"
            else:
                data['type_display'] = m.get_type_mouvement_display()

            results.append(data)

        return Response(results, status=200)
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import MouvementStock

class ConfirmMovementAPIView(APIView):
    def post(self, request, id):
        try:
            mouvement = MouvementStock.objects.get(id=id)
            mouvement.statut = 'COMPLETED' # أو المنطق الخاص بك
            mouvement.save()
            return Response({"status": "success"})
        except MouvementStock.DoesNotExist:
            return Response({"error": "Not found"}, status=404)
from django.http import JsonResponse

def api_liste_produit_catalogue(request):
    produits = ProduitAutorise.objects.all().values('id', 'nom', 'prix_base')
    return JsonResponse(list(produits), safe=False)
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from .models import DemandeProduit, DemandeEntrepot, ProduitAutorise, Entrepot

# في api_views.py
from rest_framework.response import Response
from rest_framework.views import APIView


class DemandeListAPIView(APIView):
    def get(self, request):
        # تأكد من تحويل الكائنات إلى قائمة من القواميس (Dictionaries)
        demandes_p = DemandeProduit.objects.filter(gestionnaire=request.user)
        data_p = [{
            "id": d.id,
            "produit_nom": str(d.produit_autorise.nom),  # تأكد من أنه نص
            "quantite": int(d.quantite),  # تأكد من أنه رقم صحيح
            "statut": str(d.statut),
            "date_demande": d.date_demande.isoformat()
        } for d in demandes_p]

        # كرر نفس الأمر للمستودعات
        demandes_e = DemandeEntrepot.objects.filter(utilisateur=request.user)
        data_e = [{
            "id": d.id,
            "nom_entrepot": str(d.nom_entrepot),
            "wilaya": str(d.wilaya),
            "statut": str(d.statut),
            "date_demande": d.date_demande.isoformat()
        } for d in demandes_e]

        return Response({
            "demandes_produits": data_p,  # يجب أن تكون List
            "demandes_entrepots": data_e  # يجب أن تكون List
        })

# 2. إرسال طلب مستودع جديد عبر الـ API
class CreateDemandeEntrepotAPI(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        nom = request.data.get('nom_entrepot')
        wilaya = request.data.get('wilaya')

        if nom and wilaya:
            demande = DemandeEntrepot.objects.create(
                utilisateur=request.user,
                nom_entrepot=nom,
                wilaya=wilaya,
                statut='PENDING'
            )
            return Response({"message": "Demande créée"}, status=status.HTTP_201_CREATED)
        return Response({"error": "Champs manquants"}, status=status.HTTP_400_BAD_REQUEST)


class CreateDemandeProduitAPI(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        produit_id = request.data.get('produit_id')
        entrepot_id = request.data.get('entrepot_id')
        quantite = request.data.get('quantite')

        try:
            produit_aut = ProduitAutorise.objects.get(id=produit_id)
            entrepot = Entrepot.objects.get(id=entrepot_id)

            DemandeProduit.objects.create(
                gestionnaire=request.user,
                produit_autorise=produit_aut,
                entrepot=entrepot,
                quantite=quantite,
                statut='PENDING'
            )
            return Response({"message": "Demande de produit créée"}, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import DemandeProduit, DemandeEntrepot
from .serializers import DemandeProduitSerializer, DemandeEntrepotSerializer  # تأكد من وجودهم


class AdminDemandesListAPIView(APIView):
    def get(self, request):
        # جلب الطلبات المعلقة فقط (أو الكل حسب رغبتك)
        produits = DemandeProduit.objects.filter(statut='PENDING')
        entrepots = DemandeEntrepot.objects.filter(statut='PENDING')

        return Response({
            'demandes_produits': DemandeProduitSerializer(produits, many=True).data,
            'demandes_entrepots': DemandeEntrepotSerializer(entrepots, many=True).data
        })


class AdminProcessDecisionAPIView(APIView):
    def post(self, request):
        type_demande = request.data.get('type')  # 'produit' أو 'entrepot'
        id_demande = request.data.get('id')
        action = request.data.get('action')  # 'approve' أو 'reject'

        try:
            if type_demande == 'produit':
                demande = DemandeProduit.objects.get(id=id_demande)
            else:
                demande = DemandeEntrepot.objects.get(id=id_demande)

            if action == 'approve':
                demande.statut = 'APPROVED'  # تأكد من اسم الحالة في الـ Model عندك
            else:
                demande.statut = 'REJECTED'

            demande.save()
            return Response({'status': 'success'}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .models import DemandeProduit, DemandeEntrepot, Produit, MouvementStock
from django.db import transaction

@api_view(['POST'])
@permission_classes([IsAdminUser])
def admin_process_decision_api(request):
    type_demande = request.data.get('type') # 'produit' أو 'entrepot'
    id_demande = request.data.get('id')
    action = request.data.get('action') # 'approve' أو 'reject'

    try:
        with transaction.atomic():
            if type_demande == 'produit':
                demande = get_object_or_404(DemandeProduit, pk=id_demande)
                if action == 'approve':
                    # نفس المنطق الذي أرسلته أنت
                    produit_obj, _ = Produit.objects.get_or_create(
                        produit_autorise=demande.produit_autorise,
                        entrepot=demande.entrepot,
                        defaults={'quantite': 0}
                    )
                    MouvementStock.objects.create(
                        produit=produit_obj,
                        quantite=demande.quantite,
                        entrepot_destination=demande.entrepot,
                        type_mouvement='ENTREE',
                        statut='COMPLETED',
                        notes=f"Approuvé via Mobile (Demande de {demande.gestionnaire.username})"
                    )
                    demande.statut = 'approuvee'
                else:
                    demande.statut = 'rejetee'
                demande.save()

            elif type_demande == 'entrepot':
                demande = get_object_or_404(DemandeEntrepot, pk=id_demande)
                demande.statut = 'APPROVED' if action == 'approve' else 'REJECTED'
                demande.save()

            return Response({'status': 'success', 'message': 'Decision saved'})
    except Exception as e:
        return Response({'status': 'error', 'message': str(e)}, status=400)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import DemandeProduit, DemandeEntrepot
from .serializers import DemandeProduitSerializer, DemandeEntrepotSerializer


class MyDemandesAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # جلب طلبات المنتجات الخاصة بالمستخدم الحالي
        produits = DemandeProduit.objects.filter(gestionnaire=request.user).order_by('-date_demande')
        # جلب طلبات المستودعات الخاصة بالمستخدم الحالي
        entrepots = DemandeEntrepot.objects.filter(utilisateur=request.user).order_by('-date_demande')

        return Response({
            'demandes_produits': DemandeProduitSerializer(produits, many=True).data,
            'demandes_entrepots': DemandeEntrepotSerializer(entrepots, many=True).data
        })


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from django.db import transaction
from .models import Entrepot, Produit, MouvementStock
from .serializers import MouvementSerializer  # افترض وجوده


class AddMovementAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        entrepot = get_object_or_404(Entrepot, pk=pk)
        user = request.user

        # 1. فحص الصلاحيات (نفس منطق الكود الأصلي)
        is_direction = user.groups.filter(name="Direction").exists()
        is_logistique = user.groups.filter(name="Logistique").exists()

        if is_logistique and not user.is_superuser:
            return Response({"error": "صلاحيات اللوجستيك للرقابة فقط."}, status=status.HTTP_403_FORBIDDEN)

        if not (user.is_superuser or is_direction or user == entrepot.gestionnaire):
            return Response({"error": "غير مصرح لك بإدارة هذا المستودع."}, status=status.HTTP_403_FORBIDDEN)

        # 2. استخراج البيانات من الطلب (JSON)
        produit_id = request.data.get("produit_id")
        dest_id = request.data.get("entrepot_destination_id")
        quantite = int(request.data.get("quantite", 0))
        notes = request.data.get("notes", "")

        produit = get_object_or_404(Produit, pk=produit_id, entrepot=entrepot)

        # 3. التحقق من المنطق
        if quantite <= 0 or quantite > produit.quantite:
            return Response({"error": "كمية غير صالحة أو مخزن غير كافٍ."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                type_mvt = 'TRANSFERT' if dest_id else 'SORTIE'

                mvt = MouvementStock.objects.create(
                    produit=produit,
                    quantite=quantite,
                    entrepot_source=entrepot,
                    entrepot_destination=Entrepot.objects.get(pk=dest_id) if dest_id else None,
                    type_mouvement=type_mvt,
                    notes=f"{notes} (Via Mobile: {user.username})",
                    statut='PENDING' if dest_id else 'COMPLETED'
                )

                if not dest_id:  # إذا كان خروج نهائي اخصم فوراً
                    produit.quantite -= quantite
                    produit.save()

            return Response({"message": f"تم تسجيل {type_mvt} بنجاح"}, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

class SortieProduitClientAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        entrepot = get_object_or_404(Entrepot, pk=pk)
        user = request.user

        # 1. فحص الصلاحيات (المنع للوجستيك والسماح للمسير والإدارة)
        is_direction = user.groups.filter(name="Direction").exists()
        is_logistique = user.groups.filter(name="Logistique").exists()

        if is_logistique and not user.is_superuser:
            return Response({"error": "غير مسموح لمسؤولي اللوجستيك بتسجيل خروج سلع."}, status=403)

        if not (user.is_superuser or is_direction or user == entrepot.gestionnaire):
            return Response({"error": "لا تملك صلاحية إدارة هذا المستودع."}, status=403)

        # 2. استخراج بيانات الزبون والمنتج
        client = request.data.get("client_name")
        vehicule = request.data.get("vehicule", "Non spécifié")
        produit_id = request.data.get("produit_id")
        quantite = int(request.data.get("quantite", 0))

        produit = get_object_or_404(Produit, id=produit_id, entrepot=entrepot)

        # 3. المنطق التجاري
        if quantite <= 0 or quantite > produit.quantite:
            return Response({"error": "الكمية المطلوبة غير متوفرة أو خاطئة."}, status=400)

        try:
            with transaction.atomic():
                # توثيق ملاحظات الخروج
                notes_sortie = f"SORTIE CLIENT: {client} | Véhicule: {vehicule} (Par: {user.username})"

                # إنشاء سجل الحركة
                MouvementStock.objects.create(
                    produit=produit,
                    quantite=quantite,
                    entrepot_source=entrepot,
                    type_mouvement='SORTIE',
                    notes=notes_sortie,
                    statut='COMPLETED'
                )

                # تحديث المخزن فوراً
                produit.quantite -= quantite
                produit.save()

            return Response({"message": f"تم تسجيل خروج السلعة للزبون {client} بنجاح"}, status=201)
        except Exception as e:
            return Response({"error": str(e)}, status=400)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Entrepot


class UserInfoAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        groups = list(user.groups.values_list('name', flat=True))

        # 1. تحديد الدور بدقة بناءً على طلبك
        role = 'logistique'  # الدور الافتراضي (مشاهدة فقط)

        if user.is_superuser or 'Direction' in groups:
            role = 'direction'  # تحكم كامل
        elif 'Gestionnaire Entrepot' in groups:
            role = 'gestionnaire'  # تحكم محصور (خروج، تحويل، طلب)
        elif 'Logistique' in groups or 'Responsable Logistique' in groups:
            role = 'logistique'  # مشاهدة فقط

        # 2. جلب قائمة المستودعات المسموح بإدارتها للمسير
        mes_entrepots_ids = []
        if role == 'gestionnaire':
            mes_entrepots_ids = list(Entrepot.objects.filter(
                gestionnaire=user
            ).values_list('id', flat=True))
        elif role == 'direction':
            # المدير يملك صلاحية على جميع المستودعات
            mes_entrepots_ids = list(Entrepot.objects.values_list('id', flat=True))

        return Response({
            'username': user.username,
            'role': role,  # 'direction', 'gestionnaire', 'logistique'
            'mes_entrepots': mes_entrepots_ids,  # قائمة ID المستودعات المسموحة
            'is_superuser': user.is_superuser
        })


# views.py
import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.models import User, Group


@csrf_exempt  # نلغي CSRF مؤقتاً لتسهيل الاتصال من التطبيق (في الإنتاج استخدم Token Authentication)
def api_register(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            username = data.get('username')
            email = data.get('email')
            password = data.get('password')
            password_confirm = data.get('password_confirm')

            # 1. التحقق من تطابق كلمة المرور
            if password != password_confirm:
                return JsonResponse({'success': False, 'message': 'Les mots de passe ne correspondent pas.'},
                                    status=400)

            # 2. التحقق من وجود المستخدم
            if User.objects.filter(username=username).exists():
                return JsonResponse({'success': False, 'message': "Ce nom d'utilisateur est déjà pris."}, status=400)

            # 3. إنشاء المستخدم
            user = User.objects.create_user(username=username, email=email, password=password)

            # تعيين الصلاحيات كما في كودك الأصلي
            user.is_staff = True
            group, _ = Group.objects.get_or_create(name='Gestionnaire Entrepot')
            user.groups.add(group)
            user.save()

            return JsonResponse({'success': True, 'message': 'Compte créé avec succès !'})

        except Exception as e:
            return JsonResponse({'success': False, 'message': f'Erreur serveur: {str(e)}'}, status=500)

    return JsonResponse({'success': False, 'message': 'Méthode non autorisée'}, status=405)