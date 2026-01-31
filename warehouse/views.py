
from .models import Entrepot, ProduitAutorise, DemandeProduit

from django.http import JsonResponse, HttpResponse
from django.core.exceptions import PermissionDenied, ValidationError


import openpyxl


from .forms import (
    ProduitForm,
    ImportProduitExcelForm, ProduitAutoriseForm
)


def has_group(user):

    return user.groups.exists() or user.is_superuser



def is_logistique(user):
    if user.groups.filter(name='Responsable Logistique').exists() or user.is_superuser:
        return True
    raise PermissionDenied


def is_direction(user):
    if user.groups.filter(name='Direction').exists() or user.is_superuser:
        return True
    raise PermissionDenied


def is_gestionnaire(user):
    if user.groups.filter(name='Gestionnaire Entrepot').exists() or user.is_superuser:
        return True
    raise PermissionDenied


def admin_required(user):

    if user.is_superuser or user.groups.filter(name='Responsable Logistique').exists():
        return True
    raise PermissionDenied



from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User, Group

@receiver(post_save, sender=User)
def set_default_group(sender, instance, created, **kwargs):
    if created:
        instance.is_staff = True
        group, _ = Group.objects.get_or_create(name='Gestionnaire Entrepot')
        instance.groups.add(group)
        instance.save()



from django.contrib.auth.models import User, Group



def register(request):
    if request.method == "POST":
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        password_confirm = request.POST.get('password_confirm')


        if password != password_confirm:
            messages.error(request, "Les mots de passe ne correspondent pas.", extra_tags='register')
            return render(request, "login.html", {"register_mode": True})


        if User.objects.filter(username=username).exists():
            messages.error(request, "Ce nom d'utilisateur est déjà pris.", extra_tags='register')
            return render(request, "login.html", {"register_mode": True})

        try:

            user = User.objects.create_user(username=username, email=email, password=password)

            user.is_staff = True
            group, _ = Group.objects.get_or_create(name='Gestionnaire Entrepot')
            user.groups.add(group)
            user.save()

            messages.success(request, "Compte créé ! Connectez-vous.", extra_tags='register')
            return redirect("account_login")


        except Exception as e:
            messages.error(request, f"Erreur : {str(e)}", extra_tags='register')
            return render(request, "login.html", {"register_mode": True})

    return render(request, "login.html")

from django.contrib.auth.decorators import login_required, user_passes_test
from django.utils import timezone

from django.core.serializers.json import DjangoJSONEncoder


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def dashboard(request):
    entrepot_id = request.GET.get('entrepot')
    p_entrepot_id = int(entrepot_id) if entrepot_id and entrepot_id.isdigit() else None

    with connection.cursor() as cursor:
        cursor.execute("SELECT * FROM get_user_dashboard_stats(%s, %s)", [request.user.id, p_entrepot_id])
        row = cursor.fetchone()


        def parse_json(data):
            if isinstance(data, str):
                return json.loads(data)
            return data if data is not None else []

        repartition = parse_json(row[0])
        top_products = parse_json(row[1])
        alerts = parse_json(row[2])
        totals = parse_json(row[3]) if row[3] else {'valeur_globale': 0, 'count_entrepots': 0}


    valeur_globale = totals.get('valeur_globale', 0) if isinstance(totals, dict) else 0
    count_entrepots = totals.get('count_entrepots', 0) if isinstance(totals, dict) else 0

    if request.user.is_superuser:
        available_entrepots = Entrepot.objects.all()
    else:
        available_entrepots = Entrepot.objects.filter(gestionnaire=request.user)

    context = {
        "all_entrepots": available_entrepots,
        "total_entrepots": count_entrepots,
        "valeur_totale_globale": valeur_globale,
        "total_mouvements_recent": MouvementStock.objects.filter(
            Q(entrepot_destination_id__in=available_entrepots) |
            Q(entrepot_source_id__in=available_entrepots)
        ).count(),

        "repartition_stock_data_json": json.dumps(repartition, cls=DjangoJSONEncoder),
        "top_moved_products_json": json.dumps(top_products, cls=DjangoJSONEncoder),
        "alertes_inventory": alerts,
    }
    return render(request, "warehouse/dashboard.html", context)



from django.db import connection
from django.db.models import Count, Sum

from .forms import EntrepotForm
# views.py
from .forms import WILAYAS_MAURITANIE
@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def liste_entrepots(request):
    user = request.user
    entrepots = Entrepot.objects.annotate(
        produits_count=Count('produits'),
        total_quantite=Sum("produits__quantite")
    ).order_by("nom")
    demandes = DemandeEntrepot.objects.filter(utilisateur=user).order_by('-id')
    if user.groups.filter(name='Gestionnaire Entrepot').exists() and not user.is_superuser:
        entrepots = entrepots.filter(gestionnaire=user)

    return render(request, "warehouse/liste_entrepots.html", {
        "entrepots": entrepots,
        "demandes": demandes,
        "wilayas": WILAYAS_MAURITANIE
    })

