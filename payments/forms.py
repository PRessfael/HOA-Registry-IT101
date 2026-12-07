
from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from assessments.models import Assessment
from members.models import Member
from properties.models import Occupant, MembershipAssignment

from .policies import validate_cash_payment


class PaymentForm(forms.Form):

    payer = forms.ModelChoiceField(
        queryset=Member.objects.none(),
        label='Awardee / Account Holder'
    )

    paid_by_occupant = forms.ModelChoiceField(
        queryset=Occupant.objects.none(),
        required=False,
        empty_label='Awardee is paying personally',
        label='Family Member Paying (Optional)'
    )

    assessment = forms.ModelChoiceField(
        queryset=Assessment.objects.none(),
        label='Assessment to Pay'
    )

    amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal('0.01'),
        label='Full Payment Amount'
    )

    payment_date = forms.DateField(
        initial=timezone.localdate,
        widget=forms.DateInput(
            attrs={'type': 'date'}
        ),
        label='Payment Date'
    )

    reference_number = forms.CharField(
        max_length=100,
        required=False,
        label='Reference Number'
    )

    notes = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={'rows': 3}
        ),
        label='Payment Notes'
    )

    def __init__(self, *args, **kwargs):

        # Important: initialize the form first.
        super().__init__(*args, **kwargs)

        today = timezone.localdate()

        # Get members who have a current awardee assignment.
        awardee_ids = MembershipAssignment.objects.filter(
            relationship__in=['AWARDEE', 'OWNER'],
            start_date__lte=today,
            end_date__isnull=True
        ).values_list(
            'member_id',
            flat=True
        ).distinct()

        self.fields['payer'].queryset = (
            Member.objects.filter(
                pk__in=awardee_ids,
                status='ACTIVE'
            ).order_by(
                'last_name',
                'first_name'
            )
        )

        # Only verified assessments for titled properties.
        self.fields['assessment'].queryset = (
            Assessment.objects.filter(
                status='VERIFIED',
                property__title_status='TITLED'
            ).select_related(
                'property',
                'category'
            ).order_by('-due_date')
        )

        # Only current family members authorized to pay.
        self.fields['paid_by_occupant'].queryset = (
            Occupant.objects.filter(
                end_date__isnull=True,
                is_family_member=True,
                can_pay_dues=True
            ).select_related(
                'assignment',
                'assignment__member',
                'assignment__property'
            ).order_by(
                'last_name',
                'first_name'
            )
        )

        for field in self.fields.values():
            field.widget.attrs.update({
                'class': 'form-control'
            })

    def clean(self):

        cleaned_data = super().clean()

        payer = cleaned_data.get('payer')
        assessment = cleaned_data.get('assessment')
        amount = cleaned_data.get('amount')
        occupant = cleaned_data.get('paid_by_occupant')

        if payer and assessment and amount is not None:

            try:
                validate_cash_payment(
                    payer=payer,
                    assessment=assessment,
                    amount=amount,
                    paid_by_occupant=occupant
                )

            except ValidationError as error:
                raise forms.ValidationError(error.messages)

        return cleaned_data
