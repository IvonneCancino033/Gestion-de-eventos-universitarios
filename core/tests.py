from datetime import timedelta
from io import StringIO

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import EventoForm
from .models import Asistencia, Categoria, Evento, Inscripcion, Lugar


# Pruebas de los casos críticos del sistema: reglas de negocio y permisos.
# Se ejecutan con: python manage.py test
# Django crea una base de datos de prueba vacía, así que no se toca db.sqlite3.
class BaseTest(TestCase):

    # datos que comparten todas las pruebas (se crean una sola vez)
    @classmethod
    def setUpTestData(cls):
        # crea los grupos con sus permisos, igual que en la instalación
        call_command("crear_roles", stdout=StringIO())
        cls.ahora = timezone.now().replace(second=0, microsecond=0)

        cls.admin = cls.crear_usuario("admin", "Administrador")
        cls.organizador = cls.crear_usuario("organizador", "Organizador")
        cls.participante = cls.crear_usuario("participante", "Participante")
        cls.participante2 = cls.crear_usuario("participante2", "Participante")

        cls.categoria = Categoria.objects.create(nombre="Charla")
        cls.lugar = Lugar.objects.create(nombre="Sala 1")
        cls.lugar2 = Lugar.objects.create(nombre="Sala 2")

    @staticmethod
    def crear_usuario(nombre, rol):
        usuario = User.objects.create_user(username=nombre, password="clave-segura-123")
        usuario.groups.set([Group.objects.get(name=rol)])
        return usuario

    # crea un evento que empieza en "dias" días más y dura "horas" horas
    def crear_evento(self, nombre="Evento", dias=2, horas=2, cupo=10, estado="DISPONIBLE", lugar=None):
        inicio = self.ahora + timedelta(days=dias)
        return Evento.objects.create(
            nombre=nombre,
            descripcion="Descripción",
            fecha_inicio=inicio,
            fecha_fin=inicio + timedelta(hours=horas),
            lugar=lugar or self.lugar,
            cupo_maximo=cupo,
            estado=estado,
            categoria=self.categoria,
            organizador=self.organizador,
        )

    # intenta inscribir al usuario en el evento, igual que al apretar "Inscribirme"
    def inscribir(self, usuario, evento):
        self.client.force_login(usuario)
        return self.client.post(reverse("inscribirse_en_evento", args=[evento.pk]))

    def inscripciones_activas(self, evento):
        return evento.inscripciones.filter(estado="ACTIVA").count()


# --- INSCRIPCIONES Y CUPOS (RF-17, RF-18, RF-19) ---
class InscripcionTest(BaseTest):

    def test_inscripcion_valida_crea_asistencia(self):
        evento = self.crear_evento()
        self.inscribir(self.participante, evento)
        self.assertEqual(self.inscripciones_activas(evento), 1)
        # la señal post_save crea la asistencia automáticamente, en ausente
        inscripcion = Inscripcion.objects.get(usuario=self.participante, evento=evento)
        self.assertFalse(Asistencia.objects.get(inscripcion=inscripcion).estado)

    def test_no_permite_inscribirse_sin_cupos(self):
        # el último cupo es para un solo participante
        evento = self.crear_evento(cupo=1)
        self.inscribir(self.participante, evento)
        self.inscribir(self.participante2, evento)
        self.assertEqual(self.inscripciones_activas(evento), 1)
        self.assertFalse(evento.inscripciones.filter(usuario=self.participante2).exists())

    def test_no_permite_inscripcion_duplicada(self):
        evento = self.crear_evento()
        self.inscribir(self.participante, evento)
        self.inscribir(self.participante, evento)
        self.assertEqual(self.inscripciones_activas(evento), 1)

    def test_no_permite_inscribirse_en_evento_finalizado(self):
        evento = self.crear_evento(dias=-2)
        self.inscribir(self.participante, evento)
        self.assertEqual(self.inscripciones_activas(evento), 0)

    def test_no_permite_dos_eventos_al_mismo_horario(self):
        # A de 10:00 a 12:00 y B de 11:00 a 13:00 (en otro lugar): chocan
        evento_a = self.crear_evento("A", horas=2)
        evento_b = self.crear_evento("B", horas=2, lugar=self.lugar2)
        evento_b.fecha_inicio = evento_a.fecha_inicio + timedelta(hours=1)
        evento_b.fecha_fin = evento_b.fecha_inicio + timedelta(hours=2)
        evento_b.save()
        self.inscribir(self.participante, evento_a)
        self.inscribir(self.participante, evento_b)
        self.assertEqual(self.inscripciones_activas(evento_b), 0)

    def test_cancelar_inscripcion_libera_el_cupo(self):
        evento = self.crear_evento(cupo=1)
        self.inscribir(self.participante, evento)
        inscripcion = Inscripcion.objects.get(usuario=self.participante, evento=evento)
        self.client.post(reverse("cancelar_inscripcion", args=[inscripcion.pk]))
        inscripcion.refresh_from_db()
        self.assertEqual(inscripcion.estado, "CANCELADA")
        # el cupo quedó libre, así que otro participante sí puede inscribirse
        self.inscribir(self.participante2, evento)
        self.assertEqual(self.inscripciones_activas(evento), 1)


