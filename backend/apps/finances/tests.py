from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.groups.models import Group, Participant
from .models import Expense, ExpenseShare


class ExpenseGroupValidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create(username="expense_author")
        cls.group = Group.objects.create(creator=cls.user, title="First group")
        cls.other_group = Group.objects.create(creator=cls.user, title="Other group")
        cls.participant = Participant.objects.create(
            group=cls.group, user=cls.user, name="Participant"
        )
        cls.other_participant = Participant.objects.create(
            group=cls.other_group, user=cls.user, name="Other participant"
        )
        cls.expense = Expense.objects.create(
            group=cls.group,
            creator=cls.user,
            payer=cls.participant,
            title="Dinner",
            amount=Decimal("100.00"),
        )

    def test_expense_requires_payer_from_its_group(self):
        expense = Expense(
            group=self.group,
            creator=self.user,
            payer=self.participant,
            title="Tickets",
            amount=Decimal("50.00"),
        )
        expense.full_clean()

        expense.payer = self.other_participant
        with self.assertRaises(ValidationError) as error:
            expense.full_clean()
        self.assertIn("payer", error.exception.message_dict)

    def test_share_requires_participant_from_expense_group(self):
        share = ExpenseShare(
            expense=self.expense,
            participant=self.participant,
            share=Decimal("1.00"),
        )
        share.full_clean()

        share.participant = self.other_participant
        with self.assertRaises(ValidationError) as error:
            share.full_clean()
        self.assertIn("participant", error.exception.message_dict)

    def test_missing_references_report_validation_errors(self):
        cases = [
            (
                Expense(
                    group=self.group,
                    creator=self.user,
                    payer_id=999999,
                    title="Missing payer",
                    amount=Decimal("50.00"),
                ),
                "payer",
            ),
            (
                ExpenseShare(
                    expense_id=999999,
                    participant=self.participant,
                    share=Decimal("1.00"),
                ),
                "expense",
            ),
            (
                ExpenseShare(
                    expense=self.expense,
                    participant_id=999999,
                    share=Decimal("1.00"),
                ),
                "participant",
            ),
        ]
        for instance, field_name in cases:
            with self.subTest(model=type(instance).__name__, field=field_name):
                with self.assertRaises(ValidationError) as error:
                    instance.full_clean()
                self.assertIn(field_name, error.exception.message_dict)

    def test_invalid_reference_types_report_validation_errors(self):
        expense = Expense(
            group=self.group,
            creator=self.user,
            payer_id="invalid",
            title="Invalid payer",
            amount=Decimal("50.00"),
        )
        share = ExpenseShare(
            expense_id="invalid",
            participant=self.participant,
            share=Decimal("1.00"),
        )
        for instance in (expense, share):
            with self.subTest(model=type(instance).__name__):
                with self.assertRaises(ValidationError):
                    instance.full_clean()
