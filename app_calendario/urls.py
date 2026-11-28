from django.urls import path
from .views.home_views import index
from app_calendario.views.auth_views import registro_view, login_view, logout_view, dashboard_view
from app_calendario.views.evento_views import calendario_view, editar_evento_view, eliminar_evento_view
from app_calendario.views.grupo_views import (
    grupos_view, detalle_grupo_view, quitar_miembro_view, eliminar_grupo_view, disponibilidad_grupo_view
)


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
    path('grupos/', grupos_view, name='grupos'),
    path('grupos/<int:id_grupo>/', detalle_grupo_view, name='detalle_grupo'),
    path('grupos/<int:id_grupo>/quitar/<int:id_usuario_miembro>/', quitar_miembro_view, name='quitar_miembro'),
    path('grupos/<int:id_grupo>/eliminar/', eliminar_grupo_view, name='eliminar_grupo'), 
    path('grupos/<int:id_grupo>/disponibilidad/', disponibilidad_grupo_view, name='disponibilidad_grupo'),   
]