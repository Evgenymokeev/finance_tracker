from datetime import date as date_type
from decimal import Decimal

from categories.models import Category

from .models import Income


def create_income(
    *,
    user,
    title,
    amount,
    category,
    date,
    description="",
    currency="CZK",
):
    """
    Создаёт запись о фактически полученном доходе.

    Проверяет бизнес-правила независимо от API:
    категория должна принадлежать пользователю
    и иметь тип INCOME.
    """

    if category.user_id != user.id:
        raise ValueError(
            "Нельзя использовать чужую категорию."
        )

    if category.type != Category.Type.INCOME:
        raise ValueError(
            "Для дохода нужна категория типа INCOME."
        )

    amount = Decimal(str(amount))

    if amount <= 0:
        raise ValueError(
            "Сумма дохода должна быть больше нуля."
        )

    if isinstance(date, str):
        date = date_type.fromisoformat(date)

    return Income.objects.create(
        user=user,
        title=title,
        amount=amount,
        category=category,
        date=date,
        description=description or "",
        currency=currency,
    )
