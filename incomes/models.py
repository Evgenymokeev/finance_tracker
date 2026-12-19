from django.contrib.auth.models import User
from django.db import models
from django.db.models import Q

from categories.models import Category
from users.models import UserSettings


class Income(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="incomes",
    )
    title = models.CharField(
        max_length=100,
        verbose_name="Название",
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Сумма",
    )
    currency = models.CharField(
        max_length=3,
        choices=UserSettings.Currency.choices,
        default=UserSettings.Currency.CZK,
        verbose_name="Валюта",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="incomes",
        verbose_name="Категория",
    )
    date = models.DateField(verbose_name="Дата")
    description = models.TextField(
        blank=True,
        verbose_name="Описание",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]
        verbose_name = "Доход"
        verbose_name_plural = "Доходы"
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="positive_income_amount",
            ),
        ]

    def __str__(self):
        return f"{self.title} - {self.amount}"
