
from django.shortcuts import render, get_object_or_404
from ...models import Evento, Inscripcion
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from usuarios.permisos import es_administrador


@login_required
def mostrar(request, evento_id):

    evento = get_object_or_404(
            Evento,
            id=evento_id
        )


     
    
    if evento.organizador != request.user and not es_administrador(request.user):
        raise PermissionDenied



    inscripciones = Inscripcion.objects.filter(
        evento=evento
    ).select_related('asistencia')

    paginator = Paginator(inscripciones, 30)
    
    numero_pagina = request.GET.get('page')

    page_obj = paginator.get_page(numero_pagina)

    contexto = {
        "evento": evento,
#        
        "inscripciones": inscripciones,
        "page_obj": page_obj

        }
    return render(
        request,
        "asistencia/mostrar_asistencia.html",
        contexto
    )

