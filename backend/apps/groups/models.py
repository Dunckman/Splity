from django.db import models
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError


MAX_TITLE_LENGTH = 256
MAX_NAME_LENGTH = 50
MAX_STATUS_LENGTH = 10
MAX_ACTION_LENGTH = 25


class Group(models.Model):
    id = models.BigAutoField(
        primary_key=True,
        verbose_name="ID группы"
    )
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=False,
        verbose_name="Создатель",
    )
    title = models.CharField(
        max_length=MAX_TITLE_LENGTH,
        null=False,
        blank=False,
        verbose_name="Название",
    )
    description = models.TextField(
        null=True,
        blank=True,
        verbose_name="Описание",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата создания",
    )

    class Meta:
        db_table = "groups"
        verbose_name = "Группа"
        verbose_name_plural = "Группы"


class Participant(models.Model):
    id = models.BigAutoField(
        primary_key=True,
        verbose_name="ID участника",
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        null=False,
        blank=False,
        verbose_name="Группа",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Пользователь",
    )
    name = models.CharField(
        max_length=MAX_NAME_LENGTH,
        null=False,
        blank=False,
        verbose_name="Имя",
    )
    is_admin = models.BooleanField(
        default=False,
        verbose_name="Является ли админом",
    )
    is_member = models.BooleanField(
        default=True,
        verbose_name="Является ли участником",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Время и дата создания",
    )
    leave_requested_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Время и дата запроса на выход из группы",
    )

    class Meta:
        db_table = "participants"
        verbose_name = "Участник группы"
        verbose_name_plural = "Участники группы"

        constraints = [
            models.UniqueConstraint(
                fields=["group", "user"],
                name="unique_group_user",
            ),
        ]


class Invitation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "В ожидании"
        ACCEPTED = "accepted", "Принято"
        REJECTED = "rejected", "Отклонено"
        CANCELED = "canceled", "Отменено"

    id = models.BigAutoField(
        primary_key=True,
        verbose_name="ID приглашения",
    )
    participant = models.ForeignKey(
        Participant,
        on_delete=models.CASCADE,
        null=False,
        blank=False,
        verbose_name="На чьё место пригласили",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=False,
        blank=False,
        related_name="received_invitations",
        verbose_name="Кого пригласили",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=False,
        related_name="sent_invitations",
        verbose_name="Кто отправил",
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
    resolved_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Время и дата закрытия",
    )

    class Meta:
        db_table = "invitations"
        verbose_name = "Приглашение в группу"
        verbose_name_plural = "Приглашения в группу"


class GroupEvent(models.Model):
    class ObjectType(models.TextChoices):
        GROUP = "groups.group", "Группа"
        PARTICIPANT = "groups.participant", "Участник группы"
        INVITATION = "groups.invitation", "Приглашение"
        EXPENSE = "finances.expense", "Расход"
        REPAYMENT = "finances.repayment", "Возмещение"

    class Action(models.TextChoices):
        CREATED = "created", "Создано"
        UPDATED = "updated", "Изменено"
        FIXED = "fixed", "Исправлено"
        LEFT = "left", "Покинул группу"
        APPROVED = "approved", "Подтверждено"
        ACCEPTED = "accepted", "Принято"
        REJECTED = "rejected", "Отклонено"
        DEPRECATED = "deprecated", "Признано недействительным"
        CANCELED = "canceled", "Отменено"
        LEAVE_REQUESTED = "leave_requested", "Запрос на выход"

    id = models.BigAutoField(
        primary_key=True,
        verbose_name="ID события",
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        null=False,
        blank=False,
        verbose_name="Группа",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=False,
        verbose_name="Кто изменил объект",
    )
    action = models.CharField(
        choices=Action.choices,
        max_length=MAX_ACTION_LENGTH,
        null=False,
        blank=False,
        verbose_name="Что сделали с объектом",
    )
    object_type = models.ForeignKey(
        ContentType,
        on_delete=models.PROTECT,
        null=False,
        blank=False,
        verbose_name="Тип изменяемого объекта",
    )
    object_id = models.BigIntegerField(
        null=False,
        blank=False,
        verbose_name="ID изменяемого объекта",
    )
    target = GenericForeignKey(
        ct_field="object_type",
        fk_field="object_id",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Время и дата создания",
    )

    ALLOWED_ACTIONS = {
        ObjectType.PARTICIPANT: {
            Action.CREATED,
            Action.UPDATED,
            Action.LEAVE_REQUESTED,
            Action.LEFT,
        },
        ObjectType.EXPENSE: {
            Action.CREATED,
            Action.UPDATED,
            Action.FIXED,
            Action.DEPRECATED,
        },
        ObjectType.REPAYMENT: {
            Action.CREATED,
            Action.UPDATED,
            Action.FIXED,
            Action.APPROVED,
            Action.REJECTED,
            Action.CANCELED,
            Action.DEPRECATED,
        },
        ObjectType.INVITATION: {
            Action.CREATED,
            Action.ACCEPTED,
            Action.REJECTED,
            Action.CANCELED,
        },
        ObjectType.GROUP: {
            Action.CREATED,
            Action.UPDATED,
        },
    }

    def clean(self):
        super().clean()

        if self.object_type_id is None:
            return

        try:
            content_type = self.object_type
        except (ContentType.DoesNotExist, TypeError, ValueError):
            raise ValidationError({
                "object_type": "Указанный тип объекта не существует.",
            }) from None

        model_label = f"{content_type.app_label}.{content_type.model}"

        if model_label not in self.ObjectType.values:
            raise ValidationError({
                "object_type": "Недопустимый тип объекта истории.",
            })

        object_type_key = self.ObjectType(model_label)
        allowed = self.ALLOWED_ACTIONS.get(object_type_key, set())

        if self.action not in allowed:
            raise ValidationError({
                "action": "Недопустимое сочетание типа объекта и действия.",
            })

        if self.group_id is None or self.object_id is None:
            return

        self._validate_target(content_type, object_type_key)

    def _validate_target(self, content_type, object_type_key):
        try:
            group_id = self._meta.get_field("group").to_python(self.group_id)
        except ValidationError:
            return  # Ошибка типа поля проверяется в clean_fields().

        try:
            object_id = self._meta.get_field("object_id").clean(self.object_id, self)
        except ValidationError as error:
            raise ValidationError({"object_id": error}) from error

        target_model = content_type.model_class()
        if target_model is None:
            raise ValidationError({
                "object_type": "Модель указанного типа объекта недоступна.",
            })

        if object_type_key == self.ObjectType.GROUP:
            group_field = "pk"
        elif object_type_key == self.ObjectType.INVITATION:
            group_field = "participant__group_id"
        else:
            group_field = "group_id"

        target_group_id = target_model._base_manager.using(self._state.db).filter(
            pk=object_id
        ).values_list(group_field, flat=True).first()

        if target_group_id is None:
            unchanged_reference = (
                not self._state.adding
                and type(self)._base_manager.using(self._state.db).filter(
                    pk=self.pk,
                    group_id=group_id,
                    object_type_id=self.object_type_id,
                    object_id=object_id,
                ).exists()
            )
            if not unchanged_reference:
                raise ValidationError({
                    "object_id": "Указанный объект не существует.",
                })
            return  # Сохранённая история остаётся после удаления объекта.

        if target_group_id != group_id:
            raise ValidationError({
                "object_id": "Объект должен принадлежать группе события.",
            })

    class Meta:
        db_table = "group_events"
        verbose_name = "Событие"
        verbose_name_plural = "События группы"
