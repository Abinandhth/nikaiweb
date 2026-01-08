from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('admin-register/', views.admin_register, name='admin_register'),
    path('login/', views.login_view, name='login'),
    path('activate/', views.activation, name='activation'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/<str:restroom_id>/', views.dashboard, name='dashboard_with_id'),
    path('restrooms/', views.restroom_list, name='restroom_list'),
    path('settings/', views.settings_view, name='settings'),
]
