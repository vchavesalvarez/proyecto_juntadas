from django.shortcuts import render, redirect
from app_calendario.services.grupo_service import (
    listar_grupos_usuario, crear_grupo, obtener_detalle_grupo,
    modificar_grupo, eliminar_grupo, agregar_miembro_por_email, quitar_miembro, listar_eventos_grupo
)
from app_calendario.services.disponibilidad_service import calcular_disponibilidad_grupo, crear_evento_grupal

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

    eventos_grupo = listar_eventos_grupo(id_grupo, id_usuario)

    return render(request, 'app_calendario/detalle_grupo.html', {
        'grupo': grupo,
        'eventos_grupo': eventos_grupo,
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

def disponibilidad_grupo_view(request, id_grupo):
    if 'usuario_id' not in request.session:
        return redirect('login')

    id_usuario = request.session['usuario_id']
    grupo = obtener_detalle_grupo(id_grupo, id_usuario)
    if not grupo:
        return redirect('grupos')

    resultados = None
    mensaje_exito = None
    mensaje_error = None
    fecha_desde = request.POST.get('fecha_desde', '')
    fecha_hasta = request.POST.get('fecha_hasta', '')
    hora_min = request.POST.get('hora_min', '08:00')
    hora_max = request.POST.get('hora_max', '23:00')
    duracion_min = request.POST.get('duracion_min', '60')

    if request.method == 'POST':
        accion = request.POST.get('accion', 'calcular')

        if accion == 'agendar':
            exito, mensaje = crear_evento_grupal(
                id_grupo,
                id_usuario,
                request.POST.get('titulo', ''),
                request.POST.get('descripcion', ''),
                request.POST.get('tipo', 'Reunión'),
                request.POST.get('fecha_evento', ''),
                request.POST.get('hora_inicio', ''),
                request.POST.get('hora_fin', ''),
            )
            if exito:
                mensaje_exito = mensaje
            else:
                mensaje_error = mensaje
        else:
            try:
                duracion_int = int(duracion_min)
            except ValueError:
                duracion_int = 0

            exito, mensaje, resultados = calcular_disponibilidad_grupo(
                id_grupo, id_usuario, fecha_desde, fecha_hasta, hora_min, hora_max, duracion_int
            )
            if not exito:
                mensaje_error = mensaje
                resultados = None

    return render(request, 'app_calendario/disponibilidad_grupo.html', {
        'grupo': grupo,
        'resultados': resultados,
        'mensaje_exito': mensaje_exito,
        'mensaje_error': mensaje_error,
        'fecha_desde': fecha_desde,
        'fecha_hasta': fecha_hasta,
        'hora_min': hora_min,
        'hora_max': hora_max,
        'duracion_min': duracion_min,
    })