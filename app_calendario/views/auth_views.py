# Archivo para recibir los formularios del frontend, guardar la sesión del usuario y proteger las pantallas internas
from django.shortcuts import render, redirect
from app_calendario.services.auth_service import registrar_usuario, validar_login

def registro_view(request):
    if request.method == 'POST':
        nombre = request.POST.get('nombre', '')
        email = request.POST.get('email', '')
        password = request.POST.get('password', '')

        exito, mensaje = registrar_usuario(nombre, email, password)
        if exito:
            return render(request, 'app_calendario/login.html', {
                'mensaje_exito': mensaje, 
                'email': email  # Ya le deja el email cargado para que entre directo
                })
        else:
            return render(request, 'app_calendario/registro.html', {
                'mensaje_error': mensaje,
                'nombre': nombre,
                'email': email
                })

    return render(request, 'app_calendario/registro.html')


def login_view(request):
    if request.method == 'POST':
        email = request.POST.get('email', '')
        password = request.POST.get('password', '')

        usuario, mensaje = validar_login(email, password)
        if usuario:
            # Guardamos los datos en la sesión de Django para mantenerlo logueado
            request.session['usuario_id'] = usuario['id_usuario']
            request.session['usuario_nombre'] = usuario['nombre']
            return redirect('dashboard')
        else:
            return render(request, 'app_calendario/login.html', {
                'mensaje_error': mensaje,
                'email': email
                })

    return render(request, 'app_calendario/login.html')


def logout_view(request):
    request.session.flush()  # Borra la sesión de forma segura
    return redirect('login')


def dashboard_view(request):
    # Bloqueo de seguridad: si no está logueado, lo manda al login
    if 'usuario_id' not in request.session:
        return redirect('login')

    context = {
        'nombre_usuario': request.session.get('usuario_nombre')
    }
    return render(request, 'app_calendario/dashboard.html', context)