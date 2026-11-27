from django.urls import path
from . import views


app_name = 'properties'


urlpatterns = [

    # Property list
    path(
        '',
        views.property_list,
        name='list'
    ),

    # Register property
    path(
        'add/',
        views.property_create,
        name='create'
    ),

    # View property
    path(
        '<int:pk>/',
        views.property_detail,
        name='detail'
    ),

    # Edit property
    path(
        '<int:pk>/edit/',
        views.property_update,
        name='update'
    ),

    # Assign member to property
    path(
        '<int:pk>/assign/',
        views.assignment_create,
        name='assign'
    ),

    # End an assignment
    path(
        'assignments/<int:assignment_id>/end/',
        views.assignment_end,
        name='end_assignment'
    ),

]