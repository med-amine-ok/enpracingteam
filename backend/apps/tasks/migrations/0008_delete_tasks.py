"""Tasks became work orders (apps/task_management): the six tables go, with what they hold. Back up the database
before. The older migrations stay: those of inventory and meetings refer to them."""

from django.db import migrations


def forget_the_permissions(apps, schema_editor):
    # Django leaves the permissions of a deleted model, still given to the groups.
    apps.get_model("contenttypes", "ContentType").objects.filter(app_label="tasks").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("tasks", "0007_task_department"),
        # Nothing refers to a task any more.
        ("inventory", "0007_remove_related_task"),
        ("meetings", "0005_remove_meetingaction_task"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.DeleteModel(name="TaskEvent"),
        migrations.DeleteModel(name="Blocker"),
        migrations.DeleteModel(name="TaskLink"),
        migrations.DeleteModel(name="TaskComment"),
        migrations.DeleteModel(name="TaskAssignee"),
        migrations.DeleteModel(name="Task"),
        migrations.RunPython(forget_the_permissions, migrations.RunPython.noop),
    ]
