from datetime import timedelta

from rest_framework import serializers

from apps.tags.models import Tag
from apps.projects.models import Project

from .models import (
    MAX_SUBTASK_DEPTH, POSTPONE_THRESHOLD, ActivityLog, Attachment, CheckItem, Comment,
    Reminder, SearchHistory, Task, TaskVersion, Template,
)


class TemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Template
        fields = ["id", "scope", "name", "data"]
        read_only_fields = []


class ReminderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reminder
        fields = ["id", "task", "trigger_type", "minutes_before", "trigger_at", "annoying"]

    def validate_task(self, task):
        if task.user != self.context["request"].user:
            raise serializers.ValidationError("Tâche inconnue.")
        return task

    def validate(self, data):
        task = data.get("task", getattr(self.instance, "task", None))
        if task:
            count = Reminder.objects.filter(task=task)
            if self.instance:
                count = count.exclude(pk=self.instance.pk)
            if count.count() >= 5:
                raise serializers.ValidationError("Maximum 5 rappels par tâche.")
        return data


class CheckItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CheckItem
        fields = ["id", "task", "title", "is_done", "completed_at", "sort_order"]
        read_only_fields = ["completed_at"]

    def validate_task(self, task):
        if task.user != self.context["request"].user:
            raise serializers.ValidationError("Tâche inconnue.")
        return task


class CommentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ["id", "task", "content", "created_at", "edited_at"]
        read_only_fields = ["created_at", "edited_at"]

    def validate_task(self, task):
        if task.user != self.context["request"].user:
            raise serializers.ValidationError("Tâche inconnue.")
        return task


class ActivityLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ActivityLog
        fields = ["id", "action", "actor", "payload", "created_at"]


class AttachmentSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    def get_url(self, obj):
        request = self.context.get("request")
        if obj.file:
            return request.build_absolute_uri(obj.file.url) if request else obj.file.url
        return None

    class Meta:
        model = Attachment
        fields = ["id", "task", "file", "filename", "content_type", "size",
                  "attachment_type", "url", "created_at"]
        read_only_fields = ["filename", "content_type", "size", "attachment_type", "url", "created_at"]

    def validate_task(self, task):
        if task.user != self.context["request"].user:
            raise serializers.ValidationError("Tâche inconnue.")
        return task


class TaskVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskVersion
        fields = ["id", "task", "description", "created_at"]
        read_only_fields = ["created_at"]


class SearchHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = SearchHistory
        fields = ["id", "query", "created_at"]
        read_only_fields = ["created_at"]


class NestedReminderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reminder
        fields = ["id", "trigger_type", "minutes_before", "trigger_at", "annoying"]


class NullableBlankCharField(serializers.CharField):
    """CharField stocké en base comme "" mais exposé/accepté comme null.

    Corrige la sérialisation `rrule: ""` qui faisait crasher des clients
    (ils attendent `null` pour « pas de valeur »). `null` en entrée est
    normalisé vers "" (le champ modèle n'est pas nullable).
    """

    def __init__(self, **kwargs):
        kwargs.setdefault("required", False)
        kwargs.setdefault("allow_null", True)
        kwargs.setdefault("allow_blank", True)
        super().__init__(**kwargs)

    def validate_empty_values(self, data):
        # DRF court-circuite `None` (allow_null) avant to_internal_value ;
        # on intercepte ici pour normaliser null → "" (champ modèle non nullable).
        if data is None:
            return (True, "")
        return super().validate_empty_values(data)

    def to_representation(self, value):
        if value in (None, ""):
            return None
        return super().to_representation(value)


