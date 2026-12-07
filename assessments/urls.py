from django.urls import path
from . import views


app_name = 'assessments'


urlpatterns = [

    # List all assessments
    path(
        '',
        views.assessment_list,
        name='list'
    ),

    # Create an assessment
    path(
        'add/',
        views.assessment_create,
        name='create'
    ),

    # Edit an assessment
    path(
        '<int:pk>/edit/',
        views.assessment_update,
        name='update'
    ),

    # Verify assessment
    path(
        '<int:pk>/verify/',
        views.assessment_verify,
        name='verify'
    ),

    # Reject assessment
    path(
        '<int:pk>/reject/',
        views.assessment_reject,
        name='reject'
    ),

    # View individual assessment
    path(
        '<int:pk>/',
        views.assessment_detail,
        name='detail'
    ),

]