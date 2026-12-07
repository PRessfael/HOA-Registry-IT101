from django.urls import path

from . import views


app_name = 'receipts'


urlpatterns = [

    path(
        '',
        views.receipt_list,
        name='list'
    ),

    path(
        '<str:receipt_number>/',
        views.receipt_detail,
        name='detail'
    ),

]