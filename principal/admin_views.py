from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from .admin_forms import CampoForm, PartidoForm, UserManagementForm
from .authentication import email_is_verified
from .decorators import staff_admin_required
from .models import Campo, EmailVerification, Partido, Reserva

User = get_user_model()
PAGE_SIZE = 25


def _missing_tables(*models):
    existing_tables = set(connection.introspection.table_names())
    return [
        model._meta.db_table
        for model in models
        if model._meta.db_table not in existing_tables
    ]


def _page(queryset, request):
    return Paginator(queryset, PAGE_SIZE).get_page(request.GET.get('page'))


def _render_form(request, form, page_title, back_url):
    return render(request, 'principal/admin/form.html', {
        'form': form,
        'page_title': page_title,
        'back_url': back_url,
    })


@staff_admin_required
@require_http_methods(['GET'])
def dashboard(request):
    missing = _missing_tables(Campo, Partido)
    context = {
        'page_title': 'Resumen de administración',
        'stats': [
            {
                'label': 'Usuarios registrados',
                'value': User.objects.count(),
                'icon': 'group',
            },
            {
                'label': 'Usuarios activos',
                'value': User.objects.filter(is_active=True).count(),
                'icon': 'verified_user',
            },
            {
                'label': 'Campos',
                'value': None if Campo._meta.db_table in missing else Campo.objects.count(),
                'icon': 'stadium',
            },
            {
                'label': 'Partidos',
                'value': None if Partido._meta.db_table in missing else Partido.objects.count(),
                'icon': 'sports_soccer',
            },
        ],
        'missing_tables': missing,
    }
    return render(request, 'principal/admin/dashboard.html', context)


@staff_admin_required
@require_http_methods(['GET'])
def users(request):
    query = request.GET.get('q', '').strip()[:100]
    queryset = User.objects.order_by('username')
    if query:
        queryset = queryset.filter(
            Q(username__icontains=query)
            | Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
        )
    return render(request, 'principal/admin/users.html', {
        'page_title': 'Gestión de usuarios',
        'users': _page(queryset, request),
        'query': query,
    })


@staff_admin_required
@require_http_methods(['GET', 'POST'])
def user_edit(request, user_id):
    if request.method == 'GET':
        target = get_object_or_404(User, pk=user_id)
        return _render_form(
            request,
            UserManagementForm(instance=target),
            f'Editar usuario: {target.username}',
            'admin_users',
        )

    with transaction.atomic():
        active_superusers = list(
            User.objects.select_for_update()
            .filter(is_superuser=True, is_active=True)
            .order_by('pk')
            .values_list('pk', flat=True)
        )
        target = get_object_or_404(
            User.objects.select_for_update(),
            pk=user_id,
        )
        was_active = target.is_active
        was_superuser = target.is_superuser
        was_staff = target.is_staff
        form = UserManagementForm(request.POST, instance=target)
        if form.is_valid():
            requested_active = form.cleaned_data['is_active']
            wants_deactivation = not requested_active
            changes_status = requested_active != was_active
            error = None

            if target.pk == request.user.pk and wants_deactivation:
                error = 'No puedes desactivar tu propia cuenta desde este panel.'
            elif was_superuser and was_active and wants_deactivation:
                if target.pk in active_superusers and len(active_superusers) <= 1:
                    error = 'No se puede desactivar el último superusuario activo.'
            elif was_staff and changes_status and not request.user.is_superuser:
                error = 'Solo un superusuario puede cambiar el estado de una cuenta administradora.'

            if error:
                form.add_error('is_active', error)
            else:
                form.save()
                messages.success(request, 'Los datos del usuario se han actualizado.')
                return redirect('admin_users')

    return _render_form(
        request,
        form,
        f'Editar usuario: {target.username}',
        'admin_users',
    )


@staff_admin_required
@require_http_methods(['GET'])
def fields(request):
    missing = _missing_tables(Campo)
    queryset = Campo.objects.order_by('nombre') if not missing else Campo.objects.none()
    return render(request, 'principal/admin/fields.html', {
        'page_title': 'Gestión de campos',
        'fields': _page(queryset, request),
        'available': not missing,
        'missing_tables': missing,
    })