import json
from django.contrib.auth.decorators import login_required, user_passes_test



@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def detail_entrepot(request, pk):

    entrepot = get_object_or_404(Entrepot, pk=pk)

    produits = Produit.objects.filter(entrepot=entrepot).select_related("produit_autorise")


    produits_autorises = ProduitAutorise.objects.all().order_by("nom")


    labels = [p.produit_autorise.nom for p in produits]
    quantities = [int(p.quantite) for p in produits]
    total_quantite = sum(quantities) if quantities else 0


    mouvements_historique = MouvementStock.objects.filter(
        Q(entrepot_destination=entrepot) | Q(entrepot_source=entrepot)
    ).select_related(
        "produit__produit_autorise",
        "entrepot_source",
        "entrepot_destination"
    ).order_by("-date_mouvement")[:10]


    return render(request, "warehouse/detail_entrepot.html", {
        "entrepot": entrepot,
        "produits": produits,
        "produits_autorises": produits_autorises,  # Ajouté pour le modal
        "labels_json": json.dumps(labels),
        "quantities_json": json.dumps(quantities),
        "total_quantite": total_quantite,
        "mouvements_historique": mouvements_historique,
    })


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def ajouter_entrepot(request):
    if request.method == "POST":
        form = EntrepotForm(request.POST)
        if form.is_valid():

            entrepot = form.save(commit=False)


            entrepot.gestionnaire = request.user


            entrepot.capacite_max = 100000


            entrepot.save()

            messages.success(request, "L'entrepôt a été créé avec succès.")
            return redirect('warehouse:liste_entrepots')
        else:

            print(form.errors)
            messages.error(request, "Veuillez vérifier les informations saisies.")
    else:
        form = EntrepotForm()

    return render(request, "warehouse/ajouter_entrepot.html", {"form": form})

@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def modifier_entrepot(request, pk):
    entrepot = get_object_or_404(Entrepot, pk=pk)
    if request.method == "POST":
        form = EntrepotForm(request.POST, instance=entrepot)
        if form.is_valid():
            form.save()
            messages.success(request, "Les données de l'entrepôt ont été mises à jour.")
            return redirect("warehouse:liste_entrepots")
    else:
        form = EntrepotForm(instance=entrepot)
    return render(request, "warehouse/modifier_entrepot.html", {"form": form})


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def supprimer_entrepot(request, pk):

    if request.method != "POST":
        raise PermissionDenied

    entrepot = get_object_or_404(Entrepot, pk=pk)
    with transaction.atomic():

        MouvementStock.objects.filter(Q(entrepot_source=entrepot) | Q(entrepot_destination=entrepot)).delete()

        Produit.objects.filter(entrepot=entrepot).delete()

        entrepot.delete()

    messages.warning(request, "Le dépôt et toutes les données qui y sont liées ont été supprimés.")
    return redirect("warehouse:liste_entrepots")

@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def liste_produits(request):
    user = request.user
    produits = Produit.objects.select_related("produit_autorise", "entrepot")

    if user.groups.filter(name='Gestionnaire Entrepot').exists() and not user.is_superuser:
        produits = produits.filter(entrepot__gestionnaire=user)


    produits = produits.order_by("entrepot__nom", "produit_autorise__nom")
    return render(request, "warehouse/liste_produits.html", {"produits": produits})


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def ajouter_produit(request):

    produits_autorises = ProduitAutorise.objects.all().order_by("nom")
    entrepots = Entrepot.objects.all().order_by("nom")


    wilayas_dispo = Entrepot.objects.values_list("ville", flat=True).distinct()
    choices_wilaya = [(w, w) for w in wilayas_dispo]

    if request.method == "POST":
        p_id = request.POST.get('produit_autorise')
        e_id = request.POST.get('entrepot')
        q_val = request.POST.get('quantite')

        if p_id and e_id and q_val:
            try:
                with transaction.atomic():

                    produit, created = Produit.objects.get_or_create(
                        produit_autorise_id=p_id,
                        entrepot_id=e_id,
                        defaults={'quantite': 0, 'stock_min': 10}
                    )
                    MouvementStock.objects.create(
                        produit=produit,
                        quantite=int(q_val),
                        entrepot_destination_id=e_id,
                        type_mouvement='ENTREE',
                        statut='COMPLETED',
                        notes="Ajout via Interface (Sync Trigger)"
                    )

                messages.success(request, f"Stock mis à jour avec succès (+{q_val}).")
                return redirect("warehouse:ajouter_produit")

            except Exception as e:
                messages.error(request, f"Erreur lors de l'ajout : {str(e)}")


    form = ProduitForm()
    if "wilaya" in form.fields:
        form.fields["wilaya"].choices = choices_wilaya

    context = {
        "form": form,
        "produits_autorises": produits_autorises,
        "entrepots": entrepots,
        "wilayas_dispo": wilayas_dispo,
    }

    return render(request, "warehouse/ajouter_produit.html", context)
