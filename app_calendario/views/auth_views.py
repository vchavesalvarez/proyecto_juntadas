# Archivo para recibir los formularios del frontend, guardar la sesión del usuario y proteger las pantallas internas
from django.shortcuts import render, redirect # render dibuja una plantilla HTML enviándole variables desde Python y redirect redirige al navegador hacia otra URL definida en urls.py
from app_calendario.services.auth_service import registrar_usuario, validar_login # Importamos las funciones de login y registro

def registro_view(request):
    if request.method == 'POST': # Si el usuario envio el formulario de registro se cargan los datos
        # request.POST es un diccionario con los valores de los <input> según su atributo name=""
        nombre = request.POST.get('nombre', '') # .get('clave', '') evita un error si el campo viniera vacío y devuelve cadena vacía por defecto

        email = request.POST.get('email', '')
        password = request.POST.get('password', '')
        
        # Delegamos al servicio el alta en la base de datos (encriptación de clave, validación de email único, etc.)
        exito, mensaje = registrar_usuario(nombre, email, password)
        if exito:
            # Si se registró bien, lo mandamos al login con el cartel verde y el email ya escrito
            return render(request, 'app_calendario/login.html', {
                'mensaje_exito': mensaje, 
                'email': email  # Ya le deja el email cargado para que entre directo
                })
        else:
            # Si falló (ej: email duplicado), volvemos a mostrar el registro con el error y devolvemos 'nombre' y 'email' para que no tenga que escribir todo de nuevo
            return render(request, 'app_calendario/registro.html', {
                'mensaje_error': mensaje,
                'nombre': nombre,
                'email': email
                })
    # Si entró por primera vez a la página, simplemente dibujamos el formulario vacío
    return render(request, 'app_calendario/registro.html')


def login_view(request): # Si envió el formulario de inicio de sesión
    if request.method == 'POST':
        email = request.POST.get('email', '')
        password = request.POST.get('password', '')

        # Se verificar si el email existe en la base de datos y si la contraseña coincide con la encriptada
        # Devuelve los datos del usuario si es válido y None si falla
        usuario, mensaje = validar_login(email, password)
        if usuario:
            # Guardamos los datos en la sesión de Django para mantenerlo logueado
            # Permite recordar quién es en todas las pantallas siguientes sin volver a pedir la clave

            request.session['usuario_id'] = usuario['id_usuario']
            request.session['usuario_nombre'] = usuario['nombre']
            return redirect('dashboard') # Dirige al URL del dashboard
        else:
            # Si las credenciales son incorrectas, vuelve al login mostrando el mensaje de error
            return render(request, 'app_calendario/login.html', {
                'mensaje_error': mensaje,
                'email': email
                })
    request.session.flush()
    return render(request, 'app_calendario/login.html')

def logout_view(request):
    request.session.flush()  # Borra la sesión de forma segura. .flush() elimina los datos guardados en la sesión actual y regenera la sesion
    return redirect('login')


def dashboard_view(request): # Control de acceso
    # Bloqueo de seguridad: si no está logueado, lo manda al login si intenta entrar a otro URL
    if 'usuario_id' not in request.session:
        return redirect('login')

    context = {
        'nombre_usuario': request.session.get('usuario_nombre')
    }
    return render(request, 'app_calendario/dashboard.html', context)
