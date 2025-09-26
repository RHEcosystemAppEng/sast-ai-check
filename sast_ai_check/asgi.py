"""
ASGI config for sast_ai_check project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/howto/deployment/asgi/
"""

import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
import scanevent_listener.routing

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sast_ai_check.settings")

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": AuthMiddlewareStack(
        URLRouter(
            scanevent_listener.routing.websocket_urlpatterns
        )
    ),
})
