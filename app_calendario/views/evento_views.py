# Archivo encargado de crear, leer, actualizar y eliminar los eventos personales del usuario
from django.shortcuts import render, redirect 
from app_calendario.services.evento_service import ( # Importamos las operaciones que vamos a hacer sobre la base de datos, para coordinar 
    listar_eventos_usuario, crear_evento, obtener_evento_por_id,
    modificar_evento, eliminar_evento
)

def calendario_view(request):
    if 'usuario_id' not in request.session: # verifica que la sesion este iniciada para acceder a esta pagina
        return redirect('login')

    id_usuario = request.session['usuario_id'] # Recuperamos el id del usuario logueado para poder filtrar sus eventos
    mensaje_exito = None
    mensaje_error = None

    # Si el usuario pidio crear un nuevo evento
    if request.method == 'POST': # Extraemos cada campo y se pasan como argumentos con nombre a crear_evento
        exito, mensaje = crear_evento( 
            id_usuario=id_usuario,
            titulo=request.POST.get('titulo', ''),
            descripcion=request.POST.get('descripcion', ''),
            tipo=request.POST.get('tipo', ''),
            es_recurrente=request.POST.get('es_recurrente', '1'), # 1 si es recurrente y 0 si es puntual
            dia_semana=request.POST.get('dia_semana', ''), # Numero del 1 (Lunes) al 7 (Domingo)
            fecha_especifica=request.POST.get('fecha_especifica', ''), # Formato YYYY-MM-DD
            hora_inicio=request.POST.get('hora_inicio', ''), 
            hora_fin=request.POST.get('hora_fin', '')
        )
        # Según el resultado del servicio (validación de horas, campos obligatorios, etc.), guardamos el aviso
        if exito:
            mensaje_exito = mensaje
        else:
            mensaje_error = mensaje
    # consultamos la lista actualizada de compromisos del usuario para dibujarlos en la tabla
    eventos = listar_eventos_usuario(id_usuario)
    return render(request, 'app_calendario/calendario.html', {
        'eventos': eventos,
        'mensaje_exito': mensaje_exito,
        'mensaje_error': mensaje_error,
        'nombre_usuario': request.session.get('usuario_nombre')
    })


def editar_evento_view(request, id_evento): # Recibe el id del evento directamente desde la URL
    if 'usuario_id' not in request.session: # Exigimos sesion activa
        return redirect('login')

    id_usuario = request.session['usuario_id']
    evento = obtener_evento_por_id(id_evento, id_usuario) # Busca el evento verificando también que pertenezca al usuario logueado (seguridad contra acceso ajeno)
    if not evento: # Si el evento no existe o pertenece a otro usuario, lo devuelve sin errores a su calendario
        return redirect('calendario')

    if request.method == 'POST':
        exito, mensaje = modificar_evento( # Se envía el formulario con los datos modificados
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
        if exito: # Si se guardan los cambios con exito se redirige a la pantalla principal de calendario
            return redirect('calendario')
        return render(request, 'app_calendario/editar_evento.html', { # Si hubo un error vuelve al formulario de edicion con un aviso
            'evento': evento,
            'mensaje_error': mensaje
        })

    return render(request, 'app_calendario/editar_evento.html', {'evento': evento})


# Recibe los id del evento 
def eliminar_evento_view(request, id_evento):
    if 'usuario_id' not in request.session:
        return redirect('login') # Requiere la sesión activa

    if request.method == 'POST': # Elimina solo si se confirma la accion
        eliminar_evento(id_evento, request.session['usuario_id']) # Se pasa el id para verificar que no borras los eventos de nadie más
    return redirect('calendario') # Se redirige devuelta al calendario actualizado

