from django.contrib.auth.models import User

from rest_framework import status
from rest_framework.test import APITestCase

from categories.models import Category
from currency.models import ExchangeRate
from expenses.models import Expense
from users.models import UserSettings
from django.utils import timezone

from goals.models import FinancialGoal


class AnalyticsAPITest(APITestCase):
    """
    API tests for financial analytics endpoints.

    Tests dashboard calculations, currency conversion,
    exchange-rate errors, and monthly expense statistics.
    """

    def setUp(self):
        """
        Create a test user, an expense category,
        and authenticate the API client.
        """
        self.user = User.objects.create_user(
            username="testuser",
            password="testpass123",
        )

        self.category, _ = Category.objects.get_or_create(
            user=self.user,
            name="Еда",
            type=Category.Type.EXPENSE,
        )

        self.client.force_authenticate(
            user=self.user,
        )

    def test_dashboard_analytics(self):
        """
        Verify that dashboard returns expense totals
        when the expense and user's base currency are CZK.
        """
        Expense.objects.create(
            user=self.user,
            title="Кофе",
            amount="80.00",
            category=self.category,
            date="2026-08-01",
        )

        response = self.client.get(
            "/api/v1/analytics/dashboard/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["total_expenses"],
            "80.00",
        )

    def test_dashboard_converts_expenses_to_user_currency(self):
        """
        Verify that dashboard converts expenses
        into the user's configured base currency.
        """
        UserSettings.objects.create(
            user=self.user,
            currency=UserSettings.Currency.CZK,
        )

        Expense.objects.create(
            user=self.user,
            title="Обед",
            amount="10.00",
            currency="EUR",
            category=self.category,
            date="2026-08-01",
        )

        ExchangeRate.objects.create(
            base_currency="EUR",
            target_currency="CZK",
            rate="25.0000000000",
            date="2026-08-01",
        )

        response = self.client.get(
            "/api/v1/analytics/dashboard/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["total_expenses"],
            "250.00",
        )

    def test_dashboard_returns_error_when_exchange_rate_is_missing(self):
        """
        Verify that dashboard returns HTTP 503
        when an expense cannot be converted.
        """
        UserSettings.objects.create(
            user=self.user,
            currency=UserSettings.Currency.CZK,
        )

        Expense.objects.create(
            user=self.user,
            title="Обед",
            amount="10.00",
            currency="EUR",
            category=self.category,
            date="2026-08-01",
        )

        response = self.client.get(
            "/api/v1/analytics/dashboard/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

        self.assertEqual(
            response.data["code"],
            "exchange_rate_unavailable",
        )

        self.assertEqual(
            response.data["base_currency"],
            "EUR",
        )

        self.assertEqual(
            response.data["target_currency"],
            "CZK",
        )

        self.assertEqual(
            response.data["rate_date"],
            "2026-08-01",
        )

    def test_goals_analytics_converts_all_amounts_to_user_currency(self):
        """
        Проверяет конвертацию целевой суммы, накоплений
        и связанных расходов в базовую валюту пользователя.
        """
        UserSettings.objects.update_or_create(
            user=self.user,
            defaults={
                "currency": UserSettings.Currency.CZK,
            },
        )

        today = timezone.localdate()

        goal = FinancialGoal.objects.create(
            user=self.user,
            title="Отпуск",
            target_amount="1000.00",
            current_amount="400.00",
            currency="EUR",
        )

        Expense.objects.create(
            user=self.user,
            title="Билет на самолёт",
            amount="10.00",
            currency="USD",
            category=self.category,
            goal=goal,
            date=today,
        )

        ExchangeRate.objects.create(
            base_currency="EUR",
            target_currency="CZK",
            rate="25.0000000000",
            date=today,
        )

        ExchangeRate.objects.create(
            base_currency="USD",
            target_currency="CZK",
            rate="22.0000000000",
            date=today,
        )

        response = self.client.get(
            "/api/v1/analytics/goals/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["currency"],
            "CZK",
        )

        self.assertEqual(
            len(response.data["goals"]),
            1,
        )

        goal_data = response.data["goals"][0]

        self.assertEqual(
            goal_data["goal"],
            "Отпуск",
        )

        self.assertEqual(
            goal_data["target_amount"],
            "25000.00",
        )

        self.assertEqual(
            goal_data["current_amount"],
            "10000.00",
        )

        self.assertEqual(
            goal_data["spent_amount"],
            "220.00",
        )

        self.assertEqual(
            goal_data["remaining_amount"],
            "15000.00",
        )

        self.assertEqual(
            goal_data["progress_percent"],
            40.0,
        )

    def test_goals_analytics_returns_error_when_exchange_rate_is_missing(self):
        """
        Проверяет, что Goals Analytics возвращает HTTP 503,
        если невозможно конвертировать валюту финансовой цели.
        """
        UserSettings.objects.update_or_create(
            user=self.user,
            defaults={
                "currency": UserSettings.Currency.CZK,
            },
        )

        today = timezone.localdate()

        FinancialGoal.objects.create(
            user=self.user,
            title="Отпуск",
            target_amount="1000.00",
            current_amount="400.00",
            currency="EUR",
        )

        response = self.client.get(
            "/api/v1/analytics/goals/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

        self.assertEqual(
            response.data["code"],
            "exchange_rate_unavailable",
        )

        self.assertEqual(
            response.data["base_currency"],
            "EUR",
        )

        self.assertEqual(
            response.data["target_currency"],
            "CZK",
        )

        self.assertEqual(
            response.data["rate_date"],
            today.isoformat(),
        )

    def test_goals_analytics_returns_zero_spent_amount_without_expenses(self):
        """
        Проверяет, что цель без связанных расходов
        возвращает нулевую сумму расходов.
        """
        UserSettings.objects.update_or_create(
            user=self.user,
            defaults={
                "currency": UserSettings.Currency.CZK,
            },
        )

        today = timezone.localdate()

        FinancialGoal.objects.create(
            user=self.user,
            title="Новый ноутбук",
            target_amount="50000.00",
            current_amount="10000.00",
            currency="CZK",
        )

        response = self.client.get(
            "/api/v1/analytics/goals/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        goal_data = response.data["goals"][0]

        self.assertEqual(
            goal_data["spent_amount"],
            "0.00",
        )

        self.assertEqual(
            goal_data["remaining_amount"],
            "40000.00",
        )

        self.assertEqual(
            goal_data["progress_percent"],
            20.0,
        )

    def test_goals_analytics_returns_error_when_expense_rate_is_missing(self):
        """
        Проверяет, что Goals Analytics возвращает HTTP 503,
        если не удаётся конвертировать связанный расход.
        """
        UserSettings.objects.update_or_create(
            user=self.user,
            defaults={
                "currency": UserSettings.Currency.CZK,
            },
        )

        today = timezone.localdate()

        goal = FinancialGoal.objects.create(
            user=self.user,
            title="Отпуск",
            target_amount="1000.00",
            current_amount="400.00",
            currency="CZK",
        )

        Expense.objects.create(
            user=self.user,
            title="Билет на самолёт",
            amount="100.00",
            currency="EUR",
            category=self.category,
            goal=goal,
            date=today,
        )

        response = self.client.get(
            "/api/v1/analytics/goals/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

        self.assertEqual(
            response.data["code"],
            "exchange_rate_unavailable",
        )

        self.assertEqual(
            response.data["base_currency"],
            "EUR",
        )

        self.assertEqual(
            response.data["target_currency"],
            "CZK",
        )

        self.assertEqual(
            response.data["rate_date"],
            today.isoformat(),
        )

    def test_goals_analytics_does_not_return_partial_results(self):
        """
        Проверяет, что при ошибке конвертации одной цели
        API не возвращает аналитику только по остальным целям.
        """
        UserSettings.objects.update_or_create(
            user=self.user,
            defaults={
                "currency": UserSettings.Currency.CZK,
            },
        )

        today = timezone.localdate()

        FinancialGoal.objects.create(
            user=self.user,
            title="Ноутбук",
            target_amount="50000.00",
            current_amount="10000.00",
            currency="CZK",
        )

        FinancialGoal.objects.create(
            user=self.user,
            title="Отпуск",
            target_amount="1000.00",
            current_amount="400.00",
            currency="EUR",
        )

        response = self.client.get(
            "/api/v1/analytics/goals/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

        self.assertEqual(
            response.data["code"],
            "exchange_rate_unavailable",
        )

        self.assertEqual(
            response.data["base_currency"],
            "EUR",
        )

        self.assertEqual(
            response.data["target_currency"],
            "CZK",
        )

        self.assertEqual(
            response.data["rate_date"],
            today.isoformat(),
        )

    def test_goals_analytics_accepts_exchange_rate_seven_days_old(self):
        """
        Проверяет, что Goals Analytics принимает курс,
        возраст которого составляет ровно семь дней.
        """
        UserSettings.objects.update_or_create(
            user=self.user,
            defaults={
                "currency": UserSettings.Currency.CZK,
            },
        )

        today = timezone.localdate()
        rate_date = today - timezone.timedelta(days=7)

        goal = FinancialGoal.objects.create(
            user=self.user,
            title="Отпуск",
            target_amount="1000.00",
            current_amount="400.00",
            currency="EUR",
        )

        ExchangeRate.objects.create(
            base_currency="EUR",
            target_currency="CZK",
            rate="25.0000000000",
            date=rate_date,
        )

        response = self.client.get(
            "/api/v1/analytics/goals/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["currency"],
            "CZK",
        )

        goal_data = response.data["goals"][0]

        self.assertEqual(
            goal_data["target_amount"],
            "25000.00",
        )

        self.assertEqual(
            goal_data["current_amount"],
            "10000.00",
        )

    def test_goals_analytics_rejects_exchange_rate_eight_days_old(self):
        """
        Проверяет, что Goals Analytics отклоняет курс,
        возраст которого составляет восемь дней.
        """
        UserSettings.objects.update_or_create(
            user=self.user,
            defaults={
                "currency": UserSettings.Currency.CZK,
            },
        )

        today = timezone.localdate()
        rate_date = today - timezone.timedelta(days=8)

        FinancialGoal.objects.create(
            user=self.user,
            title="Отпуск",
            target_amount="1000.00",
            current_amount="400.00",
            currency="EUR",
        )

        ExchangeRate.objects.create(
            base_currency="EUR",
            target_currency="CZK",
            rate="25.0000000000",
            date=rate_date,
        )

        response = self.client.get(
            "/api/v1/analytics/goals/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

        self.assertEqual(
            response.data["code"],
            "exchange_rate_unavailable",
        )

        self.assertEqual(
            response.data["base_currency"],
            "EUR",
        )

        self.assertEqual(
            response.data["target_currency"],
            "CZK",
        )

        self.assertEqual(
            response.data["rate_date"],
            today.isoformat(),
        )

    def test_monthly_analytics(self):
        """
        Verify that monthly analytics returns
        expense statistics grouped by month.
        """
        Expense.objects.create(
            user=self.user,
            title="Кофе",
            amount="80.00",
            category=self.category,
            date="2026-08-01",
        )

        response = self.client.get(
            "/api/v1/analytics/monthly/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertIn(
            "monthly_expenses",
            response.data,
        )

        self.assertEqual(
            len(response.data["monthly_expenses"]),
            1,
        )

    def test_monthly_analytics_converts_expenses_to_user_currency(self):
        """
        Проверяет, что расходы в разных валютах
        конвертируются в базовую валюту пользователя
        до группировки и суммирования по месяцам.
        """
        UserSettings.objects.update_or_create(
            user=self.user,
            defaults={
                "currency": UserSettings.Currency.CZK,
            },
        )

        Expense.objects.create(
            user=self.user,
            title="Обед",
            amount="10.00",
            currency="EUR",
            category=self.category,
            date="2026-08-01",
        )

        Expense.objects.create(
            user=self.user,
            title="Такси",
            amount="10.00",
            currency="USD",
            category=self.category,
            date="2026-08-15",
        )

        ExchangeRate.objects.create(
            base_currency="EUR",
            target_currency="CZK",
            rate="25.0000000000",
            date="2026-08-01",
        )

        ExchangeRate.objects.create(
            base_currency="USD",
            target_currency="CZK",
            rate="22.0000000000",
            date="2026-08-15",
        )

        response = self.client.get(
            "/api/v1/analytics/monthly/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["currency"],
            "CZK",
        )

        self.assertEqual(
            len(response.data["monthly_expenses"]),
            1,
        )

        self.assertEqual(
            response.data["monthly_expenses"][0]["month"],
            "2026-08",
        )

        self.assertEqual(
            response.data["monthly_expenses"][0]["total"],
            "470.00",
        )

    def test_monthly_analytics_returns_error_when_exchange_rate_is_missing(self):
        """
        Проверяет, что Monthly Analytics возвращает HTTP 503,
        если невозможно конвертировать расход.
        """
        UserSettings.objects.update_or_create(
            user=self.user,
            defaults={
                "currency": UserSettings.Currency.CZK,
            },
        )

        Expense.objects.create(
            user=self.user,
            title="Обед",
            amount="10.00",
            currency="EUR",
            category=self.category,
            date="2026-08-01",
        )

        response = self.client.get(
            "/api/v1/analytics/monthly/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

        self.assertEqual(
            response.data["code"],
            "exchange_rate_unavailable",
        )

        self.assertEqual(
            response.data["base_currency"],
            "EUR",
        )

        self.assertEqual(
            response.data["target_currency"],
            "CZK",
        )

        self.assertEqual(
            response.data["rate_date"],
            "2026-08-01",
        )

    def test_monthly_analytics_accepts_exchange_rate_seven_days_old(self):
        """
        Проверяет, что Monthly Analytics принимает курс,
        возраст которого составляет ровно семь дней.
        """
        UserSettings.objects.update_or_create(
            user=self.user,
            defaults={
                "currency": UserSettings.Currency.CZK,
            },
        )

        today = timezone.localdate()
        expense_date = today
        rate_date = expense_date - timezone.timedelta(days=7)

        Expense.objects.create(
            user=self.user,
            title="Обед",
            amount="10.00",
            currency="EUR",
            category=self.category,
            date=expense_date,
        )

        ExchangeRate.objects.create(
            base_currency="EUR",
            target_currency="CZK",
            rate="25.0000000000",
            date=rate_date,
        )

        response = self.client.get(
            "/api/v1/analytics/monthly/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["currency"],
            "CZK",
        )

        self.assertEqual(
            response.data["monthly_expenses"][0]["total"],
            "250.00",
        )

    def test_monthly_analytics_rejects_exchange_rate_eight_days_old(self):
        """
        Проверяет, что Monthly Analytics отклоняет курс,
        возраст которого составляет восемь дней.
        """
        UserSettings.objects.update_or_create(
            user=self.user,
            defaults={
                "currency": UserSettings.Currency.CZK,
            },
        )

        today = timezone.localdate()
        expense_date = today
        rate_date = expense_date - timezone.timedelta(days=8)

        Expense.objects.create(
            user=self.user,
            title="Обед",
            amount="10.00",
            currency="EUR",
            category=self.category,
            date=expense_date,
        )

        ExchangeRate.objects.create(
            base_currency="EUR",
            target_currency="CZK",
            rate="25.0000000000",
            date=rate_date,
        )

        response = self.client.get(
            "/api/v1/analytics/monthly/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

        self.assertEqual(
            response.data["code"],
            "exchange_rate_unavailable",
        )

        self.assertEqual(
            response.data["base_currency"],
            "EUR",
        )

        self.assertEqual(
            response.data["target_currency"],
            "CZK",
        )

        self.assertEqual(
            response.data["rate_date"],
            expense_date.isoformat(),
        )
