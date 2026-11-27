from django.urls import path
from . import views


app_name = 'members'


urlpatterns = [

    # View all members
    path(
        '',
        views.member_list,
        name='list'
    ),

    # Add a member
    path(
        'add/',
        views.member_create,
        name='create'
    ),

    # View individual member
    path(
        '<int:pk>/',
        views.member_detail,
        name='detail'
    ),

    # Edit a member
    path(
        '<int:pk>/edit/',
        views.member_update,
        name='update'
    ),

]