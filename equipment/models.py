from django.conf import settings
from django.db import models


class Category(models.Model):
    name = models.CharField("カテゴリ名", max_length=50)

    class Meta:
        verbose_name = "カテゴリ"
        verbose_name_plural = "カテゴリ"

    def __str__(self):
        return self.name


class Equipment(models.Model):
    STATUS_CHOICES = [
        ("available", "在庫あり"),
        ("lent", "貸出中"),
    ]

    name = models.CharField("備品名", max_length=100)
    location = models.CharField("保管場所", max_length=100)
    status = models.CharField(
        "状態",
        max_length=10,
        choices=STATUS_CHOICES,
        default="available",
    )
    category = models.ForeignKey(
        Category,
        verbose_name="カテゴリ",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def current_loan(self):
        return self.loans.filter(returned_at__isnull=True).first()


class Loan(models.Model):
    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE, related_name="loans"
    )
    borrower = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="loans"
    )
    borrowed_at = models.DateTimeField("貸出日時", auto_now_add=True)
    due_date = models.DateField("返却予定日")
    returned_at = models.DateTimeField("返却日時", null=True, blank=True)

    class Meta:
        ordering = ["-borrowed_at"]
        verbose_name = "貸出履歴"
        verbose_name_plural = "貸出履歴"

    def __str__(self):
        return f"{self.equipment} / {self.borrower}"
