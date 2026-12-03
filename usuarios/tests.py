from django.contrib.auth import get_user_model
from django.test import TestCase,override_settings
from django.urls import reverse
from django.core.cache import cache
from horarios.testing import contexto
from inscripcion.services import inscribir
from tutorias.models import AsignacionTutoria
from tutorias.services import guardar_asignacion
from catalogos.models import Docente,Carrera
from .models import Perfil,EventoAuditoria


class AccesoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        contexto(cls);User=get_user_model()
        cls.insc1=inscribir(cls.alumno1.pk,cls.grupo1.pk);cls.insc2=inscribir(cls.alumno2.pk,cls.grupo2.pk)
        cls.admin=User.objects.create_superuser('propietario',password=None)
        cls.control=User.objects.create_user('control',password=None);Perfil.objects.create(usuario=cls.control,rol='control')
        cls.doc=User.objects.create_user('docente',password=None);Perfil.objects.create(usuario=cls.doc,rol='docente',docente=cls.docente1)
        cls.estudiante=User.objects.create_user('alumno',password=None);Perfil.objects.create(usuario=cls.estudiante,rol='alumno',alumno=cls.alumno1)
        docente=Docente.objects.create(clave='TUTOR',nombre='Tutor',correo='tutor@example.com',especialidad='Seguimiento')
        cls.tutor=User.objects.create_user('tutor',password=None);Perfil.objects.create(usuario=cls.tutor,rol='tutor',docente=docente)
        cls.asignacion=guardar_asignacion(AsignacionTutoria(alumno=cls.alumno1,docente=docente,periodo=cls.periodo))
        cls.no_asignado=User.objects.create_user('invitado',is_staff=True,password=None)

    def setUp(self): cache.clear()

    def test_todas_las_areas_requieren_ingresar(self):
        for nombre in ['home','homeUsuarios','homeCalificaciones','homeAsistencia','homeReportes','homeImportaciones','homeRespaldos','homeHorarios','homeTutoria']:
            response=self.client.get(reverse(nombre));self.assertEqual(response.status_code,302);self.assertIn('/cuenta/ingresar/',response.url)
        self.assertEqual(self.client.get(reverse('login')).status_code,200)

    def test_alumno_solo_consulta_sus_datos(self):
        self.client.force_login(self.estudiante)
        self.assertEqual(self.client.get(reverse('portal')).status_code,200)
        self.assertEqual(self.client.get(reverse('historialAcademico',args=[self.alumno1.pk])).status_code,200)
        self.assertEqual(self.client.get(reverse('historialAcademico',args=[self.alumno2.pk])).status_code,403)
        self.assertEqual(self.client.get(reverse('detalleAlumno',args=[self.alumno2.pk])).status_code,403)
        for nombre in ['homeUsuarios','bitacora','homeRespaldos','homeImportaciones','homeReportes','homeAsistencia','crearAlumnos']:
            self.assertEqual(self.client.get(reverse(nombre)).status_code,403,nombre)
        self.assertEqual(self.client.post(reverse('capturarCalificacion',args=[self.insc1.pk]),{}).status_code,403)
        pagina=self.client.get(reverse('detalleAlumno',args=[self.alumno1.pk]))
        self.assertNotContains(pagina,'Eliminar alumno')
        self.assertNotContains(pagina,'Editar datos')

    def test_docente_limita_lectura_y_captura_a_su_alcance(self):
        self.client.force_login(self.doc)
        page=self.client.get(reverse('homeCalificaciones'))
        self.assertContains(page,'Ana Pérez');self.assertNotContains(page,'Luis Torres')
        self.assertEqual(self.client.get(reverse('capturarCalificacion',args=[self.insc1.pk])).status_code,200)
        self.assertEqual(self.client.get(reverse('capturarCalificacion',args=[self.insc2.pk])).status_code,403)
        self.assertEqual(self.client.post(reverse('capturarAsistencia',args=[self.grupo2.pk]),{}).status_code,403)
        self.assertEqual(self.client.get(reverse('homeReportes'),{'tipo':'calificaciones','grupo':self.grupo2.pk,'formato':'csv'}).status_code,400)
        self.assertEqual(self.client.get(reverse('grupoPdf',args=[self.grupo2.pk])).status_code,403)
        self.assertEqual(self.client.get(reverse('homeImportaciones')).status_code,403)

    def test_tutor_consulta_alumnos_asignados_y_no_captura_notas(self):
        self.client.force_login(self.tutor)
        self.assertEqual(self.client.get(reverse('detalleTutoria',args=[self.asignacion.pk])).status_code,200)
        self.assertEqual(self.client.get(reverse('crearSesion',args=[self.asignacion.pk])).status_code,200)
        self.assertEqual(self.client.get(reverse('historialAcademico',args=[self.alumno1.pk])).status_code,200)
        self.assertEqual(self.client.get(reverse('historialAcademico',args=[self.alumno2.pk])).status_code,403)
        self.assertEqual(self.client.post(reverse('capturarCalificacion',args=[self.insc1.pk]),{}).status_code,403)
        self.assertEqual(self.client.get(reverse('crearAsignacion')).status_code,403)

    def test_control_escolar_sin_administracion_de_seguridad(self):
        self.client.force_login(self.control)
        for nombre in ['homeImportaciones','homeAsistencia','homeCalificaciones','homeReportes','crearAlumnos','homePendientes']:
            self.assertEqual(self.client.get(reverse(nombre)).status_code,200,nombre)
        for nombre in ['homeUsuarios','homeRespaldos','bitacora']:
            self.assertEqual(self.client.get(reverse(nombre)).status_code,403,nombre)
        self.assertEqual(self.client.get(reverse('reabrirPeriodo',args=[self.periodo.pk])).status_code,403)

    def test_cuenta_staff_sin_rol_no_obtiene_acceso(self):
        self.client.force_login(self.no_asignado)
        self.assertEqual(self.client.get(reverse('home')).status_code,403)
        self.assertEqual(self.client.get('/admin/').status_code,403)

    def test_bitacora_identifica_usuario_y_no_guarda_contrasena(self):
        self.client.force_login(self.control)
        response=self.client.post(reverse('crearCarreras'),{'clave':'AUDIT','nombre':'Carrera auditada','duracion':8})
        self.assertEqual(response.status_code,302)
        carrera=Carrera.objects.get(clave='AUDIT')
        evento=EventoAuditoria.objects.get(modelo='catalogos.carrera',objeto=str(carrera.pk),accion='crear')
        self.assertEqual(evento.actor,'control');self.assertEqual(evento.usuario_id,self.control.pk)
        self.client.force_login(self.admin)
        clave='ClavePersonalSegura_2026!'
        response=self.client.post(reverse('crearUsuario'),{'username':'nueva_cuenta','rol':'control','activo':'on','password_inicial':clave})
        self.assertEqual(response.status_code,200)
        self.assertTrue(get_user_model().objects.get(username='nueva_cuenta').check_password(clave))
        self.assertFalse(EventoAuditoria.objects.filter(cambios__icontains=clave).exists())
        self.assertEqual(response['Cache-Control'],'no-store')

    def test_cambio_inicial_obligatorio_y_sesion_se_conserva(self):
        User=get_user_model();usuario=User.objects.create_user('nuevo',password='Inicial_Segura_2026!')
        Perfil.objects.create(usuario=usuario,rol='control',requiere_cambio=True)
        self.client.force_login(usuario)
        self.assertRedirects(self.client.get(reverse('portal')),reverse('cambiarClave'))
        response=self.client.post(reverse('cambiarClave'),{'old_password':'Inicial_Segura_2026!','new_password1':'OtraClaveSegura_2027!','new_password2':'OtraClaveSegura_2027!'})
        self.assertEqual(response.status_code,302)
        usuario.refresh_from_db();self.assertTrue(usuario.check_password('OtraClaveSegura_2027!'));self.assertFalse(usuario.perfil_escolar.requiere_cambio)
        self.assertEqual(self.client.get(reverse('homeUsuarios')).status_code,403)
        self.assertEqual(self.client.get(reverse('portal')).status_code,302)

    def test_intentos_de_acceso_limitados_y_evento_sin_secreto(self):
        for _ in range(5):
            respuesta=self.client.post(reverse('login'),{'username':'noexiste','password':'dato-secreto-no-guardar'})
            self.assertEqual(respuesta.status_code,200)
        self.assertEqual(self.client.post(reverse('login'),{'username':'noexiste','password':'otra'}).status_code,429)
        self.assertFalse(EventoAuditoria.objects.filter(cambios__icontains='dato-secreto').exists())
    def test_bitacora_filtro_actor(self):
        self.client.force_login(self.admin)

        EventoAuditoria.objects.create(
            usuario=self.control,
            actor='control',
            accion='crear',
            modelo='prueba.alumno',
            descripcion='Registro de prueba'
        )

        EventoAuditoria.objects.create(
            usuario=self.admin,
            actor='propietario',
            accion='editar',
            modelo='prueba.grupo',
            descripcion='Actualizacion de prueba'
        )

        response = self.client.get(
            reverse('bitacora'),
            {'actor': 'control'}
        )

        self.assertEqual(response.status_code, 200)

        for evento in response.context['pagina']:
            self.assertEqual(evento.actor, 'control')

        self.assertContains(response, 'Registro de prueba')

    def test_bitacora_filtro_fechas(self):
        from datetime import timedelta
        from django.utils import timezone

        self.client.force_login(self.admin)

        evento = EventoAuditoria.objects.create(
            actor='usuario_prueba',
            accion='crear',
            modelo='prueba.alumno',
            descripcion='Evento dentro del intervalo'
        )

        antiguo = EventoAuditoria.objects.create(
            actor='usuario_prueba',
            accion='editar',
            modelo='prueba.alumno',
            descripcion='Evento fuera del intervalo'
        )

        EventoAuditoria.objects.filter(
            pk=antiguo.pk
        ).update(
            fecha=timezone.now() - timedelta(days=30)
        )

        hoy = timezone.localdate().isoformat()

        response = self.client.get(
            reverse('bitacora'),
            {
                'actor': 'usuario_prueba',
                'fecha_inicio': hoy,
                'fecha_fin': hoy
            }
        )

        self.assertEqual(response.status_code, 200)

        eventos = list(response.context['pagina'])

        self.assertIn(evento, eventos)
        self.assertNotIn(antiguo, eventos)

    def test_bitacora_intervalo_invalido(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse('bitacora'),
            {
                'fecha_inicio': '2026-12-03',
                'fecha_fin': '2026-12-01'
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            'La fecha inicial no puede ser posterior'
        )

        self.assertEqual(
            response.context['total_eventos'],
            0
        )

    def test_bitacora_fecha_formato_invalido(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse('bitacora'),
            {'fecha_inicio': 'fecha-invalida'}
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            'La fecha inicial no tiene un formato válido.'
        )

    def test_bitacora_paginacion_conserva_filtros(self):
        from django.utils import timezone
        from urllib.parse import urlencode

        self.client.force_login(self.admin)

        for indice in range(35):
            EventoAuditoria.objects.create(
                actor='usuario_prueba',
                accion='crear',
                modelo='prueba.alumno',
                descripcion=f'Evento de prueba {indice}'
            )

        hoy = timezone.localdate().isoformat()

        filtros = {
            'actor': 'usuario_prueba',
            'fecha_inicio': hoy,
            'fecha_fin': hoy
        }

        response = self.client.get(
            reverse('bitacora'),
            {**filtros, 'page': 2}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['pagina'].number, 2)
        self.assertEqual(response.context['total_eventos'], 35)

        self.assertEqual(
            response.context['filtros'],
            urlencode(filtros)
        )

        self.assertEqual(
            len(response.context['pagina'].object_list),
            5
        )

    def test_bitacora_acceso_restringido(self):
        for usuario in [
            self.control,
            self.doc,
            self.estudiante,
            self.tutor
        ]:
            self.client.force_login(usuario)

            response = self.client.get(
                reverse('bitacora'),
                {'actor': 'control'}
            )

            self.assertEqual(response.status_code, 403)