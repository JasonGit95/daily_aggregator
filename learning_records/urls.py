from django.urls import path
from . import views

urlpatterns = [
    path('records/', views.create_learning_record, name='create_learning_record'),
    path('users/<str:user_id>/summary/', views.get_user_summary, name='get_user_summary'),
    path('users/<str:user_id>/records/', views.get_user_records, name='get_user_records'),
    path('health/', views.health_check, name='health_check'),
]
