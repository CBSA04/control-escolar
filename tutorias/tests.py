from datetime import datetime, time, timedelta
from unittest.mock import patch
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client
from usuarios.testing import TestCaseAutenticado as TestCase
from django.urls import reverse
from django.utils import timezone
from catalogos.models import Periodo
from horarios.models import Horario
from horarios.services import guardar_horario
from horarios.testing import contexto
from inscripcion.services import inscribir
from .models import AsignacionTutoria, SesionTutoria
from .services import guardar_asignacion, guardar_sesion


class TutoriasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        contexto(cls)
        cls.asignacion = guardar_asignacion(AsignacionTutoria(alumno=cls.alumno1, docente=cls.docente1, periodo=cls.periodo))

    def sesion(self, asignacion=None, **datos):
        return SesionTutoria(asignacion=asignacion or self.asignacion, **{'fecha': timezone.make_aware(datetime.combine(self.lunes, time(10))), 'tema': 'Seguimiento académico', 'duracion': 60, 'estado': 'programada', **datos})

    def test_asignar_tutor_y_detectar_duplicado(self):
        url = reverse('crearAsignacion')
        datos = {'alumno': self.alumno2.pk, 'docente': self.docente2.pk, 'periodo': self.periodo.pk, 'estado': 'activa'}
        response = self.client.post(url, datos)
        nueva = AsignacionTutoria.objects.get(alumno=self.alumno2)
        self.assertRedirects(response, reverse('detalleTutoria', args=[nueva.pk]))
        response = self.client.post(url, datos)
        self.assertTrue(response.context['form'].non_field_errors())
        with self.assertRaises(IntegrityError), transaction.atomic():
            AsignacionTutoria.objects.create(alumno=self.alumno1, docente=self.docente2, periodo=self.periodo)

    def test_no_asignar_alumno_o_periodo_inactivos(self):
        self.alumno2.estado = 'baja'
        self.alumno2.save()
        with self.assertRaises(ValidationError):
            guardar_asignacion(AsignacionTutoria(alumno=self.alumno2, docente=self.docente2, periodo=self.periodo))
        self.alumno2.estado = 'activo'
        self.alumno2.save()
        self.periodo.activo = False
        self.periodo.save()
        with self.assertRaises(ValidationError):
            guardar_asignacion(AsignacionTutoria(alumno=self.alumno2, docente=self.docente2, periodo=self.periodo))

    def test_crear_sesion_desde_formulario_local(self):
        url = reverse('crearSesion', args=[self.asignacion.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, {'fecha': f'{self.lunes}T10:00', 'duracion': 60, 'tema': 'Hábitos de estudio', 'modalidad': 'virtual', 'estado': 'programada', 'version_esperada': 0})
        sesion = SesionTutoria.objects.get()
        self.assertRedirects(response, reverse('detalleSesion', args=[sesion.pk]))
        self.assertEqual(timezone.localtime(sesion.fecha).hour, 10)
        self.assertEqual(sesion.cambios.count(), 1)

    def test_duracion_periodo_y_seguimiento(self):
        for datos in [{'duracion': 10}, {'duracion': 181}, {'fecha': timezone.make_aware(datetime.combine(self.periodo.fecha_fin+timedelta(days=1), time(10)))}, {'fecha_seguimiento': self.lunes-timedelta(days=1)}, {'fecha': timezone.make_aware(datetime.combine(self.lunes, time(23, 30))), 'duracion': 60}]:
            with self.subTest(datos=datos), self.assertRaises(ValidationError):
                guardar_sesion(self.sesion(**datos), 0)
        self.assertFalse(SesionTutoria.objects.exists())

    def test_sesion_realizada_requiere_acuerdos_y_no_es_futura(self):
        pasada = timezone.now()-timedelta(days=2)
        pasada = pasada.replace(hour=10, minute=0, second=0, microsecond=0)
        with self.assertRaisesMessage(ValidationError, 'acuerdos'):
            guardar_sesion(self.sesion(fecha=pasada, estado='realizada'), 0)
        sesion = guardar_sesion(self.sesion(fecha=pasada, estado='realizada', acuerdos='Organizar el calendario de estudio.'), 0)
        self.assertEqual(sesion.estado, 'realizada')
        with self.assertRaisesMessage(ValidationError, 'futura'):
            guardar_sesion(self.sesion(estado='realizada', acuerdos='Acuerdos'), 0)

    def test_cruce_de_sesiones_del_tutor_y_contiguas(self):
        guardar_sesion(self.sesion(), 0)
        otra = guardar_asignacion(AsignacionTutoria(alumno=self.alumno2, docente=self.docente1, periodo=self.periodo))
        with self.assertRaisesMessage(ValidationError, 'otra tutoría'):
            guardar_sesion(self.sesion(otra), 0)
        guardar_sesion(self.sesion(otra, fecha=timezone.make_aware(datetime.combine(self.lunes, time(11)))), 0)
        self.assertEqual(SesionTutoria.objects.count(), 2)

    def test_sesion_cancelada_libera_agenda_y_conserva_versiones(self):
        sesion = guardar_sesion(self.sesion(), 0)
        sesion.estado = 'cancelada'
        guardar_sesion(sesion, 1)
        guardar_sesion(self.sesion(), 0)
        sesion.refresh_from_db()
        self.assertEqual(sesion.cambios.count(), 2)
        self.assertEqual(sesion.cambios.get(version=1).datos['estado'], 'programada')
        self.assertEqual(sesion.cambios.get(version=2).datos['estado'], 'cancelada')

    def test_version_obsoleta_no_pierde_acuerdos(self):
        sesion = guardar_sesion(self.sesion(), 0)
        sesion.acuerdos = 'Preparar ejercicios.'
        guardar_sesion(sesion, 1)
        sesion.acuerdos = 'Datos de una ventana antigua'
        with self.assertRaisesMessage(ValidationError, 'otra ventana'):
            guardar_sesion(sesion, 1)
        sesion.refresh_from_db()
        self.assertEqual(sesion.acuerdos, 'Preparar ejercicios.')

    def test_finalizar_requiere_cerrar_sesiones_y_mantiene_historial(self):
        sesion = guardar_sesion(self.sesion(), 0)
        self.asignacion.estado = 'finalizada'
        with self.assertRaisesMessage(ValidationError, 'sesiones programadas'):
            guardar_asignacion(self.asignacion)
        sesion.estado = 'cancelada'
        guardar_sesion(sesion, 1)
        guardar_asignacion(self.asignacion)
        self.assertRedirects(self.client.get(reverse('crearSesion', args=[self.asignacion.pk])), reverse('detalleTutoria', args=[self.asignacion.pk]))
        self.assertRedirects(self.client.get(reverse('editarSesion', args=[sesion.pk])), reverse('detalleSesion', args=[sesion.pk]))

    def test_no_reasignar_tutor_si_hay_sesiones(self):
        guardar_sesion(self.sesion(), 0)
        self.asignacion.docente = self.docente2
        with self.assertRaisesMessage(ValidationError, 'historial'):
            guardar_asignacion(self.asignacion)

    def test_sesion_detecta_clase_del_tutor_y_del_alumno(self):
        guardar_horario(Horario(grupo=self.grupo1, dia=1, hora_inicio=time(10), hora_fin=time(11)))
        with self.assertRaisesMessage(ValidationError, 'clase'):
            guardar_sesion(self.sesion(), 0)
        self.asignacion.docente = self.docente2
        guardar_asignacion(self.asignacion)
        inscribir(self.alumno1.pk, self.grupo1.pk)
        with self.assertRaisesMessage(ValidationError, 'clase'):
            guardar_sesion(self.sesion(), 0)

    def test_nueva_clase_detecta_tutoria_programada(self):
        guardar_sesion(self.sesion(), 0)
        with self.assertRaisesMessage(ValidationError, 'tutoría programada'):
            guardar_horario(Horario(grupo=self.grupo1, dia=1, hora_inicio=time(10), hora_fin=time(11)))

    def test_nueva_inscripcion_detecta_tutoria_del_alumno(self):
        self.asignacion.docente = self.docente2
        guardar_asignacion(self.asignacion)
        guardar_horario(Horario(grupo=self.grupo1, dia=1, hora_inicio=time(10), hora_fin=time(11)))
        guardar_sesion(self.sesion(), 0)
        with self.assertRaisesMessage(ValidationError, 'tutoría programada'):
            inscribir(self.alumno1.pk, self.grupo1.pk)

    def test_rollback_si_falla_historial_sesion(self):
        with patch('tutorias.services.CambioSesion.objects.create', side_effect=RuntimeError('Fallo')):
            with self.assertRaises(RuntimeError): guardar_sesion(self.sesion(), 0)
        self.assertFalse(SesionTutoria.objects.exists())

    def test_rutas_busqueda_csrf_y_bloqueo_recurso(self):
        sesion = guardar_sesion(self.sesion(), 0)
        page = self.client.get(reverse('homeTutoria'), {'q': 'Ana Pérez', 'docente': self.docente1.pk, 'periodo': self.periodo.pk})
        self.assertEqual(page.context['pagina'].paginator.count, 1)
        self.assertEqual(self.client.get(reverse('detalleTutoria', args=[self.asignacion.pk])).status_code, 200)
        self.assertContains(self.client.get(reverse('detalleSesion', args=[sesion.pk])), 'Historial de la sesión')
        self.assertEqual(self.client.get(reverse('editarSesion', args=[99999])).status_code, 404)
        self.assertEqual(Client(enforce_csrf_checks=True).post(reverse('crearSesion', args=[self.asignacion.pk]), {}).status_code, 403)
        response = self.client.post(reverse('eliminarDocentes', args=[self.docente1.pk]))
        self.assertContains(response, 'registros relacionados')

    def test_alumno_y_periodo_requieren_finalizar_tutorias(self):
        from inscripcion.forms import AlumnoForm
        from catalogos.forms import PeriodoForm
        form = AlumnoForm({'matricula': 'AL1', 'nombre': 'Ana', 'apellidos': 'Pérez', 'plan': self.plan.pk, 'semestre': 1, 'estado': 'baja'}, instance=self.alumno1)
        self.assertFalse(form.is_valid())
        self.assertIn('estado', form.errors)
        form = PeriodoForm({'clave': 'ACT', 'nombre': 'Periodo actual', 'fecha_inicio': self.periodo.fecha_inicio, 'fecha_fin': self.periodo.fecha_fin}, instance=self.periodo)
        self.assertFalse(form.is_valid())
        self.assertIn('activo', form.errors)

    def test_guardar_sin_cambios_no_duplica_historial(self):
        sesion = guardar_sesion(self.sesion(), 0)
        guardar_sesion(sesion, 1)
        self.assertEqual(sesion.cambios.count(), 1)
        self.assertEqual(sesion.cambios.get().datos['fecha_local'], f'{self.lunes:%d/%m/%Y} 10:00')
