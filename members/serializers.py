from rest_framework import serializers

from .models import Member


class MemberSerializer(serializers.ModelSerializer):

    class Meta:

        model = Member

        fields = [
            'id',
            'first_name',
            'middle_name',
            'last_name',
            'suffix',
            'contact_number',
            'email',
            'address',
            'status',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'created_at',
            'updated_at',
        ]