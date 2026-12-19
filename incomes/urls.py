from rest_framework.routers import DefaultRouter

from .views import IncomeViewSet


router = DefaultRouter()
router.register(
    "incomes",
    IncomeViewSet,
    basename="incomes",
)

urlpatterns = router.urls
