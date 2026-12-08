from django import forms
from .models import Member


class MemberForm(forms.ModelForm):

    class Meta:
        model = Member

        fields = [
            'first_name',
            'middle_name',
            'last_name',
            'suffix',
            'contact_number',
            'email',
            'address',
            'status',
        ]

        widgets = {
            'address': forms.Textarea(attrs={
                'rows': 3,
                'class': 'form-control',
            }),
        }

        labels = {
            'first_name': 'First Name',
            'middle_name': 'Middle Name',
            'last_name': 'Last Name',
            'contact_number': 'Contact Number',
            'address': 'Residential Address',
            'status': 'Membership Status',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():
            field.widget.attrs.update({
                'class': 'form-control'
            })