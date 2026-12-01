
from django.shortcuts import render
from django.contrib.auth import authenticate, login
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError


def inicio(request):
    error = None
    mensaje = None
    tipo = 'login'

    if request.method == 'POST':
        tipo = request.POST.get('tipo', 'login')
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')

        if tipo == 'register':
            nombre = request.POST.get('nombre', '').strip()

            if not nombre or not email or not password:
                error = 'Rellena todos los campos.'

            elif User.objects.filter(email=email).exists():
                error = 'Ese correo ya está registrado.'

            else:
                try:
                    validate_password(password)

                    usuario = User.objects.create_user(
                        username=email,
                        email=email,
                        password=password,
                        first_name=nombre
                    )

                    login(request, usuario)
                    mensaje = '¡Cuenta creada correctamente!'

                except ValidationError as e:
                    error = ' '.join(e.messages)

        else:
            usuario = authenticate(
                request,
                username=email,
                password=password
            )

            if usuario is not None:
                login(request, usuario)
                mensaje = '¡Has iniciado sesión correctamente!'
            else:
                error = 'Correo o contraseña incorrectos.'

    return render(request, 'principal/inicio.html', {
        'error': error,
        'mensaje': mensaje,
        'current_tab': tipo
    })
