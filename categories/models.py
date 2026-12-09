from django.contrib.auth.models import User
from django.db import models
from django.db.models.functions import Lower

class Category(models.Model):
    """
    Категория доходов или расходов конкретного пользователя.

    Одна и та же категория может существовать отдельно для доходов
    и расходов, но не может дублироваться в пределах одного типа
    без учёта регистра букв.
    """

    class Type(models.TextChoices):
        EXPENSE = "EXPENSE", "Расход"
        INCOME = "INCOME", "Доход"

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="categories",
    )

    name = models.CharField(
        max_length=100,
        verbose_name="Название категории",
    )

    type = models.CharField(
        max_length=10,
        choices=Type.choices,
        default=Type.EXPENSE,
        verbose_name="Тип категории",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

        constraints = [
            models.UniqueConstraint(
                "user",
                "type",
                Lower("name"),
                name="unique_user_category_type_ci",
            ),
        ]

    def save(self, *args, **kwargs):
        self.name = self.name.strip().capitalize()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.user.username})"
