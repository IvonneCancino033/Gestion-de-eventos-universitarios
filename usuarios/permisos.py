from django.contrib.auth.decorators import user_passes_test
from django.core.exceptions import PermissionDenied


# deja entrar solo a usuarios de esos grupos, si no da error 403
# se usa asi: @grupo_requerido("Organizador") o @grupo_requerido("Administrador", "Organizador")
def grupo_requerido(*grupos):
    def revisar(usuario):
        if usuario.groups.filter(name__in=grupos).exists():
            return True
        raise PermissionDenied
    return user_passes_test(revisar)


# indica si el usuario pertenece al grupo Administrador
# (no se usan is_staff ni is_superuser, el rol se maneja solo con grupos)
def es_administrador(usuario):
    return usuario.is_authenticated and usuario.groups.filter(name="Administrador").exists()
