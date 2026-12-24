from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, localcontext

from .models import ExchangeRate


# Максимальный возраст исторического курса.
# Курс старше семи календарных дней не используется.
MAX_EXCHANGE_RATE_AGE_DAYS = 7

# Поддерживаемые валюты проекта.
# Список используется для поиска перекрёстных маршрутов.
SUPPORTED_CURRENCIES = ("CZK", "EUR", "USD", "RUB")


class ExchangeRateUnavailable(ExchangeRate.DoesNotExist):
    """
    Возникает, когда невозможно найти допустимый маршрут
    конвертации между двумя валютами на дату операции.

    Наследование от ExchangeRate.DoesNotExist сохраняет
    совместимость с существующими обработчиками ошибок.
    """

    def __init__(
        self,
        base_currency: str,
        target_currency: str,
        rate_date: date,
    ):
        self.base_currency = base_currency
        self.target_currency = target_currency
        self.rate_date = rate_date

        super().__init__(
            f"Exchange rate unavailable: "
            f"{base_currency} → {target_currency} "
            f"for {rate_date}. "
            f"No valid exchange rate route within "
            f"{MAX_EXCHANGE_RATE_AGE_DAYS} days."
        )


@dataclass(frozen=True)
class ExchangeRateLeg:
    """
    Одно звено маршрута конвертации.

    Содержит фактическую валютную пару, дату курса
    и признак использования обратного направления.
    """

    base_currency: str
    target_currency: str
    rate: Decimal
    rate_date: date
    inverse: bool = False


@dataclass(frozen=True)
class ConversionRateDetails:
    """
    Результат поиска курса конвертации.

    rate — итоговый курс маршрута.
    legs — использованные валютные пары и даты курсов.
    """

    rate: Decimal
    legs: tuple[ExchangeRateLeg, ...]


def _get_latest_valid_rate(
    base_currency: str,
    target_currency: str,
    rate_date: date,
) -> ExchangeRate | None:
    """
    Возвращает последний курс указанной пары,
    который не старше семи календарных дней.

    Будущие курсы исключаются.
    """

    oldest_allowed_date = date.fromordinal(
        rate_date.toordinal() - MAX_EXCHANGE_RATE_AGE_DAYS
    )

    return (
        ExchangeRate.objects
        .filter(
            base_currency=base_currency,
            target_currency=target_currency,
            date__gte=oldest_allowed_date,
            date__lte=rate_date,
        )
        .order_by("-date")
        .first()
    )


def _get_direct_or_inverse_rate(
    base_currency: str,
    target_currency: str,
    rate_date: date,
) -> ExchangeRateLeg | None:
    """
    Ищет сначала прямую пару, затем обратную.

    Для обратной пары рассчитывает обратное значение
    курса без использования float.
    """

    direct_rate = _get_latest_valid_rate(
        base_currency=base_currency,
        target_currency=target_currency,
        rate_date=rate_date,
    )

    if direct_rate is not None:
        return ExchangeRateLeg(
            base_currency=base_currency,
            target_currency=target_currency,
            rate=direct_rate.rate,
            rate_date=direct_rate.date,
        )

    inverse_rate = _get_latest_valid_rate(
        base_currency=target_currency,
        target_currency=base_currency,
        rate_date=rate_date,
    )

    if inverse_rate is not None:
        with localcontext() as context:
            context.prec = 50
            rate = Decimal("1") / inverse_rate.rate

        return ExchangeRateLeg(
            base_currency=base_currency,
            target_currency=target_currency,
            rate=rate,
            rate_date=inverse_rate.date,
            inverse=True,
        )

    return None


