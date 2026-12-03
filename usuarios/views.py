from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.models import Group, User
from django.shortcuts import get_object_or_404, redirect, render
from .forms import AsignarRolesForm, RegistroForm, UsuarioCrearForm, UsuarioEditarForm
from django.core.paginator import Paginator


@login_required
@permission_required("auth.view_user", raise_exception=True)  # solo quien puede ver usuarios
def lista_usuarios(request):
    usuarios = User.objects.order_by("username")
    # se muestran 10 usuarios por página
    paginator = Paginator(usuarios, 10)
    usuarios = paginator.get_page(request.GET.get("page"))

    return render(request, "usuarios/usuario_list.html", {"usuarios": usuarios})


@login_required
@permission_required("auth.add_user", raise_exception=True)
def crear_usuario(request):
    if request.method == "POST":
        formulario = UsuarioCrearForm(request.POST)
        if formulario.is_valid():
            formulario.save()  # guarda la contraseña con hash
            messages.success(request, "Usuario creado correctamente.")
            return redirect("usuarios:lista")
    else:
        formulario = UsuarioCrearForm()
    return render(request, "usuarios/usuario_form.html",
                  {"formulario": formulario, "titulo": "Nuevo usuario"})


@login_required
@permission_required("auth.change_user", raise_exception=True)
def editar_usuario(request, pk):
    usuario = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        # instance=usuario para modificar el que ya existe
        formulario = UsuarioEditarForm(request.POST, instance=usuario)
        if formulario.is_valid():
            formulario.save()
            messages.success(request, "Usuario modificado correctamente.")
            return redirect("usuarios:lista")
    else:
        formulario = UsuarioEditarForm(instance=usuario)
    return render(request, "usuarios/usuario_form.html",
                  {"formulario": formulario, "titulo": "Editar usuario"})


@login_required
@permission_required("auth.change_user", raise_exception=True)
def cambiar_estado_usuario(request, pk):
    # activa o desactiva, no se borra para no perder sus datos
    usuario = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        if usuario == request.user:
            messages.error(request, "No puedes desactivar tu propia cuenta.")
        else:
            usuario.is_active = not usuario.is_active
            usuario.save()
            estado = "activada" if usuario.is_active else "desactivada"
            messages.success(request, f"La cuenta de {usuario.username} fue {estado}.")
    return redirect("usuarios:lista")


# registro de participantes, sin login porque es para gente que no tiene cuenta
def registro(request):
    if request.user.is_authenticated:
        return redirect("inicio")  # si ya tiene sesion no necesita registrarse
    if request.method == "POST":
        formulario = RegistroForm(request.POST)
        if formulario.is_valid():
            usuario = formulario.save()
            # todo el que se registra queda como Participante
            participante, _ = Group.objects.get_or_create(name="Participante")
            usuario.groups.add(participante)
            messages.success(request, "Cuenta creada. Ya puedes iniciar sesión.")
            return redirect("login")
    else:
        formulario = RegistroForm()
    return render(request, "usuarios/registro.html", {"formulario": formulario})


# cambiar los roles de un usuario
@login_required
@permission_required("auth.change_user", raise_exception=True)
def asignar_roles(request, pk):
    usuario = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        formulario = AsignarRolesForm(request.POST)
        if formulario.is_valid():
            roles = formulario.cleaned_data["roles"]
            # un administrador no puede quitarse su propio rol, para no quedar sin acceso
            es_admin = usuario.groups.filter(name="Administrador").exists()
            if usuario == request.user and es_admin and not roles.filter(name="Administrador").exists():
                messages.error(request, "No puedes quitarte tu propio rol de Administrador.")
                return redirect("usuarios:lista")
            usuario.groups.set(roles)
            messages.success(request, f"Roles de {usuario.username} actualizados.")
            return redirect("usuarios:lista")
    else:
        # muestra marcados los roles que ya tiene
        formulario = AsignarRolesForm(initial={"roles": usuario.groups.all()})
    return render(request, "usuarios/asignar_roles.html", {"formulario": formulario, "usuario_editado": usuario})
