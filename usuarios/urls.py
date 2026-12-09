from django.urls import path

from . import views

app_name = "usuarios"  # para usar {% url 'usuarios:lista' %}

urlpatterns = [
    path("", views.lista_usuarios, name="lista"),
    path("nuevo/", views.crear_usuario, name="crear"),
    path("editar/<int:pk>/", views.editar_usuario, name="editar"),
    path("estado/<int:pk>/", views.cambiar_estado_usuario, name="cambiar_estado"),
    path("registro/", views.registro, name="registro"),  # registro publico (HU-02)
    path("roles/<int:pk>/", views.asignar_roles, name="roles"),  # asignar roles (HU-04)
    path("perfil/", views.mi_perfil, name="perfil"),  # perfil propio (HU-21)
]
