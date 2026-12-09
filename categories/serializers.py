from rest_framework import serializers

from .models import Category


class CategorySerializer(serializers.ModelSerializer):

    class Meta:
        model = Category

        fields = [
            "id",
            "name",
            "type",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "created_at",
        ]

    def validate_name(self, value):
        """
        Убирает пробелы по краям названия перед сохранением.
        """
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Название категории не может быть пустым."
            )

        return value

    def validate(self, attrs):
        """
        Проверяет уникальность названия в пределах пользователя
        и типа категории.

        Проверка выполняется на уровне объекта, чтобы учитывать
        одновременно изменяемые name и type, в том числе при PATCH.
        """

        request = self.context.get("request")

        if request is None or not request.user.is_authenticated:
            return attrs

        name = attrs.get(
            "name",
            self.instance.name if self.instance else None,
        )

        category_type = attrs.get(
            "type",
            self.instance.type if self.instance else Category.Type.EXPENSE,
        )

        if name is None:
            return attrs

        queryset = Category.objects.filter(
            user=request.user,
            type=category_type,
            name__iexact=name,
        )

        if self.instance:
            queryset = queryset.exclude(
                pk=self.instance.pk
            )

        if queryset.exists():
            raise serializers.ValidationError({
                "name": (
                    "Такая категория уже существует "
                    "для этого типа."
                )
            })

        return attrs
