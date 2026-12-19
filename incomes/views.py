
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from drf_spectacular.utils import extend_schema

from .filters import IncomeFilter
from .models import Income
from .serializers import IncomeSerializer
from .services import create_income


@extend_schema(tags=["Incomes"])
class IncomeViewSet(viewsets.ModelViewSet):
    serializer_class = IncomeSerializer

    permission_classes = [
        IsAuthenticated,
    ]

    filterset_class = IncomeFilter

    search_fields = [
        "title",
        "description",
    ]

    ordering_fields = [
        "amount",
        "date",
        "created_at",
    ]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Income.objects.none()

        return (
            Income.objects.filter(
                user=self.request.user
            )
            .select_related("category")
            .order_by("-date", "-created_at")
        )

    def perform_create(self, serializer):
        """
        Создаёт доход через service layer.

        Сервис отвечает за проверку бизнес-правил
        и создание записи о полученном доходе.
        """
        income = create_income(
            user=self.request.user,
            **serializer.validated_data,
        )

        serializer.instance = income