# --- VALIDACIONES DEL FORMULARIO DE EVENTOS (RF-10, RF-11) ---
class EventoFormTest(BaseTest):

    # el formulario recibe la hora local (Chile), igual que el calendario del navegador
    def datos(self, inicio, fin, cupo=10, lugar=None):
        inicio = timezone.localtime(inicio)
        fin = timezone.localtime(fin)
        return {
            "nombre": "Nuevo evento",
            "categoria": self.categoria.pk,
            "descripcion": "Descripción",
            "fecha_inicio": inicio.strftime("%Y-%m-%dT%H:%M"),
            "fecha_fin": fin.strftime("%Y-%m-%dT%H:%M"),
            "lugar": (lugar or self.lugar).pk,
            "cupo_maximo": cupo,
        }

    def test_cupo_debe_ser_mayor_a_cero(self):
        inicio = self.ahora + timedelta(days=5)
        form = EventoForm(data=self.datos(inicio, inicio + timedelta(hours=2), cupo=0))
        self.assertFalse(form.is_valid())
        self.assertIn("cupo_maximo", form.errors)

    def test_fecha_inicio_no_puede_ser_pasada(self):
        inicio = self.ahora - timedelta(days=1)
        form = EventoForm(data=self.datos(inicio, inicio + timedelta(hours=2)))
        self.assertFalse(form.is_valid())
        self.assertIn("fecha_inicio", form.errors)

    def test_fecha_fin_debe_ser_posterior_al_inicio(self):
        inicio = self.ahora + timedelta(days=5)
        form = EventoForm(data=self.datos(inicio, inicio - timedelta(hours=1)))
        self.assertFalse(form.is_valid())
        self.assertIn("fecha_fin", form.errors)

    def test_no_permite_dos_eventos_en_el_mismo_lugar_y_horario(self):
        existente = self.crear_evento()
        inicio = existente.fecha_inicio + timedelta(hours=1)
        form = EventoForm(data=self.datos(inicio, inicio + timedelta(hours=2)))
        self.assertFalse(form.is_valid())


