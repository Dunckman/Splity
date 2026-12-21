from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.finances.models import Expense, Repayment
from .models import Group, GroupEvent, Invitation, Participant


class GroupEventValidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.user = user_model.objects.create(username="event_author")
        cls.second_user = user_model.objects.create(username="second_participant")
        cls.invited_user = user_model.objects.create(username="invited_user")
        cls.group = Group.objects.create(creator=cls.user, title="First group")
        cls.other_group = Group.objects.create(creator=cls.user, title="Other group")
        cls.targets = cls._create_targets(cls.group)
        cls.other_targets = cls._create_targets(cls.other_group)

    @classmethod
    def _create_targets(cls, group):
        participant = Participant.objects.create(
            group=group, user=cls.user, name="First participant"
        )
        second_participant = Participant.objects.create(
            group=group, user=cls.second_user, name="Second participant"
        )
        anonymous_participant = Participant.objects.create(
            group=group, name="Invited participant"
        )
        invitation = Invitation.objects.create(
            participant=anonymous_participant,
            recipient=cls.invited_user,
            sender=cls.user,
        )
        expense = Expense.objects.create(
            group=group,
            creator=cls.user,
            payer=participant,
            title="Dinner",
            amount=Decimal("100.00"),
        )
        repayment = Repayment.objects.create(
            group=group,
            creator=cls.second_user,
            sender=second_participant,
            recipient=participant,
            amount=Decimal("10.00"),
            comment="-",
        )
        return {
            "group": group,
            "participant": participant,
            "invitation": invitation,
            "expense": expense,
            "repayment": repayment,
        }

    def make_event(self, target, **overrides):
        fields = {
            "group": self.group,
            "actor": self.user,
            "target": target,
            "action": GroupEvent.Action.CREATED,
        }
        fields.update(overrides)
        return GroupEvent(**fields)

    def test_all_supported_target_types_accept_their_group(self):
        for name, target in self.targets.items():
            with self.subTest(target=name):
                self.make_event(target).full_clean()

    def test_all_supported_target_types_reject_another_group(self):
        for name, target in self.other_targets.items():
            with self.subTest(target=name):
                with self.assertRaises(ValidationError) as error:
                    self.make_event(target).full_clean()
                self.assertIn("object_id", error.exception.message_dict)

    def test_new_event_requires_an_existing_target(self):
        event = GroupEvent(
            group=self.group,
            actor=self.user,
            object_type=ContentType.objects.get_for_model(Expense),
            object_id=999999,
            action=GroupEvent.Action.CREATED,
        )
        with self.assertRaises(ValidationError) as error:
            event.full_clean()
        self.assertIn("object_id", error.exception.message_dict)

    def test_invalid_content_types_report_validation_errors(self):
        for content_type_id in (999999, "invalid"):
            with self.subTest(content_type_id=content_type_id):
                event = GroupEvent(
                    group=self.group,
                    actor=self.user,
                    object_type_id=content_type_id,
                    object_id=1,
                    action=GroupEvent.Action.CREATED,
                )
                with self.assertRaises(ValidationError) as error:
                    event.full_clean()
                self.assertIn("object_type", error.exception.message_dict)

    def test_invalid_target_id_reports_a_validation_error(self):
        event = self.make_event(self.targets["expense"])
        event.object_id = "invalid"
        with self.assertRaises(ValidationError) as error:
            event.full_clean()
        self.assertIn("object_id", error.exception.message_dict)

    def test_unsupported_target_type_is_rejected(self):
        with self.assertRaises(ValidationError) as error:
            self.make_event(self.user).full_clean()
        self.assertIn("object_type", error.exception.message_dict)

    def test_disallowed_action_is_rejected(self):
        event = self.make_event(
            self.targets["expense"], action=GroupEvent.Action.ACCEPTED
        )
        with self.assertRaises(ValidationError) as error:
            event.full_clean()
        self.assertIn("action", error.exception.message_dict)

    def test_stored_event_survives_target_deletion_without_retargeting(self):
        expense = self.targets["expense"]
        event = self.make_event(expense)
        event.full_clean()
        event.save()
        expense.delete()

        event.refresh_from_db()
        event.full_clean()

        event.object_id = 999999
        with self.assertRaises(ValidationError) as error:
            event.full_clean()
        self.assertIn("object_id", error.exception.message_dict)

    def test_missing_required_references_report_validation_errors(self):
        event = GroupEvent(actor=self.user, action=GroupEvent.Action.CREATED)
        with self.assertRaises(ValidationError) as error:
            event.full_clean()
        for field_name in ("group", "object_type", "object_id"):
            self.assertIn(field_name, error.exception.message_dict)
