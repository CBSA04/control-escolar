import hashlib
from datetime import date

from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.views import LoginView, PasswordChangeView, LogoutView
from django.core.cache import cache
from django.core.paginator import Paginator
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.crypto import get_random_string
from django.views.decorators.http import require_http_methods

from .models import Perfil, EventoAuditoria
from .forms import CuentaForm
from .contexto import registrar_evento
from .permisos import (
    rol,
    perfil,
    grupos_visibles,
    alumnos_visibles,
    inscripciones_visibles,
    es_gestor,
    es_admin
)


class IngresoView(LoginView):
    template_name = 'usuarios/login.html'
    redirect_authenticated_user = True

    def clave(self):
        cadena = (
            self.request.POST.get('username', '').strip().lower()
            + '|'
            + self.request.META.get('REMOTE_ADDR', '')
        )
        return 'intentos:' + hashlib.sha256(
            cadena.encode()
        ).hexdigest()

    def post(self, request, *args, **kwargs):
        if cache.get(self.clave(), 0) >= 5:
            form = self.get_form()
            form.add_error(
                None,
                'Demasiados intentos. Espera cinco minutos '
                'antes de volver a intentar.'
            )
            return self.render_to_response(
                self.get_context_data(form=form),
                status=429
            )

        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        clave = self.clave()
        cache.add(clave, 0, 300)
        cache.incr(clave)

        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(self.clave())

        return super().form_valid(form)


class CambiarClaveView(PasswordChangeView):
    template_name = 'usuarios/cambiar_clave.html'
    success_url = reverse_lazy('portal')

    def form_valid(self, form):
        response = super().form_valid(form)

        Perfil.objects.filter(
            usuario=self.request.user
        ).update(requiere_cambio=False)

        registrar_evento(
            'cambiar_clave',
            'auth.user',
            self.request.user.pk,
            'Contraseña actualizada por el titular'
        )

        messages.success(
            self.request,
            'Contraseña actualizada.'
        )

        return response


def portal(request):
    from tutorias.models import AsignacionTutoria, SesionTutoria
    from calificaciones.models import Calificacion
    from django.utils import timezone

    p = perfil(request.user)
    r = rol(request.user)

    if es_gestor(request.user):
        return redirect('homePendientes')

    grupos = grupos_visibles(
        request.user
    ).select_related(
        'materia',
        'periodo',
        'aula'
    ).prefetch_related(
        'horarios'
    ).order_by('nombre')

    asignaciones = AsignacionTutoria.objects.select_related(
        'alumno',
        'docente',
        'periodo'
    )

    asignaciones = (
        asignaciones.filter(alumno_id=p.alumno_id)
        if r == 'alumno'
        else asignaciones.filter(docente_id=p.docente_id)
    )

    sesiones = SesionTutoria.objects.filter(
        asignacion__in=asignaciones,
        estado='programada'
    ).select_related(
        'asignacion__alumno',
        'asignacion__docente'
    ).order_by('fecha')[:6]

    alumnos = alumnos_visibles(
        request.user
    ).select_related('plan__carrera')

    return render(request, 'usuarios/portal.html', {
        'rol_actual': r,
        'perfil': p,
        'grupos': grupos,
        'asignaciones': asignaciones,
        'sesiones': sesiones,
        'alumnos': alumnos,
        'alumno': p.alumno if r == 'alumno' else None
    })


def homeUsuarios(request):
    q = request.GET.get('q', '').strip()

    cuentas = get_user_model().objects.select_related(
        'perfil_escolar'
    ).order_by('username')

    if q:
        cuentas = cuentas.filter(
            Q(username__icontains=q) |
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q)
        )

    return render(request, 'usuarios/cuentas.html', {
        'pagina': Paginator(cuentas, 30).get_page(
            request.GET.get('page')
        ),
        'q': q,
        'filtros': 'q=' + q
    })


@require_http_methods(['GET', 'POST'])
def crearUsuario(request):
    form = CuentaForm(
        request.POST if request.method == 'POST' else None,
        actor=request.user
    )

    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data

        clave = (
            d.get('password_inicial')
            or get_random_string(22)
        )

        with transaction.atomic():
            usuario = get_user_model().objects.create_user(
                username=d['username'],
                password=clave,
                first_name=d.get('first_name', ''),
                last_name=d.get('last_name', ''),
                email=d.get('email', ''),
                is_active=d['activo']
            )

            Perfil.objects.create(
                usuario=usuario,
                rol=d['rol'],
                alumno=d.get('alumno'),
                docente=d.get('docente'),
                requiere_cambio=True
            )

            registrar_evento(
                'crear_cuenta',
                'auth.user',
                usuario.pk,
                'Cuenta escolar creada',
                {
                    'usuario': usuario.username,
                    'rol': d['rol']
                }
            )

        response = render(
            request,
            'usuarios/creada.html',
            {
                'cuenta': usuario,
                'clave': clave
            }
        )

        response['Cache-Control'] = 'no-store'

        return response

    return render(request, 'usuarios/form_cuenta.html', {
        'form': form
    })