@staff_admin_required
@require_http_methods(['GET', 'POST'])
def field_create(request):
    missing = _missing_tables(Campo)
    if missing:
        return _render_form_unavailable(request, 'admin_fields', missing)

    form = CampoForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            form.save()
        messages.success(request, 'El campo se ha creado.')
        return redirect('admin_fields')
    return _render_form(request, form, 'Añadir campo', 'admin_fields')


@staff_admin_required
@require_http_methods(['GET', 'POST'])
def field_edit(request, pk):
    missing = _missing_tables(Campo)
    if missing:
        return _render_form_unavailable(request, 'admin_fields', missing)

    target = get_object_or_404(Campo, pk=pk)
    form = CampoForm(request.POST or None, instance=target)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            form.save()
        messages.success(request, 'El campo se ha actualizado.')
        return redirect('admin_fields')
    return _render_form(request, form, f'Editar campo: {target.nombre}', 'admin_fields')


@staff_admin_required
@require_http_methods(['GET'])
def matches(request):
    missing = _missing_tables(Partido, Reserva, Campo)
    queryset = (
        Partido.objects.select_related('reserva', 'reserva__campo')
        .order_by('-reserva__fecha_inicio')
        if not missing
        else Partido.objects.none()
    )
    return render(request, 'principal/admin/matches.html', {
        'page_title': 'Gestión de partidos',
        'matches': _page(queryset, request),
        'available': not missing,
        'missing_tables': missing,
    })


@staff_admin_required
@require_http_methods(['GET', 'POST'])
def match_create(request):
    missing = _missing_tables(Partido, Reserva, Campo)
    if missing:
        return _render_form_unavailable(request, 'admin_matches', missing)

    form = PartidoForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            form.save()
        messages.success(request, 'El partido se ha creado.')
        return redirect('admin_matches')
    return _render_form(request, form, 'Añadir partido', 'admin_matches')


@staff_admin_required
@require_http_methods(['GET', 'POST'])
def match_edit(request, pk):
    missing = _missing_tables(Partido, Reserva, Campo)
    if missing:
        return _render_form_unavailable(request, 'admin_matches', missing)

    target = get_object_or_404(Partido, pk=pk)
    form = PartidoForm(request.POST or None, instance=target)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            form.save()
        messages.success(request, 'El partido se ha actualizado.')
        return redirect('admin_matches')
    return _render_form(request, form, f'Editar partido #{target.pk}', 'admin_matches')


@staff_admin_required
@require_http_methods(['GET'])
def administrators(request):
    queryset = User.objects.annotate(
        email_is_verified=Exists(
            EmailVerification.objects.filter(
                user_id=OuterRef('pk'),
                email_verified=True,
            )
        )
    ).order_by('username')
    return render(request, 'principal/admin/administrators.html', {
        'page_title': 'Gestión de administradores',
        'users': _page(queryset, request),
    })


@staff_admin_required
@require_POST
def toggle_administrator(request, user_id):
    if not request.user.is_superuser:
        raise PermissionDenied

    action = request.POST.get('action')
    if action not in ('grant', 'revoke'):
        raise PermissionDenied

    with transaction.atomic():
        target = get_object_or_404(
            User.objects.select_for_update(),
            pk=user_id,
        )
        if target.pk == request.user.pk:
            messages.error(request, 'No puedes cambiar tus propios permisos desde este panel.')
        elif target.is_superuser:
            messages.error(request, 'Los permisos de un superusuario no se modifican aquí.')
        elif action == 'grant' and (not target.is_active or not email_is_verified(target)):
            messages.error(
                request,
                'Solo se puede conceder acceso de administrador a una cuenta activa y verificada.',
            )
        elif action == 'grant' and target.is_staff:
            messages.info(request, 'El usuario ya tiene permisos de administrador.')
        elif action == 'revoke' and not target.is_staff:
            messages.info(request, 'El usuario no tiene permisos de administrador.')
        else:
            target.is_staff = action == 'grant'
            target.save(update_fields=['is_staff'])
            messages.success(
                request,
                'Los permisos de administrador se han actualizado.',
            )

    return redirect('admin_administrators')


def _render_form_unavailable(request, back_url, missing):
    return render(request, 'principal/admin/unavailable.html', {
        'page_title': 'Sección no disponible',
        'back_url': back_url,
        'missing_tables': missing,
    })