@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def modifier_produit(request, pk):
    """تعديل بيانات منتج مع معالجة فرق الكمية أو تغيير المستودع آلياً"""
    produit = get_object_or_404(Produit, pk=pk)
    old_qte = int(produit.quantite)
    old_entrepot = produit.entrepot

    if request.method == "POST":
        form = ProduitForm(request.POST, instance=produit)
        wilayas_dispo = list(Entrepot.objects.values_list("ville", flat=True).distinct())
        form.fields["wilaya"].choices = [(w, w) for w in wilayas_dispo]

        if form.is_valid():
            with transaction.atomic():
                produit = form.save()
                new_qte = int(produit.quantite)

                # 1. تسجيل تعديل الكمية (Ajustement) إذا تغير الرقم
                diff = new_qte - old_qte
                if diff != 0:
                    MouvementStock.objects.create(
                        produit=produit,
                        quantite=abs(diff),
                        entrepot_destination=produit.entrepot if diff > 0 else None,
                        entrepot_source=produit.entrepot if diff < 0 else None,
                        notes="Ajustement automatique (modification produit)"
                    )

                # 2. تسجيل تحويل المخزن تلقائياً إذا تم تغيير المستودع في النموذج
                if produit.entrepot != old_entrepot:
                    MouvementStock.objects.create(
                        produit=produit,
                        quantite=new_qte,
                        entrepot_source=old_entrepot,
                        entrepot_destination=produit.entrepot,
                        notes="Transfert automatique (changement entrepôt)"
                    )

            messages.success(request, "Produit mis à jour avec succès.")
            return redirect("warehouse:liste_produits")
    else:
        form = ProduitForm(instance=produit)
        wilayas_dispo = list(Entrepot.objects.values_list("ville", flat=True).distinct())
        form.fields["wilaya"].choices = [(w, w) for w in wilayas_dispo]

    return render(request, "warehouse/modifier_produit.html", {"form": form})


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def supprimer_produit(request, pk):
    """حذف المنتج مع سجلاته لضمان سلامة قاعدة البيانات"""
    if request.method != "POST":
        raise PermissionDenied

    produit = get_object_or_404(Produit, pk=pk)
    with transaction.atomic():
        # حذف الحركات المرتبطة أولاً (Foreign Key constraint)
        MouvementStock.objects.filter(produit=produit).delete()
        produit.delete()

    messages.success(request, "Produit supprimé du stock.")
    return redirect("warehouse:liste_produits")

from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from .models import MouvementStock, Entrepot, ProduitAutorise


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def mouvements_list(request):
    user = request.user
    # جلب الحركات مع العلاقات المرتبطة لتحسين الأداء
    mouvements = MouvementStock.objects.select_related(
        "produit__produit_autorise",
        "entrepot_source",
        "entrepot_destination"
    ).order_by("-date_mouvement")

    # 1. تحديد صلاحيات المستودعات
    is_gestionnaire = user.groups.filter(name='Gestionnaire Entrepot').exists() and not user.is_superuser
    mes_entrepots = Entrepot.objects.none()

    if is_gestionnaire:
        mes_entrepots = Entrepot.objects.filter(gestionnaire=user)
        # فلترة الحركات لتظهر فقط ما يخص مستودعات المدير (سواء كان مصدر أو وجهة)
        mouvements = mouvements.filter(
            Q(entrepot_source__in=mes_entrepots) | Q(entrepot_destination__in=mes_entrepots)
        ).distinct()

    # 2. معالجة البحث والفلترة (GET)
    produit_id = request.GET.get("produit")
    date_min = request.GET.get("date_min")
    date_max = request.GET.get("date_max")
    search = request.GET.get("search")

    if produit_id:
        mouvements = mouvements.filter(produit__produit_autorise_id=produit_id)
    if date_min:
        mouvements = mouvements.filter(date_mouvement__date__gte=date_min)
    if date_max:
        mouvements = mouvements.filter(date_mouvement__date__lte=date_max)
    if search:
        mouvements = mouvements.filter(
            Q(produit__produit_autorise__nom__icontains=search) |
            Q(notes__icontains=search) |
            Q(entrepot_source__nom__icontains=search) |
            Q(entrepot_destination__nom__icontains=search)
        )

    # 3. المنطق الذكي لعرض المسميات (Logic لعملية OREO وغيرها)
    for m in mouvements:
        # حالة التحويل (وجود مصدر ووجهة)
        if m.type_mouvement == 'TRANSFERT' or (m.entrepot_source and m.entrepot_destination):
            # إذا كان المستخدم مديراً وكان مستودعه هو "الوجهة"
            if is_gestionnaire and m.entrepot_destination in mes_entrepots:
                m.type_display = "Entrée (Transfert)"
                m.color_class = "success"  # أخضر لأنه استلام
            # إذا كان هو "المصدر" أو مستخدم عام (Superuser)
            else:
                m.type_display = "Transfert (Sortie)"
                m.color_class = "warning"  # برتقالي لأنه إرسال
        else:
            # الحركات العادية (دخول أو خروج مباشر)
            # تم استخدام get_type_mouvement_display() لأن اسم الحقل هو type_mouvement
            m.type_display = m.get_type_mouvement_display()
            m.color_class = "success" if m.type_mouvement == 'ENTREE' else "danger"

    # جلب قائمة المنتجات للفلتر في الصفحة
    produits = ProduitAutorise.objects.all().order_by("nom")

    return render(request, "warehouse/mouvements_list.html", {
        "mouvements": mouvements,
        "produits": produits,
        "is_gestionnaire": is_gestionnaire
    })


