from datetime import time,timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.urls import reverse
from usuarios.testing import TestCaseAutenticado as TestCase
from usuarios.models import Perfil,EventoAuditoria
from horarios.testing import contexto
from horarios.models import Horario
from horarios.services import guardar_horario
from inscripcion.services import inscribir,cancelar
from calificaciones.services import guardar_calificacion
from calificaciones.models import Calificacion
from asistencia.services import guardar_lista
from .models import AutorizacionCorreccion
from .services import cerrar_periodo,reabrir_periodo


class CierreTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        contexto(cls)
        cls.insc=inscribir(cls.alumno1.pk,cls.grupo1.pk)
        cls.doc=get_user_model().objects.create_user('doc_correccion',password=None);Perfil.objects.create(usuario=cls.doc,rol='docente',docente=cls.docente1)

    def completar(self):
        guardar_calificacion(self.insc.pk,{'parcial_1':Decimal('80'),'parcial_2':Decimal('80'),'parcial_3':Decimal('80'),'observaciones':''},0)

    def test_no_cerrar_con_evaluaciones_incompletas(self):
        actor=get_user_model().objects.get(username='prueba_administrador')
        with self.assertRaisesMessage(ValidationError,'Resuelve'): cerrar_periodo(self.periodo.pk,actor,'Fin de semestre')
        self.periodo.refresh_from_db();self.assertFalse(self.periodo.cerrado)

    def test_cierre_bloquea_capturas_y_reapertura_habilita(self):
        self.completar();actor=get_user_model().objects.get(username='prueba_administrador')
        cerrar_periodo(self.periodo.pk,actor,'Cierre verificado')
        with self.assertRaisesMessage(ValidationError,'cerrado'): inscribir(self.alumno2.pk,self.grupo1.pk)
        with self.assertRaisesMessage(ValidationError,'cerrado'): cancelar(self.insc.pk,'Baja')
        with self.assertRaisesMessage(ValidationError,'cerrado'): guardar_horario(Horario(grupo=self.grupo1,dia=1,hora_inicio=time(10),hora_fin=time(11)))
        with self.assertRaisesMessage(ValidationError,'cerrado'): guardar_calificacion(self.insc.pk,{'parcial_1':Decimal('90'),'parcial_2':Decimal('80'),'parcial_3':Decimal('80'),'observaciones':''},1,'Corrección')
        reabrir_periodo(self.periodo.pk,actor,'Ajuste autorizado')
        inscribir(self.alumno2.pk,self.grupo1.pk)

    def test_autorizacion_una_sola_correccion_y_auditoria(self):
        self.completar();actor=get_user_model().objects.get(username='prueba_administrador')
        cerrar_periodo(self.periodo.pk,actor,'Cierre')
        permiso=AutorizacionCorreccion.objects.create(periodo=self.periodo,tipo='calificacion',objeto_id=self.insc.pk,autorizado=self.doc,otorgada_por=actor,motivo='Revisión',vence=timezone.now()+timedelta(hours=1))
        self.client.force_login(self.doc)
        payload={'parcial_1':'90','parcial_2':'80','parcial_3':'80','observaciones':'','version_esperada':1,'motivo':'Revisión del examen'}
        response=self.client.post(reverse('capturarCalificacion',args=[self.insc.pk]),payload)
        self.assertEqual(response.status_code,302)
        permiso.refresh_from_db();self.assertIsNotNone(permiso.usada)
        self.assertEqual(Calificacion.objects.get().parcial_1,Decimal('90'))
        response=self.client.post(reverse('capturarCalificacion',args=[self.insc.pk]),{**payload,'version_esperada':2,'parcial_1':'95'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(Calificacion.objects.get().parcial_1,Decimal('90'))
        self.assertTrue(EventoAuditoria.objects.filter(actor='doc_correccion',modelo='calificaciones.calificacion',accion='actualizar').exists())

    def test_autorizacion_vencida_no_habilita_cambios(self):
        self.completar();actor=get_user_model().objects.get(username='prueba_administrador')
        cerrar_periodo(self.periodo.pk,actor,'Cierre')
        AutorizacionCorreccion.objects.create(periodo=self.periodo,tipo='calificacion',objeto_id=self.insc.pk,autorizado=self.doc,otorgada_por=actor,motivo='Vencida',vence=timezone.now()-timedelta(minutes=1))
        self.client.force_login(self.doc)
        response=self.client.post(reverse('capturarCalificacion',args=[self.insc.pk]),{'parcial_1':'99','parcial_2':'80','parcial_3':'80','version_esperada':1,'motivo':'Cambio'})
        self.assertEqual(response.status_code,200);self.assertEqual(Calificacion.objects.get().parcial_1,Decimal('80'))

    def test_panel_muestra_pendientes_y_cierre_con_confirmacion(self):
        page=self.client.get(reverse('homePendientes'));self.assertEqual(page.context['total_notas'],1)
        self.completar()
        response=self.client.post(reverse('cerrarPeriodo',args=[self.periodo.pk]),{'motivo':'Fin','confirmar':'on'})
        self.assertEqual(response.status_code,302)
        self.periodo.refresh_from_db();self.assertTrue(self.periodo.cerrado)
        self.assertEqual(self.client.get(reverse('reabrirPeriodo',args=[self.periodo.pk])).status_code,200)

    def test_filtro_periodo_no_incluye_pendientes_de_otro(self):
        from catalogos.models import Periodo
        otro=Periodo.objects.create(clave='OTRO-TEST',nombre='Otro periodo',fecha_inicio=self.periodo.fecha_inicio,fecha_fin=self.periodo.fecha_fin)
        page=self.client.get(reverse('homePendientes'),{'periodo':otro.pk})
        self.assertEqual(page.status_code,200)
        self.assertEqual(page.context['total_notas'],0)
        self.assertEqual(self.client.get(reverse('homePendientes'),{'periodo':self.periodo.pk}).context['total_notas'],1)
