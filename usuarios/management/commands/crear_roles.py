from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


# crea los roles del sistema con sus permisos (se puede correr varias veces)
class Command(BaseCommand):
    help = "Crea los grupos Participante, Organizador y Administrador con sus permisos"

    def handle(self, *args, **options):
        participante, _ = Group.objects.get_or_create(name="Participante")
        organizador, _ = Group.objects.get_or_create(name="Organizador")
        administrador, _ = Group.objects.get_or_create(name="Administrador")

        # participante: ver eventos e inscribirse o cancelar su inscripción
        participante.permissions.set(Permission.objects.filter(
            content_type__app_label="core",
            codename__in=[
                "view_evento",
                "add_inscripcion",
                "view_inscripcion",
                "change_inscripcion",
            ]
        ))

        # organizador: todo lo del participante + gestionar sus eventos, ver inscritos y tomar asistencia
        organizador.permissions.set(Permission.objects.filter(
            content_type__app_label="core",
            codename__in=[
                "view_evento",
                "add_inscripcion",      # como participante: inscribirse
                "view_inscripcion",
                "change_inscripcion",   # como participante: cancelar su inscripción
                "add_evento",
                "change_evento",
                "delete_evento",
                "view_asistencia",
                "change_asistencia",
            ]
        ))

        # administrador: todos los permisos
        administrador.permissions.set(Permission.objects.all())

        self.stdout.write(self.style.SUCCESS("Roles y permisos creados correctamente."))