from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from ..forms.asistencia_form import AsistenciaForm

from ...models import Inscripcion, Asistencia
from usuarios.permisos import es_administrador


@login_required
def registrar_asistencia(request, inscripcion_id):

    inscripcion = get_object_or_404(
        Inscripcion.objects.select_related('evento', 'usuario'),
        id=inscripcion_id
    )
    evento = inscripcion.evento

    # 1. permiso: el organizador del evento o un administrador
    if evento.organizador != request.user and not es_administrador(request.user):
        raise PermissionDenied

    # 2. reglas del proceso Evento -> Inscripcion -> Asistencia
    if inscripcion.estado != 'ACTIVA':
        messages.error(request, "No se puede registrar asistencia de una inscripción cancelada.")
        return redirect('buscar_participante')

    if evento.estado == 'CANCELADO':
        messages.error(request, "No se puede registrar asistencia de un evento cancelado.")
        return redirect('buscar_participante')

    if evento.fecha_inicio > timezone.now():
        messages.error(request, "El evento aún no comienza, todavía no se puede registrar asistencia.")
        return redirect('buscar_participante')

    # 3. si la inscripcion no tiene registro de asistencia, se crea (antes daba error 500)
    asistencia, _ = Asistencia.objects.get_or_create(inscripcion=inscripcion)

    if request.method == 'POST':
        form = AsistenciaForm(request.POST, instance=asistencia)
        if form.is_valid():
            form.save()
            messages.success(request, f"Asistencia de {inscripcion.usuario.username} guardada.")
            return redirect('buscar_participante')
    else:
        form = AsistenciaForm(instance=asistencia)

    return render(
        request,
        'asistencia/registrar_asistencia.html',
        {
            'form': form,
            'inscripcion': inscripcion
        }
    )