from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from .models import Entrepot, Produit, MouvementStock

@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def ajouter_mouvement_entrepot(request, pk):
    """
    تسجيل حركة (تحويل أو خروج) مقيدة بصلاحية صاحب المستودع أو المسؤولين.
    يتم منع مجموعة 'Logistique' من إجراء أي عمليات تعديل.
    """
    # 1. جلب المستودع أو إظهار 404
    entrepot = get_object_or_404(Entrepot, pk=pk)

    # 2. فحص الصلاحيات
    is_direction = request.user.groups.filter(name="Direction").exists()
    # إضافة فحص لمجموعة اللوجستيك
    is_logistique = request.user.groups.filter(name="Logistique").exists()

    # --- منع فريق اللوجستيك برمجياً ---
    if is_logistique and not request.user.is_superuser:
        messages.error(request, "صلاحياتك كمسؤول لوجستيك تتيح لك الرقابة فقط، لا يمكنك إجراء تحويلات أو حركات مخزنية.")
        return redirect('warehouse:detail_entrepot', pk=pk)

    # التحقق التقليدي: هل المستخدم هو صاحب المخزن؟ أو مدير عام؟ أو Superuser؟
    if not (request.user.is_superuser or is_direction or request.user == entrepot.gestionnaire):
        messages.error(request, f"Accès refusé. Vous n'êtes pas le gestionnaire de l'entrepôt {entrepot.nom}")
        return redirect('warehouse:dashboard')

    # 3. تجهيز البيانات للعرض
    produits = Produit.objects.filter(entrepot=entrepot).select_related("produit_autorise")
    entrepots_dest = Entrepot.objects.exclude(pk=entrepot.pk)

    if request.method == "POST":
        produit_id = request.POST.get("produit")
        dest_id = request.POST.get("entrepot_destination") or None
        notes = request.POST.get("notes", "")

        try:
            quantite = int(request.POST.get("quantite", 0))
        except ValueError:
            quantite = 0

        # تأكيد أن المنتج يتبع فعلياً لهذا المستودع (حماية من التلاعب بالـ ID)
        produit = get_object_or_404(Produit, pk=produit_id, entrepot=entrepot)

        # التحقق من المنطق التجاري
        if quantite <= 0:
            messages.error(request, "La quantité doit être supérieure à zéro.")
            return redirect("warehouse:ajouter_mouvement_entrepot", pk=pk)

        if quantite > produit.quantite:
            messages.error(request, f"Stock insuffisant. Disponible: {produit.quantite}")
            return redirect("warehouse:ajouter_mouvement_entrepot", pk=pk)

        try:
            with transaction.atomic():
                # تحديد نوع الحركة آلياً بناءً على وجود وجهة
                type_mvt = 'TRANSFERT' if dest_id else 'SORTIE'

                # إنشاء سجل الحركة
                MouvementStock.objects.create(
                    produit=produit,
                    quantite=quantite,
                    entrepot_source=entrepot,
                    entrepot_destination=Entrepot.objects.get(pk=dest_id) if dest_id else None,
                    type_mouvement=type_mvt,
                    notes=f"{notes} (Action par: {request.user.username})",
                    statut='PENDING' if dest_id else 'COMPLETED'
                )

                # الخصم من المخزون الحالي في حالة الخروج النهائي (SORTIE) فقط
                if not dest_id:
                    produit.quantite -= quantite
                    produit.save()

            messages.success(request, f"Mouvement {type_mvt} enregistré avec succès.")
            return redirect("warehouse:detail_entrepot", pk=pk)

        except Exception as e:
            messages.error(request, f"Erreur technique: {str(e)}")
            return redirect("warehouse:ajouter_mouvement_entrepot", pk=pk)

    return render(request, "warehouse/ajouter_mouvement_entrepot.html", {
        "entrepot": entrepot,
        "produits": produits,
        "entrepots_dest": entrepots_dest,
    })


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def sortie_produit(request, pk):
    """
    تسجيل خروج منتج لزبون مع تفاصيل المركبة.
    ممنوع لمجموعة 'Logistique' (عرض فقط).
    """
    # 1. جلب المستودع
    entrepot = get_object_or_404(Entrepot, pk=pk)

    # 2. فحص الصلاحيات (نفس منطق التحويل لضمان الاتساق)
    is_direction = request.user.groups.filter(name="Direction").exists()
    is_logistique = request.user.groups.filter(name="Logistique").exists()

    # --- حماية ضد مجموعة اللوجستيك ---
    if is_logistique and not request.user.is_superuser:
        messages.error(request, "صلاحياتك كمسؤول لوجستيك لا تسمح بتسجيل عمليات خروج السلع.")
        return redirect('warehouse:detail_entrepot', pk=pk)

    # التحقق من أن المستخدم هو صاحب المستودع أو من الإدارة
    if not (request.user.is_superuser or is_direction or request.user == entrepot.gestionnaire):
        messages.error(request, "Accès refusé. Vous n'avez لا تملك الصلاحية لإدارة هذا المستودع.")
        return redirect('warehouse:dashboard')

    if request.method == "POST":
        client = request.POST.get("client_name")
        vehicule = request.POST.get("vehicule", "")
        produit_id = request.POST.get("produit")

        try:
            quantite = int(request.POST.get("quantite", 0))
        except ValueError:
            quantite = 0

        # التأكد من وجود المنتج في هذا المستودع تحديداً
        produit = get_object_or_404(Produit, id=produit_id, entrepot=entrepot)

        # توثيق المستخدم الذي قام بالعملية
        notes_vendeur = f"SORTIE CLIENT: {client} | Véhicule: {vehicule} (Saisi par: {request.user.username})"

        if quantite <= 0:
            messages.error(request, "La quantité doit être supérieure à zéro.")
            return redirect("warehouse:sortie_produit", pk=pk)

        if quantite > produit.quantite:
            messages.error(request, f"Quantité insuffisante. Stock disponible: {produit.quantite}")
            return redirect("warehouse:sortie_produit", pk=pk)

        try:
            with transaction.atomic():
                # إنشاء حركة المخزن من نوع خروج
                MouvementStock.objects.create(
                    produit=produit,
                    quantite=quantite,
                    entrepot_source=entrepot,
                    type_mouvement='SORTIE',
                    notes=notes_vendeur,
                    statut='COMPLETED'  # الخروج المباشر للزبون يعتبر مكتملاً فوراً
                )

                # تحديث كمية المخزن
                produit.quantite -= quantite
                produit.save()

            messages.success(request, f"Livraison effectuée avec succès pour {client}")
            return redirect("warehouse:detail_entrepot", pk=pk)

        except Exception as e:
            messages.error(request, f"Erreur lors de l'enregistrement: {str(e)}")
            return redirect("warehouse:sortie_produit", pk=pk)

    # جلب المنتجات المتاحة في المستودع للعرض في القائمة المنسدلة
    produits = Produit.objects.filter(entrepot=entrepot).select_related("produit_autorise")
    return render(request, "warehouse/sortie_produit.html", {
        "entrepot": entrepot,
        "produits": produits
    })

