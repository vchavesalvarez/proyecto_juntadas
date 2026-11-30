# Archivo encargado de gestionar grupos, integrantes, juntadas y busqueda de disponibilidad horaria 
from django.shortcuts import render, redirect
# Servicios de administración de grupos y eventos grupales 
from app_calendario.services.grupo_service import (
    listar_grupos_usuario, crear_grupo, obtener_detalle_grupo,
    modificar_grupo, eliminar_grupo, agregar_miembro_por_email, quitar_miembro,
    listar_eventos_grupo, modificar_evento_grupal, eliminar_evento_grupal,
    unirse_evento_grupal
)
# Funciones de coincidencia horaria (cálculo de franjas libres en común y creación masiva de eventos)
from app_calendario.services.disponibilidad_service import calcular_disponibilidad_grupo, crear_evento_grupal


def grupos_view(request):
    if 'usuario_id' not in request.session: # Usuario autenticado 
        return redirect('login')

    id_usuario = request.session['usuario_id']
    mensaje_exito = None
    mensaje_error = None

    if request.method == 'POST': # Si se quiere crear un nuevo grupo
        exito, mensaje = crear_grupo(
            id_usuario,
            request.POST.get('nombre', ''),
            request.POST.get('descripcion', '')
        )
        if exito:
            mensaje_exito = mensaje
        else:
            mensaje_error = mensaje

    grupos = listar_grupos_usuario(id_usuario) # Lista de todos los grupos en los que el usuario es creador o integrante
    return render(request, 'app_calendario/grupos.html', {
        'grupos': grupos,
        'mensaje_exito': mensaje_exito,
        'mensaje_error': mensaje_error,
        'nombre_usuario': request.session.get('usuario_nombre')
    })

# Vista principal de un grupo específico, recibe 'id_grupo' desde la URL
def detalle_grupo_view(request, id_grupo):
    if 'usuario_id' not in request.session:
        return redirect('login')

    id_usuario = request.session['usuario_id']
    mensaje_exito = None
    mensaje_error = None
    
    # Esta pantalla tiene 5 formularios distintos (agregar miembro, editar grupo, editar juntada, eliminar juntada y sumarse a una juntada), 
    # usamos un campo oculto <input type="hidden" name="accion" value="..."> para saber qué operación pidió el usuario
    if request.method == 'POST':
        accion = request.POST.get('accion')
        if accion == 'agregar_miembro': # Solo el creador del grupo puede invitar usuarios registrados por email
            exito, mensaje = agregar_miembro_por_email(
                id_grupo, request.POST.get('email', ''), id_usuario
            )
        elif accion == 'editar_nombre': # Actualiza el nombre y la descripción del grupo (validando permisos)
            exito, mensaje = modificar_grupo(
                id_grupo,
                id_usuario,
                request.POST.get('nombre', ''),
                request.POST.get('descripcion', '')
            )
        elif accion == 'editar_evento_grupal': # Modifica una juntada existente en las agendas de todos los integrantes del grupo
            # Se envían tanto los valores originales para localizarla como los nuevos valores
            exito, mensaje = modificar_evento_grupal(
                id_grupo, id_usuario,
                request.POST.get('titulo_orig', ''),
                request.POST.get('fecha_orig', ''),
                request.POST.get('dia_orig', ''),
                request.POST.get('h_ini_orig', ''),
                request.POST.get('h_fin_orig', ''),
                request.POST.get('nuevo_titulo', ''),
                request.POST.get('nueva_desc', ''),
                request.POST.get('nuevo_tipo', 'Reunión'),
                request.POST.get('nueva_fecha', ''),
                request.POST.get('nuevo_dia', ''),
                request.POST.get('nueva_h_ini', ''),
                request.POST.get('nueva_h_fin', ''),
                request.POST.get('es_recurrente', '0'),
            )
        elif accion == 'eliminar_evento_grupal':
            exito, mensaje = eliminar_evento_grupal( # Elimina la juntada sincronizada del calendario de todos los miembros del grupo
                id_grupo, id_usuario,
                request.POST.get('titulo', ''),
                request.POST.get('es_recurrente', '0'),
                request.POST.get('fecha', ''),
                request.POST.get('dia_semana', ''),
                request.POST.get('h_ini', ''),
                request.POST.get('h_fin', ''),
            )
        elif accion == 'unirse_evento_grupal':
            exito, mensaje = unirse_evento_grupal( # Permite que un integrante que había borrado la juntada (o entró tarde) vuelva a sumarla a su agenda
                id_grupo, id_usuario,
                request.POST.get('titulo', ''),
                request.POST.get('descripcion', ''),
                request.POST.get('tipo', 'Reunión'),
                request.POST.get('es_recurrente', '0'),
                request.POST.get('fecha', ''),
                request.POST.get('dia_semana', ''),
                request.POST.get('h_ini', ''),
                request.POST.get('h_fin', ''),
            )
        else:
            exito, mensaje = False, "Acción no válida."

        if exito:
            mensaje_exito = mensaje
        else:
            mensaje_error = mensaje

    grupo = obtener_detalle_grupo(id_grupo, id_usuario) # Obtenemos la info del grupo y sus miembros
    if not grupo:
        return redirect('grupos')

    eventos_grupo = listar_eventos_grupo(id_grupo, id_usuario) # Obtenemos las juntadas del grupo indicando quien confirmo y quien la elimino

    return render(request, 'app_calendario/detalle_grupo.html', {
        'grupo': grupo,
        'eventos_grupo': eventos_grupo,
        'id_usuario_actual': id_usuario,
        'mensaje_exito': mensaje_exito,
        'mensaje_error': mensaje_error,
    })


