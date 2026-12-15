from django.shortcuts import render
from django.db.models import Q
from django.contrib.auth.decorators import login_required
from ...models import Inscripcion
from usuarios.permisos import es_administrador


@login_required
def buscar_participante(request):

    busqueda = request.GET.get('q', '').strip() #lo que me envia el formulario

    inscripciones = Inscripcion.objects.none()

    #busca por nombres
    if busqueda:
        if es_administrador(request.user):
            inscripciones = Inscripcion.objects.filter(
            Q(usuario__username__icontains=busqueda),
            estado='ACTIVA',  # solo inscripciones activas
        ).select_related('usuario','evento')
        
        else:
            inscripciones = Inscripcion.objects.filter(
            Q(usuario__username__icontains=busqueda),
            evento__organizador=request.user,
            estado='ACTIVA',  # solo inscripciones activas
        ).select_related('usuario','evento')

    
    contexto = {
                'inscripciones': inscripciones,
                'busqueda': busqueda
            }

    return render(
        request,
        'asistencia/buscar_participante.html',
        contexto
    )
