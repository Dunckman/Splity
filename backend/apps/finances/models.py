from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.conf import settings
from apps.groups.models import Group, Participant


MAX_TITLE_LENGTH = 256
MAX_DISTRIBUTION_LENGTH = 25
MAX_STATUS_LENGTH = 25


class Expense(models.Model):
    class Distribution(models.TextChoices):
        EQUAL = "equal", ""
        BY_PERCENTAGE = "by_percentage", ""
        BY_SHARES = "by_shares", ""
        BY_SPECIFIC_AMOUNTS = "by_specific_amounts", ""

    id = models.BigAutoField(
        primary_key=True,
        verbose_name="ID расхода",
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        null=False,
        blank=False,
        verbose_name="Группа",
    )
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=False,
        related_name="created_expenses",
        verbose_name="Создатель",
    )
    payer = models.ForeignKey(
        Participant,
        on_delete=models.RESTRICT,
        null=False,
        blank=False,
        verbose_name="Плательщик",
    )
    title = models.CharField(
        max_length=MAX_TITLE_LENGTH,
        null=False,
        blank=False,
        verbose_name="Название",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=False,
        blank=False,
        verbose_name="Сумма",
    )
    description = models.TextField(
        null=True,
        blank=True,
        verbose_name="Описание",
    )
    distribution = models.CharField(
        choices=Distribution.choices,
        default=Distribution.EQUAL,
        max_length=MAX_DISTRIBUTION_LENGTH,
        null=False,
        blank=False,
        verbose_name="Распределение суммы",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Время и дата создания",
    )
    occurred_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Время и дата происшествия",
    )
    is_deprecated = models.BooleanField(
        default=False,
        verbose_name="Является ли недействительным",
    )
    deprecated_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Время и дата признания недействительным",
    )
    deprecated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deprecated_expenses",
        verbose_name="Кто признал недействительным",
    )

    def clean(self):
        super().clean()

        if self.group_id is None or self.payer_id is None:
            return

        try:
            group_id = self._meta.get_field("group").to_python(self.group_id)
            payer_id = self._meta.get_field("payer").to_python(self.payer_id)
        except ValidationError:
            return  # Ошибки типов полей проверяются в clean_fields().

        belongs_to_group = Participant.objects.filter(
            pk=payer_id,
            group_id=group_id,
        ).exists()

        if not belongs_to_group:
            raise ValidationError({
                "payer": "Плательщик должен принадлежать группе расхода.",
            })

    class Meta:
        db_table = "expenses"
        verbose_name = "Расход"
        verbose_name_plural = "Расходы"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gte=Decimal("0.00")),
                name="product_amount_non_negative",
            ),
        ]


class Repayment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "В ожидании"
        ACCEPTED = "accepted", "Принято"
        REJECTED = "rejected", "Отклонено"
        CANCELED = "canceled", "Отменено"
        DEPRECATED = "deprecated", ""

    id = models.BigAutoField(
        primary_key=True,
        verbose_name="ID возмещения",
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        null=False,
        blank=False,
        verbose_name="Группа",
    )
    sender = models.ForeignKey(
        Participant,
        on_delete=models.RESTRICT,
        null=False,
        blank=False,
        related_name="sent_repayments",
        verbose_name="Должник",
    )
    recipient = models.ForeignKey(
        Participant,
        on_delete=models.RESTRICT,
        null=False,
        blank=False,
        related_name="received_repayments",
        verbose_name="Получатель",
    )
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=False,
        related_name="created_repayments",
        verbose_name="Создатель",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=False,
        blank=False,
        verbose_name="Сумма",
    )
    comment = models.TextField(
        null=False,
        blank=False,
        verbose_name="Комментарий",
    )
    status = models.CharField(
        choices=Status.choices,
        default=Status.PENDING,
        max_length=MAX_STATUS_LENGTH,
        null=False,
        blank=False,
        verbose_name="Статус",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Время и дата создания",
    )
    approved_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Время и дата подтверждения",
    )
    deprecated_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Время и дата признания недействительным",
    )
    deprecated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deprecated_repayments",
        verbose_name="Кто признал недействительным",
    )

    def clean(self):
        super().clean()

        if self.group_id is None:
            return

        errors = {}

        for field_name in ("sender", "recipient"):
            participant_id = getattr(self, f"{field_name}_id")

            if participant_id is None:
                continue  # Обязательность проверяется в clean_fields().

            belongs_to_group = Participant.objects.filter(
                pk=participant_id,
                group_id=self.group_id,
            ).exists()

            if not belongs_to_group:
                errors[field_name] = (
                    "Участник должен принадлежать группе погашения."
                )

        if errors:
            raise ValidationError(errors)

    class Meta:
        db_table = "repayments"
        verbose_name = "Возмещение"
        verbose_name_plural = "Возмещения"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name="repayment_amount_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(sender=models.F("recipient")),
                name="repayment_different_participants",
            ),
        ]


class ExpenseShare(models.Model):
    id = models.BigAutoField(
        primary_key=True,
        verbose_name="ID доли",
    )
    expense = models.ForeignKey(
        Expense,
        on_delete=models.CASCADE,
        null=False,
        blank=False,
        verbose_name="Расход",
    )
    participant = models.ForeignKey(
        Participant,
        on_delete=models.RESTRICT,
        null=False,
        blank=False,
        verbose_name="Должник",
    )
    share = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=False,
        blank=False,
        verbose_name="Доля",
    )

    def clean(self):
        super().clean()

        if self.expense_id is None or self.participant_id is None:
            return

        try:
            expense_id = self._meta.get_field("expense").to_python(self.expense_id)
            participant_id = self._meta.get_field("participant").to_python(
                self.participant_id
            )
        except ValidationError:
            return  # Ошибки типов полей проверяются в clean_fields().

        group_id = Expense.objects.filter(pk=expense_id).values_list(
            "group_id", flat=True
        ).first()

        if group_id is None:
            raise ValidationError({"expense": "Указанный расход не существует."})

        belongs_to_group = Participant.objects.filter(
            pk=participant_id,
            group_id=group_id,
        ).exists()

        if not belongs_to_group:
            raise ValidationError({
                "participant": "Участник должен принадлежать группе расхода.",
            })

    class Meta:
        db_table = "expense_shares"
        verbose_name = "Доля"
        verbose_name_plural = "Доли"

        constraints = [
            models.UniqueConstraint(
                fields=["expense", "participant"],
                name="unique_expense_participant",
            ),
            models.CheckConstraint(
                condition=models.Q(share__gte=0),
                name="expense_share_non_negative",
            ),
        ]