def quitar_miembro_view(request, id_grupo, id_usuario_miembro): # Eliminar un miembro o permitir que el usuario logueado abandone el grupo
    if 'usuario_id' not in request.session:
        return redirect('login')

    if request.method == 'POST':
        quitar_miembro(id_grupo, id_usuario_miembro, request.session['usuario_id'])
    return redirect('detalle_grupo', id_grupo=id_grupo) # Redirige de vuelta al detalle del mismo grupo pasando el parámetro nombrado id_grupo


def eliminar_grupo_view(request, id_grupo): # Borra el grupo completo (solo lo puede hacer el creador)
    if 'usuario_id' not in request.session:
        return redirect('login')

    if request.method == 'POST':
        eliminar_grupo(id_grupo, request.session['usuario_id'])
    return redirect('grupos')


def disponibilidad_grupo_view(request, id_grupo): # Pantalla del buscador de coincidencias horarias y creación de juntadas grupales
    if 'usuario_id' not in request.session:
        return redirect('login')

    id_usuario = request.session['usuario_id']
    grupo = obtener_detalle_grupo(id_grupo, id_usuario) # Verifica que el usuario sea miembro del grupo antes de dejarle ver los horarios disponibles
    if not grupo:
        return redirect('grupos')

    resultados = None
    mensaje_exito = None
    mensaje_error = None
    # Valores por defecto para los filtros de búsqueda (si hubo un relleno de formulario, conserva lo que escribió el usuario)
    fecha_desde = request.POST.get('fecha_desde', '')
    fecha_hasta = request.POST.get('fecha_hasta', '')
    hora_min = request.POST.get('hora_min', '08:00')
    hora_max = request.POST.get('hora_max', '23:00')
    duracion_min = request.POST.get('duracion_min', '60')

    if request.method == 'POST': # Despacha según cuál de los dos formularios de la página se envió ('calcular' o 'agendar')
        accion = request.POST.get('accion', 'calcular')

        if accion == 'agendar': # Crea el evento grupal en el calendario personal de TODOS los miembros del grupo
            exito, mensaje = crear_evento_grupal(
                id_grupo,
                id_usuario,
                request.POST.get('titulo', ''),
                request.POST.get('descripcion', ''),
                request.POST.get('tipo', 'Reunión'),
                request.POST.get('es_recurrente', '0'),
                request.POST.get('fecha_evento', ''),
                request.POST.get('dia_semana', ''),
                request.POST.get('hora_inicio', ''),
                request.POST.get('hora_fin', ''),
            )
            if exito:
                mensaje_exito = mensaje
            else:
                mensaje_error = mensaje
        else:
            try: # Convierte la duración mínima a entero de forma segura evitando errores si llega texto vacío
                duracion_int = int(duracion_min)
            except ValueError:
                duracion_int = 0

            exito, mensaje, resultados = calcular_disponibilidad_grupo(  # Ejecutamos el algoritmo de interseccion de agendas de todos los integrantes del grupo
                id_grupo, id_usuario, fecha_desde, fecha_hasta, hora_min, hora_max, duracion_int
            )
            if not exito:
                mensaje_error = mensaje
                resultados = None

    return render(request, 'app_calendario/disponibilidad_grupo.html', { # Renderizamos la plantilla devolviendo los filtros elegidos para que no se borren al buscar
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