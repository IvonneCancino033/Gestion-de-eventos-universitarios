from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from ..forms.asistencia_form import AsistenciaForm
from ...models import Inscripcion, Asistencia
from django.contrib import messages
from django.utils import timezone
from django.urls import reverse
from django.utils.http import urlencode

@login_required
def registrar_asistencia(request, inscripcion_id):

    inscripcion = get_object_or_404(
        Inscripcion,
        id=inscripcion_id
    )
    
    if inscripcion.evento.organizador != request.user: #si no es organizador del evento no puede registrar asistencia
        raise PermissionDenied
    
    # para volver a la misma búsqueda después de registrar
    busqueda = request.GET.get('q', '')
    url_volver = reverse('buscar_participante') + '?' + urlencode({'q': busqueda})

    if inscripcion.estado != 'ACTIVA' or inscripcion.evento.estado == 'CANCELADO':
        messages.error(request, "Solo se registra asistencia de inscripciones activas en eventos no cancelados.")
        return redirect(url_volver)

    # no se puede registrar asistencia antes de que empiece el evento
    if inscripcion.evento.fecha_inicio > timezone.now():
        messages.error(request, "El evento todavía no empieza.")
        return redirect(url_volver)

    asistencia = Asistencia.objects.get(
        inscripcion=inscripcion
    )

    if request.method == 'POST':
        form = AsistenciaForm(request.POST, instance=asistencia)

        if form.is_valid():
            form.save()
            messages.success(request, f"Asistencia de {inscripcion.usuario.username} guardada en {inscripcion.evento.nombre}.")
            return redirect(url_volver)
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
