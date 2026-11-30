from celery import shared_task
from django.core.management import call_command


@shared_task(ignore_result=True)
def limpiar_tokens_expirados():
    call_command("flushexpiredtokens")
