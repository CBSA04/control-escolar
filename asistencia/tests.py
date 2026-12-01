from datetime import datetime, time, timedelta
from decimal import Decimal
from unittest.mock import patch
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client
from usuarios.testing import TestCaseAutenticado as TestCase
from django.urls import reverse
from django.utils import timezone
from horarios.testing import contexto
from horarios.models import Horario
from horarios.services import guardar_horario
from inscripcion.models import Inscripcion, MovimientoInscripcion
from inscripcion.services import inscribir, cancelar
from .models import JornadaAsistencia, RegistroAsistencia
from .services import guardar_lista, lista_inscritos, resumen


class AsistenciaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        contexto(cls)
        cls.fecha = timezone.localdate()
        cls.inscripcion1 = inscribir(cls.alumno1.pk, cls.grupo1.pk)
        cls.inscripcion2 = inscribir(cls.alumno2.pk, cls.grupo1.pk)

    def lineas(self, estado1='presente', estado2='pendiente'):
        return [{'inscripcion':self.inscripcion1.pk,'estado':estado1,'observacion':''},{'inscripcion':self.inscripcion2.pk,'estado':estado2,'observacion':''}]

    def post_data(self, version=0, estado1='presente', estado2='pendiente', **extra):
        return {'version':version,'observaciones':'Clase de programación','motivo':'','alumnos-TOTAL_FORMS':'2','alumnos-INITIAL_FORMS':'2','alumnos-MIN_NUM_FORMS':'0','alumnos-MAX_NUM_FORMS':'1000','alumnos-0-inscripcion':self.inscripcion1.pk,'alumnos-0-estado':estado1,'alumnos-0-observacion':'','alumnos-1-inscripcion':self.inscripcion2.pk,'alumnos-1-estado':estado2,'alumnos-1-observacion':'',**extra}

    def test_captura_y_consulta_del_alumno(self):
        url = reverse('capturarAsistencia', args=[self.grupo1.pk])
        self.assertEqual(self.client.get(url).status_code,200)
        response = self.client.post(url,self.post_data())
        jornada = JornadaAsistencia.objects.get()
        self.assertRedirects(response,reverse('detalleAsistencia',args=[jornada.pk]))
        self.assertEqual(jornada.registros.count(),2)
        self.assertEqual(jornada.registros.filter(estado='pendiente').count(),1)
        self.assertEqual(jornada.cambios.count(),1)
        self.assertContains(self.client.get(reverse('asistenciaAlumno',args=[self.alumno1.pk])),'100,00%')

    def test_no_guardar_formulario_en_get(self):
        self.client.get(reverse('capturarAsistencia',args=[self.grupo1.pk]))
        self.assertFalse(JornadaAsistencia.objects.exists())
        self.assertFalse(RegistroAsistencia.objects.exists())

    def test_justificacion_obligatoria_y_guardado_atomico(self):
        lineas = self.lineas('presente','justificada')
        with self.assertRaises(ValidationError): guardar_lista(self.grupo1,self.fecha,lineas,0)
        self.assertFalse(JornadaAsistencia.objects.exists())
        lineas[1]['observacion']='Actividad escolar autorizada.'
        jornada = guardar_lista(self.grupo1,self.fecha,lineas,0)
        self.assertEqual(jornada.registros.get(inscripcion=self.inscripcion2).estado,'justificada')

    def test_correccion_requiere_motivo_y_conserva_version(self):
        jornada = guardar_lista(self.grupo1,self.fecha,self.lineas(),0)
        with self.assertRaisesMessage(ValidationError,'motivo'):
            guardar_lista(self.grupo1,self.fecha,self.lineas('falta','presente'),1)
        guardar_lista(self.grupo1,self.fecha,self.lineas('falta','presente'),1,motivo='Verificación con el docente')
        self.assertEqual(jornada.cambios.count(),2)
        self.assertEqual(jornada.cambios.get(version=1).datos['registros'][0]['estado'],'presente')
        self.assertEqual(jornada.cambios.get(version=2).datos['registros'][0]['estado'],'falta')
        self.assertContains(self.client.get(reverse('detalleAsistencia',args=[jornada.pk])),'Verificación con el docente')

    def test_version_obsoleta_y_guardado_sin_cambios(self):
        jornada = guardar_lista(self.grupo1,self.fecha,self.lineas(),0)
        guardar_lista(self.grupo1,self.fecha,self.lineas(),1)
        self.assertEqual(jornada.cambios.count(),1)
        with self.assertRaisesMessage(ValidationError,'Otra ventana'):
            guardar_lista(self.grupo1,self.fecha,self.lineas('falta'),0,motivo='Edición anterior')
        self.assertEqual(jornada.registros.get(inscripcion=self.inscripcion1).estado,'presente')

    def test_lista_manipulada_duplicada_o_incompleta(self):
        otro = inscribir(self.alumno1.pk,self.grupo2.pk)
        casos = [self.lineas()[:1],self.lineas()+[self.lineas()[0]],[{'inscripcion':otro.pk,'estado':'presente'},self.lineas()[1]],[{}]]
        for filas in casos:
            with self.subTest(filas=filas),self.assertRaises(ValidationError):
                guardar_lista(self.grupo1,self.fecha,filas,0)
        self.assertFalse(JornadaAsistencia.objects.exists())

    def test_alumno_que_se_inscribe_despues_obliga_a_recargar(self):
        filas = self.lineas()
        from inscripcion.models import Alumno
        nuevo = Alumno.objects.create(matricula='AL3',nombre='Elena',apellidos='Ruiz',plan=self.plan,semestre=1)
        inscribir(nuevo.pk,self.grupo1.pk)
        with self.assertRaisesMessage(ValidationError,'lista de alumnos cambió'):
            guardar_lista(self.grupo1,self.fecha,filas,0)
        self.assertFalse(JornadaAsistencia.objects.exists())

    def test_fechas_futuras_fuera_de_periodo_y_dia_sin_clase(self):
        for fecha in [self.fecha+timedelta(days=1),self.periodo.fecha_inicio-timedelta(days=1)]:
            with self.assertRaises(ValidationError): guardar_lista(self.grupo1,fecha,self.lineas(),0)
        otro_dia = self.fecha.isoweekday()%7+1
        guardar_horario(Horario(grupo=self.grupo1,dia=otro_dia,hora_inicio=time(10),hora_fin=time(11)))
        with self.assertRaisesMessage(ValidationError,'no tiene clase'):
            guardar_lista(self.grupo1,self.fecha,self.lineas(),0)
        response = self.client.get(reverse('capturarAsistencia',args=[self.grupo1.pk]),{'fecha':'fecha-invalida'})
        self.assertEqual(response.status_code,400)

    def test_lista_historica_usa_movimientos_y_no_estado_actual(self):
        pasada = self.fecha-timedelta(days=5)
        antes = timezone.make_aware(datetime.combine(pasada-timedelta(days=2),time(8)))
        Inscripcion.objects.filter(pk=self.inscripcion1.pk).update(fecha_inscripcion=antes)
        MovimientoInscripcion.objects.filter(inscripcion=self.inscripcion1).update(fecha=antes)
        cancelar(self.inscripcion1.pk,'Baja actual')
        ids = {r.pk for r in lista_inscritos(self.grupo1,pasada)}
        self.assertEqual(ids,{self.inscripcion1.pk})
        jornada = guardar_lista(self.grupo1,pasada,[{'inscripcion':self.inscripcion1.pk,'estado':'presente','observacion':''}],0)
        self.assertEqual(jornada.registros.count(),1)
        self.assertFalse(lista_inscritos(self.grupo1,pasada-timedelta(days=10)))

    def test_cancelacion_no_borra_asistencia_guardada(self):
        jornada = guardar_lista(self.grupo1,self.fecha,self.lineas(),0)
        cancelar(self.inscripcion1.pk,'Baja')
        self.assertIn(self.inscripcion1.pk,{r.pk for r in lista_inscritos(self.grupo1,self.fecha,jornada)})
        self.assertEqual(jornada.registros.count(),2)
        self.assertContains(self.client.get(reverse('asistenciaAlumno',args=[self.alumno1.pk])),'Presente')

    def test_resumen_no_confunde_pendiente_cero_y_justificada(self):
        class R:
            def __init__(self,estado): self.estado=estado
        datos = resumen([R('presente'),R('retardo'),R('falta'),R('justificada'),R('pendiente')])
        self.assertEqual(datos['porcentaje'],Decimal('50.00'))
        self.assertEqual(datos['capturados'],4)
        self.assertEqual(datos['pendiente'],1)
        self.assertEqual(resumen([R('falta')])['porcentaje'],Decimal('0.00'))
        self.assertIsNone(resumen([R('pendiente')])['porcentaje'])

    def test_restricciones_de_base_y_periodo_historico(self):
        from catalogos.forms import PeriodoForm
        jornada = guardar_lista(self.grupo1,self.fecha,self.lineas(),0)
        with self.assertRaises(IntegrityError),transaction.atomic():
            JornadaAsistencia.objects.create(grupo=self.grupo1,fecha=self.fecha)
        with self.assertRaises(IntegrityError),transaction.atomic():
            RegistroAsistencia.objects.create(jornada=jornada,inscripcion=self.inscripcion1,estado='presente')
        form=PeriodoForm({'clave':'ACT','nombre':'Periodo actual','fecha_inicio':self.periodo.fecha_inicio,'fecha_fin':self.fecha-timedelta(days=1),'activo':True},instance=self.periodo)
        self.assertFalse(form.is_valid())
        self.assertIn('jornadas de asistencia',str(form.non_field_errors()))

    def test_rollback_si_falla_historial(self):
        with patch('asistencia.services.CambioAsistencia.objects.create',side_effect=RuntimeError('Fallo de escritura')):
            with self.assertRaises(RuntimeError): guardar_lista(self.grupo1,self.fecha,self.lineas(),0)
        self.assertFalse(JornadaAsistencia.objects.exists())
        self.assertFalse(RegistroAsistencia.objects.exists())

    def test_formset_invalido_tampering_y_csrf(self):
        url=reverse('capturarAsistencia',args=[self.grupo1.pk])
        self.assertEqual(Client(enforce_csrf_checks=True).post(url,self.post_data()).status_code,403)
        response=self.client.post(url,self.post_data(estado2='justificada'))
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.context['formset'].forms[1].errors)
        response=self.client.post(url,{'version':0})
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.context['formset'].non_form_errors())
        response=self.client.post(url,self.post_data(**{'alumnos-TOTAL_FORMS':'0'}))
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.context['form'].non_field_errors())
        self.assertFalse(JornadaAsistencia.objects.exists())
        self.assertEqual(self.client.get(reverse('detalleAsistencia',args=[99999])).status_code,404)

    def test_lista_guardada_avisa_si_hay_un_alumno_nuevo(self):
        guardar_lista(self.grupo1,self.fecha,self.lineas(),0)
        from inscripcion.models import Alumno
        nuevo=Alumno.objects.create(matricula='AL3',nombre='Elena',apellidos='Ruiz',plan=self.plan,semestre=1)
        inscribir(nuevo.pk,self.grupo1.pk)
        page=self.client.get(reverse('homeAsistencia'),{'fecha':self.fecha.isoformat()})
        grupo=next(g for g in page.context['pagina'] if g.pk==self.grupo1.pk)
        self.assertEqual(grupo.nuevos_sin_capturar,1)
        self.assertContains(page,'Lista por actualizar')
