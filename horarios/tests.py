from datetime import time, timedelta
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client
from usuarios.testing import TestCaseAutenticado as TestCase
from django.urls import reverse
from catalogos.models import Periodo
from catalogos.forms import GrupoForm, PeriodoForm
from inscripcion.services import inscribir, cancelar
from .testing import contexto
from .models import Horario
from .services import guardar_horario


class HorariosTests(TestCase):
    @classmethod
    def setUpTestData(cls): contexto(cls)

    def bloque(self, grupo=None, inicio=time(10), fin=time(11), dia=1):
        return Horario(grupo=grupo or self.grupo1, dia=dia, hora_inicio=inicio, hora_fin=fin)

    def test_altas_ediciones_bajas_y_confirmacion(self):
        datos = {'grupo': self.grupo1.pk, 'dia': 1, 'hora_inicio': '10:00', 'hora_fin': '11:00'}
        self.assertEqual(self.client.get(reverse('crearHorario')).status_code, 200)
        self.assertRedirects(self.client.post(reverse('crearHorario'), datos), reverse('homeHorarios'))
        bloque = Horario.objects.get()
        self.assertRedirects(self.client.post(reverse('editarHorario', args=[bloque.pk]), {**datos, 'hora_fin': '11:30'}), reverse('homeHorarios'))
        bloque.refresh_from_db()
        self.assertEqual(bloque.hora_fin, time(11, 30))
        eliminar = reverse('eliminarHorario', args=[bloque.pk])
        self.assertEqual(self.client.get(eliminar).status_code, 200)
        self.assertTrue(Horario.objects.exists())
        self.assertEqual(Client(enforce_csrf_checks=True).post(eliminar).status_code, 403)
        self.assertRedirects(self.client.post(eliminar), reverse('homeHorarios'))
        self.assertFalse(Horario.objects.exists())

    def test_bloques_contiguos_y_dias_distintos(self):
        guardar_horario(self.bloque())
        guardar_horario(self.bloque(inicio=time(11), fin=time(12)))
        guardar_horario(self.bloque(dia=2))
        self.assertEqual(Horario.objects.count(), 3)
        with self.assertRaisesMessage(ValidationError, 'grupo ya tiene'):
            guardar_horario(self.bloque(inicio=time(10, 30), fin=time(11, 30)))

    def test_choque_de_aula(self):
        guardar_horario(self.bloque())
        self.grupo2.aula = self.aula1
        self.grupo2.save()
        with self.assertRaisesMessage(ValidationError, 'aula'):
            guardar_horario(self.bloque(self.grupo2))
        self.assertEqual(Horario.objects.count(), 1)

    def test_choque_de_docente(self):
        guardar_horario(self.bloque())
        self.grupo2.docente = self.docente1
        self.grupo2.save()
        with self.assertRaisesMessage(ValidationError, 'docente'):
            guardar_horario(self.bloque(self.grupo2))

    def test_recursos_distintos_permiten_mismo_horario(self):
        guardar_horario(self.bloque())
        guardar_horario(self.bloque(self.grupo2))
        self.assertEqual(Horario.objects.count(), 2)

    def test_periodos_que_coinciden_y_periodos_separados(self):
        guardar_horario(self.bloque())
        otro = Periodo.objects.create(clave='OTRO', nombre='Otro periodo', fecha_inicio=self.periodo.fecha_inicio+timedelta(days=1), fecha_fin=self.periodo.fecha_fin)
        self.grupo2.periodo, self.grupo2.aula = otro, self.aula1
        self.grupo2.save()
        with self.assertRaises(ValidationError): guardar_horario(self.bloque(self.grupo2))
        otro.fecha_inicio = self.periodo.fecha_fin + timedelta(days=1)
        otro.fecha_fin = otro.fecha_inicio + timedelta(days=60)
        otro.save()
        guardar_horario(self.bloque(self.grupo2))
        self.assertEqual(Horario.objects.count(), 2)

    def test_inscripcion_rechaza_cruce_y_cancelacion_libera(self):
        guardar_horario(self.bloque())
        guardar_horario(self.bloque(self.grupo2))
        primera = inscribir(self.alumno1.pk, self.grupo1.pk)
        with self.assertRaisesMessage(ValidationError, 'se cruza'):
            inscribir(self.alumno1.pk, self.grupo2.pk)
        cancelar(primera.pk, 'Cambio de grupo')
        inscribir(self.alumno1.pk, self.grupo2.pk)

    def test_cambiar_horario_rechaza_cruce_de_alumnos_inscritos(self):
        inscribir(self.alumno1.pk, self.grupo1.pk)
        inscribir(self.alumno1.pk, self.grupo2.pk)
        guardar_horario(self.bloque())
        with self.assertRaisesMessage(ValidationError, 'alumnos inscritos'):
            guardar_horario(self.bloque(self.grupo2))

    def test_reasignar_recurso_del_grupo_comprueba_horarios(self):
        guardar_horario(self.bloque())
        guardar_horario(self.bloque(self.grupo2))
        datos = {'clave': 'G2', 'nombre': 'Sistemas 1B', 'materia': self.materia2.pk, 'docente': self.docente2.pk, 'aula': self.aula1.pk, 'periodo': self.periodo.pk, 'cupo': 20}
        form = GrupoForm(datos, instance=self.grupo2)
        self.assertFalse(form.is_valid())
        self.assertIn('aula', str(form.non_field_errors()))
        response = self.client.post(reverse('editarGrupos', args=[self.grupo2.pk]), datos)
        self.assertEqual(response.status_code, 200)
        self.grupo2.refresh_from_db()
        self.assertEqual(self.grupo2.aula_id, self.aula2.pk)

    def test_extender_periodo_rechaza_cruce_nuevo(self):
        guardar_horario(self.bloque())
        otro = Periodo.objects.create(clave='FUT', nombre='Periodo futuro', fecha_inicio=self.periodo.fecha_fin+timedelta(days=1), fecha_fin=self.periodo.fecha_fin+timedelta(days=60))
        self.grupo2.periodo, self.grupo2.aula = otro, self.aula1
        self.grupo2.save()
        guardar_horario(self.bloque(self.grupo2))
        form = PeriodoForm({'clave': 'ACT', 'nombre': 'Periodo actual', 'fecha_inicio': self.periodo.fecha_inicio, 'fecha_fin': otro.fecha_fin, 'activo': True}, instance=self.periodo)
        self.assertFalse(form.is_valid())
        self.assertTrue(form.non_field_errors())

    def test_horas_invalidas_y_restricciones_de_base(self):
        with self.assertRaises(ValidationError): guardar_horario(self.bloque(inicio=time(11), fin=time(10)))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Horario.objects.create(grupo=self.grupo1, dia=1, hora_inicio=time(11), hora_fin=time(10))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Horario.objects.create(grupo=self.grupo1, dia=9, hora_inicio=time(10), hora_fin=time(11))

    def test_filtrar_horario_del_alumno_y_proteger_grupo(self):
        guardar_horario(self.bloque())
        guardar_horario(self.bloque(self.grupo2))
        inscribir(self.alumno1.pk, self.grupo1.pk)
        response = self.client.get(reverse('homeHorarios'), {'alumno': self.alumno1.pk, 'periodo': self.periodo.pk})
        self.assertEqual(response.context['pagina'].paginator.count, 1)
        self.assertContains(response, 'Programación')
        response = self.client.post(reverse('eliminarGrupos', args=[self.grupo1.pk]))
        self.assertContains(response, 'registros relacionados')
        self.assertEqual(self.client.get(reverse('editarHorario', args=[99999])).status_code, 404)

    def test_periodos_coincidentes_sin_clases_en_la_misma_fecha(self):
        self.periodo.fecha_inicio = self.lunes - timedelta(days=1)
        self.periodo.fecha_fin = self.lunes + timedelta(days=1)
        self.periodo.save()
        guardar_horario(self.bloque())
        otro = Periodo.objects.create(clave='CORTO', nombre='Periodo corto', fecha_inicio=self.lunes+timedelta(days=1), fecha_fin=self.lunes+timedelta(days=7))
        self.grupo2.periodo, self.grupo2.aula = otro, self.aula1
        self.grupo2.save()
        guardar_horario(self.bloque(self.grupo2))
        inscribir(self.alumno1.pk, self.grupo1.pk)
        inscribir(self.alumno1.pk, self.grupo2.pk)
        self.assertEqual(Horario.objects.count(), 2)

    def test_dia_fuera_de_un_periodo_corto(self):
        self.periodo.fecha_inicio = self.lunes + timedelta(days=1)
        self.periodo.fecha_fin = self.lunes + timedelta(days=2)
        self.periodo.save()
        with self.assertRaisesMessage(ValidationError, 'día elegido'):
            guardar_horario(self.bloque())

    def test_vista_semanal_varios_bloques(self):
        guardar_horario(self.bloque())

        guardar_horario(
            self.bloque(inicio=time(11), fin=time(12))
        )

        guardar_horario(self.bloque(dia=2))

        response = self.client.get(reverse('homeHorarios'))

        self.assertEqual(response.status_code, 200)

        semana = response.context['semana']

        self.assertEqual(len(semana), 7)
        self.assertEqual(len(semana[0]['bloques']), 2)
        self.assertEqual(len(semana[1]['bloques']), 1)

    def test_vista_semanal_sin_horarios(self):
        response = self.client.get(
            reverse('homeHorarios'),
            {'grupo': self.grupo1.pk}
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            'No hay horarios registrados'
        )

    def test_vista_semanal_filtro_grupo(self):
        guardar_horario(self.bloque())
        guardar_horario(self.bloque(self.grupo2))

        response = self.client.get(
            reverse('homeHorarios'),
            {'grupo': self.grupo1.pk}
        )

        semana = response.context['semana']

        self.assertEqual(len(semana[0]['bloques']), 1)

        self.assertEqual(
            semana[0]['bloques'][0].grupo_id,
            self.grupo1.pk
        )

    def test_vista_semanal_filtro_docente(self):
        guardar_horario(self.bloque())
        guardar_horario(self.bloque(self.grupo2))

        response = self.client.get(
            reverse('homeHorarios'),
            {'docente': self.docente1.pk}
        )

        semana = response.context['semana']

        self.assertEqual(len(semana[0]['bloques']), 1)

    def test_vista_semanal_filtro_alumno(self):
        guardar_horario(self.bloque())
        guardar_horario(self.bloque(self.grupo2))

        inscribir(self.alumno1.pk, self.grupo1.pk)

        response = self.client.get(
            reverse('homeHorarios'),
            {'alumno': self.alumno1.pk}
        )

        semana = response.context['semana']

        self.assertEqual(len(semana[0]['bloques']), 1)

        self.assertEqual(
            semana[0]['bloques'][0].grupo_id,
            self.grupo1.pk
        )
