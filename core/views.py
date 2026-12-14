from django.db import transaction
from django.db.models import ProtectedError
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render, redirect, get_object_or_404
from .models.categoria import Categoria
from .models.evento import Evento
from .forms import EventoForm
from django.db.models import Case, Count, ExpressionWrapper, F, IntegerField, Q, Value, When
from .forms import BuscarEventoForm, LugarForm, MisEventosFiltroForm
from usuarios.permisos import grupo_requerido, es_administrador
from django.contrib import messages
from django.utils import timezone
from .models.lugar import Lugar
from .models import Inscripcion
from django.utils.dateparse import parse_date
from django.core.paginator import Paginator



# --- VISTA PRINCIPAL ---
@login_required
def inicio(request):
    # revisa si el usuario es administrador para mostrarle sus opciones
    es_admin = es_administrador(request.user)
    return render(request, "core/index.html", {"es_admin": es_admin})


# --- VISTAS DE CATEGORIAS ---
@login_required
@grupo_requerido("Administrador")
def lista_categorias(request):
    categorias = Categoria.objects.all().order_by('-creado_en')
    return render(request, 'core/categoria_list.html', {'categorias': categorias})

@login_required
@grupo_requerido("Administrador")
def crear_categoria(request):
    if request.method == 'POST':
        nombre = request.POST.get('nombre')
        descripcion = request.POST.get('descripcion')
        estado = request.POST.get('estado') == 'on'

        if nombre and nombre.strip():
            # no se permiten dos categorías con el mismo nombre (sin importar mayúsculas)
            if Categoria.objects.filter(nombre__iexact=nombre.strip()).exists():
                messages.error(request, "Ya existe una categoría con ese nombre.")
            else:
                Categoria.objects.create(
                    nombre=nombre.strip(),
                    descripcion=descripcion.strip() if descripcion else '',
                    estado=estado
                )
                return redirect('lista_categorias')

            
    return render(request, 'core/categoria_form.html')

@login_required
@grupo_requerido("Administrador")
def editar_categoria(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk)
    if request.method == 'POST':
        nombre = request.POST.get('nombre')
        descripcion = request.POST.get('descripcion')
        estado = request.POST.get('estado') == 'on'
        
        if nombre and nombre.strip():
            # no compararse consigo misma al editar
            if Categoria.objects.filter(nombre__iexact=nombre.strip()).exclude(pk=categoria.pk).exists():
                messages.error(request, "Ya existe una categoría con ese nombre.")
            else:
                categoria.nombre = nombre.strip()
                categoria.descripcion = descripcion.strip() if descripcion else ''
                categoria.estado = estado
                categoria.save()
                return redirect('lista_categorias')
            
    return render(request, 'core/categoria_form.html', {'categoria': categoria})



# --- VISTAS DE EVENTOS ---
@login_required
def lista_eventos(request):
    eventos = Evento.objects.select_related('categoria', 'lugar').all().order_by('-fecha_inicio')

    # Ocultar eventos finalizados: solo el administrador ve los eventos que ya terminaron
    es_admin = es_administrador(request.user)
    if not es_admin:
        eventos = eventos.filter(fecha_fin__gt=timezone.now())

    # Obtener parámetros del filtro GET (#53)
    categoria_id = request.GET.get('categoria', '').strip()
    fecha_desde = request.GET.get('fecha_desde', '').strip()
    fecha_hasta = request.GET.get('fecha_hasta', '').strip()

    # Filtrar por categoría
    if categoria_id:
        eventos = eventos.filter(categoria_id=categoria_id)

    # Filtrar por fecha desde
    if fecha_desde:
        f_desde = parse_date(fecha_desde)
        if f_desde:
            eventos = eventos.filter(fecha_inicio__date__gte=f_desde)

    # Filtrar por fecha hasta
    if fecha_hasta:
        f_hasta = parse_date(fecha_hasta)
        if f_hasta:
            eventos = eventos.filter(fecha_fin__date__lte=f_hasta)

    categorias = Categoria.objects.all().order_by('nombre')

    return render(request, 'core/evento_list.html', {
        'eventos': eventos,
        'categorias': categorias,
        'categoria_seleccionada': categoria_id,
        'fecha_desde': fecha_desde,
        'fecha_hasta': fecha_hasta,
        'es_admin': es_admin,
    })


