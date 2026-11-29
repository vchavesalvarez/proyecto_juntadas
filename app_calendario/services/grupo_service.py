# Importamos los modulos para conectarnos a SQL y capturar errores
from django.db import connection, IntegrityError 
from datetime import datetime # Inmportamos datetime para trabajar con fechas y horarios

# Funcion de CONSULTA - Obtención de todos los grupos donde el usuario es miembro para mostrarlos en pantalla
def listar_grupos_usuario(id_usuario):
    with connection.cursor() as cursor: 
        # Buscamos los grupos a los que pertenece el usuario, obtenemos el nombre del creador y cantidad de miembros
        sql = """
            SELECT g.id_grupo, g.nombre_grupo, g.descripcion, g.id_creador, g.fecha_creacion,
                   u.nombre AS nombre_creador,
                   (SELECT COUNT(*) FROM miembros_grupo mg2 WHERE mg2.id_grupo = g.id_grupo) AS total_miembros
            FROM grupos g
            INNER JOIN miembros_grupo mg ON g.id_grupo = mg.id_grupo
            INNER JOIN usuarios u ON g.id_creador = u.id_usuario
            WHERE mg.id_usuario = %s
            ORDER BY g.id_grupo DESC
        """
        cursor.execute(sql, [id_usuario])
        filas = cursor.fetchall()
    grupos = []  # Armamos una lista de diccionarios para pasar los datos limpios al HTML
    for f in filas:
        grupos.append({
            'id_grupo': f[0],
            'nombre': f[1],
            'descripcion': f[2] or '',
            'id_creador': f[3],
            'fecha_creacion': f[4],
            'es_creador': (f[3] == id_usuario),
            'nombre_creador': f[5],
            'total_miembros': f[6],
        })
    return grupos

# Funcion de ALTA - Creacion de grupos insertando automaticamente al creador como miembro
def crear_grupo(id_usuario, nombre, descripcion=''):
    if not nombre or not nombre.strip(): # Verificamos que el nombre del grupo no este vacio
        return False, "Ingresá un nombre para el grupo."

    # Si la descripción esta vacia se guarda como null 
    desc_sql = descripcion.strip() if descripcion and descripcion.strip() else None

    try:
        with connection.cursor() as cursor:
            # 1. Insertamos el nuevo grupo en SQL en la tabla grupos
            sql_grupo = "INSERT INTO grupos (nombre_grupo, descripcion, id_creador) VALUES (%s, %s, %s)"
            cursor.execute(sql_grupo, [nombre.strip(), desc_sql, id_usuario])
            id_grupo_nuevo = cursor.lastrowid # Recuperamos el ID del grupo recién creado (last-row-id)

            # 2. Registra automáticamente al creador en la tabla de miembros
            sql_miembro = "INSERT INTO miembros_grupo (id_grupo, id_usuario) VALUES (%s, %s)"
            cursor.execute(sql_miembro, [id_grupo_nuevo, id_usuario])

        return True, "Grupo creado correctamente."
    except Exception as e:
        return False, f"Error al crear el grupo: {e}"

# Funcion de CONSULTA - Obtenemos los datos del grupo y la lista de miembros solo para los usuarios que pertenecen
def obtener_detalle_grupo(id_grupo, id_usuario):
    with connection.cursor() as cursor:
        # Verificamos que el grupo exista y el usuario logueado sea miembro
        sql_grupo = """
            SELECT g.id_grupo, g.nombre_grupo, g.descripcion, g.id_creador, g.fecha_creacion
            FROM grupos g
            INNER JOIN miembros_grupo mg ON g.id_grupo = mg.id_grupo
            WHERE g.id_grupo = %s AND mg.id_usuario = %s
        """
        cursor.execute(sql_grupo, [id_grupo, id_usuario])
        g = cursor.fetchone()

        if not g: # si no hay grupos
            return None
        
        # Traemos todos los miembros, primero al creador y el resto ordenados alfabéticamente 
        sql_miembros = """
            SELECT u.id_usuario, u.nombre, u.email
            FROM miembros_grupo mg
            INNER JOIN usuarios u ON mg.id_usuario = u.id_usuario
            WHERE mg.id_grupo = %s
            ORDER BY (u.id_usuario = %s) DESC, u.nombre ASC
        """
        cursor.execute(sql_miembros, [id_grupo, g[3]])
        filas_miembros = cursor.fetchall()

    miembros = []
    for m in filas_miembros:
        miembros.append({
            'id_usuario': m[0],
            'nombre': m[1],
            'email': m[2],
            'es_creador': (m[0] == g[3]), # P
        })

    return {
        'id_grupo': g[0],
        'nombre': g[1],
        'descripcion': g[2] or '',
        'id_creador': g[3],
        'fecha_creacion': g[4],
        'es_creador': (g[3] == id_usuario),
        'miembros': miembros,
    }

