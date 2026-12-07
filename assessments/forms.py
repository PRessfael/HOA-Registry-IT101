

from django import forms
from django.core.exceptions import ValidationError

from .models import Assessment, AssessmentCategory
from properties.models import Property


class AssessmentForm(forms.ModelForm):

    class Meta:
        model = Assessment

        fields = [
            'property',
            'category',
            'description',
            'period_start',
            'period_end',
            'due_date',
        ]

        widgets = {
            'period_start': forms.DateInput(
                attrs={'type': 'date'}
            ),
            'period_end': forms.DateInput(
                attrs={'type': 'date'}
            ),
            'due_date': forms.DateInput(
                attrs={'type': 'date'}
            ),
            'description': forms.Textarea(
                attrs={'rows': 4}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['property'].queryset = (
            Property.objects.all().order_by(
                'block_number',
                'lot_number'
            )
        )

        self.fields['category'].queryset = (
            AssessmentCategory.objects.filter(
                is_active=True
            ).order_by('name')
        )

        for field in self.fields.values():
            field.widget.attrs.update({
                'class': 'form-control'
            })

    def clean(self):
        cleaned_data = super().clean()

        property_obj = cleaned_data.get('property')
        category = cleaned_data.get('category')

        period_start = cleaned_data.get('period_start')
        period_end = cleaned_data.get('period_end')

        if property_obj and category:

            from .policies import validate_assessment_rules

            try:
                validate_assessment_rules(
                    property_obj=property_obj,
                    category=category,
                    period_start=period_start,
                    period_end=period_end,
                    instance=self.instance,
                )

            except ValidationError as error:
                raise forms.ValidationError(error.messages)

        return cleaned_data
