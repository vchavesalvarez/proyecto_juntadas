from django.db import connection

DIAS_SEMANA = {
    1: 'Lunes',
    2: 'Martes',
    3: 'Miércoles',
    4: 'Jueves',
    5: 'Viernes',
    6: 'Sábado',
    7: 'Domingo'
}

def listar_eventos_usuario(id_usuario):
    """Consulta (C): Trae todos los eventos del usuario logueado."""
    with connection.cursor() as cursor:
        sql = """
            SELECT id_evento, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin
            FROM eventos_calendario
            WHERE id_usuario = %s
            ORDER BY es_recurrente DESC, dia_semana ASC, fecha_especifica ASC, hora_inicio ASC
        """
        cursor.execute(sql, [id_usuario])
        filas = cursor.fetchall()

    eventos = []
    for f in filas:
        eventos.append({
            'id_evento': f[0],
            'titulo': f[1],
            'descripcion': f[2] or '',
            'tipo': f[3] or '',
            'es_recurrente': f[4],
            'dia_semana': f[5],
            'nombre_dia': DIAS_SEMANA.get(f[5], ''),
            'fecha_especifica': f[6],
            'hora_inicio': str(f[7])[:5],
            'hora_fin': str(f[8])[:5],
        })
    return eventos


def crear_evento(id_usuario, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin):
    """Alta (A): Valida campos y rango horario antes de insertar."""
    if not titulo or not hora_inicio or not hora_fin:
        return False, "Completar título, hora de inicio y hora de fin."

    if hora_fin <= hora_inicio:
        return False, "La hora de fin debe ser posterior a la hora de inicio."

    es_rec = 1 if es_recurrente == '1' else 0
    if es_rec == 1:
        if not dia_semana:
            return False, "Seleccioná un día de la semana para el evento recurrente."
        fecha_sql = None
        dia_sql = int(dia_semana)
    else:
        if not fecha_especifica:
            return False, "Seleccioná una fecha para el evento puntual."
        fecha_sql = fecha_especifica
        dia_sql = None
        
    desc_sql = descripcion.strip() if descripcion and descripcion.strip() else None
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
    

def obtener_evento_por_id(id_evento, id_usuario):
    """Auxiliar para cargar el formulario de edición verificando dueño."""
    with connection.cursor() as cursor:
        sql = """
            SELECT id_evento, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin
            FROM eventos_calendario
            WHERE id_evento = %s AND id_usuario = %s
        """
        cursor.execute(sql, [id_evento, id_usuario])
        f = cursor.fetchone()

    if not f:
        return None
    return {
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


def modificar_evento(id_evento, id_usuario, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin):
    """Modificación (M): Actualiza solo si el evento pertenece al usuario."""
    if not titulo or not hora_inicio or not hora_fin:
        return False, "Completar todos los campos obligatorios."

    if hora_fin <= hora_inicio:
        return False, "La hora de fin debe ser posterior a la hora de inicio."

    es_rec = 1 if es_recurrente == '1' else 0
    dia_sql = int(dia_semana) if es_rec == 1 and dia_semana else None
    fecha_sql = fecha_especifica if es_rec == 0 and fecha_especifica else None
    desc_sql = descripcion.strip() if descripcion and descripcion.strip() else None
    tipo_sql = tipo.strip() if tipo and tipo.strip() else None

    try:
        with connection.cursor() as cursor:
            sql = """
                UPDATE eventos_calendario
                SET titulo = %s, descripcion = %s, tipo = %s, es_recurrente = %s, dia_semana = %s, fecha_especifica = %s, hora_inicio = %s, hora_fin = %s
                WHERE id_evento = %s AND id_usuario = %s
            """
            cursor.execute(sql, [titulo.strip(), desc_sql, tipo_sql, es_rec, dia_sql, fecha_sql, hora_inicio, hora_fin, id_evento, id_usuario])
        return True, "Evento actualizado correctamente."
    except Exception as e:
        return False, f"Error al actualizar el evento: {e}"
    

def eliminar_evento(id_evento, id_usuario):
    """Baja (B): Elimina solo si el evento pertenece al usuario logueado."""
    try:
        with connection.cursor() as cursor:
            sql = "DELETE FROM eventos_calendario WHERE id_evento = %s AND id_usuario = %s"
            cursor.execute(sql, [id_evento, id_usuario])
        return True, "Evento eliminado correctamente."
    except Exception as e:
        return False, f"Error al eliminar el evento: {e}"
    