from decimal import Decimal
from django.contrib.auth.models import User

from rest_framework import status
from rest_framework.test import APITestCase

from categories.models import Category
from incomes.models import Income
from django.test import TestCase
from incomes.services import create_income
from expenses.models import Expense


class IncomeAPITest(APITestCase):

    def get_income_category(self, user, name):
        """
        Получает категорию доходов пользователя
        или создаёт её, если она ещё отсутствует.
        """
        category, _ = Category.objects.get_or_create(
            user=user,
            name=name,
            type=Category.Type.INCOME,
        )
        return category

    def setUp(self):
        self.user = User.objects.create_user(
            username="testuser",
            password="testpass123",
        )

        self.category = self.get_income_category(
            user=self.user,
            name="Зарплата",
        )

        self.client.force_authenticate(
            user=self.user
        )

    # =========================================================
    # CREATE
    # =========================================================

    def test_create_income(self):
        data = {
            "title": "Зарплата",
            "amount": "50000.00",
            "category": self.category.id,
            "date": "2026-12-01",
            "description": "Месячная зарплата",
        }

        response = self.client.post(
            "/api/v1/incomes/",
            data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            Income.objects.count(),
            1,
        )

        income = Income.objects.first()

        self.assertEqual(income.user, self.user)
        self.assertEqual(
            income.amount,
            Decimal("50000.00"),
        )
        self.assertEqual(income.currency, "CZK")
        self.assertEqual(income.category, self.category)

    def test_create_income_with_currency(self):
        response = self.client.post(
            "/api/v1/incomes/",
            {
                "title": "Freelance",
                "amount": "250.00",
                "currency": "EUR",
                "category": self.category.id,
                "date": "2026-12-02",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            response.data["currency"],
            "EUR",
        )

        income = Income.objects.get(
            id=response.data["id"]
        )

        self.assertEqual(income.currency, "EUR")

    def test_create_income_with_invalid_currency(self):
        response = self.client.post(
            "/api/v1/incomes/",
            {
                "title": "Freelance",
                "amount": "250.00",
                "currency": "GBP",
                "category": self.category.id,
                "date": "2026-12-02",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("currency", response.data)

        self.assertEqual(
            Income.objects.count(),
            0,
        )

    # =========================================================
    # VALIDATION
    # =========================================================

    def test_cannot_create_income_with_zero_amount(self):
        response = self.client.post(
            "/api/v1/incomes/",
            {
                "title": "Зарплата",
                "amount": "0.00",
                "category": self.category.id,
                "date": "2026-12-01",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("amount", response.data)

        self.assertEqual(
            Income.objects.count(),
            0,
        )

    def test_cannot_create_income_with_negative_amount(self):
        response = self.client.post(
            "/api/v1/incomes/",
            {
                "title": "Зарплата",
                "amount": "-100.00",
                "category": self.category.id,
                "date": "2026-12-01",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("amount", response.data)

        self.assertEqual(
            Income.objects.count(),
            0,
        )

    def test_cannot_create_income_with_short_title(self):
        response = self.client.post(
            "/api/v1/incomes/",
            {
                "title": "AB",
                "amount": "100.00",
                "category": self.category.id,
                "date": "2026-12-01",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("title", response.data)

        self.assertEqual(
            Income.objects.count(),
            0,
        )

    def test_income_title_is_trimmed(self):
        response = self.client.post(
            "/api/v1/incomes/",
            {
                "title": "  Зарплата  ",
                "amount": "100.00",
                "category": self.category.id,
                "date": "2026-12-01",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            response.data["title"],
            "Зарплата",
        )


    # =========================================================
    # CATEGORY VALIDATION
    # =========================================================

    def test_cannot_create_income_with_foreign_category(self):
        second_user = User.objects.create_user(
            username="seconduser",
            password="testpass123",
        )

        foreign_category = self.get_income_category(
            user=second_user,
            name="Чужая зарплата",
        )

        response = self.client.post(
            "/api/v1/incomes/",
            {
                "title": "Зарплата",
                "amount": "50000.00",
                "category": foreign_category.id,
                "date": "2026-12-01",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            Income.objects.count(),
            0,
        )

    def test_cannot_create_income_with_expense_category(self):
        expense_category, _ = Category.objects.get_or_create(
            user=self.user,
            name="Транспорт",
            type=Category.Type.EXPENSE,
        )

        response = self.client.post(
            "/api/v1/incomes/",
            {
                "title": "Зарплата",
                "amount": "50000.00",
                "category": expense_category.id,
                "date": "2026-12-01",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            Income.objects.count(),
            0,
        )


    # =========================================================
    # AUTHENTICATION
    # =========================================================

    def test_unauthorized_user_cannot_create_income(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(
            "/api/v1/incomes/",
            {
                "title": "Зарплата",
                "amount": "50000.00",
                "category": self.category.id,
                "date": "2026-12-01",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.assertEqual(
            Income.objects.count(),
            0,
        )


    # =========================================================
    # USER DATA ISOLATION
    # =========================================================

    def test_user_sees_only_own_incomes(self):
        second_user = User.objects.create_user(
            username="seconduser",
            password="testpass123",
        )

        second_category = self.get_income_category(
            user=second_user,
            name="Зарплата",
        )

        Income.objects.create(
            user=self.user,
            title="Моя зарплата",
            amount=Decimal("50000.00"),
            currency="CZK",
            category=self.category,
            date="2026-12-01",
        )

        Income.objects.create(
            user=second_user,
            title="Чужая зарплата",
            amount=Decimal("70000.00"),
            currency="CZK",
            category=second_category,
            date="2026-12-01",
        )

        response = self.client.get(
            "/api/v1/incomes/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["count"],
            1,
        )

        self.assertEqual(
            response.data["results"][0]["title"],
            "Моя зарплата",
        )

    def test_user_cannot_retrieve_foreign_income(self):
        second_user = User.objects.create_user(
            username="seconduser",
            password="testpass123",
        )

        second_category = self.get_income_category(
            user=second_user,
            name="Зарплата",
        )

        foreign_income = Income.objects.create(
            user=second_user,
            title="Чужая зарплата",
            amount=Decimal("70000.00"),
            currency="CZK",
            category=second_category,
            date="2026-12-01",
        )

        response = self.client.get(
            f"/api/v1/incomes/{foreign_income.id}/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_user_cannot_update_foreign_income(self):
        second_user = User.objects.create_user(
            username="seconduser",
            password="testpass123",
        )

        second_category = self.get_income_category(
            user=second_user,
            name="Зарплата",
        )

        foreign_income = Income.objects.create(
            user=second_user,
            title="Чужая зарплата",
            amount=Decimal("70000.00"),
            currency="CZK",
            category=second_category,
            date="2026-12-01",
        )

        response = self.client.patch(
            f"/api/v1/incomes/{foreign_income.id}/",
            {
                "title": "Изменённая зарплата",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        foreign_income.refresh_from_db()

        self.assertEqual(
            foreign_income.title,
            "Чужая зарплата",
        )

        self.assertEqual(
            foreign_income.amount,
            Decimal("70000.00"),
        )

    def test_user_cannot_delete_foreign_income(self):
        second_user = User.objects.create_user(
            username="seconduser",
            password="testpass123",
        )

        second_category = self.get_income_category(
            user=second_user,
            name="Зарплата",
        )

        foreign_income = Income.objects.create(
            user=second_user,
            title="Чужая зарплата",
            amount=Decimal("70000.00"),
            currency="CZK",
            category=second_category,
            date="2026-12-01",
        )

        response = self.client.delete(
            f"/api/v1/incomes/{foreign_income.id}/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.assertTrue(
            Income.objects.filter(
                id=foreign_income.id,
                user=second_user,
            ).exists()
        )


    # =========================================================
    # FILTERS
    # =========================================================

    def test_filter_incomes_by_date_range(self):
        Income.objects.create(
            user=self.user,
            title="Январская зарплата",
            amount=Decimal("50000.00"),
            currency="CZK",
            category=self.category,
            date="2026-01-15",
        )

        Income.objects.create(
            user=self.user,
            title="Февральская зарплата",
            amount=Decimal("52000.00"),
            currency="CZK",
            category=self.category,
            date="2026-02-15",
        )

        Income.objects.create(
            user=self.user,
            title="Мартовская зарплата",
            amount=Decimal("55000.00"),
            currency="CZK",
            category=self.category,
            date="2026-03-15",
        )

        response = self.client.get(
            "/api/v1/incomes/",
            {
                "date_from": "2026-02-01",
                "date_to": "2026-02-28",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["count"],
            1,
        )

        self.assertEqual(
            response.data["results"][0]["title"],
            "Февральская зарплата",
        )

    def test_filter_incomes_by_amount_range(self):
        Income.objects.create(
            user=self.user,
            title="Небольшой доход",
            amount=Decimal("10000.00"),
            currency="CZK",
            category=self.category,
            date="2026-02-15",
        )

        Income.objects.create(
            user=self.user,
            title="Средний доход",
            amount=Decimal("30000.00"),
            currency="CZK",
            category=self.category,
            date="2026-02-15",
        )

        Income.objects.create(
            user=self.user,
            title="Большой доход",
            amount=Decimal("60000.00"),
            currency="CZK",
            category=self.category,
            date="2026-02-15",
        )

        response = self.client.get(
            "/api/v1/incomes/",
            {
                "amount_from": "20000",
                "amount_to": "40000",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["count"],
            1,
        )

        self.assertEqual(
            response.data["results"][0]["title"],
            "Средний доход",
        )

    def test_filter_incomes_by_category(self):
        freelance_category = self.get_income_category(
            user=self.user,
            name="Фриланс",
        )

        Income.objects.create(
            user=self.user,
            title="Основная зарплата",
            amount=Decimal("50000.00"),
            currency="CZK",
            category=self.category,
            date="2026-02-15",
        )

        Income.objects.create(
            user=self.user,
            title="Доход от фриланса",
            amount=Decimal("15000.00"),
            currency="CZK",
            category=freelance_category,
            date="2026-02-15",
        )

        response = self.client.get(
            "/api/v1/incomes/",
            {
                "category": freelance_category.id,
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["count"],
            1,
        )

        self.assertEqual(
            response.data["results"][0]["title"],
            "Доход от фриланса",
        )

    def test_filter_incomes_by_multiple_parameters(self):
        freelance_category = self.get_income_category(
            user=self.user,
            name="Фриланс",
        )

        # Подходит по всем условиям.
        Income.objects.create(
            user=self.user,
            title="Подходящий доход",
            amount=Decimal("30000.00"),
            currency="CZK",
            category=freelance_category,
            date="2026-02-15",
        )

        # Не подходит по категории.
        Income.objects.create(
            user=self.user,
            title="Другая категория",
            amount=Decimal("30000.00"),
            currency="CZK",
            category=self.category,
            date="2026-02-15",
        )

        # Не подходит по сумме.
        Income.objects.create(
            user=self.user,
            title="Слишком большая сумма",
            amount=Decimal("60000.00"),
            currency="CZK",
            category=freelance_category,
            date="2026-02-15",
        )

        # Не подходит по дате.
        Income.objects.create(
            user=self.user,
            title="Другая дата",
            amount=Decimal("30000.00"),
            currency="CZK",
            category=freelance_category,
            date="2026-04-15",
        )

        response = self.client.get(
            "/api/v1/incomes/",
            {
                "category": freelance_category.id,
                "date_from": "2026-02-01",
                "date_to": "2026-02-28",
                "amount_from": "20000",
                "amount_to": "40000",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["count"],
            1,
        )

        self.assertEqual(
            response.data["results"][0]["title"],
            "Подходящий доход",
        )

    def test_user_can_update_own_income(self):
        income = Income.objects.create(
            user=self.user,
            title="Старая зарплата",
            amount=Decimal("50000.00"),
            currency="CZK",
            category=self.category,
            date="2026-12-01",
        )

        response = self.client.patch(
            f"/api/v1/incomes/{income.id}/",
            {
                "title": "Новая зарплата",
                "amount": "55000.00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        income.refresh_from_db()

        self.assertEqual(
            income.title,
            "Новая зарплата",
        )

        self.assertEqual(
            income.amount,
            Decimal("55000.00"),
        )

        self.assertEqual(
            income.user,
            self.user,
        )

    def test_user_can_delete_own_income(self):
        income = Income.objects.create(
            user=self.user,
            title="Временный доход",
            amount=Decimal("10000.00"),
            currency="CZK",
            category=self.category,
            date="2026-12-01",
        )

        response = self.client.delete(
            f"/api/v1/incomes/{income.id}/",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            Income.objects.filter(
                id=income.id,
                user=self.user,
            ).exists()
        )

    def test_income_list_pagination(self):
        for number in range(7):
            Income.objects.create(
                user=self.user,
                title=f"Доход {number}",
                amount=Decimal("1000.00"),
                currency="CZK",
                category=self.category,
                date="2026-12-01",
            )

        first_response = self.client.get(
            "/api/v1/incomes/",
        )

        self.assertEqual(
            first_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            first_response.data["count"],
            7,
        )

        self.assertEqual(
            len(first_response.data["results"]),
            5,
        )

        self.assertIsNotNone(
            first_response.data["next"],
        )

        second_response = self.client.get(
            first_response.data["next"],
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            len(second_response.data["results"]),
            2,
        )

        self.assertIsNone(
            second_response.data["next"],
        )

    def test_creating_income_does_not_create_expense(self):
        response = self.client.post(
            "/api/v1/incomes/",
            {
                "title": "Зарплата",
                "amount": "50000.00",
                "category": self.category.id,
                "date": "2026-12-01",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            Income.objects.count(),
            1,
        )

        self.assertEqual(
            Expense.objects.count(),
            0,
        )

class IncomeServiceTest(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="serviceuser",
            password="testpass123",
        )

        self.category, _ = Category.objects.get_or_create(
            user=self.user,
            name="Зарплата",
            type=Category.Type.INCOME,
        )

    def test_create_income_rejects_negative_amount(self):
        with self.assertRaises(ValueError):
            create_income(
                user=self.user,
                title="Зарплата",
                amount="-1000.00",
                category=self.category,
                date="2026-12-01",
            )

        self.assertEqual(
            Income.objects.count(),
            0,
        )

    def test_create_income_rejects_foreign_category(self):
        second_user = User.objects.create_user(
            username="anotheruser",
            password="testpass123",
        )

        foreign_category, _ = Category.objects.get_or_create(
            user=second_user,
            name="Зарплата",
            type=Category.Type.INCOME,
        )

        with self.assertRaises(ValueError):
            create_income(
                user=self.user,
                title="Зарплата",
                amount="50000.00",
                category=foreign_category,
                date="2026-12-01",
            )

        self.assertEqual(
            Income.objects.count(),
            0,
        )

    def test_create_income_rejects_expense_category(self):
        expense_category, _ = Category.objects.get_or_create(
            user=self.user,
            name="Транспорт",
            type=Category.Type.EXPENSE,
        )

        with self.assertRaises(ValueError):
            create_income(
                user=self.user,
                title="Зарплата",
                amount="50000.00",
                category=expense_category,
                date="2026-12-01",
            )

        self.assertEqual(
            Income.objects.count(),
            0,
        )

    def test_create_income_successfully(self):
        income = create_income(
            user=self.user,
            title="Зарплата",
            amount="50000.50",
            category=self.category,
            date="2026-12-01",
            description="Месячная зарплата",
            currency="EUR",
        )

        self.assertIsInstance(income, Income)

        self.assertEqual(income.user, self.user)
        self.assertEqual(income.category, self.category)
        self.assertEqual(income.amount, Decimal("50000.50"))
        self.assertEqual(income.currency, "EUR")
        self.assertEqual(income.date.isoformat(), "2026-12-01")
        self.assertEqual(income.description, "Месячная зарплата")

        self.assertEqual(
            Income.objects.count(),
            1,
        )
