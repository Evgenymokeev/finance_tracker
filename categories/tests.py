from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase

from categories.models import Category


class CategoryAPITests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="testuser",
            password="testpass123",
        )
        self.client.force_authenticate(user=self.user)
        self.url = "/api/v1/categories/"

    def test_create_category(self):
        """
        Проверяет создание категории расходов без явного указания type.

        Это сохраняет совместимость со старыми клиентами API:
        если type не передан, категория должна считаться расходной.
        """
        response = self.client.post(
            self.url,
            {"name": "Спорт"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], "Спорт")
        self.assertEqual(response.data["type"], Category.Type.EXPENSE)

    def test_create_income_category(self):
        """Проверяет создание категории доходов."""
        response = self.client.post(
            self.url,
            {
                "name": "Зарплата",
                "type": Category.Type.INCOME,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], "Зарплата")
        self.assertEqual(response.data["type"], Category.Type.INCOME)

    def test_list_categories(self):
        """Проверяет получение списка категорий текущего пользователя."""
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_same_name_allowed_for_different_types(self):
        """
        Одно название разрешено одновременно для категории доходов
        и категории расходов.
        """
        expense_response = self.client.post(
            self.url,
            {
                "name": "Зарплата",
                "type": Category.Type.EXPENSE,
            },
            format="json",
        )

        income_response = self.client.post(
            self.url,
            {
                "name": "Зарплата",
                "type": Category.Type.INCOME,
            },
            format="json",
        )

        self.assertEqual(
            expense_response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            income_response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            expense_response.data["type"],
            Category.Type.EXPENSE,
        )
        self.assertEqual(
            income_response.data["type"],
            Category.Type.INCOME,
        )

    def test_duplicate_category_for_same_type_is_rejected(self):
        """
        Проверяет, что нельзя создать две категории с одинаковым
        названием в пределах одного типа без учёта регистра.
        """
        first_response = self.client.post(
            self.url,
            {
                "name": "Спорт",
                "type": Category.Type.EXPENSE,
            },
            format="json",
        )

        second_response = self.client.post(
            self.url,
            {
                "name": "спорт",
                "type": Category.Type.EXPENSE,
            },
            format="json",
        )

        self.assertEqual(
            first_response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            second_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_filter_categories_by_type(self):
        """Проверяет фильтрацию категорий по типу."""
        Category.objects.create(
            user=self.user,
            name="Продукты",
            type=Category.Type.EXPENSE,
        )
        Category.objects.create(
            user=self.user,
            name="Зарплата",
            type=Category.Type.INCOME,
        )

        response = self.client.get(
            self.url,
            {"type": Category.Type.INCOME},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # API использует пагинацию, поэтому сами категории
        # находятся внутри ключа results.
        categories = response.data["results"]

        self.assertTrue(categories)

        self.assertTrue(
            all(
                category["type"] == Category.Type.INCOME
                for category in categories
            )
        )
        self.assertTrue(
            any(
                category["name"] == "Зарплата"
                for category in categories
            )
        )

    def test_user_can_only_see_own_categories(self):
        """Проверяет, что пользователь не видит чужие категории."""
        another_user = User.objects.create_user(
            username="anotheruser",
            password="testpass123",
        )

        Category.objects.create(
            user=another_user,
            name="Чужая категория",
            type=Category.Type.INCOME,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        categories = response.data["results"]

        category_names = [
            category["name"]
            for category in categories
        ]

        self.assertNotIn("Чужая категория", category_names)

    def test_update_category_type(self):
        """Проверяет изменение типа существующей категории."""
        category = Category.objects.create(
            user=self.user,
            name="Дополнительная категория",
            type=Category.Type.EXPENSE,
        )

        response = self.client.patch(
            f"{self.url}{category.id}/",
            {"type": Category.Type.INCOME},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["type"], Category.Type.INCOME)

        category.refresh_from_db()
        self.assertEqual(category.type, Category.Type.INCOME)

    def test_update_category_rejects_duplicate_name_for_same_type(self):
        """Проверяет запрет дубликата при изменении типа категории."""
        Category.objects.create(
            user=self.user,
            name="Зарплата",
            type=Category.Type.INCOME,
        )

        category = Category.objects.create(
            user=self.user,
            name="Дополнительная категория",
            type=Category.Type.EXPENSE,
        )

        response = self.client.patch(
            f"{self.url}{category.id}/",
            {
                "name": "Зарплата",
                "type": Category.Type.INCOME,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        category.refresh_from_db()
        self.assertEqual(category.name, "Дополнительная категория")
        self.assertEqual(category.type, Category.Type.EXPENSE)
