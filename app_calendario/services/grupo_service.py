from django.db import connection, IntegrityError


def listar_grupos_usuario(id_usuario):
    """Consulta (C): Trae todos los grupos donde el usuario es miembro."""
    with connection.cursor() as cursor:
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

    grupos = []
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


def crear_grupo(id_usuario, nombre, descripcion=''):
    """Alta (A): Crea el grupo e inserta automáticamente al creador como miembro."""
    if not nombre or not nombre.strip():
        return False, "Ingresá un nombre para el grupo."

    desc_sql = descripcion.strip() if descripcion and descripcion.strip() else None

    try:
        with connection.cursor() as cursor:
            sql_grupo = "INSERT INTO grupos (nombre_grupo, descripcion, id_creador) VALUES (%s, %s, %s)"
            cursor.execute(sql_grupo, [nombre.strip(), desc_sql, id_usuario])
            id_grupo_nuevo = cursor.lastrowid

            sql_miembro = "INSERT INTO miembros_grupo (id_grupo, id_usuario) VALUES (%s, %s)"
            cursor.execute(sql_miembro, [id_grupo_nuevo, id_usuario])

        return True, "Grupo creado correctamente."
    except Exception as e:
        return False, f"Error al crear el grupo: {e}"


def obtener_detalle_grupo(id_grupo, id_usuario):
    """Consulta (C): Devuelve datos del grupo y lista de miembros solo si el usuario pertenece."""
    with connection.cursor() as cursor:
        sql_grupo = """
            SELECT g.id_grupo, g.nombre_grupo, g.descripcion, g.id_creador, g.fecha_creacion
            FROM grupos g
            INNER JOIN miembros_grupo mg ON g.id_grupo = mg.id_grupo
            WHERE g.id_grupo = %s AND mg.id_usuario = %s
        """
        cursor.execute(sql_grupo, [id_grupo, id_usuario])
        g = cursor.fetchone()

        if not g:
            return None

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
            'es_creador': (m[0] == g[3]),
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


def modificar_grupo(id_grupo, id_usuario, nuevo_nombre, nueva_descripcion=''):
    """Modificación (M): Cambia nombre y descripción del grupo solo si el solicitante es el creador."""
    if not nuevo_nombre or not nuevo_nombre.strip():
        return False, "El nombre del grupo no puede estar vacío."

    desc_sql = nueva_descripcion.strip() if nueva_descripcion and nueva_descripcion.strip() else None

    try:
        with connection.cursor() as cursor:
            sql = """
                UPDATE grupos
                SET nombre_grupo = %s, descripcion = %s
                WHERE id_grupo = %s AND id_creador = %s
            """
            cursor.execute(sql, [nuevo_nombre.strip(), desc_sql, id_grupo, id_usuario])
            if cursor.rowcount == 0:
                return False, "No tenés permisos para modificar este grupo."
        return True, "Datos del grupo actualizados."
    except Exception as e:
        return False, f"Error al actualizar el grupo: {e}"


def eliminar_grupo(id_grupo, id_usuario):
    """Baja (B): Elimina el grupo y sus membresías solo si el solicitante es el creador."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id_creador FROM grupos WHERE id_grupo = %s", [id_grupo])
            fila = cursor.fetchone()
            if not fila or fila[0] != id_usuario:
                return False, "Solo el creador puede eliminar este grupo."

            cursor.execute("DELETE FROM miembros_grupo WHERE id_grupo = %s", [id_grupo])
            cursor.execute("DELETE FROM grupos WHERE id_grupo = %s AND id_creador = %s", [id_grupo, id_usuario])
        return True, "Grupo eliminado correctamente."
    except Exception as e:
        return False, f"Error al eliminar el grupo: {e}"


def agregar_miembro_por_email(id_grupo, email, id_usuario_solicitante):
    """Alta de integrante: Busca por email y lo agrega si el solicitante es el creador."""
    if not email or not email.strip():
        return False, "Ingresá el email del usuario a agregar."

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id_creador FROM grupos WHERE id_grupo = %s", [id_grupo])
            grupo = cursor.fetchone()
            if not grupo or grupo[0] != id_usuario_solicitante:
                return False, "Solo el creador del grupo puede agregar integrantes."

            cursor.execute("SELECT id_usuario, nombre FROM usuarios WHERE email = %s", [email.strip()])
            usuario = cursor.fetchone()
            if not usuario:
                return False, "No existe ningún usuario registrado con ese email."

            sql_insert = "INSERT INTO miembros_grupo (id_grupo, id_usuario) VALUES (%s, %s)"
            cursor.execute(sql_insert, [id_grupo, usuario[0]])

        return True, f"Se agregó a {usuario[1]} al grupo."
    except IntegrityError:
        return False, "Ese usuario ya forma parte del grupo."
    except Exception as e:
        return False, f"Error al agregar integrante: {e}"


def quitar_miembro(id_grupo, id_usuario_a_quitar, id_usuario_solicitante):
    """Baja de integrante: El creador quita a un miembro (o un miembro abandona el grupo)."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id_creador FROM grupos WHERE id_grupo = %s", [id_grupo])
            grupo = cursor.fetchone()
            if not grupo:
                return False, "El grupo no existe."

            id_creador = grupo[0]
            if id_usuario_a_quitar == id_creador:
                return False, "El creador no puede quitarse del grupo (debe eliminarlo)."

            if id_usuario_solicitante != id_creador and id_usuario_solicitante != id_usuario_a_quitar:
                return False, "No tenés permisos para quitar a este integrante."

            cursor.execute(
                "DELETE FROM miembros_grupo WHERE id_grupo = %s AND id_usuario = %s",
                [id_grupo, id_usuario_a_quitar]
            )
        return True, "Integrante quitado del grupo."
    except Exception as e:
        return False, f"Error al quitar integrante: {e}"
    
    
def listar_eventos_grupo(id_grupo, id_usuario):
    """
    Consulta los eventos agendados para este grupo e indica qué integrantes
    conservan el evento en su calendario y quiénes lo eliminaron.
    """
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

        # 1. Obtener miembros actuales del grupo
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

        # 2. Obtener todas las juntadas únicas creadas para este grupo
        placeholders = ", ".join(["%s"] * len(ids_miembros))
        sql_unicos = f"""
            SELECT DISTINCT titulo, descripcion, tipo, fecha_especifica, hora_inicio, hora_fin
            FROM eventos_calendario
            WHERE id_usuario IN ({placeholders})
              AND es_recurrente = 0
              AND titulo LIKE %s
            ORDER BY fecha_especifica ASC, hora_inicio ASC
        """
        cursor.execute(sql_unicos, ids_miembros + [prefijo])
        juntadas = cursor.fetchall()

        # 3. Para cada juntada, verificar qué miembros la tienen y quiénes la eliminaron
        eventos = []
        for titulo, desc, tipo, fecha, h_ini, h_fin in juntadas:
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
                'fecha': fecha,
                'hora_inicio': h_ini,
                'hora_fin': h_fin,
                'confirmados': confirmados,
                'eliminaron': eliminaron,
            })

    return eventos