def get_conversion_rate_details(
    base_currency: str,
    target_currency: str,
    rate_date: date,
) -> ConversionRateDetails:
    """
    Находит допустимый маршрут конвертации валют.

    Приоритет:
        1. Прямая пара.
        2. Обратная пара.
        3. Перекрёстный маршрут через третью валюту.

    Каждое звено маршрута использует последний доступный
    курс на дату операции или ранее.

    Возраст каждого курса не должен превышать
    семи календарных дней.

    Для перекрёстного маршрута даты отдельных курсов
    могут различаться.

    Если допустимый маршрут отсутствует,
    возбуждается ExchangeRateUnavailable.
    """

    if base_currency == target_currency:
        return ConversionRateDetails(
            rate=Decimal("1"),
            legs=(),
        )

    direct_or_inverse = _get_direct_or_inverse_rate(
        base_currency=base_currency,
        target_currency=target_currency,
        rate_date=rate_date,
    )

    if direct_or_inverse is not None:
        return ConversionRateDetails(
            rate=direct_or_inverse.rate,
            legs=(direct_or_inverse,),
        )

    intermediate_currencies = (
        currency
        for currency in SUPPORTED_CURRENCIES
        if currency not in (base_currency, target_currency)
    )

    for intermediate_currency in intermediate_currencies:
        first_leg = _get_direct_or_inverse_rate(
            base_currency=base_currency,
            target_currency=intermediate_currency,
            rate_date=rate_date,
        )

        if first_leg is None:
            continue

        second_leg = _get_direct_or_inverse_rate(
            base_currency=intermediate_currency,
            target_currency=target_currency,
            rate_date=rate_date,
        )

        if second_leg is None:
            continue

        with localcontext() as context:
            context.prec = 50
            combined_rate = first_leg.rate * second_leg.rate

        return ConversionRateDetails(
            rate=combined_rate,
            legs=(first_leg, second_leg),
        )

    raise ExchangeRateUnavailable(
        base_currency=base_currency,
        target_currency=target_currency,
        rate_date=rate_date,
    )


def get_exchange_rate(
    base_currency: str,
    target_currency: str,
    rate_date: date,
) -> Decimal:
    """
    Возвращает итоговый курс конвертации.

    Сохраняет прежний интерфейс функции,
    но теперь поддерживает прямые, обратные
    и перекрёстные маршруты.
    """

    details = get_conversion_rate_details(
        base_currency=base_currency,
        target_currency=target_currency,
        rate_date=rate_date,
    )

    return details.rate


def convert_currency_unrounded(
    amount: Decimal,
    base_currency: str,
    target_currency: str,
    rate_date: date,
) -> Decimal:
    """
    Конвертирует сумму без округления результата.

    Предназначена для аналитических расчётов,
    где сначала необходимо сложить конвертированные
    суммы, а затем округлить общий результат.

    Исходная сумма и курс представлены через Decimal.
    """

    if amount < 0:
        raise ValueError("Amount cannot be negative.")

    if base_currency == target_currency:
        return amount

    rate = get_exchange_rate(
        base_currency=base_currency,
        target_currency=target_currency,
        rate_date=rate_date,
    )

    with localcontext() as context:
        context.prec = 50
        return amount * rate


def convert_currency(
    amount: Decimal,
    base_currency: str,
    target_currency: str,
    rate_date: date,
    decimal_places: int = 2,
) -> Decimal:
    """
    Конвертирует денежную сумму в другую валюту.

    Использует прямой, обратный или перекрёстный курс.
    Результат округляется до decimal_places знаков.

    Существующий интерфейс сохранён для совместимости.
    """

    if amount < 0:
        raise ValueError("Amount cannot be negative.")

    if decimal_places < 0:
        raise ValueError("Decimal places cannot be negative.")

    converted_amount = convert_currency_unrounded(
        amount=amount,
        base_currency=base_currency,
        target_currency=target_currency,
        rate_date=rate_date,
    )

    quantizer = Decimal("1").scaleb(-decimal_places)

    return converted_amount.quantize(
        quantizer,
        rounding=ROUND_HALF_UP,
    )


def convert_expense_amount(
    expense,
    target_currency: str,
    decimal_places: int = 2,
) -> Decimal:
    """
    Конвертирует сумму Expense в указанную валюту.

    Использует исходную валюту, сумму и дату расхода.
    Исходная запись Expense не изменяется.

    Сигнатура сохранена для совместимости с бюджетами.
    """

    return convert_currency(
        amount=expense.amount,
        base_currency=expense.currency,
        target_currency=target_currency,
        rate_date=expense.date,
        decimal_places=decimal_places,
    )
