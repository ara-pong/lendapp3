from datetime import timedelta

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Category, Equipment, Loan


class EquipmentViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="lender", password="test-pass-123")
        self.item = Equipment.objects.create(name="ノートPC", location="職員室")

    def test_list_is_public_and_shows_equipment(self):
        response = self.client.get(reverse("equipment:list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ノートPC")
        self.assertContains(response, "職員室")
        self.assertContains(response, "在庫あり")

    def test_list_filters_by_category_and_can_show_all_equipment(self):
        category = Category.objects.create(name="電子機器")
        other_category = Category.objects.create(name="文房具")
        self.item.category = category
        self.item.save(update_fields=["category"])
        other = Equipment.objects.create(
            name="はさみ", location="倉庫", category=other_category
        )
        url = reverse("equipment:list")

        response = self.client.get(url, {"category": category.pk})
        self.assertContains(response, self.item.name)
        self.assertNotContains(response, other.name)
        self.assertContains(
            response,
            f'<option value="{category.pk}" selected>{category.name}</option>',
            html=True,
        )

        for category_id in ("", "invalid", str(other_category.pk + 1)):
            with self.subTest(category_id=category_id):
                response = self.client.get(url, {"category": category_id})
                self.assertContains(response, self.item.name)
                self.assertContains(response, other.name)
                self.assertContains(
                    response, '<option value="" selected>すべて</option>', html=True
                )

    def test_list_highlights_only_overdue_unreturned_loans(self):
        today = timezone.localdate()
        overdue = today - timedelta(days=1)
        tomorrow = today + timedelta(days=1)
        returned_due_date = today - timedelta(days=2)
        for due_date, returned_at in (
            (overdue, None),
            (today, None),
            (tomorrow, None),
            (returned_due_date, timezone.now()),
        ):
            item = Equipment.objects.create(
                name=f"確認用備品 {due_date}",
                location="倉庫",
                status="lent" if returned_at is None else "available",
            )
            Loan.objects.create(
                equipment=item,
                borrower=self.user,
                due_date=due_date,
                returned_at=returned_at,
            )

        response = self.client.get(reverse("equipment:list"))
        self.assertContains(response, '<strong style="color: red;">', count=1)
        self.assertContains(
            response, f'<strong style="color: red;">{overdue:%Y/%m/%d}</strong>',
            html=True,
        )
        self.assertContains(response, f"<td>{today:%Y/%m/%d}</td>", html=True)
        self.assertContains(response, f"<td>{tomorrow:%Y/%m/%d}</td>", html=True)
        self.assertNotContains(response, f"{returned_due_date:%Y/%m/%d}")

    def test_mutation_views_require_login(self):
        paths = [
            reverse("equipment:create"),
            reverse("equipment:update", args=[self.item.pk]),
            reverse("equipment:delete", args=[self.item.pk]),
            reverse("equipment:lend", args=[self.item.pk]),
            reverse("equipment:return", args=[self.item.pk]),
        ]

        for path in paths:
            response = self.client.post(path)
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.url.startswith("/accounts/login/"))

    def test_create_update_and_confirmed_delete(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("equipment:create"),
            {"name": "延長コード", "location": "倉庫"},
        )
        self.assertRedirects(response, reverse("equipment:list"))
        item = Equipment.objects.get(name="延長コード")

        response = self.client.post(
            reverse("equipment:update", args=[item.pk]),
            {"name": "電源コード", "location": "備品庫"},
        )
        self.assertRedirects(response, reverse("equipment:list"))
        item.refresh_from_db()
        self.assertEqual(item.name, "電源コード")
        self.assertEqual(item.location, "備品庫")

        response = self.client.get(reverse("equipment:delete", args=[item.pk]))
        self.assertEqual(response.status_code, 200)
        response = self.client.post(reverse("equipment:delete", args=[item.pk]))
        self.assertRedirects(response, reverse("equipment:list"))
        self.assertFalse(Equipment.objects.filter(pk=item.pk).exists())

    def test_lend_and_return_update_equipment(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("equipment:lend", args=[self.item.pk]))
        self.assertRedirects(response, reverse("equipment:list"))
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, "lent")
        loan = self.item.current_loan
        self.assertEqual(loan.borrower, self.user)
        self.assertEqual(loan.due_date, timezone.localdate() + timedelta(days=7))
        response = self.client.get(reverse("equipment:list"))
        self.assertContains(response, f"<td>{self.user.username}</td>", html=True)
        self.assertContains(response, f"<td>{loan.due_date:%Y/%m/%d}</td>", html=True)

        response = self.client.post(reverse("equipment:return", args=[self.item.pk]))
        self.assertRedirects(response, reverse("equipment:list"))
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, "available")
        self.assertIsNone(self.item.current_loan)
        loan.refresh_from_db()
        self.assertIsNotNone(loan.returned_at)

    def test_lend_form_shows_loan_periods_with_seven_days_selected(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("equipment:list"))

        self.assertContains(
            response,
            '<select name="loan_days">'
            '<option value="3">3日</option>'
            '<option value="7" selected>7日</option>'
            '<option value="14">14日</option>'
            '</select>',
            html=True,
        )

    def test_lend_sets_due_date_from_the_selected_loan_period(self):
        self.client.force_login(self.user)
        today = timezone.localdate()

        for days in (3, 7, 14):
            with self.subTest(days=days):
                item = Equipment.objects.create(name=f"確認用備品 {days}", location="倉庫")
                url = reverse("equipment:lend", args=[item.pk])
                response = self.client.post(url, {"loan_days": str(days)})
                self.assertRedirects(response, reverse("equipment:list"))
                item.refresh_from_db()
                self.assertEqual(item.status, "lent")
                self.assertEqual(item.current_loan.due_date, today + timedelta(days=days))

    def test_lend_rejects_invalid_loan_period_without_changing_equipment(self):
        self.client.force_login(self.user)
        url = reverse("equipment:lend", args=[self.item.pk])

        for value in ("", "0", "5", "-3", "3.0", "abc"):
            with self.subTest(value=value):
                response = self.client.post(url, {"loan_days": value})
                self.assertEqual(response.status_code, 400)
                self.item.refresh_from_db()
                self.assertEqual(self.item.status, "available")
                self.assertFalse(self.item.loans.exists())

    def test_category_is_saved_by_the_form_and_displayed(self):
        self.client.force_login(self.user)
        category = Category.objects.create(name="電子機器")
        response = self.client.post(
            reverse("equipment:update", args=[self.item.pk]),
            {
                "name": self.item.name,
                "location": self.item.location,
                "category": category.pk,
            },
        )
        self.assertRedirects(response, reverse("equipment:list"))
        self.item.refresh_from_db()
        self.assertEqual(self.item.category, category)
        self.assertContains(self.client.get(reverse("equipment:list")), "電子機器")

    def test_lend_does_not_create_a_duplicate_loan(self):
        self.client.force_login(self.user)
        lend_url = reverse("equipment:lend", args=[self.item.pk])
        self.client.post(lend_url)
        other_user = User.objects.create_user(username="another")
        self.client.force_login(other_user)
        self.assertRedirects(self.client.post(lend_url), reverse("equipment:list"))
        self.assertEqual(self.item.loans.count(), 1)
        self.assertEqual(self.item.current_loan.borrower, self.user)

    def test_my_loans_requires_login_and_shows_only_the_users_history(self):
        url = reverse("equipment:my_loans")
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")
        self.assertNotContains(self.client.get(reverse("equipment:list")), f'href="{url}"')

        self.client.force_login(self.user)
        self.assertContains(self.client.get(url), "まだ貸出がありません。")
        due_date = timezone.localdate() + timedelta(days=7)
        Loan.objects.create(
            equipment=self.item,
            borrower=self.user,
            due_date=due_date,
            returned_at=timezone.now(),
        )
        self.client.post(reverse("equipment:lend", args=[self.item.pk]))
        other_user = User.objects.create_user(username="another")
        other_item = Equipment.objects.create(name="他の人の備品", location="倉庫")
        Loan.objects.create(equipment=other_item, borrower=other_user, due_date=due_date)

        response = self.client.get(url)
        self.assertContains(response, "ノートPC", count=2)
        self.assertContains(response, "貸出中")
        self.assertContains(response, f'href="{url}"')
        self.assertNotContains(response, other_item.name)

    def test_my_loan_return_requires_post_and_csrf_and_preserves_history(self):
        self.client.force_login(self.user)
        self.client.post(reverse("equipment:lend", args=[self.item.pk]))
        loan = self.item.current_loan
        my_loans_url = reverse("equipment:my_loans")
        return_url = reverse("equipment:my_loan_return", args=[loan.pk])

        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        page = client.get(my_loans_url)
        self.assertContains(page, f'action="{return_url}"')
        self.assertEqual(client.get(return_url).status_code, 405)
        self.assertEqual(client.post(return_url).status_code, 403)
        response = client.post(return_url, HTTP_X_CSRFTOKEN=page.cookies["csrftoken"].value)
        self.assertRedirects(response, my_loans_url)

        loan.refresh_from_db()
        self.item.refresh_from_db()
        self.assertIsNotNone(loan.returned_at)
        self.assertEqual(self.item.status, "available")
        page = client.get(my_loans_url)
        self.assertContains(page, self.item.name)
        self.assertNotContains(page, f'action="{return_url}"')

    def test_my_loan_and_equipment_return_reject_another_users_loan(self):
        self.client.force_login(self.user)
        self.client.post(reverse("equipment:lend", args=[self.item.pk]))
        loan = self.item.current_loan
        my_return_url = reverse("equipment:my_loan_return", args=[loan.pk])
        equipment_return_url = reverse("equipment:return", args=[self.item.pk])

        self.client.logout()
        self.assertRedirects(
            self.client.post(my_return_url), f"{reverse('login')}?next={my_return_url}"
        )
        other_user = User.objects.create_user(username="another")
        self.client.force_login(other_user)
        self.assertNotContains(
            self.client.get(reverse("equipment:list")), f'action="{equipment_return_url}"'
        )
        self.assertEqual(self.client.post(my_return_url).status_code, 404)
        self.assertEqual(self.client.post(equipment_return_url).status_code, 403)
        loan.refresh_from_db()
        self.item.refresh_from_db()
        self.assertIsNone(loan.returned_at)
        self.assertEqual(self.item.status, "lent")

    def test_reposting_a_return_does_not_return_a_new_loan(self):
        self.client.force_login(self.user)
        lend_url = reverse("equipment:lend", args=[self.item.pk])
        self.client.post(lend_url)
        loan = self.item.current_loan
        return_url = reverse("equipment:my_loan_return", args=[loan.pk])
        self.client.post(return_url)
        loan.refresh_from_db()
        returned_at = loan.returned_at

        self.client.post(lend_url)
        current_loan = self.item.current_loan
        self.assertNotEqual(current_loan.pk, loan.pk)
        self.assertRedirects(self.client.post(return_url), reverse("equipment:my_loans"))
        self.item.refresh_from_db()
        loan.refresh_from_db()
        current_loan.refresh_from_db()
        self.assertEqual(loan.returned_at, returned_at)
        self.assertIsNone(current_loan.returned_at)
        self.assertEqual(self.item.status, "lent")

    def test_equipment_history_requires_login_and_missing_equipment_returns_404(self):
        url = reverse("equipment:history", args=[self.item.pk])
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")
        self.assertNotContains(self.client.get(reverse("equipment:list")), f'href="{url}"')

        self.client.force_login(self.user)
        missing_url = reverse("equipment:history", args=[9999])
        self.assertEqual(self.client.get(missing_url).status_code, 404)

    def test_equipment_history_shows_only_the_selected_equipment(self):
        borrower = User.objects.create_user(username="history_borrower")
        other_borrower = User.objects.create_user(username="other_borrower")
        other_item = Equipment.objects.create(name="はさみ", location="倉庫")
        due_date = timezone.localdate() + timedelta(days=7)
        loan = Loan.objects.create(
            equipment=self.item,
            borrower=borrower,
            due_date=due_date,
            returned_at=timezone.now(),
        )
        Loan.objects.create(equipment=self.item, borrower=borrower, due_date=due_date)
        Loan.objects.create(equipment=other_item, borrower=other_borrower, due_date=due_date)

        self.client.force_login(self.user)
        response = self.client.get(reverse("equipment:history", args=[self.item.pk]))
        self.assertContains(response, "ノートPCの貸出履歴")
        self.assertContains(response, borrower.username, count=2)
        self.assertContains(response, f"{timezone.localtime(loan.borrowed_at):%Y/%m/%d %H:%M}")
        self.assertContains(response, f"{loan.due_date:%Y/%m/%d}")
        self.assertContains(response, f"{timezone.localtime(loan.returned_at):%Y/%m/%d %H:%M}")
        self.assertContains(response, "貸出中")
        self.assertNotContains(response, other_borrower.username)

    def test_equipment_history_links_and_empty_message(self):
        self.client.force_login(self.user)
        list_url = reverse("equipment:list")
        history_url = reverse("equipment:history", args=[self.item.pk])
        self.assertContains(self.client.get(list_url), f'href="{history_url}"')

        response = self.client.get(history_url)
        self.assertContains(response, "この備品にはまだ貸出履歴がありません。")
        self.assertContains(response, f'<a href="{list_url}">備品一覧に戻る</a>', html=True)

    def test_category_management_requires_login(self):
        category = Category.objects.create(name="確認用カテゴリ")
        list_url = reverse("equipment:category_list")
        paths = [
            (self.client.get, list_url),
            (self.client.get, reverse("equipment:category_create")),
            (self.client.post, reverse("equipment:category_create")),
            (self.client.get, reverse("equipment:category_update", args=[category.pk])),
            (self.client.post, reverse("equipment:category_update", args=[category.pk])),
            (self.client.get, reverse("equipment:category_delete", args=[category.pk])),
            (self.client.post, reverse("equipment:category_delete", args=[category.pk])),
        ]
        for request_method, url in paths:
            with self.subTest(method=request_method.__name__, url=url):
                response = request_method(url)
                self.assertRedirects(response, f"{reverse('login')}?next={url}")

        self.assertNotContains(
            self.client.get(reverse("equipment:list")), f'href="{list_url}"'
        )

    def test_category_can_be_created_edited_and_listed(self):
        self.client.force_login(self.user)
        list_url = reverse("equipment:category_list")
        create_url = reverse("equipment:category_create")
        self.assertContains(self.client.get(reverse("equipment:list")), f'href="{list_url}"')
        self.assertContains(self.client.get(list_url), "カテゴリがまだ登録されていません。")
        self.assertContains(self.client.get(create_url), "カテゴリの登録")

        response = self.client.post(create_url, {"name": ""})
        self.assertFalse(response.context["form"].is_valid())
        self.assertFalse(Category.objects.exists())

        response = self.client.post(create_url, {"name": "電子機器"})
        self.assertRedirects(response, list_url)
        category = Category.objects.get(name="電子機器")
        self.assertContains(self.client.get(list_url), category.name)

        edit_url = reverse("equipment:category_update", args=[category.pk])
        self.assertContains(self.client.get(edit_url), 'value="電子機器"')
        response = self.client.post(edit_url, {"name": "情報機器"})
        self.assertRedirects(response, list_url)
        category.refresh_from_db()
        self.assertEqual(category.name, "情報機器")
        self.assertContains(self.client.get(list_url), "情報機器")

    def test_category_delete_requires_confirmation_and_preserves_equipment(self):
        self.client.force_login(self.user)
        category = Category.objects.create(name="確認用カテゴリ")
        self.item.category = category
        self.item.save(update_fields=["category"])
        url = reverse("equipment:category_delete", args=[category.pk])

        response = self.client.get(url)
        self.assertContains(response, "削除の確認")
        self.assertContains(response, category.name)
        self.assertTrue(Category.objects.filter(pk=category.pk).exists())

        response = self.client.post(url)
        self.assertRedirects(response, reverse("equipment:category_list"))
        self.assertFalse(Category.objects.filter(pk=category.pk).exists())
        self.item.refresh_from_db()
        self.assertIsNone(self.item.category_id)
        self.assertContains(self.client.get(reverse("equipment:list")), self.item.name)

    def test_missing_category_returns_404(self):
        self.client.force_login(self.user)
        for name in ("category_update", "category_delete"):
            with self.subTest(name=name):
                self.assertEqual(
                    self.client.get(reverse(f"equipment:{name}", args=[9999])).status_code,
                    404,
                )

    def test_login_and_logout_redirect_to_equipment_list(self):
        response = self.client.post(
            reverse("login"),
            {"username": "lender", "password": "test-pass-123"},
        )
        self.assertRedirects(response, reverse("equipment:list"))

        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("equipment:list"))

    def test_lend_requires_csrf_and_logout_is_post_only(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        response = client.get(reverse("equipment:list"))
        csrf_token = response.cookies["csrftoken"].value
        lend_url = reverse("equipment:lend", args=[self.item.pk])

        self.assertEqual(client.post(lend_url).status_code, 403)
        self.assertEqual(
            client.post(lend_url, HTTP_X_CSRFTOKEN=csrf_token).status_code,
            302,
        )
        self.assertEqual(client.get(reverse("logout")).status_code, 405)

    def test_missing_equipment_returns_404(self):
        self.client.force_login(self.user)
        for name in ("update", "delete"):
            response = self.client.get(reverse(f"equipment:{name}", args=[9999]))
            self.assertEqual(response.status_code, 404)
        for name in ("lend", "return"):
            response = self.client.post(reverse(f"equipment:{name}", args=[9999]))
            self.assertEqual(response.status_code, 404)