@login_required
def entrepots_par_wilaya(request):
    wilaya = request.GET.get('wilaya')
    entrepots = Entrepot.objects.filter(ville=wilaya).values('id', 'nom')
    return JsonResponse(list(entrepots), safe=False)


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
@user_passes_test(admin_required)
def import_produits_excel(request):
    form = ImportProduitExcelForm(request.POST or None, request.FILES or None)

    if request.method == "POST" and form.is_valid():
        fichier = form.cleaned_data["fichier"]
        try:
            wb = openpyxl.load_workbook(fichier)
            sheet = wb.active
            erreurs = []
            success_count = 0

            with transaction.atomic():
                for i, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
                    try:
                        # استخراج البيانات من الأعمدة
                        if len(row) >= 5:
                            nom, _type_old, quantite, wilaya_nom, entrepot_nom = row[:5]
                        else:
                            nom, quantite, wilaya_nom, entrepot_nom = row[:4]

                        if not all([nom, quantite, wilaya_nom, entrepot_nom]):
                            continue

                        nom = str(nom).strip()
                        wilaya_nom = str(wilaya_nom).strip()
                        entrepot_nom = str(entrepot_nom).strip()
                        quantite = int(quantite)

                        # 1. التـأكد من وجود المستودع والولاية (كما كان سابقاً)
                        entrepot = Entrepot.objects.get(nom__iexact=entrepot_nom, ville__iexact=wilaya_nom)

                        # 2. الخـاصية الجديدة: التأكد من أن المنتج متاح في الكتالوج
                        # نستخدم .get() فقط لكي يرمي خطأ إذا لم يجد المنتج
                        try:
                            pa = ProduitAutorise.objects.get(nom__iexact=nom)
                        except ProduitAutorise.DoesNotExist:
                            erreurs.append(f"Ligne {i}: Le produit '{nom}' n'est Non disponible dans le catalogue.")
                            continue  # يتخطى هذا السطر ولا يضيف شيئاً

                        # 3. تحديث المخزون (إيجاد السجل أو إنشاء واحد جديد لهذا المستودع)
                        produit, created = Produit.objects.get_or_create(
                            produit_autorise=pa,
                            entrepot=entrepot,
                            defaults={"quantite": 0, "stock_min": 500, "stock_max": 20000}
                        )

                        produit.quantite += quantite
                        produit.save()

                        # 4. تسجيل الحركة
                        MouvementStock.objects.create(
                            produit=produit,
                            quantite=quantite,
                            entrepot_destination=entrepot,
                            type_mouvement='ENTREE',
                            statut='COMPLETED'
                        )
                        success_count += 1

                    except Entrepot.DoesNotExist:
                        erreurs.append(f"Ligne {i}: L'entrepôt '{entrepot_nom}' à '{wilaya_nom}' n'existe pas.")
                    except Exception as e:
                        erreurs.append(f"Ligne {i}: Erreur de données.")

            if success_count:
                messages.success(request, f"✅ {success_count} produits importés.")
            if erreurs:
                for err in erreurs[:5]: messages.error(request, err)

            # التوجيه لصفحة المستودعات بما أنك لا تريد قائمة المنتجات
            return redirect("warehouse:ajouter_produit")

        except Exception as e:
            messages.error(request, f"Erreur: {str(e)}")

    return render(request, "warehouse/import_produits_excel.html", {"form": form})

