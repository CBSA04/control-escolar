from io import BytesIO
from decimal import Decimal
from pypdf import PdfReader
from django.urls import reverse
from usuarios.testing import TestCaseAutenticado as TestCase
from horarios.testing import contexto
from inscripcion.services import inscribir
from calificaciones.services import guardar_calificacion
from .pdf import boleta,lista_grupo


class DocumentosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        contexto(cls);cls.insc=inscribir(cls.alumno1.pk,cls.grupo1.pk)
        guardar_calificacion(cls.insc.pk,{'parcial_1':Decimal('0'),'parcial_2':Decimal('80'),'parcial_3':None,'observaciones':''},0)

    def test_boleta_constancia_y_lista_tienen_contenido_pdf(self):
        for nombre,pk,texto in [('boletaPdf',self.alumno1.pk,'Boleta de calificaciones'),('constanciaPdf',self.alumno1.pk,'Constancia de inscripción'),('grupoPdf',self.grupo1.pk,'Lista de grupo')]:
            with self.subTest(nombre=nombre):
                response=self.client.get(reverse(nombre,args=[pk]));self.assertEqual(response.status_code,200);self.assertEqual(response['Content-Type'],'application/pdf')
                reader=PdfReader(BytesIO(response.content));self.assertGreaterEqual(len(reader.pages),1)
                extraido='\n'.join(page.extract_text() for page in reader.pages)
                self.assertIn(texto,extraido);self.assertIn('Ana',extraido)

    def test_constancia_sin_inscripciones_no_inventa_registro(self):
        response=self.client.get(reverse('constanciaPdf',args=[self.alumno2.pk]))
        self.assertEqual(response.status_code,302)

    def test_boleta_conserva_cero_y_pendientes(self):
        self.insc.refresh_from_db()
        datos,folio=boleta(self.alumno1,[self.insc])
        texto=PdfReader(BytesIO(datos)).pages[0].extract_text()
        self.assertIn('0.00',texto);self.assertIn('Pendiente',texto);self.assertIn('CE-',folio)

    def test_tabla_larga_repite_encabezado_y_no_pierde_alumnos(self):
        from types import SimpleNamespace
        registros=[]
        for i in range(65):
            alumno=SimpleNamespace(matricula=f'PRUEBA-{i:03}',nombre='Alumno de ejemplo',apellidos=f'Número {i:03}')
            registros.append(SimpleNamespace(alumno=alumno,get_estado_display=lambda:'Activa'))
        datos,folio=lista_grupo(self.grupo1,registros);reader=PdfReader(BytesIO(datos))
        self.assertGreater(len(reader.pages),1)
        texto='\n'.join(p.extract_text() for p in reader.pages)
        self.assertIn('PRUEBA-064',texto)
        self.assertIn('Matrícula',reader.pages[1].extract_text())
