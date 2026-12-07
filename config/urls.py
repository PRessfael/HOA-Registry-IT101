"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views

from accounts import views
from accounts.form import OfficerAuthenticationForm

urlpatterns = [

    path(
        '',
        auth_views.LoginView.as_view(
            template_name='accounts/login.html',
            authentication_form=OfficerAuthenticationForm,
            redirect_authenticated_user=True
        ),
        name='login'
    ),

    path('dashboard/',views.dashboard,name='dashboard'),
    path('logout/',auth_views.LogoutView.as_view(),name='logout'),
    path('members/',include('members.urls')),
    path('admin/',admin.site.urls),
    path('properties/',include('properties.urls')),
    path('assessments/',include('assessments.urls')),
    path('payments/',include('payments.urls')),
    path('receipts/',include('receipts.urls')),
    path('reports/',include('reports.urls')),
    path('api/', include('config.api_urls')),
    

]