@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def ajouter_produit_catalogue(request):
    """إضافة منتج جديد للكتالوج (المنتجات المسموح بتداولها)"""
    if request.method == "POST":
        form = ProduitAutoriseForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Produit ajouté au catalogue avec succès.")
            return redirect("warehouse:ajouter_produit")
    else:
        form = ProduitAutoriseForm()
    return render(request, "warehouse/ajouter_produit_catalogue.html", {"form": form})


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def liste_produit_catalogue(request):
    # جلب جميع المنتجات المسجلة في الكتالوج وترتيبها أبجدياً
    produits_catalogue = ProduitAutorise.objects.all().order_by('nom')
    return render(request, "warehouse/catalogue_produits.html", {
        "produits_catalogue": produits_catalogue
    })
from django.http import JsonResponse # تأكد من استيراد هذا في أعلى الملف

@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def api_liste_produit_catalogue(request):
    # هذه الدالة مخصصة لتطبيق الموبايل فقط
    produits = ProduitAutorise.objects.all().values('id', 'nom', 'prix_base')
    return JsonResponse(list(produits), safe=False)

@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def rapports_view(request):
    """عرض التقارير مع فلاتر متقدمة وإحصائيات"""
    mouvements = MouvementStock.objects.select_related(
        "produit__produit_autorise", "entrepot_source", "entrepot_destination"
    ).all().order_by("-date_mouvement")

    # فلاتر البحث
    produit_id = request.GET.get("produit")
    entrepot_id = request.GET.get("entrepot")
    date_min = request.GET.get("date_min")
    date_max = request.GET.get("date_max")

    if produit_id:
        mouvements = mouvements.filter(produit__produit_autorise_id=produit_id)
    if entrepot_id:
        mouvements = mouvements.filter(Q(entrepot_source_id=entrepot_id) | Q(entrepot_destination_id=entrepot_id))
    if date_min:
        mouvements = mouvements.filter(date_mouvement__date__gte=date_min)
    if date_max:
        mouvements = mouvements.filter(date_mouvement__date__lte=date_max)

    # حساب الإحصائيات للرسوم البيانية
    stats = {
        "entrees": mouvements.filter(type_mouvement="ENTREE").count(),
        "sorties": mouvements.filter(type_mouvement="SORTIE").count(),
        "transferts": mouvements.filter(type_mouvement="TRANSFERT").count(),
    }

    return render(request, "warehouse/rapports.html", {
        "mouvements": mouvements,
        "produits_list": ProduitAutorise.objects.all().order_by("nom"),
        "entrepots_list": Entrepot.objects.all().order_by("nom"),
        "stats": stats,
        "stats_chart_json": json.dumps(stats),
    })


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def confirmer_reception(request, pk):
    """
    Désormais, cette vue ne fait que changer le statut.
    Le calcul du stock est délégué à PostgreSQL via le Trigger.
    """
    mouvement = get_object_or_404(MouvementStock, pk=pk)

    if mouvement.statut != 'PENDING':
        messages.warning(request, "Ce mouvement a déjà été traité.")
        return redirect('warehouse:mouvements_list')

    # Vérification des permissions
    is_dest_manager = (request.user == mouvement.entrepot_destination.gestionnaire)
    if not (request.user.is_superuser or request.user.groups.filter(name="Direction").exists() or is_dest_manager):
        messages.error(request, "Accès refusé.")
        return redirect('warehouse:mouvements_list')

    try:
        # On change juste le statut. PostgreSQL fera le reste !
        mouvement.statut = 'COMPLETED'
        mouvement.date_reception = timezone.now()
        mouvement.save()

        messages.success(request, "Réception confirmée. Le stock a été mis à jour par la base de données.")
    except Exception as e:
        messages.error(request, f"Erreur : {str(e)}")

    return redirect('warehouse:mouvements_list')

