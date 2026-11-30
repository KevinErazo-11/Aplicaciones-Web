import logging
from types import SimpleNamespace

from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.layers import get_channel_layer
from django.contrib.sessions.backends.cached_db import SessionStore
from django.contrib.auth import get_user

logger = logging.getLogger("apps")
KANBAN_GROUP = "kanban"


def notificar_kanban():
    try:
        async_to_sync(get_channel_layer().group_send)(KANBAN_GROUP, {"type": "kanban.cambio"})
    except Exception:
        logger.exception("No se pudo notificar el cambio del tablero.")


class KanbanConsumer(AsyncJsonWebsocketConsumer):
    subscribed = False

    @database_sync_to_async
    def puede_ver_ordenes(self):
        session_key = self.scope["session"].session_key
        if not session_key:
            return False
        user = get_user(SimpleNamespace(session=SessionStore(session_key=session_key)))
        return user.is_authenticated and user.has_perm("crm.view_orden")

    async def connect(self):
        if not await self.puede_ver_ordenes():
            await self.close(code=4403)
            return
        await self.channel_layer.group_add(KANBAN_GROUP, self.channel_name)
        self.subscribed = True
        await self.accept()

    async def disconnect(self, code):
        if self.subscribed:
            await self.channel_layer.group_discard(KANBAN_GROUP, self.channel_name)

    async def kanban_cambio(self, event):
        if await self.puede_ver_ordenes():
            await self.send_json({"type": "kanban.cambio"})
        else:
            await self.close(code=4403)
