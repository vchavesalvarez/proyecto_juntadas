# Importamos el conector con SQL 
from django.db import connection

DIAS_SEMANA = { # Diccionario para traducir numero de dia guardado en base de datos a su nombre
    1: 'Lunes', 2: 'Martes', 3: 'Miércoles', 4: 'Jueves',
    5: 'Viernes', 6: 'Sábado', 7: 'Domingo'
}


# Función para validar el inicio y fin de fechas y horarios
def validar_rango_inicio_fin(inicio, fin, permitir_igual=False):
    # Valida que el fin no este antes que el inicio, funciona con fechas, horas y minutos.
    if permitir_igual:
        return fin >= inicio
    return fin > inicio


# Funcion de CONSULTA - trae todos los eventos del usuario logueado
def listar_eventos_usuario(id_usuario): 
    with connection.cursor() as cursor: 
        # Traemos todos los eventos del usuario ordenando primero los recurrentes por dia de semana y despues los puntuales por fecha y hora
        sql = """
            SELECT id_evento, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin
            FROM eventos_calendario
            WHERE id_usuario = %s
            ORDER BY es_recurrente DESC, dia_semana ASC, fecha_especifica ASC, hora_inicio ASC
        """
        cursor.execute(sql, [id_usuario])
        filas = cursor.fetchall() # Guardamos las filas encontradas

    eventos = [] # Transforma cada fila de la base de datos en un diccionario más cómodo para usar en html
    for f in filas:
        eventos.append({
            'id_evento': f[0],
            'titulo': f[1],
            'descripcion': f[2] or '', # si la descripcion viene nula se reemplaza con texto vaciío
            'tipo': f[3] or '',
            'es_recurrente': f[4],
            'dia_semana': f[5],
            'nombre_dia': DIAS_SEMANA.get(f[5], ''), # Buscamos el nombre del dia en el diccionario y si es None devuelve " "
            'fecha_especifica': f[6],
            'hora_inicio': str(f[7])[:5],
            'hora_fin': str(f[8])[:5],
        })
    return eventos


# Funcion de ALTA - se valida todo antes de insertar el evento en la base de datos
def crear_evento(id_usuario, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin):
    
    if not titulo or not titulo.strip() or not hora_inicio or not hora_fin: # Verificar que los campos no esten vacios o llenos de espacios
        return False, "Completar título, hora de inicio y hora de fin."
    
    if not validar_rango_inicio_fin(hora_inicio, hora_fin): # comprobar que la hora de fin sea posterior a la de inicio.
        return False, "La hora de fin debe ser posterior a la hora de inicio."


    es_rec = 1 if es_recurrente == '1' else 0 # Convertimos el valor del formulario a entero
    if es_rec == 1:
        if not dia_semana: # Si es semanal exige un dia de la semana y fecha especifica queda en None
            return False, "Seleccioná un día de la semana para el evento recurrente."
        fecha_sql = None
        dia_sql = int(dia_semana)
    else:
        if not fecha_especifica: # Si es puntual, exige fecha exacta y deja el dia de la semana en None
            return False, "Seleccioná una fecha para el evento puntual."
        fecha_sql = fecha_especifica
        dia_sql = None
        
    desc_sql = descripcion.strip() if descripcion and descripcion.strip() else None     # Limpia espacios sobrantes en campos opcionales. si quedan vacíos, se guarda None.
    tipo_sql = tipo.strip() if tipo and tipo.strip() else None

    try:
        with connection.cursor() as cursor:
            sql = """
                INSERT INTO eventos_calendario
                (id_usuario, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(sql, [id_usuario, titulo.strip(), desc_sql, tipo_sql, es_rec, dia_sql, fecha_sql, hora_inicio, hora_fin])
        return True, "Evento creado correctamente."
    except Exception as e:
        return False, f"Error al guardar el evento: {e}"
        
# Funcion auxiliar que aparezca el formulario para editar solo para el usuario logueado            
def obtener_evento_por_id(id_evento, id_usuario):
    with connection.cursor() as cursor:
        # Buscamos evento filtrando por id de evento y id de usuario 
        sql = """
            SELECT id_evento, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin
            FROM eventos_calendario
            WHERE id_evento = %s AND id_usuario = %s
        """
        cursor.execute(sql, [id_evento, id_usuario])
        f = cursor.fetchone() # Trae un unico registro

    if not f:
        return None
    return { # Diccionario formateado por la comodidad del HTML
        'id_evento': f[0],
        'titulo': f[1],
        'descripcion': f[2] or '',
        'tipo': f[3] or '',
        'es_recurrente': f[4],
        'dia_semana': f[5],
        'fecha_especifica': str(f[6]) if f[6] else '',
        'hora_inicio': str(f[7])[:5],
        'hora_fin': str(f[8])[:5],
    }


# Funcion de MODIFICACION - Actualiza solo si el evento pertenece al usuario
def modificar_evento(id_evento, id_usuario, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin):
    if not titulo or not titulo.strip() or not hora_inicio or not hora_fin: # Valida presencia de campos obligatorios
        return False, "Completar todos los campos obligatorios."

    if not validar_rango_inicio_fin(hora_inicio, hora_fin):
        return False, "La hora de fin debe ser posterior a la hora de inicio."
    
    # Valores limpios dependiendo si el evento es semanal o puntual
    es_rec = 1 if es_recurrente == '1' else 0
    dia_sql = int(dia_semana) if es_rec == 1 and dia_semana else None
    fecha_sql = fecha_especifica if es_rec == 0 and fecha_especifica else None
    desc_sql = descripcion.strip() if descripcion and descripcion.strip() else None
    tipo_sql = tipo.strip() if tipo and tipo.strip() else None

    try:
        with connection.cursor() as cursor:
            # Actualizamos registro en SQL asegurando que sea para el usuario logueado
            sql = """
                UPDATE eventos_calendario
                SET titulo = %s, descripcion = %s, tipo = %s, es_recurrente = %s, dia_semana = %s, fecha_especifica = %s, hora_inicio = %s, hora_fin = %s
                WHERE id_evento = %s AND id_usuario = %s
            """
            cursor.execute(sql, [titulo.strip(), desc_sql, tipo_sql, es_rec, dia_sql, fecha_sql, hora_inicio, hora_fin, id_evento, id_usuario])
        return True, "Evento actualizado correctamente."
    except Exception as e:
        return False, f"Error al actualizar el evento: {e}"   

# Funcion de BAJA - eliminar eventos solo de calendario propio
def eliminar_evento(id_evento, id_usuario):
    try:
        with connection.cursor() as cursor:
            # Borra el evento solo si coincide su ID y pertenece al usuario activo
            sql = "DELETE FROM eventos_calendario WHERE id_evento = %s AND id_usuario = %s"
            cursor.execute(sql, [id_evento, id_usuario])
        return True, "Evento eliminado correctamente."
    except Exception as e:
        return False, f"Error al eliminar el evento: {e}"
    