# un evento finalizado o cancelado ya no se puede editar, reagendar ni cancelar
def evento_bloqueado(evento):
    return evento.estado == 'CANCELADO' or evento.fecha_fin <= timezone.now()

@login_required
@permission_required("core.add_evento", raise_exception=True)  # solo quien puede crear eventos
def crear_evento(request):
    if request.method == 'POST':
        form = EventoForm(request.POST)
        if form.is_valid():
            evento = form.save(commit=False)
            evento.organizador = request.user # asigna el usuario en sesion
            evento.save()
            return redirect('mis_eventos')
    else:
        form = EventoForm()
    return render(request, 'core/evento_form.html', {'form': form, 'titulo': 'Organizar Nuevo Evento'})

@login_required
@permission_required("core.change_evento", raise_exception=True)
def editar_evento(request, pk):
    evento = get_object_or_404(Evento, pk=pk)
    # Control de acceso: Solo el organizador o staff pueden modificar (HU-09)
    if request.user != evento.organizador and not es_administrador(request.user):
        raise PermissionDenied("No tienes permiso para modificar este evento.")
        # no se puede modificar un evento finalizado o cancelado, aunque se entre escribiendo la URL
    if evento_bloqueado(evento):
        messages.error(request, "No se puede modificar un evento finalizado o cancelado.")
        return redirect('mis_eventos')
        
    if request.method == 'POST':
        form = EventoForm(request.POST, instance=evento)
        if form.is_valid():
            form.save()
            return redirect('mis_eventos')
    else:
        form = EventoForm(instance=evento)
    return render(request, 'core/evento_form.html', {'form': form, 'titulo': 'Modificar Evento'})

@login_required
@permission_required("core.change_evento", raise_exception=True)
def cancelar_evento(request, pk):
    evento = get_object_or_404(Evento, pk=pk)
    # Control de acceso (HU-10)
    if request.user != evento.organizador and not es_administrador(request.user):
        raise PermissionDenied("No tienes permiso para cancelar este evento.")
    # no se puede modificar un evento finalizado o cancelado, aunque se entre escribiendo la URL
    if evento_bloqueado(evento):
        messages.error(request, "No se puede modificar un evento finalizado o cancelado.")
        return redirect('mis_eventos')
        
    if request.method == 'POST':
        evento.estado = 'CANCELADO'
        evento.save(update_fields=['estado'])
        # las inscripciones activas también se cancelan, así el participante lo ve en Mis inscripciones
        evento.inscripciones.filter(estado='ACTIVA').update(estado='CANCELADA')
        messages.success(request, f"El evento {evento.nombre} fue cancelado.")
    return redirect('mis_eventos')

@login_required
@permission_required("core.change_evento", raise_exception=True)
def eliminar_evento(request, pk):
    evento = get_object_or_404(Evento, pk=pk)
    # Control de acceso (HU-11)
    if request.user != evento.organizador and not es_administrador(request.user):
        raise PermissionDenied("No tienes permiso para eliminar este evento.")
    if request.method == 'POST':
        try:
            evento.delete()
            messages.success(request, "Evento eliminado correctamente.")
        except ProtectedError:
            # las inscripciones usan on_delete=PROTECT, así que no se puede borrar un evento con inscritos
            messages.error(request, "No se puede eliminar porque tiene inscripciones. Cancélalo en su lugar.")
    return redirect('mis_eventos')

    
