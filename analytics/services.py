from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Prefetch
from django.utils import timezone

from currency.services import convert_currency_unrounded
from expenses.models import Expense
from users.models import UserSettings


TWO_DECIMAL_PLACES = Decimal("0.01")


def _round_amount(amount):
    """
    Округляет денежную сумму до двух знаков после запятой.

    Округление выполняется только после завершения всех расчётов,
    чтобы избежать накопления погрешности при конвертации.
    """
    return amount.quantize(
        TWO_DECIMAL_PLACES,
        rounding=ROUND_HALF_UP,
    )


def get_dashboard_analytics(user):
    """
    Рассчитывает общую аналитику расходов пользователя.

    Все суммы переводятся в базовую валюту аналитики,
    указанную в UserSettings.currency.

    Каждый расход должен быть успешно конвертирован.
    Если хотя бы один курс недоступен, функция прерывается
    и не возвращает частичные результаты.

    Исходные суммы и валюты расходов не изменяются.
    """
    user_settings, _ = UserSettings.objects.get_or_create(user=user)
    base_currency = user_settings.currency

    expenses = (
        Expense.objects
        .filter(user=user)
        .select_related("category")
        .order_by("date", "id")
    )

    today = timezone.localdate()

    total_expenses = Decimal("0")
    current_month_expenses = Decimal("0")
    expenses_by_category = {}

    for expense in expenses:
        converted_amount = convert_currency_unrounded(
            amount=expense.amount,
            base_currency=expense.currency,
            target_currency=base_currency,
            rate_date=expense.date,
        )

        total_expenses += converted_amount

        if (
            expense.date.year == today.year
            and expense.date.month == today.month
        ):
            current_month_expenses += converted_amount

        category_name = (
            expense.category.name if expense.category else None
        )

        expenses_by_category[category_name] = (
            expenses_by_category.get(category_name, Decimal("0"))
            + converted_amount
        )

    category_statistics = [
        {
            "category": category_name,
            "total": _round_amount(amount),
        }
        for category_name, amount in sorted(
            expenses_by_category.items(),
            key=lambda item: item[1],
            reverse=True,
        )
    ]

    return {
        "total_expenses": _round_amount(total_expenses),
        "current_month_expenses": _round_amount(current_month_expenses),
        "expenses_by_category": category_statistics,
    }

def get_monthly_analytics(user):
    """
    Рассчитывает месячную аналитику расходов пользователя.

    Все суммы переводятся в базовую валюту аналитики,
    указанную в UserSettings.currency.

    Каждый расход конвертируется по курсу на дату операции.
    Если хотя бы один курс недоступен, функция прерывается
    и не возвращает частичные результаты.

    Сначала конвертируются отдельные расходы, затем они
    группируются по месяцам. Округление выполняется
    только после завершения расчёта каждого месяца.

    Исходные суммы и валюты расходов не изменяются.
    """
    user_settings, _ = UserSettings.objects.get_or_create(user=user)
    base_currency = user_settings.currency

    expenses = (
        Expense.objects
        .filter(user=user)
        .order_by("date", "id")
    )

    monthly_totals = {}

    for expense in expenses:
        converted_amount = convert_currency_unrounded(
            amount=expense.amount,
            base_currency=expense.currency,
            target_currency=base_currency,
            rate_date=expense.date,
        )

        month = expense.date.strftime("%Y-%m")

        monthly_totals[month] = (
            monthly_totals.get(month, Decimal("0"))
            + converted_amount
        )

    monthly_statistics = [
        {
            "month": month,
            "total": _round_amount(amount),
        }
        for month, amount in sorted(monthly_totals.items())
    ]

    return {
        "currency": base_currency,
        "monthly_expenses": monthly_statistics,
    }

def get_goals_analytics(user):
    """
    Рассчитывает аналитику финансовых целей пользователя.

    Все денежные показатели переводятся в базовую валюту
    аналитики, указанную в UserSettings.currency.

    Целевая и текущая суммы цели конвертируются по курсу
    на текущую дату. Связанные расходы конвертируются
    по курсу на дату каждого расхода.

    Каждый денежный показатель должен быть успешно
    конвертирован. Частичные результаты не возвращаются.

    Исходные суммы и валюты целей и расходов не изменяются.
    """
    user_settings, _ = UserSettings.objects.get_or_create(user=user)
    base_currency = user_settings.currency

    today = timezone.localdate()

    expenses_queryset = (
        Expense.objects
        .filter(user=user)
        .order_by("date", "id")
    )

    goals = (
        user.financial_goals
        .all()
        .prefetch_related(
            Prefetch(
                "expenses",
                queryset=expenses_queryset,
            )
        )
        .order_by("-created_at")
    )

    goal_statistics = []

    for goal in goals:
        # Переводим целевую сумму в базовую валюту аналитики.
        target_amount = convert_currency_unrounded(
            amount=goal.target_amount,
            base_currency=goal.currency,
            target_currency=base_currency,
            rate_date=today,
        )

        # Переводим текущие накопления в базовую валюту аналитики.
        current_amount = convert_currency_unrounded(
            amount=goal.current_amount,
            base_currency=goal.currency,
            target_currency=base_currency,
            rate_date=today,
        )

        # Суммируем связанные расходы после конвертации каждого из них.
        spent_amount = Decimal("0")

        for expense in goal.expenses.all():
            converted_amount = convert_currency_unrounded(
                amount=expense.amount,
                base_currency=expense.currency,
                target_currency=base_currency,
                rate_date=expense.date,
            )

            spent_amount += converted_amount

        # Остаток не может быть отрицательным.
        remaining_amount = max(
            target_amount - current_amount,
            Decimal("0"),
        )

        # Процент выполнения рассчитывается по исходным суммам
        # в одной валюте цели, поэтому конвертация не требуется.
        if goal.target_amount > 0:
            progress_percent = (
                goal.current_amount / goal.target_amount
            ) * Decimal("100")

            progress_percent = float(
                progress_percent.quantize(
                    TWO_DECIMAL_PLACES,
                    rounding=ROUND_HALF_UP,
                )
            )
        else:
            progress_percent = 0.0

        goal_statistics.append(
            {
                "goal": goal.title,
                "target_amount": _round_amount(target_amount),
                "current_amount": _round_amount(current_amount),
                "spent_amount": _round_amount(spent_amount),
                "remaining_amount": _round_amount(remaining_amount),
                "progress_percent": progress_percent,
            }
        )

    return {
        "currency": base_currency,
        "goals": goal_statistics,
    }
