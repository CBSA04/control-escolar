from contextvars import ContextVar

_usuario_actual = ContextVar('usuario_escolar_actual', default=None)

def usuario_actual():
    return _usuario_actual.get()


def registrar_evento(accion, modelo, objeto='', descripcion='', cambios=None, usuario=None):
    from .models import EventoAuditoria
    usuario = usuario if usuario is not None else usuario_actual()
    autenticado = usuario is not None and getattr(usuario,'is_authenticated',False)
    return EventoAuditoria.objects.create(usuario=usuario if autenticado else None, actor=usuario.get_username() if autenticado else 'Sistema / comando', accion=accion, modelo=modelo, objeto=str(objeto), descripcion=descripcion[:300], cambios=cambios or {})
