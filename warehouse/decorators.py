from django.core.exceptions import PermissionDenied
from django.contrib.auth.decorators import login_required
from functools import wraps


def role_required(allowed_roles=[]):
    """
    دالة تتحقق مما إذا كان المستخدم ينتمي لأي من المجموعات المسموح لها.
    allowed_roles: قائمة بأسماء المجموعات، مثال: ['Direction', 'Logistique']
    """

    def decorator(view_func):
        @wraps(view_func)
        @login_required(login_url='account_login')  # يضمن أن المستخدم مسجل دخول أولاً
        def wrapper(request, *args, **kwargs):

            # 1. السماح دائماً للـ Superuser
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            # 2. التحقق من المجموعات
            user_groups = request.user.groups.values_list('name', flat=True)

            # هل يمتلك المستخدم أياً من الأدوار المطلوبة؟
            if any(role in user_groups for role in allowed_roles):
                return view_func(request, *args, **kwargs)

            # 3. إذا كان مسجل دخول ولكن ليس لديه الصلاحية -> ارفع خطأ 403 فوراً
            # هذا هو السطر الذي يمنع مشكلة Redirect Loop
            raise PermissionDenied

        return wrapper

    return decorator