@require_http_methods(['GET', 'POST'])
def editarUsuario(request, pk):
    usuario = get_object_or_404(
        get_user_model(),
        pk=pk
    )

    p = perfil(usuario)

    inicial = {
        'username': usuario.username,
        'first_name': usuario.first_name,
        'last_name': usuario.last_name,
        'email': usuario.email,
        'activo': usuario.is_active,
        'rol': rol(usuario),
        'alumno': p.alumno_id if p else None,
        'docente': p.docente_id if p else None
    }

    form = CuentaForm(
        request.POST if request.method == 'POST' else None,
        initial=inicial,
        usuario=usuario,
        actor=request.user
    )

    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data

        with transaction.atomic():
            antes = {
                'usuario': usuario.username,
                'activo': usuario.is_active,
                'rol': rol(usuario)
            }

            usuario.username = d['username']
            usuario.first_name = d.get('first_name', '')
            usuario.last_name = d.get('last_name', '')
            usuario.email = d.get('email', '')
            usuario.is_active = d['activo']

            usuario.save()

            Perfil.objects.update_or_create(
                usuario=usuario,
                defaults={
                    'rol': d['rol'],
                    'alumno': d.get('alumno'),
                    'docente': d.get('docente')
                }
            )

            registrar_evento(
                'editar_cuenta',
                'auth.user',
                usuario.pk,
                'Cuenta escolar actualizada',
                {
                    'antes': antes,
                    'despues': {
                        'usuario': usuario.username,
                        'activo': usuario.is_active,
                        'rol': d['rol']
                    }
                }
            )

        messages.success(
            request,
            'Cuenta actualizada.'
        )

        return redirect('homeUsuarios')

    return render(request, 'usuarios/form_cuenta.html', {
        'form': form,
        'editando': True,
        'cuenta': usuario
    })


def bitacora(request):
    """Consulta administrativa de eventos con filtros y paginación."""

    # Mantener el acceso exclusivo para administradores.
    if not es_admin(request.user):
        raise PermissionDenied(
            'Solo los administradores pueden consultar la bitácora.'
        )

    registros = EventoAuditoria.objects.select_related(
        'usuario'
    ).order_by('-fecha', '-pk')

    # Obtener los filtros enviados desde la interfaz.
    q = request.GET.get('q', '').strip()
    actor = request.GET.get('actor', '').strip()
    fecha_inicio = request.GET.get('fecha_inicio', '').strip()
    fecha_fin = request.GET.get('fecha_fin', '').strip()

    errores = []

    inicio = None
    fin = None

    # Validar la fecha inicial.
    if fecha_inicio:
        try:
            inicio = date.fromisoformat(fecha_inicio)
        except ValueError:
            errores.append(
                'La fecha inicial no tiene un formato válido.'
            )

    # Validar la fecha final.
    if fecha_fin:
        try:
            fin = date.fromisoformat(fecha_fin)
        except ValueError:
            errores.append(
                'La fecha final no tiene un formato válido.'
            )

    # Validar el intervalo de fechas.
    if inicio and fin and inicio > fin:
        errores.append(
            'La fecha inicial no puede ser posterior '
            'a la fecha final.'
        )

    # Conservar la búsqueda general existente.
    if q:
        registros = registros.filter(
            Q(actor__icontains=q) |
            Q(modelo__icontains=q) |
            Q(descripcion__icontains=q)
        )

    # Filtrar por el responsable del evento.
    if actor:
        registros = registros.filter(actor=actor)

    # Aplicar fechas solamente cuando sean válidas.
    if not errores:
        if inicio:
            registros = registros.filter(
                fecha__date__gte=inicio
            )

        if fin:
            registros = registros.filter(
                fecha__date__lte=fin
            )
    else:
        registros = registros.none()

    # Obtener los responsables registrados en la bitácora.
    actores = EventoAuditoria.objects.exclude(
        actor=''
    ).order_by(
        'actor'
    ).values_list(
        'actor',
        flat=True
    ).distinct()

    # Conservar los filtros al cambiar de página.
    filtros = request.GET.copy()
    filtros.pop('page', None)

    pagina = Paginator(
        registros,
        30
    ).get_page(request.GET.get('page'))

    return render(request, 'usuarios/bitacora.html', {
        'pagina': pagina,
        'q': q,
        'actor': actor,
        'actores': actores,
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin,
        'errores': errores,
        'total_eventos': pagina.paginator.count,
        'filtros': filtros.urlencode()
    })