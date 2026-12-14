from django.contrib.auth.decorators import login_required
from ...models import Evento
from django.shortcuts import render, redirect
from django.core.paginator import Paginator
from usuarios.permisos import es_administrador


@login_required
def principal_staff(request):
    if es_administrador(request.user):
        eventos = Evento.objects.all()

    elif request.user.groups.filter(name='Organizador').exists():
        eventos = Evento.objects.filter(
            organizador=request.user
        )

    else:
        return redirect('inicio')
    
    paginator = Paginator(eventos, 10)

    numero_pagina = request.GET.get('page')

    page_obj = paginator.get_page(numero_pagina)

    contexto = {
        "eventos": page_obj,
        "page_obj": page_obj
    
    }

    return render(
        request,
        "asistencia/pagina_principal_asistencia.html",        
        contexto
    )

