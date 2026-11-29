# Archivo con conexión directa a la base de datos y el hashing seguro de contraseñas. 
# Aca estan todas las funciones necesarias para la entrada a la app

# Importamos connection para consultar la base de datos e IntegrityError para capturar errores de reestricciones de la base de datos
from django.db import connection, IntegrityError
# Importamos funciones nativas de seguridad de Django 
from django.contrib.auth.hashers import make_password, check_password # make_password encripta la contraseña y check_password compara la contraseña ingresada con la encriptada guardada

# Función para registrar nuevos usuarios en la tabla de usuarios encriptando la contraseña
def registrar_usuario(nombre, email, password):
    nombre_limpio = (nombre or "").strip() # Para evitar duplicados y campos rellenos solo con espacios, utilizamos strip().
    email_limpio = (email or "").strip().lower()
    if not nombre_limpio or not email_limpio or not password: # Verificamos que no queden campos vacios 
        return False, "Completar todos los campos obligatorios." # Si hay campos vacios se devuelve un mensaje en pantalla

    if "@" not in email_limpio or "." not in email_limpio.split("@")[-1]: # Verificamos que el email tenga @ y algun punto despues (para el .com por ejemplo)
        return False, "Ingresa un formato válido de email."
    
    if len(password) < 6: # Exigimos una longitud mínima de caracteres
        return False, "La contraseña debe tener al menos 6 caracteres."
   
    password_encriptada = make_password(password) # Guardamos la contraseña de manera segura

    try:
        with connection.cursor() as cursor: # Utilizamos un cursor sobre la base de datos, después se cierra automáticamente
            # ejecutamos un insert en la base usando los parametos de la tabla usuarios
            sql = """
                INSERT INTO usuarios (nombre, email, password_hash)
                VALUES (%s, %s, %s)
            """
            cursor.execute(sql, [nombre_limpio, email_limpio, password_encriptada])
        return True, "Usuario registrado exitosamente." # Si no hay errores confirmamos el registro
    except IntegrityError: # captura el error de que se ingrese un mail ya registrado
        return False, "El email ingresado ya se encuentra registrado."
    except Exception as e:
        return False, f"Error en la base de datos: {e}" # Si hay un error mostramos en pantalla la razón

# Funcion para validar el inicio de sesion 
def validar_login(email, password):
    
    email_limpio = (email or "").strip().lower() # Normalizamos el mail ingresado para que coincida con el buscado en la base de datos
    if not email_limpio or not password:
        return None, "Completar campo." # Verificar que ambos campos se completen para el inicio de sesion

    try:
        with connection.cursor() as cursor: # consulta a SQL con los datos asociados
            sql = "SELECT id_usuario, nombre, email, password_hash FROM usuarios WHERE email = %s"
            cursor.execute(sql, [email_limpio])
            fila = cursor.fetchone() # Obtenemos fila resultante o None si el mail no esta en los registros

        if fila is None: # Verificamos si el mail esta registrado o no 
            return None, "Credenciales inválidas." # si el mail no existe

        id_usuario, nombre, email_bd, password_hash_bd = fila # si el mail esta registrado separamos los 4 valores de la fila devuelta por SQL en variables individuales

        if check_password(password, password_hash_bd): # Resvisamos que la contraseña coincida con el hash guardado en SQL
            return {'id_usuario': id_usuario, 'nombre': nombre, 'email': email_bd}, "OK" # Si la contraseña coincide 
        return None, "Credenciales inválidas." # Si el mail esta registrado pero la contraseña es incorrecta
    except Exception as e:
        return None, f"Error de conexión: {e}"
