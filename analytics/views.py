from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import APIException

from drf_spectacular.utils import extend_schema

from currency.services import ExchangeRateUnavailable

from .services import (
    get_dashboard_analytics,
    get_monthly_analytics,
    get_goals_analytics,
)

from .serializers import (
    DashboardSerializer,
    MonthlyAnalyticsSerializer,
    GoalsAnalyticsSerializer,
)


class AnalyticsExchangeRateUnavailable(APIException):
    """
    Возвращает HTTP 503, если необходимый валютный курс недоступен.

    Ответ содержит исходную валюту, целевую валюту
    и дату, на которую требовалась конвертация.
    """

    status_code = 503
    default_code = "exchange_rate_unavailable"
    default_detail = "Exchange rate is unavailable."

    def __init__(self, exception):
        detail = {
            "code": self.default_code,
            "detail": str(exception),
            "base_currency": exception.base_currency,
            "target_currency": exception.target_currency,
            "rate_date": exception.rate_date.isoformat(),
        }

        super().__init__(detail=detail)


@extend_schema(
    tags=["Analytics"],
    responses=DashboardSerializer,
)
class DashboardView(APIView):

    permission_classes = [
        IsAuthenticated,
    ]

    def get(self, request):

        try:
            data = get_dashboard_analytics(request.user)

        except ExchangeRateUnavailable as exception:
            raise AnalyticsExchangeRateUnavailable(exception)

        serializer = DashboardSerializer(data=data)
        serializer.is_valid(raise_exception=True)

        return Response(serializer.data)


@extend_schema(
    tags=["Analytics"],
    responses=MonthlyAnalyticsSerializer,
)
class MonthlyAnalyticsView(APIView):

    permission_classes = [
        IsAuthenticated,
    ]

    def get(self, request):

        try:
            data = get_monthly_analytics(request.user)

        except ExchangeRateUnavailable as exception:
            raise AnalyticsExchangeRateUnavailable(exception)

        serializer = MonthlyAnalyticsSerializer(data=data)
        serializer.is_valid(raise_exception=True)

        return Response(serializer.data)


@extend_schema(
    tags=["Analytics"],
    responses=GoalsAnalyticsSerializer,
)
class GoalsAnalyticsView(APIView):
    """
    Возвращает аналитику финансовых целей текущего пользователя.

    Все денежные показатели представлены в базовой валюте
    аналитики, указанной в UserSettings.currency.

    Для каждой цели показывает:

    - target_amount — целевую сумму;
    - current_amount — текущие накопления;
    - spent_amount — связанные с целью расходы;
    - remaining_amount — оставшуюся сумму;
    - progress_percent — процент выполнения цели.

    Расходы, связанные с целью, не изменяют текущий баланс накоплений.
    """

    permission_classes = [
        IsAuthenticated,
    ]

    def get(self, request):

        try:
            data = get_goals_analytics(request.user)

        except ExchangeRateUnavailable as exception:
            raise AnalyticsExchangeRateUnavailable(exception)

        serializer = GoalsAnalyticsSerializer(data=data)
        serializer.is_valid(raise_exception=True)

        return Response(serializer.data)