@login_required
@permission_required("core.change_evento", raise_exception=True)
def reagendar_evento(request, pk):
    evento = get_object_or_404(Evento, pk=pk)
    
    # Control de acceso: Solo organizador o staff pueden reagendar
    if request.user != evento.organizador and not es_administrador(request.user):
        raise PermissionDenied("No tienes permiso para reagendar este evento.")
    # no se puede modificar un evento finalizado o cancelado, aunque se entre escribiendo la URL
    if evento_bloqueado(evento):
        messages.error(request, "No se puede modificar un evento finalizado o cancelado.")
        return redirect('mis_eventos')
        
    if request.method == 'POST':
        form = EventoForm(request.POST, instance=evento)
        if form.is_valid():
            evento_editado = form.save(commit=False)
            evento_editado.estado = 'REAGENDADO'
            evento_editado.save()
            return redirect('mis_eventos')
    else:
        form = EventoForm(instance=evento)
        
    return render(request, 'core/evento_form.html', {
        'form': form, 
        'titulo': f'Reagendar Evento: {evento.nombre}'
    })
# HU-12: buscar eventos por nombre, categoría, fecha o estado
@login_required
def buscar_eventos(request):
    es_admin = es_administrador(request.user)
    ahora = timezone.now()
    form = BuscarEventoForm(request.GET or None, es_admin=es_admin)

    # Cupos disponibles = cupo máximo - inscripciones activas
    eventos = (
        Evento.objects.select_related("categoria")
        .annotate(
            inscritos=Count("inscripciones", filter=Q(inscripciones__estado="ACTIVA"))
        )
        .annotate(
            cupos_disponibles=ExpressionWrapper(
                F("cupo_maximo") - F("inscritos"), output_field=IntegerField()
            )
        )
        # finalizado no se guarda en la base de datos: 1 si la fecha de término ya pasó, 0 si no
        .annotate(
            finalizado=Case(
                When(fecha_fin__lte=ahora, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        )
        # primero los que no han terminado y al final los finalizados
        .order_by("finalizado", "fecha_inicio")
    )

    # Issue #52: participantes y organizadores solo ven eventos que no han terminado;
    # el administrador ve todos para poder supervisar
    if not es_admin:
        eventos = eventos.filter(fecha_fin__gt=ahora)

    if form.is_valid():
        datos = form.cleaned_data
        if datos["nombre"]:
            eventos = eventos.filter(nombre__icontains=datos["nombre"].strip())
        if datos["categoria"]:
            eventos = eventos.filter(categoria=datos["categoria"])
        if datos["fecha"]:
            eventos = eventos.filter(
                fecha_inicio__date__lte=datos["fecha"],
                fecha_fin__date__gte=datos["fecha"],
            )
        if datos["estado"] == "FINALIZADO":
            # solo el administrador tiene esta opción en el filtro
            eventos = eventos.filter(fecha_fin__lte=ahora).exclude(estado="CANCELADO")
        elif datos["estado"]:
            eventos = eventos.filter(estado=datos["estado"])
    
    # Issue #63: Paginación de 6 eventos por página
    paginator = Paginator(eventos, 6)
    page_number = request.GET.get('page')
    eventos = paginator.get_page(page_number)

    return render(request, "core/evento_buscar.html", {"form": form, "eventos": eventos, "es_admin": es_admin})

# Issue #92: Mis eventos del organizador
@login_required
@permission_required("core.add_evento", raise_exception=True)
def mis_eventos(request):
    es_admin = es_administrador(request.user)
    ahora = timezone.now()
    form = MisEventosFiltroForm(request.GET or None)

    eventos = (
        Evento.objects.select_related("categoria", "lugar", "organizador")
        .annotate(
            inscritos=Count("inscripciones", filter=Q(inscripciones__estado="ACTIVA"))
        )
        # 1 si el evento ya terminó, 0 si no (igual que en buscar eventos)
        .annotate(
            finalizado=Case(
                When(fecha_fin__lte=ahora, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        )
        # primero los que no han terminado y al final los finalizados
        .order_by("finalizado", "fecha_inicio")
    )

    # el organizador ve solo sus eventos, el administrador ve todos
    if not es_admin:
        eventos = eventos.filter(organizador=request.user)

    if form.is_valid():
        datos = form.cleaned_data
        if datos["nombre"]:
            eventos = eventos.filter(nombre__icontains=datos["nombre"].strip())
        if datos["categoria"]:
            eventos = eventos.filter(categoria=datos["categoria"])
        if datos["lugar"]:
            eventos = eventos.filter(lugar=datos["lugar"])
        if datos["estado"] == "FINALIZADO":
            eventos = eventos.filter(fecha_fin__lte=ahora).exclude(estado="CANCELADO")
        elif datos["estado"] == "CANCELADO":
            eventos = eventos.filter(estado="CANCELADO")
        elif datos["estado"]:
            # los finalizados se muestran como "Finalizado", así que no entran en los otros estados
            eventos = eventos.filter(estado=datos["estado"], fecha_fin__gt=ahora)
        # rango de fechas: eventos que ocurren (aunque sea en parte) entre desde y hasta
        if datos["desde"]:
            eventos = eventos.filter(fecha_fin__date__gte=datos["desde"])
        if datos["hasta"]:
            eventos = eventos.filter(fecha_inicio__date__lte=datos["hasta"])

    # paginación de 6 eventos por página
    paginator = Paginator(eventos, 6)
    eventos = paginator.get_page(request.GET.get("page"))

    # los filtros actuales sin el número de página, para mantenerlos al cambiar de página
    filtros = request.GET.copy()
    filtros.pop("page", None)

    return render(request, "core/mis_eventos.html", {
        "form": form,
        "eventos": eventos,
        "es_admin": es_admin,
        "filtros": filtros.urlencode(),
        "hay_filtros": bool(filtros),
    })

#HU-13: inscribirse en un evento 

@login_required
@permission_required("core.add_inscripcion", raise_exception=True)
def inscribirse_en_evento(request, pk):
    evento = get_object_or_404(Evento, pk=pk)

    if request.method == 'POST':
        with transaction.atomic(): #es lo mismo de with lock cuando ocupamos hebras en algoritmos
            evento = Evento.objects.select_for_update().get(pk=pk) #bloquea el evento mientras un usuario se inscribe para evitar condicion de carrera
            ocupados = evento.inscripciones.filter(estado = 'ACTIVA').count()
            disponibles = evento.cupo_maximo - ocupados
            #busca si ya está inscrito en otro evento que se cruza en horario (inicio < fin del otro y fin > inicio del otro)
            choque = Inscripcion.objects.filter(
                usuario=request.user,
                estado='ACTIVA',
                evento__fecha_inicio__lt=evento.fecha_fin,
                evento__fecha_fin__gt=evento.fecha_inicio,
            ).exclude(evento=evento).exclude(evento__estado='CANCELADO').select_related('evento').first()

        #para poder inscribirse el evento debe estar abierto a inscripciones
            if evento.estado not in ('DISPONIBLE', 'REAGENDADO'):
                messages.error (request, "Este evento ya no acepta más inscripciones.")
        #no se puede inscribir en un evento terminado
            elif evento.fecha_fin <= timezone.now():
                messages.error (request, "Este evento ha finalizado.") 
        #el organizador puede participar en eventos de otros, pero no en el suyo
            elif evento.organizador == request.user:
                messages.error(request, "No puedes inscribirte en tu propio evento.")
        #no puede tener dos inscripciones activas en el mismo evento 
            elif evento.inscripciones.filter(usuario=request.user, estado = 'ACTIVA'). exists():
                messages.error (request, "Ya estás inscrito en este evento.")
        #no puede estar inscrito en dos eventos al mismo horario
            elif choque:
                messages.error(request, f"No puedes inscribirte: ya estás inscrito en «{choque.evento.nombre}» en ese mismo horario.")
        #para poder inscribirse debe haber al menos un cupo
            elif disponibles <= 0:
                messages.error(request, "No hay cupos disponibles para este evento.")

            else:
                Inscripcion.objects.create(usuario=request.user, evento=evento)
                messages.success(request, f"Te inscribiste en {evento.nombre}.")

    return redirect ('buscar_eventos')

# HU-14: consultar inscripciones de un evento
@login_required
@permission_required("core.add_evento", raise_exception=True)
def consultar_inscripciones(request):
    #  solo los eventos de este organizador
    mis_eventos = Evento.objects.filter(organizador=request.user).order_by('-fecha_inicio')

    # Valores por defecto (cuando aún no se elige evento)
    evento = None
    inscripciones = []
    ocupados = 0
    disponibles = 0

    # Si el usuario eligió un evento en el desplegable 
    evento_id = request.GET.get('evento')
    if evento_id:
        evento = get_object_or_404(mis_eventos, pk=evento_id)
        #  participantes y estado de cada inscripción
        inscripciones = evento.inscripciones.select_related('usuario').order_by('fecha_inscripcion')
        #  cupos ocupados y disponibles
        ocupados = inscripciones.filter(estado='ACTIVA').count()
        disponibles = evento.cupo_maximo - ocupados

    return render(request, 'core/inscripciones_evento.html', {
        'mis_eventos': mis_eventos,
        'evento': evento,
        'inscripciones': inscripciones,
        'ocupados': ocupados,
        'disponibles': disponibles,
    })

# --- VISTAS DE LUGARES ---

#  muestra todos los lugares, incluidos los precargados
@login_required
@grupo_requerido("Administrador")
def lista_lugares(request):
    lugares = Lugar.objects.all()
    return render(request, 'core/lugar_list.html', {'lugares': lugares})


# crear
@login_required
@grupo_requerido("Administrador")
def crear_lugar(request):
    if request.method == 'POST':
        form = LugarForm(request.POST)
        if form.is_valid():
            lugar = form.save()
            messages.success(request, f'Lugar "{lugar.nombre}" creado correctamente.')  # criterio 4
            return redirect('lista_lugares')
    else:
        form = LugarForm()
    return render(request, 'core/lugar_form.html', {'form': form, 'titulo': 'Nuevo lugar'})


#  modificar
@login_required
@grupo_requerido("Administrador")
def editar_lugar(request, pk):
    lugar = get_object_or_404(Lugar, pk=pk)
    if request.method == 'POST':
        form = LugarForm(request.POST, instance=lugar)
        if form.is_valid():
            form.save()
            messages.success(request, f'Lugar "{lugar.nombre}" actualizado correctamente.')  # criterio 4
            return redirect('lista_lugares')
    else:
        form = LugarForm(instance=lugar)
    return render(request, 'core/lugar_form.html', {'form': form, 'titulo': 'Modificar lugar'})


# desactivar (o volver a activar)
@login_required
@grupo_requerido("Administrador")
def cambiar_estado_lugar(request, pk):
    lugar = get_object_or_404(Lugar, pk=pk)
    if request.method == 'POST':
        lugar.estado = not lugar.estado
        lugar.save(update_fields=['estado', 'actualizado_en'])
        accion = 'activado' if lugar.estado else 'desactivado'
        messages.success(request, f'Lugar "{lugar.nombre}" {accion}.')  # criterio 4
    return redirect('lista_lugares')

# --- MIS INSCRIPCIONES (participante) ---
@login_required
@permission_required("core.add_inscripcion", raise_exception=True)
def mis_inscripciones(request):
    # solo las inscripciones del usuario conectado, las más recientes primero
    inscripciones = (
        Inscripcion.objects
        .filter(usuario=request.user)
        .select_related('evento', 'evento__lugar', 'asistencia')
        .order_by('-fecha_inscripcion')
    )



    return render(request, 'core/mis_inscripciones.html', {'inscripciones': inscripciones})

# HU-20: cancelar inscripción
@login_required
@permission_required("core.change_inscripcion", raise_exception=True)
def cancelar_inscripcion(request, pk):
    inscripcion = get_object_or_404(Inscripcion, pk=pk, usuario=request.user)

    if request.method == 'POST':
        if inscripcion.estado != 'ACTIVA':
            messages.error(request, "Esta inscripción ya estaba cancelada.")

        elif inscripcion.evento.fecha_fin <= timezone.now():
            messages.error(request, "No puedes cancelar tu inscripción de este evento ya que terminó.")
        else: 
            #no se borra, solo cambia de estado y el cupo queda libre
            inscripcion.estado = 'CANCELADA'
            inscripcion.save(update_fields=['estado'])
            messages.success(request,f"Cancelaste tu inscripción en {inscripcion.evento.nombre}.")

    return redirect('mis_inscripciones')

