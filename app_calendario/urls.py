from django.urls import path
from .views.home_views import index
from app_calendario.views.auth_views import registro_view, login_view, logout_view, dashboard_view


urlpatterns = [
    path('', index, name='home'),
]

urlpatterns = [
    path('', login_view, name='login'),
    path('registro/', registro_view, name='registro'),
    path('logout/', logout_view, name='logout'),
    path('dashboard/', dashboard_view, name='dashboard'),
]
