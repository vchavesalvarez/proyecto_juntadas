# Importamos el módulo de datetime para trabajar con fechas, horas y diferencias de tiempo
from datetime import datetime, timedelta
# Importamos de Django el connection para ejecutar consultas en SQL 
from django.db import connection
from app_calendario.services.evento_service import validar_rango_inicio_fin

# Función para convertir el horario que devuelve SQL a texto y separarlo por ":"
def hora_a_minutos(hora_bd):
    partes = str(hora_bd).split(":")
    horas = int(partes[0])
    minutos = int(partes[1])
    return horas * 60 + minutos
        

def minutos_a_hora(minutos_totales):
    """Convierte minutos desde las 00:00 a formato HH:MM."""
    h = minutos_totales // 60 # Division entera para obtener la cantidad de horas
    m = minutos_totales % 60 # Resto de la división para sacar los minutos
    return f"{h:02d}:{m:02d}" # Formato deseado de la hora



# Función para calcular los horarios libres coincidentes dentro de un grupo
def calcular_disponibilidad_grupo(id_grupo, id_usuario_solicitante, fecha_desde_str,
    fecha_hasta_str, hora_min_str="08:00", hora_max_str="23:00", duracion_minima_min=0,): # Se utiliza un rango de fechas dado y se setea como base una franja horaria
    
    try: # Convertimos la fecha en texto a formato de fecha real
        fecha_desde = datetime.strptime(fecha_desde_str, "%Y-%m-%d").date()
        fecha_hasta = datetime.strptime(fecha_hasta_str, "%Y-%m-%d").date()
    except ValueError: # Mensaje de error por si el formato de la fecha es inválido o es inexistente
        return False, "Formato de fecha inválido.", []

    if not validar_rango_inicio_fin(fecha_desde, fecha_hasta, permitir_igual=True): # Verificación de que la fecha de fin no sea anterior a la de inicio
        return False, "La fecha de fin debe ser igual o posterior a la fecha de inicio.", []

    if (fecha_hasta - fecha_desde).days > 31: # Limitamos la busqueda para no sobrecargar
        return False, "El rango máximo de búsqueda es de 31 días.", []

    try: # Separamos el horario por ":" y convertimos las horas límite a minutos
        h_min = int(hora_min_str.split(":")[0]) * 60 + int(hora_min_str.split(":")[1])
        h_max = int(hora_max_str.split(":")[0]) * 60 + int(hora_max_str.split(":")[1])
    except (ValueError, IndexError):
        return False, "Formato de horario límite inválido.", []

    if not validar_rango_inicio_fin(h_min, h_max): # Comprobamos que la hora de fin no sea anterior a la de inicio
        return False, "La hora límite de fin debe ser posterior a la de inicio.", []

    with connection.cursor() as cursor: # Abrimos la conexión con SQL
        # 1. Verificar pertenencia del solicitante al grupo por seguridad
        cursor.execute(
            "SELECT 1 FROM miembros_grupo WHERE id_grupo = %s AND id_usuario = %s",
            [id_grupo, id_usuario_solicitante],
        )
        if not cursor.fetchone():
            return False, "No tenés permiso para consultar la disponibilidad de este grupo.", []

        # 2. Obtenemos IDs de todos los miembros actuales del grupo
        cursor.execute("SELECT id_usuario FROM miembros_grupo WHERE id_grupo = %s", [id_grupo])
        ids_miembros = [fila[0] for fila in cursor.fetchall()] # Armamos una lista de enteros con los IDs

        if not ids_miembros: # Si no hay ningún ID, mensaje en pantalla
            return False, "El grupo no tiene miembros registrados.", []

        # 3. Obtener todos los eventos (recurrentes y puntuales) de esos miembros
        placeholders = ", ".join(["%s"] * len(ids_miembros)) # Se generan tantos %s separados con coma como miembros tenga el grupo
        # Consulta de todos los eventos dentro del rango de fechas de cualquiera de los integrantes del grupo
        sql_eventos = f""" 
            SELECT es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin
            FROM eventos_calendario
            WHERE id_usuario IN ({placeholders})
              AND (es_recurrente = 1 OR (fecha_especifica BETWEEN %s AND %s))
        """
        cursor.execute(sql_eventos, ids_miembros + [fecha_desde, fecha_hasta])
        eventos = cursor.fetchall() # Guardamos todas las filas de eventos ocupados en una lista 

    dias_nombres = { # Armamos un diccionario para traducir numeros a dias 
        1: "Lunes", 2: "Martes", 3: "Miércoles",
        4: "Jueves", 5: "Viernes", 6: "Sábado", 7: "Domingo",
    }

    resultados = [] # Empezamos a buscar en el primer dia del rango
    dia_actual = fecha_desde
    

    while dia_actual <= fecha_hasta: # Bucle que recorre desde el primer dia hasta el último del intervalo
        dia_iso = dia_actual.isoweekday() 
        intervalos_ocupados = [] # Lugar donde se van a guardar todas las frnajas ocupadas

        for es_rec, dia_sem, fecha_esp, h_ini, h_fin in eventos: # Revisamos todos los eventos de los integrantes, que caigan en dia_actual. Si no cumple lo de actual, salta al proximo dia 
            aplica = (es_rec == 1 and dia_sem == dia_iso) or (es_rec == 0 and fecha_esp == dia_actual) # Vale si es recurrente y justo cae ese dia de la semana o si es puntual y cae en esa fecha exacta

            if aplica: # Recortamos el evento al rango horario de busqueda
                ini_min = max(h_min, hora_a_minutos(h_ini))
                fin_min = min(h_max, hora_a_minutos(h_fin))
                if fin_min > ini_min: # Si el evento queda dentro de la ventana horaria, se marca como intervalo ocupado 
                    intervalos_ocupados.append((ini_min, fin_min))        

        # Fusionamos intervalos ocupados cronológicamente
        intervalos_ocupados.sort()
        fusionados = []
        for ini, fin in intervalos_ocupados: # Unimos intervalos superpuestos o pegados
            if not fusionados or ini > fusionados[-1][1]:
                fusionados.append([ini, fin])
            else:
                fusionados[-1][1] = max(fusionados[-1][1], fin)

        # Calcular huecos libres entre bloques ocupados
        huecos_libres = []
        cursor_tiempo = h_min
        for ini, fin in fusionados:
            # Si entre bloques ocupados entra la duración mínima pedida
            if ini - cursor_tiempo >= duracion_minima_min and ini > cursor_tiempo:
                huecos_libres.append({
                    "inicio": minutos_a_hora(cursor_tiempo),
                    "fin": minutos_a_hora(ini),
                    "duracion_min": ini - cursor_tiempo,
                })
            cursor_tiempo = max(cursor_tiempo, fin) # Avanzamos el cursor hasta el final del bloque ocupado

        if h_max - cursor_tiempo >= duracion_minima_min and cursor_tiempo < h_max: # Revisamos si queda tiempo libre desde el ultimo evento hasta la hora limite
            huecos_libres.append({
                "inicio": minutos_a_hora(cursor_tiempo),
                "fin": minutos_a_hora(h_max),
                "duracion_min": h_max - cursor_tiempo,
            })

        resultados.append({ # Guardamos el resumen del dia con las franjas horarias libres para mostrarlas por la pantalla
            "fecha": dia_actual.strftime("%d/%m/%Y"),
            "fecha_iso": dia_actual.strftime("%Y-%m-%d"),
            "dia_semana": dias_nombres[dia_iso],
            "franjas_libres": huecos_libres,
        })

        dia_actual += timedelta(days=1) # Avanzamos al dia siguiente sumando 1 dia

    return True, "Disponibilidad calculada correctamente.", resultados

    
    
