# Archivo con la conexión directa a la base de datos y el hashing seguro de contraseñas

from django.db import connection, IntegrityError
from django.contrib.auth.hashers import make_password, check_password

def registrar_usuario(nombre, email, password):
    if not nombre or not email or not password: # verifica que no queden campos vacios 
        return False, "Completar todos los campos obligatorios."

    password_encriptada = make_password(password) # guarda la contraseña de manera segura

    try:
        with connection.cursor() as cursor:
            sql = """
                INSERT INTO usuarios (nombre, email, password_hash)
                VALUES (%s, %s, %s)
            """
            cursor.execute(sql, [nombre.strip(), email.strip().lower(), password_encriptada])
        return True, "Usuario registrado exitosamente."
    except IntegrityError: # captura el error de que se ingrese un mail ya registrado
        return False, "El email ingresado ya se encuentra registrado."
    except Exception as e:
        return False, f"Error en la base de datos: {e}"


def validar_login(email, password):
    if not email or not password:
        return None, "Completar campo."

    try:
        with connection.cursor() as cursor:
            sql = "SELECT id_usuario, nombre, email, password_hash FROM usuarios WHERE email = %s"
            cursor.execute(sql, [email.strip().lower()])
            fila = cursor.fetchone()

        if fila is None:
            return None, "Credenciales inválidas."

        id_usuario, nombre, email_bd, password_hash_bd = fila

        if check_password(password, password_hash_bd): # revisa que la contraseña coincida
            return {'id_usuario': id_usuario, 'nombre': nombre, 'email': email_bd}, "OK"
        return None, "Credenciales inválidas."
    except Exception as e:
        return None, f"Error de conexión: {e}"