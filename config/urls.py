from django.contrib import admin
from django.urls import include, path
from shop.views import home
urlpatterns = [
    path('admin/', admin.site.urls),
    path('', home, name='home'),
    path('', include('shop.urls')),
    path('accounts/', include('django.contrib.auth.urls')),
]