# Función para crear eventos grupales puntuales o recurrentes para todos los miembros del grupo, con las validaciones necesarias
def crear_evento_grupal(id_grupo, id_usuario_solicitante, titulo, descripcion, tipo,
    es_recurrente_str, fecha_str, dia_semana_str, hora_inicio_str, hora_fin_str,
):
   
    if not titulo or not titulo.strip(): # Válida que el título no este vacío
        return False, "Ingresá un título para la juntada."

    es_recurrente = 1 if es_recurrente_str == "1" else 0 # Convertimos el string 1 o 0 del formulario a un entero

    try: # Pasamos los strings a formato Python
        h_ini = datetime.strptime(hora_inicio_str, "%H:%M").time()
        h_fin = datetime.strptime(hora_fin_str, "%H:%M").time()
    except ValueError:
        return False, "Formato de horario inválido."
    
    if not validar_rango_inicio_fin(h_ini, h_fin): # Verificación de que la hora de fin no sea anterior a la de inicio
        return False, "La hora de fin debe ser posterior a la hora de inicio.", []

    # Inicializamos variables
    fecha_ev = None
    dia_iso = None

    if es_recurrente == 1: # Si es recurrente valida que el dia ingresado sea un entero (de Lunes a Domingo)
        try:
            dia_iso = int(dia_semana_str)
            if dia_iso not in range(1, 8):
                raise ValueError
        except (ValueError, TypeError):
            return False, "Seleccioná un día de la semana válido para el evento recurrente."
    else: # Si es puntual, convertimos la fecha a un date y calculamos que dia cae
        try:
            fecha_ev = datetime.strptime(fecha_str, "%Y-%m-%d").date()
            dia_iso = fecha_ev.isoweekday()
        except ValueError:
            return False, "Ingresá una fecha válida para el evento puntual."     

    # Descripcion limpia y asignamos reunion por defecto en el tipo de evento
    desc_sql = descripcion.strip() if descripcion and descripcion.strip() else None
    tipo_sql = tipo.strip() if tipo and tipo.strip() else "Reunión"

    try:
        with connection.cursor() as cursor:
            # 1. Verificación de pertenencia al grupo y obtener nombre del grupo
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
            titulo_completo = f"[{nombre_grupo}] {titulo.strip()}" # Pre fijamos el titulo con el nombre del grupo entre corchetes, para poder diferenciar el evento

            # 2. Obtener id y nombre de todos los miembros del grupo
            cursor.execute(
                """
                SELECT u.id_usuario, u.nombre
                FROM miembros_grupo mg
                INNER JOIN usuarios u ON mg.id_usuario = u.id_usuario
                WHERE mg.id_grupo = %s
                """,
                [id_grupo],
            )
            miembros = cursor.fetchall()
            ids_miembros = [m[0] for m in miembros]

            # 3. Verificar conflictos horarios mirando si hay superposición
            placeholders = ", ".join(["%s"] * len(ids_miembros))
            if es_recurrente == 1:
                # Si la juntada es semanal choca con eventos recurrentes ese mismo día de la semana
                # O con cualquier evento puntual que caiga en ese mismo día de la semana
                sql_conflictos = f"""
                    SELECT DISTINCT u.nombre
                    FROM eventos_calendario e
                    INNER JOIN usuarios u ON e.id_usuario = u.id_usuario
                    WHERE e.id_usuario IN ({placeholders})
                      AND (
                          (e.es_recurrente = 1 AND e.dia_semana = %s)
                          OR (e.es_recurrente = 0 AND WEEKDAY(e.fecha_especifica) + 1 = %s)
                      )
                      AND e.hora_inicio < %s
                      AND e.hora_fin > %s
                """
                params_conflictos = ids_miembros + [dia_iso, dia_iso, h_fin, h_ini]
            else:
                # Si la juntada es puntual, puede chocar con eventos recurrentes de ese dia o puntuales de la misma fecha
                sql_conflictos = f"""
                    SELECT DISTINCT u.nombre
                    FROM eventos_calendario e
                    INNER JOIN usuarios u ON e.id_usuario = u.id_usuario
                    WHERE e.id_usuario IN ({placeholders})
                      AND (
                          (e.es_recurrente = 1 AND e.dia_semana = %s)
                          OR (e.es_recurrente = 0 AND e.fecha_especifica = %s)
                      )
                      AND e.hora_inicio < %s
                      AND e.hora_fin > %s
                """
                params_conflictos = ids_miembros + [dia_iso, fecha_ev, h_fin, h_ini]

            cursor.execute(sql_conflictos, params_conflictos)
            # Armamos lista con los nombre quienes tienen el horario ocupado
            ocupados = [fila[0] for fila in cursor.fetchall()]

            if ocupados: # Si hay al menos 1 ocupado se cancela la creacion y avisa quienes no pueden
                nombres_str = ", ".join(ocupados)
                return False, f"No se puede agendar: {nombres_str} ya tiene(n) compromisos en esa franja horaria."

            # 4. Si todos estan libres, insertamos una copia del evento en el calendario de cada uno
            sql_insert = """
                INSERT INTO eventos_calendario
                (id_usuario, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            dia_semana_sql = dia_iso if es_recurrente == 1 else None # Si es recurrente se guarda el dia de la semana y null la fecha puntual, si es puntual es al reves
            fecha_sql = None if es_recurrente == 1 else fecha_ev

            for uid in ids_miembros:
                cursor.execute(
                    sql_insert,
                    [uid, titulo_completo, desc_sql, tipo_sql, es_recurrente, dia_semana_sql, fecha_sql, h_ini, h_fin],
                )

        # Confirmación indicando tipo de frecuencia y cuantas personas estan 
        frecuencia_txt = "semanal" if es_recurrente == 1 else "puntual" 
        return True, f"Juntada {frecuencia_txt} agendada en el calendario de los {len(ids_miembros)} integrantes."
    except Exception as e:
        return False, f"Error al agendar el evento grupal: {e}"