# --- PERMISOS POR ROL (RF-06) ---
class PermisosTest(BaseTest):

    def test_participante_no_puede_crear_eventos(self):
        self.client.force_login(self.participante)
        self.assertEqual(self.client.get(reverse("crear_evento")).status_code, 403)

    def test_organizador_no_edita_evento_de_otro(self):
        evento = self.crear_evento()
        evento.organizador = self.admin
        evento.save()
        self.client.force_login(self.organizador)
        self.assertEqual(self.client.get(reverse("editar_evento", args=[evento.pk])).status_code, 403)

    def test_sin_sesion_redirige_al_login(self):
        respuesta = self.client.get(reverse("buscar_eventos"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn("/accounts/login/", respuesta.url)


# --- EVENTOS FINALIZADOS O CANCELADOS NO SE MODIFICAN (RF-11) ---
class EventoBloqueadoTest(BaseTest):

    def test_no_permite_editar_evento_finalizado(self):
        evento = self.crear_evento(dias=-2)
        self.client.force_login(self.organizador)
        respuesta = self.client.get(reverse("editar_evento", args=[evento.pk]))
        self.assertRedirects(respuesta, reverse("mis_eventos"))


# --- REGISTRO Y GESTIÓN DE USUARIOS (RF-02, RF-04) ---
class UsuariosTest(BaseTest):

    def test_registro_queda_como_participante(self):
        self.client.post(reverse("usuarios:registro"), {
            "username": "nuevo",
            "first_name": "Nuevo",
            "last_name": "Usuario",
            "email": "nuevo@utalca.cl",
            "password1": "clave-segura-123",
            "password2": "clave-segura-123",
        })
        nuevo = User.objects.get(username="nuevo")
        self.assertTrue(nuevo.groups.filter(name="Participante").exists())

    def test_participante_no_gestiona_usuarios(self):
        self.client.force_login(self.participante)
        self.assertEqual(self.client.get(reverse("usuarios:lista")).status_code, 403)


# --- CANCELAR UN EVENTO (RF-12) ---
class CancelarEventoTest(BaseTest):

    def test_cancelar_evento_cancela_sus_inscripciones(self):
        evento = self.crear_evento()
        self.inscribir(self.participante, evento)
        self.client.force_login(self.organizador)
        self.client.post(reverse("cancelar_evento", args=[evento.pk]))
        evento.refresh_from_db()
        self.assertEqual(evento.estado, "CANCELADO")
        self.assertEqual(self.inscripciones_activas(evento), 0)


# --- ASISTENCIA Y ESTADÍSTICAS (RF-23, RF-25) ---
class AsistenciaTest(BaseTest):

    # inscripción directa en la base de datos (la vista no deja inscribirse en eventos que ya empezaron)
    def inscripcion(self, usuario, evento, estado="ACTIVA"):
        return Inscripcion.objects.create(usuario=usuario, evento=evento, estado=estado)

    def registrar(self, usuario, inscripcion, presente=True):
        self.client.force_login(usuario)
        return self.client.post(
            reverse("registrar_asistencia", args=[inscripcion.pk]),
            {"estado": "True" if presente else "False"},
        )

    def test_otro_usuario_no_registra_asistencia(self):
        evento = self.crear_evento(dias=-1)
        inscripcion = self.inscripcion(self.participante, evento)
        respuesta = self.registrar(self.participante2, inscripcion)
        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(Asistencia.objects.get(inscripcion=inscripcion).estado)

    def test_no_registra_asistencia_antes_de_que_empiece(self):
        evento = self.crear_evento(dias=2)  # todavía no empieza
        inscripcion = self.inscripcion(self.participante, evento)
        self.registrar(self.organizador, inscripcion)
        self.assertFalse(Asistencia.objects.get(inscripcion=inscripcion).estado)

    def test_estadisticas_calcula_porcentajes(self):
        evento = self.crear_evento(dias=-1)
        usuarios = [self.participante, self.participante2, self.admin,
                    self.crear_usuario("participante3", "Participante")]
        for i, usuario in enumerate(usuarios):
            inscripcion = self.inscripcion(usuario, evento)
            if i < 3:  # 3 de 4 presentes
                Asistencia.objects.filter(inscripcion=inscripcion).update(estado=True)
        self.client.force_login(self.organizador)
        respuesta = self.client.get(reverse("estadisticas", args=[evento.pk]))
        self.assertEqual(respuesta.context["estadisticas"]["total_inscritos"], 4)
        self.assertEqual(respuesta.context["porcentaje_asistencia"], 75.0)
        self.assertEqual(respuesta.context["porcentaje_ausencia"], 25.0)