from django.db.models import Count, Q
from django.core.exceptions import PermissionDenied
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404
from django.utils import timezone


from ...models import Inscripcion, Evento
from usuarios.permisos import es_administrador


@login_required
def estadisticas(request, evento_id):

    evento = get_object_or_404(Evento, id=evento_id)

    if evento.organizador != request.user and not es_administrador(request.user):        
        raise PermissionDenied

    # Obtener inscripciones activas
    inscripciones = Inscripcion.objects.filter(
        evento=evento,
        estado='ACTIVA'
    ).select_related(
        'usuario',
        'asistencia'
    )

    # agregate permite obtener estadisticas
    estadisticas = inscripciones.aggregate(
        total_inscritos=Count('id'),

        presentes=Count(
            'id',
            filter=Q(asistencia__estado=True)
        ),

        ausentes=Count(
            'id',
            filter=Q(asistencia__estado=False)
        ),


    )

    total = estadisticas['total_inscritos']
    presentes = estadisticas['presentes']

    # Calcular porcentaje
    porcentaje_asistencia = (
        round((presentes / total) * 100, 2)
        if total > 0 else 0
    )

    porcentaje_ausencia = (
        round((estadisticas['ausentes'] / total) * 100, 2)
        if total > 0 else 0
    )

    contexto = {
        'evento': evento,
        'inscripciones': inscripciones,
        'estadisticas': estadisticas,
        'porcentaje_asistencia': porcentaje_asistencia,
        'porcentaje_ausencia': porcentaje_ausencia,
        'finalizado': evento.fecha_fin <= timezone.now(),        
    }

    return render(
        request,
        'asistencia/estadisticas.html',
        contexto
    )