# Funcion de MODIFICACION - edicion de nombre y descripcion del grupo solo si el soliciante es el creador
def modificar_grupo(id_grupo, id_usuario, nuevo_nombre, nueva_descripcion=''):
    if not nuevo_nombre or not nuevo_nombre.strip(): # Verificamos que el nombre no este vacio
        return False, "El nombre del grupo no puede estar vacío."

    desc_sql = nueva_descripcion.strip() if nueva_descripcion and nueva_descripcion.strip() else None

    try:
        with connection.cursor() as cursor:
            # Actualiza solo si coincide el id del grupo y el id del creador
            sql = """
                UPDATE grupos
                SET nombre_grupo = %s, descripcion = %s
                WHERE id_grupo = %s AND id_creador = %s
            """
            cursor.execute(sql, [nuevo_nombre.strip(), desc_sql, id_grupo, id_usuario])
            if cursor.rowcount == 0: # Si rowcount es 0, significa que el grupo no existe o el que intentó editar no es el creador
                return False, "No tenés permisos para modificar este grupo."
        return True, "Datos del grupo actualizados."
    except Exception as e:
        return False, f"Error al actualizar el grupo: {e}"

# Función de BAJA - Elimina el grupo y sus miembros solo si lo pide el creador
def eliminar_grupo(id_grupo, id_usuario):
    try:
        with connection.cursor() as cursor:
            # Verificamos quien es el creador del grupo antes de borrar
            cursor.execute("SELECT id_creador FROM grupos WHERE id_grupo = %s", [id_grupo])
            fila = cursor.fetchone()
            if not fila or fila[0] != id_usuario:
                return False, "Solo el creador puede eliminar este grupo."

            # Primero borramos a los miembros del grupo para respetar la clave foranea (que hace referencia a la clave primaria)
            # Después borramos al grupo
            cursor.execute("DELETE FROM miembros_grupo WHERE id_grupo = %s", [id_grupo])
            cursor.execute("DELETE FROM grupos WHERE id_grupo = %s AND id_creador = %s", [id_grupo, id_usuario])
        return True, "Grupo eliminado correctamente."
    except Exception as e:
        return False, f"Error al eliminar el grupo: {e}"

# Funcion de ALTA - agregar miembros al grupo buscandolos por el mail asociado y solo puede agregar el creador
def agregar_miembro_por_email(id_grupo, email, id_usuario_solicitante):
    if not email or not email.strip(): # Verificar que el mail no esta vacio para no procesar sin sentido
        return False, "Ingresá el email del usuario a agregar."

    try:
        with connection.cursor() as cursor:
            # 1. Validamos que el que lo pide sea el creador 
            cursor.execute("SELECT id_creador FROM grupos WHERE id_grupo = %s", [id_grupo])
            grupo = cursor.fetchone()
            if not grupo or grupo[0] != id_usuario_solicitante:
                return False, "Solo el creador del grupo puede agregar integrantes."

            # 2. Verificamos que el usuario exista en la base de datos con ese email
            cursor.execute("SELECT id_usuario, nombre FROM usuarios WHERE email = %s", [email.strip()])
            usuario = cursor.fetchone()
            if not usuario:
                return False, "No existe ningún usuario registrado con ese email."

            # 3. Insertamos al usuario como miembro de grupo
            sql_insert = "INSERT INTO miembros_grupo (id_grupo, id_usuario) VALUES (%s, %s)"
            cursor.execute(sql_insert, [id_grupo, usuario[0]])

        return True, f"Se agregó a {usuario[1]} al grupo."
    except IntegrityError:
        return False, "Ese usuario ya forma parte del grupo." # Si el usuario ya forma parte del grupo se evita el duplicado
    except Exception as e:
        return False, f"Error al agregar integrante: {e}"