from django.template.loader import render_to_string # تأكد من استيراد هذه
from django.http import HttpResponse
from xhtml2pdf import pisa
import io
@login_required
@user_passes_test(has_group, login_url='/access-denied/')

def rapports_pdf(request):
    # 1. جلب البيانات والتأكد من تحويل الـ QuerySet إلى قائمة بيانات نصية صلبة
    # لمنع الـ None من الوصول إلى محرك الـ PDF
    mouvements_raw = MouvementStock.objects.select_related(
        "produit__produit_autorise", "entrepot_source", "entrepot_destination"
    ).all().order_by("-date_mouvement")

    mouvements_clean = []
    for m in mouvements_raw:
        mouvements_clean.append({
            'date_mouvement': m.date_mouvement,
            'produit_nom': str(m.produit.produit_autorise.nom),
            'type_mouvement': str(m.type_mouvement),
            'quantite': m.quantite or 0,
            'source': str(m.entrepot_source.nom) if m.entrepot_source else "Externe",
            'destination': str(m.entrepot_destination.nom) if m.entrepot_destination else "Externe",
        })

    # 2. حساب الإحصائيات عبر SQL
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 
                COUNT(*) FILTER (WHERE type_mouvement = 'ENTREE'),
                COUNT(*) FILTER (WHERE type_mouvement = 'SORTIE'),
                COUNT(*) FILTER (WHERE type_mouvement = 'TRANSFERT')
            FROM warehouse_mouvementstock
        """)
        row = cursor.fetchone()
        stats = {
            "entrees": row[0] or 0,
            "sorties": row[1] or 0,
            "transferts": row[2] or 0
        }

    # 3. السياق
    context = {
        "mouvements": mouvements_clean,  # نمرر القائمة النظيفة هنا
        "stats": stats,
        "date_gen": timezone.now(),
    }

    # 4. الرندر والتحويل
    html_string = render_to_string('warehouse/rapports_pdf_template.html', context)

    result = io.BytesIO()
    # إضافة encoding للتأكد من قراءة البيانات بشكل صحيح
    pisa_status = pisa.CreatePDF(
        io.BytesIO(html_string.encode("UTF-8")),
        dest=result,
        encoding='UTF-8'
    )

    if pisa_status.err:
        return HttpResponse("Erreur interne lors de la génération du PDF", status=500)

    response = HttpResponse(result.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="Rapport_Audit_GSL.pdf"'
    return response



from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from .models import DemandeEntrepot, Entrepot


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def admin_liste_demandes(request):
    # استخدام Q للسماح بكلا المصطلحين PENDING و en_attente
    from django.db.models import Q

    demandes_produits = DemandeProduit.objects.filter(
        Q(statut='en_attente') | Q(statut='PENDING')
    ).order_by('-date_demande')

    demandes_entrepots = DemandeEntrepot.objects.filter(
        Q(statut='en_attente') | Q(statut='PENDING')
    ).order_by('-date_demande')

    demandes_count = demandes_produits.count() + demandes_entrepots.count()

    return render(request, "warehouse/admin_demandes.html", {
        "demandes_produits": demandes_produits,
        "demandes_entrepots": demandes_entrepots,
        "demandes_count": demandes_count,
    })

@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def approuver_demande(request, pk):
    demande = get_object_or_404(DemandeEntrepot, pk=pk)
    demande.statut = 'approuvee' # هذه الكلمة هي المفتاح لتشغيل التريجر
    demande.save()
    return redirect('warehouse:admin_liste_demandes')

@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def envoyer_demande_entrepot(request):
    if request.method == "POST":
        # تأكد من أن الأسماء 'nom_entrepot' و 'wilaya' مطابقة لحقل name في HTML
        nom = request.POST.get('nom_entrepot')
        wilaya_val = request.POST.get('wilaya')

        if nom and wilaya_val:
            DemandeEntrepot.objects.create(
                utilisateur=request.user,
                nom_entrepot=nom,
                wilaya=wilaya_val,
                statut='en_attente'  # تأكد من ضبط الحالة الافتراضية
            )
            messages.success(request, "Votre demande d'entrepôt a été envoyée.")
            return redirect('warehouse:liste_entrepots')
        else:
            messages.error(request, "Veuillez remplir tous les champs.")

    return redirect('warehouse:liste_entrepots')


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def rejeter_demande(request, pk):
    from .models import DemandeEntrepot
    demande = get_object_or_404(DemandeEntrepot, pk=pk)

    # نقوم بالحذف مباشرة لأننا نريد التعامل مع الرابط البسيط
    demande.delete()
    messages.warning(request, "La demande a été rejetée et supprimée.")

    return redirect('warehouse:admin_liste_demandes')

@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def envoyer_demande_produit(request):
    if request.method == "POST":
        p_id = request.POST.get('produit_id')
        e_id = request.POST.get('entrepot_id')
        q_val = request.POST.get('quantite')

        if p_id and e_id and q_val:
            DemandeProduit.objects.create(
                gestionnaire=request.user,
                produit_autorise_id=p_id,
                entrepot_id=e_id,
                quantite=int(q_val),
                statut='en_attente'
            )
            messages.success(request, "Demande de stock envoyée avec succès.")

        return redirect('warehouse:detail_entrepot', pk=e_id)


@login_required
@user_passes_test(lambda u: u.is_superuser)
def approuver_demande_produit(request, pk):
    demande = get_object_or_404(DemandeProduit, pk=pk)

    try:
        from django.db import transaction
        with transaction.atomic():
            # جلب أو إنشاء المنتج في هذا المستودع (نفس منطق Ajouter)
            from .models import Produit, MouvementStock
            produit_obj, created = Produit.objects.get_or_create(
                produit_autorise=demande.produit_autorise,
                entrepot=demande.entrepot,
                defaults={'quantite': 0}
            )

            # تسجيل حركة الدخول لتفعيل التريجر في PostgreSQL
            MouvementStock.objects.create(
                produit=produit_obj,
                quantite=demande.quantite,
                entrepot_destination=demande.entrepot,
                type_mouvement='ENTREE',
                statut='COMPLETED',
                notes=f"Approuvé par Admin (Demande de {demande.gestionnaire.username})"
            )

            demande.statut = 'approuvee'
            demande.save()

            messages.success(request, "Demande approuvée et stock mis à jour.")
    except Exception as e:
        messages.error(request, f"Erreur: {str(e)}")

    return redirect('warehouse:admin_liste_demandes_produits')


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def rejeter_demande_produit(request, pk):
    demande = get_object_or_404(DemandeProduit, pk=pk)

    # تغيير الحالة إلى مرفوض
    demande.statut = 'rejete'
    demande.save()

    messages.warning(request, f"La demande pour {demande.produit_autorise.nom} a été rejetée.")
    return redirect('warehouse:admin_liste_demandes_produits')


@login_required
@user_passes_test(has_group, login_url='/access-denied/')
def mes_demandes(request):

    mes_demandes_produits = DemandeProduit.objects.filter(gestionnaire=request.user).order_by('-date_demande')
    from .models import DemandeEntrepot
    mes_demandes_entrepots = DemandeEntrepot.objects.filter(utilisateur=request.user).order_by('-date_demande')

    return render(request, "warehouse/mes_demandes.html", {
        "demandes_produits": mes_demandes_produits,
        "demandes_entrepots": mes_demandes_entrepots,
    })


from django.http import JsonResponse
from .models import ProduitAutorise

def api_catalogue_list(request):
    # جلب جميع المنتجات المسموح بها من الكتالوج
    produits = ProduitAutorise.objects.all().values('id', 'nom', 'prix_base')
    # إرجاعها كقائمة JSON لتطبيق الموبايل
    return JsonResponse(list(produits), safe=False)