class TaskSerializer(serializers.ModelSerializer):
    check_items = CheckItemSerializer(many=True, read_only=True)
    tags = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Tag.objects.all(), required=False
    )
    reminders = NestedReminderSerializer(many=True, required=False)
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all(), required=False)
    rrule = NullableBlankCharField(max_length=512)
    claimed_by = NullableBlankCharField(max_length=64)

    class Meta:
        model = Task
        fields = [
            "id", "project", "section", "parent", "title", "description",
            "status", "priority", "progress", "is_pinned", "pinned_at",
            "start_date", "due_date", "planned_date", "end_date", "is_all_day", "timezone_name",
            "rrule", "repeat_from", "tags", "sort_order",
            "completed_at", "trashed_at", "archived_at", "created_at", "modified_at",
            "check_items", "reminders", "estimated_pomos", "last_actor", "claimed_by",
            "proposed", "postpone_count", "blocker", "next_step", "plan_week",
        ]
        read_only_fields = [
            "completed_at", "trashed_at", "archived_at", "pinned_at", "created_at",
            "modified_at", "last_actor", "postpone_count", "blocker",
        ]

    def validate_project(self, project):
        if project.user != self.context["request"].user:
            raise serializers.ValidationError("Liste inconnue.")
        return project

    def validate_tags(self, tags):
        user = self.context["request"].user
        for tag in tags:
            if tag.user != user:
                raise serializers.ValidationError(f"Tag inconnu : {tag.name}.")
        return tags

    def validate_section(self, section):
        if section is not None and section.project.user != self.context["request"].user:
            raise serializers.ValidationError("Section inconnue.")
        return section

    def validate_progress(self, value):
        if not 0 <= value <= 100:
            raise serializers.ValidationError("La progression va de 0 à 100.")
        return value

    def validate_plan_week(self, value):
        # Toujours le lundi de la semaine, quelle que soit la date donnée.
        return value - timedelta(days=value.weekday()) if value else None

    def validate(self, data):
        parent = data.get("parent", getattr(self.instance, "parent", None))
        if parent is not None:
            if parent.user != self.context["request"].user:
                raise serializers.ValidationError({"parent": "Tâche parente inconnue."})
            if self.instance and parent.pk == self.instance.pk:
                raise serializers.ValidationError(
                    {"parent": "Une tâche ne peut pas être sa propre parente."}
                )
            if self.instance:
                # Refuse aussi tout descendant : un cycle ferait boucler à
                # l'infini depth/descendants(). Remontée de la chaîne
                # d'ancêtres du parent proposé, bornée par un ensemble de
                # visités (tolérante à un cycle déjà présent en base).
                node, seen = parent.parent, {parent.pk}
                while node is not None and node.pk not in seen:
                    if node.pk == self.instance.pk:
                        raise serializers.ValidationError(
                            {"parent": "Une tâche ne peut pas devenir la"
                             " sous-tâche d'un de ses descendants."}
                        )
                    seen.add(node.pk)
                    node = node.parent
            if parent.depth + 1 >= MAX_SUBTASK_DEPTH:
                raise serializers.ValidationError(
                    {"parent": f"Imbrication limitée à {MAX_SUBTASK_DEPTH} niveaux."}
                )
            # Une sous-tâche vit dans la liste de son parent.
            data["project"] = parent.project
        # La section doit appartenir à la liste de la tâche.
        section = data.get("section", getattr(self.instance, "section", None))
        project = data.get("project", getattr(self.instance, "project", None))
        if section is not None and project is not None and section.project_id != project.id:
            raise serializers.ValidationError(
                {"section": "La section n'appartient pas à cette liste."}
            )
        # Le flag épinglé maintient pinned_at pour l'ordre d'épinglage.
        return data

    def _save_reminders(self, task, reminders_data):
        task.reminders.all().delete()
        for r in reminders_data[:5]:
            Reminder.objects.create(task=task, **r)

    def _actor(self):
        from apps.accounts.actors import get_actor

        request = self.context.get("request")
        return get_actor(request) if request else "user"

    def _count_postpone(self, instance, new_due):
        """M40.1 : repousser (ou retirer) une échéance arrivée est un report.

        Arrivée = due aujourd'hui ou en retard, au sens du fuseau de
        l'utilisateur ; replanifier une tâche future n'en est pas un.
        """
        from django.utils import timezone

        from apps.accounts.models import UserSettings

        old_due = instance.due_date
        if old_due is None or (new_due is not None and new_due <= old_due):
            return
        tz = UserSettings.objects.get_or_create(user=instance.user)[0].tzinfo
        if old_due.astimezone(tz).date() > timezone.now().astimezone(tz).date():
            return
        instance.postpone_count += 1
        # Seuil franchi : la vue émet `task.blocked` (une seule fois).
        instance._became_blocked = instance.postpone_count == POSTPONE_THRESHOLD

    def update(self, instance, validated_data):
        from django.utils import timezone

        validated_data["last_actor"] = self._actor()
        reminders_data = validated_data.pop("reminders", None)
        if "is_pinned" in validated_data:
            if validated_data["is_pinned"] and not instance.is_pinned:
                instance.pinned_at = timezone.now()
            elif not validated_data["is_pinned"]:
                instance.pinned_at = None
        if "description" in validated_data and validated_data["description"] != instance.description:
            TaskVersion.objects.create(task=instance, description=instance.description)
        tracked = {"title", "due_date", "start_date", "priority", "project"}
        changed = sorted(
            f for f, v in validated_data.items()
            if f in tracked and getattr(instance, f) != v
        )
        due_changed = "due_date" in changed
        # M42 : une tâche que l'utilisateur retouche devient la sienne, elle ne périme plus.
        if changed and validated_data["last_actor"] == "user" and "plan_week" not in validated_data:
            validated_data["plan_week"] = None
        if "due_date" in validated_data:
            self._count_postpone(instance, validated_data["due_date"])
        task = super().update(instance, validated_data)
        actor = validated_data["last_actor"]
        if reminders_data is not None:
            self._save_reminders(task, reminders_data)
        if changed:
            ActivityLog.log(task, "updated", actor=actor, fields=changed)
        if due_changed:
            ActivityLog.log(task, "due_date_changed", actor=actor)
        return task

    def create(self, validated_data):
        from django.utils import timezone

        if not validated_data.get("project"):
            validated_data["project"] = Project.objects.get_or_create(
                user=self.context["request"].user, is_inbox=True,
                defaults={"name": "Inbox"},
            )[0]

        validated_data["last_actor"] = self._actor()
        reminders_data = validated_data.pop("reminders", None)
        if validated_data.get("is_pinned"):
            validated_data["pinned_at"] = timezone.now()
        task = super().create(validated_data)
        if reminders_data:
            self._save_reminders(task, reminders_data)
        ActivityLog.log(task, "created", actor=validated_data["last_actor"])
        return task
