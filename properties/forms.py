from django import forms

from .models import Property, MembershipAssignment
from members.models import Member


class PropertyForm(forms.ModelForm):

    class Meta:

        model = Property

        fields = [
            'block_number',
            'lot_number',
            'address',
            'occupancy_status',
            'title_status',
            'title_date',
            'structure_type',
            'year_first_occupied',
            'year_constructed',
            'number_of_families',
            'notes',
        ]

        widgets = {
            'address': forms.Textarea(attrs={'rows': 3}),
            'notes': forms.Textarea(attrs={'rows': 3}),
            'title_date': forms.DateInput(attrs= {'type': 'date', 'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():
            field.widget.attrs.update({
                'class': 'form-control'
            })

    def clean_block_number(self):

        block = self.cleaned_data['block_number'].strip()

        return block.upper()


    def clean_lot_number(self):

        lot = self.cleaned_data['lot_number'].strip()

        return lot.upper()


class MembershipAssignmentForm(forms.ModelForm):

    class Meta:

        model = MembershipAssignment

        fields = [
            'member',
            'relationship',
            'is_primary_contact',
            'start_date',
            'notes',
        ]

        widgets = {
            'start_date': forms.DateInput(
                attrs={'type': 'date'}
            ),

            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, property_obj=None, **kwargs):

        super().__init__(*args, **kwargs)

        self.property_obj = property_obj

        self.fields['member'].queryset = Member.objects.filter(
            status='ACTIVE'
        ).order_by('last_name', 'first_name')

        for field in self.fields.values():
            field.widget.attrs.update({
                'class': 'form-control'
            })


    def clean(self):

        cleaned_data = super().clean()

        member = cleaned_data.get('member')

        is_primary = cleaned_data.get('is_primary_contact')

        if self.property_obj and member:

            existing_assignment = MembershipAssignment.objects.filter(
                member=member,
                property=self.property_obj,
                end_date__isnull=True
            ).exists()

            if existing_assignment:

                self.add_error(
                    'member',
                    'This member is already assigned to this property.'
                )


        if self.property_obj and is_primary:

            existing_primary = MembershipAssignment.objects.filter(
                property=self.property_obj,
                end_date__isnull=True,
                is_primary_contact=True
            ).exists()

            if existing_primary:

                self.add_error(
                    'is_primary_contact',
                    'This property already has an active primary contact.'
                )

        return cleaned_data