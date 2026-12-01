from django.test import Client
from usuarios.testing import TestCaseAutenticado as TestCase
from django.urls import reverse
from catalogos.models import Carrera, Plan, Materia, Docente, Aula, Periodo, Grupo


class CatalogosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.carrera = Carrera.objects.create(clave='ISC', nombre='Sistemas', duracion=9)
        cls.plan = Plan.objects.create(clave='P1', nombre='Plan 2026', carrera=cls.carrera)
        cls.materia = Materia.objects.create(clave='M1', nombre='Programación', plan=cls.plan, semestre=1, creditos=5)
        cls.docente = Docente.objects.create(clave='D1', nombre='Ana', correo='ana@example.com', especialidad='Software')
        cls.aula = Aula.objects.create(clave='A1', nombre='Laboratorio', edificio='A', capacidad=30)
        cls.periodo = Periodo.objects.create(clave='2026B', nombre='Agosto-diciembre', fecha_inicio='2026-08-01', fecha_fin='2026-12-20')
        cls.grupo = Grupo.objects.create(clave='G1', nombre='Sistemas 1A', materia=cls.materia, docente=cls.docente, aula=cls.aula, periodo=cls.periodo, cupo=25)

    def datos(self):
        return [
            (Carrera, 'Carreras', {'clave': 'NUEVA', 'nombre': 'Nueva carrera', 'duracion': 8}),
            (Plan, 'Planes', {'clave': 'NUEVO', 'nombre': 'Nuevo plan', 'carrera': self.carrera.pk}),
            (Materia, 'Materias', {'clave': 'M2', 'nombre': 'Nueva materia', 'plan': self.plan.pk, 'semestre': 2, 'creditos': 4}),
            (Docente, 'Docentes', {'clave': 'D2', 'nombre': 'Nuevo docente', 'correo': 'nuevo@example.com', 'especialidad': 'Ciencias'}),
            (Aula, 'Aulas', {'clave': 'A2', 'nombre': 'Nueva aula', 'edificio': 'B', 'capacidad': 40}),
            (Periodo, 'Periodos', {'clave': '2027A', 'nombre': 'Nuevo periodo', 'fecha_inicio': '2027-01-10', 'fecha_fin': '2027-06-30', 'activo': 'on'}),
            (Grupo, 'Grupos', {'clave': 'G2', 'nombre': 'Nuevo grupo', 'materia': self.materia.pk, 'docente': self.docente.pk, 'aula': self.aula.pk, 'periodo': self.periodo.pk, 'cupo': 20}),
        ]

    def test_operaciones_completas_en_siete_catalogos(self):
        for model, plural, data in self.datos():
            with self.subTest(catalogo=plural):
                for action in ('listar', 'crear'):
                    self.assertEqual(self.client.get(reverse(action + plural)).status_code, 200)
                self.assertRedirects(self.client.post(reverse('crear' + plural), data), reverse('listar' + plural))
                item = model.objects.get(clave=data['clave'])
                self.assertContains(self.client.get(reverse('listar' + plural)), data['nombre'])
                editar = reverse('editar' + plural, args=[item.pk])
                self.assertEqual(self.client.get(editar).status_code, 200)
                # Invalid edits must preserve the record and render field errors.
                response = self.client.post(editar, {**data, 'nombre': ''})
                self.assertEqual(response.status_code, 200)
                self.assertIn('nombre', response.context['form'].errors)
                item.refresh_from_db()
                self.assertEqual(item.nombre, data['nombre'])
                self.assertRedirects(self.client.post(editar, {**data, 'nombre': 'Actualizado'}), reverse('listar' + plural))
                item.refresh_from_db()
                self.assertEqual(item.nombre, 'Actualizado')
                eliminar = reverse('eliminar' + plural, args=[item.pk])
                self.assertEqual(self.client.get(eliminar).status_code, 200)
                self.assertTrue(model.objects.filter(pk=item.pk).exists())
                self.assertRedirects(self.client.post(eliminar), reverse('listar' + plural))
                self.assertFalse(model.objects.filter(pk=item.pk).exists())

    def test_registros_inexistentes(self):
        for _, plural, _ in self.datos():
            for action in ('editar', 'eliminar'):
                self.assertEqual(self.client.get(reverse(action + plural, args=[999999])).status_code, 404)

    def test_eliminacion_protegida(self):
        for model, plural, item in [(Carrera, 'Carreras', self.carrera), (Plan, 'Planes', self.plan), (Materia, 'Materias', self.materia), (Docente, 'Docentes', self.docente), (Aula, 'Aulas', self.aula), (Periodo, 'Periodos', self.periodo)]:
            with self.subTest(catalogo=plural):
                response = self.client.post(reverse('eliminar' + plural, args=[item.pk]))
                self.assertContains(response, 'registros relacionados')
                self.assertTrue(model.objects.filter(pk=item.pk).exists())
        self.assertTrue(Grupo.objects.filter(pk=self.grupo.pk).exists())

    def test_validaciones(self):
        casos = [('Carreras', {'duracion': 0}, 'duracion'), ('Materias', {'semestre': 10}, 'semestre'), ('Materias', {'creditos': 0}, 'creditos'), ('Docentes', {'correo': 'invalido'}, 'correo'), ('Aulas', {'capacidad': 0}, 'capacidad'), ('Periodos', {'fecha_fin': '2026-01-01'}, 'fecha_fin'), ('Grupos', {'cupo': 31}, 'cupo')]
        for plural, cambios, campo in casos:
            model, _, data = next(item for item in self.datos() if item[1] == plural)
            with self.subTest(catalogo=plural, campo=campo):
                response = self.client.post(reverse('crear' + plural), {**data, **cambios})
                self.assertEqual(response.status_code, 200)
                self.assertIn(campo, response.context['form'].errors)
                self.assertFalse(model.objects.filter(clave=data['clave']).exists())

    def test_claves_duplicadas_y_relaciones_invalidas(self):
        for model, plural, data in self.datos():
            if model is Plan:  # Original Plan schema permits repeated keys.
                continue
            self.client.post(reverse('crear' + plural), data)
            response = self.client.post(reverse('crear' + plural), data)
            self.assertIn('clave', response.context['form'].errors)
        response = self.client.post(reverse('crearPlanes'), {'clave': 'P2', 'nombre': 'Sin carrera', 'carrera': 9999})
        self.assertIn('carrera', response.context['form'].errors)

    def test_inicio_menu_y_rutas_originales(self):
        for ruta in ['/', '/home/', '/catalogos/homeCatalogos/', '/inscripcion/homeInscripcion/', '/tutoria/homeTutoria/']:
            self.assertEqual(self.client.get(ruta).status_code, 200)
        menu = self.client.get(reverse('homeCatalogos'))
        self.assertEqual(len(menu.context['catalogos']), 7)
        for _, plural, _ in self.datos():
            self.assertContains(menu, reverse('listar' + plural))
        self.assertEqual(self.client.get(f'/catalogos/editarCarerras/{self.carrera.pk}/').status_code, 200)

    def test_csrf_y_metodos(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse('eliminarCarreras', args=[self.carrera.pk])).status_code, 403)
        self.assertTrue(Carrera.objects.filter(pk=self.carrera.pk).exists())
        self.assertEqual(self.client.put(reverse('crearCarreras')).status_code, 405)
