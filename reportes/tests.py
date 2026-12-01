import csv
from decimal import Decimal
from io import StringIO
from usuarios.testing import TestCaseAutenticado as TestCase
from django.urls import reverse
from django.utils import timezone
from horarios.testing import contexto
from inscripcion.services import inscribir
from inscripcion.models import Alumno
from calificaciones.services import guardar_calificacion
from asistencia.services import guardar_lista
from .services import celda_csv


class ReportesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        contexto(cls)
        cls.inscripcion=inscribir(cls.alumno1.pk,cls.grupo1.pk)
        guardar_calificacion(cls.inscripcion.pk,{'parcial_1':Decimal('0'),'parcial_2':Decimal('80'),'parcial_3':None,'observaciones':''},0)
        guardar_lista(cls.grupo1,timezone.localdate(),[{'inscripcion':cls.inscripcion.pk,'estado':'retardo','observacion':'Llegó diez minutos tarde.'}],0)

    def descargar(self,**filtros):
        response=self.client.get(reverse('homeReportes'),{'formato':'csv',**filtros})
        self.assertEqual(response.status_code,200)
        contenido=b''.join(response.streaming_content).decode('utf-8-sig')
        return list(csv.reader(StringIO(contenido))),response

    def test_previsualizacion_de_los_cuatro_reportes(self):
        for tipo in ['alumnos','inscripciones','calificaciones','asistencia']:
            with self.subTest(tipo=tipo):
                response=self.client.get(reverse('homeReportes'),{'tipo':tipo})
                self.assertEqual(response.status_code,200)
                self.assertTrue(response.context['valido'])
                self.assertContains(response,'Descargar CSV')
                self.assertGreater(response.context['pagina'].paginator.count,0)

    def test_csv_utf8_y_columnas_de_calificaciones(self):
        filas,response=self.descargar(tipo='calificaciones',grupo=self.grupo1.pk)
        self.assertIn('attachment;',response['Content-Disposition'])
        self.assertIn('text/csv',response['Content-Type'])
        self.assertEqual(filas[1][0],'AL1')
        self.assertEqual(filas[1][6],'0.00')
        self.assertEqual(filas[1][8],'')
        self.assertEqual(filas[1][9],'')
        self.assertEqual(filas[1][10],'Pendiente')

    def test_filtros_de_grupo_y_asistencia_por_fecha(self):
        filas,_=self.descargar(tipo='inscripciones',grupo=self.grupo2.pk)
        self.assertEqual(len(filas),1)
        fecha=timezone.localdate().isoformat()
        filas,_=self.descargar(tipo='asistencia',grupo=self.grupo1.pk,periodo=self.periodo.pk,desde=fecha,hasta=fecha)
        self.assertEqual(len(filas),2)
        self.assertEqual(filas[1][6],'Retardo')
        self.assertEqual(filas[1][7],'Llegó diez minutos tarde.')
        self.assertEqual(filas[1][8],'Activa')

    def test_filtros_invalidos_no_generan_archivo(self):
        for filtros in [{'tipo':'inventado'},{'tipo':'asistencia','desde':'2026-02-10','hasta':'2026-02-01'},{'tipo':'alumnos','grupo':99999}]:
            response=self.client.get(reverse('homeReportes'),{'formato':'csv',**filtros})
            self.assertEqual(response.status_code,400)
            self.assertNotIn('Content-Disposition',response)

    def test_no_exportar_formulas_de_textos_ingresados(self):
        for texto in ['=1+1','+SUM(1,2)','-1+2','@SUM(A1)','  =HYPERLINK("x")','\t=1']:
            self.assertTrue(celda_csv(texto).startswith("'"))
        self.assertEqual(celda_csv('Ana Pérez'),'Ana Pérez')
        Alumno.objects.filter(pk=self.alumno1.pk).update(nombre='=1+1',apellidos='Pérez, "Ejemplo"',telefono='+525512345678')
        filas,_=self.descargar(tipo='alumnos')
        fila=next(fila for fila in filas[1:] if fila[0]=='AL1')
        self.assertEqual(fila[1],"'=1+1")
        self.assertEqual(fila[2],'Pérez, "Ejemplo"')
        self.assertEqual(fila[8],"'+525512345678")

    def test_descarga_incluye_mas_de_una_pagina(self):
        Alumno.objects.bulk_create([Alumno(matricula=f'EX{i}',nombre='Ejemplo',apellidos=f'Alumno {i}',plan=self.plan,semestre=1) for i in range(35)])
        page=self.client.get(reverse('homeReportes'),{'tipo':'alumnos'})
        self.assertEqual(len(page.context['pagina']),30)
        filas,_=self.descargar(tipo='alumnos')
        self.assertEqual(len(filas),38)  # 37 students plus the header.
        self.assertEqual(page.context['pagina'].paginator.count,37)
