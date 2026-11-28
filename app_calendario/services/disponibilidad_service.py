from datetime import datetime, timedelta
from django.db import connection


def _time_a_minutos(t):
    """Convierte datetime.time o timedelta a minutos desde las 00:00."""
    if isinstance(t, timedelta):
        return int(t.total_seconds() // 60)
    return t.hour * 60 + t.minute


def _minutos_a_str(minutos):
    """Convierte minutos desde las 00:00 a formato HH:MM."""
    h = minutos // 60
    m = minutos % 60
    return f"{h:02d}:{m:02d}"


def calcular_disponibilidad_grupo(
    id_grupo,
    id_usuario_solicitante,
    fecha_desde_str,
    fecha_hasta_str,
    hora_min_str="08:00",
    hora_max_str="23:00",
    duracion_minima_min=0,
):
    """
    Calcula las franjas horarias libres coincidentes para todos los miembros de un grupo
    en un rango de fechas dado.
    """
    try:
        fecha_desde = datetime.strptime(fecha_desde_str, "%Y-%m-%d").date()
        fecha_hasta = datetime.strptime(fecha_hasta_str, "%Y-%m-%d").date()
    except ValueError:
        return False, "Formato de fecha inválido.", []

    if fecha_hasta < fecha_desde:
        return False, "La fecha de fin debe ser igual o posterior a la fecha de inicio.", []

    if (fecha_hasta - fecha_desde).days > 31:
        return False, "El rango máximo de búsqueda es de 31 días.", []

    try:
        h_min = int(hora_min_str.split(":")[0]) * 60 + int(hora_min_str.split(":")[1])
        h_max = int(hora_max_str.split(":")[0]) * 60 + int(hora_max_str.split(":")[1])
    except (ValueError, IndexError):
        return False, "Formato de horario límite inválido.", []

    if h_max <= h_min:
        return False, "La hora límite de fin debe ser posterior a la de inicio.", []

    with connection.cursor() as cursor:
        # 1. Validar pertenencia del solicitante al grupo (S2-04 / US-05)
        cursor.execute(
            "SELECT 1 FROM miembros_grupo WHERE id_grupo = %s AND id_usuario = %s",
            [id_grupo, id_usuario_solicitante],
        )
        if not cursor.fetchone():
            return False, "No tenés permiso para consultar la disponibilidad de este grupo.", []

        # 2. Obtener IDs de todos los miembros del grupo
        cursor.execute("SELECT id_usuario FROM miembros_grupo WHERE id_grupo = %s", [id_grupo])
        ids_miembros = [fila[0] for fila in cursor.fetchall()]

        if not ids_miembros:
            return False, "El grupo no tiene miembros registrados.", []

        # 3. Traer todos los eventos (recurrentes y puntuales) de esos miembros
        placeholders = ", ".join(["%s"] * len(ids_miembros))
        sql_eventos = f"""
            SELECT es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin
            FROM eventos_calendario
            WHERE id_usuario IN ({placeholders})
              AND (es_recurrente = 1 OR (fecha_especifica BETWEEN %s AND %s))
        """
        cursor.execute(sql_eventos, ids_miembros + [fecha_desde, fecha_hasta])
        eventos = cursor.fetchall()

    dias_nombres = {
        1: "Lunes", 2: "Martes", 3: "Miércoles",
        4: "Jueves", 5: "Viernes", 6: "Sábado", 7: "Domingo",
    }

    resultados = []
    dia_actual = fecha_desde

    while dia_actual <= fecha_hasta:
        dia_iso = dia_actual.isoweekday()  # 1=Lunes ... 7=Domingo
        intervalos_ocupados = []

        for es_rec, dia_sem, fecha_esp, h_ini, h_fin in eventos:
            aplica = (es_rec == 1 and dia_sem == dia_iso) or (es_rec == 0 and fecha_esp == dia_actual)

            if aplica:
                ini_min = max(h_min, _time_a_minutos(h_ini))
                fin_min = min(h_max, _time_a_minutos(h_fin))
                if fin_min > ini_min:
                    intervalos_ocupados.append((ini_min, fin_min))

        # Fusionar intervalos ocupados superpuestos o contiguos
        intervalos_ocupados.sort()
        fusionados = []
        for ini, fin in intervalos_ocupados:
            if not fusionados or ini > fusionados[-1][1]:
                fusionados.append([ini, fin])
            else:
                fusionados[-1][1] = max(fusionados[-1][1], fin)

        # Calcular huecos libres entre h_min y h_max
        huecos_libres = []
        cursor_tiempo = h_min
        for ini, fin in fusionados:
            if ini - cursor_tiempo >= duracion_minima_min and ini > cursor_tiempo:
                huecos_libres.append({
                    "inicio": _minutos_a_str(cursor_tiempo),
                    "fin": _minutos_a_str(ini),
                    "duracion_min": ini - cursor_tiempo,
                })
            cursor_tiempo = max(cursor_tiempo, fin)

        if h_max - cursor_tiempo >= duracion_minima_min and cursor_tiempo < h_max:
            huecos_libres.append({
                "inicio": _minutos_a_str(cursor_tiempo),
                "fin": _minutos_a_str(h_max),
                "duracion_min": h_max - cursor_tiempo,
            })

        resultados.append({
            "fecha": dia_actual.strftime("%d/%m/%Y"),
            "fecha_iso": dia_actual.strftime("%Y-%m-%d"),
            "dia_semana": dias_nombres[dia_iso],
            "franjas_libres": huecos_libres,
        })

        dia_actual += timedelta(days=1)

    return True, "Disponibilidad calculada correctamente.", resultados

def crear_evento_grupal(
    id_grupo,
    id_usuario_solicitante,
    titulo,
    descripcion,
    tipo,
    fecha_str,
    hora_inicio_str,
    hora_fin_str,
):
    """
    Crea un evento puntual con título, descripción, tipo, fecha y horario en el calendario personal
    de todos los miembros pertenecientes al grupo.
    """
    if not titulo or not titulo.strip():
        return False, "Ingresá un título para la juntada."

    try:
        fecha_ev = datetime.strptime(fecha_str, "%Y-%m-%d").date()
        h_ini = datetime.strptime(hora_inicio_str, "%H:%M").time()
        h_fin = datetime.strptime(hora_fin_str, "%H:%M").time()
    except ValueError:
        return False, "Formato de fecha u hora inválido."

    if h_fin <= h_ini:
        return False, "La hora de fin debe ser posterior a la hora de inicio."

    desc_sql = descripcion.strip() if descripcion and descripcion.strip() else None
    tipo_sql = tipo.strip() if tipo and tipo.strip() else "Reunión"

    try:
        with connection.cursor() as cursor:
            # 1. Verificar pertenencia al grupo y obtener nombre del grupo
            cursor.execute(
                """
                SELECT g.nombre_grupo
                FROM grupos g
                INNER JOIN miembros_grupo mg ON g.id_grupo = mg.id_grupo
                WHERE g.id_grupo = %s AND mg.id_usuario = %s
                """,
                [id_grupo, id_usuario_solicitante],
            )
            fila_grupo = cursor.fetchone()
            if not fila_grupo:
                return False, "No tenés permiso para agendar eventos en este grupo."

            nombre_grupo = fila_grupo[0]
            titulo_completo = f"[{nombre_grupo}] {titulo.strip()}"

            # 2. Obtener todos los miembros del grupo
            cursor.execute("SELECT id_usuario FROM miembros_grupo WHERE id_grupo = %s", [id_grupo])
            ids_miembros = [fila[0] for fila in cursor.fetchall()]

            # 3. Insertar el evento puntual en el calendario de cada miembro
            sql_insert = """
                INSERT INTO eventos_calendario
                (id_usuario, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin)
                VALUES (%s, %s, %s, %s, 0, NULL, %s, %s, %s)
            """
            for uid in ids_miembros:
                cursor.execute(sql_insert, [uid, titulo_completo, desc_sql, tipo_sql, fecha_ev, h_ini, h_fin])

        return True, f"Juntada agendada en el calendario de los {len(ids_miembros)} integrantes."
    except Exception as e:
        return False, f"Error al agendar el evento grupal: {e}"
    
