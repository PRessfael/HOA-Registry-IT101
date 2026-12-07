from rest_framework.routers import DefaultRouter

from .api_views import MemberViewSet


router = DefaultRouter()

router.register(
    r'members',
    MemberViewSet,
    basename='api-members'
)


urlpatterns = router.urls