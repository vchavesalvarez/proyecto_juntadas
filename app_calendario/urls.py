from django.urls import path
from .views.home_views import index
from app_calendario.views.auth_views import registro_view, login_view, logout_view, dashboard_view
from app_calendario.views.evento_views import calendario_view, editar_evento_view, eliminar_evento_view



urlpatterns = [
    path('', index, name='home'),
]

urlpatterns = [
    path('', login_view, name='login'),
    path('registro/', registro_view, name='registro'),
    path('logout/', logout_view, name='logout'),
    path('dashboard/', dashboard_view, name='dashboard'),
    path('calendario/', calendario_view, name='calendario'),
    path('calendario/editar/<int:id_evento>/', editar_evento_view, name='editar_evento'),
    path('calendario/eliminar/<int:id_evento>/', eliminar_evento_view, name='eliminar_evento'),
]
