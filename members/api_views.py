from rest_framework import viewsets, filters

from .models import Member
from .serializers import MemberSerializer


class MemberViewSet(viewsets.ModelViewSet):

    queryset = Member.objects.all()

    serializer_class = MemberSerializer

    # Disable permanent deletion
    http_method_names = [
        'get',
        'post',
        'put',
        'patch',
        'head',
        'options',
    ]

    # Search functionality
    filter_backends = [
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    search_fields = [
        'first_name',
        'middle_name',
        'last_name',
        'contact_number',
        'email',
    ]

    ordering_fields = [
        'first_name',
        'last_name',
        'created_at',
    ]

    ordering = [
        'last_name',
        'first_name',
    ]