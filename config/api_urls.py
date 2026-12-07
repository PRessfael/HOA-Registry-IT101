from rest_framework.routers import DefaultRouter

from members.api_views import MemberViewSet
from properties.api_views import PropertyViewSet
from properties.api_views import (PropertyViewSet, MembershipAssignmentViewSet, OccupantViewSet,)

from assessments.api_views import (AssessmentCategoryViewSet,AssessmentViewSet)
from payments.api_views import PaymentViewSet
from receipts.api_views import ReceiptViewSet
from payments.adjustment_api_views import FinancialAdjustmentViewSet



router = DefaultRouter()

router.register(r'members',MemberViewSet,basename='api-members')

router.register(r'properties',PropertyViewSet,basename='api-properties')

router.register(r'membership-assignments',MembershipAssignmentViewSet,basename='api-membership-assignments')

router.register(r'assessment-categories',AssessmentCategoryViewSet,basename='api-assessment-categories')

router.register(r'assessments',AssessmentViewSet,basename='api-assessments')

router.register(r'payments',PaymentViewSet,basename='api-payments')

router.register(r'receipts',ReceiptViewSet,basename='api-receipts')

router.register(r'occupants', OccupantViewSet, basename='api-occupants')

router.register(r'financial-adjustments',FinancialAdjustmentViewSet,basename='financial-adjustment',)

urlpatterns = router.urls