# Funcion de BAJA - el creador puede quitar miembros o los miembros pueden abandonar
def quitar_miembro(id_grupo, id_usuario_a_quitar, id_usuario_solicitante):
    try:
        with connection.cursor() as cursor:
            # 1. Seleccionamos el id del grupo en particular
            cursor.execute("SELECT id_creador FROM grupos WHERE id_grupo = %s", [id_grupo])
            grupo = cursor.fetchone()
            if not grupo:
                return False, "El grupo no existe."

            id_creador = grupo[0]
            # Impedimos que el creador salga sin eliminar el grupo entero 
            if id_usuario_a_quitar == id_creador:
                return False, "El creador no puede quitarse del grupo (debe eliminarlo)."

            # 2. Verificamos que solo el creador pueda eliminar o que el usuario se pueda eliminar a si mismo nada mas
            if id_usuario_solicitante != id_creador and id_usuario_solicitante != id_usuario_a_quitar:
                return False, "No tenés permisos para quitar a este integrante."

            # 3. Borramos de la tabla de miembros del grupo al usuario solicitante
            cursor.execute(
                "DELETE FROM miembros_grupo WHERE id_grupo = %s AND id_usuario = %s",
                [id_grupo, id_usuario_a_quitar]
            )
        return True, "Integrante quitado del grupo." # Si todo sale, mensaje de exito en pantalla 
    except Exception as e:
        return False, f"Error al quitar integrante: {e}"
    
