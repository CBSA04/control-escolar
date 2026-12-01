from io import BytesIO
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.urls import reverse
from openpyxl import Workbook
from usuarios.testing import TestCaseAutenticado as TestCase
from django.contrib.auth import get_user_model
from horarios.testing import contexto
from catalogos.models import Carrera,Plan
from inscripcion.models import Alumno
from .services import preparar,aplicar,leer_archivo


class ImportacionTests(TestCase):
    @classmethod
    def setUpTestData(cls): contexto(cls)
    def archivo(self,texto,nombre='datos.csv'): return SimpleUploadedFile(nombre,texto.encode('utf-8-sig'),content_type='text/csv')
    def actor(self): return get_user_model().objects.get(username='prueba_administrador')

    def test_preview_no_crea_registros_y_confirmacion_atomica(self):
        lote=preparar('carreras',self.archivo('clave,nombre,duracion\nNUEVA,Nueva carrera,8\nOTRA,Otra carrera,9\n'),self.actor())
        self.assertFalse(lote.errores);self.assertFalse(Carrera.objects.filter(clave='NUEVA').exists())
        aplicar(lote.pk,self.actor());self.assertTrue(Carrera.objects.filter(clave='NUEVA').exists())
        with self.assertRaisesMessage(ValidationError,'ya fue aplicado'): aplicar(lote.pk,self.actor())
        self.assertEqual(Carrera.objects.filter(clave__in=['NUEVA','OTRA']).count(),2)

    def test_fila_invalida_y_duplicados_no_guardan_nada(self):
        for texto in ['clave,nombre,duracion\nNUEVA,Nueva,8\nMALA,Mala,0\n','clave,nombre,duracion\nNUEVA,Nueva,8\nnueva,Repetida,8\n']:
            lote=preparar('carreras',self.archivo(texto),self.actor());self.assertTrue(lote.errores)
            with self.assertRaises(ValidationError): aplicar(lote.pk,self.actor())
            self.assertFalse(Carrera.objects.filter(clave='NUEVA').exists())

    def test_relaciones_por_clave_y_errores_ambiguos(self):
        lote=preparar('alumnos',self.archivo('matricula,nombre,apellidos,plan_clave\nIMP01,Elena,Ruiz,P1\n'),self.actor())
        self.assertFalse(lote.errores);aplicar(lote.pk,self.actor())
        alumno=Alumno.objects.get(matricula='IMP01');self.assertEqual(alumno.plan_id,self.plan.pk);self.assertEqual(alumno.semestre,1)
        Plan.objects.create(clave='P1',nombre='Duplicado legado',carrera=self.carrera)
        lote=preparar('alumnos',self.archivo('matricula,nombre,apellidos,plan_clave\nIMP02,Elena,Ruiz,P1\n'),self.actor())
        self.assertTrue(lote.errores)

    def test_csv_semicolon_y_excel_con_valores(self):
        lote=preparar('carreras',self.archivo('clave;nombre;duracion\nCSV01;Ingeniería nueva;8\n'),self.actor());self.assertFalse(lote.errores)
        libro=Workbook();hoja=libro.active;hoja.append(['clave','nombre','duracion']);hoja.append(['XLS01','Administración nueva',8]);out=BytesIO();libro.save(out)
        lote=preparar('carreras',SimpleUploadedFile('datos.xlsx',out.getvalue()),self.actor());self.assertFalse(lote.errores);aplicar(lote.pk,self.actor())
        self.assertEqual(Carrera.objects.get(clave='XLS01').nombre,'Administración nueva')

    def test_excel_con_formulas_y_archivo_invalido_rechazados(self):
        libro=Workbook();hoja=libro.active;hoja.append(['clave','nombre','duracion']);hoja.append(['X','=1+1',8]);out=BytesIO();libro.save(out)
        with self.assertRaisesMessage(ValidationError,'fórmulas'): leer_archivo(SimpleUploadedFile('datos.xlsx',out.getvalue()))
        with self.assertRaises(ValidationError): leer_archivo(SimpleUploadedFile('datos.xlsx',b'no es excel'))
        with self.assertRaises(ValidationError): leer_archivo(SimpleUploadedFile('datos.csv',b'x'*(5*1024*1024+1)))

    def test_confirmacion_revalida_base_y_no_importa_parcialmente(self):
        lote=preparar('carreras',self.archivo('clave,nombre,duracion\nIMP1,Nueva,8\nIMP2,Otra,9\n'),self.actor())
        Carrera.objects.create(clave='IMP2',nombre='Creada después',duracion=8)
        with self.assertRaises(ValidationError): aplicar(lote.pk,self.actor())
        self.assertFalse(Carrera.objects.filter(clave='IMP1').exists())
        lote.refresh_from_db();self.assertFalse(lote.aplicado)

    def test_carga_desde_interfaz_y_plantilla(self):
        response=self.client.post(reverse('homeImportaciones'),{'tipo':'carreras','archivo':self.archivo('clave,nombre,duracion\nWEB,Nueva,8\n')})
        self.assertEqual(response.status_code,302)
        page=self.client.get(response.url);self.assertContains(page,'Vista previa')
        from .models import LoteImportacion
        lote=LoteImportacion.objects.get(archivo='datos.csv')
        self.client.post(reverse('aplicarImportacion',args=[lote.pk]),{})
        self.assertFalse(Carrera.objects.filter(clave='WEB').exists())
        self.client.post(reverse('aplicarImportacion',args=[lote.pk]),{'confirmar':'on'})
        self.assertTrue(Carrera.objects.filter(clave='WEB').exists())
        self.assertIn('matricula',self.client.get(reverse('plantillaImportacion',args=['alumnos'])).content.decode('utf-8-sig'))
