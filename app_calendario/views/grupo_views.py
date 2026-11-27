from django.shortcuts import render, redirect
from app_calendario.services.grupo_service import (
    listar_grupos_usuario, crear_grupo, obtener_detalle_grupo,
    modificar_grupo, eliminar_grupo, agregar_miembro_por_email, quitar_miembro
)


def grupos_view(request):
    if 'usuario_id' not in request.session:
        return redirect('login')

    id_usuario = request.session['usuario_id']
    mensaje_exito = None
    mensaje_error = None

    if request.method == 'POST':
        exito, mensaje = crear_grupo(
            id_usuario,
            request.POST.get('nombre', ''),
            request.POST.get('descripcion', '')
        )
        if exito:
            mensaje_exito = mensaje
        else:
            mensaje_error = mensaje

    grupos = listar_grupos_usuario(id_usuario)
    return render(request, 'app_calendario/grupos.html', {
        'grupos': grupos,
        'mensaje_exito': mensaje_exito,
        'mensaje_error': mensaje_error,
        'nombre_usuario': request.session.get('usuario_nombre')
    })


def detalle_grupo_view(request, id_grupo):
    if 'usuario_id' not in request.session:
        return redirect('login')

    id_usuario = request.session['usuario_id']
    mensaje_exito = None
    mensaje_error = None

    if request.method == 'POST':
        accion = request.POST.get('accion')
        if accion == 'agregar_miembro':
            exito, mensaje = agregar_miembro_por_email(
                id_grupo, request.POST.get('email', ''), id_usuario
            )
        elif accion == 'editar_nombre':
            exito, mensaje = modificar_grupo(
                id_grupo,
                id_usuario,
                request.POST.get('nombre', ''),
                request.POST.get('descripcion', '')
            )
        else:
            exito, mensaje = False, "Acción no válida."

        if exito:
            mensaje_exito = mensaje
        else:
            mensaje_error = mensaje

    grupo = obtener_detalle_grupo(id_grupo, id_usuario)
    if not grupo:
        return redirect('grupos')

    return render(request, 'app_calendario/detalle_grupo.html', {
        'grupo': grupo,
        'id_usuario_actual': id_usuario,
        'mensaje_exito': mensaje_exito,
        'mensaje_error': mensaje_error,
    })


def quitar_miembro_view(request, id_grupo, id_usuario_miembro):
    if 'usuario_id' not in request.session:
        return redirect('login')

    if request.method == 'POST':
        quitar_miembro(id_grupo, id_usuario_miembro, request.session['usuario_id'])
    return redirect('detalle_grupo', id_grupo=id_grupo)


def eliminar_grupo_view(request, id_grupo):
    if 'usuario_id' not in request.session:
        return redirect('login')

    if request.method == 'POST':
        eliminar_grupo(id_grupo, request.session['usuario_id'])
    return redirect('grupos')