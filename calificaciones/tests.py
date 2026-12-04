from decimal import Decimal
from unittest.mock import patch
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client, override_settings
from usuarios.testing import TestCaseAutenticado as TestCase
from django.urls import reverse
from catalogos.models import Carrera, Plan, Materia, Docente, Aula, Periodo, Grupo
from inscripcion.models import Alumno, Inscripcion
from inscripcion.services import inscribir, cancelar
from .models import Calificacion, CambioCalificacion
from .services import guardar_calificacion


class CalificacionesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        carrera = Carrera.objects.create(clave='ISC', nombre='Sistemas', duracion=9)
        plan = Plan.objects.create(clave='P1', nombre='Plan 2026', carrera=carrera)
        cls.materia = Materia.objects.create(clave='M1', nombre='Programación', plan=plan, semestre=1, creditos=5)
        docente = Docente.objects.create(clave='D1', nombre='Docente', correo='doc@example.com', especialidad='Software')
        aula = Aula.objects.create(clave='A1', nombre='Laboratorio', edificio='A', capacidad=30)
        cls.periodo = Periodo.objects.create(clave='2026B', nombre='Agosto-diciembre', fecha_inicio='2026-08-01', fecha_fin='2026-12-20')
        cls.grupo = Grupo.objects.create(clave='G1', nombre='Sistemas 1A', materia=cls.materia, docente=docente, aula=aula, periodo=cls.periodo, cupo=25)
        cls.alumno = Alumno.objects.create(matricula='20260001', nombre='Ana', apellidos='Torres', plan=plan, semestre=1)
        cls.registro = inscribir(cls.alumno.pk, cls.grupo.pk)

    def datos(self, **cambios):
        return {'parcial_1': Decimal('80'), 'parcial_2': Decimal('90'), 'parcial_3': Decimal('100'), 'observaciones': '', **cambios}

    def test_promedio_y_captura_por_interfaz(self):
        url = reverse('capturarCalificacion', args=[self.registro.pk])
        response = self.client.get(url)
        self.assertContains(response, 'name="version_esperada"')
        response = self.client.post(url, {**self.datos(), 'version_esperada': 0})
        self.assertRedirects(response, reverse('historialAcademico', args=[self.alumno.pk]))
        nota = Calificacion.objects.get(inscripcion=self.registro)
        self.assertEqual(nota.promedio, Decimal('90.00'))
        self.assertEqual(nota.situacion, 'Aprobada')
        self.assertEqual(nota.cambios.get().datos['parcial_1'], '80')

    def test_cero_y_pendientes_son_diferentes(self):
        nota = guardar_calificacion(self.registro.pk, self.datos(parcial_1=Decimal('0'), parcial_2=None, parcial_3=None), 0)
        self.assertIsNone(nota.promedio)
        self.assertEqual(nota.situacion, 'Pendiente')
        page = self.client.get(reverse('historialAcademico', args=[self.alumno.pk]))
        self.assertEqual(page.context['pendientes'], 1)
        self.assertIsNone(page.context['promedio'])
        self.assertContains(page, '0,00')
        nota = guardar_calificacion(self.registro.pk, self.datos(parcial_1=Decimal('0'), parcial_2=Decimal('0'), parcial_3=Decimal('0')), 1, 'Evaluación completa')
        self.assertEqual(nota.promedio, Decimal('0.00'))
        self.assertEqual(nota.situacion, 'No aprobada')

    def test_limites_y_redondeo(self):
        nota = guardar_calificacion(self.registro.pk, self.datos(parcial_1=Decimal('69.99'), parcial_2=Decimal('70'), parcial_3=Decimal('70')), 0)
        self.assertEqual(nota.promedio, Decimal('70.00'))
        self.assertEqual(nota.situacion, 'Aprobada')
        for campo, valor in [('parcial_1', Decimal('-1')), ('parcial_2', Decimal('100.01')), ('parcial_3', Decimal('12.345'))]:
            with self.assertRaises(ValidationError):
                guardar_calificacion(self.registro.pk, self.datos(**{campo: valor}), 1, 'Corrección')
        nota.refresh_from_db()
        self.assertEqual(nota.version, 1)

    def test_base_datos_rechaza_rango_invalido(self):
        for valor in [Decimal('-1'), Decimal('101')]:
            with self.assertRaises(IntegrityError), transaction.atomic():
                Calificacion.objects.create(inscripcion=self.registro, parcial_1=valor)

    def test_modificacion_requiere_motivo_y_conserva_historial(self):
        nota = guardar_calificacion(self.registro.pk, self.datos(), 0)
        with self.assertRaisesMessage(ValidationError, 'motivo'):
            guardar_calificacion(self.registro.pk, self.datos(parcial_1=Decimal('95')), 1)
        nota = guardar_calificacion(self.registro.pk, self.datos(parcial_1=Decimal('95')), 1, 'Revisión del examen')
        self.assertEqual(nota.version, 2)
        self.assertEqual(nota.cambios.count(), 2)
        self.assertEqual(nota.cambios.get(version=1).datos['parcial_1'], '80')
        self.assertEqual(nota.cambios.get(version=2).datos['parcial_1'], '95')
        page = self.client.get(reverse('historialCambios', args=[self.registro.pk]))
        self.assertContains(page, 'Revisión del examen')

    def test_version_obsoleta_no_sobrescribe(self):
        guardar_calificacion(self.registro.pk, self.datos(), 0)
        with self.assertRaisesMessage(ValidationError, 'Otra persona'):
            guardar_calificacion(self.registro.pk, self.datos(parcial_1=Decimal('20')), 0, 'Edición antigua')
        self.assertEqual(Calificacion.objects.get().parcial_1, Decimal('80'))
        self.assertEqual(CambioCalificacion.objects.count(), 1)

    def test_sin_cambios_no_crea_version(self):
        guardar_calificacion(self.registro.pk, self.datos(), 0)
        nota = guardar_calificacion(self.registro.pk, self.datos(), 1)
        self.assertEqual(nota.version, 1)
        self.assertEqual(nota.cambios.count(), 1)

    def test_cancelacion_conserva_notas_y_excluye_promedio(self):
        guardar_calificacion(self.registro.pk, self.datos(), 0)
        cancelar(self.registro.pk, 'Baja del grupo')
        with self.assertRaisesMessage(ValidationError, 'cancelada'):
            guardar_calificacion(self.registro.pk, self.datos(parcial_1=Decimal('10')), 1, 'Cambio')
        page = self.client.get(reverse('historialAcademico', args=[self.alumno.pk]))
        self.assertIsNone(page.context['promedio'])
        self.assertEqual(page.context['aprobadas'], 0)
        self.assertContains(page, 'Inscripción cancelada')
        self.assertEqual(Calificacion.objects.get().promedio, Decimal('90.00'))
        self.assertRedirects(self.client.get(reverse('capturarCalificacion', args=[self.registro.pk])), reverse('historialAcademico', args=[self.alumno.pk]))

    def test_formulario_invalido_no_modifica_registro(self):
        url = reverse('capturarCalificacion', args=[self.registro.pk])
        response = self.client.post(url, {'parcial_1': '', 'parcial_2': '', 'parcial_3': '', 'version_esperada': 0})
        self.assertTrue(response.context['form'].non_field_errors())
        self.assertFalse(Calificacion.objects.exists())
        guardar_calificacion(self.registro.pk, self.datos(), 0)
        response = self.client.post(url, {**self.datos(parcial_1=Decimal('99')), 'version_esperada': 1})
        self.assertIn('motivo', response.context['form'].errors)
        self.assertEqual(Calificacion.objects.get().parcial_1, Decimal('80'))

    def test_transaccion_revierte_si_falla_el_historial(self):
        with patch('calificaciones.services.CambioCalificacion.objects.create', side_effect=RuntimeError('Fallo de escritura')):
            with self.assertRaises(RuntimeError):
                guardar_calificacion(self.registro.pk, self.datos(), 0)
        self.assertFalse(Calificacion.objects.exists())

    @override_settings(CALIFICACION_MINIMA_APROBATORIA=80)
    def test_criterio_aprobatorio_configurable(self):
        nota = guardar_calificacion(self.registro.pk, self.datos(parcial_1=Decimal('75'), parcial_2=Decimal('75'), parcial_3=Decimal('75')), 0)
        self.assertEqual(nota.situacion, 'No aprobada')

    def test_filtros_rutas_y_csrf(self):
        guardar_calificacion(self.registro.pk, self.datos(), 0)
        for ruta in ['homeCalificaciones', 'homeCatalogos', 'homeInscripcion', 'homeTutoria', 'home']:
            page = self.client.get(reverse(ruta))
            self.assertEqual(page.status_code, 200)
            self.assertContains(page, 'css/tema.css')
        page = self.client.get(reverse('homeCalificaciones'), {'q': 'Ana Torres', 'grupo': self.grupo.pk, 'periodo': self.periodo.pk})
        self.assertEqual(page.context['pagina'].paginator.count, 1)
        self.assertContains(page, 'aria-current="page"')
        page = self.client.get(reverse('historialAcademico', args=[self.alumno.pk]), {'periodo': self.periodo.pk})
        self.assertEqual(page.context['promedio'], Decimal('90.00'))
        self.assertEqual(self.client.get(reverse('capturarCalificacion', args=[99999])).status_code, 404)
        self.assertEqual(Client(enforce_csrf_checks=True).post(reverse('capturarCalificacion', args=[self.registro.pk]), {}).status_code, 403)

    def test_promedio_del_historial_excluye_pendientes_y_canceladas(self):
        guardar_calificacion(self.registro.pk, self.datos(parcial_1=Decimal('60'), parcial_2=Decimal('60'), parcial_3=Decimal('60')), 0)
        for indice, valor, cancelada in [(2, Decimal('90'), False), (3, None, False), (4, Decimal('0'), True)]:
            materia = Materia.objects.create(clave=f'M{indice}', nombre=f'Materia {indice}', plan=self.materia.plan, semestre=1, creditos=5)
            grupo = Grupo.objects.create(clave=f'G{indice}', nombre=f'Grupo {indice}', materia=materia, docente=self.grupo.docente, aula=self.grupo.aula, periodo=self.periodo, cupo=25)
            registro = inscribir(self.alumno.pk, grupo.pk)
            guardar_calificacion(registro.pk, self.datos(parcial_1=valor if valor is not None else Decimal('80'), parcial_2=valor, parcial_3=valor), 0)
            if cancelada:
                cancelar(registro.pk, 'Baja del grupo')
        page = self.client.get(reverse('historialAcademico', args=[self.alumno.pk]))
        self.assertEqual(page.context['promedio'], Decimal('75.00'))
        self.assertEqual(page.context['aprobadas'], 1)
        self.assertEqual(page.context['no_aprobadas'], 1)
        self.assertEqual(page.context['pendientes'], 1)

    def test_resumen_evaluaciones_aprobadas(self):
        guardar_calificacion(
            self.registro.pk,
            self.datos(),
            0
        )

        response = self.client.get(
            reverse('homeCalificaciones'),
            {'grupo': self.grupo.pk}
        )

        self.assertEqual(response.status_code, 200)

        resumen = response.context['resumen']

        self.assertEqual(resumen['total'], 1)
        self.assertEqual(resumen['completas'], 1)
        self.assertEqual(resumen['aprobadas'], 1)
        self.assertEqual(resumen['incompletas'], 0)
        self.assertEqual(resumen['no_aprobadas'], 0)
        self.assertEqual(resumen['porcentaje_aprobacion'], 100)

    def test_resumen_evaluaciones_pendientes(self):
        guardar_calificacion(
            self.registro.pk,
            self.datos(
                parcial_1=Decimal('0'),
                parcial_2=None,
                parcial_3=None
            ),
            0
        )

        response = self.client.get(
            reverse('homeCalificaciones')
        )

        resumen = response.context['resumen']

        self.assertEqual(resumen['completas'], 0)
        self.assertEqual(resumen['incompletas'], 1)

    def test_resumen_evaluaciones_con_cero(self):
        guardar_calificacion(
            self.registro.pk,
            self.datos(
                parcial_1=Decimal('0'),
                parcial_2=Decimal('0'),
                parcial_3=Decimal('0')
            ),
            0
        )

        response = self.client.get(
            reverse('homeCalificaciones')
        )

        resumen = response.context['resumen']

        self.assertEqual(resumen['completas'], 1)
        self.assertEqual(resumen['incompletas'], 0)
        self.assertEqual(resumen['no_aprobadas'], 1)

    def test_resumen_excluye_canceladas(self):
        guardar_calificacion(
            self.registro.pk,
            self.datos(),
            0
        )

        cancelar(
            self.registro.pk,
            'Baja del grupo'
        )

        response = self.client.get(
            reverse('homeCalificaciones'),
            {'estado': ''}
        )

        resumen = response.context['resumen']

        self.assertEqual(resumen['total'], 0)
        self.assertEqual(resumen['completas'], 0)
        self.assertEqual(resumen['aprobadas'], 0)
        self.assertEqual(resumen['canceladas'], 1)

    def test_resumen_por_grupo(self):
        guardar_calificacion(
            self.registro.pk,
            self.datos(),
            0
        )

        response = self.client.get(
            reverse('homeCalificaciones'),
            {'grupo': self.grupo.pk}
        )

        grupos = response.context['resumen_grupos']

        self.assertEqual(len(grupos), 1)
        self.assertEqual(grupos[0]['grupo'].pk, self.grupo.pk)
        self.assertEqual(grupos[0]['resumen']['aprobadas'], 1)
        self.assertContains(response, 'Resultados por grupo')