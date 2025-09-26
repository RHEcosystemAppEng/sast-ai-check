from django.urls import path
from . import consumers

websocket_urlpatterns = [
    path('ws/scan-updates/', consumers.ScanUpdateConsumer.as_asgi()),
]