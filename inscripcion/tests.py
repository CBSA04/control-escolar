from unittest.mock import patch
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client
from usuarios.testing import TestCaseAutenticado as TestCase
from django.urls import reverse
from catalogos.models import Carrera, Plan, Materia, Docente, Aula, Periodo, Grupo
from catalogos.forms import GrupoForm, AulaForm, MateriaForm
from .models import Alumno, Inscripcion, MovimientoInscripcion
from .services import inscribir, cancelar


class InscripcionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.carrera = Carrera.objects.create(clave='ISC', nombre='Sistemas', duracion=9)
        cls.plan = Plan.objects.create(clave='P1', nombre='Plan 2026', carrera=cls.carrera)
        cls.otro_plan = Plan.objects.create(clave='P2', nombre='Otro plan', carrera=cls.carrera)
        cls.materia = Materia.objects.create(clave='M1', nombre='Programación', plan=cls.plan, semestre=1, creditos=5)
        cls.docente = Docente.objects.create(clave='D1', nombre='Docente', correo='doc@example.com', especialidad='Software')
        cls.aula = Aula.objects.create(clave='A1', nombre='Laboratorio', edificio='A', capacidad=3)
        cls.periodo = Periodo.objects.create(clave='2026B', nombre='Agosto-diciembre', fecha_inicio='2026-08-01', fecha_fin='2026-12-20')
        cls.grupo = Grupo.objects.create(clave='G1', nombre='Sistemas 1A', materia=cls.materia, docente=cls.docente, aula=cls.aula, periodo=cls.periodo, cupo=1)
        cls.alumno = Alumno.objects.create(matricula='20260001', nombre='Ana', apellidos='Torres López', plan=cls.plan, semestre=1)
        cls.segundo = Alumno.objects.create(matricula='20260002', nombre='Luis', apellidos='Pérez', plan=cls.plan, semestre=1)

    def alumno_data(self, **cambios):
        return {'matricula': '20260003', 'nombre': 'Elena', 'apellidos': 'Ruiz', 'correo': 'elena@example.com', 'telefono': '', 'plan': self.plan.pk, 'semestre': 1, 'estado': 'activo', **cambios}

    def test_crud_alumnos_y_ficha(self):
        self.assertEqual(self.client.get(reverse('crearAlumnos')).status_code, 200)
        response = self.client.post(reverse('crearAlumnos'), self.alumno_data())
        alumno = Alumno.objects.get(matricula='20260003')
        self.assertRedirects(response, reverse('detalleAlumno', args=[alumno.pk]))
        self.assertContains(self.client.get(reverse('detalleAlumno', args=[alumno.pk])), 'Elena Ruiz')
        response = self.client.post(reverse('editarAlumnos', args=[alumno.pk]), self.alumno_data(nombre='María'))
        self.assertRedirects(response, reverse('detalleAlumno', args=[alumno.pk]))
        alumno.refresh_from_db()
        self.assertEqual(alumno.nombre, 'María')
        self.client.get(reverse('eliminarAlumnos', args=[alumno.pk]))
        self.assertTrue(Alumno.objects.filter(pk=alumno.pk).exists())
        self.assertRedirects(self.client.post(reverse('eliminarAlumnos', args=[alumno.pk])), reverse('listarAlumnos'))
        self.assertFalse(Alumno.objects.filter(pk=alumno.pk).exists())

    def test_validaciones_alumno_y_edicion_invalida(self):
        for datos, campo in [(self.alumno_data(matricula='20260001'), 'matricula'), (self.alumno_data(semestre=10), 'semestre'), (self.alumno_data(correo='incorrecto'), 'correo'), (self.alumno_data(plan=999), 'plan')]:
            response = self.client.post(reverse('crearAlumnos'), datos)
            self.assertIn(campo, response.context['form'].errors)
        response = self.client.post(reverse('editarAlumnos', args=[self.alumno.pk]), self.alumno_data(nombre=''))
        self.assertEqual(response.status_code, 200)
        self.alumno.refresh_from_db()
        self.assertEqual(self.alumno.nombre, 'Ana')

    def test_inscripcion_por_interfaz_y_movimiento(self):
        response = self.client.post(reverse('inscribirAlumno', args=[self.alumno.pk]), {'grupo': self.grupo.pk})
        self.assertRedirects(response, reverse('detalleAlumno', args=[self.alumno.pk]))
        registro = Inscripcion.objects.get(alumno=self.alumno)
        self.assertEqual(registro.estado, 'activa')
        self.assertEqual(registro.movimientos.get().accion, 'alta')
        ficha = self.client.get(reverse('detalleAlumno', args=[self.alumno.pk]))
        self.assertContains(ficha, 'Sistemas 1A')
        self.assertContains(ficha, 'Historial de movimientos')

    def test_duplicado_y_restriccion_base_datos(self):
        inscribir(self.alumno.pk, self.grupo.pk)
        with self.assertRaisesMessage(ValidationError, 'ya está inscrito'):
            inscribir(self.alumno.pk, self.grupo.pk)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Inscripcion.objects.create(alumno=self.alumno, grupo=self.grupo)
        self.assertEqual(Inscripcion.objects.count(), 1)

    def test_cupo_cancelacion_liberacion_y_reinscripcion(self):
        registro = inscribir(self.alumno.pk, self.grupo.pk)
        with self.assertRaisesMessage(ValidationError, 'lugares disponibles'):
            inscribir(self.segundo.pk, self.grupo.pk)
        cancelar(registro.pk, 'Cambio de grupo')
        segundo = inscribir(self.segundo.pk, self.grupo.pk)
        with self.assertRaises(ValidationError):
            inscribir(self.alumno.pk, self.grupo.pk)
        cancelar(segundo.pk, 'Cambio de horario')
        reactivada = inscribir(self.alumno.pk, self.grupo.pk)
        self.assertEqual(reactivada.pk, registro.pk)
        self.assertIsNone(reactivada.fecha_cancelacion)
        self.assertEqual(reactivada.movimientos.count(), 3)
        self.assertEqual(reactivada.movimientos.get(accion='cancelacion').motivo, 'Cambio de grupo')

    def test_alumno_inactivo_periodo_inactivo_y_plan_incompatible(self):
        for campo, valor, texto in [('estado', 'baja', 'alumnos activos'), ('plan_id', self.otro_plan.pk, 'plan de estudio')]:
            Alumno.objects.filter(pk=self.alumno.pk).update(**{campo: valor})
            with self.assertRaisesMessage(ValidationError, texto):
                inscribir(self.alumno.pk, self.grupo.pk)
            Alumno.objects.filter(pk=self.alumno.pk).update(estado='activo', plan=self.plan)
        Periodo.objects.filter(pk=self.periodo.pk).update(activo=False)
        with self.assertRaisesMessage(ValidationError, 'inactivo'):
            inscribir(self.alumno.pk, self.grupo.pk)
        self.assertFalse(Inscripcion.objects.exists())

    def test_misma_materia_no_se_duplica_en_otro_grupo(self):
        otro = Grupo.objects.create(clave='G2', nombre='Sistemas 1B', materia=self.materia, docente=self.docente, aula=self.aula, periodo=self.periodo, cupo=3)
        inscribir(self.alumno.pk, self.grupo.pk)
        with self.assertRaisesMessage(ValidationError, 'otro grupo'):
            inscribir(self.alumno.pk, otro.pk)

    def test_cancelacion_post_motivo_y_csrf(self):
        registro = inscribir(self.alumno.pk, self.grupo.pk)
        url = reverse('cancelarInscripcion', args=[registro.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        registro.refresh_from_db()
        self.assertEqual(registro.estado, 'activa')
        self.assertEqual(Client(enforce_csrf_checks=True).post(url, {'motivo': 'Cambio'}).status_code, 403)
        response = self.client.post(url, {'motivo': ''})
        self.assertIn('motivo', response.context['form'].errors)
        self.assertRedirects(self.client.post(url, {'motivo': 'Cambio'}), reverse('detalleAlumno', args=[self.alumno.pk]))
        registro.refresh_from_db()
        self.assertEqual(registro.estado, 'cancelada')
        self.assertIsNotNone(registro.fecha_cancelacion)
        self.assertEqual(self.client.post(url, {'motivo': 'Otra vez'}).status_code, 302)
        self.assertEqual(registro.movimientos.filter(accion='cancelacion').count(), 1)

    def test_rollback_si_falla_historial(self):
        with patch('inscripcion.services.MovimientoInscripcion.objects.create', side_effect=RuntimeError('Fallo de escritura')):
            with self.assertRaises(RuntimeError):
                inscribir(self.alumno.pk, self.grupo.pk)
        self.assertFalse(Inscripcion.objects.exists())

    def test_historial_protege_alumno_y_grupo(self):
        inscribir(self.alumno.pk, self.grupo.pk)
        response = self.client.post(reverse('eliminarAlumnos', args=[self.alumno.pk]))
        self.assertContains(response, 'historial de inscripciones')
        response = self.client.post(reverse('eliminarGrupos', args=[self.grupo.pk]))
        self.assertContains(response, 'registros relacionados')
        self.assertTrue(Alumno.objects.filter(pk=self.alumno.pk).exists())
        self.assertTrue(Grupo.objects.filter(pk=self.grupo.pk).exists())

    def test_no_cambiar_plan_o_baja_con_inscripciones_activas(self):
        registro = inscribir(self.alumno.pk, self.grupo.pk)
        for cambios, campo in [({'plan': self.otro_plan.pk}, 'plan'), ({'estado': 'baja'}, 'estado')]:
            response = self.client.post(reverse('editarAlumnos', args=[self.alumno.pk]), self.alumno_data(matricula=self.alumno.matricula, **cambios))
            self.assertIn(campo, response.context['form'].errors)
        cancelar(registro.pk, 'Baja')
        response = self.client.post(reverse('editarAlumnos', args=[self.alumno.pk]), self.alumno_data(matricula=self.alumno.matricula, estado='baja'))
        self.assertEqual(response.status_code, 302)
        self.alumno.refresh_from_db()
        self.assertEqual(self.alumno.estado, 'baja')

    def test_grupos_filtrados_y_post_manipulado(self):
        self.alumno.plan = self.otro_plan
        self.alumno.save()
        response = self.client.get(reverse('inscribirAlumno', args=[self.alumno.pk]))
        self.assertEqual(response.context['form'].fields['grupo'].queryset.count(), 0)
        response = self.client.post(reverse('inscribirAlumno', args=[self.alumno.pk]), {'grupo': self.grupo.pk})
        self.assertIn('grupo', response.context['form'].errors)
        self.assertFalse(Inscripcion.objects.exists())

    def test_filtros_y_rutas(self):
        inscribir(self.alumno.pk, self.grupo.pk)
        response = self.client.get(reverse('listarAlumnos'), {'q': 'Ana Torres'})
        self.assertEqual(response.context['pagina'].paginator.count, 1)
        response = self.client.get(reverse('listarInscripciones'), {'q': '20260001', 'estado': 'activa', 'periodo': self.periodo.pk})
        self.assertEqual(response.context['pagina'].paginator.count, 1)
        for ruta in ['homeInscripcion', 'listarAlumnos', 'listarInscripciones', 'crearInscripcion']:
            self.assertEqual(self.client.get(reverse(ruta)).status_code, 200)
        self.assertRedirects(self.client.get(reverse('crearInscripcion'), {'alumno': self.alumno.pk}), reverse('inscribirAlumno', args=[self.alumno.pk]))
        self.assertEqual(self.client.get(reverse('detalleAlumno', args=[99999])).status_code, 404)
        self.assertEqual(self.client.put(reverse('crearAlumnos')).status_code, 405)

    def test_capacidad_y_catalogos_con_inscripciones(self):
        self.grupo.cupo = 3
        self.grupo.save()
        inscribir(self.alumno.pk, self.grupo.pk)
        inscribir(self.segundo.pk, self.grupo.pk)
        datos = {'clave': 'G1', 'nombre': 'Sistemas 1A', 'materia': self.materia.pk, 'docente': self.docente.pk, 'aula': self.aula.pk, 'periodo': self.periodo.pk, 'cupo': 1}
        form = GrupoForm(datos, instance=self.grupo)
        self.assertFalse(form.is_valid())
        self.assertIn('cupo', form.errors)
        nueva_materia = Materia.objects.create(clave='M2', nombre='Redes', plan=self.plan, semestre=2, creditos=5)
        form = GrupoForm({**datos, 'cupo': 3, 'materia': nueva_materia.pk}, instance=self.grupo)
        self.assertFalse(form.is_valid())
        self.assertIn('materia', form.errors)
        form = AulaForm({'clave': 'A1', 'nombre': 'Laboratorio', 'edificio': 'A', 'capacidad': 1}, instance=self.aula)
        self.assertFalse(form.is_valid())
        self.assertIn('capacidad', form.errors)
        form = MateriaForm({'clave': 'M1', 'nombre': 'Programación', 'plan': self.otro_plan.pk, 'semestre': 1, 'creditos': 5}, instance=self.materia)
        self.assertFalse(form.is_valid())
        self.assertIn('plan', form.errors)

    def test_selector_oculta_grupos_llenos_y_materias_ya_inscritas(self):
        inscripcion = inscribir(self.alumno.pk, self.grupo.pk)
        for alumno in [self.alumno, self.segundo]:
            response = self.client.get(reverse('inscribirAlumno', args=[alumno.pk]))
            self.assertEqual(response.context['form'].fields['grupo'].queryset.count(), 0)
        cancelar(inscripcion.pk, 'Liberar lugar')
        response = self.client.get(reverse('inscribirAlumno', args=[self.segundo.pk]))
        self.assertEqual(response.context['form'].fields['grupo'].queryset.count(), 1)
