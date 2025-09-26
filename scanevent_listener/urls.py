from django.urls import path
from . import views

app_name = 'scanevent_listener'

urlpatterns = [
    path('', views.scan_dashboard, name='dashboard'),
    path('scan/<int:scan_id>/', views.scan_detail, name='scan_detail'),
    path('api/stats/', views.api_scan_stats, name='api_stats'),
    path('api/test-websocket/', views.test_websocket_endpoint, name='test_websocket'),
    path('api/update-last-processed-id/', views.update_last_processed_id, name='update_last_processed_id'),
]