from django.dispatch import receiver
from django_fsm.signals import post_transition

from .models import HistorialEstadoOrden, Orden


@receiver(post_transition, sender=Orden)
def registrar_historial_estado(sender, instance, source, target, **kwargs):
    HistorialEstadoOrden.objects.create(
        orden=instance,
        estado_anterior=source or "",
        estado_nuevo=target,
        cambiado_por=getattr(instance, "_usuario_activo", None),
        notas=getattr(instance, "_notas_transicion", ""),
    )
