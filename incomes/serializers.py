from rest_framework import serializers

from categories.models import Category

from .models import Income


class IncomeSerializer(serializers.ModelSerializer):

    category_name = serializers.CharField(
        source="category.name",
        read_only=True,
    )

    class Meta:
        model = Income

        fields = [
            "id",
            "title",
            "amount",
            "currency",
            "category",
            "category_name",
            "date",
            "description",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "created_at",
            "category_name",
        ]

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Сумма должна быть больше нуля."
            )

        return value

    def validate_title(self, value):
        value = value.strip()

        if len(value) < 3:
            raise serializers.ValidationError(
                "Название должно содержать минимум 3 символа."
            )

        return value

    def validate_category(self, value):
        """
        Разрешает использовать только собственные
        категории пользователя с типом INCOME.
        """
        user = self.context["request"].user

        if value.user != user:
            raise serializers.ValidationError(
                "Вы не можете использовать чужую категорию."
            )

        if value.type != Category.Type.INCOME:
            raise serializers.ValidationError(
                "Для дохода можно использовать только категорию доходов."
            )

        return value
