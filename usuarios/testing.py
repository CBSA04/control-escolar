from django.test import TestCase
from django.contrib.auth import get_user_model


class TestCaseAutenticado(TestCase):
    def setUp(self):
        super().setUp()
        usuario=get_user_model().objects.create_superuser(username='prueba_administrador',password=None)
        self.client.force_login(usuario)
