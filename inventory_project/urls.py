from django.contrib import admin
from django.urls import path
from accounts import views

urlpatterns = [
    path('admin/', admin.site.urls),

    path('', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('load/', views.load_data, name='load'),
    path('unload/', views.unload_data, name='unload'),
    path('users/', views.user_data, name='users'),
    path('logout/', views.logout_view, name='logout'),
    path("load-autofill/", views.load_autofill, name="load_autofill"),
    path('part-relocation/', views.part_relocation, name='part_relocation'),



]
