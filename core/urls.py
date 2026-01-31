from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from warehouse.views import register
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)




urlpatterns = [
    # رابط الحصول على التوكن (Login)
    path('api/login/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    # رابط تجديد التوكن
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('admin/', admin.site.urls),

    # Allauth URLs (تتعامل مع تسجيل الدخول وجوجل)
    path('accounts/', include('allauth.urls')),

    # تسجيل حساب جديد (يرتبط بالدالة التي كتبتها)
    path("register/", register, name="register"),

    # روابط التطبيق
    path('', include('warehouse.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
