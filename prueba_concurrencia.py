# Prueba de concurrencia del último cupo.
# Varios participantes intentan inscribirse AL MISMO TIEMPO (con hebras) en un
# evento que tiene 1 solo cupo. Si transaction.atomic protege el cupo, al final
# debe quedar 1 sola inscripción activa.
#
# Se compara:
#   A) el código real (con transaction.atomic)
#   B) el mismo código pero SIN transacción (para ver qué pasaría sin ella)
#
# Uso (con el entorno activado, en la carpeta del proyecto):
#     python prueba_concurrencia.py
# Usa una base de datos temporal, así que NO toca db.sqlite3.

import contextlib
import os
import sys
import tempfile
import threading
import time
import types
from datetime import timedelta
from io import StringIO

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from django.conf import settings  # noqa: E402

# base de datos temporal, separada de db.sqlite3
carpeta_temporal = tempfile.mkdtemp()
settings.DATABASES["default"]["NAME"] = os.path.join(carpeta_temporal, "prueba.sqlite3")
settings.ALLOWED_HOSTS = list(settings.ALLOWED_HOSTS) + ["testserver"]

import django  # noqa: E402

django.setup()

import logging  # noqa: E402

# no mostrar el detalle de cada error en la terminal, solo el resumen final
logging.getLogger("django.request").setLevel(logging.CRITICAL)

from django.contrib.auth.models import Group, User  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db import connections  # noqa: E402
from django.test import Client  # noqa: E402
from django.urls import reverse  # noqa: E402
from django.utils import timezone  # noqa: E402

import core.views  # noqa: E402
from core.models import Categoria, Evento, Inscripcion, Lugar  # noqa: E402

PARTICIPANTES = 10   # cuántos intentan inscribirse a la vez
DEMORA = 0.2         # segundos entre revisar el cupo y guardar (simula un servidor lento)

print("Preparando base de datos temporal...")
call_command("migrate", verbosity=0)
call_command("crear_roles", stdout=StringIO())

organizador = User.objects.create_user("organizador", password="clave-segura-123")
organizador.groups.set([Group.objects.get(name="Organizador")])
participantes = []
for i in range(PARTICIPANTES):
    u = User.objects.create_user(f"participante{i + 1}", password="clave-segura-123")
    u.groups.set([Group.objects.get(name="Participante")])
    participantes.append(u)
categoria = Categoria.objects.create(nombre="Charla")
lugar = Lugar.objects.create(nombre="Sala 1")


# la creación de la inscripción espera un poco antes de guardar, para que
# todas las hebras alcancen a revisar el cupo antes de que alguna guarde
crear_original = Inscripcion.objects.create


def crear_con_demora(*args, **kwargs):
    time.sleep(DEMORA)
    return crear_original(*args, **kwargs)


core.views.Inscripcion.objects.create = crear_con_demora


def ejecutar(nombre, evento):
    clientes = []
    for u in participantes:
        c = Client(raise_request_exception=False)
        c.force_login(u)
        clientes.append(c)

    barrera = threading.Barrier(PARTICIPANTES)  # todas parten al mismo tiempo
    respuestas = [None] * PARTICIPANTES

    def inscribir(i):
        try:
            barrera.wait()
            r = clientes[i].post(reverse("inscribirse_en_evento", args=[evento.pk]))
            respuestas[i] = r.status_code
        except Exception as e:  # error de la base de datos
            respuestas[i] = type(e).__name__
        finally:
            connections.close_all()

    hebras = [threading.Thread(target=inscribir, args=(i,)) for i in range(PARTICIPANTES)]
    for h in hebras:
        h.start()
    for h in hebras:
        h.join()

    activas = Inscripcion.objects.filter(evento=evento, estado="ACTIVA").count()
    errores = sum(1 for r in respuestas if r != 302)
    print(f"\n=== {nombre} ===")
    print(f"Cupo máximo del evento:        {evento.cupo_maximo}")
    print(f"Participantes al mismo tiempo: {PARTICIPANTES}")
    print(f"Inscripciones activas:         {activas}")
    print(f"Rechazados (sin cupo):         {PARTICIPANTES - activas - errores}")
    print(f"Peticiones con error:          {errores}  (respuestas: {respuestas})")
    if activas <= evento.cupo_maximo:
        print("Resultado: OK, no se superó el cupo.")
    else:
        print(f"Resultado: FALLA, se sobrevendió el cupo ({activas} inscritos con {evento.cupo_maximo} cupo).")
    return activas


def nuevo_evento(nombre):
    inicio = timezone.now() + timedelta(days=2)
    return Evento.objects.create(
        nombre=nombre, descripcion="Prueba de concurrencia",
        fecha_inicio=inicio, fecha_fin=inicio + timedelta(hours=2),
        lugar=lugar, categoria=categoria, cupo_maximo=1, organizador=organizador,
    )


# A) código real, con transaction.atomic
ejecutar("A) Con transaction.atomic (código del proyecto)", nuevo_evento("Evento A"))

# B) el mismo código, pero sin transacción
# (se reemplaza transaction solo dentro de core/views.py, el resto de Django no cambia)
transaccion_original = core.views.transaction
core.views.transaction = types.SimpleNamespace(atomic=lambda *a, **k: contextlib.nullcontext())
lugar = Lugar.objects.create(nombre="Sala 2")
ejecutar("B) Sin transacción (solo para comparar)", nuevo_evento("Evento B"))
core.views.transaction = transaccion_original