from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("meetings", "0004_meetingaction_work_order"),
        ("tasks", "0007_task_department"),
    ]

    operations = [
        migrations.RemoveField(model_name="meetingaction", name="task"),
    ]
