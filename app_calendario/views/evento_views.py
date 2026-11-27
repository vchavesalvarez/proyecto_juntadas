from django.shortcuts import render, redirect
from app_calendario.services.evento_service import (
    listar_eventos_usuario, crear_evento, obtener_evento_por_id,
    modificar_evento, eliminar_evento
)

def calendario_view(request):
    if 'usuario_id' not in request.session:
        return redirect('login')

    id_usuario = request.session['usuario_id']
    mensaje_exito = None
    mensaje_error = None

    if request.method == 'POST':
        exito, mensaje = crear_evento(
            id_usuario=id_usuario,
            titulo=request.POST.get('titulo', ''),
            descripcion=request.POST.get('descripcion', ''),
            tipo=request.POST.get('tipo', ''),
            es_recurrente=request.POST.get('es_recurrente', '1'),
            dia_semana=request.POST.get('dia_semana', ''),
            fecha_especifica=request.POST.get('fecha_especifica', ''),
            hora_inicio=request.POST.get('hora_inicio', ''),
            hora_fin=request.POST.get('hora_fin', '')
        )
        if exito:
            mensaje_exito = mensaje
        else:
            mensaje_error = mensaje

    eventos = listar_eventos_usuario(id_usuario)
    return render(request, 'app_calendario/calendario.html', {
        'eventos': eventos,
        'mensaje_exito': mensaje_exito,
        'mensaje_error': mensaje_error,
        'nombre_usuario': request.session.get('usuario_nombre')
    })


def editar_evento_view(request, id_evento):
    if 'usuario_id' not in request.session:
        return redirect('login')

    id_usuario = request.session['usuario_id']
    evento = obtener_evento_por_id(id_evento, id_usuario)
    if not evento:
        return redirect('calendario')

    if request.method == 'POST':
        exito, mensaje = modificar_evento(
            id_evento=id_evento,
            id_usuario=id_usuario,
            titulo=request.POST.get('titulo', ''),
            descripcion=request.POST.get('descripcion', ''),
            tipo=request.POST.get('tipo', ''),
            es_recurrente=request.POST.get('es_recurrente', '1'),
            dia_semana=request.POST.get('dia_semana', ''),
            fecha_especifica=request.POST.get('fecha_especifica', ''),
            hora_inicio=request.POST.get('hora_inicio', ''),
            hora_fin=request.POST.get('hora_fin', '')
        )
        if exito:
            return redirect('calendario')
        return render(request, 'app_calendario/editar_evento.html', {
            'evento': evento,
            'mensaje_error': mensaje
        })

    return render(request, 'app_calendario/editar_evento.html', {'evento': evento})



def eliminar_evento_view(request, id_evento):
    if 'usuario_id' not in request.session:
        return redirect('login')

    if request.method == 'POST':
        eliminar_evento(id_evento, request.session['usuario_id'])
    return redirect('calendario')