# Funcion de CONSULTA - Buscamos los eventos puntuales y recurrentes agendados para el grupo en particular, indicando los miembros que siguen participando 
def listar_eventos_grupo(id_grupo, id_usuario):
    
    dias_nombres = {
        1: "Lunes", 2: "Martes", 3: "Miércoles",
        4: "Jueves", 5: "Viernes", 6: "Sábado", 7: "Domingo",
    }

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT g.nombre_grupo
            FROM grupos g
            INNER JOIN miembros_grupo mg ON g.id_grupo = mg.id_grupo
            WHERE g.id_grupo = %s AND mg.id_usuario = %s
            """,
            [id_grupo, id_usuario],
        )
        fila = cursor.fetchone()
        if not fila:
            return []

        prefijo = f"[{fila[0]}] %"

        cursor.execute(
            """
            SELECT u.id_usuario, u.nombre
            FROM miembros_grupo mg
            INNER JOIN usuarios u ON mg.id_usuario = u.id_usuario
            WHERE mg.id_grupo = %s
            ORDER BY u.nombre ASC
            """,
            [id_grupo],
        )
        miembros = cursor.fetchall()
        ids_miembros = [m[0] for m in miembros]

        if not ids_miembros:
            return []

        placeholders = ", ".join(["%s"] * len(ids_miembros))
        sql_unicos = f"""
            SELECT DISTINCT titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin
            FROM eventos_calendario
            WHERE id_usuario IN ({placeholders})
              AND titulo LIKE %s
            ORDER BY es_recurrente DESC, dia_semana ASC, fecha_especifica ASC, hora_inicio ASC
        """
        cursor.execute(sql_unicos, ids_miembros + [prefijo])
        juntadas = cursor.fetchall()

        eventos = []
        for titulo, desc, tipo, es_rec, dia_sem, fecha, h_ini, h_fin in juntadas:
            if es_rec == 1:
                cursor.execute(
                    f"""
                    SELECT DISTINCT id_usuario
                    FROM eventos_calendario
                    WHERE id_usuario IN ({placeholders})
                      AND es_recurrente = 1
                      AND titulo = %s
                      AND dia_semana = %s
                      AND hora_inicio = %s
                      AND hora_fin = %s
                    """,
                    ids_miembros + [titulo, dia_sem, h_ini, h_fin],
                )
            else:
                cursor.execute(
                    f"""
                    SELECT DISTINCT id_usuario
                    FROM eventos_calendario
                    WHERE id_usuario IN ({placeholders})
                      AND es_recurrente = 0
                      AND titulo = %s
                      AND fecha_especifica = %s
                      AND hora_inicio = %s
                      AND hora_fin = %s
                    """,
                    ids_miembros + [titulo, fecha, h_ini, h_fin],
                )

            ids_confirmados = {r[0] for r in cursor.fetchall()}
            confirmados = [nombre for uid, nombre in miembros if uid in ids_confirmados]
            eliminaron = [nombre for uid, nombre in miembros if uid not in ids_confirmados]

            eventos.append({
                'titulo': titulo,
                'descripcion': desc or '-',
                'tipo': tipo or '-',
                'es_recurrente': es_rec,
                'dia_semana': dia_sem,
                'dia_nombre': dias_nombres.get(dia_sem, ''),
                'fecha': fecha,
                'hora_inicio': h_ini,
                'hora_fin': h_fin,
                'confirmados': confirmados,
                'eliminaron': eliminaron,
                'usuario_unido': id_usuario in ids_confirmados,
            })

    return eventos

def modificar_evento_grupal(
    id_grupo,
    id_usuario_solicitante,
    titulo_orig,
    fecha_orig_str,
    dia_orig_str,
    h_ini_orig_str,
    h_fin_orig_str,
    nuevo_titulo,
    nueva_desc,
    nuevo_tipo,
    nueva_fecha_str,
    nuevo_dia_str,
    nueva_h_ini_str,
    nueva_h_fin_str,
    es_recurrente_str,
):
    """Modifica una juntada grupal en el calendario de todos los miembros que aún la conservan."""
    if not nuevo_titulo or not nuevo_titulo.strip():
        return False, "El título no puede estar vacío."

    es_rec = 1 if es_recurrente_str == "1" else 0

    try:
        h_ini_orig = datetime.strptime(h_ini_orig_str[:5], "%H:%M").time()
        h_fin_orig = datetime.strptime(h_fin_orig_str[:5], "%H:%M").time()
        nueva_h_ini = datetime.strptime(nueva_h_ini_str[:5], "%H:%M").time()
        nueva_h_fin = datetime.strptime(nueva_h_fin_str[:5], "%H:%M").time()
    except ValueError:
        return False, "Formato de horario inválido."

    if nueva_h_fin <= nueva_h_ini:
        return False, "La hora de fin debe ser posterior a la de inicio."

    desc_sql = nueva_desc.strip() if nueva_desc and nueva_desc.strip() else None
    tipo_sql = nuevo_tipo.strip() if nuevo_tipo and nuevo_tipo.strip() else "Reunión"

    with connection.cursor() as cursor:
        # 1. Verificar que el solicitante sea el creador del grupo
        cursor.execute(
            "SELECT nombre_grupo, id_creador FROM grupos WHERE id_grupo = %s",
            [id_grupo],
        )
        fila_grupo = cursor.fetchone()
        if not fila_grupo or fila_grupo[1] != id_usuario_solicitante:
            return False, "Solo el creador del grupo puede modificar eventos grupales."

        nombre_grupo = fila_grupo[0]
        prefijo = f"[{nombre_grupo}] "
        titulo_final = nuevo_titulo.strip()
        if not titulo_final.startswith(prefijo):
            titulo_final = prefijo + titulo_final

        cursor.execute("SELECT id_usuario FROM miembros_grupo WHERE id_grupo = %s", [id_grupo])
        ids_miembros = [r[0] for r in cursor.fetchall()]
        placeholders = ", ".join(["%s"] * len(ids_miembros))

        if es_rec == 1:
            dia_orig = int(dia_orig_str)
            nuevo_dia = int(nuevo_dia_str)

            # Validar que el nuevo horario no choque con OTROS eventos de los miembros
            cursor.execute(
                f"""
                SELECT DISTINCT u.nombre
                FROM eventos_calendario e
                INNER JOIN usuarios u ON e.id_usuario = u.id_usuario
                WHERE e.id_usuario IN ({placeholders})
                  AND NOT (e.titulo = %s AND e.es_recurrente = 1 AND e.dia_semana = %s AND e.hora_inicio = %s AND e.hora_fin = %s)
                  AND ((e.es_recurrente = 1 AND e.dia_semana = %s) OR (e.es_recurrente = 0 AND WEEKDAY(e.fecha_especifica) + 1 = %s))
                  AND e.hora_inicio < %s AND e.hora_fin > %s
                """,
                ids_miembros + [titulo_orig, dia_orig, h_ini_orig, h_fin_orig, nuevo_dia, nuevo_dia, nueva_h_fin, nueva_h_ini],
            )
            ocupados = [r[0] for r in cursor.fetchall()]
            if ocupados:
                return False, f"Conflicto horario: {', '.join(ocupados)} ya tiene(n) compromisos en ese horario."

            cursor.execute(
                f"""
                UPDATE eventos_calendario
                SET titulo = %s, descripcion = %s, tipo = %s, dia_semana = %s, hora_inicio = %s, hora_fin = %s
                WHERE id_usuario IN ({placeholders})
                  AND es_recurrente = 1 AND titulo = %s AND dia_semana = %s AND hora_inicio = %s AND hora_fin = %s
                """,
                [titulo_final, desc_sql, tipo_sql, nuevo_dia, nueva_h_ini, nueva_h_fin]
                + ids_miembros
                + [titulo_orig, dia_orig, h_ini_orig, h_fin_orig],
            )
        else:
            fecha_orig = datetime.strptime(fecha_orig_str, "%Y-%m-%d").date()
            nueva_fecha = datetime.strptime(nueva_fecha_str, "%Y-%m-%d").date()
            nuevo_dia_iso = nueva_fecha.isoweekday()

            cursor.execute(
                f"""
                SELECT DISTINCT u.nombre
                FROM eventos_calendario e
                INNER JOIN usuarios u ON e.id_usuario = u.id_usuario
                WHERE e.id_usuario IN ({placeholders})
                  AND NOT (e.titulo = %s AND e.es_recurrente = 0 AND e.fecha_especifica = %s AND e.hora_inicio = %s AND e.hora_fin = %s)
                  AND ((e.es_recurrente = 1 AND e.dia_semana = %s) OR (e.es_recurrente = 0 AND e.fecha_especifica = %s))
                  AND e.hora_inicio < %s AND e.hora_fin > %s
                """,
                ids_miembros + [titulo_orig, fecha_orig, h_ini_orig, h_fin_orig, nuevo_dia_iso, nueva_fecha, nueva_h_fin, nueva_h_ini],
            )
            ocupados = [r[0] for r in cursor.fetchall()]
            if ocupados:
                return False, f"Conflicto horario: {', '.join(ocupados)} ya tiene(n) compromisos en ese horario."

            cursor.execute(
                f"""
                UPDATE eventos_calendario
                SET titulo = %s, descripcion = %s, tipo = %s, fecha_especifica = %s, hora_inicio = %s, hora_fin = %s
                WHERE id_usuario IN ({placeholders})
                  AND es_recurrente = 0 AND titulo = %s AND fecha_especifica = %s AND hora_inicio = %s AND hora_fin = %s
                """,
                [titulo_final, desc_sql, tipo_sql, nueva_fecha, nueva_h_ini, nueva_h_fin]
                + ids_miembros
                + [titulo_orig, fecha_orig, h_ini_orig, h_fin_orig],
            )

    return True, "Evento grupal actualizado para todos los integrantes."


def eliminar_evento_grupal(id_grupo, id_usuario_solicitante, titulo, es_recurrente_str, fecha_str, dia_str, h_ini_str, h_fin_str):
    """Elimina una juntada grupal de todos los calendarios de los miembros (solo creador)."""
    es_rec = 1 if es_recurrente_str == "1" else 0
    h_ini = datetime.strptime(h_ini_str[:5], "%H:%M").time()
    h_fin = datetime.strptime(h_fin_str[:5], "%H:%M").time()

    with connection.cursor() as cursor:
        cursor.execute("SELECT id_creador FROM grupos WHERE id_grupo = %s", [id_grupo])
        fila = cursor.fetchone()
        if not fila or fila[0] != id_usuario_solicitante:
            return False, "Solo el creador del grupo puede eliminar el evento para todos."

        cursor.execute("SELECT id_usuario FROM miembros_grupo WHERE id_grupo = %s", [id_grupo])
        ids_miembros = [r[0] for r in cursor.fetchall()]
        placeholders = ", ".join(["%s"] * len(ids_miembros))

        if es_rec == 1:
            cursor.execute(
                f"""
                DELETE FROM eventos_calendario
                WHERE id_usuario IN ({placeholders})
                  AND es_recurrente = 1 AND titulo = %s AND dia_semana = %s AND hora_inicio = %s AND hora_fin = %s
                """,
                ids_miembros + [titulo, int(dia_str), h_ini, h_fin],
            )
        else:
            fecha_ev = datetime.strptime(fecha_str, "%Y-%m-%d").date()
            cursor.execute(
                f"""
                DELETE FROM eventos_calendario
                WHERE id_usuario IN ({placeholders})
                  AND es_recurrente = 0 AND titulo = %s AND fecha_especifica = %s AND hora_inicio = %s AND hora_fin = %s
                """,
                ids_miembros + [titulo, fecha_ev, h_ini, h_fin],
            )

    return True, "Evento grupal eliminado para todos los integrantes."

def unirse_evento_grupal(
    id_grupo,
    id_usuario,
    titulo,
    descripcion,
    tipo,
    es_recurrente_str,
    fecha_str,
    dia_str,
    h_ini_str,
    h_fin_str,
):
    """Permite a un miembro del grupo volver a agregar a su calendario una juntada grupal existente."""
    es_rec = 1 if es_recurrente_str == "1" else 0
    h_ini = datetime.strptime(h_ini_str[:5], "%H:%M").time()
    h_fin = datetime.strptime(h_fin_str[:5], "%H:%M").time()
    desc_sql = descripcion.strip() if descripcion and descripcion != "-" else None
    tipo_sql = tipo.strip() if tipo and tipo != "-" else "Reunión"

    with connection.cursor() as cursor:
        # 1. Verificar pertenencia al grupo
        cursor.execute(
            "SELECT 1 FROM miembros_grupo WHERE id_grupo = %s AND id_usuario = %s",
            [id_grupo, id_usuario],
        )
        if not cursor.fetchone():
            return False, "No pertenecés a este grupo."

        if es_rec == 1:
            dia_iso = int(dia_str)

            # 2. Verificar si ya lo tiene agendado
            cursor.execute(
                """
                SELECT 1 FROM eventos_calendario
                WHERE id_usuario = %s AND es_recurrente = 1 AND titulo = %s
                  AND dia_semana = %s AND hora_inicio = %s AND hora_fin = %s
                """,
                [id_usuario, titulo, dia_iso, h_ini, h_fin],
            )
            if cursor.fetchone():
                return False, "Ya tenés esta juntada en tu calendario."

            # 3. Validar que no choque con compromisos actuales del usuario
            cursor.execute(
                """
                SELECT 1 FROM eventos_calendario
                WHERE id_usuario = %s
                  AND ((es_recurrente = 1 AND dia_semana = %s) OR (es_recurrente = 0 AND WEEKDAY(fecha_especifica) + 1 = %s))
                  AND hora_inicio < %s AND hora_fin > %s
                """,
                [id_usuario, dia_iso, dia_iso, h_fin, h_ini],
            )
            if cursor.fetchone():
                return False, "No podés sumarte porque ahora tenés otro compromiso superpuesto en ese horario."

            # 4. Insertar en su calendario
            cursor.execute(
                """
                INSERT INTO eventos_calendario
                (id_usuario, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin)
                VALUES (%s, %s, %s, %s, 1, %s, NULL, %s, %s)
                """,
                [id_usuario, titulo, desc_sql, tipo_sql, dia_iso, h_ini, h_fin],
            )
        else:
            fecha_ev = datetime.strptime(fecha_str, "%Y-%m-%d").date()
            dia_iso = fecha_ev.isoweekday()

            cursor.execute(
                """
                SELECT 1 FROM eventos_calendario
                WHERE id_usuario = %s AND es_recurrente = 0 AND titulo = %s
                  AND fecha_especifica = %s AND hora_inicio = %s AND hora_fin = %s
                """,
                [id_usuario, titulo, fecha_ev, h_ini, h_fin],
            )
            if cursor.fetchone():
                return False, "Ya tenés esta juntada en tu calendario."

            cursor.execute(
                """
                SELECT 1 FROM eventos_calendario
                WHERE id_usuario = %s
                  AND ((es_recurrente = 1 AND dia_semana = %s) OR (es_recurrente = 0 AND fecha_especifica = %s))
                  AND hora_inicio < %s AND hora_fin > %s
                """,
                [id_usuario, dia_iso, fecha_ev, h_fin, h_ini],
            )
            if cursor.fetchone():
                return False, "No podés sumarte porque ahora tenés otro compromiso superpuesto en ese horario."

            cursor.execute(
                """
                INSERT INTO eventos_calendario
                (id_usuario, titulo, descripcion, tipo, es_recurrente, dia_semana, fecha_especifica, hora_inicio, hora_fin)
                VALUES (%s, %s, %s, %s, 0, NULL, %s, %s, %s)
                """,
                [id_usuario, titulo, desc_sql, tipo_sql, fecha_ev, h_ini, h_fin],
            )

    return True, "Te sumaste nuevamente a la juntada y ya aparece en tu calendario."